# Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
"""Stage 4 (SHARD & DESIGN): multi-stamp sharder, VM sizing, region selection, retail meter cost, and C14 manifest emission."""

from __future__ import annotations

import hashlib
import json
import math
import pathlib
import re
from typing import Any

from avdmf.core.analyze import (
    WIN365_HANDOFF_EDITION_MAP,
    analyze_estate,
    load_verified_pricing_catalog,
    lookup_win365_monthly_rate,
    map_placement_to_target,
    normalize_win365_edition,
    resolve_engine_root,
)
from avdmf.core.contracts import (
    load_baselines,
    load_dependencies,
    load_landing_zone_capabilities,
    load_scale_and_sharding_standards,
    load_workload_tiers,
    validate_contract,
)
from avdmf.core.gate import run_decision_gate
from avdmf.core.join import (
    cached_evaluation_date_matches,
    join_estate_model,
    resolve_evaluation_date,
)
from avdmf.core.redact_guard import assert_clean_payload

resolve_engine_root()
from scripts.sizing_cost_engine.handoffs import (
    build_byo_deployer_handoff,
    build_deploy_config_seed,
    build_retain_local_handoff,
    build_win365_handoff,
)
from scripts.sizing_cost_engine.pricing import (
    get_region_data,
    resolve_meter,
)
from scripts.sizing_cost_engine.sizing import (
    PROFILE_PACKING_FACTOR,
    size_profile_storage,
    size_vm_sku,
)
from scripts.sizing_cost_engine.ux_gate import evaluate_ux_gate

_SCALE_STANDARDS = load_scale_and_sharding_standards()
_POOL_CEILINGS = _SCALE_STANDARDS["hostPoolCeilings"]
_STORAGE_CEILINGS = _SCALE_STANDARDS["profileStorageCeilings"]
_STAMP_CEILINGS = _SCALE_STANDARDS["stampCeilings"]
_RETAIL_METERS = _SCALE_STANDARDS["retailMeters"]

# Published Azure VM specifications and baseline retail monthly compute + OS disk meters loaded from staged avd-assess standards.
VM_SKU_CATALOG: dict[str, dict[str, Any]] = dict(_RETAIL_METERS["vmSkus"])

PREMIUM_FILES_USD_PER_GIB_MONTH = float(_RETAIL_METERS["premiumFilesUsdPerGiBMonth"])

# Azure Files Premium share limits (100 TiB = 102,400 GiB, 100,000 peak IOPS) with 80% bin-pack guardrails.
AZURE_FILES_MAX_CAPACITY_GIB = int(_STORAGE_CEILINGS["azureFilesPremiumMaxGiB"])
AZURE_FILES_PACK_CAPACITY_GIB = int(
    AZURE_FILES_MAX_CAPACITY_GIB * float(_STORAGE_CEILINGS["binPackUtilizationTarget"])
)
AZURE_FILES_MAX_PEAK_IOPS = int(_STORAGE_CEILINGS["azureFilesPremiumMaxPeakIops"])
AZURE_FILES_PACK_PEAK_IOPS = int(
    AZURE_FILES_MAX_PEAK_IOPS * float(_STORAGE_CEILINGS["binPackUtilizationTarget"])
)

DEFAULT_MAX_HOSTS_PER_POOL = int(_POOL_CEILINGS["maxHostsPerPool"])
DEFAULT_MAX_SESSIONS_PER_POOL = int(_POOL_CEILINGS["maxConcurrentSessionsPerPool"])
DEFAULT_MAX_USERS_PER_STAMP = int(_STAMP_CEILINGS["maxUsersPerStamp"])
DEFAULT_MAX_HOSTS_PER_STAMP = int(_STAMP_CEILINGS["maxHostsPerStamp"])

IANA_TO_WINDOWS_TZ: dict[str, str] = {
    "America/Chicago": "Central Standard Time",
    "America/New_York": "Eastern Standard Time",
    "America/Los_Angeles": "Pacific Standard Time",
    "America/Denver": "Mountain Standard Time",
    "Europe/London": "GMT Standard Time",
    "UTC": "UTC",
}


def _to_windows_timezone(tz: str) -> str:
    """Convert an IANA timezone name to a C14-compliant Windows timezone string (no slashes)."""
    if tz in IANA_TO_WINDOWS_TZ:
        return IANA_TO_WINDOWS_TZ[tz]
    cleaned = tz.replace("/", " ").replace("_", " ")
    return cleaned if re.match(r"^[A-Za-z][A-Za-z .()+-]{1,63}$", cleaned) else "Central Standard Time"


def select_region(
    source_pool: dict[str, Any],
    measured_group: dict[str, Any] | None,
    intake: dict[str, Any],
    migration_strategy: str,
) -> tuple[str, list[str], list[dict[str, Any]]]:
    """Select target Azure region from residency, preferredRegions, and measured RTT (P95 < 150 ms)."""
    preferred = list(intake.get("preferredRegions", ["eastus2"]))
    residency = intake.get("residency", {})
    if residency.get("required") and residency.get("regions"):
        res_set = set(residency["regions"])
        candidates = [r for r in preferred if r in res_set] or list(residency["regions"])
    else:
        candidates = preferred or ["eastus2"]

    evidence: list[str] = ["intake.preferredRegions", "intake.residency"]
    if source_pool.get("platform") == "avd":
        evidence.append("c11.subscription.regions")

    alternatives: list[dict[str, Any]] = []

    if migration_strategy == "in-place-upgrade" and source_pool.get("location") in candidates:
        chosen = source_pool["location"]
        for cand in candidates:
            if cand != chosen:
                alternatives.append({"value": cand, "whyNot": "complexity", "note": "In-place pool stays in current region"})
        return chosen, evidence, alternatives

    rtt_map = (measured_group.get("rttMsByRegion") or {}) if measured_group else {}
    if rtt_map:
        evidence.append("c12.group.rttMsP95")
        scored: list[tuple[float, str]] = []
        for cand in candidates:
            if cand in rtt_map and rtt_map[cand].get("p95") is not None:
                scored.append((float(rtt_map[cand]["p95"]), cand))
        if scored:
            scored.sort(key=lambda item: item[0])
            # Filter to regions meeting the 150 ms P95 gate from baselines.yaml if possible
            eligible = [item for item in scored if item[0] < 150.0] or scored
            chosen = eligible[0][1]
            for rtt_val, cand in scored[1:]:
                why = "user-experience" if rtt_val >= 100.0 else "performance"
                alternatives.append(
                    {
                        "value": cand,
                        "whyNot": why,
                        "note": f"Higher P95 RTT ({round(rtt_val)} ms)",
                    }
                )
            return chosen, evidence, alternatives

    chosen = source_pool.get("location") if source_pool.get("location") in candidates else candidates[0]
    for cand in candidates:
        if cand != chosen:
            alternatives.append({"value": cand, "whyNot": "not-recorded"})
    return chosen, evidence, alternatives


