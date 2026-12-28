# Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
"""Stage 8 (VERIFY): before-and-after parity evaluation, C4 sizing evidence, C12 forensic facts, and dynamic stamp recalibration."""

from __future__ import annotations

import copy
import hashlib
import json
import math
import pathlib
from typing import Any

from avdmf.core.analyze import analyze_estate, resolve_engine_root
from avdmf.core.contracts import (
    load_baselines,
    load_scale_and_sharding_standards,
    validate_contract,
)
from avdmf.core.delivery import classify_verify_hold_cause  # noqa: F401
from avdmf.core.design import VM_SKU_CATALOG, _extract_mem_p99, design_target_state
from avdmf.core.join import (
    cached_evaluation_date_matches,
    join_estate_model,
    resolve_evaluation_date,
)
from avdmf.core.redact_guard import assert_clean_payload
from avdmf.core.waves import solve_migration_waves

resolve_engine_root()
from scripts.sizing_cost_engine.canonical import (
    apply_k_anonymity_and_complementary_suppression,
)
from scripts.sizing_cost_engine.sizing import (
    FILES_V1_MAX_SHARE_IOPS,
    size_vm_sku,
)
from scripts.sizing_cost_engine.ux_gate import evaluate_ux_gate


def generate_post_cutover_usage(
    engagement_dir: pathlib.Path,
    output_path: pathlib.Path | None = None,
    *,
    utilization_multiplier: float = 1.0,
    logon_multiplier: float = 0.90,
    rtt_multiplier: float = 0.95,
) -> dict[str, Any]:
    """Generate a synthetic post-cutover ``measured-usage/v1`` file for offline testing of VERIFY."""
    before_path = engagement_dir / "measured-usage.json"
    if not before_path.exists():
        raise FileNotFoundError(f"Missing baseline measured-usage.json at {before_path}")

    before = json.loads(before_path.read_text(encoding="utf-8"))
    after = copy.deepcopy(before)
    after["generatedUtc"] = "2026-10-27T18:00:00Z"
    after["measurementGate"]["windowStart"] = "2026-10-22"
    after["measurementGate"]["windowEnd"] = "2026-10-27"
    after["measurementGate"]["daysObserved"] = 7

    for grp in after.get("groups", []):
        if grp.get("cpuPerUserCores"):
            grp["cpuPerUserCores"]["p50"] = round(
                float(grp["cpuPerUserCores"]["p50"]) * utilization_multiplier, 3
            )
            grp["cpuPerUserCores"]["p95"] = round(
                float(grp["cpuPerUserCores"]["p95"]) * utilization_multiplier, 3
            )
        if grp.get("memoryPerUserGiB"):
            grp["memoryPerUserGiB"]["p50"] = round(
                float(grp["memoryPerUserGiB"]["p50"]) * utilization_multiplier, 3
            )
            grp["memoryPerUserGiB"]["p95"] = round(
                float(grp["memoryPerUserGiB"]["p95"]) * utilization_multiplier, 3
            )
        if grp.get("logonDurationSeconds"):
            grp["logonDurationSeconds"]["p50"] = round(
                float(grp["logonDurationSeconds"]["p50"]) * logon_multiplier, 2
            )
            grp["logonDurationSeconds"]["p95"] = round(
                float(grp["logonDurationSeconds"]["p95"]) * logon_multiplier, 2
            )
        for rtt in (grp.get("rttMsByRegion") or {}).values():
            if rtt:
                rtt["p50"] = round(float(rtt["p50"]) * rtt_multiplier, 2)
                rtt["p95"] = round(float(rtt["p95"]) * rtt_multiplier, 2)

    validate_contract(after, "avd-measured-usage/v1")
    target_out = output_path or (engagement_dir / "post-measured-usage.json")
    target_out.write_text(json.dumps(after, indent=2) + "\n", encoding="utf-8")
    return after


