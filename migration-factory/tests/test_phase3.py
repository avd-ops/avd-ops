# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
"""Phase 3 unit and integration tests: lz_bicepparam renderer, lza_hybrid fallback renderer, and Layer B avdmf bind."""

from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from avdmf.binder.bind import (
    bind_target_state,
    generate_synthetic_vault,
    verify_manifest_approval,
)
from avdmf.cli import main as cli_main
from avdmf.core.analyze import analyze_estate
from avdmf.core.design import design_target_state
from avdmf.core.gate import run_decision_gate
from avdmf.core.join import join_estate_model
from avdmf.core.redact_guard import assert_clean_file
from avdmf.core.synthetic import ARCHETYPES, generate_synthetic_estate
from avdmf.renderers.lz_bicepparam import (
    compute_stamp_network_slices,
    validate_bicepparam_against_lz,
)


class TestPhase3RenderersAndBinder(unittest.TestCase):
    def test_non_overlapping_stamp_network_slices(self) -> None:
        seen_spokes: set[str] = set()
        for idx in range(1, 20):
            slices = compute_stamp_network_slices(idx)
            self.assertNotIn(slices["spokeAddressPrefix"], seen_spokes)
            seen_spokes.add(slices["spokeAddressPrefix"])
            self.assertTrue(slices["spokeAddressPrefix"].endswith("/22"))
            self.assertTrue(slices["sessionHostSubnetPrefix"].endswith("/23"))
            self.assertTrue(slices["privateEndpointSubnetPrefix"].endswith("/27"))

    def test_bind_and_lz_bicepparam_validation_across_all_3_estates(self) -> None:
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
                    design = design_target_state(eng_dir)

                    generate_synthetic_vault(eng_dir, vault_dir, seed=42)
                    summary = bind_target_state(eng_dir, vault_dir, out_dir)

                    self.assertEqual(len(summary["stamps"]), len(design["manifest"]["stamps"]))
                    for st_info in summary["stamps"]:
                        bicep_path = out_dir / st_info["bicepparamFile"]
                        self.assertTrue(bicep_path.exists())
                        text = bicep_path.read_text(encoding="utf-8")
                        self.assertIn("using 'main.bicep'", text)
                        self.assertIn("param topology = {", text)
                        self.assertIn("readEnvironmentVariable('AVD_LOCAL_ADMIN_PASSWORD', '')", text)
                        errors = validate_bicepparam_against_lz(text)
                        self.assertEqual(errors, [])

    def test_lza_hybrid_fallback_renderer_when_blocked_by_ad_ds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root_tmp = pathlib.Path(tmp)
            eng_dir = root_tmp / "engagement"
            vault_dir = root_tmp / "vault"
            out_dir = root_tmp / "bound"

            generate_synthetic_estate(
                eng_dir,
                archetype="small-avd",
                telemetry_tier="tier-3-external",
                seed=99,
            )
            src_inv_path = eng_dir / "source-inventory.json"
            src_inv = json.loads(src_inv_path.read_text(encoding="utf-8"))
            pool_id = src_inv["sourcePools"][0]["id"]

            overrides = {
                "pools": {
                    pool_id: {
                        "adToEntraStatus": "Blocked (Requires AD DS)",
                    }
                }
            }
            (eng_dir / "overrides.json").write_text(json.dumps(overrides), encoding="utf-8")

            join_estate_model(eng_dir)
            design_target_state(eng_dir)
            summary = bind_target_state(eng_dir, vault_dir, out_dir)

            self.assertEqual(summary["stamps"][0]["renderer"], "lza-hybrid")
            bicep_text = (out_dir / "stamp-01.bicepparam").read_text(encoding="utf-8")
            self.assertIn("using 'lza-main.bicep'", bicep_text)
            self.assertIn("param identityServiceProvider = 'HybridAd'", bicep_text)
            self.assertIn("readEnvironmentVariable('AVD_DOMAIN_JOIN_PASSWORD', '')", bicep_text)

    def test_binder_refuses_tampered_manifest_or_unaccepted_low_confidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root_tmp = pathlib.Path(tmp)
            eng_dir = root_tmp / "engagement"
            vault_dir = root_tmp / "vault"
            out_dir = root_tmp / "bound"

            generate_synthetic_estate(
                eng_dir,
                archetype="small-avd",
                telemetry_tier="tier-1-config",
                seed=11,
            )
            join_estate_model(eng_dir)
            design_target_state(eng_dir)

            # 1. Remove acceptLowConfidence from manifest.approval.json -> must refuse
            app_path = eng_dir / "manifest.approval.json"
            app_data = json.loads(app_path.read_text(encoding="utf-8"))
            saved_ptrs = list(app_data["acceptLowConfidence"])
            app_data["acceptLowConfidence"] = []
            app_path.write_text(json.dumps(app_data, indent=2) + "\n", encoding="utf-8")

            with self.assertRaises(ValueError):
                verify_manifest_approval(eng_dir / "manifest.json", app_path)

            # Restore acceptLowConfidence, then tamper with manifest.json -> must refuse SHA-256 mismatch
            app_data["acceptLowConfidence"] = saved_ptrs
            app_path.write_text(json.dumps(app_data, indent=2) + "\n", encoding="utf-8")
            manifest_path = eng_dir / "manifest.json"
            m_data = json.loads(manifest_path.read_text(encoding="utf-8"))
            m_data["cost"]["monthlyTotal"] += 1.0
            manifest_path.write_text(json.dumps(m_data, indent=2) + "\n", encoding="utf-8")

            with self.assertRaises(ValueError):
                bind_target_state(eng_dir, vault_dir, out_dir)

    def test_cli_bind_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root_tmp = pathlib.Path(tmp)
            eng_dir = str(root_tmp / "eng")
            vault_dir = str(root_tmp / "vault")
            out_dir = str(root_tmp / "out")

            self.assertEqual(
                cli_main(["synthetic", "--output", eng_dir, "--archetype", "hybrid-rds-vdi", "--tier", "tier-3-external"]),
                0,
            )
            self.assertEqual(cli_main(["join", "--engagement", eng_dir]), 0)
            self.assertEqual(cli_main(["gate", "--engagement", eng_dir]), 0)
            self.assertEqual(cli_main(["analyze", "--engagement", eng_dir]), 0)
            self.assertEqual(cli_main(["design", "--engagement", eng_dir]), 0)
            self.assertEqual(
                cli_main(["bind", "--engagement", eng_dir, "--vault", vault_dir, "--output", out_dir]),
                0,
            )
            self.assertTrue((pathlib.Path(out_dir) / "stamp-01.bicepparam").exists())
            self.assertTrue((pathlib.Path(out_dir) / "bind-summary.json").exists())

    def test_phase3_files_pass_redaction_guard(self) -> None:
        assert_clean_file(pathlib.Path(__file__), allow_doc_placeholders=True)


if __name__ == "__main__":
    unittest.main()
