# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
"""Phase 9 tests: 7 migration-delivery gap mechanics (ADR 0063), waiver enforcement, and T5 offline simulator."""

from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from avdmf.cli import main as cli_main
from avdmf.core.analyze import analyze_estate
from avdmf.core.delivery import (
    classify_verify_hold_cause,
    compute_dual_run_finops,
    compute_wave00_size,
    evaluate_app_readiness,
    evaluate_capacity_state,
    evaluate_ponr_rollback,
    evaluate_wave_completion,
    validate_wave_waivers,
)
from avdmf.core.design import design_target_state
from avdmf.core.gate import run_decision_gate
from avdmf.core.join import join_estate_model
from avdmf.core.redact_guard import assert_clean_payload
from avdmf.core.synthetic import generate_synthetic_estate
from avdmf.core.t5_simulator import run_t5_validation_suite
from avdmf.core.waves import solve_migration_waves

VALID_HASH = "sha256:" + ("b" * 64)


class TestPhase9DeliveryGapsAndT5(unittest.TestCase):
    def test_wave00_formula_boundaries(self) -> None:
        self.assertEqual(compute_wave00_size(3), 3)
        self.assertEqual(compute_wave00_size(20), 5)
        self.assertEqual(compute_wave00_size(80), 5)
        self.assertEqual(compute_wave00_size(1000), 30)
        self.assertEqual(compute_wave00_size(10000), 250)

    def test_gap1_app_readiness_and_unclassified_default(self) -> None:
        apps = [
            {
                "appId": "app-01",
                "criticality": "unclassified",
                "packagingState": "ready",
                "uatSignedOff": True,
                "uatExpiresOn": "2027-02-01",
                "remediationLeadDays": 14,
            }
        ]
        res_block = evaluate_app_readiness(apps, as_of_date="2026-12-23")
        self.assertEqual(res_block["status"], "blocked")
        self.assertEqual(res_block["earliestEligibleDate"], "2027-01-06")

        res_defer = evaluate_app_readiness(apps, as_of_date="2026-12-23", unclassified_policy="defer-to-remediated")
        self.assertEqual(res_defer["status"], "unresolved")

        with self.assertRaises(ValueError):
            evaluate_app_readiness(apps, as_of_date="2026-12-23", unclassified_policy="pass")

        expired = evaluate_app_readiness(
            [
                {
                    "appId": "app-02",
                    "criticality": "critical",
                    "packagingState": "ready",
                    "uatSignedOff": True,
                    "uatExpiresOn": "2026-12-01",
                    "remediationLeadDays": 7,
                }
            ],
            as_of_date="2026-12-23",
        )
        self.assertEqual(expired["status"], "blocked")
        self.assertTrue(any("expired" in b for b in expired["blockers"]))

    def test_gap2_three_state_capacity_model(self) -> None:
        granted = evaluate_capacity_state(
            {"state": "quota-granted", "stableUtilizationObserved": True},
            cutover_utc="2026-12-25T02:00:00Z",
        )
        self.assertFalse(granted["cutoverReady"])
        self.assertFalse(granted["allowCommitmentProcurement"])
        self.assertEqual(granted["reason"], "capacity-not-validated-for-window")

        stale = evaluate_capacity_state(
            {
                "state": "capacity-validated",
                "validatedAtUtc": "2026-12-18T00:00:00Z",
                "stableUtilizationObserved": True,
            },
            cutover_utc="2026-12-25T02:00:00Z",
            recheck_lead_hours=72,
        )
        self.assertFalse(stale["cutoverReady"])
        self.assertTrue(stale["recheckRequired"])

        ready = evaluate_capacity_state(
            {
                "state": "capacity-validated",
                "validatedAtUtc": "2026-12-24T00:00:00Z",
                "stableUtilizationObserved": True,
            },
            cutover_utc="2026-12-25T02:00:00Z",
            recheck_lead_hours=72,
        )
        self.assertTrue(ready["cutoverReady"])
        self.assertTrue(ready["allowCommitmentProcurement"])

    def test_gap3_step_function_dual_run_finops(self) -> None:
        waves = [
            {"id": "wave-00", "userCount": 500, "plannedWeek": 2, "watchWindowWeeks": 2},
            {"id": "wave-01", "userCount": 500, "plannedWeek": 6, "watchWindowWeeks": 2},
        ]
        # Open-ended lease that stays active until all dependent waves finish -> stall costs real money
        open_obligations = [
            {
                "id": "dc-lease",
                "monthlyUsd": 40000.0,
                "dependentWaveIds": ["wave-00", "wave-01"],
                "contractEndWeek": None,
            }
        ]
        res_open = compute_dual_run_finops(
            waves,
            target_var_usd_per_user_mo=40.0,
            source_var_usd_per_user_mo=20.0,
            migration_cost_per_wave_usd=5000.0,
            fixed_obligations=open_obligations,
            stall_weeks=6,
            stall_after_wave_index=1,
        )
        self.assertGreater(res_open["stallCostOfDelayUsd"], 0.0)
        self.assertGreater(res_open["linearUnderstatementUsd"], 0.0)

        # Fixed locked-in contract where target variable > source variable -> stalling delays higher target compute meter
        locked_obligations = [
            {
                "id": "dc-lease-locked",
                "monthlyUsd": 40000.0,
                "dependentWaveIds": ["wave-00", "wave-01"],
                "contractEndWeek": 16,
            }
        ]
        res_locked = compute_dual_run_finops(
            waves,
            target_var_usd_per_user_mo=40.0,
            source_var_usd_per_user_mo=20.0,
            migration_cost_per_wave_usd=5000.0,
            fixed_obligations=locked_obligations,
            stall_weeks=6,
            stall_after_wave_index=1,
        )
        self.assertLess(res_locked["stallCostOfDelayUsd"], 0.0)
        self.assertGreater(res_locked["linearUnderstatementUsd"], 0.0)

    def test_gap4_waivers_and_waves_strict_mode(self) -> None:
        res_bad = validate_wave_waivers(
            {"capacity": "off"},
            [
                {
                    "gateId": "capacity",
                    "ownerRole": "lead-architect",
                    "reasonCode": "executive-deadline",
                    "expiresOn": "2026-12-01",
                    "evidenceHash": VALID_HASH,
                }
            ],
            as_of_date="2026-12-23",
            strict_waivers=True,
        )
        self.assertFalse(res_bad["valid"])

        res_ok = validate_wave_waivers(
            {"capacity": "off"},
            [
                {
                    "gateId": "capacity",
                    "ownerRole": "lead-architect",
                    "reasonCode": "compensating-control",
                    "expiresOn": "2027-02-01",
                    "evidenceHash": VALID_HASH,
                }
            ],
            as_of_date="2026-12-23",
            strict_waivers=True,
        )
        self.assertTrue(res_ok["valid"])

        with tempfile.TemporaryDirectory() as tmp:
            eng = pathlib.Path(tmp)
            generate_synthetic_estate(eng, archetype="small-avd", telemetry_tier="tier-3-external", seed=7)
            join_estate_model(eng)
            run_decision_gate(eng)
            analyze_estate(eng)
            design_target_state(eng)

            with self.assertRaises(ValueError):
                solve_migration_waves(eng, capacity="off", strict_waivers=True, now_utc="2026-12-23T00:00:00Z")

            plan = solve_migration_waves(
                eng,
                capacity="off",
                waivers=[
                    {
                        "gateId": "capacity",
                        "ownerRole": "lead-architect",
                        "reasonCode": "compensating-control",
                        "expiresOn": "2027-02-01",
                        "evidenceHash": VALID_HASH,
                    }
                ],
                strict_waivers=True,
                now_utc="2026-12-23T00:00:00Z",
            )
            self.assertEqual(plan["generatedUtc"], "2026-12-23T00:00:00Z")
            self.assertEqual(len(plan["waivers"]), 1)

    def test_gap5_ponr_first_target_write(self) -> None:
        pre = evaluate_ponr_rollback("path-2-azcopy-sid-guard", target_write_count=0)
        self.assertFalse(pre["ponrReached"])
        self.assertTrue(pre["rollbackAllowed"])

        unfenced = evaluate_ponr_rollback(
            "path-2-azcopy-sid-guard",
            target_write_count=5,
            rollback_attestation={"writeFenced": False, "reconciliationMode": "reverse-sync"},
        )
        self.assertTrue(unfenced["ponrReached"])
        self.assertFalse(unfenced["rollbackAllowed"])

        loss_no_approver = evaluate_ponr_rollback(
            "path-3-profile-transform",
            target_write_count=3,
            rollback_attestation={"writeFenced": True, "reconciliationMode": "accept-data-loss"},
        )
        self.assertFalse(loss_no_approver["rollbackAllowed"])

        approved = evaluate_ponr_rollback(
            "path-3-profile-transform",
            target_write_count=3,
            rollback_attestation={
                "writeFenced": True,
                "reconciliationMode": "accept-data-loss",
                "dataLossApprovedByRole": "service-owner",
            },
        )
        self.assertTrue(approved["rollbackAllowed"])

    def test_gap6_partial_wave_and_zombie_dual_access(self) -> None:
        blocked = evaluate_wave_completion(
            100,
            cohort_counts={"accepted": 72, "deferred": 20, "rolled-back": 8},
            zombie_dual_access_users=4,
            watch_window_clear=True,
        )
        self.assertEqual(blocked["completionRate"], 0.72)
        self.assertEqual(blocked["carryOverUsers"], 28)
        self.assertFalse(blocked["decommissionAllowed"])

        ok = evaluate_wave_completion(
            100,
            cohort_counts={"accepted": 100},
            zombie_dual_access_users=0,
            watch_window_clear=True,
        )
        self.assertTrue(ok["decommissionAllowed"])

    def test_gap7_verify_hold_cause_and_bau_handoff(self) -> None:
        id_gap = classify_verify_hold_cause(
            {"verdict": "pass"},
            identity_parity={"kerberosReady": False},
            bau_signoff={"serviceOwnerAccepted": True, "helpDeskReady": True},
        )
        self.assertEqual(id_gap["holdClassification"], "identity-policy-parity-gap")
        self.assertFalse(id_gap["bauHandoffReady"])

        drift = classify_verify_hold_cause(
            {"verdict": "hold-regression"},
            condition_deltas={"workloadDeltaPct": 22.0},
            identity_parity={"kerberosReady": True},
            bau_signoff={"serviceOwnerAccepted": True, "helpDeskReady": True},
        )
        self.assertEqual(drift["holdClassification"], "external-condition-drift")

        infra_only = classify_verify_hold_cause(
            {"verdict": "pass"},
            identity_parity={"kerberosReady": True},
            bau_signoff={"serviceOwnerAccepted": False, "helpDeskReady": True},
        )
        self.assertTrue(infra_only["c30InfraPass"])
        self.assertFalse(infra_only["bauHandoffReady"])

    def test_t5_validation_suite_and_cli(self) -> None:
        report = run_t5_validation_suite()
        assert_clean_payload(report, context="test-t5")
        self.assertEqual(report["h52GateQuality"]["estatesEvaluated"], 100)
        self.assertEqual(report["h53DualRunFinops"]["scenarioCount"], 40)
        self.assertEqual(report["h54PrivacyRedteam"]["estatesEvaluated"], 20)

        with tempfile.TemporaryDirectory() as tmp:
            out_path = pathlib.Path(tmp) / "t5.json"
            rc = cli_main(["t5-eval", "--out", str(out_path)])
            self.assertEqual(rc, 0)
            loaded = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(loaded["schema"], "avdmf-t5-validation/v1")


if __name__ == "__main__":
    unittest.main()
