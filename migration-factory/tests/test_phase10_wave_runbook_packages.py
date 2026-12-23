# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware, ServiceNow or Microsoft.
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
from avdmf.core.analyze import analyze_estate
from avdmf.core.design import design_target_state
from avdmf.core.gate import run_decision_gate
from avdmf.core.join import join_estate_model
from avdmf.core.redact_guard import assert_clean_payload
from avdmf.core.synthetic import generate_synthetic_estate
from avdmf.core.waves import solve_migration_waves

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


if __name__ == "__main__":
    unittest.main()
