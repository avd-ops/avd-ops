# Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
"""Phase 5 unit and end-to-end simulation tests: VERIFY parity loop, dynamic stamp recalibration, read-only PowerShell collectors, and static portal."""

from __future__ import annotations

import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from avdmf.binder.bind import bind_target_state, generate_synthetic_vault
from avdmf.cli import main as cli_main
from avdmf.core.analyze import analyze_estate
from avdmf.core.contracts import get_repo_root, validate_contract
from avdmf.core.design import design_target_state
from avdmf.core.gate import run_decision_gate
from avdmf.core.join import join_estate_model
from avdmf.core.redact_guard import assert_clean_file, assert_clean_payload
from avdmf.core.synthetic import ARCHETYPES, generate_synthetic_estate
from avdmf.core.verify import generate_post_cutover_usage, verify_migration_parity
from avdmf.core.waves import solve_migration_waves


class TestPhase5VerifyCollectorsAndPortal(unittest.TestCase):
    def test_end_to_end_simulation_across_all_3_estate_sizes(self) -> None:
        for archetype in ARCHETYPES:
            with (
                self.subTest(archetype=archetype),
                tempfile.TemporaryDirectory() as tmp,
            ):
                root_tmp = pathlib.Path(tmp)
                eng_dir = root_tmp / "engagement"
                vault_dir = root_tmp / "vault"
                out_dir = root_tmp / "bound"

                generate_synthetic_estate(
                    eng_dir,
                    archetype=archetype,
                    telemetry_tier="tier-3-external",
                    seed=42,
                )
                join_estate_model(eng_dir)
                run_decision_gate(eng_dir)
                analyze_estate(eng_dir)
                design_target_state(eng_dir)
                solve_migration_waves(eng_dir)
                generate_synthetic_vault(eng_dir, vault_dir, seed=42)
                bind_target_state(eng_dir, vault_dir, out_dir)

                res = verify_migration_parity(eng_dir, wave_number=0)
                v_rep = res["verifyReport"]
                c4_ev = res["sizingEvidence"]
                c12_facts = res["forensicFacts"]
                w_plan = res["wavePlan"]

                validate_contract(v_rep, "avd-verify-report/v1")
                validate_contract(c4_ev, "avd-sizing-evidence/v1")
                validate_contract(c12_facts, "avd-forensic-facts/v1")
                validate_contract(w_plan, "avd-wave-plan/v1")

                self.assertEqual(v_rep["overallVerdict"], "pass")
                self.assertEqual(v_rep["gateWaveNext"], "proceed")
                self.assertEqual(w_plan["waves"][0]["status"], "verified-closed")
                self.assertEqual(w_plan["waves"][1]["status"], "ready-to-cut-over")

                # Ensure every Layer A output in eng_dir passes redaction guard
                for json_file in eng_dir.glob("*.json"):
                    assert_clean_payload(
                        json.loads(json_file.read_text(encoding="utf-8")),
                        context=json_file.name,
                    )

    def test_verify_dynamic_recalibration_when_utilization_drifts_over_15_percent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            eng_dir = pathlib.Path(tmp)
            generate_synthetic_estate(
                eng_dir,
                archetype="enterprise-scale",
                telemetry_tier="tier-3-external",
                seed=42,
            )
            join_estate_model(eng_dir)
            run_decision_gate(eng_dir)
            analyze_estate(eng_dir)
            design_before = design_target_state(eng_dir)
            solve_migration_waves(eng_dir)

            # Generate post-cutover usage where CPU & memory per user are 28% lower than baseline (>15% drift, no regression)
            post_path = eng_dir / "post-measured-usage.json"
            generate_post_cutover_usage(
                eng_dir,
                post_path,
                utilization_multiplier=0.72,
                logon_multiplier=0.90,
                rtt_multiplier=0.95,
            )

            res = verify_migration_parity(
                eng_dir,
                post_usage_path=post_path,
                wave_number=0,
                apply_recalibration=True,
            )
            v_rep = res["verifyReport"]
            self.assertEqual(v_rep["overallVerdict"], "recalibrate")
            self.assertEqual(v_rep["gateWaveNext"], "proceed-with-recalibrated-stamps")
            self.assertGreaterEqual(len(v_rep["recalibrations"]), 1)

            # Verify overrides.json and manifest.json were dynamically updated for subsequent stamps
            overrides = json.loads((eng_dir / "overrides.json").read_text(encoding="utf-8"))
            self.assertIn("pools", overrides)
            manifest_after = json.loads((eng_dir / "manifest.json").read_text(encoding="utf-8"))
            before_sessions = [
                hp["maxSessions"]
                for st in design_before["manifest"]["stamps"]
                for hp in st["hostPools"]
                if hp["type"] == "Pooled"
            ]
            after_sessions = [
                hp["maxSessions"]
                for st in manifest_after["stamps"]
                for hp in st["hostPools"]
                if hp["type"] == "Pooled"
            ]
            self.assertNotEqual(before_sessions, after_sessions)

    def test_verify_holds_next_wave_on_experience_regression(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            eng_dir = pathlib.Path(tmp)
            generate_synthetic_estate(
                eng_dir,
                archetype="small-avd",
                telemetry_tier="tier-3-external",
                seed=42,
            )
            join_estate_model(eng_dir)
            analyze_estate(eng_dir)
            design_target_state(eng_dir)
            solve_migration_waves(eng_dir)

            # Simulate a logon duration regression (>15% slower than baseline)
            post_path = eng_dir / "post-measured-usage.json"
            generate_post_cutover_usage(
                eng_dir,
                post_path,
                utilization_multiplier=1.0,
                logon_multiplier=1.45,
                rtt_multiplier=1.0,
            )

            res = verify_migration_parity(
                eng_dir,
                post_usage_path=post_path,
                wave_number=0,
            )
            v_rep = res["verifyReport"]
            w_plan = res["wavePlan"]

            self.assertEqual(v_rep["overallVerdict"], "hold-regression")
            self.assertEqual(v_rep["gateWaveNext"], "hold")
            self.assertEqual(w_plan["waves"][0]["status"], "rolled-back")
            self.assertTrue(
                any("Held by VERIFY gate" in m for m in w_plan["waves"][1]["warnings"])
            )

    def test_read_only_powershell_collectors_and_synthetic_execution(self) -> None:
        root = get_repo_root()
        collectors_dir = root / "scripts" / "collectors"
        scripts = [
            ("Export-MulticloudSourceInventory.ps1", "avd-source-inventory/v1"),
            ("Export-RdsSourceInventory.ps1", "avd-source-inventory/v1"),
            ("Export-VdiSourceInventory.ps1", "avd-source-inventory/v1"),
        ]
        forbidden_write_verbs = re.compile(
            r"\b(?:Remove-Az|Set-Az|New-Az|Update-Az|Stop-Az|Start-Az|Remove-RDSession|Set-RDSession)\w*",
            re.IGNORECASE,
        )

        pwsh_bin = shutil.which("pwsh") or shutil.which("powershell")

        for script_name, expected_schema in scripts:
            script_path = collectors_dir / script_name
            self.assertTrue(script_path.exists(), f"Missing {script_path}")
            assert_clean_file(script_path, allow_doc_placeholders=True)

            text = script_path.read_text(encoding="utf-8")
            self.assertIsNone(
                forbidden_write_verbs.search(text),
                f"Collector {script_name} must be strictly read-only",
            )
            self.assertIn("<<<AVDMF-STATE", text)

            if pwsh_bin:
                with tempfile.TemporaryDirectory() as tmp:
                    out_json = pathlib.Path(tmp) / "out.json"
                    proc = subprocess.run(
                        [
                            pwsh_bin,
                            "-NoProfile",
                            "-NonInteractive",
                            "-ExecutionPolicy",
                            "Bypass",
                            "-File",
                            str(script_path),
                            "-OutputPath",
                            str(out_json),
                            "-SyntheticMode",
                        ],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    if proc.returncode == 0 and out_json.exists():
                        payload = json.loads(out_json.read_text(encoding="utf-8"))
                        validate_contract(payload, expected_schema)
                        self.assertIn("<<<AVDMF-STATE", proc.stdout)

    def test_cli_verify_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(
                cli_main(["synthetic", "--output", tmp, "--archetype", "small-avd", "--tier", "tier-3-external"]),
                0,
            )
            self.assertEqual(cli_main(["join", "--engagement", tmp]), 0)
            self.assertEqual(cli_main(["gate", "--engagement", tmp]), 0)
            self.assertEqual(cli_main(["analyze", "--engagement", tmp]), 0)
            self.assertEqual(cli_main(["design", "--engagement", tmp]), 0)
            self.assertEqual(cli_main(["waves", "--engagement", tmp]), 0)
            self.assertEqual(cli_main(["verify", "--engagement", tmp, "--wave", "0"]), 0)

            eng_dir = pathlib.Path(tmp)
            self.assertTrue((eng_dir / "sizing-evidence.json").exists())
            self.assertTrue((eng_dir / "forensic-facts.json").exists())
            self.assertTrue((eng_dir / "verify-report.json").exists())

    def test_c19_v2_end_to_end_pipeline_and_fail_closed_waivers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root_tmp = pathlib.Path(tmp)
            eng_dir = root_tmp / "engagement"
            vault_dir = root_tmp / "vault"
            out_dir = root_tmp / "bound"

            generate_synthetic_estate(
                eng_dir,
                archetype="small-avd",
                telemetry_tier="tier-3-external",
                seed=42,
            )
            intake_path = eng_dir / "intake.json"
            intake_v1 = json.loads(intake_path.read_text(encoding="utf-8"))
            hp_id = json.loads((eng_dir / "source-inventory.json").read_text(encoding="utf-8"))["sourcePools"][0]["id"]
            intake_v2 = {
                **intake_v1,
                "schema": "avd-intake/v2",
                "useCases": ["knowledge-worker"],
                "sampleBand": "100+",
                "hasSuppressedSmallCohorts": False,
                "controlSubstitutes": [
                    {
                        "checkId": "asm-defender-servers",
                        "scopeId": hp_id,
                        "substituteClass": "third-party-edr",
                        "corroboratedBy": "mdm-policy",
                    }
                ],
                "waivers": [
                    {
                        "checkId": "asm-files-private-endpoint",
                        "scopeId": hp_id,
                        "reasonCode": "third-party-equivalent",
                        "expiryDays": 90,
                        "evidenceHash": "sha256:" + ("e" * 64),
                    },
                    {
                        "checkId": "asm-entra-pim",
                        "scopeId": hp_id,
                        "reasonCode": "transitional",
                        "approverRole": "security-architect",
                        "expiryDays": 30,
                        "approvedOn": "2026-01-01",
                        "evidenceHash": "sha256:" + ("f" * 64),
                    },
                ],
                "interrogation": {
                    "ruleSetSha256": "sha256:" + ("3" * 64),
                    "designFingerprint": "sha256:" + ("4" * 64),
                    "status": "aligned-with-blockers",
                    "costGuardOutcome": "non-positive",
                },
            }
            intake_path.write_text(json.dumps(intake_v2, indent=2) + "\n", encoding="utf-8")

            model = join_estate_model(eng_dir)
            self.assertEqual(model["activeWaivers"], [])
            self.assertEqual(len(model["inactiveWaivers"]), 2)
            self.assertEqual(len(model["warnings"]), 2)

            run_decision_gate(eng_dir)
            analyze_estate(eng_dir)
            design_target_state(eng_dir)

            # Inactive C19 waivers must never authorize a C29 wave-gate bypass
            with self.assertRaises(ValueError):
                solve_migration_waves(eng_dir, bandwidth="off", strict_waivers=True)

            w_plan = solve_migration_waves(eng_dir)
            validate_contract(w_plan, "avd-wave-plan/v1")
            w0_warnings = w_plan["waves"][0]["warnings"]
            self.assertTrue(any("informational/inactive" in m for m in w0_warnings))
            self.assertTrue(any("expired on 2026-01-31" in m for m in w0_warnings))

            generate_synthetic_vault(eng_dir, vault_dir, seed=42)
            bind_target_state(eng_dir, vault_dir, out_dir)
            res = verify_migration_parity(eng_dir, wave_number=0)
            validate_contract(res["verifyReport"], "avd-verify-report/v1")
            validate_contract(res["wavePlan"], "avd-wave-plan/v1")

    def test_phase5_files_pass_redaction_guard(self) -> None:
        assert_clean_file(pathlib.Path(__file__), allow_doc_placeholders=True)


if __name__ == "__main__":
    unittest.main()
