# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
"""Phase 8 unit and integration tests: 4-platform placement solver, FinOps break-even, Azure Local HCI BOM/renderer, Windows 365 Intune renderer, and Paths 4 & 5."""

from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from avdmf.binder.bind import bind_target_state, generate_synthetic_vault
from avdmf.cli import main as cli_main
from avdmf.core.analyze import analyze_estate, select_target_placement
from avdmf.core.contracts import validate_contract
from avdmf.core.design import design_target_state
from avdmf.core.gate import run_decision_gate
from avdmf.core.join import join_estate_model
from avdmf.core.redact_guard import assert_clean_file, assert_clean_payload
from avdmf.core.synthetic import generate_synthetic_estate
from avdmf.core.waves import select_profile_migration_path, solve_migration_waves


class TestPhase8MultiPlatformPlacementAndRenderers(unittest.TestCase):
    def test_4_platform_placement_solver_and_f38_finops_breakeven(self) -> None:
        # 1. Sub-10ms latency or data sovereignty -> azure-local-hci
        plat_hci, reason_hci, pat_hci, _ = select_target_placement(
            {
                "id": "src-00000001",
                "platform": "vsphere-rvtools",
                "poolKind": "Pooled",
                "assignedUserCount": 180,
                "onPremDataSovereigntyRequired": True,
                "localHardwareLatencyMsP95": 4.2,
            },
            None,
            "Ready (EntraOnly)",
            "PooledDesktop",
            "medium",
            {},
        )
        self.assertEqual(plat_hci, "azure-local-hci")
        self.assertEqual(pat_hci, "PooledDesktop")
        self.assertIn("Azure Local", reason_hci)

        # 2. Blocked (Requires AD DS) without hardware mandate -> lza-hybrid
        plat_lza, _, pat_lza, _ = select_target_placement(
            {
                "id": "src-00000002",
                "platform": "aws-workspaces",
                "poolKind": "Pooled",
                "assignedUserCount": 240,
            },
            None,
            "Blocked (Requires AD DS)",
            "PooledDesktop",
            "medium",
            {},
        )
        self.assertEqual(plat_lza, "lza-hybrid")
        self.assertEqual(pat_lza, "PooledDesktop")

        # 3. Shift-based frontline on physical PC -> windows-365 (CloudPcFrontline)
        plat_w365_fl, _, pat_w365_fl, finops_fl = select_target_placement(
            {
                "id": "src-00000003",
                "platform": "physical-pc",
                "poolKind": "Personal",
                "assignedUserCount": 300,
                "shiftBasedFrontline": True,
            },
            None,
            "Ready (EntraOnly)",
            "Personal",
            "light",
            {},
        )
        self.assertEqual(plat_w365_fl, "windows-365")
        self.assertEqual(pat_w365_fl, "CloudPcFrontline")
        self.assertIsNotNone(finops_fl)
        assert finops_fl is not None
        self.assertLess(finops_fl["win365MonthlyUsd"], finops_fl["avdMonthlyUsd"])

        # 4. Existing unused Windows 365 licenses cover a Personal developer cohort -> windows-365 (CloudPcEnterprise)
        plat_w365_ent, _, pat_w365_ent, finops_ent = select_target_placement(
            {
                "id": "hp-00000004",
                "platform": "avd",
                "poolKind": "Personal",
                "assignedUserCount": 50,
            },
            None,
            "Ready (EntraOnly)",
            "Personal",
            "heavy",
            {},
            c11={"licensing": {"skuWin365Available": 50}},
        )
        self.assertEqual(plat_w365_ent, "windows-365")
        self.assertEqual(pat_w365_ent, "CloudPcEnterprise")
        assert finops_ent is not None
        self.assertEqual(finops_ent["win365MonthlyUsd"], 0.0)
        self.assertEqual(finops_ent["existingWin365LicensesUsed"], 50)

        # 5. Default multi-session Entra-only -> lz-cloudnative
        plat_lz, _, pat_lz, _ = select_target_placement(
            {
                "id": "hp-00000005",
                "platform": "multi-tenant-avd",
                "poolKind": "Pooled",
                "assignedUserCount": 200,
            },
            None,
            "Ready (EntraOnly)",
            "PooledDesktop",
            "medium",
            {},
        )
        self.assertEqual(plat_lz, "lz-cloudnative")
        self.assertEqual(pat_lz, "PooledDesktop")

    def test_profile_paths_4_and_5_selection(self) -> None:
        # Path 4: AWS FSx SMB or on-prem SMB share without KFM
        p4, claims4 = select_profile_migration_path(
            {
                "platform": "aws-workspaces",
                "oneDriveKfmEnabled": False,
                "profileFormat": "aws-fsx-smb",
                "onPremisesSidSynced": True,
            },
            {"profileSizeGiB": {"p50": 10.0, "p95": 22.0}},
        )
        self.assertEqual(p4, "path-4-cross-cloud-smb-sync")
        self.assertTrue(len(claims4) >= 1)

        # Path 5: Windows 365 placement or physical-pc source
        p5, claims5 = select_profile_migration_path(
            {
                "platform": "physical-pc",
                "oneDriveKfmEnabled": True,
                "profileFormat": "local-only",
                "onPremisesSidSynced": True,
            },
            {"profileSizeGiB": {"p50": 4.0, "p95": 9.0}},
            placement_platform="windows-365",
        )
        self.assertEqual(p5, "path-5-cloudpc-intune-reset")
        self.assertTrue(len(claims5) >= 1)

    def test_end_to_end_multicloud_hybrid_all_4_renderers_and_cutover_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root_tmp = pathlib.Path(tmp)
            eng_dir = root_tmp / "engagement"
            vault_dir = root_tmp / "vault"
            out_dir = root_tmp / "bound"

            generate_synthetic_estate(
                eng_dir,
                archetype="multicloud-hybrid",
                telemetry_tier="tier-3-external",
                seed=42,
            )
            join_estate_model(eng_dir)
            run_decision_gate(eng_dir)
            analysis = analyze_estate(eng_dir)
            design = design_target_state(eng_dir)
            wave_plan = solve_migration_waves(eng_dir)
            generate_synthetic_vault(eng_dir, vault_dir, seed=42)
            summary = bind_target_state(eng_dir, vault_dir, out_dir)

            validate_contract(analysis, "avd-analysis-report/v1")
            validate_contract(design["manifest"], "avd-target-state/v1.1")
            validate_contract(wave_plan, "avd-wave-plan/v1")
            assert_clean_payload(design["manifest"], context="multicloud-manifest-v1.1")
            assert_clean_payload(wave_plan, context="multicloud-wave-plan")

            # Verify all 4 target placement platforms are present across stamps
            renderers = {st["renderer"] for st in design["manifest"]["stamps"]}
            self.assertEqual(
                renderers,
                {"lz-cloudnative", "lza-hybrid", "azure-local-hci", "windows-365"},
            )

            # Verify Azure Local (Stack HCI) stamp has hciClusterBom and rendered .bicepparam + BOM file
            hci_stamps = [st for st in design["manifest"]["stamps"] if st["renderer"] == "azure-local-hci"]
            self.assertEqual(len(hci_stamps), 1)
            hci_st = hci_stamps[0]
            self.assertIn("hciClusterBom", hci_st)
            self.assertGreaterEqual(hci_st["hciClusterBom"]["requiredNodes"], 2)
            hci_bicep = (out_dir / f"{hci_st['id']}.bicepparam").read_text(encoding="utf-8")
            self.assertIn("using 'hci-main.bicep'", hci_bicep)
            self.assertIn("Microsoft.AzureStackHCI/virtualMachineInstances", hci_bicep)
            self.assertTrue((out_dir / f"{hci_st['id']}-hci-cluster-bom.json").exists())

            # Verify Windows 365 stamp emits Graph/Intune bundle + provisioning script pinned to manifestSha256
            w365_stamps = [st for st in design["manifest"]["stamps"] if st["renderer"] == "windows-365"]
            self.assertEqual(len(w365_stamps), 1)
            w365_st = w365_stamps[0]
            bundle_path = out_dir / f"win365-{w365_st['id']}-intune-bundle.json"
            ps1_path = out_dir / f"Invoke-Win365Provisioning-{w365_st['id']}.ps1"
            self.assertTrue(bundle_path.exists())
            self.assertTrue(ps1_path.exists())
            bundle_doc = json.loads(bundle_path.read_text(encoding="utf-8"))
            self.assertEqual(bundle_doc["manifestSha256"], summary["manifestSha256"])
            self.assertEqual(bundle_doc["provisioningPolicies"][0]["provisioningType"], "dedicated")

            # Verify Paths 4 & 5 appear in wave-plan.json and rendered cutover scripts
            paths_used = {w["profilePath"] for w in wave_plan["waves"]}
            self.assertIn("path-4-cross-cloud-smb-sync", paths_used)
            self.assertIn("path-5-cloudpc-intune-reset", paths_used)

            # Verify CLI works with multicloud-hybrid
            cli_eng = str(root_tmp / "cli-mc")
            self.assertEqual(
                cli_main(["synthetic", "--output", cli_eng, "--archetype", "multicloud-hybrid"]),
                0,
            )

    def test_phase8_files_pass_redaction_guard(self) -> None:
        repo_root = pathlib.Path(__file__).resolve().parents[1]
        assert_clean_file(repo_root / "src" / "avdmf" / "renderers" / "hci_bicepparam.py")
        assert_clean_file(repo_root / "src" / "avdmf" / "renderers" / "win365_intune.py")
        assert_clean_file(pathlib.Path(__file__), allow_doc_placeholders=True)


if __name__ == "__main__":
    unittest.main()
