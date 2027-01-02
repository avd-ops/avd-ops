"""Black-box acceptance and regression tests for T6 deterministic interrogation and C19 -> deploy-config/v1 compiler.

Personal project, not for production, as is, not affiliated with the author's
employer or Microsoft.
"""

from __future__ import annotations

import ast
import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

from scripts.interrogation import (
    SECURE_STRING_KEYS,
    CompileConfigError,
    ConstraintSchemaError,
    RedactionError,
    SatBudgetExceededError,
    YamlSubsetError,
    apply_sigma_bifurcation,
    band_user_count,
    compile_deploy_config,
    eval_k3,
    evaluate_cost_guard,
    evaluate_waiver_status,
    exists_completion,
    fast_diag,
    jcs_dumps,
    lint_redaction,
    load_constraints,
    load_philosophy_profile,
    loads_yaml,
    propose_replacement_repairs,
    quick_xplain,
    run_h61_sweep,
    run_h64_sweep,
    run_interrogation,
    run_joint_estate_check,
    sha256_jcs,
    suppress_small_cohorts,
    verify_acyclic_guards,
)
from scripts.interrogation.interrogate import (
    _load_default_rate_snapshot,
    build_intake_from_bundle,
)
from scripts.sizing_cost_engine.pricing import CatalogIntegrityError

REPO_ROOT = Path(__file__).resolve().parent.parent
INTERROGATION_DIR = REPO_ROOT / "scripts" / "interrogation"
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "interrogation"
DEPLOY_SCHEMA_PATH = REPO_ROOT / "site" / "deploy" / "deploy-config.schema.json"
DEPLOY_CONTRACT_PATH = REPO_ROOT / "site" / "deploy" / "deploy-contract.json"

SYNTHETIC_TENANT = "11111111-1111-1111-1111-111111111111"
SYNTHETIC_SUB = "22222222-2222-2222-2222-222222222222"
SYNTHETIC_SUBNET = (
    f"/subscriptions/{SYNTHETIC_SUB}/resourceGroups/rg-avd-net"
    "/providers/Microsoft.Network/virtualNetworks/vnet-avd/subnets/snet-avd"
)
SYNTHETIC_VNET = (
    f"/subscriptions/{SYNTHETIC_SUB}/resourceGroups/rg-avd-net"
    "/providers/Microsoft.Network/virtualNetworks/vnet-avd"
)
SYNTHETIC_DEADLINE = "2026-12-31T23:59:59Z"

FORBIDDEN_IMPORTS = frozenset(
    {
        "yaml",
        "jsonschema",
        "requests",
        "httpx",
        "urllib.request",
        "socket",
        "ssl",
        "http.client",
        "openai",
        "anthropic",
    }
)


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _assert_matches_deploy_schema(testcase: unittest.TestCase, config: dict[str, Any]) -> None:
    """Independent black-box validator against site/deploy/deploy-config.schema.json."""
    schema = _load_json(DEPLOY_SCHEMA_PATH)
    defs = schema["$defs"]
    props = schema["properties"]

    testcase.assertIsInstance(config, dict)
    testcase.assertLessEqual(len(config), schema["maxProperties"])
    for req in schema["required"]:
        testcase.assertIn(req, config, f"Missing required property {req}")
    if schema.get("additionalProperties") is False:
        extra = set(config.keys()) - set(props.keys())
        testcase.assertEqual(extra, set(), f"Disallowed additionalProperties: {extra}")

    def check_spec(val: Any, spec: dict[str, Any], field: str) -> None:
        if "$ref" in spec:
            spec = defs[spec["$ref"].split("/")[-1]]
        t = spec.get("type")
        if t == "string":
            testcase.assertIsInstance(val, str, field)
            if "const" in spec:
                testcase.assertEqual(val, spec["const"], field)
            if "enum" in spec:
                testcase.assertIn(val, spec["enum"], field)
            if "maxLength" in spec:
                testcase.assertLessEqual(len(val), spec["maxLength"], field)
            if "pattern" in spec:
                testcase.assertIsNotNone(re.match(rf"^(?:{spec['pattern']})$", val), f"{field}: {val!r}")
                testcase.assertNotIn("\n", val, field)
        elif t == "boolean":
            testcase.assertIsInstance(val, bool, field)
        elif t == "integer":
            testcase.assertIsInstance(val, int, field)
            testcase.assertNotIsInstance(val, bool, field)
            if "minimum" in spec:
                testcase.assertGreaterEqual(val, spec["minimum"], field)
            if "maximum" in spec:
                testcase.assertLessEqual(val, spec["maximum"], field)
        elif t == "number":
            testcase.assertIsInstance(val, (int, float), field)
            testcase.assertNotIsInstance(val, bool, field)
        elif t == "array":
            testcase.assertIsInstance(val, list, field)
            if "minItems" in spec:
                testcase.assertGreaterEqual(len(val), spec["minItems"], field)
            if "maxItems" in spec:
                testcase.assertLessEqual(len(val), spec["maxItems"], field)
            if spec.get("uniqueItems"):
                testcase.assertEqual(len(set(val)), len(val), field)
            for idx, item in enumerate(val):
                check_spec(item, spec["items"], f"{field}[{idx}]")

    for k, v in config.items():
        check_spec(v, props[k], k)

    # Check allOf invariants directly from schema
    for forbidden_secret in SECURE_STRING_KEYS:
        testcase.assertNotIn(forbidden_secret, config)
    if config.get("path") == "automated":
        testcase.assertEqual(config.get("cloud"), "commercial")
        testcase.assertNotEqual(config.get("identitySolution"), "EntraId")
        testcase.assertIn(config.get("keyManagementDisks"), ("CustomerManaged", "CustomerManagedHSM"))
    if config.get("path") == "poc":
        testcase.assertEqual(config.get("identitySolution"), "EntraKerberos-CloudOnly")
    if config.get("isLab") is False:
        testcase.assertIs(config.get("externalAttachEligible"), False)
        testcase.assertIs(config.get("keyVaultEnablePurgeProtection"), True)
    if config.get("reuseExistingKeyVault") is True:
        testcase.assertIs(config.get("keyVaultEnablePurgeProtection"), True)
    if config.get("defaultRouting") == "nva":
        testcase.assertIn("nvaIpAddress", config)


class YamlSubsetAndConstraintsIntegrityTests(unittest.TestCase):
    def test_yaml_subset_parsing_rules(self) -> None:
        doc = loads_yaml(
            "# leading comment\n"
            "schema: avd-ops-test/v1 # trailing comment\n"
            "anchor: ref:adr-0061#disconnected-azure-local\n"
            "url: https://learn.microsoft.com/azure/virtual-desktop/\n"
            "emptyKey:\n"
            "  nestedFlow: {a: [1, {b: true, c: 'x:y#z'}], d: null}\n"
            "items:\n"
            "  - first: 42\n"
            "    flag: false\n"
            "  - ref:other#sec\n"
        )
        self.assertEqual(doc["schema"], "avd-ops-test/v1")
        self.assertEqual(doc["anchor"], "ref:adr-0061#disconnected-azure-local")
        self.assertEqual(doc["url"], "https://learn.microsoft.com/azure/virtual-desktop/")
        self.assertEqual(doc["emptyKey"]["nestedFlow"], {"a": [1, {"b": True, "c": "x:y#z"}], "d": None})
        self.assertEqual(doc["items"], [{"first": 42, "flag": False}, "ref:other#sec"])

    def test_yaml_subset_rejects_tabs_and_duplicate_keys(self) -> None:
        with self.assertRaises(YamlSubsetError):
            loads_yaml("root:\n\tchild: 1\n")
        with self.assertRaises(YamlSubsetError):
            loads_yaml("a: 1\na: 2\n")
        with self.assertRaises(YamlSubsetError):
            loads_yaml("flow: {k: 1, k: 2}\n")

    def test_yaml_subset_rejects_trailing_quote_garbage_and_invalid_hex_escape(self) -> None:
        for bad_yaml in (
            'a: "hello" "world"\n',
            "a: 'hello' 'world'\n",
            'a: "hello" trailing\n',
            'a: "\\xZZ"\n',
        ):
            with self.subTest(bad_yaml=bad_yaml), self.assertRaises(YamlSubsetError):
                loads_yaml(bad_yaml)

    def test_constraints_yaml_invariants(self) -> None:
        cdata = load_constraints()
        hard_rules = []
        for rule in cdata["rules"]:
            r_id = rule["id"]
            with self.subTest(rule=r_id):
                if rule["class"] in ("infeasible", "ineligible"):
                    self.assertIs(rule["waivable"], False)
                    self.assertEqual(rule["defaultOutcome"], "blocked")
                    self.assertTrue(rule["claims"])
                    self.assertNotEqual(rule.get("standing"), "prior")
                    hard_rules.append(rule)
                if rule.get("standing") == "prior":
                    self.assertNotIn(rule["class"], ("infeasible", "ineligible"))
                self.assertEqual(eval_k3(rule["when"], rule["positiveFixture"]), "T")
                self.assertEqual(eval_k3(rule["when"], rule["negativeFixture"]), "F")

        for agg in cdata["aggregateRules"]:
            if agg.get("standing") == "prior":
                self.assertNotIn(agg["class"], ("infeasible", "ineligible"))

        order = verify_acyclic_guards(cdata["questions"])
        self.assertTrue(len(order) > 0)

        status, witness = exists_completion(hard_rules, cdata["domains"], {})
        self.assertEqual(status, "SAT")
        self.assertIsNotNone(witness)

    def test_load_constraints_rejects_invalid_rule_standing_or_cycle(self) -> None:
        cdata = load_constraints()
        bad_prior = copy.deepcopy(cdata)
        bad_prior["rules"][0]["standing"] = "prior"
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad-prior.yaml"
            p.write_text(json.dumps(bad_prior), encoding="utf-8")
            with self.assertRaises(ConstraintSchemaError):
                load_constraints(p)

        cyclic_questions = [
            {"id": "q1", "binds": ["a"], "guard": {"op": "eq", "var": "b", "val": 1}},
            {"id": "q2", "binds": ["b"], "guard": {"op": "eq", "var": "a", "val": 1}},
        ]
        with self.assertRaises(ConstraintSchemaError):
            verify_acyclic_guards(cyclic_questions)


