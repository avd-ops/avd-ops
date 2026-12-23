# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
"""Phase 2 unit and integration tests: ANALYZE and SHARD & DESIGN across all 3 synthetic estate sizes and 3 tiers."""

from __future__ import annotations

import hashlib
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from avdmf.cli import main as cli_main
from avdmf.core.analyze import (
    analyze_estate,
    classify_migration_strategy,
    evaluate_ad_to_entra_gate,
    jaccard_similarity,
    rationalize_apps,
)
from avdmf.core.contracts import (
    load_app_catalog,
    load_fact_register_additions,
    load_migration_readiness_standards,
    load_scale_and_sharding_standards,
    load_use_cases_library,
    validate_contract,
)
from avdmf.core.design import (
    AZURE_FILES_PACK_CAPACITY_GIB,
    AZURE_FILES_PACK_PEAK_IOPS,
    DEFAULT_MAX_HOSTS_PER_POOL,
    DEFAULT_MAX_HOSTS_PER_STAMP,
    DEFAULT_MAX_USERS_PER_STAMP,
    design_target_state,
)
from avdmf.core.gate import run_decision_gate
from avdmf.core.join import join_estate_model
from avdmf.core.redact_guard import assert_clean_file, assert_clean_payload
from avdmf.core.synthetic import ARCHETYPES, TELEMETRY_TIERS, generate_synthetic_estate


