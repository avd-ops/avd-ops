# Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
"""Wave 1 integration tests: ADR 0074 sizing_cost_engine wiring and redact_guard hardening."""

from __future__ import annotations

import json
import math
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from avdmf.core.analyze import (
    analyze_estate,
    evaluate_pool_placement_10_target,
    load_verified_pricing_catalog,
    lookup_win365_monthly_rate,
    normalize_win365_edition,
    resolve_engine_root,
    select_target_placement,
)
from avdmf.core.contracts import (
    load_baselines,
    load_workload_tiers,
    validate_contract,
)
from avdmf.core.design import (
    AZURE_FILES_MAX_PEAK_IOPS,
    PROFILE_PACKING_FACTOR,
    _split_pool_into_shards,
    design_target_state,
    size_pool_vm_and_sessions,
)
from avdmf.core.gate import run_decision_gate
from avdmf.core.join import join_estate_model
from avdmf.core.redact_guard import (
    RedactionViolationError,
    assert_clean_file,
    assert_clean_payload,
)
from avdmf.core.synthetic import generate_synthetic_estate
from avdmf.core.verify import generate_post_cutover_usage, verify_migration_parity


class TestWave1EngineIntegration(unittest.TestCase):
    def test_redact_guard_exportable_false_and_override_schema_recursive(self) -> None:
        # Nested exportable: false must be refused
        with self.assertRaises(RedactionViolationError):
            assert_clean_payload({"outer": [{"nested": {"exportable": False, "note": "local"}}]})

        # Nested avd-pricing-overrides/v1 schema must be refused
        with self.assertRaises(RedactionViolationError):
            assert_clean_payload(
                {"attachments": [{"schema": "avd-pricing-overrides/v1", "items": []}]}
            )

        # Serialized JSON strings carrying exportable: false must also be refused
        with self.assertRaises(RedactionViolationError):
            assert_clean_payload(json.dumps({"exportable": False, "dollars": 123.45}))

        # IaC lane-banned terms remain rejected
        for banned in ({"iac": "terraform"}, {"img": "packer"}):
            with self.assertRaises(RedactionViolationError):
                assert_clean_payload(banned)

        # ADR 0036: neutral vendor/source names are permitted
        assert_clean_payload(
            {
                "sources": ["citrix", "horizon", "nerdio", "login vsi", "goliath"],
                "exportable": True,
            }
        )

    def test_verified_catalog_preparse_lock_and_fail_closed_pricing(self) -> None:
        catalog = load_verified_pricing_catalog()
        self.assertEqual(catalog["schema"], "avd-pricing-catalog/v1")
        self.assertTrue(str(catalog["_catalogSha256"]).startswith("sha256:"))

        # Legacy key rename: frontline -> flexDedicated
        self.assertEqual(normalize_win365_edition("frontline"), "flexDedicated")
        rate_legacy, err_legacy, _ = lookup_win365_monthly_rate(
            catalog,
            edition="frontline",
            sku_key="Win365_Frontline_2vCPU_8GB_128GB",
            cloud_env="commercial",
            region="eastus2",
        )
        rate_canonical, err_canonical, _ = lookup_win365_monthly_rate(
            catalog,
            edition="flexDedicated",
            sku_key="2vcpu_8gb_128gb",
            cloud_env="commercial",
            region="eastus2",
        )
        self.assertIsNone(err_legacy)
        self.assertIsNone(err_canonical)
        self.assertEqual(rate_legacy, rate_canonical)
        self.assertEqual(rate_canonical, 62.0)

        # Unpriced editions/clouds fail closed to quote-required (never $0 or stale flat constants)
        rate_shared, st_shared, _ = lookup_win365_monthly_rate(
            catalog,
            edition="flexShared",
            sku_key="2vcpu_8gb_128gb",
            cloud_env="commercial",
            region="eastus2",
        )
        self.assertIsNone(rate_shared)
        self.assertEqual(st_shared, "quote-required")

        rate_gov, st_gov, _ = lookup_win365_monthly_rate(
            catalog,
            edition="enterprise",
            sku_key="2vcpu_8gb_128gb",
            cloud_env="gcch",
            region="usgovvirginia",
        )
        self.assertIsNone(rate_gov)
        self.assertEqual(st_gov, "quote-required")

        # Tampered snapshot fails pre-parse SHA-256 lock verification
        engine_root = resolve_engine_root()
        from scripts.sizing_cost_engine.pricing import CatalogIntegrityError

        with tempfile.TemporaryDirectory() as tmp:
            bad_cat = pathlib.Path(tmp) / "retail-catalog.snapshot.json"
            bad_cat.write_bytes(
                (engine_root / "data" / "pricing" / "retail-catalog.snapshot.json").read_bytes()
                + b"\n"
            )
            with self.assertRaises(CatalogIntegrityError):
                load_verified_pricing_catalog(
                    catalog_path=bad_cat,
                    lock_path=engine_root / "data" / "pricing" / "retail-catalog.lock.json",
                )

    def test_tracked_deltas_packing_1_25_peak_storm_iops_p99_mem_and_flex_dedicated(self) -> None:
        self.assertEqual(PROFILE_PACKING_FACTOR, 1.25)

        source_pool = {
            "id": "hp-000000aa",
            "platform": "avd",
            "poolKind": "Pooled",
            "assignedUserCount": 100,
        }
        measured_group = {
            "id": "grp-01",
            "sourcePoolId": "hp-000000aa",
            "userCount": 100,
            "peakConcurrency": 80,
            "cpuPerUserCores": {"p50": 0.2, "p95": 0.25},
            # p99 is substantially higher than p95 -> mem_cap must bind on p99
            "memoryPerUserGiB": {"p50": 1.5, "p95": 2.0, "p99": 5.0},
            "profileSizeGiB": {"p50": 10.0, "p95": 20.0},
            "steadyStateIopsPerUser": {"p50": 8.0, "p95": 10.0},
            "logonStormIopsPerUser": {"p50": 40.0, "p95": 120.0},
        }
        analyzed_pool = {
            "sourcePoolId": "hp-000000aa",
            "personaIndex": "persona-1",
            "personaId": "knowledge-worker",
            "overlays": [],
            "migrationStrategy": "side-by-side-migrate",
            "adToEntraStatus": "Ready (EntraOnly)",
            "placementPlatform": "lz-cloudnative",
            "targetPattern": "PooledDesktop",
            "workloadClass": "medium",
            "apps": {"image": [], "appAttach": [], "remoteApp": [], "retire": [], "unknown": 0},
            "confidence": "high",
        }

        sizing = size_pool_vm_and_sessions(
            source_pool,
            measured_group,
            analyzed_pool,
            load_workload_tiers(),
            load_baselines(),
            "tier-3-external",
            pool_override={"vmSize": "Standard_D8s_v5"},
        )
        # usable_ram = 32 - 3 = 29 GiB; floor((29 * 0.80) / 5.0) = 4 (vs 11 if using p95=2.0)
        self.assertEqual(sizing["memoryPercentileUsed"], "p99")
        self.assertEqual(sizing["boundBy"], "memory")
        self.assertEqual(sizing["maxSessions"], 4)

        shards = _split_pool_into_shards(
            source_pool,
            measured_group,
            analyzed_pool,
            sizing,
            "eastus2",
            ["intake.preferredRegions"],
            [],
        )
        sh = shards[0]
        # Packing factor 1.25 applied ONCE (not 1.20 and not 1.5625)
        expected_gib = math.ceil(100 * 20.0 * 1.25)
        self.assertEqual(sh["profileQuotaGiB"], expected_gib)
        self.assertEqual(sh["profilePackingFactor"], 1.25)
        self.assertNotEqual(sh["profileQuotaGiB"], math.ceil(100 * 20.0 * 1.20))
        self.assertNotEqual(sh["profileQuotaGiB"], math.ceil(100 * 20.0 * 1.5625))

        # Peak storm IOPS binds to true peak (80 * 120 = 9600), not blended (80*(0.85*10+0.15*120)=2120)
        self.assertEqual(sh["rawPeakStormIops"], 80 * 120)
        self.assertEqual(sh["estimatedPeakIops"], 80 * 120)
        self.assertGreater(sh["rawPeakStormIops"], sh["monthlyAvgIops"])

        # True peak storm IOPS exceeding 80% of 100k ceiling on a single shard triggers storage-storm-clip
        storm_group = {
            **measured_group,
            "userCount": 500,
            "peakConcurrency": 450,
            "logonStormIopsPerUser": {"p50": 80.0, "p95": 200.0},
        }
        storm_pool = {**source_pool, "assignedUserCount": 500}
        storm_shards = _split_pool_into_shards(
            storm_pool,
            storm_group,
            analyzed_pool,
            sizing,
            "eastus2",
            ["intake.preferredRegions"],
            [],
        )
        self.assertEqual(len(storm_shards), 1)
        storm_sh = storm_shards[0]
        self.assertEqual(storm_sh["rawPeakStormIops"], 450 * 200)
        self.assertGreater(storm_sh["rawPeakStormIops"], 0.80 * AZURE_FILES_MAX_PEAK_IOPS)
        self.assertIn("storage-storm-clip", storm_sh["storageUxGate"]["uxBlockReasons"])

        # Verify frontline -> flexDedicated break-even lookup uses verified catalog ($62/lic * ceil(users/3))
        plat, reason, pat, finops = select_target_placement(
            {
                "id": "src-000000bb",
                "platform": "physical-pc",
                "poolKind": "Personal",
                "assignedUserCount": 300,
                "shiftBasedFrontline": True,
                "location": "eastus2",
            },
            None,
            "Ready (EntraOnly)",
            "Personal",
            "light",
            {"cloudEnvironment": "commercial", "preferredRegions": ["eastus2"]},
        )
        self.assertEqual(plat, "windows-365")
        self.assertEqual(pat, "CloudPcFrontline")
        self.assertIn("flexDedicated", reason)
        assert finops is not None
        self.assertEqual(finops["win365MonthlyUsd"], 100 * 62.0)

    def test_10_target_placement_and_zero_guid_handoff_bundles(self) -> None:
        # 1. avd-hybrid (client multi-session eliminated from avd-hybrid)
        h_meta = evaluate_pool_placement_10_target(
            {"id": "src-00000001", "poolKind": "Pooled", "deliveryKind": "Desktop", "osCategory": "windows-multisession-current"},
            None,
            "Blocked (Requires AD DS)",
            "PooledDesktop",
            "medium",
            {"cloudEnvironment": "commercial"},
            placement_platform="lza-hybrid",
        )
        self.assertEqual(h_meta["placementTarget"], "avd-hybrid")
        elim_rules = {e["ruleId"] for e in h_meta["eliminatedTargets"]}
        self.assertIn("avd-hybrid-no-client-multisession", elim_rules)

        # 2. win365-flex-shared (eliminated in US Gov)
        fs_meta = evaluate_pool_placement_10_target(
            {"id": "src-00000002", "poolKind": "Personal", "deliveryKind": "Desktop"},
            None,
            "Ready (EntraOnly)",
            "CloudPcFrontline",
            "light",
            {"cloudEnvironment": "gcch"},
            placement_platform="windows-365",
            win365_edition="flex-shared",
        )
        self.assertEqual(fs_meta["placementTarget"], "win365-flex-shared")
        self.assertNotIn("win365-flex-shared", fs_meta["feasibleTargets"])
        self.assertIn(
            "win365-flex-shared-global-only",
            {e["ruleId"] for e in fs_meta["eliminatedTargets"]},
        )

        # 3. win365-reserve
        r_meta = evaluate_pool_placement_10_target(
            {"id": "src-00000003", "poolKind": "Personal", "deliveryKind": "Desktop", "isContingencyOnly": True},
            None,
            "Ready (EntraOnly)",
            "CloudPcEnterprise",
            "light",
            {"cloudEnvironment": "commercial"},
            placement_platform="windows-365",
            win365_edition="reserve",
        )
        self.assertEqual(r_meta["placementTarget"], "win365-reserve")
        self.assertIn("win365-reserve", r_meta["feasibleTargets"])

        # 4. retain-physical-pc
        ret_meta = evaluate_pool_placement_10_target(
            {"id": "src-00000004", "poolKind": "Personal", "deliveryKind": "Desktop", "retainPhysicalPc": True},
            None,
            "Ready (EntraOnly)",
            "Personal",
            "light",
            {"cloudEnvironment": "commercial"},
            placement_platform="lz-cloudnative",
        )
        self.assertEqual(ret_meta["placementTarget"], "retain-physical-pc")

        # 5. End-to-end multicloud-hybrid emits clean zero-GUID handoffs & placement sidecar
        with tempfile.TemporaryDirectory() as tmp:
            eng_dir = pathlib.Path(tmp)
            generate_synthetic_estate(
                eng_dir,
                archetype="multicloud-hybrid",
                telemetry_tier="tier-3-external",
                seed=42,
            )
            join_estate_model(eng_dir)
            run_decision_gate(eng_dir)
            analysis = analyze_estate(eng_dir)
            validate_contract(analysis, "avd-analysis-report/v1")

            placement_doc = json.loads((eng_dir / "placement-report.json").read_text(encoding="utf-8"))
            assert_clean_payload(placement_doc, context="placement-report.json")
            targets_seen = {p["placementTarget"] for p in placement_doc["pools"]}
            self.assertIn("avd-hybrid", targets_seen)
            self.assertIn("azure-local", targets_seen)
            self.assertIn("avd-remoteapp", targets_seen)
            self.assertIn("win365-enterprise", targets_seen)

            design = design_target_state(eng_dir)
            validate_contract(design["manifest"], "avd-target-state/v1.1")
            handoffs_doc = json.loads((eng_dir / "handoffs.json").read_text(encoding="utf-8"))
            assert_clean_payload(handoffs_doc, context="handoffs.json")
            handoff_types = {entry["handoff"]["type"] for entry in handoffs_doc["entries"]}
            self.assertIn("deploy-config-seed", handoff_types)
            self.assertIn("byo-deployer-handoff/v1", handoff_types)
            self.assertIn("win365-handoff/v1", handoff_types)

            # Verify Stage 8 VERIFY integrates UX gate and blocks recalibration on logon-hot
            post_path = eng_dir / "post-measured-usage.json"
            post_doc = generate_post_cutover_usage(
                eng_dir,
                post_path,
                utilization_multiplier=0.70,
                logon_multiplier=2.5,
            )
            self.assertGreater(post_doc["groups"][0]["logonDurationSeconds"]["p95"], 45.0)
            res = verify_migration_parity(eng_dir, post_usage_path=post_path, wave_number=0)
            self.assertEqual(res["verifyReport"]["overallVerdict"], "hold-regression")
            self.assertTrue(
                any("logon-hot" in g["uxBlockReasons"] for g in res["uxGates"].values())
            )

    def test_wave1_test_file_passes_redaction_guard(self) -> None:
        assert_clean_file(pathlib.Path(__file__), allow_doc_placeholders=True)

    def test_redact_guard_blocks_override_markers_without_exportable_and_non_json(self) -> None:
        with self.assertRaises(RedactionViolationError):
            assert_clean_payload({"customOverridesApplied": True}, context="omitted-exportable")
        with self.assertRaises(RedactionViolationError):
            assert_clean_payload({"exportMode": "local-attach"}, context="local-attach-dict")
        with self.assertRaises(RedactionViolationError):
            assert_clean_payload("# Report\ncustomOverridesApplied: true\n", context="markdown-marker")
        with self.assertRaises(RedactionViolationError):
            assert_clean_payload('{"exportMode": "local-attach"', context="truncated-json")


if __name__ == "__main__":
    unittest.main()