class InterrogationDeterminismAndK3Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.cdata = load_constraints()

    def test_jcs_and_run_determinism_api_and_cli(self) -> None:
        # RFC 8785 JCS edge cases: -0.0 -> 0 and UTF-16-BE key order
        self.assertEqual(jcs_dumps({"b": -0.0, "a": 1.0}), '{"a":1,"b":0}')
        self.assertEqual(jcs_dumps({"b": 1, "a": 2}), '{"a":2,"b":1}')
        # Astral UTF-16-BE key sort (U+1F600 -> 0xD83D 0xDE00 < U+FF00)
        self.assertEqual(jcs_dumps({"\uff00": 1, "\U0001f600": 2}), '{"\U0001f600":2,"\uff00":1}')
        # IEEE-754 safe-integer boundary and lone-surrogate rejections per ADR 0065
        self.assertEqual(jcs_dumps(9007199254740991.0), "9007199254740991")
        self.assertEqual(jcs_dumps(-9007199254740991.0), "-9007199254740991")
        for bad_val in (9007199254740992.0, -9007199254740992.0, 1e21, "\ud800", "\udfff"):
            with self.subTest(bad_val=repr(bad_val)), self.assertRaises(ValueError):
                jcs_dumps(bad_val)

        answers = {
            "cloud": "commercial",
            "isolationClass": "standard",
            "hostPlacement": "azure",
            "identityLane": "entra-only",
            "legacyAuthRequired": "entra-kerberos-only",
            "licenseSku": "m365-e3",
            "licenseTier": "floor",
            "infraPosture": "near-zero",
            "availabilityClass": "best-effort",
            "regulatedData": False,
            "endpointPosture": "managed",
            "appMultiSessionCompat": "compatible",
            "poolType": "pooled",
            "hostAgent": "none",
            "gpuVendor": "none",
            "profileAuth": "aadkerb",
            "bcdrModel": "cloud-cache",
            "mediaTier": "ssd",
            "externalB2B": False,
        }
        r1 = run_interrogation(self.cdata, answers=answers, cohort_users=100, now_date="2026-12-24")
        r2 = run_interrogation(self.cdata, answers=answers, cohort_users=100, now_date="2026-12-24")
        self.assertEqual(jcs_dumps(r1), jcs_dumps(r2))
        self.assertEqual(r1["designFingerprint"], r2["designFingerprint"])
        expected_vectors = sorted(
            [
                {
                    "cohortId": "cohort-root",
                    "poolType": "pooled",
                    "sampleBand": "26-100",
                    "assignments": {
                        k: v for k, v in sorted(answers.items()) if v not in ("unknown", "undecided")
                    },
                }
            ],
            key=jcs_dumps,
        )
        self.assertRegex(r1["designFingerprint"], r"^sha256:[0-9a-f]{64}$")
        self.assertEqual(
            r1["designFingerprint"],
            f"sha256:{sha256_jcs({'activeWaivers': [], 'resolvedScopeVectors': expected_vectors})}",
        )

        with tempfile.TemporaryDirectory() as tmp:
            ans_path = Path(tmp) / "answers.json"
            ans_path.write_text(json.dumps(answers), encoding="utf-8")
            cmd = [
                sys.executable,
                str(INTERROGATION_DIR / "interrogate.py"),
                "--answers",
                str(ans_path),
                "--cohort-users",
                "100",
                "--now",
                "2026-12-24",
            ]
            p1 = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, check=True)
            p2 = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, check=True)
            self.assertEqual(p1.stdout, p2.stdout)
            cli_obj = json.loads(p1.stdout)
            self.assertEqual(cli_obj["designFingerprint"], r1["designFingerprint"])

    def test_k3_unknown_vs_undecided_and_immutable_observed_c11(self) -> None:
        # Strict relational ops & K_3 short-circuiting
        self.assertEqual(eval_k3({"op": "gt", "var": "maxSessionLimit", "val": 25}, {"maxSessionLimit": "unknown"}), "U")
        self.assertEqual(eval_k3({"op": "eq", "var": "cloud", "val": "usgov"}, {"cloud": "undecided"}), "U")
        self.assertEqual(
            eval_k3(
                {
                    "op": "and",
                    "args": [
                        {"op": "eq", "var": "cloud", "val": "usgov"},
                        {"op": "eq", "var": "profileAuth", "val": "aadkerb"},
                    ],
                },
                {"cloud": "commercial", "profileAuth": "unknown"},
            ),
            "F",
        )

        # Preserve unknown vs undecided tags in discoveryBlockers
        res = run_interrogation(
            self.cdata,
            answers={"cloud": "unknown", "identityLane": "undecided"},
            observed_c11={"hostPlacement": "azure"},
            cohort_users=50,
        )
        self.assertEqual(res["status"], "aligned-with-blockers")
        blocker_tags = {b["var"]: b["epistemicState"] for b in res["discoveryBlockers"]}
        self.assertEqual(blocker_tags.get("cloud"), "unknown")
        self.assertEqual(blocker_tags.get("identityLane"), "undecided")

        # observed-c11 facts are immutable (contradicting answers cannot override observed-c11)
        res_obs = run_interrogation(
            self.cdata,
            answers={"hostPlacement": "azure-local", "connectivity": "disconnected"},
            observed_c11={"hostPlacement": "azure"},
            cohort_users=50,
        )
        self.assertEqual(res_obs["satStatus"], "SAT")

    def test_h61_four_mode_sweep_and_gac_oracle_equivalence(self) -> None:
        sweep = run_h61_sweep(self.cdata)
        self.assertGreater(sweep["deductionsTotal"], 0)
        self.assertEqual(sweep["deductionsVerified"], sweep["deductionsTotal"])
        for rate_key in ("0%", "20%", "40%"):
            row = sweep["rates"][rate_key]
            self.assertLess(row["activeInfoGainMedian"], row["flatMedian"])
            self.assertLess(row["activeInfoGainMedian"], row["staticMedian"])


class ConflictDiagnosisAndRepairTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cdata = load_constraints()
        self.hard = [r for r in self.cdata["rules"] if r["class"] in ("infeasible", "ineligible")]
        self.domains = self.cdata["domains"]

    def test_fast_diag_priority_and_no_unknown_coercion_repairs(self) -> None:
        # Conflict: entra-only + ad-ds-ntlm-ldap.
        # Put entra-only in C_prior (least preferred) and ad-ds-ntlm-ldap in C_confirmed (most preferred).
        c_prior = [("identityLane", "entra-only")]
        c_confirmed = [("legacyAuthRequired", "ad-ds-ntlm-ldap")]
        c_ordered = c_prior + c_confirmed
        b_bg = {"cloud": "commercial"}

        mus = quick_xplain(self.hard, self.domains, b_bg, c_ordered)
        self.assertEqual(set(mus), {("identityLane", "entra-only"), ("legacyAuthRequired", "ad-ds-ntlm-ldap")})

        mcs = fast_diag(self.hard, self.domains, b_bg, c_ordered)
        self.assertEqual(mcs, [("identityLane", "entra-only")])

        # Flip priority: legacyAuthRequired in C_prior, identityLane in C_confirmed -> relaxes legacyAuthRequired
        mcs_flipped = fast_diag(self.hard, self.domains, b_bg, c_confirmed + c_prior)
        self.assertEqual(mcs_flipped, [("legacyAuthRequired", "ad-ds-ntlm-ldap")])

        # Verify observed-c11 in b_bg is never relaxed by fast_diag
        mcs_obs = fast_diag(
            self.hard,
            self.domains,
            {"identityLane": "entra-only"},
            [("legacyAuthRequired", "ad-ds-ntlm-ldap")],
        )
        self.assertEqual(mcs_obs, [("legacyAuthRequired", "ad-ds-ntlm-ldap")])

        repairs = propose_replacement_repairs(self.hard, self.domains, b_bg, c_ordered, mcs)
        self.assertEqual(len(repairs), 1)
        verified_vals = repairs[0]["verifiedReplacements"]
        self.assertTrue(len(verified_vals) > 0)
        self.assertNotIn("unknown", verified_vals)
        self.assertNotIn("undecided", verified_vals)
        for cand in verified_vals:
            st, _ = exists_completion(
                self.hard,
                self.domains,
                {"cloud": "commercial", "legacyAuthRequired": "ad-ds-ntlm-ldap", "identityLane": cand},
            )
            self.assertEqual(st, "SAT")

    def test_unknown_mediated_hidden_conflict_detected(self) -> None:
        # externalB2B=true + profileAuth=ad-ds-smb fails Sat() even when identityLane=unknown
        st, _ = exists_completion(
            self.hard,
            self.domains,
            {"externalB2B": True, "profileAuth": "ad-ds-smb", "identityLane": "unknown"},
        )
        self.assertEqual(st, "UNSAT")


class SigmaJointEstateAndCostGuardTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cdata = load_constraints()

    def test_sigma_small_cell_and_scoped_retired_inheritance(self) -> None:
        cohort = {
            "id": "cohort-main",
            "stampId": "stamp-1",
            "storageAccountId": "sa-1",
            "users": 100,
            "assignments": {
                "cloud": "commercial",
                "infraPosture": "near-zero",
                "poolType": "pooled",
            },
        }
        retired = {("cloud", "usgov"), ("infraPosture", "enterprise"), ("poolType", "personal")}
        var_scopes = self.cdata["variableScopes"]

        # 1 <= |U_sub| < 10 hard break -> personal exception pool
        res_small_hard = apply_sigma_bifurcation(
            cohort, 5, "app-multisession-incompat", hard_break=True, retired=retired, variable_scopes=var_scopes
        )
        self.assertTrue(res_small_hard["split"])
        base_s, exc_s = res_small_hard["cohorts"]
        self.assertEqual(base_s["users"], 95)
        self.assertEqual(exc_s["users"], 5)
        self.assertTrue(exc_s["smallCellIsolated"])
        self.assertEqual(exc_s["assignments"]["poolType"], "personal")

        # 1 <= |U_sub| < 10 non-hard -> folds cleanly
        res_small_soft = apply_sigma_bifurcation(
            cohort, 5, "minor-pref", hard_break=False, retired=retired, variable_scopes=var_scopes
        )
        self.assertFalse(res_small_soft["split"])
        self.assertTrue(res_small_soft["folded"])

        # |U_sub| >= 10 -> cohort_base inherits all retired; cohort_exc inherits only est/sub retired
        res_large = apply_sigma_bifurcation(
            cohort, 15, "app-multisession-incompat", hard_break=True, retired=retired, variable_scopes=var_scopes
        )
        base_l, exc_l = res_large["cohorts"]
        self.assertEqual(set(map(tuple, base_l["retired"])), retired)
        self.assertEqual(set(map(tuple, exc_l["retired"])), {("cloud", "usgov"), ("infraPosture", "enterprise")})

    def test_joint_estate_check_catches_shared_stamp_overflow(self) -> None:
        cohorts = [
            {"id": "c1", "stampId": "stamp-shared", "storageAccountId": "sa-1", "users": 1500, "hosts": 250, "poolCount": 2},
            {"id": "c2", "stampId": "stamp-shared", "storageAccountId": "sa-2", "users": 1500, "hosts": 250, "poolCount": 2},
        ]
        res = run_joint_estate_check(cohorts, self.cdata["aggregateRules"])
        self.assertTrue(res["individuallyPass"])
        self.assertFalse(res["jointPass"])
        violated_ids = {v["ruleId"] for v in res["jointViolations"]}
        self.assertIn("stamp-host-ceiling", violated_ids)

    def test_h64_cost_guard_floors_and_freshness(self) -> None:
        # Default non-AHUB basis now prices off live-verified centralus windowsPaygHourly rates.
        snap_default = _load_default_rate_snapshot()
        self.assertEqual(snap_default["vmRateMeterName"], "windowsPaygHourly")
        self.assertEqual(snap_default["d8adsV5HourlyUsd"], 0.834)
        self.assertEqual(snap_default["d4adsV5ProxyHourlyUsd"], 0.417)
        res_win_payg = evaluate_cost_guard(200, 2, snap_default, now_date="2026-12-24", split_kind="pooled-to-pooled")
        self.assertEqual(res_win_payg["status"], "priced")

        # Regions omitting windowsPaygHourly still fail closed to unknown (never AHUB fallback).
        from scripts.sizing_cost_engine.pricing import (
            extract_interrogation_rate_snapshot,
            verify_and_load_catalog,
        )

        repo_cat = verify_and_load_catalog(
            REPO_ROOT / "data" / "pricing" / "retail-catalog.snapshot.json",
            REPO_ROOT / "data" / "pricing" / "retail-catalog.lock.json",
            strict_stale=False,
        )
        snap_missing_win = extract_interrogation_rate_snapshot(repo_cat, region_key="commercial:eastus")
        self.assertIsNone(snap_missing_win["d8adsV5HourlyUsd"])
        res_no_win = evaluate_cost_guard(200, 2, snap_missing_win, now_date="2026-12-24", split_kind="pooled-to-pooled")
        self.assertEqual(res_no_win["status"], "unknown")

        snap = _load_default_rate_snapshot(ahub_eligible_attested=True)
        self.assertEqual(snap["vmRateMeterName"], "ahbHourly")

        # Pooled-to-pooled off 200 users: u_sub=2 hits 100 GiB floor (75 < 100 -> deltaStorMo > 0)
        res_u2 = evaluate_cost_guard(200, 2, snap, now_date="2026-12-24", split_kind="pooled-to-pooled")
        self.assertEqual(res_u2["status"], "priced")
        self.assertGreater(res_u2["deltaCompMo"], 0.0)
        self.assertGreater(res_u2["deltaStorMo"], 0.0)
        self.assertTrue(res_u2["fixedFloorPenaltyDisclosed"])

        # u_sub=10 -> 10*30*1.25 = 375 GiB > 100 GiB floor -> deltaStorMo == 0.0, pure compute-floor delta
        res_u10 = evaluate_cost_guard(200, 10, snap, now_date="2026-12-24", split_kind="pooled-to-pooled")
        self.assertEqual(res_u10["status"], "priced")
        self.assertGreater(res_u10["deltaCompMo"], 0.0)
        self.assertEqual(res_u10["deltaStorMo"], 0.0)

        # Pooled-to-personal saves vs all-personal fallback
        res_p2p = evaluate_cost_guard(200, 15, snap, now_date="2026-12-24", split_kind="pooled-to-personal")
        self.assertEqual(res_p2p["status"], "priced")
        self.assertGreater(res_p2p["savingsVsAllPersonalPct"], 30.0)

        # Missing rate -> unknown
        missing_snap = dict(snap)
        missing_snap["d8adsV5HourlyUsd"] = None
        res_missing = evaluate_cost_guard(200, 15, missing_snap, now_date="2026-12-24")
        self.assertEqual(res_missing["status"], "unknown")

        # Stale rate (> 30 days) -> unknown
        res_stale = evaluate_cost_guard(200, 15, snap, now_date="2027-02-01")
        self.assertEqual(res_stale["status"], "unknown")
        self.assertIn("stale-retail-rate-snapshot", res_stale["reason"])

        h64 = run_h64_sweep(self.cdata, now_date="2026-12-24")
        self.assertEqual(len(h64["sweep4a"]), 42)
        self.assertEqual(len(h64["sweep4b"]), 7)
        self.assertTrue(all(r["status"] == "priced" for r in h64["sweep4a"]))
        self.assertTrue(all(r["status"] == "priced" for r in h64["sweep4b"]))

        h64_stale = run_h64_sweep(self.cdata, now_date="2027-02-01")
        self.assertTrue(all(r["status"] == "unknown" for r in h64_stale["sweep4a"]))
        self.assertTrue(all(r["status"] == "unknown" for r in h64_stale["sweep4b"]))

    def test_retired_constraints_rate_table_and_catalog_shadow_diff_parity(self) -> None:
        # constraints.yaml must not duplicate retailRateSnapshot and legacy T7 snapshot is retired (ADR 0074)
        self.assertNotIn("retailRateSnapshot", self.cdata)
        self.assertFalse(
            (REPO_ROOT / "scripts" / "finops" / "t7_pricing_snapshot_centralus.json").exists()
        )
        legacy_centralus_snapshot = {
            "snapshotId": "centralus-2026-12-22",
            "snapshotDate": "2026-12-22",
            "region": "centralus",
            "currency": "USD",
            "d8adsV5HourlyUsd": 0.466,
            "d4adsV5ProxyHourlyUsd": 0.233,
            "p10OsDiskMonthlyUsd": 19.71,
            "premiumFilesV1PerGibMonthlyUsd": 0.181,
            "activeHoursPerMonth": 220,
            "pooledSessionsPerHost": 32,
            "pooledMinHosts": 2,
            "pooledHeadroomRatio": 0.10,
            "profileBaseGibPerUser": 30.0,
            "profilePackingFactor": 1.25,
            "filesV1MinGib": 100.0,
            "freshnessDays": 30,
            "missingOrStaleRatePolicy": "return-unknown",
        }
        loaded = _load_default_rate_snapshot(ahub_eligible_attested=True)
        for k, expected in legacy_centralus_snapshot.items():
            self.assertEqual(loaded.get(k), expected, f"Mismatch on key {k}")

        for split_kind in ("pooled-to-personal", "pooled-to-pooled"):
            for total_users, exc_users in ((200, 2), (200, 15), (500, 50)):
                old_res = evaluate_cost_guard(
                    total_users, exc_users, legacy_centralus_snapshot, now_date="2026-12-24", split_kind=split_kind
                )
                new_res = evaluate_cost_guard(
                    total_users, exc_users, loaded, now_date="2026-12-24", split_kind=split_kind
                )
                self.assertEqual(new_res, old_res, f"Shadow-diff mismatch for {split_kind} ({total_users}, {exc_users})")

    def test_tampered_pricing_catalog_fails_closed(self) -> None:
        orig_cat = REPO_ROOT / "data" / "pricing" / "retail-catalog.snapshot.json"
        orig_lock = REPO_ROOT / "data" / "pricing" / "retail-catalog.lock.json"
        with tempfile.TemporaryDirectory() as tmp:
            bad_cat = Path(tmp) / "retail-catalog.snapshot.json"
            bad_lock = Path(tmp) / "retail-catalog.lock.json"
            bad_cat.write_bytes(orig_cat.read_bytes() + b" ")
            bad_lock.write_bytes(orig_lock.read_bytes())
            with self.assertRaises(CatalogIntegrityError):
                _load_default_rate_snapshot(catalog_path=bad_cat, lock_path=bad_lock)

    def test_load_constraints_rejects_arity_mismatch(self) -> None:
        bad = copy.deepcopy(self.cdata)
        bad["rules"][0]["arity"] = 99
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad-arity.yaml"
            p.write_text(json.dumps(bad), encoding="utf-8")
            with self.assertRaises(ConstraintSchemaError):
                load_constraints(p)

    def test_aggregate_rules_provisioned_v2_and_metadata_caching_ceilings(self) -> None:
        agg = self.cdata["aggregateRules"]
        base_ssd = {
            "id": "c-ssd",
            "stampId": "stamp-1",
            "storageAccountId": "sa-ssd",
            "users": 100,
            "hosts": 4,
            "poolCount": 1,
            "assignments": {"mediaTier": "ssd"},
        }
        # SSD data IOPS: 102400 pass / 102401 fail
        self.assertTrue(run_joint_estate_check([{**base_ssd, "storageAccountDataIops": 102400}], agg)["jointPass"])
        self.assertFalse(run_joint_estate_check([{**base_ssd, "storageAccountDataIops": 102401}], agg)["jointPass"])
        # SSD throughput: 10340 pass / 10341 fail
        self.assertTrue(run_joint_estate_check([{**base_ssd, "storageAccountThroughputMiBps": 10340}], agg)["jointPass"])
        self.assertFalse(run_joint_estate_check([{**base_ssd, "storageAccountThroughputMiBps": 10341}], agg)["jointPass"])
        # SSD metadata IOPS: default uncached (12000) vs cached (35000)
        self.assertTrue(run_joint_estate_check([{**base_ssd, "storageAccountMetadataIops": 12000}], agg)["jointPass"])
        self.assertFalse(run_joint_estate_check([{**base_ssd, "storageAccountMetadataIops": 12001}], agg)["jointPass"])
        cached_ssd = {**base_ssd, "metadataCachingEnabled": True}
        self.assertTrue(run_joint_estate_check([{**cached_ssd, "storageAccountMetadataIops": 35000}], agg)["jointPass"])
        self.assertFalse(run_joint_estate_check([{**cached_ssd, "storageAccountMetadataIops": 35001}], agg)["jointPass"])

        base_hdd = {
            "id": "c-hdd",
            "stampId": "stamp-1",
            "storageAccountId": "sa-hdd",
            "users": 100,
            "hosts": 4,
            "poolCount": 1,
            "assignments": {"mediaTier": "hdd"},
        }
        # HDD IOPS: 50000 pass / 50001 fail; HDD throughput: 5120 pass / 5121 fail
        self.assertTrue(run_joint_estate_check([{**base_hdd, "storageAccountDataIops": 50000}], agg)["jointPass"])
        self.assertFalse(run_joint_estate_check([{**base_hdd, "storageAccountDataIops": 50001}], agg)["jointPass"])
        self.assertTrue(run_joint_estate_check([{**base_hdd, "storageAccountThroughputMiBps": 5120}], agg)["jointPass"])
        self.assertFalse(run_joint_estate_check([{**base_hdd, "storageAccountThroughputMiBps": 5121}], agg)["jointPass"])

    def test_multi_variable_mcs_joint_tuple_repair_and_unknown_budget_propagation(self) -> None:
        # Synthetic 2-var hard rule: forbid (x=a, y=a) and (x=b, y=b) -> only (b, c)/(c, b)/(c, c) jointly valid
        toy_domains = {"x": ["a", "b", "c"], "y": ["a", "b", "c"]}
        toy_rules = [
            {
                "id": "no-both-a",
                "when": {
                    "op": "and",
                    "args": [
                        {"op": "eq", "var": "x", "val": "a"},
                        {"op": "eq", "var": "y", "val": "a"},
                    ],
                },
            },
            {
                "id": "no-both-b",
                "when": {
                    "op": "and",
                    "args": [
                        {"op": "eq", "var": "x", "val": "b"},
                        {"op": "eq", "var": "y", "val": "b"},
                    ],
                },
            },
        ]
        repairs = propose_replacement_repairs(
            toy_rules,
            toy_domains,
            {},
            [("x", "a"), ("y", "a")],
            [("x", "a"), ("y", "a")],
        )
        self.assertEqual(len(repairs), 2)
        joint = repairs[0]["jointVerifiedTuples"]
        self.assertIn({"x": "b", "y": "c"}, joint)
        self.assertIn({"x": "c", "y": "b"}, joint)
        self.assertIn({"x": "c", "y": "c"}, joint)
        self.assertNotIn({"x": "b", "y": "b"}, joint)
        self.assertFalse(repairs[0]["jointSearchBounded"])

        # Tight node_budget=1 propagates SatBudgetExceededError on diagnosis and incomplete in run_interrogation
        hard_rules = [r for r in self.cdata["rules"] if r["class"] in ("infeasible", "ineligible")]
        with self.assertRaises(SatBudgetExceededError):
            propose_replacement_repairs(
                hard_rules,
                self.cdata["domains"],
                {},
                [("identityLane", "entra-only"), ("legacyAuthRequired", "ad-ds-ntlm-ldap")],
                [("identityLane", "entra-only")],
                node_budget=1,
            )

        res_inc = run_interrogation(
            self.cdata,
            answers={"identityLane": "entra-only", "legacyAuthRequired": "ad-ds-ntlm-ldap"},
            now_date="2026-12-24",
            node_budget=1,
        )
        self.assertEqual(res_inc["satStatus"], "UNKNOWN")
        self.assertEqual(res_inc["status"], "incomplete")

    def test_run_interrogation_joint_check_status_and_soft_tension_escalation(self) -> None:
        base_answers = {
            "cloud": "commercial",
            "isolationClass": "standard",
            "hostPlacement": "azure",
            "identityLane": "entra-only",
            "legacyAuthRequired": "entra-kerberos-only",
            "licenseSku": "m365-e3",
            "licenseTier": "floor",
            "infraPosture": "near-zero",
            "availabilityClass": "best-effort",
            "regulatedData": False,
            "endpointPosture": "managed",
            "appMultiSessionCompat": "compatible",
            "poolType": "pooled",
            "hostAgent": "none",
            "gpuVendor": "none",
            "profileAuth": "aadkerb",
            "bcdrModel": "cloud-cache",
            "mediaTier": "ssd",
            "externalB2B": False,
        }
        # Hard joint storage violation escalates status to "blocked" even when SAT + blockers exist
        partial_answers = dict(base_answers)
        partial_answers.pop("regulatedData")
        res_blocked = run_interrogation(
            self.cdata,
            answers=partial_answers,
            cohort_users=100,
            now_date="2026-12-24",
            cohort_metrics={"storageAccountDataIops": 102401},
        )
        self.assertEqual(res_blocked["satStatus"], "SAT")
        self.assertEqual(res_blocked["status"], "blocked")
        self.assertFalse(res_blocked["jointEstateCheck"]["jointPass"])

        # Soft scale ceiling violation surfaces in activeTensions[]
        res_soft = run_interrogation(
            self.cdata,
            answers=base_answers,
            cohort_users=100,
            now_date="2026-12-24",
            cohort_metrics={"hosts": 450, "poolCount": 4},
        )
        tension_ids = {t["ruleId"] for t in res_soft["activeTensions"]}
        self.assertIn("stamp-host-ceiling", tension_ids)

        # Hard storage-account violation survives subset_splits without double-counting
        res_split_blocked = run_interrogation(
            self.cdata,
            answers=base_answers,
            cohort_users=100,
            now_date="2026-12-24",
            cohort_metrics={"storageAccountDataIops": 102401},
            subset_splits=[{"subsetUsers": 20, "predicateId": "app-multisession-incompat"}],
        )
        self.assertEqual(res_split_blocked["status"], "blocked")
        self.assertFalse(res_split_blocked["jointEstateCheck"]["jointPass"])
        # Within-limit total must stay passing (no double-counting across base + exc)
        res_split_ok = run_interrogation(
            self.cdata,
            answers=base_answers,
            cohort_users=100,
            now_date="2026-12-24",
            cohort_metrics={"storageAccountDataIops": 80000},
            subset_splits=[{"subsetUsers": 20, "predicateId": "app-multisession-incompat"}],
        )
        self.assertTrue(res_split_ok["jointEstateCheck"]["jointPass"])
        self.assertNotEqual(res_split_ok["status"], "blocked")

        # T4 philosophy coherenceStatus == UNKNOWN propagates to bundle satStatus/status
        res_t4_budget = run_interrogation(
            self.cdata,
            philosophy_profile=FIXTURES_DIR / "t4-incoherent-profile.json",
            cohort_users=100,
            now_date="2026-12-24",
            node_budget=1,
        )
        self.assertEqual(res_t4_budget["philosophyProfile"]["coherenceStatus"], "UNKNOWN")
        self.assertEqual(res_t4_budget["satStatus"], "UNKNOWN")
        self.assertEqual(res_t4_budget["status"], "incomplete")

    def test_sigma_rejects_duplicate_predicate_id_on_lineage(self) -> None:
        cohort = {
            "id": "cohort-root",
            "stampId": "stamp-1",
            "storageAccountId": "sa-1",
            "users": 100,
            "assignments": {"poolType": "pooled"},
        }
        first = apply_sigma_bifurcation(cohort, 20, "app-multisession-incompat", hard_break=True)
        with self.assertRaises(ValueError):
            apply_sigma_bifurcation(first["cohorts"][0], 10, "app-multisession-incompat", hard_break=True)
        # Sibling split on distinct predicate succeeds
        second = apply_sigma_bifurcation(first["cohorts"][0], 10, "gpu-profile-isolation", hard_break=True)
        self.assertTrue(second["split"])

        with self.assertRaises(ValueError):
            run_interrogation(
                self.cdata,
                cohort_users=100,
                now_date="2026-12-24",
                subset_splits=[
                    {"cohortId": "cohort-root", "subsetUsers": 20, "predicateId": "app-multisession-incompat"},
                    {"cohortId": "cohort-root-base", "subsetUsers": 10, "predicateId": "app-multisession-incompat"},
                ],
            )

    def test_cost_guard_freshness_default_now_and_ahub_flag_parity(self) -> None:
        old_snap = _load_default_rate_snapshot(ahub_eligible_attested=True)
        old_snap["snapshotDate"] = "2025-01-01"
        res_old = evaluate_cost_guard(200, 15, old_snap, now_date=None, split_kind="pooled-to-personal")
        self.assertEqual(res_old["status"], "unknown")
        self.assertIn("stale-retail-rate-snapshot", res_old["reason"])

        res_api_payg = run_interrogation(
            self.cdata,
            cohort_users=200,
            now_date="2026-12-24",
            subset_splits=[{"subsetUsers": 15, "splitKind": "pooled-to-pooled"}],
        )
        res_api_ahub = run_interrogation(
            self.cdata,
            cohort_users=200,
            now_date="2026-12-24",
            subset_splits=[{"subsetUsers": 15, "splitKind": "pooled-to-pooled"}],
            ahub_eligible_attested=True,
        )
        self.assertGreater(
            res_api_payg["costGuards"][0]["deltaCompMo"],
            res_api_ahub["costGuards"][0]["deltaCompMo"],
        )

        with tempfile.TemporaryDirectory() as tmp:
            splits_path = Path(tmp) / "splits.json"
            splits_path.write_text(
                json.dumps([{"subsetUsers": 15, "splitKind": "pooled-to-pooled"}]),
                encoding="utf-8",
            )
            proc = subprocess.run(
                [
                    sys.executable,
                    str(INTERROGATION_DIR / "interrogate.py"),
                    "--cohort-users",
                    "200",
                    "--subset-splits",
                    str(splits_path),
                    "--now",
                    "2026-12-24",
                    "--ahub-eligible-attested",
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=True,
            )
            cli_ahub = json.loads(proc.stdout)
            self.assertEqual(cli_ahub["costGuards"][0]["deltaCompMo"], res_api_ahub["costGuards"][0]["deltaCompMo"])

    def test_conditional_cost_guard_tensions_emitted(self) -> None:
        # Pooled-to-pooled fixedFloorPenaltyDisclosed=True -> pooled-split-floor-penalty
        res_pen = run_interrogation(
            self.cdata,
            cohort_users=200,
            now_date="2026-12-24",
            subset_splits=[{"subsetUsers": 15, "splitKind": "pooled-to-pooled"}],
        )
        self.assertTrue(res_pen["costGuards"][0]["fixedFloorPenaltyDisclosed"])
        self.assertIn("pooled-split-floor-penalty", {t["ruleId"] for t in res_pen["activeTensions"]})

        # Stale rate -> unknown -> both conditional tensions fire
        res_stale_p2p = run_interrogation(
            self.cdata,
            cohort_users=200,
            now_date="2027-02-01",
            subset_splits=[{"subsetUsers": 15, "splitKind": "pooled-to-pooled"}],
        )
        self.assertEqual(res_stale_p2p["costGuards"][0]["status"], "unknown")
        self.assertIn("pooled-split-floor-penalty", {t["ruleId"] for t in res_stale_p2p["activeTensions"]})

        res_stale_pers = run_interrogation(
            self.cdata,
            cohort_users=200,
            now_date="2027-02-01",
            subset_splits=[{"subsetUsers": 15, "splitKind": "pooled-to-personal"}],
        )
        self.assertEqual(res_stale_pers["costGuards"][0]["status"], "unknown")
        self.assertIn("pooled-to-personal-cost-jump", {t["ruleId"] for t in res_stale_pers["activeTensions"]})

    def test_provisioned_v2_ssd_hdd_three_dimension_billing_and_unavailable_region(self) -> None:
        snap = _load_default_rate_snapshot(ahub_eligible_attested=True)
        res_v1_u10 = evaluate_cost_guard(200, 10, snap, now_date="2026-12-24", split_kind="pooled-to-pooled", storage_tier="v1")
        res_ssd_u10 = evaluate_cost_guard(200, 10, snap, now_date="2026-12-24", split_kind="pooled-to-pooled", storage_tier="v2-ssd")
        res_hdd_u10 = evaluate_cost_guard(200, 10, snap, now_date="2026-12-24", split_kind="pooled-to-pooled", storage_tier="v2-hdd")
        self.assertEqual(res_v1_u10["deltaStorMo"], 0.0)
        self.assertEqual(res_ssd_u10["status"], "priced")
        self.assertEqual(res_ssd_u10["storageTier"], "v2-ssd")
        self.assertEqual(res_hdd_u10["status"], "priced")
        self.assertEqual(res_hdd_u10["storageTier"], "v2-hdd")
        # HDD floor at u_sub=10 hits 60 MiB/s floor (10 * 0.5 = 5 < 60), yielding > 0 storage delta
        self.assertGreater(res_hdd_u10["deltaStorMo"], 0.0)

        from scripts.sizing_cost_engine.pricing import (
            extract_interrogation_rate_snapshot,
            verify_and_load_catalog,
        )

        repo_cat = verify_and_load_catalog(
            REPO_ROOT / "data" / "pricing" / "retail-catalog.snapshot.json",
            REPO_ROOT / "data" / "pricing" / "retail-catalog.lock.json",
            strict_stale=False,
        )
        snap_eastus2 = extract_interrogation_rate_snapshot(
            repo_cat, region_key="commercial:eastus2", ahub_eligible_attested=True
        )
        res_unavail = evaluate_cost_guard(
            200, 10, snap_eastus2, now_date="2026-12-24", split_kind="pooled-to-pooled", storage_tier="v2-hdd"
        )
        self.assertEqual(res_unavail["status"], "unknown")
        self.assertIn("missing-retail-rate", res_unavail["reason"])

    def test_complementary_small_cell_suppression_in_bundle_and_intake(self) -> None:
        # 95 + 5 split leaves 1 small cell + 1 visible cell -> complementary suppression withholds both
        res = run_interrogation(
            self.cdata,
            cohort_users=100,
            now_date="2026-12-24",
            subset_splits=[{"subsetUsers": 5, "predicateId": "app-multisession-incompat"}],
        )
        self.assertTrue(res["hasSuppressedSmallCohorts"])
        self.assertEqual(res["cohorts"], [])
        self.assertEqual(
            res["costGuards"],
            [{"status": "priced", "splitKind": "pooled-to-personal", "redactedBelowCellThreshold": True}],
        )
        self.assertEqual(
            res["designFingerprint"],
            f"sha256:{sha256_jcs({'activeWaivers': [], 'resolvedScopeVectors': []})}",
        )

        # Redacted pooled-to-pooled 95+5 split preserves non-positive outcome via activeTensions
        res_p2p_small = run_interrogation(
            self.cdata,
            cohort_users=100,
            now_date="2026-12-24",
            subset_splits=[{"subsetUsers": 5, "predicateId": "app-multisession-incompat", "splitKind": "pooled-to-pooled"}],
        )
        intake_p2p_small = build_intake_from_bundle(
            res_p2p_small,
            estate="est-0a1b2c3d",
            answered_on="2026-12-24",
            constraints_data=self.cdata,
        )
        self.assertEqual(intake_p2p_small["interrogation"]["costGuardOutcome"], "non-positive")

        # Direct helper check: 1 small + 2 visible removes smallest visible (leaving 1) -> withhold all
        vis, has_sup = suppress_small_cohorts(
            [{"id": "c-big", "users": 100}, {"id": "c-mid", "users": 20}, {"id": "c-small", "users": 5}]
        )
        self.assertTrue(has_sup)
        self.assertEqual(vis, [])

        # External bundle with [visible_95, stub_5] suppresses sampleBand and clears hidden-scope waivers
        fake_bundle = {
            "schema": "avd-interrogation-bundle/v2",
            "status": "aligned",
            "hasSuppressedSmallCohorts": True,
            "cohorts": [
                {"cohortId": "hp-aaaaaaaa", "stampId": "sub-bbbbbbbb", "sampleBand": "26-100"},
                {"cohortId": "hp-cccccccc", "stampId": "sub-dddddddd", "smallCellIsolated": True, "suppressedBelowCellThreshold": True},
            ],
            "designFingerprint": "sha256:" + "0" * 64,
        }
        w_active = {
            "checkId": "check-one",
            "scopeId": "hp-aaaaaaaa",
            "reasonCode": "accepted-risk",
            "expiryDays": 90,
            "approverRole": "security-architect",
            "approvedOn": "2026-12-01",
            "evidenceHash": "sha256:" + "a" * 64,
        }
        intake = build_intake_from_bundle(
            fake_bundle,
            estate="est-11112222",
            answered_on="2026-12-24",
            waivers=[w_active],
            constraints_data=self.cdata,
        )
        self.assertTrue(intake["hasSuppressedSmallCohorts"])
        self.assertNotIn("sampleBand", intake)
        self.assertNotIn("waivers", intake)

    def test_fail_closed_waiver_expiry_and_redaction(self) -> None:
        ev_hash = "sha256:" + "b" * 64
        active_w = {
            "checkId": "chk-alpha",
            "scopeId": "est-0a1b2c3d",
            "reasonCode": "accepted-risk",
            "expiryDays": 30,
            "approverRole": "security-architect",
            "approvedOn": "2026-12-01",
            "evidenceHash": ev_hash,
        }
        expired_w = {**active_w, "checkId": "chk-expired", "approvedOn": "2026-10-01"}
        future_w = {**active_w, "checkId": "chk-future", "approvedOn": "2027-01-15"}
        missing_role_w = {k: v for k, v in active_w.items() if k != "approverRole"}
        unsigned_exp_w = {**active_w, "expired": False}

        self.assertEqual(evaluate_waiver_status(active_w, "2026-12-24"), (True, "active"))
        self.assertEqual(evaluate_waiver_status(expired_w, "2026-12-24"), (False, "expired"))
        self.assertEqual(evaluate_waiver_status(future_w, "2026-12-24"), (False, "future-approved-on"))
        self.assertFalse(evaluate_waiver_status(missing_role_w, "2026-12-24")[0])
        self.assertEqual(evaluate_waiver_status(unsigned_exp_w, "2026-12-24"), (False, "unsigned-expired-field-forbidden"))
        missing_check_id = {k: v for k, v in active_w.items() if k != "checkId"}
        missing_reason_code = {k: v for k, v in active_w.items() if k != "reasonCode"}
        self.assertEqual(evaluate_waiver_status(missing_check_id, "2026-12-24"), (False, "missing-or-invalid-check-id"))
        self.assertEqual(evaluate_waiver_status(missing_reason_code, "2026-12-24"), (False, "missing-or-invalid-reason-code"))

        r_no_w = run_interrogation(self.cdata, cohort_users=50, now_date="2026-12-24")
        r_with_w = run_interrogation(self.cdata, cohort_users=50, now_date="2026-12-24", waivers=[active_w, expired_w])
        self.assertNotEqual(r_no_w["designFingerprint"], r_with_w["designFingerprint"])
        r_exp_only = run_interrogation(
            self.cdata,
            cohort_users=50,
            now_date="2026-12-24",
            waivers=[expired_w, future_w, missing_role_w, missing_check_id, missing_reason_code],
        )
        self.assertEqual(r_no_w["designFingerprint"], r_exp_only["designFingerprint"])

        intake = build_intake_from_bundle(
            r_with_w,
            estate="est-0a1b2c3d",
            answered_on="2026-12-24",
            waivers=[active_w, expired_w, future_w],
            constraints_data=self.cdata,
        )
        self.assertEqual(len(intake["waivers"]), 1)
        self.assertEqual(intake["waivers"][0]["checkId"], "chk-alpha")
        self.assertNotIn("approverRole", intake["waivers"][0])
        self.assertNotIn("approvedOn", intake["waivers"][0])

        with self.assertRaises(ValueError):
            build_intake_from_bundle(
                r_no_w,
                estate="est-0a1b2c3d",
                answered_on="2026-12-24",
                waivers=[unsigned_exp_w],
                constraints_data=self.cdata,
            )


class T4PhilosophyProfileIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cdata = load_constraints()

    def test_t4_fixtures_all_six_stances_extensions_and_coherence(self) -> None:
        coherent_cases = [
            ("t4-near-zero-profile.yaml", {"infraPosture": "near-zero", "poolType": "pooled", "identityLane": "entra-only"}),
            ("t4-enterprise-overlay-profile.json", {"infraPosture": "enterprise", "poolType": "pooled", "identityLane": "hybrid-ad"}),
            ("t4-sovereign-profile.json", {"infraPosture": "enterprise", "isolationClass": "sovereign-usgov", "licenseTier": "e5"}),
            ("t4-automated-enterprise-profile.json", {"infraPosture": "enterprise", "poolType": "pooled", "licenseTier": "e5"}),
        ]
        for fname, expected_priors in coherent_cases:
            with self.subTest(fixture=fname):
                loaded = load_philosophy_profile(FIXTURES_DIR / fname, self.cdata)
                self.assertEqual(loaded["coherenceStatus"], "SAT")
                for k, v in expected_priors.items():
                    self.assertEqual(loaded["mappedPriors"].get(k), v)
                bundle = run_interrogation(self.cdata, philosophy_profile=FIXTURES_DIR / fname, cohort_users=100)
                self.assertIn(bundle["status"], ("aligned", "aligned-with-blockers"))
                self.assertEqual(bundle["philosophyProfile"]["extensions"], loaded["extensions"])

        # Incoherent profile (consumption-first + active-active -> UNSAT)
        incoherent = load_philosophy_profile(FIXTURES_DIR / "t4-incoherent-profile.json", self.cdata)
        self.assertEqual(incoherent["coherenceStatus"], "UNSAT")
        self.assertTrue(len(incoherent["mus"]) > 0)
        self.assertTrue(len(incoherent["mcs"]) > 0)


class C19ToDeployConfigCompilerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.contract = _load_json(DEPLOY_CONTRACT_PATH)

    def _compile(self, c19: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
        defaults: dict[str, Any] = {
            "tenant_id": SYNTHETIC_TENANT,
            "target_subscription_id": SYNTHETIC_SUB,
            "approved_subscriptions": [SYNTHETIC_SUB],
            "lab_run_id": "lab-20261224-01",
            "identifier": "avdlab",
            "vm_prefix": "avdvm",
            "deadline_utc": SYNTHETIC_DEADLINE,
            "is_lab": True,
        }
        defaults.update(kwargs)
        return compile_deploy_config(c19, **defaults)

    def test_compile_poc_standard_itar_automated_and_nva_paths(self) -> None:
        poc_c19 = _load_json(FIXTURES_DIR / "c19-poc-v1.json")
        poc_cfg1 = self._compile(poc_c19, philosophy=FIXTURES_DIR / "t4-near-zero-profile.yaml")
        poc_cfg2 = self._compile(poc_c19, philosophy=FIXTURES_DIR / "t4-near-zero-profile.yaml")
        self.assertEqual(json.dumps(poc_cfg1, sort_keys=True), json.dumps(poc_cfg2, sort_keys=True))
        _assert_matches_deploy_schema(self, poc_cfg1)
        self.assertEqual(poc_cfg1["federalAvdRef"], self.contract["pinnedSha40"])
        self.assertEqual(poc_cfg1["path"], "poc")
        self.assertEqual(poc_cfg1["identitySolution"], "EntraKerberos-CloudOnly")
        self.assertIs(poc_cfg1["deployNetworking"], False)
        self.assertEqual(poc_cfg1["virtualMachineSize"], "Standard_D2as_v6")

        std_itar = _load_json(FIXTURES_DIR / "c19-standard-itar-v2.json")
        std_cfg = self._compile(
            std_itar,
            existing_vnet_id=SYNTHETIC_VNET,
            existing_subnet_id=SYNTHETIC_SUBNET,
            vm_prefix="avdstd12345678",  # exactly 14 chars
        )
        _assert_matches_deploy_schema(self, std_cfg)
        self.assertEqual(std_cfg["path"], "standard")
        self.assertEqual(std_cfg["location"], "eastus2")
        self.assertEqual(std_cfg["keyManagementDisks"], "CustomerManagedHSM")
        self.assertEqual(std_cfg["fslogixKeyManagementStorage"], "CustomerManagedHSM")
        self.assertEqual(std_cfg["storageBackend"], "anf")
        self.assertIs(std_cfg["deployNetworking"], False)
        self.assertEqual(std_cfg["existingSubnetResourceId"], SYNTHETIC_SUBNET)

        auto_c19 = _load_json(FIXTURES_DIR / "c19-automated-v2.json")
        auto_cfg = self._compile(
            auto_c19,
            philosophy=FIXTURES_DIR / "t4-automated-enterprise-profile.json",
            vm_prefix="avdauto123",  # exactly 10 chars
            default_routing="nva",
            nva_ip_address="10.10.0.4",
            is_lab=False,
        )
        _assert_matches_deploy_schema(self, auto_cfg)
        self.assertEqual(auto_cfg["path"], "automated")
        self.assertEqual(auto_cfg["keyManagementDisks"], "CustomerManagedHSM")
        self.assertEqual(auto_cfg["failedSessionHostCleanupPolicy"], "KeepOne")
        self.assertEqual(auto_cfg["defaultRouting"], "nva")
        self.assertEqual(auto_cfg["nvaIpAddress"], "10.10.0.4")
        self.assertEqual(auto_cfg["hsmRetentionDays"], 90)
        self.assertIs(auto_cfg["keyVaultEnablePurgeProtection"], True)
        self.assertIs(auto_cfg["externalAttachEligible"], False)

        # Automated lab (is_lab=True, non-ITAR) defaults to CustomerManaged ($0 HSM overrun)
        auto_lab_cfg = self._compile(
            auto_c19,
            philosophy=FIXTURES_DIR / "t4-automated-enterprise-profile.json",
            vm_prefix="avdauto123",
            is_lab=True,
        )
        _assert_matches_deploy_schema(self, auto_lab_cfg)
        self.assertEqual(auto_lab_cfg["path"], "automated")
        self.assertEqual(auto_lab_cfg["keyManagementDisks"], "CustomerManaged")
        self.assertEqual(auto_lab_cfg["fslogixKeyManagementStorage"], "PlatformManaged")
        self.assertNotIn("hsmRetentionDays", auto_lab_cfg)

        # Automated + sessionHostVmApplications + standard CustomerManaged override
        vm_apps = [
            {
                "packageReferenceId": (
                    f"/subscriptions/{SYNTHETIC_SUB}/resourceGroups/rg-gal/providers/Microsoft.Compute"
                    "/galleries/gal1/applications/app1/versions/1.2.3"
                ),
                "order": 1,
                "treatFailureAsDeploymentFailure": True,
            }
        ]
        auto_vmapp_cfg = self._compile(
            auto_c19,
            philosophy=FIXTURES_DIR / "t4-automated-enterprise-profile.json",
            vm_prefix="avdauto123",
            is_lab=True,
            session_host_vm_applications=vm_apps,
        )
        _assert_matches_deploy_schema(self, auto_vmapp_cfg)
        self.assertEqual(auto_vmapp_cfg["sessionHostVmApplications"], vm_apps)

        std_cm_cfg = self._compile(
            poc_c19,
            path_override="standard",
            key_management_disks="CustomerManaged",
            is_lab=True,
        )
        _assert_matches_deploy_schema(self, std_cm_cfg)
        self.assertEqual(std_cm_cfg["keyManagementDisks"], "CustomerManaged")

        # Reject PlatformManaged on automated, CustomerManaged on poc, and invalid sessionHostVmApplications
        with self.assertRaises(CompileConfigError):
            self._compile(auto_c19, path_override="automated", key_management_disks="PlatformManaged")
        with self.assertRaises(CompileConfigError):
            self._compile(poc_c19, key_management_disks="CustomerManaged")
        with self.assertRaises(CompileConfigError):
            self._compile(poc_c19, session_host_vm_applications=vm_apps)
        with self.assertRaises(CompileConfigError):
            self._compile(
                auto_c19,
                path_override="automated",
                session_host_vm_applications=[
                    {
                        "packageReferenceId": (
                            f"/subscriptions/{SYNTHETIC_SUB}/resourceGroups/rg-gal/providers/Microsoft.Compute"
                            "/galleries/gal1/applications/app1/versions/latest"
                        ),
                        "order": 1,
                        "treatFailureAsDeploymentFailure": True,
                    }
                ],
            )

    def test_compiler_cli_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "compiled.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(INTERROGATION_DIR / "compile_deploy_config.py"),
                    "--c19",
                    str(FIXTURES_DIR / "c19-poc-v1.json"),
                    "--philosophy",
                    str(FIXTURES_DIR / "t4-near-zero-profile.yaml"),
                    "--tenant-id",
                    SYNTHETIC_TENANT,
                    "--subscription-id",
                    SYNTHETIC_SUB,
                    "--approved-subscriptions",
                    SYNTHETIC_SUB,
                    "--lab-run-id",
                    "lab-20261224-cli",
                    "--identifier",
                    "avdcli",
                    "--vm-prefix",
                    "avdcli",
                    "--deadline-utc",
                    SYNTHETIC_DEADLINE,
                    "--out",
                    str(out_path),
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(proc.returncode, 0)
            emitted = _load_json(out_path)
            _assert_matches_deploy_schema(self, emitted)
            self.assertEqual(emitted["path"], "poc")

    def test_fail_closed_rejections(self) -> None:
        base_poc = _load_json(FIXTURES_DIR / "c19-poc-v1.json")
        base_std = _load_json(FIXTURES_DIR / "c19-standard-itar-v2.json")

        # 1. secureString credential keys rejected
        for secret_key in sorted(SECURE_STRING_KEYS):
            bad = copy.deepcopy(base_poc)
            bad[secret_key] = "placeholder"
            with self.subTest(secret_key=secret_key), self.assertRaises(CompileConfigError):
                self._compile(bad)

        # 2. interrogation.status == "blocked" rejected
        blocked = copy.deepcopy(base_poc)
        blocked["interrogation"] = {"status": "blocked"}
        with self.assertRaises(CompileConfigError):
            self._compile(blocked)

        # 3. infeasible C19 (entra-only + ad-ds-ntlm-ldap) rejected
        infeasible = copy.deepcopy(base_poc)
        infeasible["legacyAuthRequired"] = "ad-ds-ntlm-ldap"
        with self.assertRaises(CompileConfigError):
            self._compile(infeasible)

        # 4. azure-local / local-smb rejected
        az_local = copy.deepcopy(base_poc)
        az_local["hostPlacement"] = "azure-local"
        with self.assertRaises(CompileConfigError):
            self._compile(az_local)

        local_smb = copy.deepcopy(base_poc)
        local_smb["profileStorageType"] = "local-smb"
        with self.assertRaises(CompileConfigError):
            self._compile(local_smb)

        # 5. residency violation rejected
        with self.assertRaises(CompileConfigError):
            self._compile(base_std, existing_subnet_id=SYNTHETIC_SUBNET, location_override="westus2")

        # 6. usgov + commercial region contradiction (and vice-versa) rejected
        usgov_bad_loc = copy.deepcopy(base_poc)
        usgov_bad_loc["cloud"] = "usgov"
        usgov_bad_loc["identityConstraints"] = "hybrid-ad"
        usgov_bad_loc["profileAuth"] = "ad-ds-smb"
        usgov_bad_loc["preferredRegions"] = ["centralus"]
        with self.assertRaises(CompileConfigError):
            self._compile(usgov_bad_loc)

        comm_bad_loc = copy.deepcopy(base_poc)
        comm_bad_loc["preferredRegions"] = ["usgovvirginia"]
        with self.assertRaises(CompileConfigError):
            self._compile(comm_bad_loc)

        # 7. deployNetworking == false without existing_subnet_id on standard/automated rejected
        with self.assertRaises(CompileConfigError):
            self._compile(base_std)  # existingHub == "azure-hub" -> deployNetworking=False

        # 8. nva without nva_ip_address rejected
        auto_c19 = _load_json(FIXTURES_DIR / "c19-automated-v2.json")
        with self.assertRaises(CompileConfigError):
            self._compile(
                auto_c19,
                philosophy=FIXTURES_DIR / "t4-automated-enterprise-profile.json",
                default_routing="nva",
            )

        # 9. vm-prefix length limits (<=10 automated, <=14 poc/standard)
        with self.assertRaises(CompileConfigError):
            self._compile(
                auto_c19,
                philosophy=FIXTURES_DIR / "t4-automated-enterprise-profile.json",
                vm_prefix="avdauto1234",  # 11 chars > 10
            )
        with self.assertRaises(CompileConfigError):
            self._compile(base_poc, vm_prefix="avdpoc123456789")  # 15 chars > 14

        # 10. CLI exits non-zero on invalid input
        with tempfile.TemporaryDirectory() as tmp:
            bad_path = Path(tmp) / "blocked.json"
            bad_path.write_text(json.dumps(blocked), encoding="utf-8")
            proc = subprocess.run(
                [
                    sys.executable,
                    str(INTERROGATION_DIR / "compile_deploy_config.py"),
                    "--c19",
                    str(bad_path),
                    "--tenant-id",
                    SYNTHETIC_TENANT,
                    "--subscription-id",
                    SYNTHETIC_SUB,
                    "--approved-subscriptions",
                    SYNTHETIC_SUB,
                    "--lab-run-id",
                    "lab-bad",
                    "--identifier",
                    "avdbad",
                    "--vm-prefix",
                    "avdbad",
                    "--deadline-utc",
                    SYNTHETIC_DEADLINE,
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(proc.returncode, 0)


class HygieneAndGuardrail6Tests(unittest.TestCase):
    def test_ast_zero_forbidden_imports_in_interrogation_module(self) -> None:
        py_files = sorted(INTERROGATION_DIR.glob("*.py"))
        self.assertTrue(len(py_files) >= 4)
        for py_file in py_files:
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(alias.name, FORBIDDEN_IMPORTS, py_file.name)
                        self.assertNotIn(alias.name.split(".")[0], FORBIDDEN_IMPORTS, py_file.name)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotIn(node.module, FORBIDDEN_IMPORTS, py_file.name)
                    self.assertNotIn(node.module.split(".")[0], FORBIDDEN_IMPORTS, py_file.name)

    def test_redaction_linter_rejects_pii_ids_and_small_cells(self) -> None:
        bad_payloads: list[tuple[str, Any]] = [
            ("guid", {"id": SYNTHETIC_TENANT}),
            ("email", {"upn": "user@contoso.com"}),
            ("ipv4", {"ip": "10.20.30.40"}),
            ("ipv6_full", {"ip": "2001:0db8:0000:0000:0000:0000:0000:0001"}),
            ("ipv6_link_local", {"ip": "fe80::1"}),
            ("ipv6_loopback", {"ip": "::1"}),
            ("ipv6_compressed", {"ip": "2001:db8:85a3::8a2e:370:7334"}),
            ("netbios", {"account": "CONTOSO\\jdoe"}),
            ("armId", {"resource": SYNTHETIC_SUBNET}),
            ("exactUserCount", {"exactUserCount": 42}),
            ("smallCellExport", {"exportedUsers": 9}),
        ]
        for label, payload in bad_payloads:
            with self.subTest(case=label), self.assertRaises(RedactionError):
                lint_redaction(payload)

        with self.assertRaises(RedactionError):
            band_user_count(9)
        self.assertEqual(band_user_count(10), "10-25")

    def test_build_intake_from_bundle_and_cli_out_intake(self) -> None:
        cdata = load_constraints()
        answers = {
            "cloud": "commercial",
            "isolationClass": "standard",
            "hostPlacement": "azure",
            "identityLane": "entra-only",
            "legacyAuthRequired": "entra-kerberos-only",
            "licenseSku": "m365-e3",
            "licenseTier": "floor",
            "infraPosture": "near-zero",
            "availabilityClass": "best-effort",
            "regulatedData": False,
            "endpointPosture": "managed",
            "appMultiSessionCompat": "compatible",
            "poolType": "pooled",
            "hostAgent": "none",
            "gpuVendor": "none",
            "profileAuth": "aadkerb",
            "bcdrModel": "cloud-cache",
            "mediaTier": "ssd",
            "externalB2B": False,
        }
        bundle = run_interrogation(cdata, answers=answers, cohort_users=60, now_date="2026-12-27")
        self.assertEqual(bundle["status"], "aligned")

        intake = build_intake_from_bundle(
            bundle,
            estate="est-0a1b2c3d",
            answered_on="2026-12-27",
            existing_hub="none",
            preferred_regions=["centralus"],
            answers=answers,
            constraints_data=cdata,
        )
        self.assertEqual(intake["schema"], "avd-intake/v2")
        self.assertEqual(intake["estate"], "est-0a1b2c3d")
        self.assertEqual(intake["answeredOn"], "2026-12-27")
        self.assertEqual(intake["identityConstraints"], "entra-only")
        self.assertEqual(intake["sampleBand"], "26-100")
        self.assertFalse(intake["hasSuppressedSmallCohorts"])
        self.assertEqual(intake["interrogation"]["status"], "aligned")
        self.assertEqual(intake["interrogation"]["costGuardOutcome"], "positive")
        self.assertRegex(intake["interrogation"]["ruleSetSha256"], r"^sha256:[0-9a-f]{64}$")
        self.assertRegex(intake["interrogation"]["designFingerprint"], r"^sha256:[0-9a-f]{64}$")

        # Small-cell cohort (<10) suppresses sampleBand and marks hasSuppressedSmallCohorts=True
        small_bundle = run_interrogation(cdata, answers=answers, cohort_users=8, now_date="2026-12-27")
        small_intake = build_intake_from_bundle(
            small_bundle,
            estate="est-0a1b2c3d",
            answered_on="2026-12-27",
            answers=answers,
            constraints_data=cdata,
        )
        self.assertTrue(small_intake["hasSuppressedSmallCohorts"])
        self.assertNotIn("sampleBand", small_intake)

        with tempfile.TemporaryDirectory() as tmp:
            ans_path = Path(tmp) / "answers.json"
            out_bundle_path = Path(tmp) / "bundle.json"
            out_intake_path = Path(tmp) / "intake-v2.json"
            ans_path.write_text(json.dumps(answers), encoding="utf-8")
            subprocess.run(
                [
                    sys.executable,
                    str(INTERROGATION_DIR / "interrogate.py"),
                    "--answers",
                    str(ans_path),
                    "--cohort-users",
                    "20",
                    "--now",
                    "2026-12-27",
                    "--estate",
                    "est-0a1b2c3d",
                    "--answered-on",
                    "2026-12-27",
                    "--existing-hub",
                    "none",
                    "--preferred-regions",
                    "centralus",
                    "--out",
                    str(out_bundle_path),
                    "--out-intake",
                    str(out_intake_path),
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=True,
            )
            cli_intake = json.loads(out_intake_path.read_text(encoding="utf-8"))
            self.assertEqual(cli_intake["schema"], "avd-intake/v2")
            self.assertEqual(cli_intake["sampleBand"], "10-25")
            self.assertEqual(cli_intake["preferredRegions"], ["centralus"])
            self.assertEqual(cli_intake["interrogation"]["status"], "aligned")
            self.assertEqual(cli_intake["interrogation"]["costGuardOutcome"], "positive")

    def test_zero_repos_json_banned_strings_in_interrogation_files(self) -> None:
        banned = _load_json(REPO_ROOT / "repos.json")["banned"]
        pattern = re.compile(rf"(?<![\w-])({'|'.join(re.escape(b) for b in banned)})(?![\w-])", re.IGNORECASE)
        targets = (
            list(INTERROGATION_DIR.glob("*"))
            + list(FIXTURES_DIR.glob("*"))
            + [Path(__file__).resolve()]
        )
        for path in targets:
            if path.is_dir():
                continue
            text = path.read_text(encoding="utf-8")
            self.assertIsNone(pattern.search(text), f"Banned string found in {path}")


if __name__ == "__main__":
    unittest.main()
