"""Deterministic State & Simulation Digital Twin (Tier A, $0 Azure spend).

Loads redacted C11 (avd-current-state-facts/v1), C25 (avd-benchmark-result/v1),
and C27 (avd-measured-usage/v1) snapshots to run offline capacity, host-drain,
and tp-01 logon-storm envelope simulations.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

from .redaction import validate_contract_redaction

PROVABLE_IN_STATE_TWIN = "provable-in-state-twin"
REQUIRES_EPHEMERAL_TWIN = "requires-ephemeral-twin"

C11_TTL_DAYS = 7
C27_TTL_DAYS = 30
C25_TTL_DAYS = 180

# Aligned with avd-assess baselines.yaml and docs/formal-validation-math-spec.md section 3.4 #4.
IDEAL_RTT_P95_MS = 100.0
MAX_RTT_P95_MS = 150.0
DEFAULT_MEMORY_HEADROOM_RATIO = 0.60
OPT_IN_MEMORY_HEADROOM_RATIO = 0.85
MIN_MULTISESSION_VCPU = 4


def _parse_utc(ts: str) -> datetime:
    if len(ts) == 10 and ts[4] == "-" and ts[7] == "-":
        return datetime.strptime(ts, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    if ts.endswith("Z"):
        ts = ts[:-1] + "+00:00"
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def assess_freshness(
    c11: dict[str, Any],
    c25: dict[str, Any],
    c27: dict[str, Any],
    now_utc: datetime | None = None,
    c11_ttl_days: int = C11_TTL_DAYS,
    c27_ttl_days: int = C27_TTL_DAYS,
    c25_ttl_days: int = C25_TTL_DAYS,
) -> dict[str, Any]:
    """Enforce freshness TTLs across C11, C25, and C27 inputs."""
    ref = now_utc or datetime.now(timezone.utc)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)

    c11_age_days = (ref - _parse_utc(c11["generatedUtc"])).total_seconds() / 86400.0
    c27_age_days = (ref - _parse_utc(c27["generatedUtc"])).total_seconds() / 86400.0
    c25_age_days = (ref - _parse_utc(c25["date"])).total_seconds() / 86400.0

    stale_sources: list[str] = []
    if c11_age_days > c11_ttl_days:
        stale_sources.append("C11")
    if c27_age_days > c27_ttl_days:
        stale_sources.append("C27")
    if c25_age_days > c25_ttl_days:
        stale_sources.append("C25")

    stale = len(stale_sources) > 0
    return {
        "evaluatedAtUtc": ref.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "stale": stale,
        "staleSources": stale_sources,
        "confidence": "low-confidence" if stale else "high",
        "requiresLiveRecheck": stale,
        "agesDays": {
            "C11": round(c11_age_days, 2),
            "C27": round(c27_age_days, 2),
            "C25": round(c25_age_days, 2),
        },
        "ttlsDays": {
            "C11": c11_ttl_days,
            "C27": c27_ttl_days,
            "C25": c25_ttl_days,
        },
    }


def _find_host_pool(c11: dict[str, Any], host_pool_id: str) -> tuple[str, dict[str, Any]]:
    for sub in c11.get("subscriptions", []):
        for pool in sub.get("hostPools", []):
            if pool.get("id") == host_pool_id:
                return sub["id"], pool
    raise KeyError(f"Host pool {host_pool_id!r} not found in C11 snapshot")


def _find_usage_group(c27: dict[str, Any], host_pool_id: str) -> dict[str, Any]:
    for grp in c27.get("groups", []):
        if grp.get("sourcePoolId") == host_pool_id:
            return grp
    raise KeyError(f"Usage group for host pool {host_pool_id!r} not found in C27 snapshot")


def simulate_host_drain(
    c11: dict[str, Any],
    c25: dict[str, Any],
    c27: dict[str, Any],
    host_pool_id: str,
    drain_count: int = 1,
    memory_headroom_ratio: float = DEFAULT_MEMORY_HEADROOM_RATIO,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Simulate draining `drain_count` session hosts from a pool."""
    if drain_count < 0:
        raise ValueError("drain_count must be non-negative")
    if not (0.0 < memory_headroom_ratio <= 1.0):
        raise ValueError("memory_headroom_ratio must be in (0.0, 1.0]")

    validate_contract_redaction(c11, "avd-current-state-facts/v1")
    validate_contract_redaction(c25, "avd-benchmark-result/v1")
    validate_contract_redaction(c27, "avd-measured-usage/v1")

    freshness = assess_freshness(c11, c25, c27, now_utc=now_utc)
    sub_id, pool = _find_host_pool(c11, host_pool_id)
    group = _find_usage_group(c27, host_pool_id)

    sh = pool["sessionHosts"]
    total_hosts = int(sh["total"])
    active_hosts = int(sh.get("allowNewSession", total_hosts))
    current_sessions = int(sh.get("sessions", 0))
    max_session_limit = pool.get("maxSessionLimit")
    running_floor = int(pool.get("insights", {}).get("runningHostFloor", 0))

    vcpu = int(c25["environment"]["vcpu"])
    mem_gib = float(c25["environment"]["memoryGiB"])
    metrics = c25.get("metrics", {})
    raw_max_passing = metrics.get("maxPassingSessionsPerVcpu")
    if raw_max_passing is None or float(raw_max_passing) <= 0:
        raise ValueError(
            "C25 metrics.maxPassingSessionsPerVcpu is required and must be > 0 "
            "(never fall back to sessionsPerVcpuTested)"
        )
    max_passing_sessions_per_vcpu = float(raw_max_passing)
    mem_per_session_mib = float(metrics["memoryPerSessionMiB"]["p95"])
    experience_gate = c25["verdict"]["experienceGate"]

    cpu_bound_per_host = math.floor(vcpu * max_passing_sessions_per_vcpu)
    mem_bound_per_host = math.floor((mem_gib * 1024.0 * memory_headroom_ratio) / mem_per_session_mib)
    c25_safe_per_host = max(1, min(cpu_bound_per_host, mem_bound_per_host))
    effective_per_host = (
        min(int(max_session_limit), c25_safe_per_host)
        if max_session_limit is not None
        else c25_safe_per_host
    )

    peak_concurrency = int(group["peakConcurrency"])
    remaining_hosts = max(0, active_hosts - drain_count)
    capacity_before = active_hosts * effective_per_host
    capacity_after = remaining_hosts * effective_per_host

    utilization_after = (
        round(peak_concurrency / capacity_after, 4) if capacity_after > 0 else float("inf")
    )
    sessions_per_host_after = (
        round(peak_concurrency / remaining_hosts, 2) if remaining_hosts > 0 else float("inf")
    )

    reasons: list[str] = []
    warnings: list[str] = []
    if vcpu < MIN_MULTISESSION_VCPU:
        warnings.append(
            f"C25 environment.vcpu ({vcpu}) is below the multi-session SKU feasibility floor ({MIN_MULTISESSION_VCPU} vCPU)"
        )
    verdict = "pass"
    if experience_gate != "pass":
        verdict = "fail"
        reasons.append(f"C25 experienceGate is {experience_gate!r}")
    if remaining_hosts == 0 or capacity_after < peak_concurrency:
        verdict = "fail"
        reasons.append(
            f"Remaining capacity ({capacity_after} sessions across {remaining_hosts} hosts) "
            f"is below C27 peak concurrency ({peak_concurrency})"
        )
    elif utilization_after >= 0.85:
        if verdict != "fail":
            verdict = "warn"
        reasons.append(
            f"Post-drain peak utilization ({utilization_after * 100:.1f}%) reaches >= 85% headroom threshold"
        )

    if remaining_hosts < running_floor:
        if verdict == "pass":
            verdict = "warn"
        reasons.append(
            f"Remaining hosts ({remaining_hosts}) drops below C11 runningHostFloor ({running_floor})"
        )

    if not reasons:
        reasons.append("Remaining hosts absorb C27 peak concurrency within C25 experience gate")

    return {
        "simulation": "host-drain-impact",
        "classification": PROVABLE_IN_STATE_TWIN,
        "advisoryOnly": True,
        "estate": c11["estate"],
        "subscription": sub_id,
        "hostPool": host_pool_id,
        "drainCount": drain_count,
        "memoryHeadroomRatio": memory_headroom_ratio,
        "verdict": verdict,
        "confidence": freshness["confidence"],
        "freshness": freshness,
        "before": {
            "totalHosts": total_hosts,
            "activeHosts": active_hosts,
            "currentSessions": current_sessions,
            "effectiveSessionsPerHost": effective_per_host,
            "totalSafeCapacity": capacity_before,
        },
        "after": {
            "remainingHosts": remaining_hosts,
            "totalSafeCapacity": capacity_after,
            "peakConcurrency": peak_concurrency,
            "peakSessionsPerHost": sessions_per_host_after,
            "peakUtilization": utilization_after,
        },
        "reasons": reasons,
        "warnings": warnings,
        "ephemeralFollowUp": {
            "classification": REQUIRES_EPHEMERAL_TWIN,
            "whenNeeded": "OS image, WDOT, Defender exclusion, or FSLogix driver changes",
        },
        "evidence": [
            f"c11:{c11['estate']}@{host_pool_id}",
            f"c25:{c25['id']}",
            f"c27:{c27['estate']}@{group['id']}",
        ],
    }


