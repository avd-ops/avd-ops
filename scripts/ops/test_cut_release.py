"""Unit tests for scripts/ops/cut_release.py."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

OPS_DIR = Path(__file__).resolve().parent
if str(OPS_DIR) not in sys.path:
    sys.path.insert(0, str(OPS_DIR))

import cut_release  # type: ignore[import-not-found]


class CutReleaseTests(unittest.TestCase):
    def test_parse_semver(self) -> None:
        self.assertEqual(cut_release.parse_semver("v5.2.0"), (5, 2, 0))
        self.assertIsNone(cut_release.parse_semver("5.2.0"))
        self.assertIsNone(cut_release.parse_semver("v5.2.0-rc.1"))
        self.assertIsNone(cut_release.parse_semver(None))

    def test_detect_bump_from_commits(self) -> None:
        self.assertEqual(cut_release.detect_bump_from_commits(["fix: typo", "chore: lint"]), "patch")
        self.assertEqual(cut_release.detect_bump_from_commits(["feat(portal): add v6"]), "minor")
        self.assertEqual(cut_release.detect_bump_from_commits(["feat!: drop v1"]), "major")
        self.assertEqual(
            cut_release.detect_bump_from_commits(["fix: api\n\nBREAKING CHANGE: renamed field"]),
            "major",
        )

    def test_compute_next_tag(self) -> None:
        self.assertEqual(cut_release.compute_next_tag(None, ["feat: init"]), "v0.1.0")
        self.assertEqual(cut_release.compute_next_tag("v5.1.0", ["feat: x"]), "v5.2.0")
        self.assertEqual(cut_release.compute_next_tag("v5.1.0", ["fix: x"]), "v5.1.1")
        self.assertEqual(cut_release.compute_next_tag("v5.1.0", ["fix: x"], bump="minor"), "v5.2.0")
        self.assertEqual(
            cut_release.compute_next_tag("v5.1.0", [], version_override="v6.0.0"),
            "v6.0.0",
        )
        with self.assertRaises(ValueError):
            cut_release.compute_next_tag("v5.1.0", [], version_override="v5.1.0")
        with self.assertRaises(ValueError):
            cut_release.compute_next_tag("v5.1.0", [], version_override="not-a-tag")

    def test_evaluate_check_runs(self) -> None:
        ok, note = cut_release.evaluate_check_runs(
            [
                {"name": "ci", "status": "completed", "conclusion": "success"},
                {"name": "opt", "status": "completed", "conclusion": "skipped"},
            ]
        )
        self.assertTrue(ok)
        self.assertEqual(note, "all-green")

        ok_pend, note_pend = cut_release.evaluate_check_runs(
            [{"name": "build", "status": "in_progress", "conclusion": ""}]
        )
        self.assertFalse(ok_pend)
        self.assertIn("build (in_progress)", note_pend)

        ok_fail, note_fail = cut_release.evaluate_check_runs(
            [{"name": "hygiene", "status": "completed", "conclusion": "action_required"}]
        )
        self.assertFalse(ok_fail)
        self.assertIn("hygiene (action_required)", note_fail)

    def test_update_makefile_refs(self) -> None:
        mk = "LZ_REF ?= v1.1.0\nCS_REF ?= v1.3.1\nASSESS_REF ?= v5.1.0\n"
        manifest = {
            "repos": [
                {"name": "avd-landing-zone", "tag": "v1.2.0"},
                {"name": "avd-current-state", "tag": "v1.4.0"},
                {"name": "avd-assess", "tag": "v5.2.0"},
            ]
        }
        out = cut_release.update_makefile_refs(mk, manifest)
        self.assertIn("LZ_REF ?= v1.2.0", out)
        self.assertIn("CS_REF ?= v1.4.0", out)
        self.assertIn("ASSESS_REF ?= v5.2.0", out)

    def test_create_annotated_tag_success_and_ruleset_hint(self) -> None:
        with mock.patch.object(
            cut_release,
            "github_request",
            side_effect=[{"sha": "tagobjsha"}, {"ref": "refs/tags/v5.2.0"}],
        ) as m:
            res = cut_release.create_annotated_tag("avd-ops/avd-assess", "abc123", "v5.2.0", "tok")
            self.assertEqual(res["ref"], "refs/tags/v5.2.0")
            self.assertEqual(m.call_count, 2)

        with mock.patch.object(
            cut_release,
            "github_request",
            side_effect=RuntimeError("GitHub POST /repos/avd-ops/avd-benchmark/git/refs failed (HTTP 403): rule violation"),
        ):
            with self.assertRaises(RuntimeError) as ctx:
                cut_release.create_annotated_tag("avd-ops/avd-benchmark", "abc123", "v0.2.0", "tok")
            self.assertIn("6354490", str(ctx.exception))

    def test_main_rejects_override_with_all_changed(self) -> None:
        rc = cut_release.main(["--target", "all-changed", "--version-override", "v1.0.0"])
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
