# Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
"""Stage 3 (ANALYZE): persona matching (use-cases.yaml), app catalog rationalization, AD-to-Entra gate, and brownfield classification."""

from __future__ import annotations

import fnmatch
import json
import pathlib
import re
from typing import Any

from avdmf.core.contracts import (
    load_app_catalog,
    load_migration_readiness_standards,
    load_scale_and_sharding_standards,
    load_use_cases_library,
    validate_contract,
)
from avdmf.core.join import (
    cached_evaluation_date_matches,
    join_estate_model,
    resolve_evaluation_date,
)

KNOWN_APP_ALIASES: dict[str, str] = {
    "microsoft-365-apps": "microsoft/m365-apps/16",
    "m365-apps": "microsoft/m365-apps/16",
    "office-365": "microsoft/m365-apps/16",
    "microsoft-teams": "microsoft/teams/2",
    "teams": "microsoft/teams/2",
    "microsoft-onedrive": "microsoft/onedrive/x",
    "onedrive": "microsoft/onedrive/x",
    "skype-for-business": "microsoft/skype-for-business/16",
    "lync": "microsoft/skype-for-business/16",
}


def _normalize_catalog_slug(raw_id: str) -> str:
    """Convert a catalog ID like ``microsoft/m365-apps/16`` into C14 catalogId format ``^[a-z0-9][a-z0-9-]{1,63}$``."""
    slug = re.sub(r"[^a-z0-9-]+", "-", raw_id.lower()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    return slug[:64]


def jaccard_similarity(set_a: set[str], set_b: set[str]) -> float:
    """Compute Jaccard similarity between two sets of application identifiers."""
    if not set_a and not set_b:
        return 1.0
    union = set_a | set_b
    if not union:
        return 0.0
    return round(len(set_a & set_b) / len(union), 4)


def cluster_app_fingerprints(
    pool_apps: list[tuple[str, list[str]]],
    *,
    similarity_threshold: float = 0.30,
) -> list[dict[str, Any]]:
    """Cluster pools by Jaccard similarity of their discovered app fingerprints."""
    clusters: list[dict[str, Any]] = []
    assigned: set[str] = set()

    for idx, (pool_id, apps) in enumerate(pool_apps):
        if pool_id in assigned:
            continue
        base_set = set(apps)
        member_ids = [pool_id]
        shared = set(base_set)
        min_sim = 1.0
        assigned.add(pool_id)

        for other_id, other_apps in pool_apps[idx + 1 :]:
            if other_id in assigned:
                continue
            other_set = set(other_apps)
            sim = jaccard_similarity(base_set, other_set)
            if sim >= similarity_threshold and base_set and other_set:
                member_ids.append(other_id)
                shared &= other_set
                min_sim = min(min_sim, sim)
                assigned.add(other_id)

        clusters.append(
            {
                "clusterId": f"cluster-{len(clusters) + 1:02d}",
                "poolIds": member_ids,
                "sharedApps": sorted(shared),
                "minJaccardSimilarity": round(min_sim, 4),
            }
        )
    return clusters


def rationalize_apps(
    raw_apps: list[str],
    catalog_entries: list[dict[str, Any]],
    *,
    delivery_kind: str = "Desktop",
    preferred_delivery: list[str] | None = None,
    published_app_count: int = 0,
) -> dict[str, Any]:
    """Rationalize discovered app tokens against the pinned brain catalog (apps.json)."""
    entries_by_id = {e["id"]: e for e in catalog_entries}
    image_apps: list[str] = []
    app_attach_apps: list[str] = []
    remote_apps: list[str] = []
    retire_apps: list[str] = []
    unknown_count = 0

    for token in raw_apps:
        norm = token.strip().lower()
        matched_entry: dict[str, Any] | None = None

        if norm in KNOWN_APP_ALIASES and KNOWN_APP_ALIASES[norm] in entries_by_id:
            matched_entry = entries_by_id[KNOWN_APP_ALIASES[norm]]
        elif token in entries_by_id:
            matched_entry = entries_by_id[token]
        else:
            for entry in catalog_entries:
                if entry["id"].lower() == norm or entry.get("product", "").lower() == norm:
                    matched_entry = entry
                    break
                for pat in entry.get("match", []):
                    if fnmatch.fnmatch(norm, pat.lower()):
                        matched_entry = entry
                        break
                if matched_entry:
                    break

        if matched_entry is None:
            unknown_count += 1
            continue

        slug = _normalize_catalog_slug(matched_entry["id"])
        multi_session = matched_entry.get("multiSession", "works")
        cat_delivery = matched_entry.get("delivery", "image")

        if multi_session == "blocked" or cat_delivery == "retire":
            if slug not in retire_apps:
                retire_apps.append(slug)
        elif delivery_kind == "RemoteApp":
            if slug not in remote_apps:
                remote_apps.append(slug)
        elif cat_delivery == "app-attach" or (
            preferred_delivery and "app-attach" in preferred_delivery and matched_entry.get("category") != "m365"
        ):
            if slug not in app_attach_apps:
                app_attach_apps.append(slug)
        else:
            if slug not in image_apps:
                image_apps.append(slug)

    # When no in-guest appFingerprint was provided (Tier 1 or Tier 2), seed M365 from catalog if published apps exist
    if not raw_apps:
        if "microsoft/m365-apps/16" in entries_by_id:
            slug = _normalize_catalog_slug("microsoft/m365-apps/16")
            if delivery_kind == "RemoteApp":
                remote_apps.append(slug)
            else:
                image_apps.append(slug)
        unknown_count = max(0, published_app_count - len(image_apps) - len(remote_apps))

    return {
        "image": sorted(image_apps),
        "appAttach": sorted(app_attach_apps),
        "remoteApp": sorted(remote_apps),
        "retire": sorted(retire_apps),
        "unknown": unknown_count,
    }


def _match_persona_and_overlays(
    source_pool: dict[str, Any],
    measured_group: dict[str, Any] | None,
    rationalized_apps: dict[str, Any],
    intake: dict[str, Any],
    personas_by_id: dict[str, dict[str, Any]],
    overlays_by_id: dict[str, dict[str, Any]],
) -> tuple[str, str, list[str], list[dict[str, Any]], str, str]:
    """Match a pool/group to avd-assess use-cases.yaml base persona and overlays, applying breaks rules."""
    pool_kind = source_pool.get("poolKind", "Pooled")
    delivery_kind = source_pool.get("deliveryKind", "Desktop")

    cpu_p95 = (
        measured_group["cpuPerUserCores"]["p95"]
        if measured_group and measured_group.get("cpuPerUserCores")
        else None
    )
    mem_p95 = (
        measured_group["memoryPerUserGiB"]["p95"]
        if measured_group and measured_group.get("memoryPerUserGiB")
        else None
    )
    gpu_required = bool(
        (measured_group and measured_group.get("gpuRequired"))
        or source_pool.get("gpuRequired")
    )
    needs_local_admin = bool(
        (measured_group and measured_group.get("needsLocalAdmin"))
        or source_pool.get("needsLocalAdmin")
    )
    raw_apps = (measured_group.get("appFingerprint") or []) if measured_group else []

    # Step 1: Select initial candidate base persona from use-cases.yaml
    if intake.get("hostSharing") == "multi-org" and delivery_kind == "RemoteApp":
        initial_persona_id = "external-customer"
    elif pool_kind == "Personal":
        initial_persona_id = "developer"
    elif (
        (
            cpu_p95 is not None
            and cpu_p95 <= 0.65
            and (mem_p95 is None or mem_p95 <= 3.5)
            and not gpu_required
            and not needs_local_admin
        )
        or (delivery_kind == "RemoteApp" and (cpu_p95 is None or cpu_p95 <= 0.70))
        or (
            raw_apps
            and "microsoft-365-apps" not in raw_apps
            and not gpu_required
            and not needs_local_admin
            and (cpu_p95 is None or cpu_p95 <= 0.65)
        )
    ):
        initial_persona_id = "task-worker"
    else:
        initial_persona_id = "knowledge-worker"

    if initial_persona_id not in personas_by_id:
        raise KeyError(f"Persona '{initial_persona_id}' not found in pinned use-cases.yaml")

    current_persona_id = initial_persona_id
    overlays: list[str] = []
    breaks_applied: list[dict[str, Any]] = []
    forced_pooled_heavy = False

    # Step 2: Evaluate breaks rules defined in use-cases.yaml
    # 2a. Check task-worker breaks
    if current_persona_id == "task-worker":
        tw_entry = personas_by_id["task-worker"]
        for brk in tw_entry.get("breaks", []):
            target_id = brk.get("to")
            if target_id == "legacy-app" and (
                rationalized_apps["retire"]
                or intake.get("appCompatibility") == "some-single-session"
            ):
                if "legacy-app" in overlays_by_id and "legacy-app" not in overlays:
                    overlays.append("legacy-app")
                breaks_applied.append(
                    {
                        "if": brk["if"],
                        "outcome": f"to:{target_id}",
                        "claims": list(brk.get("claims", [])),
                    }
                )
            elif target_id == "knowledge-worker" and (
                (cpu_p95 is not None and cpu_p95 > 0.70)
                or (mem_p95 is not None and mem_p95 > 3.5)
                or gpu_required
                or needs_local_admin
            ):
                current_persona_id = "knowledge-worker"
                breaks_applied.append(
                    {
                        "if": brk["if"],
                        "outcome": f"to:{target_id}",
                        "claims": list(brk.get("claims", [])),
                    }
                )

    # 2b. Check knowledge-worker breaks
    if current_persona_id == "knowledge-worker":
        kw_entry = personas_by_id["knowledge-worker"]
        for brk in kw_entry.get("breaks", []):
            target_id = brk.get("to")
            if target_id == "graphics-power" and gpu_required:
                current_persona_id = "graphics-power"
                breaks_applied.append(
                    {
                        "if": brk["if"],
                        "outcome": f"to:{target_id}",
                        "claims": list(brk.get("claims", [])),
                    }
                )
                break
            if target_id == "developer" and needs_local_admin:
                current_persona_id = "developer"
                breaks_applied.append(
                    {
                        "if": brk["if"],
                        "outcome": f"to:{target_id}",
                        "claims": list(brk.get("claims", [])),
                    }
                )
                break

    # 2c. Check developer breaks
    if current_persona_id == "developer":
        dev_entry = personas_by_id["developer"]
        for brk in dev_entry.get("breaks", []):
            if "then" in brk and not needs_local_admin and pool_kind == "Pooled":
                forced_pooled_heavy = True
                breaks_applied.append(
                    {
                        "if": brk["if"],
                        "outcome": f"then:{brk['then']}",
                        "claims": list(brk.get("claims", [])),
                    }
                )

    # Step 3: Evaluate overlays from use-cases.yaml
    if (
        rationalized_apps["retire"]
        or intake.get("appCompatibility") == "some-single-session"
    ) and "legacy-app" in overlays_by_id and "legacy-app" not in overlays:
        overlays.append("legacy-app")

    shared_backends = (measured_group.get("sharedBackendIds") or []) if measured_group else []
    if (
        (source_pool.get("location") == "on-premises" and shared_backends)
        or "sap-gui" in raw_apps
    ) and "app-near-data" in overlays_by_id:
        overlays.append("app-near-data")

    if intake.get("complianceFrameworks") and "regulated-data" in overlays_by_id:
        overlays.append("regulated-data")

    final_entry = personas_by_id[current_persona_id]
    workload_class = str(final_entry.get("profile", "medium"))

    # Step 4: Map to target pattern
    if current_persona_id == "graphics-power" or gpu_required:
        target_pattern = "Gpu"
    elif (current_persona_id == "developer" and not forced_pooled_heavy) or pool_kind == "Personal":
        target_pattern = "Personal"
    elif delivery_kind == "RemoteApp" or final_entry.get("starts", {}).get("delivery") == "remoteapp":
        target_pattern = "PooledRemoteApp"
    else:
        target_pattern = "PooledDesktop"

    return (
        initial_persona_id,
        current_persona_id,
        overlays,
        breaks_applied,
        workload_class,
        target_pattern,
    )


def evaluate_ad_to_entra_gate(
    source_pool: dict[str, Any],
    rationalized_apps: dict[str, Any],
    intake: dict[str, Any],
) -> tuple[str, list[str]]:
    """Run the AD-to-Entra readiness gate for a source pool."""
    identity_constraints = intake.get("identityConstraints", "entra-only")
    identity_mode = source_pool.get("identityMode", "ad-ds")
    platform = source_pool.get("platform", "avd")
    sid_synced = bool(source_pool.get("onPremisesSidSynced", True))
    profile_fmt = source_pool.get("profileFormat", "fslogix-vhdx")
    kfm_enabled = bool(source_pool.get("oneDriveKfmEnabled", False))
    requires_ad_ds = bool(source_pool.get("requiresAdDs", False))

    actions: list[str] = []

    if identity_constraints == "ad-ds-required" or requires_ad_ds:
        actions.append("Retain Hybrid AD DS session host join or remediate NTLM/machine-GPO dependency")
        return "Blocked (Requires AD DS)", actions

    if not sid_synced and not kfm_enabled and profile_fmt == "fslogix-vhdx":
        actions.append(
            "onPremisesSecurityIdentifier is not synced for Azure Files Entra Kerberos (AADKERB); enable SID sync or use profile transformation"
        )
        return "Blocked (Requires AD DS)", actions

    if identity_mode == "ad-ds" or platform in ("rds", "third-party-vdi"):
        actions.append("Migrate session hosts to Entra ID join with Intune MDM configuration profiles")

    if profile_fmt in ("rds-upd", "vdi-container", "roaming"):
        if kfm_enabled:
            actions.append("Transition legacy profile container via Path 1 (Fresh FSLogix profile + OneDrive KFM)")
        else:
            actions.append(
                "Transform legacy profile container via Path 3 (Profile transformation / Liquidware ProfileUnity bridge) to FSLogix VHDX"
            )
    elif profile_fmt in ("aws-fsx-smb", "aws-s3-appstream", "gcp-filestore-smb", "onprem-smb-share") and not kfm_enabled:
        actions.append(
            "Synchronize cross-cloud or on-premises SMB/object profile storage via Path 4 (Azure Storage Mover / AzCopy SMB sync with SID/ACL mapping)"
        )

    if rationalized_apps["retire"]:
        actions.append("Retire or replace multi-session blocked applications before cutover")

    if actions:
        return "Remediate First", actions

    return "Ready (EntraOnly)", []


def select_target_placement(
    source_pool: dict[str, Any],
    measured_group: dict[str, Any] | None,
    ad_to_entra_status: str,
    target_pattern: str,
    workload_class: str,
    intake: dict[str, Any],
    *,
    c11: dict[str, Any] | None = None,
    pool_override: dict[str, Any] | None = None,
) -> tuple[str, str, str, dict[str, Any] | None]:
    """Select one of the 4 target placement platforms (lz-cloudnative, lza-hybrid, azure-local-hci, windows-365) with FinOps break-even."""
    pool_override = pool_override or {}
    users = max(1, int(source_pool.get("assignedUserCount", 10)))
    pool_kind = source_pool.get("poolKind", "Pooled")
    platform = source_pool.get("platform", "avd")
    shift_frontline = bool(source_pool.get("shiftBasedFrontline", False))
    sovereignty_req = bool(source_pool.get("onPremDataSovereigntyRequired", False))
    local_lat = source_pool.get("localHardwareLatencyMsP95")

    # 0. Explicit operator override
    if "placementPlatform" in pool_override:
        ov_plat = str(pool_override["placementPlatform"])
        ov_pat = target_pattern
        if ov_plat == "windows-365" and ov_pat not in ("CloudPcEnterprise", "CloudPcFrontline"):
            ov_pat = "CloudPcFrontline" if shift_frontline else "CloudPcEnterprise"
        return (
            ov_plat,
            f"Operator override in overrides.json forced placementPlatform={ov_plat}.",
            ov_pat,
            None,
        )

    # 1. Plant / shop-floor sub-10ms hardware latency or strict on-prem data sovereignty -> Azure Local (Stack HCI)
    if sovereignty_req or (local_lat is not None and float(local_lat) < 10.0):
        reasons: list[str] = []
        if sovereignty_req:
            reasons.append("onPremDataSovereigntyRequired=true")
        if local_lat is not None and float(local_lat) < 10.0:
            reasons.append(f"localHardwareLatencyMsP95={local_lat}ms (< 10ms)")
        return (
            "azure-local-hci",
            f"Routed to Azure Local (Stack HCI) via Azure Arc Resource Bridge ({', '.join(reasons)}).",
            target_pattern,
            None,
        )

    # 2. Hard AD DS blocker without on-prem hardware mandate -> Hybrid AD DS LZA
    if ad_to_entra_status == "Blocked (Requires AD DS)":
        return (
            "lza-hybrid",
            "Pool requires Active Directory Domain Services without an on-premises hardware mandate; routed to Hybrid AD DS LZA.",
            target_pattern,
            None,
        )

    # 3. Entra-ready 1:1 personal or shift-based frontline cohorts -> FinOps break-even (Windows 365 vs. AVD)
    if ad_to_entra_status == "Ready (EntraOnly)" and (
        pool_kind == "Personal" or shift_frontline or bool(pool_override.get("evaluateWin365"))
    ):
        c11_lic = (c11 or {}).get("licensing", {}) if isinstance(c11, dict) else {}
        existing_w365 = int(
            pool_override.get("existingWin365Licenses", c11_lic.get("skuWin365Available", 0) or 0)
        )
        billable_users = max(0, users - existing_w365)

        if shift_frontline:
            w365_sku = "Win365_Frontline_2vCPU_8GB_128GB"
            # 1 concurrent Frontline license ($42/mo) covers 3 shift workers ($14/user/mo)
            w365_monthly = round(billable_users * 14.0, 2)
            avd_monthly = round(users * 22.5, 2)
            candidate_pattern = "CloudPcFrontline"
        else:
            if workload_class in ("heavy", "power"):
                w365_sku = "Win365_Enterprise_4vCPU_16GB_128GB"
                w365_rate = 66.0
            else:
                w365_sku = "Win365_Enterprise_2vCPU_8GB_128GB"
                w365_rate = 41.0
            w365_monthly = round(billable_users * w365_rate, 2)
            # Always-on physical PC / AWS WorkSpaces / GCP 1:1 replacement vs. duty-cycled AVD Personal with Start-VM-on-Connect
            avd_per_user = 95.0 if platform in ("physical-pc", "aws-workspaces", "gcp-vdi") else 52.0
            avd_monthly = round(users * avd_per_user, 2)
            candidate_pattern = "CloudPcEnterprise"

        finops_comp = {
            "selectedOption": "windows-365" if w365_monthly < avd_monthly else "avd",
            "avdMonthlyUsd": avd_monthly,
            "win365MonthlyUsd": w365_monthly,
            "existingWin365LicensesUsed": min(users, existing_w365),
            "win365Sku": w365_sku,
        }
        if w365_monthly < avd_monthly:
            return (
                "windows-365",
                f"FinOps break-even selected Windows 365 ({w365_sku}: ${w365_monthly:.2f}/mo vs AVD ${avd_monthly:.2f}/mo).",
                candidate_pattern,
                finops_comp,
            )
        return (
            "lz-cloudnative",
            f"FinOps break-even retained cloud-native AVD (${avd_monthly:.2f}/mo vs Windows 365 ${w365_monthly:.2f}/mo).",
            target_pattern,
            finops_comp,
        )

    # 4. Default -> Cloud-native Entra-only AVD landing zone
    return (
        "lz-cloudnative",
        "Cloud-native Entra-only AVD landing zone (multi-session or GPU/auto-scaled compute).",
        target_pattern,
        None,
    )


def classify_migration_strategy(
    source_pool: dict[str, Any],
    ad_to_entra_status: str,
    intake: dict[str, Any],
) -> tuple[str, str]:
    """Classify a source pool as in-place-upgrade vs. side-by-side-migrate."""
    preferred_regions = set(intake.get("preferredRegions", []))
    residency = intake.get("residency", {})
    if residency.get("required") and residency.get("regions"):
        allowed_regions = preferred_regions & set(residency["regions"]) if preferred_regions else set(residency["regions"])
    else:
        allowed_regions = preferred_regions

    is_avd = source_pool.get("platform") == "avd"
    is_entra = source_pool.get("identityMode") == "entra-only" and ad_to_entra_status == "Ready (EntraOnly)"
    in_allowed_region = not allowed_regions or source_pool.get("location") in allowed_regions
    is_compatible = bool(source_pool.get("compatibleWithLandingZoneInPlace", False))

    if is_avd and is_entra and in_allowed_region and is_compatible:
        return (
            "in-place-upgrade",
            "Brownfield AVD pool already matches target EntraOnly identity, region, and landing-zone layout; update .bicepparam and rotate hosts via Invoke-AvdHostRotation.ps1.",
        )

    reasons: list[str] = []
    if not is_avd:
        reasons.append(f"source platform is {source_pool.get('platform')}")
    if not is_entra:
        reasons.append(f"identity mode is {source_pool.get('identityMode')} ({ad_to_entra_status})")
    if not in_allowed_region:
        reasons.append(f"source location {source_pool.get('location')} is outside target regions")
    if not is_compatible:
        reasons.append("not compatible with in-place landing-zone upgrade")

    return (
        "side-by-side-migrate",
        "Route to side-by-side migration: " + "; ".join(reasons) + ".",
    )


def analyze_estate(
    engagement_dir: pathlib.Path,
    *,
    extra_catalog_path: pathlib.Path | None = None,
    evaluation_date: str | None = None,
    repo_root: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Run Stage 3 (ANALYZE) over the joined estate model in ``engagement_dir``."""
    effective_eval_date = resolve_evaluation_date(evaluation_date)

    model_path = engagement_dir / "estate-model.json"
    if not model_path.exists():
        model = join_estate_model(engagement_dir, evaluation_date=effective_eval_date)
    else:
        model = json.loads(model_path.read_text(encoding="utf-8"))
        if not cached_evaluation_date_matches(model, effective_eval_date):
            model = join_estate_model(engagement_dir, evaluation_date=effective_eval_date)

    use_cases = load_use_cases_library(repo_root=repo_root)
    scale_standards = load_scale_and_sharding_standards(repo_root=repo_root)
    load_migration_readiness_standards(repo_root=repo_root)
    catalog_data = load_app_catalog(repo_root=repo_root)
    catalog_entries = list(catalog_data.get("entries", []))
    if extra_catalog_path and extra_catalog_path.exists():
        extra_data = json.loads(extra_catalog_path.read_text(encoding="utf-8"))
        catalog_entries.extend(extra_data.get("entries", []))

    overrides: dict[str, Any] = {}
    overrides_path = engagement_dir / "overrides.json"
    if overrides_path.exists():
        overrides = json.loads(overrides_path.read_text(encoding="utf-8"))

    personas_by_id: dict[str, dict[str, Any]] = {}
    overlays_by_id: dict[str, dict[str, Any]] = {}
    for entry in use_cases.get("entries", []):
        if entry.get("kind") == "persona":
            personas_by_id[entry["id"]] = entry
        elif entry.get("kind") == "overlay":
            overlays_by_id[entry["id"]] = entry

    intake = model["intake"]
    telemetry_tier = model["telemetryTier"]
    groups_by_pool: dict[str, dict[str, Any]] = {}
    for grp in model.get("measuredGroups", []):
        groups_by_pool[grp["sourcePoolId"]] = grp

    pool_apps_for_clustering: list[tuple[str, list[str]]] = []
    analyzed_pools: list[dict[str, Any]] = []

    for idx, sp in enumerate(model.get("sourcePools", []), start=1):
        pool_id = sp["id"]
        mg = groups_by_pool.get(pool_id)
        raw_apps = (mg.get("appFingerprint") or []) if mg else []
        pool_apps_for_clustering.append((pool_id, list(raw_apps)))

        rationalized = rationalize_apps(
            raw_apps,
            catalog_entries,
            delivery_kind=sp.get("deliveryKind", "Desktop"),
            preferred_delivery=intake.get("appDelivery"),
            published_app_count=int(sp.get("publishedAppCount", 0)),
        )

        (
            initial_persona_id,
            persona_id,
            overlays,
            breaks_applied,
            workload_class,
            target_pattern,
        ) = _match_persona_and_overlays(
            sp,
            mg,
            rationalized,
            intake,
            personas_by_id,
            overlays_by_id,
        )

        # Apply optional operator overrides per pool
        pool_override = overrides.get("pools", {}).get(pool_id, {})
        if "personaId" in pool_override:
            override_pid = pool_override["personaId"]
            if override_pid not in personas_by_id:
                raise KeyError(f"Override personaId '{override_pid}' not in use-cases.yaml")
            persona_id = override_pid
            workload_class = str(personas_by_id[persona_id].get("profile", workload_class))

        ad_status, ad_actions = evaluate_ad_to_entra_gate(sp, rationalized, intake)
        if "adToEntraStatus" in pool_override:
            ad_status = pool_override["adToEntraStatus"]

        placement_platform, placement_reason, target_pattern, finops_comp = select_target_placement(
            sp,
            mg,
            ad_status,
            target_pattern,
            workload_class,
            intake,
            c11=model.get("c11"),
            pool_override=pool_override,
        )

        mig_strategy, mig_reason = classify_migration_strategy(sp, ad_status, intake)
        if "migrationStrategy" in pool_override:
            mig_strategy = pool_override["migrationStrategy"]

        if telemetry_tier == "tier-3-external":
            confidence = "high"
        elif telemetry_tier == "tier-2-insights":
            confidence = "medium"
        else:
            confidence = "low"

        pool_payload: dict[str, Any] = {
            "sourcePoolId": pool_id,
            "measuredGroupId": mg["id"] if mg else None,
            "platform": sp["platform"],
            "personaIndex": f"persona-{idx}",
            "initialPersonaId": initial_persona_id,
            "personaId": persona_id,
            "overlays": overlays,
            "breaksApplied": breaks_applied,
            "workloadClass": workload_class,
            "targetPattern": target_pattern,
            "placementPlatform": placement_platform,
            "placementReason": placement_reason,
            "adToEntraStatus": ad_status,
            "adToEntraActions": ad_actions,
            "migrationStrategy": mig_strategy,
            "migrationReason": mig_reason,
            "apps": rationalized,
            "confidence": confidence,
        }
        if finops_comp is not None:
            pool_payload["finopsComparison"] = finops_comp
        analyzed_pools.append(pool_payload)

    sim_threshold = float(
        scale_standards.get("sizingThresholds", {}).get("jaccardClusterSimilarityThreshold", 0.30)
    )
    app_clusters = cluster_app_fingerprints(
        pool_apps_for_clustering,
        similarity_threshold=sim_threshold,
    )

    report: dict[str, Any] = {
        "schema": "avd-analysis-report/v1",
        "estate": model["estate"],
        "generatedUtc": "2026-10-27T12:00:00Z",
        "evaluationDate": effective_eval_date,
        "telemetryTier": telemetry_tier,
        "useCasesSchema": use_cases["schema"],
        "appClusters": app_clusters,
        "pools": analyzed_pools,
    }
    validate_contract(report, "avd-analysis-report/v1", repo_root=repo_root)

    out_path = engagement_dir / "analysis-report.json"
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report
