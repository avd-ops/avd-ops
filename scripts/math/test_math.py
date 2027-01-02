"""Offline unit tests for math/ catalog, schema, verifiers, and CONTENTS.md generator."""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

SCRIPTS_MATH = Path(__file__).resolve().parent
if str(SCRIPTS_MATH) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_MATH))

import build_math


class MathCatalogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = build_math.load_catalog()

    def test_catalog_schema_and_links_valid(self) -> None:
        errors = build_math.validate_catalog(self.catalog)
        self.assertEqual(errors, [], f"Catalog validation errors: {errors}")

    def test_published_verifiers_pass(self) -> None:
        errors = build_math.run_verifiers(self.catalog)
        self.assertEqual(errors, [], f"Verifier errors: {errors}")

    def test_contents_md_up_to_date(self) -> None:
        expected = build_math.render_contents_md(self.catalog)
        self.assertTrue(build_math.CONTENTS_PATH.is_file(), "math/CONTENTS.md missing")
        actual = build_math.CONTENTS_PATH.read_text(encoding="utf-8")
        self.assertEqual(actual, expected, "math/CONTENTS.md is stale; run scripts/math/build_math.py")

    def test_duplicate_id_rejected(self) -> None:
        broken = copy.deepcopy(self.catalog)
        dup = copy.deepcopy(broken["entries"][0])
        dup["slug"] = "999-duplicate-id-test"
        broken["entries"].append(dup)
        errors = build_math.validate_catalog(broken)
        self.assertTrue(any("duplicate id" in e for e in errors), f"Expected duplicate id error, got {errors}")

    def test_published_without_verifier_rejected(self) -> None:
        broken = copy.deepcopy(self.catalog)
        del broken["entries"][0]["verifier"]
        errors = build_math.validate_catalog(broken)
        self.assertTrue(errors, "Expected schema error when verified-numeric entry omits verifier")

        sketch = copy.deepcopy(self.catalog)
        sketch["entries"][0]["verificationTier"] = "proof-sketch"
        del sketch["entries"][0]["verifier"]
        sketch["entries"][0].pop("blogPost", None)
        sketch_errors = build_math.validate_catalog(sketch)
        self.assertEqual(sketch_errors, [], f"Published proof-sketch without verifier should pass: {sketch_errors}")

    def test_tier_and_path_hardening(self) -> None:
        # machine-checked-lean without .lean files must fail.
        lean_bad = copy.deepcopy(self.catalog)
        lean_bad["entries"][0]["verificationTier"] = "machine-checked-lean"
        errors = build_math.validate_catalog(lean_bad)
        self.assertTrue(any("lean" in e.lower() for e in errors), f"Expected lean error, got {errors}")

        # Planned entry claiming verified-numeric must fail (schema requires verifier; validator requires published).
        planned_idx = next(
            i for i, e in enumerate(self.catalog["entries"]) if e["status"] == "planned"
        )
        planned_slug = self.catalog["entries"][planned_idx]["slug"]
        planned_bad = copy.deepcopy(self.catalog)
        planned_bad["entries"][planned_idx]["verificationTier"] = "verified-numeric"
        errors = build_math.validate_catalog(planned_bad)
        self.assertTrue(
            any("verifier" in e or "published" in e for e in errors),
            f"Expected verifier/status error, got {errors}",
        )
        planned_with_ver = copy.deepcopy(planned_bad)
        planned_with_ver["entries"][planned_idx]["verifier"] = f"math/{planned_slug}/verify.py"
        errors = build_math.validate_catalog(planned_with_ver)
        self.assertTrue(any("published" in e for e in errors), f"Expected tier/status error, got {errors}")

        # Path traversal and absolute Windows path in linkedSpecs must fail.
        for bad_path in ("../README.md", "C:\\Windows\\win.ini", "/etc/passwd"):
            trav = copy.deepcopy(self.catalog)
            trav["entries"][0]["linkedSpecs"].append(bad_path)
            errors = build_math.validate_catalog(trav)
            self.assertTrue(errors, f"Expected error for unsafe path {bad_path!r}")

        # Mismatched dir vs slug must fail.
        mismatch = copy.deepcopy(self.catalog)
        mismatch["entries"][0]["dir"] = "math/999-mismatch"
        errors = build_math.validate_catalog(mismatch)
        self.assertTrue(any("must equal" in e for e in errors), f"Expected dir mismatch error, got {errors}")

        # CONTENTS.md must use LF-only line endings.
        raw_bytes = build_math.CONTENTS_PATH.read_bytes()
        self.assertNotIn(b"\r\n", raw_bytes, "math/CONTENTS.md contains CRLF line endings")


if __name__ == "__main__":
    unittest.main()
