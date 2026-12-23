"""Offline validation tests for the multi-thesis registry (docs/thesis/theses.yaml)."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
THESIS_DIR = ROOT / "docs" / "thesis"
REGISTRY = THESIS_DIR / "theses.yaml"

VALID_STATUSES = {
    "proposed",
    "pre-registered",
    "active",
    "supported",
    "partially-supported",
    "falsified",
}
REQUIRED_KEYS = ("id", "title", "domain", "status", "file", "hypotheses")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ThesesRegistryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))

    def test_schema_and_non_empty_list(self) -> None:
        self.assertIsInstance(self.data, dict)
        self.assertEqual(self.data.get("schema"), "avd-ops-theses/v1")
        theses = self.data.get("theses")
        self.assertIsInstance(theses, list)
        self.assertGreater(len(theses), 0)

    def test_unique_ids_and_required_theses_present(self) -> None:
        ids = [entry.get("id") for entry in self.data["theses"]]
        self.assertEqual(len(ids), len(set(ids)), f"Duplicate thesis IDs: {ids}")
        for required_id in ("T1", "T2", "T3", "T4", "T5", "T6"):
            self.assertIn(required_id, ids)

    def test_entries_have_valid_fields_and_existing_files(self) -> None:
        for entry in self.data["theses"]:
            tid = entry.get("id", "<unknown>")
            for key in REQUIRED_KEYS:
                self.assertIn(key, entry, f"{tid} missing required key {key!r}")
                self.assertTrue(entry[key], f"{tid} has empty required key {key!r}")
            self.assertIn(entry["status"], VALID_STATUSES, f"{tid} invalid status {entry['status']!r}")
            self.assertIsInstance(entry["hypotheses"], list)
            self.assertTrue((THESIS_DIR / entry["file"]).is_file(), f"{tid} missing file {entry['file']!r}")
            if entry.get("protocol"):
                self.assertTrue(
                    (THESIS_DIR / entry["protocol"]).is_file(),
                    f"{tid} missing protocol {entry['protocol']!r}",
                )
            if entry.get("adr"):
                self.assertTrue(
                    (ROOT / entry["adr"]).is_file(),
                    f"{tid} missing adr {entry['adr']!r}",
                )
            if entry["status"] == "pre-registered":
                locked = entry.get("lockedDate")
                self.assertIsInstance(locked, str, f"{tid} pre-registered thesis requires lockedDate")
                self.assertRegex(locked, DATE_RE, f"{tid} lockedDate must be YYYY-MM-DD")


if __name__ == "__main__":
    unittest.main()
