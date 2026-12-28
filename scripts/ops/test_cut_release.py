"""Unit tests for scripts/ops/cut_release.py."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date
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
        self.assertEqual(cut_release.detect_bump_from_commits(["fix: typo", "chore: lint", "docs: readme"]), "patch")
        self.assertEqual(cut_release.detect_bump_from_commits(["feat(portal): add v6"]), "minor")
        self.assertEqual(cut_release.detect_bump_from_commits(["obs: record ACA CORS pass"]), "minor")
        self.assertEqual(cut_release.detect_bump_from_commits(["evidence(benchmark): add d2asv6 record"]), "minor")
        self.assertEqual(cut_release.detect_bump_from_commits(["ref: pin learn doc"]), "minor")
        self.assertEqual(cut_release.detect_bump_from_commits(["refs(gaps): add delivery gap"]), "minor")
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

        ok_self, note_self = cut_release.evaluate_check_runs(
            [
                {
                    "name": "cut",
                    "status": "in_progress",
                    "conclusion": "",
                    "details_url": "https://github.com/avd-ops/avd-ops/actions/runs/51384837678/job/123",
                },
                {
                    "name": "ci",
                    "status": "completed",
                    "conclusion": "success",
                    "details_url": "https://github.com/avd-ops/avd-ops/actions/runs/99999999999/job/456",
                },
            ],
            ignore_run_id="51384837678",
        )
        self.assertTrue(ok_self)
        self.assertEqual(note_self, "all-green")

        ok_other, note_other = cut_release.evaluate_check_runs(
            [
                {
                    "name": "cut",
                    "status": "in_progress",
                    "conclusion": "",
                    "details_url": "https://github.com/avd-ops/avd-ops/actions/runs/51384837678/job/123",
                },
                {
                    "name": "other",
                    "status": "completed",
                    "conclusion": "failure",
                    "details_url": "https://github.com/avd-ops/avd-ops/actions/runs/88888888888/job/456",
                },
            ],
            ignore_run_id="51384837678",
        )
        self.assertFalse(ok_other)
        self.assertIn("other (failure)", note_other)

        ok_prior_cut, note_prior_cut = cut_release.evaluate_check_runs(
            [
                {
                    "name": "cut",
                    "status": "completed",
                    "conclusion": "failure",
                    "details_url": "https://github.com/avd-ops/avd-ops/actions/runs/51394577647/job/1",
                },
                {
                    "name": "ci",
                    "status": "completed",
                    "conclusion": "success",
                    "details_url": "https://github.com/avd-ops/avd-ops/actions/runs/99999999999/job/2",
                },
            ],
            ignore_run_id="51394894490",
            ignore_names={"cut"},
        )
        self.assertTrue(ok_prior_cut)
        self.assertEqual(note_prior_cut, "all-green")

        ok_prior_cut_real_fail, note_prior_cut_real_fail = cut_release.evaluate_check_runs(
            [
                {
                    "name": "cut",
                    "status": "completed",
                    "conclusion": "failure",
                    "details_url": "https://github.com/avd-ops/avd-ops/actions/runs/51394577647/job/1",
                },
                {
                    "name": "ci",
                    "status": "completed",
                    "conclusion": "failure",
                    "details_url": "https://github.com/avd-ops/avd-ops/actions/runs/99999999999/job/2",
                },
            ],
            ignore_run_id="51394894490",
            ignore_names={"cut"},
        )
        self.assertFalse(ok_prior_cut_real_fail)
        self.assertIn("ci (failure)", note_prior_cut_real_fail)

    def test_compute_next_platform_tag(self) -> None:
        self.assertEqual(
            cut_release.compute_next_platform_tag(["platform-v2026.11.0"], today=date(2026, 12, 23)),
            ("platform-v2026.12.0", "2026.12.0"),
        )
        self.assertEqual(
            cut_release.compute_next_platform_tag(["platform-v2026.12.0"], today=date(2026, 12, 24)),
            ("platform-v2026.12.1", "2026.12.1"),
        )
        self.assertEqual(
            cut_release.compute_next_platform_tag([], today=date(2027, 1, 19)),
            ("platform-v2027.01.0", "2027.01.0"),
        )
        self.assertEqual(
            cut_release.compute_next_platform_tag(
                ["platform-v2026.11.0"],
                version_override="platform-v2026.12.0",
            ),
            ("platform-v2026.12.0", "2026.12.0"),
        )
        with self.assertRaises(ValueError):
            cut_release.compute_next_platform_tag(
                ["platform-v2026.12.0"],
                version_override="platform-v2026.12.0",
            )
        with self.assertRaises(ValueError):
            cut_release.compute_next_platform_tag(
                [],
                version_override="platform-v2026.13.0",
            )

    def test_select_repos_platform_only(self) -> None:
        repos_doc = {"repos": [{"name": "avd-assess", "maturity": "proven"}]}
        self.assertEqual(cut_release.select_repos(repos_doc, "platform-only"), [])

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

    def test_cut_release_workflow_uses_explicit_force_with_lease(self) -> None:
        wf_path = OPS_DIR.parents[1] / ".github" / "workflows" / "cut-release.yml"
        text = wf_path.read_text(encoding="utf-8")
        self.assertIn('REMOTE_LINE=$(git ls-remote --heads "$REMOTE_URL" "refs/heads/${BRANCH}")', text)
        self.assertIn('git push "--force-with-lease=refs/heads/${BRANCH}:${REMOTE_SHA}" "$REMOTE_URL" "HEAD:refs/heads/${BRANCH}"', text)
        self.assertNotIn('git push --force-with-lease "', text)

        if shutil.which("git") is None:
            self.skipTest("git is not installed")

        branch_ref = "refs/heads/chore/release-bom"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bare = root / "bare.git"
            work1 = root / "work1"
            work2 = root / "work2"
            subprocess.run(["git", "init", "--bare", str(bare)], check=True, capture_output=True)
            subprocess.run(["git", "init", str(work1)], check=True, capture_output=True)
            subprocess.run(["git", "init", str(work2)], check=True, capture_output=True)

            git_id = ["-c", "user.name=Test Bot", "-c", "user.email=test@example.com"]
            subprocess.run(["git", "-C", str(work1), *git_id, "commit", "--allow-empty", "-m", "first"], check=True, capture_output=True)
            # 1. Missing remote branch succeeds with empty expected OID.
            subprocess.run(
                ["git", "-C", str(work1), "push", f"--force-with-lease={branch_ref}:", str(bare), f"HEAD:{branch_ref}"],
                check=True,
                capture_output=True,
            )
            ls_out = subprocess.run(
                ["git", "ls-remote", "--heads", str(bare), branch_ref],
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()
            remote_sha = ls_out.split()[0]

            # 2. Unrelated repo without tracking ref succeeds with explicit current OID.
            subprocess.run(["git", "-C", str(work2), *git_id, "commit", "--allow-empty", "-m", "second"], check=True, capture_output=True)
            subprocess.run(
                ["git", "-C", str(work2), "push", f"--force-with-lease={branch_ref}:{remote_sha}", str(bare), f"HEAD:{branch_ref}"],
                check=True,
                capture_output=True,
            )

            # 3. Stale OID is rejected, preserving force-with-lease safety.
            subprocess.run(["git", "-C", str(work2), *git_id, "commit", "--allow-empty", "-m", "third"], check=True, capture_output=True)
            stale = subprocess.run(
                ["git", "-C", str(work2), "push", f"--force-with-lease={branch_ref}:{remote_sha}", str(bare), f"HEAD:{branch_ref}"],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(stale.returncode, 0)


if __name__ == "__main__":
    unittest.main()
