# Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
"""T6 regression tests: waiver date bounds, overflow, regex newline bypass, warning sanitization, and evaluation_date plumbing."""

from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from avdmf.cli import main as cli_main
from avdmf.core.analyze import analyze_estate
from avdmf.core.contracts import PINNED_SCHEMAS, validate_contract
from avdmf.core.design import design_target_state
from avdmf.core.join import (
    ISO_DATE_RE,
    SHA256_PREFIXED_RE,
    _classify_intake_waivers,
    _parse_iso_date,
    cached_evaluation_date_matches,
    join_estate_model,
    resolve_evaluation_date,
)
from avdmf.core.redact_guard import assert_clean_file
from avdmf.core.synthetic import generate_synthetic_estate
from avdmf.core.verify import verify_migration_parity
from avdmf.core.waves import solve_migration_waves

VALID_HASH = "sha256:" + ("a" * 64)


class TestT6WaiverAndEvaluationDateHardening(unittest.TestCase):
    def _make_v2_estate(self, eng_dir: pathlib.Path, waivers: list[dict]) -> None:
        generate_synthetic_estate(eng_dir, archetype="small-avd", telemetry_tier="tier-3-external", seed=17)
        intake_path = eng_dir / "intake.json"
        intake_v1 = json.loads(intake_path.read_text(encoding="utf-8"))
        intake_v2 = {
            **intake_v1,
            "schema": "avd-intake/v2",
            "useCases": ["knowledge-worker"],
            "sampleBand": "100+",
            "hasSuppressedSmallCohorts": False,
            "waivers": waivers,
            "interrogation": {
                "ruleSetSha256": "sha256:" + ("1" * 64),
                "designFingerprint": "sha256:" + ("2" * 64),
                "status": "aligned-with-blockers",
                "costGuardOutcome": "non-positive",
            },
        }
        intake_path.write_text(json.dumps(intake_v2, indent=2) + "\n", encoding="utf-8")

    def test_non_list_or_non_dict_waivers_raise_value_error(self) -> None:
        with self.assertRaises(ValueError):
            _classify_intake_waivers("not-a-list", "2026-10-27")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            _classify_intake_waivers(["not-a-dict"], "2026-10-27")  # type: ignore[list-item]

    def test_future_dated_waiver_is_inactive(self) -> None:
        future_w = {
            "checkId": "asm-files-private-endpoint",
            "scopeId": "hp-00000001",
            "reasonCode": "third-party-equivalent",
            "approverRole": "security-architect",
            "expiryDays": 90,
            "approvedOn": "2026-11-15",
            "evidenceHash": VALID_HASH,
        }
        active, inactive, warnings = _classify_intake_waivers([future_w], "2026-10-27")
        self.assertEqual(active, [])
        self.assertEqual(inactive, [future_w])
        self.assertEqual(len(warnings), 1)
        self.assertIn("approvedOn is after evaluation_date", warnings[0])

    def test_date_and_int_overflow_fail_closed(self) -> None:
        max_date_w = {
            "checkId": "asm-files-private-endpoint",
            "scopeId": "hp-00000001",
            "reasonCode": "third-party-equivalent",
            "approverRole": "security-architect",
            "expiryDays": 30,
            "approvedOn": "9999-12-31",
            "evidenceHash": VALID_HASH,
        }
        huge_exp_float_w = {
            **max_date_w,
            "checkId": "asm-defender-servers",
            "approvedOn": "2026-10-01",
            "expiryDays": 1e20,
        }
        huge_exp_int_w = {
            **max_date_w,
            "checkId": "asm-entra-pim",
            "approvedOn": "2026-10-01",
            "expiryDays": int(1e20),
        }
        active, inactive, warnings = _classify_intake_waivers(
            [max_date_w, huge_exp_float_w, huge_exp_int_w],
            "9999-12-31",
        )
        self.assertEqual(active, [])
        self.assertEqual(len(inactive), 3)
        self.assertTrue(any("expiry date overflow" in w for w in warnings))
        self.assertEqual(sum(1 for w in warnings if "invalid expiryDays" in w), 2)
        self.assertTrue(all("1e+20" not in w and "100000000000000000000" not in w for w in warnings))

    def test_trailing_newline_regex_bypass_rejected(self) -> None:
        self.assertIsNone(SHA256_PREFIXED_RE.fullmatch(VALID_HASH + "\n"))
        self.assertIsNone(ISO_DATE_RE.fullmatch("2026-10-27\n"))
        with self.assertRaises(ValueError):
            _parse_iso_date("2026-10-27\n", "evaluation_date")

        bad_hash_w = {
            "checkId": "asm-files-private-endpoint",
            "scopeId": "hp-00000001",
            "reasonCode": "third-party-equivalent",
            "approverRole": "security-architect",
            "expiryDays": 90,
            "approvedOn": "2026-10-01",
            "evidenceHash": VALID_HASH + "\n",
        }
        bad_date_w = {
            **bad_hash_w,
            "checkId": "asm-defender-servers",
            "approvedOn": "2026-10-01\n",
            "evidenceHash": VALID_HASH,
        }
        active, inactive, warnings = _classify_intake_waivers([bad_hash_w, bad_date_w], "2026-10-27")
        self.assertEqual(active, [])
        self.assertEqual(len(inactive), 2)
        self.assertTrue(any("invalid evidenceHash" in w for w in warnings))
        self.assertTrue(any("invalid approvedOn" in w for w in warnings))

    def test_wave0_waiver_warnings_are_sanitized_and_never_interpolate_raw_values(self) -> None:
        raw_role_sentinel = "untrusted-role-CANARY\ninjected-line"
        raw_expiry_sentinel = "99999-EXPIRY-CANARY"
        dirty_check_id = "asm-check\nwith spaces!" + ("z" * 100)
        dirty_scope_id = "hp-00000001\r\n<script>"

        bad_role_w = {
            "checkId": dirty_check_id,
            "scopeId": dirty_scope_id,
            "reasonCode": "accepted-risk",
            "approverRole": raw_role_sentinel,
            "expiryDays": 90,
            "approvedOn": "2026-10-01",
            "evidenceHash": VALID_HASH,
        }
        bad_expiry_w = {
            "checkId": "asm-defender-servers",
            "scopeId": "hp-00000001",
            "reasonCode": "accepted-risk",
            "approverRole": "security-architect",
            "expiryDays": raw_expiry_sentinel,
            "approvedOn": "2026-10-01",
            "evidenceHash": VALID_HASH,
        }
        active, inactive, warnings = _classify_intake_waivers([bad_role_w, bad_expiry_w], "2026-10-27")
        self.assertEqual(active, [])
        self.assertEqual(len(inactive), 2)
        self.assertEqual(len(warnings), 2)
        for msg in warnings:
            self.assertNotIn(raw_role_sentinel, msg)
            self.assertNotIn("CANARY", msg)
            self.assertNotIn("\n", msg)
            self.assertNotIn("\r", msg)
            self.assertNotIn("<script>", msg)
            self.assertLessEqual(len(msg), 200)

    def test_evaluation_date_plumbing_and_cached_estate_model_invalidation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            eng = pathlib.Path(tmp)
            waiver = {
                "checkId": "asm-files-private-endpoint",
                "scopeId": "hp-00000001",
                "reasonCode": "third-party-equivalent",
                "approverRole": "security-architect",
                "expiryDays": 90,
                "approvedOn": "2026-10-01",
                "evidenceHash": VALID_HASH,
            }
            self._make_v2_estate(eng, [waiver])
            hp_id = json.loads((eng / "source-inventory.json").read_text(encoding="utf-8"))["sourcePools"][0]["id"]
            intake_doc = json.loads((eng / "intake.json").read_text(encoding="utf-8"))
            intake_doc["waivers"][0]["scopeId"] = hp_id
            (eng / "intake.json").write_text(json.dumps(intake_doc, indent=2) + "\n", encoding="utf-8")

            # Seed cached estate-model.json at 2026-10-27 (waiver active until 2026-12-30)
            m1 = join_estate_model(eng, evaluation_date="2026-10-27")
            self.assertEqual(m1["evaluationDate"], "2026-10-27")
            self.assertEqual(len(m1["activeWaivers"]), 1)
            self.assertEqual(m1["warnings"], [])

            # analyze_estate with a different evaluation_date must invalidate cached estate-model.json
            analyze_estate(eng, evaluation_date="2026-12-31")
            cached = json.loads((eng / "estate-model.json").read_text(encoding="utf-8"))
            self.assertEqual(cached["evaluationDate"], "2026-12-31")
            self.assertEqual(cached["activeWaivers"], [])
            self.assertTrue(any("expired on 2026-12-30" in w for w in cached["warnings"]))

            # Re-seed active cache, then verify design_target_state invalidates stale cache
            join_estate_model(eng, evaluation_date="2026-10-27")
            design_target_state(eng, evaluation_date="2026-12-31")
            cached = json.loads((eng / "estate-model.json").read_text(encoding="utf-8"))
            self.assertEqual(cached["evaluationDate"], "2026-12-31")
            self.assertEqual(cached["activeWaivers"], [])

            # Re-seed active cache, then verify solve_migration_waves invalidates stale cache & propagates wave-0 warning
            join_estate_model(eng, evaluation_date="2026-10-27")
            wp = solve_migration_waves(eng, evaluation_date="2026-12-31")
            cached = json.loads((eng / "estate-model.json").read_text(encoding="utf-8"))
            self.assertEqual(cached["evaluationDate"], "2026-12-31")
            self.assertEqual(wp["generatedUtc"], "2026-12-31T12:00:00Z")
            self.assertTrue(any("expired on 2026-12-30" in w for w in wp["waves"][0]["warnings"]))

            # Re-seed active cache, then verify verify_migration_parity invalidates stale cache
            join_estate_model(eng, evaluation_date="2026-10-27")
            verify_migration_parity(eng, wave_number=0, evaluation_date="2026-12-31")
            cached = json.loads((eng / "estate-model.json").read_text(encoding="utf-8"))
            self.assertEqual(cached["evaluationDate"], "2026-12-31")
            self.assertEqual(cached["activeWaivers"], [])

    def test_cli_evaluation_date_flags_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            eng = pathlib.Path(tmp)
            waiver = {
                "checkId": "asm-files-private-endpoint",
                "scopeId": "hp-00000001",
                "reasonCode": "third-party-equivalent",
                "approverRole": "security-architect",
                "expiryDays": 90,
                "approvedOn": "2026-10-01",
                "evidenceHash": VALID_HASH,
            }
            self._make_v2_estate(eng, [waiver])
            hp_id = json.loads((eng / "source-inventory.json").read_text(encoding="utf-8"))["sourcePools"][0]["id"]
            intake_doc = json.loads((eng / "intake.json").read_text(encoding="utf-8"))
            intake_doc["waivers"][0]["scopeId"] = hp_id
            (eng / "intake.json").write_text(json.dumps(intake_doc, indent=2) + "\n", encoding="utf-8")

            self.assertEqual(cli_main(["join", "--engagement", str(eng), "--evaluation-date", "2026-10-27"]), 0)
            self.assertEqual(cli_main(["gate", "--engagement", str(eng)]), 0)
            self.assertEqual(cli_main(["analyze", "--engagement", str(eng), "--evaluation-date", "2026-10-27"]), 0)
            self.assertEqual(cli_main(["design", "--engagement", str(eng), "--evaluation-date", "2026-10-27"]), 0)
            self.assertEqual(cli_main(["waves", "--engagement", str(eng), "--evaluation-date", "2026-12-31"]), 0)
            wp = json.loads((eng / "wave-plan.json").read_text(encoding="utf-8"))
            self.assertTrue(any("expired on 2026-12-30" in w for w in wp["waves"][0]["warnings"]))
            self.assertEqual(cli_main(["verify", "--engagement", str(eng), "--wave", "0", "--evaluation-date", "2026-12-31"]), 0)
            cached = json.loads((eng / "estate-model.json").read_text(encoding="utf-8"))
            self.assertEqual(cached["evaluationDate"], "2026-12-31")

    def test_assessment_v2_schema_registration_and_v1_rejection(self) -> None:
        self.assertIn("avd-assessment/v2", PINNED_SCHEMAS)
        self.assertNotIn("avd-assessment/v1", PINNED_SCHEMAS)
        minimal_v2 = {
            "schema": "avd-assessment/v2",
            "estate": "est-00000001",
            "generatedUtc": "2026-10-27T12:00:00Z",
            "producer": {"name": "avd-current-state", "version": "1.0.0"},
            "method": {
                "version": 1,
                "commit": "0" * 40,
                "sha256": "a" * 64,
                "factRegister": 1,
            },
            "inputs": {
                "facts": {"generatedUtc": "2026-10-27T12:00:00Z", "sha256": "b" * 64},
                "intake": None,
            },
            "results": [],
            "pillars": [],
            "decisions": [],
        }
        validate_contract(minimal_v2, "avd-assessment/v2")
        mismatched_v1 = {**minimal_v2, "schema": "avd-assessment/v1"}
        with self.assertRaises(KeyError):
            validate_contract(mismatched_v1)
        with self.assertRaises(ValueError):
            validate_contract(mismatched_v1, "avd-assessment/v2")

    def test_file_passes_redaction_guard(self) -> None:
        assert_clean_file(pathlib.Path(__file__), allow_doc_placeholders=True)

    def test_default_utc_evaluation_expires_historical_waivers_on_replay(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            eng = pathlib.Path(tmp)
            historical_c19_waiver = {
                "checkId": "asm-files-private-endpoint",
                "scopeId": "hp-00000001",
                "reasonCode": "third-party-equivalent",
                "approverRole": "security-architect",
                "expiryDays": 90,
                "approvedOn": "2024-05-01",
                "evidenceHash": VALID_HASH,
            }
            self._make_v2_estate(eng, [historical_c19_waiver])
            hp_id = json.loads((eng / "source-inventory.json").read_text(encoding="utf-8"))["sourcePools"][0]["id"]
            intake_doc = json.loads((eng / "intake.json").read_text(encoding="utf-8"))
            intake_doc["answeredOn"] = "2024-06-01"
            intake_doc["waivers"][0]["scopeId"] = hp_id
            (eng / "intake.json").write_text(json.dumps(intake_doc, indent=2) + "\n", encoding="utf-8")

            # Seed engagement at historical date 2024-06-01 where both C19 and C29 waivers are active
            historical_c29_waiver = {
                "gateId": "capacity",
                "ownerRole": "lead-architect",
                "reasonCode": "compensating-control",
                "expiresOn": "2024-07-30",
                "evidenceHash": VALID_HASH,
            }
            m_hist = join_estate_model(eng, evaluation_date="2024-06-01")
            self.assertEqual(len(m_hist["activeWaivers"]), 1)
            wp_hist = solve_migration_waves(
                eng,
                capacity="off",
                waivers=[historical_c29_waiver],
                strict_waivers=True,
                evaluation_date="2024-06-01",
            )
            self.assertEqual(wp_hist["generatedUtc"], "2024-06-01T12:00:00Z")

            # Replay without evaluation_date defaults to current UTC, expiring both historical waivers
            today_utc = dt.datetime.now(dt.UTC).date().isoformat()
            m_replay = join_estate_model(eng)
            self.assertEqual(m_replay["evaluationDate"], today_utc)
            self.assertEqual(m_replay["activeWaivers"], [])
            self.assertTrue(any("expired on 2024-07-30" in w for w in m_replay["warnings"]))

            # Re-seed historical cache and replay solve_migration_waves with omitted evaluation_date
            join_estate_model(eng, evaluation_date="2024-06-01")
            analyze_estate(eng, evaluation_date="2024-06-01")
            design_target_state(eng, evaluation_date="2024-06-01")

            with self.assertRaises(ValueError):
                solve_migration_waves(
                    eng,
                    capacity="off",
                    waivers=[historical_c29_waiver],
                    strict_waivers=True,
                )

            wp_replay = solve_migration_waves(eng)
            self.assertTrue(wp_replay["generatedUtc"].startswith(f"{today_utc}T"))
            self.assertNotEqual(wp_replay["generatedUtc"], "2026-10-27T12:00:00Z")
            self.assertEqual(
                json.loads((eng / "estate-model.json").read_text(encoding="utf-8"))["evaluationDate"],
                today_utc,
            )
            self.assertEqual(
                json.loads((eng / "analysis-report.json").read_text(encoding="utf-8"))["evaluationDate"],
                today_utc,
            )
            self.assertEqual(
                json.loads((eng / "manifest.json").read_text(encoding="utf-8"))["evaluationDate"],
                today_utc,
            )

    def test_evaluation_date_validation_and_malformed_inputs_fail_closed(self) -> None:
        self.assertEqual(resolve_evaluation_date("2026-10-27"), "2026-10-27")
        self.assertEqual(resolve_evaluation_date("2026-10-27T23:59:59Z"), "2026-10-27")
        self.assertEqual(resolve_evaluation_date("2026-10-27T00:00:00+00:00"), "2026-10-27")
        self.assertTrue(cached_evaluation_date_matches({"evaluationDate": "2026-10-27T12:00:00Z"}, "2026-10-27"))
        self.assertFalse(cached_evaluation_date_matches({"evaluationDate": "2026-10-28"}, "2026-10-27"))

        bad_values: list[object] = [
            "",
            "not-a-date",
            "2026-13-01",
            "2026-10-27\n",
            "2026-10-27T12:00:00",
            "2026-10-27T12:00:00+05:00",
            "1999-12-31",
            "2101-01-01",
            12345,
        ]
        for bad in bad_values:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                resolve_evaluation_date(bad)  # type: ignore[arg-type]

        with tempfile.TemporaryDirectory() as tmp:
            eng = pathlib.Path(tmp)
            self._make_v2_estate(eng, [])
            for fn in (
                lambda: join_estate_model(eng, evaluation_date="bad-date"),
                lambda: analyze_estate(eng, evaluation_date="2026-10-27T12:00:00"),
                lambda: design_target_state(eng, evaluation_date="1999-01-01"),
                lambda: solve_migration_waves(eng, evaluation_date="2026-10-27\n"),
                lambda: solve_migration_waves(eng, now_utc="not-a-timestamp"),
                lambda: verify_migration_parity(eng, evaluation_date="2105-01-01"),
                lambda: cli_main(["join", "--engagement", str(eng), "--evaluation-date", "bad-date"]),
            ):
                with self.assertRaises(ValueError):
                    fn()

    def test_cached_analysis_and_manifest_invalidation_on_drift(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            eng = pathlib.Path(tmp)
            self._make_v2_estate(eng, [])

            for mode in ("missing", "malformed", "mismatched"):
                with self.subTest(cache_file="analysis-report.json", mode=mode):
                    join_estate_model(eng, evaluation_date="2026-10-27")
                    analyze_estate(eng, evaluation_date="2026-10-27")
                    analysis_path = eng / "analysis-report.json"
                    doc = json.loads(analysis_path.read_text(encoding="utf-8"))
                    doc["appClusters"] = [
                        {
                            "clusterId": "cluster-99",
                            "poolIds": ["hp-00000000"],
                            "sharedApps": ["stale-sentinel"],
                            "minJaccardSimilarity": 1.0,
                        }
                    ]
                    if mode == "missing":
                        doc.pop("evaluationDate", None)
                    elif mode == "malformed":
                        doc["evaluationDate"] = "not-a-date"
                    else:
                        doc["evaluationDate"] = "2026-10-28"
                    analysis_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")

                    design_target_state(eng, evaluation_date="2026-10-27")
                    recomputed = json.loads(analysis_path.read_text(encoding="utf-8"))
                    self.assertEqual(recomputed["evaluationDate"], "2026-10-27")
                    self.assertNotIn("stale-sentinel", json.dumps(recomputed))

                with self.subTest(cache_file="manifest.json", mode=mode):
                    design_target_state(eng, evaluation_date="2026-10-27")
                    manifest_path = eng / "manifest.json"
                    mdoc = json.loads(manifest_path.read_text(encoding="utf-8"))
                    mdoc["cost"]["monthlyTotal"] = 999999.99
                    if mode == "missing":
                        mdoc.pop("evaluationDate", None)
                    elif mode == "malformed":
                        mdoc["evaluationDate"] = "2026-99-99"
                    else:
                        mdoc["evaluationDate"] = "2026-10-28"
                    manifest_path.write_text(json.dumps(mdoc, indent=2) + "\n", encoding="utf-8")

                    wp = solve_migration_waves(eng, evaluation_date="2026-10-27")
                    recomputed_m = json.loads(manifest_path.read_text(encoding="utf-8"))
                    self.assertEqual(recomputed_m["evaluationDate"], "2026-10-27")
                    self.assertNotEqual(recomputed_m["cost"]["monthlyTotal"], 999999.99)
                    self.assertEqual(wp["generatedUtc"], "2026-10-27T12:00:00Z")

                    # Also verify verify_migration_parity invalidates stale manifest.json and analysis-report.json
                    mdoc2 = json.loads(manifest_path.read_text(encoding="utf-8"))
                    mdoc2["cost"]["monthlyTotal"] = 888888.88
                    if mode == "missing":
                        mdoc2.pop("evaluationDate", None)
                    elif mode == "malformed":
                        mdoc2["evaluationDate"] = "bad-date"
                    else:
                        mdoc2["evaluationDate"] = "2026-10-29"
                    manifest_path.write_text(json.dumps(mdoc2, indent=2) + "\n", encoding="utf-8")

                    verify_migration_parity(eng, wave_number=0, evaluation_date="2026-10-27")
                    recomputed_m2 = json.loads(manifest_path.read_text(encoding="utf-8"))
                    self.assertEqual(recomputed_m2["evaluationDate"], "2026-10-27")
                    self.assertNotEqual(recomputed_m2["cost"]["monthlyTotal"], 888888.88)

                    # Also verify solve_migration_waves and verify_migration_parity directly invalidate stale analysis-report.json
                    for caller_name, caller_fn in (
                        ("waves", lambda: solve_migration_waves(eng, evaluation_date="2026-10-27")),
                        ("verify", lambda: verify_migration_parity(eng, wave_number=0, evaluation_date="2026-10-27")),
                    ):
                        with self.subTest(caller=caller_name, cache_file="analysis-report.json", mode=mode):
                            adoc = json.loads(analysis_path.read_text(encoding="utf-8"))
                            adoc["appClusters"] = [
                                {
                                    "clusterId": "cluster-99",
                                    "poolIds": ["hp-00000000"],
                                    "sharedApps": ["stale-sentinel"],
                                    "minJaccardSimilarity": 1.0,
                                }
                            ]
                            if mode == "missing":
                                adoc.pop("evaluationDate", None)
                            elif mode == "malformed":
                                adoc["evaluationDate"] = "not-a-date"
                            else:
                                adoc["evaluationDate"] = "2026-10-28"
                            analysis_path.write_text(json.dumps(adoc, indent=2) + "\n", encoding="utf-8")
                            caller_fn()
                            recomputed_a = json.loads(analysis_path.read_text(encoding="utf-8"))
                            self.assertEqual(recomputed_a["evaluationDate"], "2026-10-27")
                            self.assertNotIn("stale-sentinel", json.dumps(recomputed_a))


if __name__ == "__main__":
    unittest.main()
