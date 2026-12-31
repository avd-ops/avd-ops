"""Unit tests for scripts/ops/release_train.py."""

import json
import tempfile
import unittest
from datetime import UTC, date, datetime
from pathlib import Path
from unittest import mock

import release_train
from release_train import (
    is_release_train_day,
    is_release_train_window,
    next_patch_tuesday_plus_7,
    render_report,
    suggest_next_tag,
    third_tuesday_of_month,
)


class ReleaseTrainTests(unittest.TestCase):
    def test_is_release_train_day_only_on_third_tuesday(self):
        # 2026-11-10 is 2nd Tuesday (Patch Tuesday); 2026-11-17 is 3rd Tuesday (PT + 7)
        self.assertFalse(is_release_train_day(date(2026, 11, 10)))
        self.assertTrue(is_release_train_day(date(2026, 11, 17)))
        self.assertFalse(is_release_train_day(date(2026, 11, 20)))
        self.assertFalse(is_release_train_day(date(2026, 11, 24)))
        # 2026-12-15 is 3rd Tuesday of December 2026
        self.assertTrue(is_release_train_day(date(2026, 12, 15)))

    def test_third_tuesday_and_release_train_window(self):
        self.assertEqual(third_tuesday_of_month(2026, 12), date(2026, 12, 15))
        # Cron-drift window covers Tue-Thu (Dec 15..17 2026)
        self.assertFalse(is_release_train_window(date(2026, 12, 14)))
        self.assertTrue(is_release_train_window(date(2026, 12, 15)))
        self.assertTrue(is_release_train_window(date(2026, 12, 16)))
        self.assertTrue(is_release_train_window(date(2026, 12, 17)))
        self.assertFalse(is_release_train_window(date(2026, 12, 18)))

    def test_write_manifest_updates_platform_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            repos_file = Path(tmp) / "repos.json"
            manifest_file = Path(tmp) / "platform-release.json"
            repos_file.write_text(
                json.dumps({"repos": [{"name": "avd-ops", "repo": "avd-ops/avd-ops", "layer": "front-door"}]}),
                encoding="utf-8",
            )
            manifest_file.write_text(
                json.dumps({"platformVersion": "2026.11.0", "releasedAt": "2026-11-20", "repos": []}),
                encoding="utf-8",
            )
            fake_result = {
                "name": "avd-ops",
                "repo": "avd-ops/avd-ops",
                "layer": "front-door",
                "maturity": "pre-beta",
                "branch": "main",
                "tag": "platform-v2026.12.0",
                "publishedAt": "2026-12-23",
                "releaseUrl": "https://github.com/avd-ops/avd-ops/releases/tag/platform-v2026.12.0",
                "aheadBy": 0,
                "suggestedTag": "platform-v2026.12.0",
                "hasChangelog": False,
                "hasReleaseWorkflow": True,
            }
            with mock.patch.object(release_train, "inspect_repo", return_value=fake_result):
                rc = release_train.main(
                    [
                        "--repos-file",
                        str(repos_file),
                        "--manifest",
                        str(manifest_file),
                        "--force",
                        "--write-manifest",
                        "--platform-version",
                        "2026.12.0",
                    ]
                )
            self.assertEqual(rc, 0)
            written = json.loads(manifest_file.read_text(encoding="utf-8"))
            self.assertEqual(written["platformVersion"], "2026.12.0")
            self.assertEqual(written["releasedAt"], datetime.now(UTC).date().isoformat())

    def test_next_patch_tuesday_plus_7(self):
        self.assertEqual(next_patch_tuesday_plus_7(date(2026, 11, 17)), date(2026, 11, 17))
        self.assertEqual(next_patch_tuesday_plus_7(date(2026, 11, 20)), date(2026, 12, 15))

    def test_suggest_next_tag(self):
        self.assertEqual(suggest_next_tag(None), "v0.1.0")
        self.assertEqual(suggest_next_tag("v4.0.0"), "v4.1.0")
        self.assertEqual(suggest_next_tag("pe-v1.0.0"), "pe-v1.1.0")
        self.assertEqual(suggest_next_tag("v1.2.3-rc.1"), "v1.3.0")

    def test_render_report_includes_hash_and_rows(self):
        report = render_report(
            [
                {
                    "name": "avd-assess",
                    "maturity": "pre-beta",
                    "tag": "v4.0.0",
                    "aheadBy": 0,
                    "suggestedTag": "v4.0.0",
                    "hasChangelog": False,
                    "hasReleaseWorkflow": True,
                }
            ],
            "2026.11.0",
            "2026-11-17",
        )
        self.assertIn("platform-v2026.11.0", report)
        self.assertIn("avd-assess", report)
        self.assertIn("_unchanged_", report)
        self.assertIn("<!-- release-train-hash:", report)

    def test_load_lifecycle_states_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            lc_file = Path(tmp) / "lifecycle.json"
            lc_file.write_text(
                json.dumps(
                    {
                        "schema": "avd-ops-lifecycle/v1",
                        "repos": [
                            {"name": "avd-assess", "lifecycle": "active"},
                            {"name": "avd-landing-zone", "lifecycle": "maintenance"},
                            {"name": "avd-hcl", "lifecycle": "archived"},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(
                release_train.load_lifecycle_states(lc_file),
                {"avd-assess": "active", "avd-landing-zone": "maintenance", "avd-hcl": "archived"},
            )

            lc_file.write_text(json.dumps({"schema": "bad/v0", "repos": []}), encoding="utf-8")
            with self.assertRaises(ValueError):
                release_train.load_lifecycle_states(lc_file)

            lc_file.write_text(json.dumps({"schema": "avd-ops-lifecycle/v1", "repos": {}}), encoding="utf-8")
            with self.assertRaises(TypeError):
                release_train.load_lifecycle_states(lc_file)

    def test_inspect_repo_and_render_report_lifecycle_modes(self):
        def fake_get(path, token):
            if path.endswith("/releases/latest"):
                return {"tag_name": "v1.2.0", "published_at": "2026-12-01T00:00:00Z", "html_url": "https://example.test/r"}
            if "/compare/" in path:
                return {"ahead_by": 3}
            if "/contents/CHANGELOG.md" in path:
                return None
            if "/contents/.github/workflows" in path:
                return []
            return None

        entry = {"name": "avd-landing-zone", "repo": "avd-ops/avd-landing-zone", "branch": "master", "maturity": "proven"}
        with mock.patch.object(release_train, "github_get", side_effect=fake_get):
            active_res = release_train.inspect_repo(entry, None, lifecycle_state="active")
            maint_res = release_train.inspect_repo(entry, None, lifecycle_state="maintenance")
            dormant_res = release_train.inspect_repo(entry, None, lifecycle_state="dormant")

        self.assertEqual(active_res["suggestedTag"], "v1.3.0")
        self.assertEqual(maint_res["suggestedTag"], "v1.2.0")
        self.assertEqual(dormant_res["suggestedTag"], "v1.2.0")

        report = render_report(
            [
                {
                    "name": "avd-assess",
                    "maturity": "proven",
                    "lifecycle": "active",
                    "tag": "v4.0.0",
                    "aheadBy": 2,
                    "suggestedTag": "v4.1.0",
                    "hasChangelog": True,
                    "hasReleaseWorkflow": True,
                },
                {
                    "name": "avd-landing-zone",
                    "maturity": "proven",
                    "lifecycle": "maintenance",
                    "tag": None,
                    "aheadBy": None,
                    "suggestedTag": None,
                    "hasChangelog": False,
                    "hasReleaseWorkflow": False,
                },
                {
                    "name": "avd-liquidware",
                    "maturity": "pre-beta",
                    "lifecycle": "dormant",
                    "tag": None,
                    "aheadBy": None,
                    "suggestedTag": None,
                    "hasChangelog": False,
                    "hasReleaseWorkflow": False,
                },
            ],
            "2026.12.0",
            "2026-12-15",
        )
        self.assertIn("_maintenance (no routine minor)_", report)
        self.assertIn("_dormant (no routine minor)_", report)
        self.assertIn("**0** of 3.", report)

    def test_main_lifecycle_skips_archived_and_preserves_temp_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            repos_file = tmp_dir / "repos.json"
            manifest_file = tmp_dir / "platform-release.json"
            repos_file.write_text(
                json.dumps(
                    {
                        "repos": [
                            {"name": "avd-assess", "repo": "avd-ops/avd-assess", "layer": "assess", "maturity": "proven"},
                            {"name": "avd-landing-zone", "repo": "avd-ops/avd-landing-zone", "layer": "build", "maturity": "proven"},
                            {"name": "avd-hcl", "repo": "avd-ops/avd-hcl", "layer": "build", "maturity": "parked"},
                        ]
                    }
                ),
                encoding="utf-8",
            )

            # Missing or invalid explicit --lifecycle-file fails closed with exit 2
            self.assertEqual(
                release_train.main(["--repos-file", str(repos_file), "--lifecycle-file", str(tmp_dir / "missing.json"), "--force"]),
                2,
            )
            bad_lc = tmp_dir / "bad.json"
            bad_lc.write_text("{bad", encoding="utf-8")
            self.assertEqual(
                release_train.main(["--repos-file", str(repos_file), "--lifecycle-file", str(bad_lc), "--force"]),
                2,
            )

            inspected: list[tuple[str, str]] = []

            def fake_inspect(entry, token, lifecycle_state="active"):
                inspected.append((entry["name"], lifecycle_state))
                return {
                    "name": entry["name"],
                    "repo": entry["repo"],
                    "layer": entry.get("layer", ""),
                    "maturity": entry.get("maturity", ""),
                    "lifecycle": lifecycle_state,
                    "branch": "main",
                    "tag": "v1.0.0",
                    "publishedAt": "2026-12-01",
                    "releaseUrl": "https://example.test/r",
                    "aheadBy": 0,
                    "suggestedTag": "v1.0.0",
                    "hasChangelog": True,
                    "hasReleaseWorkflow": True,
                }

            # Temp --repos-file without adjacent lifecycle.json stays isolated (processes all 3 as active)
            with mock.patch.object(release_train, "inspect_repo", side_effect=fake_inspect):
                rc = release_train.main(
                    ["--repos-file", str(repos_file), "--manifest", str(manifest_file), "--force", "--dry-run"]
                )
            self.assertEqual(rc, 0)
            self.assertEqual(inspected, [("avd-assess", "active"), ("avd-landing-zone", "active"), ("avd-hcl", "active")])

            # With explicit --lifecycle-file: archived skipped, maintenance tagged, active normal
            lc_file = tmp_dir / "custom-lifecycle.json"
            lc_file.write_text(
                json.dumps(
                    {
                        "schema": "avd-ops-lifecycle/v1",
                        "repos": [
                            {"name": "avd-assess", "lifecycle": "active"},
                            {"name": "avd-landing-zone", "lifecycle": "maintenance"},
                            {"name": "avd-hcl", "lifecycle": "archived"},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            inspected.clear()
            with mock.patch.object(release_train, "inspect_repo", side_effect=fake_inspect):
                rc_lc = release_train.main(
                    [
                        "--repos-file",
                        str(repos_file),
                        "--lifecycle-file",
                        str(lc_file),
                        "--manifest",
                        str(manifest_file),
                        "--force",
                        "--write-manifest",
                    ]
                )
            self.assertEqual(rc_lc, 0)
            self.assertEqual(inspected, [("avd-assess", "active"), ("avd-landing-zone", "maintenance")])
            written = json.loads(manifest_file.read_text(encoding="utf-8"))
            self.assertEqual([r["name"] for r in written["repos"]], ["avd-assess", "avd-landing-zone"])

    def test_toolkit_component_tags_extracted_and_persisted(self):
        tags = release_train.extract_component_tags(
            [
                {"tag_name": "deploy/v1.2.1-legacy-bicep", "draft": False},
                {"tag_name": "standards/v4.3.1", "draft": False},
                {"tag_name": "standards/v4.3.0", "draft": False},
                {"tag_name": "benchmark/v0.2.0", "draft": True},
                {"tag_name": "benchmark/v0.1.0", "draft": False},
            ]
        )
        self.assertEqual(
            tags,
            {
                "standards": "standards/v4.3.1",
                "deploy": "deploy/v1.2.1-legacy-bicep",
                "benchmark": "benchmark/v0.1.0",
                "workbench": None,
            },
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            repos_file = tmp_dir / "repos.json"
            manifest_file = tmp_dir / "platform-release.json"
            repos_file.write_text(
                json.dumps({"repos": [{"name": "avd-toolkit", "repo": "avd-ops/avd-toolkit", "layer": "intelligence", "maturity": "proven"}]}),
                encoding="utf-8",
            )
            fake_result = {
                "name": "avd-toolkit",
                "repo": "avd-ops/avd-toolkit",
                "layer": "intelligence",
                "maturity": "proven",
                "lifecycle": "active",
                "branch": "main",
                "tag": None,
                "publishedAt": None,
                "releaseUrl": None,
                "aheadBy": None,
                "suggestedTag": "v0.1.0",
                "hasChangelog": True,
                "hasReleaseWorkflow": True,
                "components": tags,
            }
            with mock.patch.object(release_train, "inspect_repo", return_value=fake_result):
                rc = release_train.main(
                    ["--repos-file", str(repos_file), "--manifest", str(manifest_file), "--force", "--write-manifest"]
                )
            self.assertEqual(rc, 0)
            written = json.loads(manifest_file.read_text(encoding="utf-8"))
            self.assertEqual(written["repos"][0]["components"]["standards"], "standards/v4.3.1")
            self.assertIsNone(written["repos"][0]["components"]["workbench"])


if __name__ == "__main__":
    unittest.main()