def _extract_mem_p99(measured_group: dict[str, Any] | None) -> tuple[float | None, str | None]:
    """Return ``(mem_gib, percentile_used)`` preferring ``p99`` per Wave 1 spec §6.1."""
    if not measured_group or not measured_group.get("memoryPerUserGiB"):
        return None, None
    mem_block = measured_group["memoryPerUserGiB"]
    if mem_block.get("p99") is not None:
        return float(mem_block["p99"]), "p99"
    if mem_block.get("p95") is not None:
        return float(mem_block["p95"]), "p95"
    return None, None


def _map_bound_by_to_c14(engine_bound_by: str) -> str:
    """Map sizing engine boundBy labels to the C14 v1.1 enum (cpu | memory | guidance)."""
    if engine_bound_by in ("cpu", "memory", "guidance"):
        return engine_bound_by
    if engine_bound_by in ("gpu", "grid-entitlement"):
        return "guidance"
    return "guidance"


def _lookup_region_files_v1_rate(
    catalog: dict[str, Any],
    region: str,
    cloud_env: str = "commercial",
    gcc_topology: str = "gcc-fedramp",
) -> float | None:
    """Resolve Azure Files Premium v1 LRS monthly GiB rate strictly from verified catalog."""
    rdata = get_region_data(catalog, cloud_env, region, gcc_topology=gcc_topology)
    if not isinstance(rdata, dict):
        return None
    ps = rdata.get("profileStorage")
    if not isinstance(ps, dict):
        return None
    v1 = ps.get("filesPremiumV1Lrs")
    if not isinstance(v1, dict) or "gibMonthUsd" not in v1:
        return None
    val, _st = resolve_meter(v1["gibMonthUsd"])
    return val