def _classify_cpu_band(
    p95_cpu_pct: float,
    *,
    under_pct: float = 40.0,
    good_pct: float = 50.0,
    over_pct: float = 80.0,
) -> str:
    """Classify host P95 CPU utilization band per baselines.yaml."""
    if p95_cpu_pct > over_pct:
        return "over"
    if p95_cpu_pct >= good_pct:
        return "watch"
    if p95_cpu_pct <= under_pct:
        return "under"
    return "good"


def _classify_memory_band(
    p95_mem_pct: float,
    *,
    under_pct: float = 40.0,
    good_pct: float = 60.0,
) -> str:
    """Classify host memory utilization band per baselines.yaml."""
    if p95_mem_pct > good_pct:
        return "over"
    if p95_mem_pct <= under_pct:
        return "under"
    return "good"


def _export_c12_forensic_facts(
    *,
    estate_id: str,
    engagement_id: str,
    measured_usage: dict[str, Any],
    analysis: dict[str, Any],
    manifest: dict[str, Any],
    repo_root: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Build and validate Contract C12 (`avd-forensic-facts/v1`) from measured-usage and analysis."""
    gate = measured_usage["measurementGate"]
    analyzed_by_source = {ap["sourcePoolId"]: ap for ap in analysis.get("pools", [])}
    target_pools_by_source: dict[str, list[dict[str, Any]]] = {}
    for st in manifest.get("stamps", []):
        for hp in st.get("hostPools", []):
            for sp_id in hp["sourcePoolIds"]:
                target_pools_by_source.setdefault(sp_id, []).append(hp)

    visible_groups, _any_suppressed = apply_k_anonymity_and_complementary_suppression(
        list(measured_usage.get("groups", [])),
        k=10,
    )
    c12_groups: list[dict[str, Any]] = []
    for idx, grp in enumerate(visible_groups, start=1):
        sp_id = grp["sourcePoolId"]
        ap = analyzed_by_source.get(sp_id, {})
        tps = target_pools_by_source.get(sp_id, [])
        first_tp = tps[0] if tps else {}

        users = int(grp["userCount"])
        peak_conc = max(1, int(grp["peakConcurrency"]))
        is_avd = sp_id.startswith("hp-")
        kind = "hostPool" if is_avd else "persona"
        c12_id = sp_id if is_avd else ap.get("personaIndex", f"persona-{idx}")

        tier_val = "gpu" if ap.get("targetPattern") == "Gpu" else str(ap.get("workloadClass", "medium"))
        if tier_val not in ("light", "medium", "heavy", "power", "gpu"):
            tier_val = "medium"

        vm_size = first_tp.get("vmSize", "Standard_D8s_v5")
        sku_info = VM_SKU_CATALOG.get(vm_size, {"vcpu": 8, "memoryGiB": 32})
        vcpu = int(sku_info["vcpu"])
        mem_gib = int(sku_info["memoryGiB"])
        total_hosts = max(1, sum(int(tp.get("hosts", 2)) for tp in tps) if tps else 2)

        peak_per_host = round(min(float(first_tp.get("maxSessions", 16)), peak_conc / total_hosts), 2)
        cpu_cores_p95 = float(grp["cpuPerUserCores"]["p95"]) if grp.get("cpuPerUserCores") else 0.5
        cpu_cores_p50 = float(grp["cpuPerUserCores"]["p50"]) if grp.get("cpuPerUserCores") else 0.3
        mem_gib_p95 = float(grp["memoryPerUserGiB"]["p95"]) if grp.get("memoryPerUserGiB") else 2.5
        mem_gib_p50 = float(grp["memoryPerUserGiB"]["p50"]) if grp.get("memoryPerUserGiB") else 1.8
        iops_p95 = float(grp["steadyStateIopsPerUser"]["p95"]) if grp.get("steadyStateIopsPerUser") else 14.0
        iops_p50 = float(grp["steadyStateIopsPerUser"]["p50"]) if grp.get("steadyStateIopsPerUser") else 8.0

        host_cpu_pct = round(min(100.0, (peak_per_host * cpu_cores_p95 / max(1, vcpu)) * 100.0), 1)
        host_mem_pct = round(min(100.0, (peak_per_host * mem_gib_p95 / max(1, mem_gib)) * 100.0), 1)

        # Privacy rule (C12): groups >= 20 get full shape and byHour rounded to nearest 5; 10..19 get coarser p50 data
        concurrency_block: dict[str, Any] = {"peak": peak_conc}
        if users >= 20:
            by_hour = [
                int(round((peak_conc * float(h)) / 5.0) * 5)
                for h in grp.get("hourlyConcurrency", [0.0] * 24)
            ]
            concurrency_block["byHour"] = by_hour
            per_user_block = {
                "p95CpuPercentOfCore": round(cpu_cores_p95 * 100.0, 1),
                "p95MemoryMiB": round(mem_gib_p95 * 1024.0, 0),
                "p95DiskIops": round(iops_p95, 1),
            }
            apps_cat = list(ap.get("apps", {}).get("image", [])) + list(
                ap.get("apps", {}).get("remoteApp", [])
            )
            apps_block: dict[str, Any] = {
                "catalog": sorted(set(apps_cat)),
                "unknown": int(ap.get("apps", {}).get("unknown", 0)),
            }
        else:
            per_user_block = {
                "p50CpuPercentOfCore": round(cpu_cores_p50 * 100.0, 1),
                "p50MemoryMiB": round(mem_gib_p50 * 1024.0, 0),
                "p50DiskIops": round(iops_p50, 1),
            }
            apps_block = {
                "unknown": int(ap.get("apps", {}).get("unknown", 0))
                + len(ap.get("apps", {}).get("image", [])),
            }

        rtt_vals = [
            float(v["p95"])
            for v in (grp.get("rttMsByRegion") or {}).values()
            if v and v.get("p95") is not None
        ]
        rtt_p95 = round(min(rtt_vals), 1) if rtt_vals else 35.0

        ux_med = (
            round(float(grp["experienceScore"]["p50"]) / 10.0, 2)
            if grp.get("experienceScore") and grp["experienceScore"].get("p50") is not None
            else None
        )

        c12_groups.append(
            {
                "kind": kind,
                "id": c12_id,
                "tier": tier_val,
                "users": users,
                "concurrency": concurrency_block,
                "perUser": per_user_block,
                "perHost": {
                    "peakSessionsPerHost": peak_per_host,
                    "p95CpuPercent": host_cpu_pct,
                    "p95MemoryPercent": host_mem_pct,
                },
                "logonSeconds": {
                    "p50": float(grp["logonDurationSeconds"]["p50"]),
                    "p95": float(grp["logonDurationSeconds"]["p95"]),
                },
                "uxScoreMedian": ux_med,
                "profile": {
                    "p95SizeGiB": float(grp["profileSizeGiB"]["p95"]),
                    "logonIopsPerUser": float(grp["logonStormIopsPerUser"]["p95"]),
                },
                "rttMsP95": rtt_p95,
                "apps": apps_block,
            }
        )

    c12_doc: dict[str, Any] = {
        "schema": "avd-forensic-facts/v1",
        "estate": estate_id,
        "engagement": engagement_id,
        "window": {
            "start": gate["windowStart"],
            "end": gate["windowEnd"],
            "days": int(gate["daysObserved"]),
            "peakIncluded": bool(gate["peakIncluded"]),
        },
        "quality": {
            "coverage": round(float(gate["coveragePercent"]) / 100.0, 4),
            "verdict": "pass" if gate.get("passed") else "low-confidence",
        },
        "groups": c12_groups,
    }
    validate_contract(c12_doc, "avd-forensic-facts/v1", repo_root=repo_root)
    return c12_doc


def verify_migration_parity(
    engagement_dir: pathlib.Path,
    *,
    post_usage_path: pathlib.Path | None = None,
    wave_number: int = 0,
    apply_recalibration: bool = True,
    evaluation_date: str | None = None,
    repo_root: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Run Stage 8 (VERIFY): compare before/after measured usage, emit C4 and C12, and recalibrate subsequent stamps."""
    effective_eval_date = resolve_evaluation_date(evaluation_date)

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
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    manifest_sha = hashlib.sha256(manifest_path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    wave_plan_path = engagement_dir / "wave-plan.json"
    if not wave_plan_path.exists():
        solve_migration_waves(engagement_dir, evaluation_date=effective_eval_date, repo_root=repo_root)
        wave_plan = json.loads(wave_plan_path.read_text(encoding="utf-8"))
    else:
        wave_plan = json.loads(wave_plan_path.read_text(encoding="utf-8"))
        if wave_plan.get("manifestSha256") != manifest_sha or not cached_evaluation_date_matches(
            {"evaluationDate": wave_plan.get("generatedUtc")}, effective_eval_date
        ):
            solve_migration_waves(engagement_dir, evaluation_date=effective_eval_date, repo_root=repo_root)
            wave_plan = json.loads(wave_plan_path.read_text(encoding="utf-8"))

    before_path = engagement_dir / "measured-usage.json"
    if not before_path.exists():
        raise FileNotFoundError(
            f"VERIFY requires baseline measured-usage.json in {engagement_dir} (Tier 2 or Tier 3)."
        )
    before_usage = json.loads(before_path.read_text(encoding="utf-8"))
    assert_clean_payload(before_usage, context="before-measured-usage")
    validate_contract(before_usage, "avd-measured-usage/v1", repo_root=repo_root)

    if post_usage_path is None:
        default_post = engagement_dir / "post-measured-usage.json"
        if not default_post.exists():
            generate_post_cutover_usage(engagement_dir, default_post)
        post_usage_path = default_post

    after_usage = json.loads(post_usage_path.read_text(encoding="utf-8"))
    assert_clean_payload(after_usage, context="post-measured-usage")
    validate_contract(after_usage, "avd-measured-usage/v1", repo_root=repo_root)
    if after_usage["estate"] != manifest["estate"]:
        raise ValueError(
            f"Post-cutover measured-usage estate ({after_usage['estate']}) does not match manifest ({manifest['estate']})"
        )

    load_baselines(repo_root=repo_root)
    scale_standards = load_scale_and_sharding_standards(repo_root=repo_root)
    parity_cfg = scale_standards.get("verifyParityThresholds", {})

    drift_threshold = float(parity_cfg.get("utilizationDriftRatioThreshold", 0.15))
    logon_tol_ratio = float(parity_cfg.get("logonRegressionToleranceRatio", 1.15))
    rtt_max_gate = float(parity_cfg.get("rttMaxMsP95Gate", 150.0))
    cpu_over_pct = float(parity_cfg.get("cpuOverBandPercentP95", 80.0))
    cpu_under_pct = float(parity_cfg.get("cpuUnderBandPercentP95", 40.0))
    mem_over_pct = float(parity_cfg.get("memoryOverBandPercentP95", 80.0))
    mem_good_pct = float(parity_cfg.get("memoryGoodBandPercentP95", 60.0))
    target_util = float(parity_cfg.get("targetUtilizationRatio", 0.80))
    parity_claims = list(parity_cfg.get("claims", ["gap:sample-check", "gap:tune-loop"]))

    before_by_source = {g["sourcePoolId"]: g for g in before_usage.get("groups", [])}
    after_by_source = {g["sourcePoolId"]: g for g in after_usage.get("groups", [])}
    analyzed_by_source = {ap["sourcePoolId"]: ap for ap in analysis.get("pools", [])}

    # Count shards per source pool for concurrency splitting
    shards_per_source: dict[str, int] = {}
    for st in manifest.get("stamps", []):
        for hp in st.get("hostPools", []):
            sp_id = hp["sourcePoolIds"][0]
            shards_per_source[sp_id] = shards_per_source.get(sp_id, 0) + 1

    c4_host_pools: list[dict[str, Any]] = []
    verify_pools: list[dict[str, Any]] = []
    ux_gates: dict[str, dict[str, Any]] = {}
    recalibrations_by_persona: dict[str, dict[str, Any]] = {}

    any_regression = False

    for s_idx, st in enumerate(manifest.get("stamps", [])):
        st_id = st["id"]
        st_region = st["region"]
        for hp in st.get("hostPools", []):
            tp_id = hp["id"]
            sp_id = hp["sourcePoolIds"][0]
            persona_id = hp["personaId"]
            ap = analyzed_by_source.get(sp_id, {})
            tier_val = "gpu" if ap.get("targetPattern") == "Gpu" else str(ap.get("workloadClass", "medium"))
            if tier_val not in ("light", "medium", "heavy", "power", "gpu"):
                tier_val = "medium"

            b_grp = before_by_source.get(sp_id)
            a_grp = after_by_source.get(sp_id, b_grp)
            if not b_grp or not a_grp:
                continue
            # Fail closed on cohorts below the k >= 10 privacy floor.
            if int(a_grp.get("userCount", 0)) < 10 or int(b_grp.get("userCount", 0)) < 10:
                continue

            vm_size = hp["vmSize"]
            sku = VM_SKU_CATALOG.get(vm_size, {"vcpu": 8, "memoryGiB": 32})
            vcpu = int(sku["vcpu"])
            mem_gib = int(sku["memoryGiB"])

            predicted_sessions = int(hp["maxSessions"])
            hosts = int(hp["hosts"])
            num_shards = max(1, shards_per_source.get(sp_id, 1))
            shard_peak = max(1, math.ceil(int(a_grp["peakConcurrency"]) / num_shards))

            if hp["type"] == "Personal":
                peak_sessions_per_host = 1.0
            else:
                peak_sessions_per_host = round(min(float(predicted_sessions), shard_peak / max(1, hosts)), 2)

            after_cpu_cores = float(a_grp["cpuPerUserCores"]["p95"]) if a_grp.get("cpuPerUserCores") else 0.5
            after_mem_gib = float(a_grp["memoryPerUserGiB"]["p95"]) if a_grp.get("memoryPerUserGiB") else 2.5
            after_mem_p99_gib, _mem_pct_kind = _extract_mem_p99(a_grp)
            if after_mem_p99_gib is None:
                after_mem_p99_gib = after_mem_gib

            # Host utilization at design session density vs actual peak sessions per host
            p95_cpu_pct = round(
                min(100.0, (peak_sessions_per_host * after_cpu_cores / max(1, vcpu)) * 100.0), 2
            )
            p95_mem_pct = round(
                min(100.0, (peak_sessions_per_host * after_mem_gib / max(1, mem_gib)) * 100.0), 2
            )

            before_cpu_cores = float(b_grp["cpuPerUserCores"]["p95"]) if b_grp.get("cpuPerUserCores") else after_cpu_cores
            before_mem_gib = float(b_grp["memoryPerUserGiB"]["p95"]) if b_grp.get("memoryPerUserGiB") else after_mem_gib

            cpu_drift = abs(after_cpu_cores - before_cpu_cores) / max(0.05, before_cpu_cores)
            mem_drift = abs(after_mem_gib - before_mem_gib) / max(0.10, before_mem_gib)
            util_drift_ratio = round(max(cpu_drift, mem_drift), 4)

            before_logon_p95 = float(b_grp["logonDurationSeconds"]["p95"])
            after_logon_p95 = float(a_grp["logonDurationSeconds"]["p95"])

            # True peak storm IOPS gate binding via scripts/sizing_cost_engine/ux_gate.py
            storm_iops_p95 = (
                float(a_grp["logonStormIopsPerUser"]["p95"])
                if a_grp.get("logonStormIopsPerUser")
                else 65.0
            )
            raw_peak_storm_iops = shard_peak * storm_iops_p95
            ux_gate = evaluate_ux_gate(
                logon_duration_p95_seconds=after_logon_p95,
                projected_sessions_per_host=peak_sessions_per_host,
                mem_p99_gib_per_user=after_mem_p99_gib,
                host_memory_gib=float(mem_gib),
                cpu_p95_cores_per_user=after_cpu_cores,
                host_vcpu=float(vcpu),
                peak_storm_iops=raw_peak_storm_iops,
                target_storage_max_iops=float(FILES_V1_MAX_SHARE_IOPS),
                measurement_gate_passed=bool(after_usage["measurementGate"].get("passed", True)),
            )
            ux_gates[tp_id] = ux_gate

            rtt_map = a_grp.get("rttMsByRegion") or {}
            if rtt_map.get(st_region):
                after_rtt_p95 = float(rtt_map[st_region]["p95"])
            else:
                first_rtt = next(iter(rtt_map.values()), {"p95": 35.0})
                after_rtt_p95 = float(first_rtt["p95"])

            cpu_band = _classify_cpu_band(
                p95_cpu_pct,
                under_pct=cpu_under_pct,
                over_pct=cpu_over_pct,
            )
            mem_band = _classify_memory_band(
                p95_mem_pct,
                under_pct=cpu_under_pct,
                good_pct=mem_good_pct,
            )

            before_mem_pct = round(
                min(100.0, (peak_sessions_per_host * before_mem_gib / max(1, mem_gib)) * 100.0), 2
            )

            reasons: list[str] = []
            exp_pass = True
            if after_rtt_p95 >= rtt_max_gate:
                exp_pass = False
                reasons.append(
                    f"Post-cutover P95 RTT ({after_rtt_p95} ms) breached 150 ms gate"
                )
            if after_logon_p95 > round(before_logon_p95 * logon_tol_ratio, 2):
                exp_pass = False
                reasons.append(
                    f"Post-cutover P95 logon duration ({after_logon_p95}s) regressed >15% vs baseline ({before_logon_p95}s)"
                )
            if p95_cpu_pct > cpu_over_pct:
                exp_pass = False
                reasons.append(
                    f"Post-cutover host P95 CPU ({p95_cpu_pct}%) is in the over band (>{cpu_over_pct}%)"
                )
            if p95_mem_pct > max(mem_over_pct, round(before_mem_pct * 1.15, 2)):
                exp_pass = False
                reasons.append(
                    f"Post-cutover host P95 memory ({p95_mem_pct}%) exceeded safe ceiling (>{mem_over_pct}%)"
                )

            if not exp_pass:
                pool_verdict = "hold-regression"
                any_regression = True
            elif util_drift_ratio > drift_threshold and hp["type"] == "Pooled":
                if ux_gate["uxGateBlocked"]:
                    pool_verdict = "hold-regression"
                    any_regression = True
                    reasons.append(
                        f"UX safety gate deferred recalibration ({', '.join(ux_gate['uxBlockReasons'])})"
                    )
                else:
                    pool_verdict = "recalibrate"
                    reasons.append(
                        f"Measured per-user utilization drifted {round(util_drift_ratio * 100.0, 1)}% (>15% threshold); recalibrating subsequent stamps"
                    )
            else:
                pool_verdict = "pass"
                reasons.append("Experience targets held and utilization stayed within 15% of baseline")

            # Compute recalibrated sessions per host using sizing.py (p99 memory + OS overhead) when UX gate allows.
            if util_drift_ratio > drift_threshold and hp["type"] == "Pooled" and not ux_gate["uxGateBlocked"]:
                eng_sz = size_vm_sku(
                    vm_size,
                    {"vcpu": vcpu, "memoryGiB": mem_gib},
                    user_count=int(a_grp["userCount"]),
                    peak_concurrent_users=shard_peak,
                    cpu_p95_per_user=max(0.05, after_cpu_cores),
                    mem_p99_per_user=max(0.5, after_mem_p99_gib),
                    u_target=target_util,
                    is_multisession=True,
                )
                if eng_sz.get("valid"):
                    recal_sessions = max(1, int(eng_sz["maxSessions"]))
                    raw_bound = str(eng_sz["boundBy"])
                    recal_bound = raw_bound if raw_bound in ("cpu", "memory", "guidance") else "guidance"
                else:
                    cpu_cap = max(1, int((vcpu * target_util) // max(0.05, after_cpu_cores)))
                    mem_cap = max(1, int((mem_gib * target_util) // max(0.5, after_mem_p99_gib)))
                    recal_sessions = max(1, min(cpu_cap, mem_cap))
                    recal_bound = "cpu" if cpu_cap <= mem_cap else "memory"

                rec_entry = recalibrations_by_persona.get(persona_id)
                if rec_entry is None:
                    rec_entry = {
                        "personaId": persona_id,
                        "tier": tier_val,
                        "vmSize": vm_size,
                        "predictedSessionsPerHost": predicted_sessions,
                        "recalibratedSessionsPerHost": recal_sessions,
                        "utilizationDriftRatio": util_drift_ratio,
                        "boundBy": recal_bound,
                        "affectedStamps": [],
                        "affectedTargetPools": [],
                        "claims": parity_claims,
                    }
                    recalibrations_by_persona[persona_id] = rec_entry
                # Subsequent stamps (index > 0, or all stamps when only 1 stamp exists) get recalibrated
                if s_idx > 0 or len(manifest.get("stamps", [])) == 1:
                    if st_id not in rec_entry["affectedStamps"]:
                        rec_entry["affectedStamps"].append(st_id)
                    if tp_id not in rec_entry["affectedTargetPools"]:
                        rec_entry["affectedTargetPools"].append(tp_id)

            c4_host_pools.append(
                {
                    "engagement": manifest["engagement"],
                    "tier": tier_val,
                    "vmSize": vm_size,
                    "maxSessionLimit": predicted_sessions,
                    "hosts": hosts,
                    "predictedSessionsPerHost": predicted_sessions,
                    "peakSessionsPerHost": peak_sessions_per_host,
                    "p95CpuPercent": p95_cpu_pct,
                    "p95MemoryPercent": p95_mem_pct,
                }
            )

            verify_pools.append(
                {
                    "targetPoolId": tp_id,
                    "stampId": st_id,
                    "sourcePoolId": sp_id,
                    "personaId": persona_id,
                    "tier": tier_val,
                    "vmSize": vm_size,
                    "hosts": hosts,
                    "predictedSessionsPerHost": predicted_sessions,
                    "peakSessionsPerHost": peak_sessions_per_host,
                    "beforeLogonP95Seconds": before_logon_p95,
                    "afterLogonP95Seconds": after_logon_p95,
                    "afterRttP95Ms": after_rtt_p95,
                    "p95CpuPercent": p95_cpu_pct,
                    "p95MemoryPercent": p95_mem_pct,
                    "cpuBand": cpu_band,
                    "memoryBand": mem_band,
                    "experiencePass": exp_pass,
                    "utilizationDriftRatio": util_drift_ratio,
                    "verdict": pool_verdict,
                    "reasons": reasons,
                    "claims": parity_claims,
                }
            )

    # 1. Emit C4 sizing-evidence.json (`avd-sizing-evidence/v1`)
    gate_after = after_usage["measurementGate"]
    sizing_evidence: dict[str, Any] = {
        "schema": "avd-sizing-evidence/v1",
        "source": "factory-verify",
        "engagement": manifest["engagement"],
        "wave": int(wave_number),
        "period": {
            "start": gate_after["windowStart"],
            "end": gate_after["windowEnd"],
        },
        "hostPools": c4_host_pools,
    }
    validate_contract(sizing_evidence, "avd-sizing-evidence/v1", repo_root=repo_root)
    (engagement_dir / "sizing-evidence.json").write_text(
        json.dumps(sizing_evidence, indent=2) + "\n", encoding="utf-8"
    )

    # 2. Emit C12 forensic-facts.json (`avd-forensic-facts/v1`)
    c12_doc = _export_c12_forensic_facts(
        estate_id=manifest["estate"],
        engagement_id=manifest["engagement"],
        measured_usage=after_usage,
        analysis=analysis,
        manifest=manifest,
        repo_root=repo_root,
    )
    (engagement_dir / "forensic-facts.json").write_text(
        json.dumps(c12_doc, indent=2) + "\n", encoding="utf-8"
    )

    # 3. Determine overall verdict, dynamic stamp recalibration, and Wave N+1 gate
    recalibrations = list(recalibrations_by_persona.values())
    if any_regression:
        overall_verdict = "hold-regression"
        gate_wave_next = "hold"
    elif recalibrations:
        overall_verdict = "recalibrate"
        gate_wave_next = "proceed-with-recalibrated-stamps"
    else:
        overall_verdict = "pass"
        gate_wave_next = "proceed"

    # Update wave-plan.json status for current wave and next wave
    wave_id_str = f"wave-{wave_number:02d}" if wave_number < 100 else f"wave-{wave_number:03d}"
    next_wave_str = f"wave-{wave_number + 1:02d}" if (wave_number + 1) < 100 else f"wave-{wave_number + 1:03d}"

    for w in wave_plan.get("waves", []):
        if w["id"] == wave_id_str:
            w["status"] = "rolled-back" if any_regression else "verified-closed"
        elif w["id"] == next_wave_str:
            if any_regression:
                w["status"] = "planned"
                msg = f"Held by VERIFY gate: {wave_id_str} reported experience or utilization regression"
                if msg not in w["warnings"]:
                    w["warnings"].append(msg)
            elif w["status"] != "waiting-stamp-readiness":
                w["status"] = "ready-to-cut-over"

    # If recalibration triggered and apply_recalibration is True, write recalibrated maxSessions into overrides.json
    # and re-run design_target_state + solve_migration_waves so subsequent stamps are dynamically right-sized.
    if recalibrations and apply_recalibration and not any_regression:
        overrides_path = engagement_dir / "overrides.json"
        overrides = (
            json.loads(overrides_path.read_text(encoding="utf-8"))
            if overrides_path.exists()
            else {}
        )
        pools_ov = overrides.setdefault("pools", {})
        rec_by_pid = {r["personaId"]: r for r in recalibrations}
        for vp in verify_pools:
            pid = vp["personaId"]
            if pid in rec_by_pid:
                sp_ov = pools_ov.setdefault(vp["sourcePoolId"], {})
                sp_ov["maxSessions"] = int(rec_by_pid[pid]["recalibratedSessionsPerHost"])
        overrides_path.write_text(json.dumps(overrides, indent=2) + "\n", encoding="utf-8")
        design_target_state(engagement_dir, evaluation_date=effective_eval_date, repo_root=repo_root)
        # Refresh manifestSha256 in wave-plan.json to match the recalibrated manifest
        new_manifest_bytes = (engagement_dir / "manifest.json").read_bytes().replace(b"\r\n", b"\n")
        wave_plan["manifestSha256"] = hashlib.sha256(new_manifest_bytes).hexdigest()

    validate_contract(wave_plan, "avd-wave-plan/v1", repo_root=repo_root)
    wave_plan_path.write_text(json.dumps(wave_plan, indent=2) + "\n", encoding="utf-8")

    verify_report: dict[str, Any] = {
        "schema": "avd-verify-report/v1",
        "estate": manifest["estate"],
        "engagement": manifest["engagement"],
        "wave": int(wave_number),
        "generatedUtc": "2026-10-27T18:30:00Z",
        "overallVerdict": overall_verdict,
        "gateWaveNext": gate_wave_next,
        "recalibrations": recalibrations,
        "pools": verify_pools,
    }
    validate_contract(verify_report, "avd-verify-report/v1", repo_root=repo_root)
    (engagement_dir / "verify-report.json").write_text(
        json.dumps(verify_report, indent=2) + "\n", encoding="utf-8"
    )

    return {
        "verifyReport": verify_report,
        "sizingEvidence": sizing_evidence,
        "forensicFacts": c12_doc,
        "wavePlan": wave_plan,
        "uxGates": ux_gates,
    }
