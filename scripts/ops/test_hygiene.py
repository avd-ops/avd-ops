"""Unit tests for scripts/ops/check_hygiene.py."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import check_hygiene


class TestCheckHygiene(unittest.TestCase):
    def test_valid_utf8_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("Clean UTF-8 \u2014 middle dot \u00b7 ok.\n", encoding="utf-8")
            rc = check_hygiene.main(["--root", str(root)])
            self.assertEqual(rc, 0)

    def test_invalid_utf8_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "bad.md").write_bytes(b"hello \xff\xfe world\n")
            count, findings = check_hygiene.check_encoding(root, [])
            self.assertEqual(count, 1)
            self.assertTrue(any("invalid UTF-8" in f for f in findings))

    def test_mojibake_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bad_emdash = "\u00e2\u20ac\u201d"
            bad_middot = "\u00c2\u00b7"
            (root / "notes.md").write_text(
                f"line one {bad_emdash} here\nline two {bad_middot} there\n",
                encoding="utf-8",
            )
            _, findings = check_hygiene.check_encoding(root, [])
            self.assertEqual(len(findings), 2)
            self.assertIn("notes.md:1: em-dash mojibake", findings)
            self.assertIn("notes.md:2: middle-dot mojibake", findings)

    def test_skip_paths_excludes_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sub = root / "vendor"
            sub.mkdir()
            (sub / "skip.md").write_text("\u00e2\u20ac\u201d\n", encoding="utf-8")
            (root / "ok.md").write_text("clean\n", encoding="utf-8")
            count, findings = check_hygiene.check_encoding(root, ["vendor"])
            self.assertEqual(count, 1)
            self.assertEqual(findings, [])

    def test_report_files_pass_and_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = root / "sample.html"
            good.write_text(
                "<footer>Version 1.0 | 2026-12-19T12:00:00Z | PowerShell Core 7.4 | CloudShell | Report Complete</footer>\n",
                encoding="utf-8",
            )
            count, findings = check_hygiene.check_reports(root, ["sample.html"])
            self.assertEqual(count, 1)
            self.assertEqual(findings, [])

            bad = root / "incomplete.html"
            bad.write_text("<p>No footer here.</p>\n", encoding="utf-8")
            _, bad_findings = check_hygiene.check_reports(root, ["incomplete.html"])
            self.assertEqual(len(bad_findings), 4)

            _, missing_findings = check_hygiene.check_reports(root, ["does-not-exist-*.html"])
            self.assertEqual(len(missing_findings), 1)
            self.assertIn("matched zero files", missing_findings[0])

    def test_notice_files_pass_and_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ok.md").write_text(
                "Community research project. Use at your own risk. No warranty.\n",
                encoding="utf-8",
            )
            (root / "bad.md").write_text("# Missing notice\n", encoding="utf-8")

            count, ok_findings = check_hygiene.check_notices(root, ["ok.md"])
            self.assertEqual(count, 1)
            self.assertEqual(ok_findings, [])

            _, bad_findings = check_hygiene.check_notices(root, ["bad.md"])
            self.assertEqual(len(bad_findings), 1)


if __name__ == "__main__":
    unittest.main()