class TestPhase2AnalyzeAndDesign(unittest.TestCase):
    def test_persona_matching_and_breaks_rules_against_use_cases_yaml(self) -> None:
        lib = load_use_cases_library()
        valid_persona_ids = {e["id"] for e in lib["entries"] if e["kind"] == "persona"}
        valid_overlay_ids = {e["id"] for e in lib["entries"] if e["kind"] == "overlay"}

        with tempfile.TemporaryDirectory() as tmp:
            eng_dir = pathlib.Path(tmp)
            generate_synthetic_estate(
                eng_dir,
                archetype="enterprise-scale",
                telemetry_tier="tier-3-external",
                seed=42,
            )
            join_estate_model(eng_dir)
            report = analyze_estate(eng_dir)
            validate_contract(report, "avd-analysis-report/v1")

            self.assertEqual(len(report["pools"]), 7)
            matched_personas = {p["personaId"] for p in report["pools"]}
            self.assertTrue(matched_personas.issubset(valid_persona_ids))
            self.assertIn("task-worker", matched_personas)
            self.assertIn("knowledge-worker", matched_personas)
            self.assertIn("developer", matched_personas)
            self.assertIn("graphics-power", matched_personas)

            for p in report["pools"]:
                self.assertTrue(set(p["overlays"]).issubset(valid_overlay_ids))
                for brk in p["breaksApplied"]:
                    self.assertTrue(len(brk["claims"]) >= 1)

            # Verify graphics pool broke from knowledge-worker to graphics-power via use-cases.yaml breaks
            gpu_pools = [p for p in report["pools"] if p["targetPattern"] == "Gpu"]
            self.assertEqual(len(gpu_pools), 1)
            self.assertEqual(gpu_pools[0]["personaId"], "graphics-power")
            self.assertTrue(
                any(b["outcome"] == "to:graphics-power" for b in gpu_pools[0]["breaksApplied"])
            )

    def test_app_catalog_rationalization_and_clustering(self) -> None:
        catalog = load_app_catalog()
        entries = catalog["entries"]

        res = rationalize_apps(
            ["microsoft-365-apps", "microsoft-teams", "skype-for-business", "custom-lob-app"],
            entries,
            delivery_kind="Desktop",
        )
        self.assertIn("microsoft-m365-apps-16", res["image"])
        self.assertIn("microsoft-teams-2", res["image"])
        self.assertIn("microsoft-skype-for-business-16", res["retire"])
        self.assertEqual(res["unknown"], 1)

        self.assertEqual(jaccard_similarity({"a", "b"}, {"b", "c"}), round(1 / 3, 4))
        self.assertEqual(jaccard_similarity(set(), set()), 1.0)

    def test_ad_to_entra_readiness_gate_all_three_states(self) -> None:
        intake_entra = {"identityConstraints": "entra-only", "preferredRegions": ["eastus2"]}
        clean_apps = {"image": ["microsoft-m365-apps-16"], "appAttach": [], "remoteApp": [], "retire": [], "unknown": 0}

        # 1. Ready (EntraOnly)
        pool_ready = {
            "id": "hp-11111111",
            "platform": "avd",
            "location": "eastus2",
            "identityMode": "entra-only",
            "onPremisesSidSynced": True,
            "profileFormat": "fslogix-vhdx",
            "oneDriveKfmEnabled": True,
            "compatibleWithLandingZoneInPlace": True,
        }
        status, actions = evaluate_ad_to_entra_gate(pool_ready, clean_apps, intake_entra)
        self.assertEqual(status, "Ready (EntraOnly)")
        self.assertEqual(actions, [])
        strat, _ = classify_migration_strategy(pool_ready, status, intake_entra)
        self.assertEqual(strat, "in-place-upgrade")

        # 2. Remediate First
        pool_remediate = {
            "id": "src-22222222",
            "platform": "rds",
            "location": "on-premises",
            "identityMode": "ad-ds",
            "onPremisesSidSynced": True,
            "profileFormat": "rds-upd",
            "oneDriveKfmEnabled": False,
            "compatibleWithLandingZoneInPlace": False,
        }
        status2, actions2 = evaluate_ad_to_entra_gate(pool_remediate, clean_apps, intake_entra)
        self.assertEqual(status2, "Remediate First")
        self.assertTrue(len(actions2) >= 2)
        strat2, _ = classify_migration_strategy(pool_remediate, status2, intake_entra)
        self.assertEqual(strat2, "side-by-side-migrate")

        # 3. Blocked (Requires AD DS)
        pool_blocked = {
            "id": "hp-33333333",
            "platform": "avd",
            "location": "eastus2",
            "identityMode": "ad-ds",
            "onPremisesSidSynced": False,
            "profileFormat": "fslogix-vhdx",
            "oneDriveKfmEnabled": False,
            "compatibleWithLandingZoneInPlace": False,
        }
        status3, actions3 = evaluate_ad_to_entra_gate(pool_blocked, clean_apps, intake_entra)
        self.assertEqual(status3, "Blocked (Requires AD DS)")
        self.assertTrue(len(actions3) >= 1)

    def test_analyze_and_design_across_all_3_estates_and_3_tiers(self) -> None:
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
                        analysis = analyze_estate(eng_dir)
                        design = design_target_state(eng_dir)

                        manifest_v11 = design["manifest"]
                        approval_v11 = design["approval"]
                        target_v1 = design["targetStateV1"]

                        validate_contract(manifest_v11, "avd-target-state/v1.1")
                        validate_contract(approval_v11, "avd-target-approval/v1")
                        validate_contract(target_v1, "avd-target-state/v1")

                        # Verify manifest.approval.json SHA-256 matches exact bytes of manifest.json
                        manifest_bytes = (eng_dir / "manifest.json").read_bytes()
                        self.assertEqual(
                            hashlib.sha256(manifest_bytes).hexdigest(),
                            approval_v11["manifestSha256"],
                        )

                        # Check total user conservation across stamps
                        total_stamp_users = sum(s["totalUsers"] for s in manifest_v11["stamps"])
                        self.assertEqual(total_stamp_users, expected_users[archetype])

                        # Check stamp, pool, and Azure Files share ceilings
                        for stamp in manifest_v11["stamps"]:
                            self.assertLessEqual(stamp["totalUsers"], DEFAULT_MAX_USERS_PER_STAMP)
                            self.assertLessEqual(stamp["totalHosts"], DEFAULT_MAX_HOSTS_PER_STAMP)
                            share_ids_in_stamp = {sh["id"] for sh in stamp["profileShares"]}

                            for sh in stamp["profileShares"]:
                                self.assertGreaterEqual(sh["quotaGiB"], 100)
                                self.assertLessEqual(sh["quotaGiB"], AZURE_FILES_PACK_CAPACITY_GIB)
                                self.assertLessEqual(sh["estimatedPeakIops"], AZURE_FILES_PACK_PEAK_IOPS)

                            for hp in stamp["hostPools"]:
                                self.assertLessEqual(hp["hosts"], DEFAULT_MAX_HOSTS_PER_POOL)
                                self.assertIn(hp["profileShareId"], share_ids_in_stamp)
                                if tier == "tier-1-config":
                                    self.assertEqual(hp["boundBy"], "guidance")
                                    self.assertEqual(hp["confidence"], "low")
                                else:
                                    self.assertIn(hp["boundBy"], ("cpu", "memory", "guidance"))

                        # Check small-avd single-pool v1 manifest has 0 gaps and in-place-upgrade
                        if archetype == "small-avd":
                            self.assertEqual(len(manifest_v11["stamps"]), 1)
                            self.assertEqual(len(manifest_v11["stamps"][0]["hostPools"]), 1)
                            self.assertEqual(
                                manifest_v11["stamps"][0]["hostPools"][0]["migrationStrategy"],
                                "in-place-upgrade",
                            )
                            self.assertEqual(target_v1["target"]["gaps"], [])
                            self.assertIn("stamp-01", design["singlePoolStampManifestsV1"])

                        # Check enterprise-scale (25,000 users) shards into multiple stamps and pools
                        if archetype == "enterprise-scale":
                            self.assertGreaterEqual(len(manifest_v11["stamps"]), 6)
                            total_target_pools = sum(
                                len(s["hostPools"]) for s in manifest_v11["stamps"]
                            )
                            self.assertGreaterEqual(total_target_pools, 16)

    def test_memory_bound_and_unmatched_sku_cost_handling(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            eng_dir = pathlib.Path(tmp)
            generate_synthetic_estate(
                eng_dir,
                archetype="small-avd",
                telemetry_tier="tier-3-external",
                seed=7,
            )
            # Modify measured-usage so memory per user is very high relative to CPU (memory-bound on D8s_v5)
            mu_path = eng_dir / "measured-usage.json"
            mu = json.loads(mu_path.read_text(encoding="utf-8"))
            mu["groups"][0]["cpuPerUserCores"] = {"p50": 0.15, "p95": 0.25}
            mu["groups"][0]["memoryPerUserGiB"] = {"p50": 4.0, "p95": 6.0}
            mu_path.write_text(json.dumps(mu, indent=2) + "\n", encoding="utf-8")

            pool_id = mu["groups"][0]["sourcePoolId"]
            overrides = {
                "pools": {
                    pool_id: {
                        "vmSize": "Standard_D8s_v5",
                    }
                }
            }
            (eng_dir / "overrides.json").write_text(json.dumps(overrides), encoding="utf-8")

            join_estate_model(eng_dir)
            design = design_target_state(eng_dir)
            hp = design["manifest"]["stamps"][0]["hostPools"][0]
            self.assertEqual(hp["boundBy"], "memory")

            # Now override with an unpriced custom SKU to verify unmatchedLines increments without guessing price
            overrides["pools"][pool_id]["vmSize"] = "Standard_E32s_v5"
            (eng_dir / "overrides.json").write_text(json.dumps(overrides), encoding="utf-8")
            design2 = design_target_state(eng_dir)
            self.assertEqual(design2["manifest"]["cost"]["unmatchedLines"], 1)

    def test_cli_analyze_and_design_commands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(
                cli_main(["synthetic", "--output", tmp, "--archetype", "enterprise-scale", "--tier", "tier-3-external"]),
                0,
            )
            self.assertEqual(cli_main(["join", "--engagement", tmp]), 0)
            self.assertEqual(cli_main(["gate", "--engagement", tmp]), 0)
            self.assertEqual(cli_main(["analyze", "--engagement", tmp]), 0)
            self.assertEqual(cli_main(["design", "--engagement", tmp]), 0)

            eng_dir = pathlib.Path(tmp)
            self.assertTrue((eng_dir / "analysis-report.json").exists())
            self.assertTrue((eng_dir / "manifest.json").exists())
            self.assertTrue((eng_dir / "manifest.approval.json").exists())
            self.assertTrue((eng_dir / "target-state-v1.json").exists())
            self.assertTrue((eng_dir / "target-state-v1.approval.json").exists())

            for fpath in eng_dir.glob("*.json"):
                assert_clean_payload(json.loads(fpath.read_text(encoding="utf-8")))

    def test_phase2_files_pass_redaction_guard(self) -> None:
        assert_clean_file(pathlib.Path(__file__), allow_doc_placeholders=True)

    def test_staged_assess_standards_carry_claims_and_standing(self) -> None:
        valid_standings = {"published", "prior", "guidance", "baseline"}
        scale = load_scale_and_sharding_standards()
        self.assertEqual(scale["schema"], "avd-assess-scale-sharding/v1")
        for section_key in (
            "hostPoolCeilings",
            "profileStorageCeilings",
            "stampCeilings",
            "sizingThresholds",
            "retailMeters",
        ):
            sec = scale[section_key]
            self.assertTrue(len(sec.get("claims", [])) >= 1, f"{section_key} missing claims")
            self.assertIn(sec.get("standing"), valid_standings)

        readiness = load_migration_readiness_standards()
        self.assertEqual(readiness["schema"], "avd-assess-migration-readiness/v1")
        for outcome in readiness["adToEntraGate"]["outcomes"]:
            self.assertTrue(len(outcome.get("claims", [])) >= 1)
            self.assertIn(outcome.get("standing"), valid_standings)
        for disp in readiness["brownfieldDisposition"]["outcomes"]:
            self.assertTrue(len(disp.get("claims", [])) >= 1)
            self.assertIn(disp.get("standing"), valid_standings)
        for ppath in readiness["profileTransitionPaths"]:
            self.assertTrue(len(ppath.get("claims", [])) >= 1)
            self.assertIn(ppath.get("standing"), valid_standings)

        facts_add = load_fact_register_additions()
        self.assertEqual(facts_add["schema"], "avd-fact-register-additions/v1")
        self.assertGreaterEqual(len(facts_add["facts"]), 5)


if __name__ == "__main__":
    unittest.main()
