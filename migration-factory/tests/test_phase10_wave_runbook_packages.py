# Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
"""Phase 10 tests: Wave Runbook Package rendering, zero-PII CAB package, PONR rules, and CLI integration."""

from __future__ import annotations

import json
import pathlib
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from avdmf.binder.bind import bind_target_state, generate_synthetic_vault
from avdmf.binder.runbook import (
    DEFAULT_LINECHECK_URL,
    build_cab_change_package,
    generate_wave_runbook_packages,
    get_templates_dir,
)
from avdmf.cli import main as cli_main
from avdmf.core.analyze import (
    analyze_estate,
    classify_migration_strategy,
    evaluate_ad_to_entra_gate,
)
from avdmf.core.contracts import INCUBATING_SCHEMAS, PINNED_SCHEMAS, validate_contract
from avdmf.core.delivery import compute_wave00_size
from avdmf.core.design import design_target_state
from avdmf.core.gate import run_decision_gate
from avdmf.core.join import join_estate_model
from avdmf.core.redact_guard import assert_clean_payload
from avdmf.core.synthetic import generate_synthetic_estate
from avdmf.core.waves import select_profile_migration_path, solve_migration_waves

EXPECTED_FILES = sorted(
    [
        "cab-change-package.json",
        "cab-change-package.md",
        "hypercare-bau-handoff.md",
        "rollout-communications.md",
        "wave-mop.md",
    ]
)
TOKEN_RE = re.compile(r"\{\{[A-Z0-9_]+\}\}")


def _prepare_engagement(eng_dir: pathlib.Path, *, archetype: str = "hybrid-rds-vdi") -> dict:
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
    return solve_migration_waves(eng_dir)


