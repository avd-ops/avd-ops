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


if __name__ == "__main__":
    unittest.main()
