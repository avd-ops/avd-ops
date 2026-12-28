# Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
"""Phase 1 unit and integration tests: pins, schemas, redaction guard, synthetic estates, JOIN, and GATE."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import pathlib
import sys
import tempfile
import unittest
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

import jsonschema
from avdmf.cli import main as cli_main
from avdmf.core.contracts import (
    INCUBATING_SCHEMAS,
    PINNED_SCHEMAS,
    check_pinned_dependencies,
    get_repo_root,
    load_fact_register,
    load_migration_scenarios,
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
        self.assertIn("avd-wave-plan/v1", PINNED_SCHEMAS)
        self.assertIn("avd-intake/v2", PINNED_SCHEMAS)
        self.assertIn("avd-source-inventory/v1", PINNED_SCHEMAS)
        self.assertIn("avd-assess-migration-scenarios/v1", PINNED_SCHEMAS)
        self.assertNotIn("avd-wave-plan/v1", INCUBATING_SCHEMAS)
        self.assertNotIn("avd-source-inventory/v1", INCUBATING_SCHEMAS)
        self.assertFalse((get_repo_root() / "contracts" / "incubating" / "wave-plan.schema.json").exists())
        self.assertFalse((get_repo_root() / "contracts" / "incubating" / "source-inventory.schema.json").exists())
        for schema_id in list(PINNED_SCHEMAS) + list(INCUBATING_SCHEMAS):
            schema = load_schema(schema_id)
            jsonschema.Draft202012Validator.check_schema(schema)

    def test_migration_scenarios_catalog_loads(self) -> None:
        doc = load_migration_scenarios()
        self.assertEqual(doc["schema"], "avd-assess-migration-scenarios/v1")
        self.assertEqual(len(doc["axes"]), 9)
        self.assertGreaterEqual(len(doc["rules"]), 12)
        self.assertGreaterEqual(len(doc["archetypes"]), 10)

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
            {"tool": "deployed with terraform"},
            {"image": "built with packer"},
        ]
        for sample in bad_samples:
            with self.assertRaises(RedactionViolationError):
                assert_clean_payload(sample)

        # ADR 0036: neutral interoperability/source vendor names are permitted.
        for neutral in (
            {"tool": "coexisting with nerdio"},
            {"vdi": "migrating from citrix or horizon"},
            {"bench": "benchmarking with login vsi or goliath"},
        ):
            assert_clean_payload(neutral)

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
                with (
                    self.subTest(archetype=archetype, tier=tier),
                    tempfile.TemporaryDirectory() as tmp,
                ):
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

    def test_join_c19_v2_and_fail_closed_waivers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            eng_dir = pathlib.Path(tmp)
            generate_synthetic_estate(eng_dir, archetype="small-avd", telemetry_tier="tier-3-external", seed=11)

            intake_path = eng_dir / "intake.json"
            intake_v1 = json.loads(intake_path.read_text(encoding="utf-8"))
            hp_id = json.loads((eng_dir / "source-inventory.json").read_text(encoding="utf-8"))["sourcePools"][0]["id"]

            active_w = {
                "checkId": "asm-files-private-endpoint",
                "scopeId": hp_id,
                "reasonCode": "third-party-equivalent",
                "compensatingControlClass": "service-endpoints-default-deny",
                "approverRole": "security-architect",
                "expiryDays": 90,
                "approvedOn": "2026-10-01",
                "evidenceHash": "sha256:" + ("a" * 64),
            }
            missing_approved_on_w = {
                "checkId": "asm-defender-servers",
                "scopeId": hp_id,
                "reasonCode": "accepted-risk",
                "approverRole": "risk-owner",
                "expiryDays": 90,
                "evidenceHash": "sha256:" + ("b" * 64),
            }
            missing_role_w = {
                "checkId": "asm-entra-pim",
                "scopeId": hp_id,
                "reasonCode": "transitional",
                "expiryDays": 30,
                "approvedOn": "2026-10-15",
                "evidenceHash": "sha256:" + ("c" * 64),
            }
            expired_w = {
                "checkId": "asm-purview-dlp",
                "scopeId": hp_id,
                "reasonCode": "product-unsupported",
                "approverRole": "compliance-officer",
                "expiryDays": 30,
                "approvedOn": "2026-01-01",
                "evidenceHash": "sha256:" + ("d" * 64),
            }

            intake_v2 = {
                **intake_v1,
                "schema": "avd-intake/v2",
                "useCases": ["knowledge-worker"],
                "sampleBand": "100+",
                "hasSuppressedSmallCohorts": False,
                "licenseTier": "e5",
                "licenseSku": "m365-e5",
                "infraPosture": "near-zero",
                "controlSubstitutes": [
                    {
                        "checkId": "asm-defender-servers",
                        "scopeId": "hp-abcd12",
                        "substituteClass": "third-party-edr",
                        "corroboratedBy": "mdm-policy",
                    }
                ],
                "scopeDeclarations": [
                    {
                        "scopeId": "hp-abcd12",
                        "useCases": ["knowledge-worker"],
                        "sampleBand": "100+",
                    }
                ],
                "waivers": [active_w, missing_approved_on_w, missing_role_w, expired_w],
                "interrogation": {
                    "ruleSetSha256": "sha256:" + ("1" * 64),
                    "designFingerprint": "sha256:" + ("2" * 64),
                    "status": "aligned-with-blockers",
                    "costGuardOutcome": "non-positive",
                },
            }
            intake_path.write_text(json.dumps(intake_v2, indent=2) + "\n", encoding="utf-8")

            # Default evaluation_date uses current UTC (does NOT inherit intake["answeredOn"])
            model_default = join_estate_model(eng_dir)
            self.assertEqual(model_default["evaluationDate"], dt.datetime.now(dt.UTC).date().isoformat())

            # Explicit historical replay at 2026-10-27 evaluates C19 waivers deterministically
            model = join_estate_model(eng_dir, evaluation_date="2026-10-27")
            self.assertEqual(model["evaluationDate"], "2026-10-27")
            self.assertEqual(model["activeWaivers"], [active_w])
            self.assertEqual(len(model["inactiveWaivers"]), 3)
            self.assertIn(missing_approved_on_w, model["inactiveWaivers"])
            self.assertIn(missing_role_w, model["inactiveWaivers"])
            self.assertIn(expired_w, model["inactiveWaivers"])
            self.assertEqual(len(model["warnings"]), 3)
            self.assertTrue(any("missing approvedOn" in w for w in model["warnings"]))
            self.assertTrue(any("missing approverRole" in w for w in model["warnings"]))
            self.assertTrue(any("expired on 2026-01-31" in w for w in model["warnings"]))

            persisted = json.loads((eng_dir / "estate-model.json").read_text(encoding="utf-8"))
            self.assertEqual(persisted["activeWaivers"], [active_w])
            self.assertEqual(len(persisted["inactiveWaivers"]), 3)

            # Exact boundary: 2026-10-01 + 90 days = 2026-12-30 (active on 12-30, expired on 12-31)
            model_boundary = join_estate_model(eng_dir, evaluation_date="2026-12-30")
            self.assertEqual(model_boundary["activeWaivers"], [active_w])

            model_expired = join_estate_model(eng_dir, evaluation_date="2026-12-31")
            self.assertEqual(model_expired["activeWaivers"], [])
            self.assertEqual(len(model_expired["inactiveWaivers"]), 4)
            self.assertTrue(any("expired on 2026-12-30" in w for w in model_expired["warnings"]))

            # Unsigned exporter-computed 'expired' boolean must be refused by schema
            bad_v2 = json.loads(json.dumps(intake_v2))
            bad_v2["waivers"] = [{**active_w, "expired": False}]
            intake_path.write_text(json.dumps(bad_v2, indent=2) + "\n", encoding="utf-8")
            with self.assertRaises(jsonschema.ValidationError):
                join_estate_model(eng_dir)

    def test_vendored_jcs_golden_vectors(self) -> None:
        vec_path = get_repo_root() / "tests" / "fixtures" / "interrogation-jcs-vectors.json"
        self.assertTrue(vec_path.exists())
        vectors = json.loads(vec_path.read_text(encoding="utf-8"))
        assert_clean_payload(vectors["designFingerprintVector"], context="designFingerprintVector")
        assert_clean_payload(vectors["assessmentScopeDigestVector"], context="assessmentScopeDigestVector")

        max_safe = 9007199254740991

        def _jcs_num(val: float) -> str:
            if isinstance(val, int) and not isinstance(val, bool):
                if abs(val) > max_safe:
                    raise ValueError("unsafe int")
                return "0" if val == 0 else str(val)
            if not math.isfinite(val):
                raise ValueError("non-finite")
            if val == 0.0:
                return "0"
            if val.is_integer() and abs(val) <= max_safe:
                return str(int(val))
            s = repr(float(val))
            if "e" in s or "E" in s:
                mant, exp_str = s.lower().split("e")
                exp = int(exp_str)
                mant = mant.rstrip("0").rstrip(".") if "." in mant else mant
                if -6 <= exp < 21:
                    sign = "-" if mant.startswith("-") else ""
                    digits = mant.lstrip("-").replace(".", "")
                    dot_pos = (mant.lstrip("-").index(".") if "." in mant.lstrip("-") else len(digits)) + exp
                    if dot_pos <= 0:
                        return f"{sign}0.{'0' * (-dot_pos)}{digits}"
                    if dot_pos >= len(digits):
                        return f"{sign}{digits}{'0' * (dot_pos - len(digits))}"
                    return f"{sign}{digits[:dot_pos]}.{digits[dot_pos:]}"
                return f"{mant}e{'+' if exp >= 0 else ''}{exp}"
            return s.rstrip("0").rstrip(".") if "." in s else s

        def _jcs_str(s: str) -> str:
            out = ['"']
            for ch in s:
                c = ord(ch)
                if c == 0x08:
                    out.append(r"\b")
                elif c == 0x09:
                    out.append(r"\t")
                elif c == 0x0A:
                    out.append(r"\n")
                elif c == 0x0C:
                    out.append(r"\f")
                elif c == 0x0D:
                    out.append(r"\r")
                elif c == 0x22:
                    out.append(r"\"")
                elif c == 0x5C:
                    out.append(r"\\")
                elif c < 0x20:
                    out.append(f"\\u{c:04x}")
                else:
                    out.append(ch)
            out.append('"')
            return "".join(out)

        def _jcs_dumps(obj: Any) -> str:
            if obj is None:
                return "null"
            if isinstance(obj, bool):
                return "true" if obj else "false"
            if isinstance(obj, (int, float)):
                return _jcs_num(obj)
            if isinstance(obj, str):
                return _jcs_str(obj)
            if isinstance(obj, list):
                return "[" + ",".join(_jcs_dumps(x) for x in obj) + "]"
            if isinstance(obj, dict):
                keys = sorted(obj.keys(), key=lambda k: k.encode("utf-16-be"))
                return "{" + ",".join(f"{_jcs_str(k)}:{_jcs_dumps(obj[k])}" for k in keys) + "}"
            raise TypeError(type(obj).__name__)

        for ev in vectors["edgeVectors"]:
            self.assertEqual(_jcs_dumps(ev["input"]), ev["expectedJcs"], ev["name"])

        for bad_int in (
            int(vectors["rejectedEdgeValues"]["unsafeInt"]),
            int(vectors["rejectedEdgeValues"]["unsafeNegativeInt"]),
        ):
            with self.assertRaises(ValueError):
                _jcs_dumps(bad_int)

        for nf in vectors["rejectedEdgeValues"]["nonFinite"]:
            with self.assertRaises(ValueError):
                _jcs_dumps(float(nf))

        df = vectors["designFingerprintVector"]
        df_doc = {
            "activeWaivers": sorted(df["activeWaivers"], key=_jcs_dumps),
            "resolvedScopeVectors": sorted(df["resolvedScopeVectors"], key=_jcs_dumps),
        }
        df_jcs = _jcs_dumps(df_doc)
        self.assertEqual(df_jcs, df["expectedJcs"])
        self.assertEqual("sha256:" + hashlib.sha256(df_jcs.encode("utf-8")).hexdigest(), df["expectedSha256"])

        sd = vectors["assessmentScopeDigestVector"]
        sd_doc = {
            "scopes": sorted(sd["scopes"], key=_jcs_dumps),
            "waivers": sorted(sd["waivers"], key=_jcs_dumps),
        }
        sd_jcs = _jcs_dumps(sd_doc)
        self.assertEqual(sd_jcs, sd["expectedJcs"])
        self.assertEqual("sha256:" + hashlib.sha256(sd_jcs.encode("utf-8")).hexdigest(), sd["expectedSha256"])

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