class TestPhase10WaveRunbookPackages(unittest.TestCase):
    def test_bind_renders_complete_wave_runbook_packages(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            eng_dir = root / "engagement"
            vault_dir = root / "vault"
            out_dir = root / "bound"

            plan = _prepare_engagement(eng_dir, archetype="hybrid-rds-vdi")
            generate_synthetic_vault(eng_dir, vault_dir, seed=42)

            summary = bind_target_state(eng_dir, vault_dir, out_dir)
            bind_summary = json.loads((out_dir / "bind-summary.json").read_text(encoding="utf-8"))

            self.assertIn("runbookPackages", summary)
            self.assertEqual(len(summary["runbookPackages"]), len(plan["waves"]))
            self.assertEqual(bind_summary["runbookPackages"], summary["runbookPackages"])

            template_keys = set(
                json.loads(
                    (get_templates_dir() / "cab-change-package.template.json").read_text(
                        encoding="utf-8"
                    )
                ).keys()
            )

            for pkg in summary["runbookPackages"]:
                wave_id = pkg["waveId"]
                self.assertEqual(pkg["files"], EXPECTED_FILES)
                wave_dir = out_dir / "runbooks" / wave_id
                self.assertTrue(wave_dir.is_dir())
                for fname in EXPECTED_FILES:
                    text = (wave_dir / fname).read_text(encoding="utf-8")
                    self.assertEqual(
                        TOKEN_RE.findall(text),
                        [],
                        f"Unreplaced template token in {wave_id}/{fname}",
                    )
                cab = json.loads((wave_dir / "cab-change-package.json").read_text(encoding="utf-8"))
                self.assertEqual(set(cab.keys()), template_keys)
                self.assertEqual(cab["schema"], "avd-cab-change-package/v1")
                self.assertEqual(cab["adapterInterface"], "itsm-change-gate-5plus2")
                assert_clean_payload(cab, context=f"{wave_id}/cab-change-package.json")

                comms = (wave_dir / "rollout-communications.md").read_text(encoding="utf-8")
                for marker in (
                    "Phase 1: Kickoff",
                    "Phase 2: Pilot",
                    "Phase 3: Onboarding",
                    "Deferral notice",
                    "Rollback notice",
                    DEFAULT_LINECHECK_URL,
                ):
                    self.assertIn(marker, comms)

    def test_cab_json_stays_zero_pii_with_populated_vault_guids_and_emails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            eng_dir = root / "engagement"
            vault_dir = root / "vault"
            out_dir = root / "bound"

            _prepare_engagement(eng_dir, archetype="small-avd")
            vault_file = generate_synthetic_vault(eng_dir, vault_dir, seed=42)
            vault = json.loads(vault_file.read_text(encoding="utf-8"))
            vault["operations"] = {
                "helpdeskContact": "helpdesk@contoso.com",
                "dailyOpsOwners": "role-ops-primary, role-ops-backup",
                "itsmProvider": "servicenow",
                "waveSchedules": {
                    "wave-00": {
                        "changeTicketId": "CHG-000123",
                        "cutoverWindowUtc": "2027-01-16T02:00:00Z/2027-01-16T06:00:00Z",
                        "hypercareWindow": "T+0 to T+10 business days",
                    }
                },
            }
            vault_file.write_text(json.dumps(vault, indent=2) + "\n", encoding="utf-8")

            summary = generate_wave_runbook_packages(eng_dir, out_dir, vault_dir=vault_dir)
            first_wave = summary["runbookPackages"][0]["waveId"]
            cab_text = (out_dir / "runbooks" / first_wave / "cab-change-package.json").read_text(
                encoding="utf-8"
            )
            cab = json.loads(cab_text)
            assert_clean_payload(cab, context="cab-change-package.json")
            self.assertNotIn("helpdesk@contoso.com", cab_text)

            # Subscription GUIDs from vault must never appear in CAB JSON.
            first_sub = next(iter(vault["stamps"].values()))["subscriptionId"]
            self.assertNotIn(first_sub, cab_text)

            # Local Markdown comms file may carry the operator helpdesk contact from vault.
            comms = (out_dir / "runbooks" / first_wave / "rollout-communications.md").read_text(
                encoding="utf-8"
            )
            self.assertIn("helpdesk@contoso.com", comms)

    def test_stateful_vs_non_stateful_ponr_policy(self) -> None:
        manifest = {"estate": "est-12345678", "engagement": "eng-2026-12-abcd"}
        wave_plan = {
            "manifestSha256": "a" * 64,
            "constraints": {
                "affinity": "enforce",
                "bandwidth": "enforce",
                "capacity": "enforce",
                "stampReady": "enforce",
            },
            "waivers": [],
        }
        target_pool = {"migrationStrategy": "side-by-side-migrate"}
        base_wave = {
            "id": "wave-00",
            "ring": "canary",
            "stampId": "stamp-01",
            "targetPoolId": "tp-01",
            "sourcePoolId": "src-12345678",
            "userCount": 25,
        }

        stateful_cab = build_cab_change_package(
            manifest,
            wave_plan,
            {**base_wave, "profilePath": "path-2-azcopy-sid-guard"},
            target_pool,
        )
        self.assertTrue(stateful_cab["rollback"]["statefulProfile"])
        self.assertEqual(stateful_cab["rollback"]["ponrTrigger"], "first-target-profile-write")
        self.assertTrue(stateful_cab["rollback"]["writeFencingRequired"])

        fresh_cab = build_cab_change_package(
            manifest,
            wave_plan,
            {**base_wave, "profilePath": "path-1-fresh-kfm"},
            target_pool,
        )
        self.assertFalse(fresh_cab["rollback"]["statefulProfile"])
        self.assertEqual(fresh_cab["rollback"]["ponrTrigger"], "no-stateful-profile-copy")
        self.assertFalse(fresh_cab["rollback"]["writeFencingRequired"])

    def test_waivers_propagate_into_mop_and_cab_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            eng_dir = root / "engagement"
            out_dir = root / "out"

            _prepare_engagement(eng_dir, archetype="small-avd")
            wp_path = eng_dir / "wave-plan.json"
            wp = json.loads(wp_path.read_text(encoding="utf-8"))
            waiver = {
                "gateId": "bandwidth",
                "ownerRole": "migration-lead",
                "reasonCode": "compensating-control",
                "expiresOn": "2027-02-01",
                "evidenceHash": "sha256:" + "b" * 64,
            }
            wp["waivers"] = [waiver]
            wp_path.write_text(json.dumps(wp, indent=2) + "\n", encoding="utf-8")

            summary = generate_wave_runbook_packages(eng_dir, out_dir)
            first_wave = summary["runbookPackages"][0]["waveId"]
            cab = json.loads(
                (out_dir / "runbooks" / first_wave / "cab-change-package.json").read_text(
                    encoding="utf-8"
                )
            )
            mop = (out_dir / "runbooks" / first_wave / "wave-mop.md").read_text(encoding="utf-8")
            self.assertEqual(cab["preconditions"]["waivers"], [waiver])
            self.assertIn("compensating-control", mop)
            self.assertIn("2027-02-01", mop)
            self.assertIn("migration-lead", mop)

    def test_cli_runbooks_subcommand_succeeds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            eng_dir = root / "engagement"
            out_dir = root / "out"

            _prepare_engagement(eng_dir, archetype="small-avd")
            rc = cli_main(
                [
                    "runbooks",
                    "--engagement",
                    str(eng_dir),
                    "--output",
                    str(out_dir),
                ]
            )
            self.assertEqual(rc, 0)
            self.assertTrue((out_dir / "runbook-packages-summary.json").exists())

    def test_waves_authoritative_owner_and_oracle_parity_path_1_to_3_no_waiver(self) -> None:
        self.assertIn("avd-wave-plan/v1", PINNED_SCHEMAS)
        self.assertNotIn("avd-wave-plan/v1", INCUBATING_SCHEMAS)

        # Shared wave-00 pilot formula parity: min(N, min(250, max(5, ceil(0.03 * N))))
        for n_users, expected_pilot in ((3, 3), (20, 5), (80, 5), (150, 5), (10000, 250)):
            self.assertEqual(compute_wave00_size(n_users), expected_pilot)

        # Shared Path 1-3 / no-waiver Gate 1-3 golden parity cases
        entra_pool = {
            "id": "hp-11112222",
            "platform": "avd",
            "location": "centralus",
            "poolKind": "Pooled",
            "deliveryKind": "Desktop",
            "identityMode": "entra-only",
            "onPremisesSidSynced": True,
            "profileFormat": "fslogix-vhdx",
            "oneDriveKfmEnabled": True,
            "sessionHostCount": 10,
            "assignedUserCount": 200,
            "publishedAppCount": 5,
            "compatibleWithLandingZoneInPlace": True,
        }
        rds_pool = {
            "id": "src-45cd67ef",
            "platform": "rds",
            "location": "on-premises",
            "poolKind": "Pooled",
            "deliveryKind": "Desktop",
            "identityMode": "ad-ds",
            "onPremisesSidSynced": True,
            "profileFormat": "rds-upd",
            "oneDriveKfmEnabled": False,
            "sessionHostCount": 12,
            "assignedUserCount": 150,
            "publishedAppCount": 6,
            "compatibleWithLandingZoneInPlace": False,
        }
        base_intake = {
            "preferredRegions": ["centralus"],
            "residency": {"required": True, "regions": ["centralus"]},
            "identityConstraints": "entra-only",
        }
        empty_apps = {"image": [], "appAttach": [], "remoteApp": [], "retire": [], "unknown": 0}

        # Gate 1 parity
        g1_entra, _ = evaluate_ad_to_entra_gate(entra_pool, empty_apps, base_intake)
        g1_rds, _ = evaluate_ad_to_entra_gate(rds_pool, empty_apps, base_intake)
        g1_blocked, _ = evaluate_ad_to_entra_gate(
            entra_pool,
            empty_apps,
            {**base_intake, "identityConstraints": "ad-ds-required"},
        )
        self.assertEqual(g1_entra, "Ready (EntraOnly)")
        self.assertEqual(g1_rds, "Remediate First")
        self.assertEqual(g1_blocked, "Blocked (Requires AD DS)")

        # Gate 2 parity
        g2_entra, _ = classify_migration_strategy(entra_pool, g1_entra, base_intake)
        g2_rds, _ = classify_migration_strategy(rds_pool, g1_rds, base_intake)
        self.assertEqual(g2_entra, "in-place-upgrade")
        self.assertEqual(g2_rds, "side-by-side-migrate")

        # Gate 3 parity (Path 1-3 subset)
        p1, _ = select_profile_migration_path(entra_pool, {"profileSizeGiB": {"p95": 0.5}})
        p2, _ = select_profile_migration_path(
            {**entra_pool, "oneDriveKfmEnabled": False},
            {"profileSizeGiB": {"p95": 30.0}},
        )
        p3, _ = select_profile_migration_path(rds_pool, {"profileSizeGiB": {"p95": 8.0}})
        self.assertEqual(p1, "path-1-fresh-kfm")
        self.assertEqual(p2, "path-2-azcopy-sid-guard")
        self.assertEqual(p3, "path-3-profile-transform")

        # End-to-end Path 3 no-waiver wave plan parity on canonical N=150 RDS source inventory
        with tempfile.TemporaryDirectory() as tmp:
            eng_dir = pathlib.Path(tmp)
            intake = {
                "schema": "avd-intake/v2",
                "estate": "est-3fa2c1d0",
                "answeredOn": "2026-10-27",
                "residency": {"required": True, "regions": ["centralus"]},
                "preferredRegions": ["centralus"],
                "existingHub": "azure-hub",
                "identityConstraints": "entra-only",
                "workingHours": {
                    "start": "08:00",
                    "end": "18:00",
                    "days": ["Mon", "Tue", "Wed", "Thu", "Fri"],
                    "timeZone": "America/Chicago",
                },
            }
            src_inv = {
                "schema": "avd-source-inventory/v1",
                "estate": "est-3fa2c1d0",
                "generatedUtc": "2026-10-27T12:00:00Z",
                "producer": {"name": "Export-RdsSourceInventory.ps1", "version": "1.0.0"},
                "sourcePools": [rds_pool],
            }
            (eng_dir / "intake.json").write_text(json.dumps(intake, indent=2) + "\n", encoding="utf-8")
            (eng_dir / "source-inventory.json").write_text(json.dumps(src_inv, indent=2) + "\n", encoding="utf-8")

            join_estate_model(eng_dir)
            run_decision_gate(eng_dir)
            analyze_estate(eng_dir)
            design_target_state(eng_dir)
            plan = solve_migration_waves(eng_dir)
            validate_contract(plan, "avd-wave-plan/v1")

            self.assertNotIn("waivers", plan)
            self.assertEqual(plan["waves"][0]["id"], "wave-00")
            self.assertEqual(plan["waves"][0]["ring"], "canary")
            self.assertEqual(plan["waves"][0]["userCount"], 5)
            self.assertEqual(plan["waves"][0]["profilePath"], "path-3-profile-transform")
            self.assertEqual(sum(w["userCount"] for w in plan["waves"]), 150)

            # Optional cross-check against sibling avd-assess reference oracle when present locally
            mf_root = pathlib.Path(__file__).resolve().parents[1]
            oracle_candidates = (
                mf_root.parents[1] / "avd-assess" / "tools" / "compile_wave_plan.py",
                mf_root.parents[2] / "avd-assess" / "tools" / "compile_wave_plan.py",
            )
            oracle_path = next((p for p in oracle_candidates if p.exists()), None)
            if oracle_path is not None:
                import importlib.util

                spec = importlib.util.spec_from_file_location("compile_wave_plan", oracle_path)
                self.assertIsNotNone(spec)
                oracle = importlib.util.module_from_spec(spec)
                assert spec and spec.loader
                spec.loader.exec_module(oracle)

                self.assertEqual(oracle.classify_gate1_identity(entra_pool), g1_entra)
                self.assertEqual(oracle.classify_gate1_identity(rds_pool), g1_rds)
                self.assertEqual(oracle.classify_gate1_identity(entra_pool, legacy_ad_app_dep=True), g1_blocked)
                self.assertEqual(oracle.classify_gate2_disposition(entra_pool), g2_entra)
                self.assertEqual(oracle.classify_gate2_disposition(rds_pool), g2_rds)
                self.assertEqual(oracle.classify_gate3_profile_path(entra_pool, 0.5), p1)
                self.assertEqual(
                    oracle.classify_gate3_profile_path({**entra_pool, "oneDriveKfmEnabled": False}, 30.0),
                    p2,
                )
                self.assertEqual(oracle.classify_gate3_profile_path(rds_pool, 8.0), p3)

                oracle_plan = oracle.compile_wave_plan(src_inv, "eng-2026-10-c1d0", "2026-10-27T12:00:00Z")
                validate_contract(oracle_plan, "avd-wave-plan/v1")
                self.assertEqual(plan["waves"][0]["userCount"], oracle_plan["waves"][0]["userCount"])
                self.assertEqual(plan["waves"][0]["profilePath"], oracle_plan["waves"][0]["profilePath"])
                self.assertEqual(
                    sum(w["userCount"] for w in plan["waves"]),
                    sum(w["userCount"] for w in oracle_plan["waves"]),
                )


if __name__ == "__main__":
    unittest.main()
