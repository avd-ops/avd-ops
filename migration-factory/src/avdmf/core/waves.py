# Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
"""Stage 5 (WAVES): authoritative producer of avd-wave-plan/v1 (4-factor Wave Solver and 5-path profile selector)."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import pathlib
from typing import Any

from avdmf.core.analyze import analyze_estate
from avdmf.core.contracts import (
    load_migration_readiness_standards,
    load_scale_and_sharding_standards,
    validate_contract,
)
from avdmf.core.delivery import compute_wave00_size, validate_wave_waivers
from avdmf.core.design import design_target_state
from avdmf.core.join import (
    ISO_UTC_TIMESTAMP_RE,
    cached_evaluation_date_matches,
    join_estate_model,
    parse_utc_timestamp,
    resolve_evaluation_date,
)

FACTOR_MODES = ("enforce", "warn", "off")
PROFILE_PATHS = (
    "path-1-fresh-kfm",
    "path-2-azcopy-sid-guard",
    "path-3-profile-transform",
    "path-4-cross-cloud-smb-sync",
    "path-5-cloudpc-intune-reset",
)


def select_profile_migration_path(
    source_pool: dict[str, Any],
    measured_group: dict[str, Any] | None,
    *,
    path1_local_gib_ceiling: float = 1.0,
    placement_platform: str | None = None,
    override_path: str | None = None,
    repo_root: pathlib.Path | None = None,
) -> tuple[str, list[str]]:
    """Select one of the five profile transition paths per migration-readiness.yaml."""
    readiness = load_migration_readiness_standards(repo_root=repo_root)
    paths_by_id = {p["id"]: p for p in readiness.get("profileTransitionPaths", [])}

    if override_path:
        if override_path == "path-2-azcopy-delta":
            override_path = "path-2-azcopy-sid-guard"
        elif override_path == "path-3-transform":
            override_path = "path-3-profile-transform"
        if override_path not in paths_by_id:
            raise ValueError(f"Unsupported profile migration path override: {override_path}")
        return override_path, list(paths_by_id[override_path].get("claims", []))

    kfm_enabled = bool(source_pool.get("oneDriveKfmEnabled", False))
    profile_fmt = str(source_pool.get("profileFormat", "fslogix-vhdx"))
    sid_synced = bool(source_pool.get("onPremisesSidSynced", True))
    platform = str(source_pool.get("platform", "avd"))
    profile_p95_gib = (
        float(measured_group["profileSizeGiB"]["p95"])
        if measured_group and measured_group.get("profileSizeGiB")
        else 15.0
    )

    # Path 5: Cloud PC / Entra-native Intune + OneDrive KFM + Enterprise State Roaming hydration
    if placement_platform == "windows-365" or platform == "physical-pc":
        pid = "path-5-cloudpc-intune-reset"
        return pid, list(paths_by_id.get(pid, {}).get("claims", ["R-MIG-01"]))

    # Path 1: OneDrive KFM active or local profile state under 1 GiB
    if kfm_enabled or profile_fmt == "local-only" or profile_p95_gib <= path1_local_gib_ceiling:
        pid = "path-1-fresh-kfm"
        return pid, list(paths_by_id[pid].get("claims", []))

    # Path 4: Cross-cloud or on-premises SMB/object profile storage (AWS FSx/S3, GCP Filestore, on-prem SAN/SMB)
    if profile_fmt in ("aws-fsx-smb", "aws-s3-appstream", "gcp-filestore-smb", "onprem-smb-share"):
        pid = "path-4-cross-cloud-smb-sync"
        return pid, list(paths_by_id.get(pid, {}).get("claims", ["R-MIG-02", "R-MIG-03"]))

    # Path 2: Source profiles are FSLogix VHD(X) and hybrid Entra ID users retain matching onPremisesSecurityIdentifier
    if profile_fmt == "fslogix-vhdx" and sid_synced:
        pid = "path-2-azcopy-sid-guard"
        return pid, list(paths_by_id[pid].get("claims", []))

    # Path 3: RDS UPD, roaming profiles, third-party VDI containers, or cross a SID boundary
    pid = "path-3-profile-transform"
    return pid, list(paths_by_id[pid].get("claims", []))


def compute_delta_sync_hours(
    user_count: int,
    profile_path: str,
    measured_group: dict[str, Any] | None,
    *,
    bandwidth_gib_per_hour: float = 250.0,
    default_profile_gib: float = 15.0,
    default_daily_churn_percent: float = 8.0,
) -> float:
    """Compute estimated profile delta-sync duration in hours for a wave."""
    if profile_path in ("path-1-fresh-kfm", "path-5-cloudpc-intune-reset"):
        return 0.0

    profile_gib = (
        float(measured_group["profileSizeGiB"]["p95"])
        if measured_group and measured_group.get("profileSizeGiB")
        else default_profile_gib
    )
    churn_pct = (
        float(measured_group["dailyProfileChurnPercent"])
        if measured_group and measured_group.get("dailyProfileChurnPercent") is not None
        else default_daily_churn_percent
    )
    churn_factor = max(0.01, churn_pct / 100.0)
    if profile_path in ("path-3-profile-transform", "path-3-transform"):
        path_multiplier = 1.25
    elif profile_path == "path-4-cross-cloud-smb-sync":
        path_multiplier = 1.15
    else:
        path_multiplier = 1.0
    delta_gib = float(user_count) * profile_gib * churn_factor * path_multiplier
    hours = delta_gib / max(1.0, bandwidth_gib_per_hour)
    return round(max(0.01, hours), 2)


def solve_migration_waves(
    engagement_dir: pathlib.Path,
    *,
    affinity: str | None = None,
    bandwidth: str | None = None,
    capacity: str | None = None,
    stamp_ready: str | None = None,
    waivers: list[dict[str, Any]] | None = None,
    strict_waivers: bool = False,
    now_utc: str | None = None,
    evaluation_date: str | None = None,
    repo_root: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Run Stage 5 (WAVES) 4-factor Wave Solver and emit ``wave-plan.json`` (avd-wave-plan/v1)."""
    if now_utc is not None:
        effective_now = parse_utc_timestamp(now_utc, "now_utc").strftime("%Y-%m-%dT%H:%M:%SZ")
    else:
        effective_now = None

    if evaluation_date is not None:
        effective_eval_date = resolve_evaluation_date(evaluation_date)
        if effective_now is None:
            if ISO_UTC_TIMESTAMP_RE.fullmatch(evaluation_date):
                effective_now = parse_utc_timestamp(evaluation_date, "evaluation_date").strftime(
                    "%Y-%m-%dT%H:%M:%SZ"
                )
            else:
                effective_now = f"{effective_eval_date}T12:00:00Z"
    elif effective_now is not None:
        effective_eval_date = resolve_evaluation_date(effective_now)
    else:
        current_utc = dt.datetime.now(dt.UTC)
        effective_now = current_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
        effective_eval_date = resolve_evaluation_date(current_utc.date().isoformat())

    model_path = engagement_dir / "estate-model.json"
    if not model_path.exists():
        model = join_estate_model(engagement_dir, evaluation_date=effective_eval_date)
    else:
        model = json.loads(model_path.read_text(encoding="utf-8"))
        if not cached_evaluation_date_matches(model, effective_eval_date):
            model = join_estate_model(engagement_dir, evaluation_date=effective_eval_date)

    analysis_path = engagement_dir / "analysis-report.json"
    if not analysis_path.exists():
        analysis = analyze_estate(engagement_dir, evaluation_date=effective_eval_date, repo_root=repo_root)
    else:
        analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
        if not cached_evaluation_date_matches(analysis, effective_eval_date):
            analysis = analyze_estate(engagement_dir, evaluation_date=effective_eval_date, repo_root=repo_root)

    manifest_path = engagement_dir / "manifest.json"
    if not manifest_path.exists():
        design_target_state(engagement_dir, evaluation_date=effective_eval_date, repo_root=repo_root)
    else:
        cached_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not cached_evaluation_date_matches(cached_manifest, effective_eval_date):
            design_target_state(engagement_dir, evaluation_date=effective_eval_date, repo_root=repo_root)

    manifest_bytes = manifest_path.read_bytes().replace(b"\r\n", b"\n")
    manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()
    manifest = json.loads(manifest_bytes.decode("utf-8"))

    overrides: dict[str, Any] = {}
    overrides_path = engagement_dir / "overrides.json"
    if overrides_path.exists():
        overrides = json.loads(overrides_path.read_text(encoding="utf-8"))

    scale_standards = load_scale_and_sharding_standards(repo_root=repo_root)
    wave_ceilings = scale_standards.get("wavePlanningCeilings", {})
    load_migration_readiness_standards(repo_root=repo_root)

    ov_constraints = overrides.get("waveConstraints", {})
    mode_affinity = affinity or ov_constraints.get("affinity", "enforce")
    mode_bandwidth = bandwidth or ov_constraints.get("bandwidth", "enforce")
    mode_capacity = capacity or ov_constraints.get("capacity", "enforce")
    mode_stamp_ready = stamp_ready or ov_constraints.get("stampReady", "enforce")

    for name, val in (
        ("affinity", mode_affinity),
        ("bandwidth", mode_bandwidth),
        ("capacity", mode_capacity),
        ("stampReady", mode_stamp_ready),
    ):
        if val not in FACTOR_MODES:
            raise ValueError(f"Wave constraint factor '{name}' must be one of {FACTOR_MODES}, got '{val}'")

    as_of_date = effective_eval_date
    # C19 intake waivers (model["activeWaivers"] / model["inactiveWaivers"]) apply to assessment checks
    # and never authorize C29 wave-gate bypasses unless explicit wave-level waivers are provided.
    join_warnings = [
        (msg if len(msg) <= 200 else msg[:197] + "...")
        for msg in model.get("warnings", [])
        if isinstance(msg, str) and msg
    ]
    effective_waivers = waivers if waivers is not None else overrides.get("waivers", [])
    effective_strict = bool(strict_waivers or overrides.get("strictWaivers", False))
    waiver_result = validate_wave_waivers(
        {
            "affinity": mode_affinity,
            "bandwidth": mode_bandwidth,
            "capacity": mode_capacity,
            "stampReady": mode_stamp_ready,
        },
        effective_waivers,
        as_of_date=as_of_date,
        strict_waivers=effective_strict,
    )
    if effective_strict and not waiver_result["valid"]:
        raise ValueError("Waiver validation failed: " + "; ".join(waiver_result["errors"]))

    intake_ext = model.get("intake", {}).get("extensions", {}).get("avdmf", {})
    max_users_per_wave = int(
        overrides.get(
            "maxUsersPerWave",
            intake_ext.get("maxUsersPerWave", wave_ceilings.get("defaultMaxUsersPerWave", 250)),
        )
    )
    weekly_help_desk_cap = int(
        overrides.get(
            "weeklyHelpDeskCapacity",
            intake_ext.get("weeklyHelpDeskCapacity", max_users_per_wave * 2),
        )
    )
    maint_window_hours = float(
        overrides.get(
            "maintenanceWindowHours",
            intake_ext.get("maintenanceWindowHours", wave_ceilings.get("defaultMaintenanceWindowHours", 6.0)),
        )
    )
    bw_ceiling_ratio = float(wave_ceilings.get("bandwidthUtilizationCeiling", 0.70))
    max_sync_hours_budget = round(maint_window_hours * bw_ceiling_ratio, 2)
    bandwidth_gib_per_hr = float(
        overrides.get(
            "profileBandwidthGiBPerHour",
            intake_ext.get("profileBandwidthGiBPerHour", wave_ceilings.get("defaultBandwidthGiBPerHour", 250.0)),
        )
    )

    default_profile_gib = float(wave_ceilings.get("defaultProfileSizeGiB", 15.0))
    default_churn_pct = float(wave_ceilings.get("defaultDailyChurnPercent", 8.0))
    path1_ceiling = float(wave_ceilings.get("path1FreshKfmLocalGiBCeiling", 1.0))

    pools_by_id = {sp["id"]: sp for sp in model.get("sourcePools", [])}
    groups_by_pool = {mg["sourcePoolId"]: mg for mg in model.get("measuredGroups", [])}
    analyzed_by_pool = {ap["sourcePoolId"]: ap for ap in analysis.get("pools", [])}

    # Build a synthetic group ID if Tier 1 had no measuredGroups
    group_id_by_source: dict[str, str] = {}
    for idx, sp in enumerate(model.get("sourcePools", []), start=1):
        mg = groups_by_pool.get(sp["id"])
        group_id_by_source[sp["id"]] = mg["id"] if mg else f"grp-{idx:02d}"

    # Determine per-target-pool user counts and metadata from stamps
    raw_items: list[dict[str, Any]] = []
    # Count how many target pools share a source pool so users are distributed evenly across shards
    shards_per_source: dict[str, int] = {}
    for st in manifest.get("stamps", []):
        for hp in st.get("hostPools", []):
            sp_id = hp["sourcePoolIds"][0]
            shards_per_source[sp_id] = shards_per_source.get(sp_id, 0) + 1

    shards_seen_per_source: dict[str, int] = {}
    for st in manifest.get("stamps", []):
        st_id = st["id"]
        for hp in st.get("hostPools", []):
            tp_id = hp["id"]
            sp_id = hp["sourcePoolIds"][0]
            sp = pools_by_id[sp_id]
            mg = groups_by_pool.get(sp_id)
            ap = analyzed_by_pool.get(sp_id, {})

            total_sp_users = int(sp.get("assignedUserCount", 10))
            total_shards = shards_per_source[sp_id]
            seen_idx = shards_seen_per_source.get(sp_id, 0)
            shards_seen_per_source[sp_id] = seen_idx + 1

            # Match shard user math from design.py
            users_rem = total_sp_users
            shard_users = total_sp_users
            for s_i in range(seen_idx + 1):
                s_left = total_shards - s_i
                shard_users = max(5, math.ceil(users_rem / s_left))
                users_rem = max(0, users_rem - shard_users)

            pool_ov = overrides.get("pools", {}).get(sp_id, {})
            prof_path, _ = select_profile_migration_path(
                sp,
                mg,
                path1_local_gib_ceiling=path1_ceiling,
                placement_platform=hp.get("placementPlatform", st.get("renderer")),
                override_path=pool_ov.get("profilePath"),
                repo_root=repo_root,
            )

            deps = list((mg.get("sharedBackendIds") or []) if mg else [])
            dep_key = ",".join(sorted(deps)) if deps else "dep-none"
            ad_status = ap.get("adToEntraStatus", "Ready (EntraOnly)")

            raw_items.append(
                {
                    "stampId": st_id,
                    "targetPoolId": tp_id,
                    "sourcePoolId": sp_id,
                    "groupIds": [group_id_by_source[sp_id]],
                    "userCount": shard_users,
                    "profilePath": prof_path,
                    "measuredGroup": mg,
                    "depKey": dep_key,
                    "deps": deps,
                    "adToEntraStatus": ad_status,
                    "migrationStrategy": hp["migrationStrategy"],
                }
            )

    if not raw_items:
        raise ValueError("Manifest contains no target host pools to schedule into waves.")

    # Affinity factor: when enforced, order items so pools sharing backend dependencies stay together
    if mode_affinity == "enforce":
        raw_items.sort(
            key=lambda x: (
                0 if x["adToEntraStatus"] == "Ready (EntraOnly)" else 1,
                x["depKey"],
                x["stampId"],
                x["targetPoolId"],
            )
        )

    # Check if affinity groups span multiple target pools (used when affinity is 'warn')
    dep_to_pools: dict[str, set[str]] = {}
    for item in raw_items:
        for d in item["deps"]:
            dep_to_pools.setdefault(d, set()).add(item["targetPoolId"])

    stamp_readiness_map: dict[str, bool] = overrides.get("stampReadiness", {})

    def _resolve_wave_status_and_stamp_warning(st_id: str) -> tuple[str, list[str]]:
        warns: list[str] = []
        is_ready = bool(stamp_readiness_map.get(st_id, True))
        if not is_ready:
            if mode_stamp_ready == "enforce":
                return "waiting-stamp-readiness", [
                    f"Target {st_id} has not passed preflight/deployment readiness gate (stampReady=enforce)"
                ]
            if mode_stamp_ready == "warn":
                warns.append(
                    f"Advisory: target {st_id} readiness is not yet verified (stampReady=warn)"
                )
        return "ready-to-cut-over" if is_ready else "planned", warns

    waves: list[dict[str, Any]] = []

    # Step 1: Carve out pilot canary ring wave-00 using exact ADR 0062 formula: min(N, min(250, max(5, ceil(0.03 * N))))
    first_item = raw_items[0]
    total_estate_users = sum(i["userCount"] for i in raw_items)
    pilot_users = compute_wave00_size(total_estate_users)
    # Ensure wave-00 does not consume 100% of first_item if first_item has enough users to leave a bulk wave
    if first_item["userCount"] > pilot_users:
        first_item["userCount"] -= pilot_users
    else:
        pilot_users = max(1, first_item["userCount"] // 5)
        first_item["userCount"] = max(1, first_item["userCount"] - pilot_users)

    w0_sync = compute_delta_sync_hours(
        pilot_users,
        first_item["profilePath"],
        first_item["measuredGroup"],
        bandwidth_gib_per_hour=bandwidth_gib_per_hr,
        default_profile_gib=default_profile_gib,
        default_daily_churn_percent=default_churn_pct,
    )
    w0_status, w0_warns = _resolve_wave_status_and_stamp_warning(first_item["stampId"])
    w0_warns.extend(join_warnings)
    w0_warns.extend(waiver_result["warnings"])

    waves.append(
        {
            "id": "wave-00",
            "ring": "canary",
            "stampId": first_item["stampId"],
            "targetPoolId": first_item["targetPoolId"],
            "sourcePoolId": first_item["sourcePoolId"],
            "groupIds": list(first_item["groupIds"]),
            "userCount": int(pilot_users),
            "profilePath": first_item["profilePath"],
            "estimatedDeltaSyncHours": w0_sync,
            "status": w0_status,
            "warnings": w0_warns,
        }
    )

    # Step 2: Schedule bulk and remediated waves across all items
    wave_num = 1
    current_week_users = 0

    for item in raw_items:
        users_left = int(item["userCount"])
        mg = item["measuredGroup"]
        prof_path = item["profilePath"]
        ring_kind = (
            "remediated"
            if item["adToEntraStatus"] != "Ready (EntraOnly)"
            else "bulk"
        )

        # Compute max users per wave allowed by bandwidth when bandwidth == 'enforce'
        bw_user_cap = users_left
        if mode_bandwidth == "enforce" and prof_path not in ("path-1-fresh-kfm", "path-5-cloudpc-intune-reset"):
            hours_per_user = compute_delta_sync_hours(
                100,
                prof_path,
                mg,
                bandwidth_gib_per_hour=bandwidth_gib_per_hr,
                default_profile_gib=default_profile_gib,
                default_daily_churn_percent=default_churn_pct,
            ) / 100.0
            if hours_per_user > 0:
                bw_user_cap = max(10, math.floor(max_sync_hours_budget / hours_per_user))

        cap_user_limit = max_users_per_wave if mode_capacity == "enforce" else users_left
        chunk_limit = max(10, min(cap_user_limit, bw_user_cap))

        while users_left > 0:
            chunk_users = min(users_left, chunk_limit)
            users_left -= chunk_users

            sync_hours = compute_delta_sync_hours(
                chunk_users,
                prof_path,
                mg,
                bandwidth_gib_per_hour=bandwidth_gib_per_hr,
                default_profile_gib=default_profile_gib,
                default_daily_churn_percent=default_churn_pct,
            )
            w_status, w_warns = _resolve_wave_status_and_stamp_warning(item["stampId"])

            # Check advisory warnings when factors are set to 'warn'
            if mode_capacity == "warn" and chunk_users > max_users_per_wave:
                w_warns.append(
                    f"Advisory: wave userCount ({chunk_users}) exceeds maxUsersPerWave ({max_users_per_wave}) (capacity=warn)"
                )

            current_week_users += chunk_users
            if mode_capacity == "warn" and current_week_users > weekly_help_desk_cap:
                w_warns.append(
                    f"Advisory: cumulative weekly users ({current_week_users}) exceeds weeklyHelpDeskCapacity ({weekly_help_desk_cap})"
                )
            elif mode_capacity == "enforce" and current_week_users > weekly_help_desk_cap:
                # Roll into next week's help-desk window
                current_week_users = chunk_users

            if mode_bandwidth == "warn" and sync_hours > max_sync_hours_budget:
                w_warns.append(
                    f"Advisory: estimatedDeltaSyncHours ({sync_hours}h) exceeds 70% maintenance window budget ({max_sync_hours_budget}h) (bandwidth=warn)"
                )

            if mode_affinity == "warn":
                split_deps = [d for d in item["deps"] if len(dep_to_pools.get(d, set())) > 1]
                if split_deps:
                    w_warns.append(
                        f"Advisory: shared backend affinity group ({', '.join(split_deps)}) spans multiple waves (affinity=warn)"
                    )

            wave_id = f"wave-{wave_num:02d}" if wave_num < 100 else f"wave-{wave_num:03d}"
            wave_num += 1

            waves.append(
                {
                    "id": wave_id,
                    "ring": ring_kind,
                    "stampId": item["stampId"],
                    "targetPoolId": item["targetPoolId"],
                    "sourcePoolId": item["sourcePoolId"],
                    "groupIds": list(item["groupIds"]),
                    "userCount": int(chunk_users),
                    "profilePath": prof_path,
                    "estimatedDeltaSyncHours": sync_hours,
                    "status": w_status,
                    "warnings": w_warns,
                }
            )

    wave_plan: dict[str, Any] = {
        "schema": "avd-wave-plan/v1",
        "estate": manifest["estate"],
        "engagement": manifest["engagement"],
        "generatedUtc": effective_now,
        "manifestSha256": manifest_sha,
        "constraints": {
            "affinity": mode_affinity,
            "bandwidth": mode_bandwidth,
            "capacity": mode_capacity,
            "stampReady": mode_stamp_ready,
        },
        "waves": waves,
    }
    if effective_waivers:
        wave_plan["waivers"] = list(effective_waivers)
    validate_contract(wave_plan, "avd-wave-plan/v1", repo_root=repo_root)

    out_path = engagement_dir / "wave-plan.json"
    out_path.write_text(json.dumps(wave_plan, indent=2) + "\n", encoding="utf-8")
    return wave_plan