def size_pool_vm_and_sessions(
    source_pool: dict[str, Any],
    measured_group: dict[str, Any] | None,
    analyzed_pool: dict[str, Any],
    workload_tiers_rule: dict[str, Any],
    baselines: dict[str, Any],
    telemetry_tier: str,
    pool_override: dict[str, Any] | None = None,
    *,
    catalog: dict[str, Any] | None = None,
    region: str | None = None,
    cloud_env: str = "commercial",
    repo_root: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Compute VM SKU, maxSessions, boundBy (cpu | memory | guidance), and evidence via sizing_cost_engine."""
    pool_override = pool_override or {}
    target_pattern = analyzed_pool["targetPattern"]
    workload_class = analyzed_pool["workloadClass"]
    placement_platform = analyzed_pool.get("placementPlatform", "lz-cloudnative")
    finops_comp = analyzed_pool.get("finopsComparison") or {}

    is_win365 = placement_platform == "windows-365" or target_pattern in ("CloudPcEnterprise", "CloudPcFrontline")
    win365_mode: str | None = None
    win365_edition: str | None = None
    win365_sku: str | None = None
    if is_win365:
        raw_ed = str(
            pool_override.get("win365Edition")
            or ("flexDedicated" if target_pattern == "CloudPcFrontline" else "enterprise")
        )
        win365_edition = normalize_win365_edition(raw_ed)
        # Preserve legacy C14 v1.1 schema enum (Enterprise | Frontline) while keying engine lookups on flexDedicated.
        win365_mode = (
            "Frontline" if win365_edition in ("flexDedicated", "flexShared") else "Enterprise"
        )
        default_sku_display = (
            "Win365_FlexDedicated_2vCPU_8GB_128GB"
            if win365_edition == "flexDedicated"
            else (
                "Win365_FlexShared_2vCPU_8GB_128GB"
                if win365_edition == "flexShared"
                else (
                    "Win365_Reserve_2vCPU_8GB_128GB"
                    if win365_edition == "reserve"
                    else (
                        "Win365_Enterprise_4vCPU_16GB_128GB"
                        if workload_class in ("heavy", "power")
                        else "Win365_Enterprise_2vCPU_8GB_128GB"
                    )
                )
            )
        )
        win365_sku = str(finops_comp.get("win365Sku", default_sku_display))

    pool_type = "Personal" if (target_pattern == "Personal" or is_win365) else "Pooled"
    app_group = "RemoteApp" if target_pattern == "PooledRemoteApp" else "Desktop"
    tier_label = "gpu" if target_pattern == "Gpu" else workload_class

    rule_vals = workload_tiers_rule.get("values", {})
    max_users_per_vcpu_map: dict[str, int] = rule_vals.get(
        "maxUsersPerVcpu", {"light": 6, "medium": 4, "heavy": 2, "power": 1}
    )
    target_util = float(rule_vals.get("targetUtilization", 0.80))
    min_mem_map: dict[str, float] = rule_vals.get("minMemoryGiBPerSession", {"default": 1.0, "dSeries": 1.5})

    cpu_p95 = (
        float(measured_group["cpuPerUserCores"]["p95"])
        if measured_group and measured_group.get("cpuPerUserCores") and telemetry_tier != "tier-1-config"
        else None
    )
    mem_cap_input, mem_pct_used = (
        _extract_mem_p99(measured_group)
        if telemetry_tier != "tier-1-config"
        else (None, None)
    )

    # Step 1: Select VM SKU
    if "vmSize" in pool_override:
        vm_size = pool_override["vmSize"]
    elif target_pattern == "Gpu":
        vm_size = "Standard_NV16as_v4"
    elif pool_type == "Personal":
        if (
            (cpu_p95 is not None and (cpu_p95 > 3.2 or (mem_cap_input is not None and mem_cap_input > 14.5)))
            or (telemetry_tier == "tier-1-config" and workload_class in ("heavy", "power"))
        ):
            vm_size = "Standard_D8s_v5"
        else:
            vm_size = "Standard_D4s_v5"
    else:
        # Pooled desktop or RemoteApp
        mem_per_core_ratio = (mem_cap_input / cpu_p95) if (cpu_p95 and mem_cap_input and cpu_p95 > 0) else 0.0
        if mem_per_core_ratio > 4.5 or source_pool.get("vmSize") == "Standard_E8as_v5":
            vm_size = "Standard_E8as_v5"
        else:
            vm_size = "Standard_D8s_v5"

    sku_info = VM_SKU_CATALOG.get(
        vm_size,
        {"vcpu": 8, "memoryGiB": 32, "series": "D", "gpu": False, "monthlyRetailUsd": None},
    )
    vcpu = int(sku_info["vcpu"])
    memory_gib = int(sku_info["memoryGiB"])
    series = str(sku_info["series"])

    # Step 2: Compute maxSessions and binding constraint via scripts/sizing_cost_engine/sizing.py
    users_per_vcpu_prior = int(max_users_per_vcpu_map.get(workload_class, 4))
    guidance_cap = max(1, vcpu * users_per_vcpu_prior)
    engine_bound_by = "guidance"

    if pool_type == "Personal":
        max_sessions = 1
        if cpu_p95 is not None and mem_cap_input is not None:
            usable_ram = max(1.0, float(memory_gib) - 3.0)
            cpu_frac = cpu_p95 / (vcpu * target_util)
            mem_frac = mem_cap_input / (usable_ram * target_util)
            engine_bound_by = "cpu" if cpu_frac >= mem_frac else "memory"
            bound_by = engine_bound_by
        else:
            bound_by = "guidance"
    else:
        if cpu_p95 is not None and mem_cap_input is not None:
            min_mem_floor = float(min_mem_map.get("dSeries" if series == "D" else "default", 1.0))
            eff_mem_per_user = max(mem_cap_input, min_mem_floor)
            eng_sz = size_vm_sku(
                vm_size,
                {"vcpu": vcpu, "memoryGiB": memory_gib, "gpuCount": 1 if sku_info.get("gpu") else 0},
                user_count=max(1, int(source_pool.get("assignedUserCount", 10))),
                peak_concurrent_users=max(1, int(source_pool.get("assignedUserCount", 10))),
                cpu_p95_per_user=max(0.01, cpu_p95),
                mem_p99_per_user=eff_mem_per_user,
                u_target=target_util,
                is_multisession=True,
                guidance_max_users_per_vcpu=float(users_per_vcpu_prior),
            )
            if eng_sz.get("valid"):
                max_sessions = max(1, int(eng_sz["maxSessions"]))
                engine_bound_by = str(eng_sz["boundBy"])
                bound_by = _map_bound_by_to_c14(engine_bound_by)
            else:
                max_sessions = 1
                engine_bound_by = "memory" if mem_cap_input >= cpu_p95 else "cpu"
                bound_by = engine_bound_by
        else:
            max_sessions = guidance_cap
            bound_by = "guidance"

    if "maxSessions" in pool_override:
        max_sessions = int(pool_override["maxSessions"])

    monthly_rate = sku_info["monthlyRetailUsd"]
    if is_win365:
        verified_catalog = catalog or load_verified_pricing_catalog(repo_root=repo_root)
        lookup_region = region or str(source_pool.get("location") or "eastus2")
        if lookup_region == "on-premises":
            lookup_region = "eastus2"
        w365_rate, _w365_status, _w365_region = lookup_win365_monthly_rate(
            verified_catalog,
            edition=win365_edition or "enterprise",
            sku_key=win365_sku or "2vcpu_8gb_128gb",
            cloud_env=cloud_env,
            region=lookup_region,
        )
        # Fail closed to None when unpriced (never invent hardcoded $42/$66/$41 rates).
        monthly_rate = w365_rate

    return {
        "poolType": pool_type,
        "appGroup": app_group,
        "tier": tier_label,
        "vmSize": vm_size,
        "vcpu": vcpu,
        "memoryGiB": memory_gib,
        "maxSessions": max_sessions,
        "boundBy": bound_by,
        "engineBoundBy": engine_bound_by,
        "memoryPercentileUsed": mem_pct_used,
        "monthlyRetailUsdPerHost": monthly_rate,
        "placementPlatform": placement_platform,
        "win365Mode": win365_mode,
        "win365Edition": win365_edition,
        "win365Sku": win365_sku,
    }


def _compute_pool_hosts(
    pool_type: str,
    users: int,
    peak_concurrent: int,
    max_sessions: int,
    *,
    win365_mode: str | None = None,
) -> int:
    """Compute session host count with N+1 / logon storm headroom for Pooled pools."""
    if win365_mode == "Frontline":
        return max(1, math.ceil(users / 3))
    if pool_type == "Personal":
        return max(1, users)
    base_hosts = math.ceil(max(1, peak_concurrent) / max(1, max_sessions))
    storm_headroom = max(1, math.ceil(base_hosts * 0.10))
    return max(2, base_hosts + storm_headroom)


def _split_pool_into_shards(
    source_pool: dict[str, Any],
    measured_group: dict[str, Any] | None,
    analyzed_pool: dict[str, Any],
    sizing: dict[str, Any],
    region: str,
    region_evidence: list[str],
    region_alternatives: list[dict[str, Any]],
    *,
    max_hosts_per_pool: int = DEFAULT_MAX_HOSTS_PER_POOL,
    max_sessions_per_pool: int = DEFAULT_MAX_SESSIONS_PER_POOL,
    max_users_per_stamp: int = DEFAULT_MAX_USERS_PER_STAMP,
    default_profile_gib: float = 30.0,
) -> list[dict[str, Any]]:
    """Split a pool exceeding host, session, or stamp user ceilings into evenly sized sibling shards."""
    total_users = max(5, int(source_pool.get("assignedUserCount", 10)))
    if measured_group and measured_group.get("peakConcurrency") is not None:
        total_peak = max(1, int(measured_group["peakConcurrency"]))
    else:
        total_peak = max(1, round(total_users * 0.80))

    total_hosts_unsplit = _compute_pool_hosts(
        sizing["poolType"],
        total_users,
        total_peak,
        sizing["maxSessions"],
        win365_mode=sizing.get("win365Mode"),
    )

    k_hosts = math.ceil(total_hosts_unsplit / max_hosts_per_pool)
    k_sessions = math.ceil(total_peak / max_sessions_per_pool)
    k_users = math.ceil(total_users / max_users_per_stamp)
    num_shards = max(1, k_hosts, k_sessions, k_users)

    profile_p95_gib = (
        float(measured_group["profileSizeGiB"]["p95"])
        if measured_group and measured_group.get("profileSizeGiB")
        else default_profile_gib
    )
    steady_iops_p95 = (
        float(measured_group["steadyStateIopsPerUser"]["p95"])
        if measured_group and measured_group.get("steadyStateIopsPerUser")
        else 18.0
    )
    storm_iops_p95 = (
        float(measured_group["logonStormIopsPerUser"]["p95"])
        if measured_group and measured_group.get("logonStormIopsPerUser")
        else 65.0
    )

    shards: list[dict[str, Any]] = []
    users_remaining = total_users
    peak_remaining = total_peak

    for shard_idx in range(num_shards):
        shards_left = num_shards - shard_idx
        shard_users = max(5, math.ceil(users_remaining / shards_left))
        shard_peak = max(1, math.ceil(peak_remaining / shards_left))
        users_remaining = max(0, users_remaining - shard_users)
        peak_remaining = max(0, peak_remaining - shard_peak)

        shard_hosts = min(
            max_hosts_per_pool,
            _compute_pool_hosts(
                sizing["poolType"],
                shard_users,
                shard_peak,
                sizing["maxSessions"],
                win365_mode=sizing.get("win365Mode"),
            ),
        )

        # Profile capacity (1.25x ONCE, Wave 1 spec §6.1) and true peak storm IOPS via sizing.py.
        storage_sz = size_profile_storage(
            user_count=shard_users,
            peak_concurrent_users=shard_peak,
            profile_p95_gib=profile_p95_gib,
            steady_iops_p95=steady_iops_p95,
            storm_iops_p95=storm_iops_p95,
            share_cap_gib=AZURE_FILES_PACK_CAPACITY_GIB,
        )
        raw_quota_gib = int(storage_sz["requiredGiB"])
        quota_gib = max(100, min(AZURE_FILES_PACK_CAPACITY_GIB, raw_quota_gib))

        # Bind tier ceiling & storage-storm-clip gate to TRUE peak storm IOPS (not blended average).
        raw_peak_storm_iops = int(storage_sz["peakStormIops"])
        peak_iops = max(10, min(AZURE_FILES_PACK_PEAK_IOPS, raw_peak_storm_iops))
        storage_ux_gate = evaluate_ux_gate(
            peak_storm_iops=raw_peak_storm_iops,
            target_storage_max_iops=AZURE_FILES_MAX_PEAK_IOPS,
        )

        shards.append(
            {
                "sourcePoolIds": [source_pool["id"]],
                "personaIndex": analyzed_pool["personaIndex"],
                "personaId": analyzed_pool["personaId"],
                "overlays": list(analyzed_pool.get("overlays", [])),
                "migrationStrategy": analyzed_pool["migrationStrategy"],
                "adToEntraStatus": analyzed_pool["adToEntraStatus"],
                "placementPlatform": sizing.get("placementPlatform", "lz-cloudnative"),
                "targetPattern": analyzed_pool.get("targetPattern", "PooledDesktop"),
                "win365Mode": sizing.get("win365Mode"),
                "win365Edition": sizing.get("win365Edition"),
                "win365Sku": sizing.get("win365Sku"),
                "region": region,
                "regionEvidence": region_evidence,
                "regionAlternatives": region_alternatives,
                "type": sizing["poolType"],
                "appGroup": sizing["appGroup"],
                "tier": sizing["tier"],
                "users": shard_users,
                "peakConcurrent": shard_peak,
                "vmSize": sizing["vmSize"],
                "vcpu": sizing["vcpu"],
                "memoryGiB": sizing["memoryGiB"],
                "maxSessions": sizing["maxSessions"],
                "hosts": shard_hosts,
                "boundBy": sizing["boundBy"],
                "engineBoundBy": sizing.get("engineBoundBy", sizing["boundBy"]),
                "memoryPercentileUsed": sizing.get("memoryPercentileUsed"),
                "profileQuotaGiB": quota_gib,
                "profilePackingFactor": PROFILE_PACKING_FACTOR,
                "estimatedPeakIops": peak_iops,
                "rawPeakStormIops": raw_peak_storm_iops,
                "monthlyAvgIops": float(storage_sz["monthlyAvgIops"]),
                "storageUxGate": storage_ux_gate,
                "monthlyRetailUsdPerHost": sizing["monthlyRetailUsdPerHost"],
                "apps": analyzed_pool["apps"],
                "confidence": analyzed_pool["confidence"],
            }
        )

    return shards


def _pack_profile_shares_for_stamp(
    stamp_pools: list[dict[str, Any]],
    share_counter_start: int,
) -> tuple[list[dict[str, Any]], int]:
    """Bin-pack a stamp's host pools into Premium Azure Files shares within 80% of 100 TiB and 100k IOPS."""
    shares: list[dict[str, Any]] = []
    next_share_num = share_counter_start

    for hp in stamp_pools:
        needed_gib = int(hp["profileQuotaGiB"])
        needed_iops = int(hp["estimatedPeakIops"])

        placed_share: dict[str, Any] | None = None
        for share in shares:
            if (
                share["quotaGiB"] + needed_gib <= AZURE_FILES_PACK_CAPACITY_GIB
                and share["estimatedPeakIops"] + needed_iops <= AZURE_FILES_PACK_PEAK_IOPS
            ):
                placed_share = share
                break

        if placed_share is None:
            share_id = f"st-target-{next_share_num:02d}"
            next_share_num += 1
            placed_share = {
                "id": share_id,
                "quotaGiB": max(100, needed_gib),
                "estimatedPeakIops": needed_iops,
                "assignedPools": [hp["id"]],
            }
            shares.append(placed_share)
        else:
            placed_share["quotaGiB"] += needed_gib
            placed_share["estimatedPeakIops"] += needed_iops
            placed_share["assignedPools"].append(hp["id"])

        hp["profileShareId"] = placed_share["id"]

    return shares, next_share_num


def _check_v1_capabilities(
    v1_manifest: dict[str, Any],
    capabilities: dict[str, Any],
) -> list[str]:
    """Evaluate an avd-target-state/v1 manifest against pinned target-state-capabilities.json and return gaps."""
    gaps: list[str] = []

    allowed_identity = set(capabilities.get("identity", ["EntraOnly"]))
    if v1_manifest["identity"]["value"] not in allowed_identity:
        gaps.append(f"identity.{v1_manifest['identity']['value']}")

    allowed_network = set(capabilities.get("network", ["Standalone"]))
    if v1_manifest["network"]["value"] not in allowed_network:
        gaps.append(f"network.{v1_manifest['network']['value']}")

    max_pools = int(capabilities.get("hostPoolsPerLandingZone", 1))
    host_pools = v1_manifest.get("hostPools", [])
    if len(host_pools) > max_pools:
        gaps.append("hostPools.count")

    allowed_types = set(capabilities.get("hostPoolTypes", ["Pooled"]))
    allowed_app_groups = set(capabilities.get("appGroups", ["Desktop"]))
    unsupported_vm_pat = capabilities.get("unsupportedVmSizePattern", "^Standard_N")
    max_hosts = int(capabilities.get("maxHosts", 200))
    max_sessions = int(capabilities.get("maxSessions", 1000))

    for hp in host_pools:
        hp_type = hp["type"]["value"]
        if hp_type not in allowed_types and f"hostPool.type.{hp_type}" not in gaps:
            gaps.append(f"hostPool.type.{hp_type}")

        ag_val = hp["appGroup"]["value"]
        if ag_val not in allowed_app_groups and f"hostPool.appGroup.{ag_val}" not in gaps:
            gaps.append(f"hostPool.appGroup.{ag_val}")

        vm_val = hp["vmSize"]["value"]
        if re.match(unsupported_vm_pat, vm_val) and "hostPool.vmSize.gpu" not in gaps:
            gaps.append("hostPool.vmSize.gpu")

        if int(hp["hosts"]["value"]) > max_hosts and "hostPool.hosts.maxHosts" not in gaps:
            gaps.append("hostPool.hosts.maxHosts")

        if int(hp["maxSessions"]["value"]) > max_sessions and "hostPool.maxSessions.ceiling" not in gaps:
            gaps.append("hostPool.maxSessions.ceiling")

    return gaps


def _build_v1_manifest(
    *,
    estate_id: str,
    engagement_id: str,
    generated_utc: str,
    brain_commit: str,
    lz_commit: str,
    fact_register_version: int,
    telemetry_tier: str,
    c11_generated_utc: str | None,
    forensic_window_end: str | None,
    quality_verdict: str,
    identity_val: str,
    region_val: str,
    region_evidence: list[str],
    region_alternatives: list[dict[str, Any]],
    network_val: str,
    working_hours: dict[str, Any],
    shards: list[dict[str, Any]],
    capabilities: dict[str, Any],
    repo_root: pathlib.Path | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """Build and validate an avd-target-state/v1 manifest from a list of pool shards."""
    has_forensic = telemetry_tier in ("tier-2-insights", "tier-3-external")
    sizing_conf = "high" if has_forensic else "low"
    identity_conf = "high" if telemetry_tier == "tier-3-external" else ("medium" if has_forensic else "low")

    tz_win = _to_windows_timezone(str(working_hours.get("timeZone", "America/Chicago")))
    ramp_up = str(working_hours.get("start", "08:00"))
    peak_clock = "09:00" if ramp_up != "09:00" else "10:00"
    ramp_down = str(working_hours.get("end", "18:00"))

    v1_pools: list[dict[str, Any]] = []
    low_confidence_pointers: list[str] = []
    total_monthly_cost = 0.0
    unmatched_lines = 0

    for idx, sh in enumerate(shards[:50], start=1):
        pool_id_v1 = f"tp-{idx:02d}"
        replaces = [sp_id for sp_id in sh["sourcePoolIds"] if re.match(r"^hp-[0-9a-f]{8}$", sp_id)]
        hp_suffix = f"@{replaces[0]}" if replaces else ""

        if has_forensic:
            sizing_ev = [
                "c12.group.perUser.p95CpuPercentOfCore",
                "c12.group.perUser.p95MemoryMiB",
            ]
            hosts_ev = ["c12.group.concurrency.peak", "c12.group.users"]
            profile_ev = ["c12.group.profile.p95SizeGiB", "c12.group.users"]
            type_ev = ["c12.group.users", f"c11.hostPool.type{hp_suffix}"]
            ag_ev = ["c12.group.apps.catalog", f"c11.hostPool.preferredAppGroupType{hp_suffix}"]
        else:
            sizing_ev = [f"c11.hostPool.type{hp_suffix}"]
            hosts_ev = ["c11.hostPool.count"]
            profile_ev = ["c11.storage.count"]
            type_ev = [f"c11.hostPool.type{hp_suffix}"]
            ag_ev = [f"c11.hostPool.preferredAppGroupType{hp_suffix}"]

        host_rate = sh["monthlyRetailUsdPerHost"]
        if host_rate is None:
            unmatched_lines += 1
            pool_monthly = 0.0
        else:
            compute_cost = float(sh["hosts"]) * float(host_rate)
            storage_cost = float(sh["profileQuotaGiB"]) * PREMIUM_FILES_USD_PER_GIB_MONTH
            pool_monthly = round(compute_cost + storage_cost, 2)
        total_monthly_cost = round(total_monthly_cost + pool_monthly, 2)

        apps_block: dict[str, Any] = {
            "image": list(sh["apps"]["image"]),
            "appAttach": list(sh["apps"]["appAttach"]),
            "unknown": int(sh["apps"]["unknown"]),
        }
        if sh["apps"].get("remoteApp"):
            apps_block["remoteApp"] = list(sh["apps"]["remoteApp"])

        pool_idx_zero = idx - 1
        if sizing_conf == "low":
            low_confidence_pointers.extend(
                [
                    f"/hostPools/{pool_idx_zero}/vmSize",
                    f"/hostPools/{pool_idx_zero}/maxSessions",
                    f"/hostPools/{pool_idx_zero}/hosts",
                    f"/hostPools/{pool_idx_zero}/profileQuotaGiB",
                ]
            )

        v1_pools.append(
            {
                "id": pool_id_v1,
                "persona": sh["personaIndex"],
                "replaces": replaces,
                "type": {
                    "value": sh["type"],
                    "evidence": type_ev,
                    "confidence": "high",
                },
                "appGroup": {
                    "value": sh["appGroup"],
                    "evidence": ag_ev,
                    "confidence": "high",
                },
                "tier": sh["tier"],
                "users": int(sh["users"]),
                "peakConcurrent": int(sh["peakConcurrent"]),
                "vmSize": {
                    "value": sh["vmSize"],
                    "rule": "workload-tiers@v1",
                    "boundBy": sh["boundBy"],
                    "evidence": sizing_ev,
                    "confidence": sizing_conf,
                },
                "maxSessions": {
                    "value": int(sh["maxSessions"]),
                    "rule": "workload-tiers@v1",
                    "boundBy": sh["boundBy"],
                    "evidence": sizing_ev,
                    "confidence": sizing_conf,
                },
                "hosts": {
                    "value": int(sh["hosts"]),
                    "rule": "workload-tiers@v1",
                    "evidence": hosts_ev,
                    "confidence": sizing_conf,
                },
                "power": {
                    "value": {
                        "startVmOnConnect": True,
                        "autoShutdownTime": ramp_down if sh["type"] == "Personal" else "none",
                    },
                    "evidence": ["intake.workingHours"],
                    "confidence": "high",
                },
                "profileQuotaGiB": {
                    "value": int(sh["profileQuotaGiB"]),
                    "evidence": profile_ev,
                    "confidence": sizing_conf,
                },
                "monthlyEstimate": pool_monthly,
                "scaling": {
                    "timeZone": tz_win,
                    "rampUp": ramp_up,
                    "peak": peak_clock,
                    "rampDown": ramp_down,
                },
                "apps": apps_block,
            }
        )

    if identity_conf == "low":
        low_confidence_pointers.insert(0, "/identity")

    region_decision: dict[str, Any] = {
        "value": region_val,
        "evidence": region_evidence,
        "confidence": "high" if has_forensic else "medium",
    }
    if region_alternatives:
        region_decision["alternatives"] = region_alternatives[:6]

    manifest_v1: dict[str, Any] = {
        "schema": "avd-target-state/v1",
        "estate": estate_id,
        "engagement": engagement_id,
        "generatedUtc": generated_utc,
        "producer": {"name": "avdmf", "version": "0.1.0"},
        "pins": {
            "brainCommit": brain_commit,
            "factRegister": fact_register_version,
        },
        "evidence": {
            "currentState": c11_generated_utc,
            "forensicWindowEnd": forensic_window_end,
            "quality": quality_verdict,
        },
        "target": {
            "renderer": "lz-cloudnative" if identity_val == "EntraOnly" else "avd-lza",
            "rendererCommit": lz_commit,
            "gaps": [],
        },
        "identity": {
            "value": identity_val,
            "evidence": ["intake.identityConstraints", "c11.hostPool.sessionHosts.entraJoined"],
            "confidence": identity_conf,
        },
        "region": region_decision,
        "network": {
            "value": network_val,
            "evidence": ["intake.existingHub", "c11.network.virtualNetworks"],
            "confidence": "high",
        },
        "hostPools": v1_pools,
        "profiles": {
            "type": "FSLogix",
            "storage": "AzureFilesPremium",
        },
        "cost": {
            "monthlyEstimate": total_monthly_cost,
            "currency": "USD",
            "unmatchedLines": unmatched_lines,
        },
    }

    manifest_v1["target"]["gaps"] = _check_v1_capabilities(manifest_v1, capabilities)
    validate_contract(manifest_v1, "avd-target-state/v1", repo_root=repo_root)
    return manifest_v1, low_confidence_pointers


def _write_manifest_and_approval(
    manifest: dict[str, Any],
    manifest_path: pathlib.Path,
    approval_path: pathlib.Path,
    *,
    approved_utc: str,
    low_confidence_pointers: list[str],
    repo_root: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Serialize ``manifest`` with LF line endings, compute its SHA-256, and write its ``avd-target-approval/v1`` file."""
    manifest_bytes = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    manifest_path.write_bytes(manifest_bytes)
    manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()

    approval: dict[str, Any] = {
        "schema": "avd-target-approval/v1",
        "manifestSha256": manifest_sha,
        "approvedUtc": approved_utc,
        "acceptLowConfidence": sorted(set(low_confidence_pointers)),
    }
    validate_contract(approval, "avd-target-approval/v1", repo_root=repo_root)
    approval_bytes = (json.dumps(approval, indent=2) + "\n").encode("utf-8")
    approval_path.write_bytes(approval_bytes)
    return approval


def design_target_state(
    engagement_dir: pathlib.Path,
    *,
    max_hosts_per_pool: int = DEFAULT_MAX_HOSTS_PER_POOL,
    max_sessions_per_pool: int = DEFAULT_MAX_SESSIONS_PER_POOL,
    max_hosts_per_stamp: int = DEFAULT_MAX_HOSTS_PER_STAMP,
    evaluation_date: str | None = None,
    repo_root: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Run Stage 4 (SHARD & DESIGN) to produce multi-stamp v1.1 and single-pool v1 C14 manifests and approvals."""
    effective_eval_date = resolve_evaluation_date(evaluation_date)

    model_path = engagement_dir / "estate-model.json"
    if not model_path.exists():
        model = join_estate_model(engagement_dir, evaluation_date=effective_eval_date)
    else:
        model = json.loads(model_path.read_text(encoding="utf-8"))
        if not cached_evaluation_date_matches(model, effective_eval_date):
            model = join_estate_model(engagement_dir, evaluation_date=effective_eval_date)

    gate_path = engagement_dir / "gate-report.json"
    if not gate_path.exists():
        run_decision_gate(engagement_dir, repo_root=repo_root)

    analysis_path = engagement_dir / "analysis-report.json"
    if not analysis_path.exists():
        analysis = analyze_estate(engagement_dir, evaluation_date=effective_eval_date, repo_root=repo_root)
    else:
        analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
        if not cached_evaluation_date_matches(analysis, effective_eval_date):
            analysis = analyze_estate(engagement_dir, evaluation_date=effective_eval_date, repo_root=repo_root)

    overrides: dict[str, Any] = {}
    overrides_path = engagement_dir / "overrides.json"
    if overrides_path.exists():
        overrides = json.loads(overrides_path.read_text(encoding="utf-8"))

    baselines = load_baselines(repo_root=repo_root)
    workload_tiers = load_workload_tiers(repo_root=repo_root)
    capabilities = load_landing_zone_capabilities(repo_root=repo_root)
    deps = load_dependencies(repo_root=repo_root)

    assess_commit = deps["repositories"]["avd-assess"]["commit"]
    brain_commit = deps["repositories"]["avd-second-brain"]["commit"]
    lz_commit = deps["repositories"]["avd-landing-zone"]["commit"]

    estate_id = model["estate"]
    intake = model["intake"]
    telemetry_tier = model["telemetryTier"]
    generated_utc = "2026-10-27T12:00:00Z"

    answered_ym = str(intake.get("answeredOn", "2026-10-27"))[:7]
    engagement_id = f"eng-{answered_ym}-{estate_id[-4:]}"

    max_users_per_stamp = int(
        overrides.get(
            "stampMaxUsers",
            intake.get("extensions", {}).get("avdmf", {}).get("stampMaxUsers", DEFAULT_MAX_USERS_PER_STAMP),
        )
    )

    pools_by_id = {sp["id"]: sp for sp in model.get("sourcePools", [])}
    groups_by_pool = {mg["sourcePoolId"]: mg for mg in model.get("measuredGroups", [])}
    pricing_catalog = load_verified_pricing_catalog(repo_root=repo_root)
    cloud_env = str(intake.get("cloudEnvironment", "commercial"))

    # Stage 4a: Size and split each source pool into target pool shards
    all_shards: list[dict[str, Any]] = []
    for ap in analysis.get("pools", []):
        if ap.get("targetPattern") == "OutOfScope":
            continue
        sp_id = ap["sourcePoolId"]
        sp = pools_by_id[sp_id]
        mg = groups_by_pool.get(sp_id)
        pool_override = overrides.get("pools", {}).get(sp_id, {})

        region, reg_ev, reg_alts = select_region(
            sp,
            mg,
            intake,
            ap["migrationStrategy"],
        )
        if "region" in pool_override:
            region = pool_override["region"]

        sizing = size_pool_vm_and_sessions(
            sp,
            mg,
            ap,
            workload_tiers,
            baselines,
            telemetry_tier,
            pool_override=pool_override,
            catalog=pricing_catalog,
            region=region,
            cloud_env=cloud_env,
            repo_root=repo_root,
        )

        shards = _split_pool_into_shards(
            sp,
            mg,
            ap,
            sizing,
            region,
            reg_ev,
            reg_alts,
            max_hosts_per_pool=max_hosts_per_pool,
            max_sessions_per_pool=max_sessions_per_pool,
            max_users_per_stamp=max_users_per_stamp,
        )
        all_shards.extend(shards)

    # Assign sequential target pool IDs (tp-01 .. tp-NN)
    for idx, sh in enumerate(all_shards, start=1):
        sh["id"] = f"tp-{idx:02d}"

    # Stage 4b & 4c: Pack shards into subscription stamps by (region, identity) and blast-radius/user caps
    network_mode = "Standalone" if intake.get("existingHub") == "none" else "HubPeered"
    stamps: list[dict[str, Any]] = []
    next_share_num = 1

    for sh in all_shards:
        stamp_identity = (
            "HybridAd"
            if sh["adToEntraStatus"] == "Blocked (Requires AD DS)"
            else "EntraOnly"
        )
        sh_renderer = str(sh.get("placementPlatform", "lz-cloudnative"))
        if stamp_identity == "HybridAd" and sh_renderer == "lz-cloudnative":
            sh_renderer = "lza-hybrid"

        placed_stamp: dict[str, Any] | None = None
        for st in stamps:
            if (
                st["region"] == sh["region"]
                and st["identity"] == stamp_identity
                and st["renderer"] == sh_renderer
                and st["totalUsers"] + sh["users"] <= max_users_per_stamp
                and st["totalHosts"] + sh["hosts"] <= max_hosts_per_stamp
            ):
                placed_stamp = st
                break

        if placed_stamp is None:
            stamp_id = f"stamp-{len(stamps) + 1:02d}"
            placed_stamp = {
                "id": stamp_id,
                "renderer": sh_renderer,
                "region": sh["region"],
                "identity": stamp_identity,
                "networkMode": network_mode,
                "totalUsers": 0,
                "totalHosts": 0,
                "_rawPools": [],
            }
            stamps.append(placed_stamp)

        placed_stamp["totalUsers"] += int(sh["users"])
        placed_stamp["totalHosts"] += int(sh["hosts"])
        placed_stamp["_rawPools"].append(sh)

    # Pack profile shares inside each stamp and finalize stamp hostPool payloads
    total_monthly_usd = 0.0
    unmatched_cost_lines = 0
    low_conf_pointers_v11: list[str] = []

    for s_idx, st in enumerate(stamps):
        raw_pools: list[dict[str, Any]] = st.pop("_rawPools")
        shares, next_share_num = _pack_profile_shares_for_stamp(raw_pools, next_share_num)
        st["profileShares"] = shares

        files_rate = _lookup_region_files_v1_rate(pricing_catalog, st["region"], cloud_env=cloud_env)
        for sh in shares:
            if files_rate is None:
                unmatched_cost_lines += 1
            else:
                total_monthly_usd = round(
                    total_monthly_usd + float(sh["quotaGiB"]) * files_rate,
                    2,
                )

        if st["renderer"] == "azure-local-hci":
            existing_nodes = int(overrides.get("hciExistingNodes", 0))
            total_vcpus = sum(int(rp["hosts"]) * int(rp["vcpu"]) for rp in raw_pools)
            total_mem_gib = sum(int(rp["hosts"]) * int(rp.get("memoryGiB", 32)) for rp in raw_pools)
            # 32 physical cores per node (64 vCPUs at 2:1 oversubscription), 512 GiB RAM per node (440 GiB usable) + N-1 reserve
            active_nodes = max(1, math.ceil(total_vcpus / 64), math.ceil(total_mem_gib / 440))
            required_nodes = max(2, active_nodes + 1)
            add_nodes = max(0, required_nodes - existing_nodes)
            raw_storage_gib = sum(int(sh["quotaGiB"]) for sh in shares) + int(st["totalHosts"]) * 128
            s2d_tib = round(max(4.0, raw_storage_gib * 3.0 / 1024.0), 2)
            st["hciClusterBom"] = {
                "existingNodes": existing_nodes,
                "requiredNodes": required_nodes,
                "additionalNodesNeeded": add_nodes,
                "nodePhysicalCores": 32,
                "nodeMemoryGiB": 512,
                "s2dStorageTiB": s2d_tib,
            }

        v11_pools: list[dict[str, Any]] = []
        for p_idx, rp in enumerate(raw_pools):
            if rp["monthlyRetailUsdPerHost"] is None:
                unmatched_cost_lines += 1
            else:
                total_monthly_usd = round(
                    total_monthly_usd + float(rp["hosts"]) * float(rp["monthlyRetailUsdPerHost"]),
                    2,
                )

            if rp["confidence"] == "low":
                low_conf_pointers_v11.append(f"/stamps/{s_idx}/hostPools/{p_idx}")

            pool_entry: dict[str, Any] = {
                "id": rp["id"],
                "sourcePoolIds": rp["sourcePoolIds"],
                "personaId": rp["personaId"],
                "migrationStrategy": rp["migrationStrategy"],
                "placementPlatform": st["renderer"],
                "type": rp["type"],
                "appGroup": rp["appGroup"],
                "vmSize": rp["vmSize"],
                "maxSessions": int(rp["maxSessions"]),
                "hosts": int(rp["hosts"]),
                "boundBy": rp["boundBy"],
                "profileShareId": rp["profileShareId"],
                "confidence": rp["confidence"],
            }
            if rp.get("win365Mode"):
                pool_entry["win365Mode"] = rp["win365Mode"]
            if rp.get("win365Sku"):
                pool_entry["win365Sku"] = rp["win365Sku"]
            if rp.get("overlays"):
                pool_entry["overlays"] = list(rp["overlays"])
            v11_pools.append(pool_entry)

        st["hostPools"] = v11_pools

    c11_utc = (
        model["c11"]["generatedUtc"]
        if model.get("c11") and model["c11"].get("generatedUtc")
        else generated_utc
    )
    evidence_v11: dict[str, Any] = {
        "telemetryTier": telemetry_tier,
        "c11GeneratedUtc": c11_utc,
    }
    if telemetry_tier in ("tier-2-insights", "tier-3-external"):
        evidence_v11["measuredUsageGeneratedUtc"] = generated_utc

    manifest_v11: dict[str, Any] = {
        "schema": "avd-target-state/v1.1",
        "estate": estate_id,
        "engagement": engagement_id,
        "generatedUtc": generated_utc,
        "evaluationDate": effective_eval_date,
        "producer": {"name": "avdmf", "version": "0.1.0"},
        "pins": {
            "assessCommit": assess_commit,
            "brainCommit": brain_commit,
            "landingZoneCommit": lz_commit,
            "factRegisterVersion": 1,
        },
        "evidence": evidence_v11,
        "stamps": stamps,
        "cost": {
            "currency": "USD",
            "monthlyTotal": total_monthly_usd,
            "unmatchedLines": unmatched_cost_lines,
        },
    }
    validate_contract(manifest_v11, "avd-target-state/v1.1", repo_root=repo_root)

    manifest_path = engagement_dir / "manifest.json"
    approval_path = engagement_dir / "manifest.approval.json"
    approval_v11 = _write_manifest_and_approval(
        manifest_v11,
        manifest_path,
        approval_path,
        approved_utc=generated_utc,
        low_confidence_pointers=low_conf_pointers_v11,
        repo_root=repo_root,
    )

    # Also emit avd-target-state/v1 manifests:
    # 1. For every stamp that has 1 pooled desktop pool, emit a single-pool v1 manifest.
    # 2. Emit target-state-v1.json (+ target-state-v1.approval.json) at the engagement root.
    forensic_window_end = (
        model["measuredGate"]["windowEnd"]
        if model.get("measuredGate") and telemetry_tier in ("tier-2-insights", "tier-3-external")
        else None
    )
    quality_verdict = (
        "pass"
        if model.get("measuredGate") and model["measuredGate"].get("passed") and telemetry_tier != "tier-1-config"
        else "low-confidence"
    )
    shards_by_id = {sh["id"]: sh for sh in all_shards}

    single_pool_v1_manifests: dict[str, dict[str, Any]] = {}
    for st in stamps:
        if (
            len(st["hostPools"]) == 1
            and st["hostPools"][0]["type"] == "Pooled"
            and st["hostPools"][0]["appGroup"] == "Desktop"
        ):
            sh_obj = shards_by_id[st["hostPools"][0]["id"]]
            id_v1 = "EntraOnly" if st["identity"] == "EntraOnly" else "HybridADDS"
            v1_doc, low_ptrs = _build_v1_manifest(
                estate_id=estate_id,
                engagement_id=engagement_id,
                generated_utc=generated_utc,
                brain_commit=brain_commit,
                lz_commit=lz_commit,
                fact_register_version=1,
                telemetry_tier=telemetry_tier,
                c11_generated_utc=c11_utc,
                forensic_window_end=forensic_window_end,
                quality_verdict=quality_verdict,
                identity_val=id_v1,
                region_val=st["region"],
                region_evidence=sh_obj["regionEvidence"],
                region_alternatives=sh_obj["regionAlternatives"],
                network_val=st["networkMode"],
                working_hours=intake.get("workingHours", {}),
                shards=[sh_obj],
                capabilities=capabilities,
                repo_root=repo_root,
            )
            st_v1_path = engagement_dir / f"{st['id']}-target-state-v1.json"
            st_v1_app_path = engagement_dir / f"{st['id']}-target-state-v1.approval.json"
            _write_manifest_and_approval(
                v1_doc,
                st_v1_path,
                st_v1_app_path,
                approved_utc=generated_utc,
                low_confidence_pointers=low_ptrs,
                repo_root=repo_root,
            )
            single_pool_v1_manifests[st["id"]] = v1_doc

    # Write engagement-level target-state-v1.json (single-pool when stamp-01 is single-pool, else full v1 view)
    primary_shard = all_shards[0]
    primary_id_v1 = "EntraOnly" if stamps[0]["identity"] == "EntraOnly" else "HybridADDS"
    root_v1_doc, root_low_ptrs = _build_v1_manifest(
        estate_id=estate_id,
        engagement_id=engagement_id,
        generated_utc=generated_utc,
        brain_commit=brain_commit,
        lz_commit=lz_commit,
        fact_register_version=1,
        telemetry_tier=telemetry_tier,
        c11_generated_utc=c11_utc,
        forensic_window_end=forensic_window_end,
        quality_verdict=quality_verdict,
        identity_val=primary_id_v1,
        region_val=stamps[0]["region"],
        region_evidence=primary_shard["regionEvidence"],
        region_alternatives=primary_shard["regionAlternatives"],
        network_val=network_mode,
        working_hours=intake.get("workingHours", {}),
        shards=all_shards,
        capabilities=capabilities,
        repo_root=repo_root,
    )
    _write_manifest_and_approval(
        root_v1_doc,
        engagement_dir / "target-state-v1.json",
        engagement_dir / "target-state-v1.approval.json",
        approved_utc=generated_utc,
        low_confidence_pointers=root_low_ptrs,
        repo_root=repo_root,
    )

    # Emit additive zero-GUID handoff bundles via scripts/sizing_cost_engine/handoffs.py
    handoffs_list: list[dict[str, Any]] = []
    for st in stamps:
        for hp in st["hostPools"]:
            sh_obj = shards_by_id[hp["id"]]
            sp_obj = pools_by_id[sh_obj["sourcePoolIds"][0]]
            pool_override = overrides.get("pools", {}).get(sp_obj["id"], {})
            placement_target = map_placement_to_target(
                sp_obj,
                st["renderer"],
                str(sh_obj.get("targetPattern", "PooledDesktop")),
                win365_edition=sh_obj.get("win365Edition"),
                pool_override=pool_override,
            )
            if placement_target == "retain-physical-pc":
                bundle = build_retain_local_handoff(hp["id"], reason="retain-physical-pc")
            elif placement_target in ("azure-local", "avd-hybrid"):
                bundle = build_byo_deployer_handoff(
                    hp["id"],
                    placement_target,
                    {
                        "status": (
                            "priced"
                            if sh_obj["monthlyRetailUsdPerHost"] is not None
                            else "partial-quote-required"
                        )
                    },
                    cloud_env,
                )
            elif st["renderer"] == "windows-365":
                ed_key = normalize_win365_edition(sh_obj.get("win365Edition") or "enterprise")
                handoff_ed = WIN365_HANDOFF_EDITION_MAP.get(ed_key, "enterprise")
                bundle = build_win365_handoff(
                    handoff_ed,
                    str(sh_obj.get("win365Sku") or "2vcpu_8gb_128gb"),
                    user_count=int(sh_obj["users"]),
                    peak_concurrent_users=int(sh_obj["peakConcurrent"]),
                    physical_pc_fleet=int(sh_obj["users"]),
                    expected_concurrent_failure_pct=0.10 if handoff_ed == "reserve" else 0.0,
                    cloud_env=cloud_env,
                    region=st["region"],
                    network_mode=str(pool_override.get("win365NetworkMode", "mhn")),
                )
            else:
                bundle = build_deploy_config_seed(
                    hp["id"],
                    {
                        "target": placement_target,
                        "sizing": {
                            "sku": sh_obj["vmSize"],
                            "hosts": int(sh_obj["hosts"]),
                            "maxSessions": int(sh_obj["maxSessions"]),
                        },
                        "osDisk": {"diskType": "managed", "sku": "P10_LRS"},
                    },
                    st["region"],
                    cloud_env,
                )
            assert_clean_payload(bundle, context=f"handoff:{hp['id']}")
            handoffs_list.append(
                {
                    "targetPoolId": hp["id"],
                    "stampId": st["id"],
                    "placementTarget": placement_target,
                    "handoff": bundle,
                }
            )

    handoffs_doc: dict[str, Any] = {
        "schema": "avdmf-handoffs/v1",
        "estate": estate_id,
        "engagement": engagement_id,
        "evaluationDate": effective_eval_date,
        "catalogSha256": pricing_catalog.get("_catalogSha256"),
        "packingFactorApplied": PROFILE_PACKING_FACTOR,
        "entries": handoffs_list,
    }
    assert_clean_payload(handoffs_doc, context="avdmf-handoffs/v1")
    (engagement_dir / "handoffs.json").write_text(
        json.dumps(handoffs_doc, indent=2) + "\n", encoding="utf-8"
    )

    return {
        "manifest": manifest_v11,
        "approval": approval_v11,
        "targetStateV1": root_v1_doc,
        "singlePoolStampManifestsV1": single_pool_v1_manifests,
        "handoffs": handoffs_doc,
    }
