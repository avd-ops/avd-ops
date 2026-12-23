# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
"""Phase 4 unit and integration tests: configurable 4-factor Wave Solver, 3-path profile migration selector, cutover bundles, and C17 run records."""

from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

import jsonschema

from avdmf.binder.bind import bind_target_state, generate_synthetic_vault
from avdmf.cli import main as cli_main
from avdmf.core.analyze import analyze_estate
from avdmf.core.contracts import load_schema, validate_contract
from avdmf.core.design import design_target_state
from avdmf.core.gate import run_decision_gate
from avdmf.core.join import join_estate_model
from avdmf.core.redact_guard import assert_clean_file, assert_clean_payload
from avdmf.core.synthetic import ARCHETYPES, TELEMETRY_TIERS, generate_synthetic_estate
from avdmf.core.waves import (
    select_profile_migration_path,
    solve_migration_waves,
)


class TestPhase4WavesAndCutover(unittest.TestCase):
    def test_profile_migration_path_selection_all_three_paths(self) -> None:
        # Path 1: OneDrive KFM enabled
        p1, claims1 = select_profile_migration_path(
            {"oneDriveKfmEnabled": True, "profileFormat": "fslogix-vhdx", "onPremisesSidSynced": True},
            {"profileSizeGiB": {"p50": 6.0, "p95": 12.0}},
        )
        self.assertEqual(p1, "path-1-fresh-kfm")
        self.assertTrue(len(claims1) >= 1)

        # Path 1 via small profile (< 1 GiB) even when KFM is false
        p1_small, _ = select_profile_migration_path(
            {"oneDriveKfmEnabled": False, "profileFormat": "fslogix-vhdx", "onPremisesSidSynced": True},
            {"profileSizeGiB": {"p50": 0.4, "p95": 0.8}},
        )
        self.assertEqual(p1_small, "path-1-fresh-kfm")

        # Path 2: FSLogix VHDX with hybrid SID synced and KFM off
        p2, claims2 = select_profile_migration_path(
            {"oneDriveKfmEnabled": False, "profileFormat": "fslogix-vhdx", "onPremisesSidSynced": True},
            {"profileSizeGiB": {"p50": 9.0, "p95": 18.5}},
        )
        self.assertEqual(p2, "path-2-azcopy-sid-guard")
        self.assertTrue(len(claims2) >= 1)

        # Path 3: RDS UPD or third-party VDI container without KFM, or unsynced SID
        p3_upd, claims3 = select_profile_migration_path(
            {"oneDriveKfmEnabled": False, "profileFormat": "rds-upd", "onPremisesSidSynced": True},
            {"profileSizeGiB": {"p50": 5.0, "p95": 8.0}},
        )
        self.assertEqual(p3_upd, "path-3-profile-transform")
        self.assertTrue(len(claims3) >= 1)

        p3_unsynced, _ = select_profile_migration_path(
            {"oneDriveKfmEnabled": False, "profileFormat": "fslogix-vhdx", "onPremisesSidSynced": False},
            {"profileSizeGiB": {"p50": 9.0, "p95": 18.5}},
        )
        self.assertEqual(p3_unsynced, "path-3-profile-transform")

    def test_wave_solver_across_all_3_estates_and_3_tiers(self) -> None:
        expected_users = {
            "small-avd": 150,
            "hybrid-rds-vdi": 2500,
            "enterprise-scale": 25000,
        }
        for archetype in ARCHETYPES:
            for tier in TELEMETRY_TIERS:
                with self.subTest(archetype=archetype, tier=tier):
                    with tempfile.TemporaryDirectory() as tmp:
                        eng_dir = pathlib.Path(tmp)
                        generate_synthetic_estate(
                            eng_dir,
                            archetype=archetype,
                            telemetry_tier=tier,
                            seed=42,
                        )
                        join_estate_model(eng_dir)
                        run_decision_gate(eng_dir)
                        analyze_estate(eng_dir)
                        design_target_state(eng_dir)
                        plan = solve_migration_waves(eng_dir)

                        validate_contract(plan, "avd-wave-plan/v1")
                        assert_clean_payload(plan, context="wave-plan")

                        waves = plan["waves"]
                        self.assertGreaterEqual(len(waves), 2)
                        # Verify wave-00 is pilot canary ring (1%-5% of estate, min 5)
                        w0 = waves[0]
                        self.assertEqual(w0["id"], "wave-00")
                        self.assertEqual(w0["ring"], "canary")
                        self.assertGreaterEqual(w0["userCount"], 5)
                        self.assertLessEqual(
                            w0["userCount"],
                            max(5, int(expected_users[archetype] * 0.05)),
                        )

                        # Verify user conservation across all waves
                        total_wave_users = sum(w["userCount"] for w in waves)
                        self.assertEqual(total_wave_users, expected_users[archetype])

                        if archetype == "hybrid-rds-vdi":
                            paths_used = {w["profilePath"] for w in waves}
                            self.assertIn("path-1-fresh-kfm", paths_used)
                            self.assertIn("path-2-azcopy-sid-guard", paths_used)
                            self.assertIn("path-3-profile-transform", paths_used)

    def test_4_factor_wave_constraints_enforce_warn_off(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            eng_dir = pathlib.Path(tmp)
            generate_synthetic_estate(
                eng_dir,
                archetype="hybrid-rds-vdi",
                telemetry_tier="tier-3-external",
                seed=42,
            )
            join_estate_model(eng_dir)
            analyze_estate(eng_dir)
            design_target_state(eng_dir)

            # Configure tight bandwidth & capacity and mark stamp-01 unready via overrides.json
            overrides = {
                "maxUsersPerWave": 200,
                "weeklyHelpDeskCapacity": 300,
                "maintenanceWindowHours": 1.0,
                "profileBandwidthGiBPerHour": 50.0,
                "stampReadiness": {
                    "stamp-01": False,
                },
            }
            (eng_dir / "overrides.json").write_text(json.dumps(overrides), encoding="utf-8")

            # 1. All 4 factors set to 'enforce'
            plan_enf = solve_migration_waves(
                eng_dir,
                affinity="enforce",
                bandwidth="enforce",
                capacity="enforce",
                stamp_ready="enforce",
            )
            self.assertEqual(
                plan_enf["constraints"],
                {
                    "affinity": "enforce",
                    "bandwidth": "enforce",
                    "capacity": "enforce",
                    "stampReady": "enforce",
                },
            )
            for w in plan_enf["waves"]:
                self.assertLessEqual(w["userCount"], 200)
                if w["stampId"] == "stamp-01":
                    self.assertEqual(w["status"], "waiting-stamp-readiness")

            # 2. All 4 factors set to 'warn' -> fewer waves (unsplit by capacity/bandwidth), but advisory warnings populated
            plan_warn = solve_migration_waves(
                eng_dir,
                affinity="warn",
                bandwidth="warn",
                capacity="warn",
                stamp_ready="warn",
            )
            self.assertLess(len(plan_warn["waves"]), len(plan_enf["waves"]))
            all_warnings = [msg for w in plan_warn["waves"] for msg in w["warnings"]]
            self.assertTrue(any("capacity=warn" in m for m in all_warnings))
            self.assertTrue(any("bandwidth=warn" in m for m in all_warnings))
            self.assertTrue(any("stampReady=warn" in m for m in all_warnings))
            self.assertTrue(any("affinity=warn" in m for m in all_warnings))

            # 3. All 4 factors set to 'off' without waivers -> no splitting by capacity/bandwidth, ADR 0063 deprecation warnings emitted
            plan_off = solve_migration_waves(
                eng_dir,
                affinity="off",
                bandwidth="off",
                capacity="off",
                stamp_ready="off",
            )
            self.assertEqual(len(plan_off["waves"]), len(plan_warn["waves"]))
            off_warnings = [msg for w in plan_off["waves"] for msg in w["warnings"]]
            self.assertEqual(len(off_warnings), 4)
            self.assertTrue(all("Deprecated:" in m and "expiring waiver" in m for m in off_warnings))

    def test_cutover_bundles_and_c17_run_records_across_all_3_estates(self) -> None:
        c17_schema = load_schema("avd-run-record/v1")
        validator = jsonschema.Draft202012Validator(c17_schema)

        for archetype in ARCHETYPES:
            with self.subTest(archetype=archetype):
                with tempfile.TemporaryDirectory() as tmp:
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
                    wave_plan = solve_migration_waves(eng_dir)
                    generate_synthetic_vault(eng_dir, vault_dir, seed=42)
                    summary = bind_target_state(eng_dir, vault_dir, out_dir)

                    self.assertEqual(len(summary["waves"]), len(wave_plan["waves"]))

                    waves_dir = out_dir / "waves"
                    runs_dir = out_dir / "runs"
                    self.assertTrue(waves_dir.exists())
                    self.assertTrue(runs_dir.exists())

                    for w_info in summary["waves"]:
                        wid = w_info["waveId"]
                        for suffix in ("prestage", "cutover", "rollback", "decommission"):
                            ps1_path = waves_dir / f"{wid}-{suffix}.ps1"
                            self.assertTrue(ps1_path.exists())
                            text = ps1_path.read_text(encoding="utf-8")
                            self.assertIn("<<<AVDMF-STATE", text)
                            if suffix == "cutover":
                                # Cutover script must never delete source pools or containers
                                self.assertNotIn("Remove-AzWvdHostPool", text)
                                self.assertNotIn("Remove-AzStorageShare", text)
                            if suffix == "decommission":
                                # Decommission script must enforce VerifiedBackupSha256 or -DiscardLastCopy
                                self.assertIn("-DiscardLastCopy", text)
                                self.assertIn("VerifiedBackupSha256", text)
                            if w_info["migrationStrategy"] == "in-place-upgrade":
                                self.assertIn("Invoke-AvdHostRotation.ps1", text)

                        run_json_path = runs_dir / w_info["runId"] / "run.json"
                        self.assertTrue(run_json_path.exists())
                        run_doc = json.loads(run_json_path.read_text(encoding="utf-8"))
                        self.assertEqual(list(validator.iter_errors(run_doc)), [])

    def test_cli_waves_and_bind(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root_tmp = pathlib.Path(tmp)
            eng_dir = str(root_tmp / "eng")
            vault_dir = str(root_tmp / "vault")
            out_dir = str(root_tmp / "out")

            self.assertEqual(
                cli_main(["synthetic", "--output", eng_dir, "--archetype", "small-avd", "--tier", "tier-3-external"]),
                0,
            )
            self.assertEqual(cli_main(["join", "--engagement", eng_dir]), 0)
            self.assertEqual(cli_main(["gate", "--engagement", eng_dir]), 0)
            self.assertEqual(cli_main(["analyze", "--engagement", eng_dir]), 0)
            self.assertEqual(cli_main(["design", "--engagement", eng_dir]), 0)
            self.assertEqual(
                cli_main(
                    [
                        "waves",
                        "--engagement",
                        eng_dir,
                        "--affinity",
                        "enforce",
                        "--bandwidth",
                        "warn",
                        "--capacity",
                        "enforce",
                        "--stamp-ready",
                        "enforce",
                    ]
                ),
                0,
            )
            self.assertEqual(
                cli_main(["bind", "--engagement", eng_dir, "--vault", vault_dir, "--output", out_dir]),
                0,
            )
            self.assertTrue((pathlib.Path(eng_dir) / "wave-plan.json").exists())
            self.assertTrue((pathlib.Path(out_dir) / "waves" / "wave-00-cutover.ps1").exists())

    def test_phase4_files_pass_redaction_guard(self) -> None:
        assert_clean_file(pathlib.Path(__file__), allow_doc_placeholders=True)


if __name__ == "__main__":
    unittest.main()
