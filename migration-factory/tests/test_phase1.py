# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
"""Phase 1 unit and integration tests: pins, schemas, redaction guard, synthetic estates, JOIN, and GATE."""

from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

import jsonschema

from avdmf.cli import main as cli_main
from avdmf.core.contracts import (
    INCUBATING_SCHEMAS,
    PINNED_SCHEMAS,
    check_pinned_dependencies,
    get_repo_root,
    load_fact_register,
    load_schema,
    load_use_cases_library,
)
from avdmf.core.gate import run_decision_gate
from avdmf.core.join import join_estate_model
from avdmf.core.redact_guard import (
    RedactionViolationError,
    assert_clean_file,
    assert_clean_payload,
)
from avdmf.core.synthetic import ARCHETYPES, TELEMETRY_TIERS, generate_synthetic_estate


class TestPhase1(unittest.TestCase):
    def test_pinned_dependencies_match_sha256(self) -> None:
        failures = check_pinned_dependencies()
        self.assertEqual(failures, [])

    def test_all_schemas_are_valid_draft_2020_12(self) -> None:
        for schema_id in list(PINNED_SCHEMAS) + list(INCUBATING_SCHEMAS):
            schema = load_schema(schema_id)
            jsonschema.Draft202012Validator.check_schema(schema)

    def test_use_cases_and_fact_register_load(self) -> None:
        lib = load_use_cases_library()
        self.assertEqual(lib["schema"], "avd-assess-use-cases/v1")
        entry_ids = {e["id"] for e in lib["entries"]}
        self.assertIn("task-worker", entry_ids)
        self.assertIn("knowledge-worker", entry_ids)
        self.assertIn("developer", entry_ids)

        reg = load_fact_register()
        self.assertEqual(reg["schema"], "avd-fact-register/v1")
        self.assertEqual(len(reg["decisions"]), 10)

    def test_redaction_guard_catches_leaks_and_banned_words(self) -> None:
        clean = {
            "estate": "est-3fa2c1d0",
            "pool": "hp-89ab12cd",
            "targetPool": "tp-01",
            "stamp": "stamp-01",
        }
        assert_clean_payload(clean)

        bad_samples = [
            {"id": "123e4567-e89b-12d3-a456-426614174000"},
            {"user": "alice@contoso.com"},
            {"ip": "10.24.16.5"},
            {"share": r"\\fileserver01\profiles$"},
            {"url": "https://example/file?sig=abcd1234efgh5678ijkl9012"},
            {"resource": "/subscriptions/sub-1/resourceGroups/rg-avd/providers/Microsoft.Compute"},
            {"tool": "deployed with terraform and nerdio"},
            {"vdi": "migrating from citrix or horizon"},
        ]
        for sample in bad_samples:
            with self.assertRaises(RedactionViolationError):
                assert_clean_payload(sample)

    def test_repo_tracked_files_pass_redaction_guard(self) -> None:
        root = get_repo_root()
        paths_to_check = [
            root / "README.md",
            root / "pyproject.toml",
            root / "docs" / "spec.md",
            root / "docs" / "decisions" / "0001-own-repo-built-to-open.md",
            root / "docs" / "decisions" / "0002-personas-from-avd-assess.md",
            root / "docs" / "decisions" / "0003-end-to-end-migration-and-multi-stamp.md",
        ]
        paths_to_check.extend((root / "docs" / "lessons").glob("*.md"))
        paths_to_check.extend((root / "contracts" / "incubating").glob("*.json"))
        paths_to_check.extend((root / "src").rglob("*.py"))
        for path in paths_to_check:
            assert_clean_file(path, allow_doc_placeholders=True)

    def test_synthetic_join_and_gate_matrix(self) -> None:
        for archetype in ARCHETYPES:
            for tier in TELEMETRY_TIERS:
                with self.subTest(archetype=archetype, tier=tier):
                    with tempfile.TemporaryDirectory() as tmp:
                        eng_dir = pathlib.Path(tmp)
                        generate_synthetic_estate(
                            eng_dir,
                            archetype=archetype,
                            telemetry_tier=tier,
                            seed=101,
                        )
                        model = join_estate_model(eng_dir)
                        self.assertEqual(model["telemetryTier"], tier)
                        self.assertTrue((eng_dir / "estate.sqlite").exists())

                        gate = run_decision_gate(eng_dir)
                        self.assertEqual(gate["schema"], "avd-gate-report/v1")
                        self.assertEqual(len(gate["decisions"]), 10)

                        if tier == "tier-3-external":
                            self.assertEqual(gate["overallStatus"], "ready-high-confidence")
                            self.assertTrue(all(d["confidence"] == "high" for d in gate["decisions"]))
                        elif tier == "tier-2-insights":
                            self.assertTrue(gate["measurementGatePassed"])
                            by_id = {d["id"]: d for d in gate["decisions"]}
                            self.assertEqual(by_id["hostPool.vmSize"]["confidence"], "high")
                            self.assertEqual(by_id["identity"]["confidence"], "medium")
                        else:
                            self.assertFalse(gate["measurementGatePassed"])
                            self.assertEqual(gate["overallStatus"], "ready-needs-low-confidence-approval")
                            by_id = {d["id"]: d for d in gate["decisions"]}
                            self.assertEqual(by_id["hostPool.vmSize"]["confidence"], "low")

    def test_join_refuses_cross_estate_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            eng_dir = pathlib.Path(tmp)
            generate_synthetic_estate(eng_dir, archetype="small-avd", telemetry_tier="tier-1-config", seed=1)
            c11_path = eng_dir / "current-state-facts.json"
            c11 = json.loads(c11_path.read_text(encoding="utf-8"))
            c11["estate"] = "est-deadbeef"
            c11_path.write_text(json.dumps(c11), encoding="utf-8")
            with self.assertRaises(ValueError):
                join_estate_model(eng_dir)

    def test_cli_end_to_end_commands(self) -> None:
        self.assertEqual(cli_main(["check-pins"]), 0)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(
                cli_main(["synthetic", "--output", tmp, "--archetype", "hybrid-rds-vdi", "--tier", "tier-3-external"]),
                0,
            )
            self.assertEqual(cli_main(["join", "--engagement", tmp]), 0)
            self.assertEqual(cli_main(["gate", "--engagement", tmp]), 0)


if __name__ == "__main__":
    unittest.main()