def simulate_tp01_logon_storm(
    c11: dict[str, Any],
    c25: dict[str, Any],
    c27: dict[str, Any],
    host_pool_id: str,
    storage_iops_ceiling: float | None = None,
    max_logon_p95_seconds: float | None = None,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Evaluate tp-01 logon-storm envelope against C11 + C25 + C27."""
    validate_contract_redaction(c11, "avd-current-state-facts/v1")
    validate_contract_redaction(c25, "avd-benchmark-result/v1")
    validate_contract_redaction(c27, "avd-measured-usage/v1")

    freshness = assess_freshness(c11, c25, c27, now_utc=now_utc)
    sub_id, pool = _find_host_pool(c11, host_pool_id)
    group = _find_usage_group(c27, host_pool_id)

    peak_users = int(group["peakConcurrency"])
    storm_iops_per_user = float(group["logonStormIopsPerUser"]["p95"])
    steady_iops_per_user = float(group["steadyStateIopsPerUser"]["p95"])
    c27_logon_p95 = float(group["logonDurationSeconds"]["p95"])

    insights = pool.get("insights", {})
    c11_ttc_p95 = insights.get("timeToConnectP95")
    c11_rtt_p95 = insights.get("rttP95")

    observed_logon_p95 = max(c27_logon_p95, float(c11_ttc_p95) if c11_ttc_p95 is not None else 0.0)
    peak_storm_iops = round(peak_users * storm_iops_per_user, 2)
    steady_state_iops = round(peak_users * steady_iops_per_user, 2)

    reasons: list[str] = []
    warnings: list[str] = []
    verdict = "pass"

    if c25["verdict"]["experienceGate"] != "pass":
        verdict = "fail"
        reasons.append(f"C25 experienceGate is {c25['verdict']['experienceGate']!r}")
    if max_logon_p95_seconds is not None and observed_logon_p95 > max_logon_p95_seconds:
        verdict = "fail"
        reasons.append(
            f"Logon p95 ({observed_logon_p95:.1f}s) exceeds operator/baseline ceiling ({max_logon_p95_seconds:.1f}s)"
        )
    if c11_rtt_p95 is not None:
        rtt_val = float(c11_rtt_p95)
        if rtt_val > MAX_RTT_P95_MS:
            verdict = "fail"
            reasons.append(
                f"RTT p95 ({rtt_val:.1f}ms) exceeds {MAX_RTT_P95_MS:.0f}ms envelope"
            )
        elif rtt_val > IDEAL_RTT_P95_MS:
            warnings.append(
                f"RTT p95 ({rtt_val:.1f}ms) is above {IDEAL_RTT_P95_MS:.0f}ms ideal band but within {MAX_RTT_P95_MS:.0f}ms limit"
            )
    if storage_iops_ceiling is not None and peak_storm_iops > storage_iops_ceiling:
        verdict = "fail"
        reasons.append(
            f"Peak storm IOPS ({peak_storm_iops:.1f}) exceeds storage ceiling ({storage_iops_ceiling:.1f})"
        )

    if not reasons:
        reasons.append("Logon-storm IOPS, logon p95, and RTT p95 are within calibration envelope")

    return {
        "simulation": "tp-01-logon-storm-envelope",
        "classification": PROVABLE_IN_STATE_TWIN,
        "advisoryOnly": True,
        "estate": c11["estate"],
        "subscription": sub_id,
        "hostPool": host_pool_id,
        "verdict": verdict,
        "confidence": freshness["confidence"],
        "freshness": freshness,
        "metrics": {
            "peakConcurrency": peak_users,
            "peakStormIops": peak_storm_iops,
            "steadyStateIops": steady_state_iops,
            "storageIopsCeiling": storage_iops_ceiling,
            "maxLogonP95Seconds": max_logon_p95_seconds,
            "logonP95Seconds": observed_logon_p95,
            "rttP95Ms": c11_rtt_p95,
        },
        "reasons": reasons,
        "warnings": warnings,
        "requiresEphemeralTwinFor": [
            "FSLogix VHDX lock contention under custom filter drivers",
            "WDOT and Defender real-time scan exclusion regressions",
            "Kernel or AVD agent stack version regressions",
        ],
        "ephemeralClassification": REQUIRES_EPHEMERAL_TWIN,
        "evidence": [
            f"c11:{c11['estate']}@{host_pool_id}",
            f"c25:{c25['id']}",
            f"c27:{c27['estate']}@{group['id']}",
        ],
    }
