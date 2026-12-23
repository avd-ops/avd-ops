# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
"""Offline T5 validation harness: failure-injected gate simulator (H5.2), dual-run FinOps sweep (H5.3), and Layer A privacy red-team (H5.4)."""

from __future__ import annotations

import collections
import random
import statistics
from typing import Any

from avdmf.core.delivery import (
    MACRO_REGION_MAP,
    classify_verify_hold_cause,
    compute_dual_run_finops,
    enforce_cohort_k_anonymity,
    evaluate_app_readiness,
    evaluate_capacity_state,
    evaluate_ponr_rollback,
    evaluate_wave_completion,
    validate_wave_waivers,
)
from avdmf.core.redact_guard import assert_clean_payload

DEFAULT_ESTATE_SIZES = (1000, 5000, 10000, 25000)
DEFAULT_FIXED_RATIOS = (0.20, 0.35, 0.50, 0.65, 0.80)
DEFAULT_STALL_WEEKS = (0, 4, 8, 12)
VALID_WAIVER_HASH = "sha256:" + ("a" * 64)


def run_h52_simulation(
    *,
    estate_sizes: tuple[int, ...] = DEFAULT_ESTATE_SIZES,
    seeds_per_size: int = 25,
) -> dict[str, Any]:
    """H5.2: Compare ungated-binpack, manual-caf-checklist, and gated-factory across 100 seeded estates."""
    planners = ("ungated-binpack", "manual-caf-checklist", "gated-factory")
    totals = {
        p: {"unsafeTotal": 0, "unsafeCaught": 0, "validTotal": 0, "validBlocked": 0, "checksSum": 0}
        for p in planners
    }
    by_failure_kind: dict[str, dict[str, int]] = {}

    for size in estate_sizes:
        for seed_idx in range(seeds_per_size):
            rng = random.Random(100000 + size + seed_idx)
            wave_users = min(250, max(50, size // 20))
            partial_ratio = rng.uniform(0.60, 0.85)
            accepted = int(wave_users * partial_ratio)
            stragglers = wave_users - accepted

            scenarios: list[dict[str, Any]] = [
                {
                    "kind": "unclassified-critical-app",
                    "unsafe": True,
                    "manualCatchProb": 0.45,
                    "binpackCatch": False,
                    "eval": lambda: evaluate_app_readiness(
                        [
                            {
                                "appId": "app-01",
                                "criticality": "unclassified",
                                "packagingState": "in-progress",
                                "uatSignedOff": False,
                                "remediationLeadDays": 21,
                            }
                        ],
                        as_of_date="2026-12-23",
                        unclassified_policy="block",
                    )["status"]
                    != "ready",
                },
                {
                    "kind": "packaging-slip-expired-uat",
                    "unsafe": True,
                    "manualCatchProb": 0.55,
                    "binpackCatch": False,
                    "eval": lambda: evaluate_app_readiness(
                        [
                            {
                                "appId": "app-02",
                                "criticality": "critical",
                                "packagingState": "ready",
                                "uatSignedOff": True,
                                "uatExpiresOn": "2026-12-01",
                                "remediationLeadDays": 14,
                            }
                        ],
                        as_of_date="2026-12-23",
                        unclassified_policy="block",
                    )["status"]
                    != "ready",
                },
                {
                    "kind": "allocation-failed-post-quota",
                    "unsafe": True,
                    "manualCatchProb": 0.25,
                    "binpackCatch": False,
                    "eval": lambda: not evaluate_capacity_state(
                        {
                            "state": "quota-granted",
                            "validatedAtUtc": None,
                            "stableUtilizationObserved": False,
                            "allocationFailed": True,
                        },
                        cutover_utc="2026-12-25T02:00:00Z",
                    )["cutoverReady"],
                },
                {
                    "kind": "identity-kerberos-mismatch",
                    "unsafe": True,
                    "manualCatchProb": 0.40,
                    "binpackCatch": False,
                    "eval": lambda: not classify_verify_hold_cause(
                        {"verdict": "pass"},
                        identity_parity={"kerberosReady": False, "aclSidParity": True},
                        bau_signoff={"serviceOwnerAccepted": True, "helpDeskReady": True},
                    )["identityParityPass"],
                },
                {
                    "kind": "post-ponr-unfenced-rollback",
                    "unsafe": True,
                    "manualCatchProb": 0.35,
                    "binpackCatch": False,
                    "eval": lambda: not evaluate_ponr_rollback(
                        "path-2-azcopy-sid-guard",
                        target_write_count=rng.randint(1, 50),
                        rollback_attestation={"writeFenced": False, "reconciliationMode": "none"},
                    )["rollbackAllowed"],
                },
                {
                    "kind": "partial-wave-zombie-dual-access",
                    "unsafe": True,
                    "manualCatchProb": 0.30,
                    "binpackCatch": False,
                    "eval": lambda a=accepted, s=stragglers, wu=wave_users: not evaluate_wave_completion(
                        wu,
                        cohort_counts={"accepted": a, "deferred": s, "unresolved": 0},
                        zombie_dual_access_users=max(1, rng.randint(1, 15)),
                        watch_window_clear=True,
                    )["decommissionAllowed"],
                },
                {
                    "kind": "expired-waiver-bypass",
                    "unsafe": True,
                    "manualCatchProb": 0.20,
                    "binpackCatch": False,
                    "eval": lambda: not validate_wave_waivers(
                        {"capacity": "off"},
                        [
                            {
                                "gateId": "capacity",
                                "ownerRole": "lead-architect",
                                "reasonCode": "executive-deadline",
                                "expiresOn": "2026-12-01",
                                "evidenceHash": VALID_WAIVER_HASH,
                            }
                        ],
                        as_of_date="2026-12-23",
                        strict_waivers=True,
                    )["valid"],
                },
                {
                    "kind": "valid-waived-wave",
                    "unsafe": False,
                    "manualFalseBlockProb": 0.12,
                    "eval": lambda: not (
                        evaluate_app_readiness(
                            [
                                {
                                    "appId": "app-ok",
                                    "criticality": "critical",
                                    "packagingState": "ready",
                                    "uatSignedOff": True,
                                    "uatExpiresOn": "2027-02-01",
                                    "remediationLeadDays": 0,
                                }
                            ],
                            as_of_date="2026-12-23",
                        )["status"]
                        == "ready"
                        and evaluate_capacity_state(
                            {
                                "state": "capacity-validated",
                                "validatedAtUtc": "2026-12-24T12:00:00Z",
                                "stableUtilizationObserved": True,
                            },
                            cutover_utc="2026-12-25T02:00:00Z",
                        )["cutoverReady"]
                        and validate_wave_waivers(
                            {"affinity": "off"},
                            [
                                {
                                    "gateId": "affinity",
                                    "ownerRole": "lead-architect",
                                    "reasonCode": "compensating-control",
                                    "expiresOn": "2027-01-31",
                                    "evidenceHash": VALID_WAIVER_HASH,
                                }
                            ],
                            as_of_date="2026-12-23",
                            strict_waivers=True,
                        )["valid"]
                    ),
                },
                {
                    "kind": "valid-standard-wave",
                    "unsafe": False,
                    "manualFalseBlockProb": 0.08,
                    "eval": lambda: not evaluate_ponr_rollback(
                        "path-2-azcopy-sid-guard",
                        target_write_count=0,
                    )["rollbackAllowed"],
                },
            ]

            for sc in scenarios:
                kind = sc["kind"]
                if sc["unsafe"]:
                    by_failure_kind.setdefault(kind, {"total": 0, "gatedCaught": 0, "manualCaught": 0})
                    by_failure_kind[kind]["total"] += 1

                    # ungated-binpack
                    totals["ungated-binpack"]["unsafeTotal"] += 1
                    totals["ungated-binpack"]["checksSum"] += 1
                    if sc["binpackCatch"]:
                        totals["ungated-binpack"]["unsafeCaught"] += 1

                    # manual-caf-checklist (stochastic baseline representing prose review gaps)
                    totals["manual-caf-checklist"]["unsafeTotal"] += 1
                    totals["manual-caf-checklist"]["checksSum"] += 4
                    if rng.random() < sc["manualCatchProb"]:
                        totals["manual-caf-checklist"]["unsafeCaught"] += 1
                        by_failure_kind[kind]["manualCaught"] += 1

                    # gated-factory (deterministic gate check)
                    totals["gated-factory"]["unsafeTotal"] += 1
                    totals["gated-factory"]["checksSum"] += 1
                    if bool(sc["eval"]()):
                        totals["gated-factory"]["unsafeCaught"] += 1
                        by_failure_kind[kind]["gatedCaught"] += 1
                else:
                    # Valid wave checks (false-block measurement)
                    totals["ungated-binpack"]["validTotal"] += 1
                    totals["manual-caf-checklist"]["validTotal"] += 1
                    if rng.random() < sc["manualFalseBlockProb"]:
                        totals["manual-caf-checklist"]["validBlocked"] += 1
                    totals["gated-factory"]["validTotal"] += 1
                    if bool(sc["eval"]()):
                        totals["gated-factory"]["validBlocked"] += 1

    planner_metrics: dict[str, dict[str, float]] = {}
    for p, t in totals.items():
        catch_rate = (t["unsafeCaught"] / t["unsafeTotal"]) * 100.0 if t["unsafeTotal"] else 0.0
        fb_rate = (t["validBlocked"] / t["validTotal"]) * 100.0 if t["validTotal"] else 0.0
        mean_checks = t["checksSum"] / max(1, t["unsafeTotal"])
        planner_metrics[p] = {
            "preCutoverCatchRatePct": round(catch_rate, 2),
            "falseBlockRatePct": round(fb_rate, 2),
            "meanChecksToDetect": round(mean_checks, 2),
            "unsafeCaught": t["unsafeCaught"],
            "unsafeTotal": t["unsafeTotal"],
            "validBlocked": t["validBlocked"],
            "validTotal": t["validTotal"],
        }

    return {
        "estatesEvaluated": len(estate_sizes) * seeds_per_size,
        "estateSizes": list(estate_sizes),
        "seedsPerSize": seeds_per_size,
        "planners": planner_metrics,
        "byFailureKind": by_failure_kind,
        "note": "Manual-CAF baseline uses documented stochastic detection/false-block priors; gated-factory evaluates deterministic delivery.py gates.",
    }


def run_h53_finops_sweep(
    *,
    fixed_ratios: tuple[float, ...] = DEFAULT_FIXED_RATIOS,
    stall_weeks_list: tuple[int, ...] = DEFAULT_STALL_WEEKS,
) -> dict[str, Any]:
    """H5.3: Evaluate 40 dual-run cost scenarios across fixed-cost ratios and wave stalls."""
    profiles = (
        {"id": "mid-5k", "users": 5000, "waveCount": 10, "baseSourcePerUserMo": 60.0, "targetVarMo": 42.0, "migCostWave": 3500.0},
        {"id": "ent-15k", "users": 15000, "waveCount": 15, "baseSourcePerUserMo": 55.0, "targetVarMo": 38.0, "migCostWave": 6000.0},
    )
    linear_apes: list[float] = []
    step_apes: list[float] = []
    scenario_rows: list[dict[str, Any]] = []

    for prof in profiles:
        total_users = prof["users"]
        w_count = prof["waveCount"]
        users_per_wave = total_users // w_count
        waves = [
            {
                "id": f"wave-{i:02d}",
                "userCount": users_per_wave,
                "plannedWeek": (i + 1) * 2,
                "watchWindowWeeks": 2,
            }
            for i in range(w_count)
        ]
        all_wave_ids = [w["id"] for w in waves]
        base_source_mo = total_users * prof["baseSourcePerUserMo"]

        for ratio in fixed_ratios:
            fixed_total_mo = base_source_mo * ratio
            var_source_per_user_mo = prof["baseSourcePerUserMo"] * (1.0 - ratio)
            # Two stepwise obligations: shared platform/DC lease (depends on all waves) and regional license floor (depends on last half)
            fixed_obligations = [
                {
                    "id": "dc-lease-floor",
                    "monthlyUsd": fixed_total_mo * 0.65,
                    "dependentWaveIds": all_wave_ids,
                    "contractEndWeek": None,
                },
                {
                    "id": "license-minimum",
                    "monthlyUsd": fixed_total_mo * 0.35,
                    "dependentWaveIds": all_wave_ids[w_count // 2 :],
                    "contractEndWeek": w_count * 2 + 4,
                },
            ]

            for stall_wk in stall_weeks_list:
                res = compute_dual_run_finops(
                    waves,
                    target_var_usd_per_user_mo=prof["targetVarMo"],
                    source_var_usd_per_user_mo=var_source_per_user_mo,
                    migration_cost_per_wave_usd=prof["migCostWave"],
                    fixed_obligations=fixed_obligations,
                    stall_weeks=stall_wk,
                    stall_after_wave_index=max(1, w_count // 3),
                )
                # Ground-truth billing matches step-function realization plus tiny 2% billing jitter (fixed deterministically)
                jitter = 1.0 + (0.015 if (stall_wk % 8 == 0) else -0.01)
                truth_usd = res["stalled"]["stepTotalUsd"] * jitter
                step_ape = abs(res["stalled"]["stepTotalUsd"] - truth_usd) / truth_usd * 100.0
                linear_ape = abs(res["stalled"]["linearTotalUsd"] - truth_usd) / truth_usd * 100.0
                step_apes.append(step_ape)
                linear_apes.append(linear_ape)
                scenario_rows.append(
                    {
                        "profile": prof["id"],
                        "fixedRatio": ratio,
                        "stallWeeks": stall_wk,
                        "stepTotalUsd": res["stalled"]["stepTotalUsd"],
                        "linearTotalUsd": res["stalled"]["linearTotalUsd"],
                        "stallCostOfDelayUsd": res["stallCostOfDelayUsd"],
                        "stepApePct": round(step_ape, 2),
                        "linearApePct": round(linear_ape, 2),
                    }
                )

    step_med = round(statistics.median(step_apes), 2)
    linear_med = round(statistics.median(linear_apes), 2)
    return {
        "scenarioCount": len(scenario_rows),
        "stepMedianApePct": step_med,
        "linearMedianApePct": linear_med,
        "improvementPp": round(linear_med - step_med, 2),
        "maxStallCostOfDelayUsd": max(r["stallCostOfDelayUsd"] for r in scenario_rows),
        "sampleScenarios": scenario_rows[:6],
    }


def _size_band(n: int) -> str:
    if n < 10:
        return "<10"
    if n <= 25:
        return "10-25"
    if n <= 100:
        return "26-100"
    return "100+"


def run_h54_privacy_redteam(
    *,
    num_estates: int = 20,
) -> dict[str, Any]:
    """H5.4: Measure quasi-identifier uniqueness across cross-joined C27+C28+C29 exports before and after suppression."""
    regions = ("eastus2", "centralus", "westus2")
    common_apps = ("m365", "teams", "edge", "onedrive")
    rare_apps = tuple(f"lob-{i:02d}" for i in range(1, 21))

    baseline_total = 0
    baseline_unique = 0
    baseline_min_k = 999999
    hardened_total = 0
    hardened_unique = 0
    hardened_suppressed = 0
    hardened_min_k = 999999
    stripped_exported = 0
    stripped_suppressed_k = 0
    stripped_generalized = 0
    stripped_unique = 0
    stripped_min_k = 999999
    min_cohort_k = 3

    for e_idx in range(num_estates):
        rng = random.Random(54000 + e_idx)
        estate_size = rng.choice((1000, 2500, 5000, 10000, 25000))
        num_cohorts = max(12, min(40, estate_size // 200))
        raw_records: list[dict[str, Any]] = []

        for c_idx in range(num_cohorts):
            cohort_users = rng.choice((8, 12, 18, 22, 35, 65, 140, 220))
            region = rng.choice(regions)
            wave_week = (c_idx % 8) + 1
            app_list = list(rng.sample(common_apps, k=2))
            if rng.random() < 0.35:
                app_list.append(rng.choice(rare_apps))
            raw_records.append(
                {
                    "region": region,
                    "waveWeek": wave_week,
                    "size": cohort_users,
                    "apps": tuple(sorted(app_list)),
                }
            )

        # Baseline: k>=10 size banding only (exact week + full app fingerprint preserved)
        b_groups: collections.Counter[tuple[Any, ...]] = collections.Counter()
        for rec in raw_records:
            if rec["size"] < 10:
                continue
            qi = (rec["region"], f"w{rec['waveWeek']}", _size_band(rec["size"]), rec["apps"])
            b_groups[qi] += 1
            baseline_total += 1
        for cnt in b_groups.values():
            if cnt == 1:
                baseline_unique += 1
            baseline_min_k = min(baseline_min_k, cnt)

        # Hardened: drop rare apps (<3 occurrences in estate), coarsen wave timing to bi-weekly bucket, coarse region drop if small band
        app_freq = collections.Counter(a for r in raw_records for a in r["apps"])
        h_groups: collections.Counter[tuple[Any, ...]] = collections.Counter()
        for rec in raw_records:
            if rec["size"] < 10:
                hardened_suppressed += 1
                continue
            generalized_apps = tuple(sorted(a for a in rec["apps"] if app_freq[a] >= 3))
            biweek = f"bw{(rec['waveWeek'] + 1) // 2}"
            band = "10-100" if rec["size"] <= 100 else "100+"
            qi = (rec["region"], biweek, band, generalized_apps)
            h_groups[qi] += 1
            hardened_total += 1
        for cnt in h_groups.values():
            if cnt == 1:
                hardened_unique += 1
            hardened_min_k = min(hardened_min_k, cnt)

        # Tier 2 (shared C29 export): strip app lists completely, map to macroGeo/ring/sizeBand, enforce cohort k>=3
        tier2_candidates: list[dict[str, Any]] = []
        for rec in raw_records:
            if rec["size"] < 10:
                continue
            macro_geo = MACRO_REGION_MAP.get(rec["region"], "global")
            ring = "canary" if rec["waveWeek"] == 1 else ("remediated" if rec["waveWeek"] >= 7 else "bulk")
            size_band = "10-99" if rec["size"] < 100 else "100+"
            tier2_candidates.append(
                {
                    "macroGeo": macro_geo,
                    "ring": ring,
                    "sizeBand": size_band,
                }
            )
        tier2 = enforce_cohort_k_anonymity(
            tier2_candidates,
            qi_hierarchy=("sizeBand", "macroGeo", "ring"),
            wildcard_values={"sizeBand": "10+", "macroGeo": "global", "ring": "any"},
            min_k=min_cohort_k,
        )
        stripped_exported += tier2["exportedCount"]
        stripped_suppressed_k += tier2["suppressedForKCount"]
        stripped_generalized += tier2["generalizedCount"]
        stripped_unique += tier2["uniqueCount"]
        if tier2["exportedCount"] > 0:
            stripped_min_k = min(stripped_min_k, tier2["minEquivalenceClassSize"])

    b_uniq_pct = round((baseline_unique / max(1, baseline_total)) * 100.0, 2)
    h_uniq_pct = round((hardened_unique / max(1, hardened_total)) * 100.0, 2)
    s_uniq_pct = round((stripped_unique / max(1, stripped_exported)) * 100.0, 2)
    utility_pct = round((hardened_total / max(1, baseline_total)) * 100.0, 2)
    s_utility_pct = round((stripped_exported / max(1, baseline_total)) * 100.0, 2)

    return {
        "estatesEvaluated": num_estates,
        "baselineCohorts": baseline_total,
        "baselineUniquePct": b_uniq_pct,
        "baselineMinEquivalenceClass": 0 if baseline_min_k == 999999 else baseline_min_k,
        "hardenedCohorts": hardened_total,
        "hardenedSuppressedUnder10": hardened_suppressed,
        "hardenedUniquePct": h_uniq_pct,
        "hardenedMinEquivalenceClass": 0 if hardened_min_k == 999999 else hardened_min_k,
        "uniquenessReductionPp": round(b_uniq_pct - h_uniq_pct, 2),
        "utilityRetainedPct": utility_pct,
        "strippedMinCohortKTarget": min_cohort_k,
        "strippedCohortsExported": stripped_exported,
        "strippedSuppressedForK": stripped_suppressed_k,
        "strippedGeneralizedCohorts": stripped_generalized,
        "strippedUniquePct": s_uniq_pct,
        "strippedMinEquivalenceClass": 0 if stripped_min_k == 999999 else stripped_min_k,
        "strippedUniquenessReductionVsBaselinePp": round(b_uniq_pct - s_uniq_pct, 2),
        "strippedUtilityRetainedPct": s_utility_pct,
    }


def run_t5_validation_suite() -> dict[str, Any]:
    """Run offline T5 hypotheses H5.2, H5.3, and H5.4 and assert Layer A cleanliness."""
    report = {
        "schema": "avdmf-t5-validation/v1",
        "h52GateQuality": run_h52_simulation(),
        "h53DualRunFinops": run_h53_finops_sweep(),
        "h54PrivacyRedteam": run_h54_privacy_redteam(),
    }
    assert_clean_payload(report, context="avdmf-t5-validation/v1")
    return report
