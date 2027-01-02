"""Unit tests for scripts/ops/cut_release.py."""

from __future__ import annotations

import base64
import json
import os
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
        self.assertEqual(cut_release.parse_semver("standards/v5.14.0", prefix="standards/"), (5, 14, 0))
        self.assertIsNone(cut_release.parse_semver("deploy/v1.0.0", prefix="standards/"))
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
        self.assertEqual(
            cut_release.compute_next_tag(None, ["feat: init"], tag_prefix="standards/"),
            "standards/v0.1.0",
        )
        self.assertEqual(
            cut_release.compute_next_tag("standards/v5.14.0", ["feat: c26"], tag_prefix="standards/"),
            "standards/v5.15.0",
        )
        self.assertEqual(
            cut_release.compute_next_tag("deploy/v1.4.0", ["fix: nsg"], tag_prefix="deploy/"),
            "deploy/v1.4.1",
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

        v2_manifest = {
            "repos": [
                {"name": "avd-inspect", "tag": "v1.8.0"},
                {
                    "name": "avd-toolkit",
                    "tag": "standards/v5.15.0",
                    "components": {
                        "standards": "standards/v5.15.0",
                        "deploy": "deploy/v1.5.0",
                        "benchmark": "benchmark/v0.4.0",
                        "workbench": "workbench/v0.5.0",
                    },
                },
            ]
        }
        v2_out = cut_release.update_makefile_refs(mk, v2_manifest)
        self.assertIn("LZ_REF ?= deploy/v1.5.0", v2_out)
        self.assertIn("CS_REF ?= v1.8.0", v2_out)
        self.assertIn("ASSESS_REF ?= standards/v5.15.0", v2_out)

    def test_select_repos_expands_avd_toolkit_v2_components(self) -> None:
        repos_doc = {
            "repos": [
                {"name": "avd-inspect", "repo": "avd-ops/avd-inspect", "maturity": "proven"},
                {"name": "avd-toolkit", "repo": "avd-ops/avd-toolkit", "maturity": "proven"},
                {"name": "avd-ops", "repo": "avd-ops/avd-ops", "maturity": "pre-beta"},
            ]
        }
        all_targets = cut_release.select_repos(repos_doc, "all-changed")
        self.assertEqual(
            [t["name"] for t in all_targets],
            [
                "avd-inspect",
                "avd-toolkit:standards",
                "avd-toolkit:deploy",
                "avd-toolkit:benchmark",
                "avd-toolkit:workbench",
            ],
        )
        single = cut_release.select_repos(repos_doc, "avd-toolkit:standards")
        self.assertEqual(len(single), 1)
        self.assertEqual(single[0]["tag_prefix"], "standards/")
        self.assertEqual(single[0]["component"], "standards")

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
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(stale.returncode, 0)

    def test_select_repos_lifecycle_filtering(self) -> None:
        repos_doc = {
            "repos": [
                {"name": "avd-ops", "repo": "avd-ops/avd-ops", "maturity": "pre-beta"},
                {"name": "avd-assess", "repo": "avd-ops/avd-assess", "maturity": "proven"},
                {"name": "avd-landing-zone", "repo": "avd-ops/avd-landing-zone", "maturity": "proven"},
                {"name": "avd-liquidware", "repo": "avd-ops/avd-liquidware", "maturity": "pre-beta"},
                {"name": "avd-second-brain", "repo": "avd-ops/avd-second-brain", "maturity": "pre-beta"},
                {"name": "avd-hcl", "repo": "avd-ops/avd-hcl", "maturity": "parked"},
            ]
        }
        lifecycle_doc = {
            "schema": "avd-ops-lifecycle/v1",
            "repos": [
                {"name": "avd-ops", "repo": "avd-ops/avd-ops", "lifecycle": "active"},
                {"name": "avd-assess", "repo": "avd-ops/avd-assess", "lifecycle": "active"},
                {"name": "avd-landing-zone", "repo": "avd-ops/avd-landing-zone", "lifecycle": "maintenance"},
                {"name": "avd-liquidware", "repo": "avd-ops/avd-liquidware", "lifecycle": "dormant"},
                {"name": "avd-second-brain", "repo": "avd-ops/avd-second-brain", "lifecycle": "archived"},
                {"name": "avd-hcl", "repo": "avd-ops/avd-hcl", "lifecycle": "archived"},
            ],
        }

        # Backwards compatible when lifecycle_doc is None
        legacy_all = [r["name"] for r in cut_release.select_repos(repos_doc, "all-changed")]
        self.assertEqual(legacy_all, ["avd-assess", "avd-landing-zone", "avd-liquidware", "avd-second-brain"])

        # With lifecycle_doc: archived rejected, maintenance/dormant skipped in all-changed
        lc_all = [r["name"] for r in cut_release.select_repos(repos_doc, "all-changed", lifecycle_doc=lifecycle_doc)]
        self.assertEqual(lc_all, ["avd-assess"])

        # Explicit target works for maintenance and dormant, fails for archived
        self.assertEqual(
            [r["name"] for r in cut_release.select_repos(repos_doc, "avd-landing-zone", lifecycle_doc=lifecycle_doc)],
            ["avd-landing-zone"],
        )
        self.assertEqual(
            [r["name"] for r in cut_release.select_repos(repos_doc, "avd-liquidware", lifecycle_doc=lifecycle_doc)],
            ["avd-liquidware"],
        )
        for archived_name in ("avd-second-brain", "avd-hcl"):
            with self.subTest(archived_name=archived_name), self.assertRaises(ValueError):
                cut_release.select_repos(repos_doc, archived_name, lifecycle_doc=lifecycle_doc)

    def test_main_lifecycle_file_and_temp_repos_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            repos_file = tmp_dir / "repos.json"
            repos_file.write_text(
                json.dumps(
                    {
                        "repos": [
                            {"name": "avd-assess", "repo": "avd-ops/avd-assess", "branch": "main", "maturity": "proven"},
                            {"name": "avd-landing-zone", "repo": "avd-ops/avd-landing-zone", "branch": "master", "maturity": "proven"},
                            {"name": "avd-second-brain", "repo": "avd-ops/avd-second-brain", "branch": "main", "maturity": "pre-beta"},
                        ]
                    }
                ),
                encoding="utf-8",
            )

            with mock.patch.dict(os.environ, {"GH_TOKEN": "tok"}):
                # Missing explicit --lifecycle-file fails closed with exit 2
                self.assertEqual(
                    cut_release.main(["--repos-file", str(repos_file), "--lifecycle-file", str(tmp_dir / "missing.json")]),
                    2,
                )

                # Invalid explicit --lifecycle-file fails closed with exit 2
                bad_lc = tmp_dir / "bad-lc.json"
                bad_lc.write_text(json.dumps({"schema": "wrong/v0", "repos": []}), encoding="utf-8")
                self.assertEqual(
                    cut_release.main(["--repos-file", str(repos_file), "--lifecycle-file", str(bad_lc)]),
                    2,
                )

                # Temp --repos-file without adjacent lifecycle.json stays isolated (processes avd-landing-zone)
                seen_paths: list[str] = []

                def fake_gh(path: str, token: str, method: str = "GET", payload=None):
                    seen_paths.append(path)
                    if "/releases?" in path:
                        return [{"tag_name": "v1.0.0", "draft": False, "prerelease": False}]
                    if "/branches/" in path:
                        return {"commit": {"sha": "a" * 40}}
                    if "/compare/" in path:
                        return {"ahead_by": 0, "commits": []}
                    return {}

                with mock.patch.object(cut_release, "github_request", side_effect=fake_gh):
                    rc = cut_release.main(["--repos-file", str(repos_file), "--target", "all-changed"])
                self.assertEqual(rc, 0)
                self.assertTrue(any("avd-landing-zone" in p for p in seen_paths))
                self.assertTrue(any("avd-second-brain" in p for p in seen_paths))

                # Adjacent lifecycle.json filters out maintenance & archived in all-changed, allows explicit --target on maintenance
                adj_lc = tmp_dir / "lifecycle.json"
                adj_lc.write_text(
                    json.dumps(
                        {
                            "schema": "avd-ops-lifecycle/v1",
                            "repos": [
                                {"name": "avd-assess", "repo": "avd-ops/avd-assess", "lifecycle": "active"},
                                {"name": "avd-landing-zone", "repo": "avd-ops/avd-landing-zone", "lifecycle": "maintenance"},
                                {"name": "avd-second-brain", "repo": "avd-ops/avd-second-brain", "lifecycle": "archived"},
                            ],
                        }
                    ),
                    encoding="utf-8",
                )
                seen_paths.clear()
                with mock.patch.object(cut_release, "github_request", side_effect=fake_gh):
                    rc_lc = cut_release.main(["--repos-file", str(repos_file), "--target", "all-changed"])
                self.assertEqual(rc_lc, 0)
                self.assertTrue(any("avd-assess" in p for p in seen_paths))
                self.assertFalse(any("avd-landing-zone" in p for p in seen_paths))
                self.assertFalse(any("avd-second-brain" in p for p in seen_paths))

                # Explicit --target on maintenance repo succeeds
                seen_paths.clear()
                with mock.patch.object(cut_release, "github_request", side_effect=fake_gh):
                    rc_explicit = cut_release.main(["--repos-file", str(repos_file), "--target", "avd-landing-zone"])
                self.assertEqual(rc_explicit, 0)
                self.assertTrue(any("avd-landing-zone" in p for p in seen_paths))

                # Explicit --target on archived repo rejected (exit 2)
                self.assertEqual(
                    cut_release.main(["--repos-file", str(repos_file), "--target", "avd-second-brain"]),
                    2,
                )

    def test_classify_check_runs_and_wait_for_green_ci(self) -> None:
        all_green, has_fail, note = cut_release.classify_check_runs(
            [{"name": "build", "status": "in_progress", "conclusion": ""}]
        )
        self.assertFalse(all_green)
        self.assertFalse(has_fail)
        self.assertIn("build (in_progress)", note)

        all_green_f, has_fail_f, note_f = cut_release.classify_check_runs(
            [
                {"name": "build", "status": "in_progress", "conclusion": ""},
                {"name": "lint", "status": "completed", "conclusion": "failure"},
            ]
        )
        self.assertFalse(all_green_f)
        self.assertTrue(has_fail_f)
        self.assertIn("lint (failure)", note_f)

        # Polls pending -> green
        with mock.patch.object(
            cut_release,
            "github_request",
            side_effect=[
                {"check_runs": [{"name": "ci", "status": "in_progress", "conclusion": ""}]},
                {"check_runs": [{"name": "ci", "status": "completed", "conclusion": "success"}]},
            ],
        ) as gh_mock, mock.patch.object(cut_release.time, "sleep") as sleep_mock:
            ok, note_ok = cut_release.wait_for_green_ci("avd-ops/avd-inspect", "a" * 40, "tok", timeout_sec=60, poll_sec=1)
        self.assertTrue(ok)
        self.assertEqual(note_ok, "all-green")
        self.assertEqual(gh_mock.call_count, 2)
        self.assertEqual(sleep_mock.call_count, 1)

        # Fails fast on real failure with zero sleeps
        with mock.patch.object(
            cut_release,
            "github_request",
            return_value={"check_runs": [{"name": "ci", "status": "completed", "conclusion": "failure"}]},
        ) as gh_fail, mock.patch.object(cut_release.time, "sleep") as sleep_fail:
            ok_fail, note_fail = cut_release.wait_for_green_ci("avd-ops/avd-inspect", "a" * 40, "tok", timeout_sec=60, poll_sec=1)
        self.assertFalse(ok_fail)
        self.assertIn("ci (failure)", note_fail)
        self.assertEqual(gh_fail.call_count, 1)
        sleep_fail.assert_not_called()

        # Times out on stuck in_progress check
        with mock.patch.object(
            cut_release,
            "github_request",
            return_value={"check_runs": [{"name": "ci", "status": "in_progress", "conclusion": ""}]},
        ), mock.patch.object(cut_release.time, "sleep"), mock.patch.object(
            cut_release.time,
            "monotonic",
            side_effect=[0.0, 2.0],
        ):
            ok_to, note_to = cut_release.wait_for_green_ci("avd-ops/avd-inspect", "a" * 40, "tok", timeout_sec=1, poll_sec=1)
        self.assertFalse(ok_to)
        self.assertIn("ci (in_progress)", note_to)

    def test_main_publish_pending_fails_closed_and_skips_bom_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            repos_file = tmp_dir / "repos.json"
            summary_file = tmp_dir / "summary.md"
            output_file = tmp_dir / "gh_output.txt"
            repos_file.write_text(
                json.dumps(
                    {
                        "repos": [
                            {"name": "avd-inspect", "repo": "avd-ops/avd-inspect", "branch": "main", "maturity": "proven"},
                        ]
                    }
                ),
                encoding="utf-8",
            )

            def fake_gh(path: str, token: str, method: str = "GET", payload=None):
                if "/releases?" in path:
                    return [{"tag_name": "v1.8.0", "draft": False, "prerelease": False}]
                if "/branches/" in path:
                    return {"commit": {"sha": "b" * 40}}
                if "/compare/" in path:
                    return {"ahead_by": 1, "commits": [{"commit": {"message": "fix: escape dollar"}}]}
                if "/contents/VERSION" in path:
                    return {"content": base64.b64encode(b"1.8.1\n").decode("ascii")}
                if "/check-runs" in path:
                    return {"check_runs": [{"name": "ci", "status": "completed", "conclusion": "success"}]}
                return {}

            with mock.patch.dict(os.environ, {"GH_TOKEN": "tok"}), mock.patch.object(
                cut_release, "github_request", side_effect=fake_gh
            ), mock.patch.object(
                cut_release, "create_annotated_tag", return_value={"ref": "refs/tags/v1.8.1"}
            ), mock.patch.object(
                cut_release, "wait_for_published_release", return_value=False
            ):
                rc = cut_release.main(
                    [
                        "--repos-file",
                        str(repos_file),
                        "--target",
                        "avd-inspect",
                        "--apply",
                        "--wait-releases-seconds",
                        "1",
                        "--summary-out",
                        str(summary_file),
                        "--github-output",
                        str(output_file),
                    ]
                )
            self.assertEqual(rc, 1)
            self.assertIn("(publish-pending)", summary_file.read_text(encoding="utf-8"))
            self.assertIn("tagged_count=0", output_file.read_text(encoding="utf-8"))

    def test_check_version_parity_workbench_and_inspect(self) -> None:
        pyproject_042 = base64.b64encode(b'[project]\nname = "avd-swarm-mcp"\nversion = "0.4.2"\n').decode("ascii")
        pyproject_040 = base64.b64encode(b'[project]\nname = "avd-swarm-mcp"\nversion = "0.4.0"\n').decode("ascii")
        pyproject_bad = base64.b64encode(b"[project\nversion = ").decode("ascii")

        with mock.patch.object(cut_release, "github_request", return_value={"content": pyproject_042}):
            ok, note = cut_release.check_version_parity(
                "avd-toolkit:workbench",
                "avd-ops/avd-toolkit",
                "a" * 40,
                "workbench/v0.4.2",
                "workbench/",
                "tok",
            )
        self.assertTrue(ok)
        self.assertEqual(note, "workbench/pyproject.toml==0.4.2")

        with mock.patch.object(cut_release, "github_request", return_value={"content": pyproject_040}):
            ok, note = cut_release.check_version_parity(
                "avd-toolkit:workbench",
                "avd-ops/avd-toolkit",
                "a" * 40,
                "workbench/v0.4.1",
                "workbench/",
                "tok",
            )
        self.assertFalse(ok)
        self.assertIn("0.4.0", note)
        self.assertIn("0.4.1", note)

        with mock.patch.object(cut_release, "github_request", return_value=None):
            ok, note = cut_release.check_version_parity(
                "avd-toolkit:workbench",
                "avd-ops/avd-toolkit",
                "a" * 40,
                "workbench/v0.4.2",
                "workbench/",
                "tok",
            )
        self.assertFalse(ok)
        self.assertIn("missing or unreadable", note)

        with mock.patch.object(cut_release, "github_request", return_value={"content": pyproject_bad}):
            ok, note = cut_release.check_version_parity(
                "avd-toolkit:workbench",
                "avd-ops/avd-toolkit",
                "a" * 40,
                "workbench/v0.4.2",
                "workbench/",
                "tok",
            )
        self.assertFalse(ok)
        self.assertIn("parse error", note)

        with mock.patch.object(
            cut_release,
            "github_request",
            return_value={"content": base64.b64encode(b"1.8.1\n").decode("ascii")},
        ):
            ok, note = cut_release.check_version_parity(
                "avd-inspect",
                "avd-ops/avd-inspect",
                "b" * 40,
                "v1.8.1",
                "",
                "tok",
            )
        self.assertTrue(ok)
        self.assertEqual(note, "VERSION==1.8.1")

        with mock.patch.object(
            cut_release,
            "github_request",
            return_value={"content": base64.b64encode(b"1.8.0\n").decode("ascii")},
        ):
            ok, note = cut_release.check_version_parity(
                "avd-inspect",
                "avd-ops/avd-inspect",
                "b" * 40,
                "v1.8.1",
                "",
                "tok",
            )
        self.assertFalse(ok)
        self.assertIn("1.8.0", note)
        self.assertIn("1.8.1", note)

        with mock.patch.object(cut_release, "github_request") as gh_mock:
            ok, note = cut_release.check_version_parity(
                "avd-toolkit:standards",
                "avd-ops/avd-toolkit",
                "c" * 40,
                "standards/v5.15.0",
                "standards/",
                "tok",
            )
        self.assertTrue(ok)
        self.assertEqual(note, "")
        gh_mock.assert_not_called()

    def test_main_blocks_before_tagging_on_version_parity_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            repos_file = tmp_dir / "repos.json"
            summary_file = tmp_dir / "summary.md"
            output_file = tmp_dir / "gh_output.txt"
            repos_file.write_text(
                json.dumps(
                    {
                        "repos": [
                            {"name": "avd-toolkit", "repo": "avd-ops/avd-toolkit", "branch": "main", "maturity": "proven"},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            pyproject_040 = base64.b64encode(b'[project]\nname = "avd-swarm-mcp"\nversion = "0.4.0"\n').decode("ascii")

            def fake_gh(path: str, token: str, method: str = "GET", payload=None):
                if "/releases?" in path:
                    return [{"tag_name": "workbench/v0.4.0", "draft": False, "prerelease": False}]
                if "/branches/" in path:
                    return {"commit": {"sha": "d" * 40}}
                if "/compare/" in path:
                    return {
                        "ahead_by": 1,
                        "files": [{"filename": "workbench/workbench_core/auth.py"}],
                        "commits": [{"commit": {"message": "fix: issuer check"}}],
                    }
                if "/contents/workbench/pyproject.toml" in path:
                    return {"content": pyproject_040}
                raise AssertionError(f"Unexpected GitHub request: {path}")

            with mock.patch.dict(os.environ, {"GH_TOKEN": "tok"}), mock.patch.object(
                cut_release, "github_request", side_effect=fake_gh
            ), mock.patch.object(
                cut_release, "wait_for_green_ci"
            ) as wait_ci_mock, mock.patch.object(
                cut_release, "create_annotated_tag"
            ) as tag_mock:
                rc = cut_release.main(
                    [
                        "--repos-file",
                        str(repos_file),
                        "--target",
                        "avd-toolkit:workbench",
                        "--apply",
                        "--summary-out",
                        str(summary_file),
                        "--github-output",
                        str(output_file),
                    ]
                )
            self.assertEqual(rc, 1)
            self.assertIn(
                "blocked (workbench/pyproject.toml version '0.4.0' != '0.4.1' for workbench/v0.4.1)",
                summary_file.read_text(encoding="utf-8"),
            )
            self.assertIn("tagged_count=0", output_file.read_text(encoding="utf-8"))
            wait_ci_mock.assert_not_called()
            tag_mock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
