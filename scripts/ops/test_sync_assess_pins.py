"""Unit tests for scripts/ops/sync_assess_pins.py."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import sync_assess_pins


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _make_bundle(base: Path, *, version: str, commit: str, fact_bytes: bytes, schema_bytes: bytes, catalog_bytes: bytes) -> Path:
    bundle = base / "bundle"
    (bundle / "contracts" / "schemas").mkdir(parents=True, exist_ok=True)
    (bundle / "contracts" / "fact-register.json").write_bytes(fact_bytes)
    (bundle / "contracts" / "schemas" / "benchmark-result.schema.json").write_bytes(schema_bytes)
    (bundle / "contracts" / "schemas" / "check-catalog.schema.json").write_bytes(catalog_bytes)
    dp = {
        "version": version,
        "avdAssess": {"commit": commit},
        "resources": [
            {"name": "fact-register", "path": "contracts/fact-register.json"},
            {"name": "benchmark-result", "path": "contracts/schemas/benchmark-result.schema.json"},
            {"name": "check-catalog", "path": "contracts/schemas/check-catalog.schema.json"},
        ],
    }
    (bundle / "datapackage.json").write_text(json.dumps(dp, indent=2) + "\n", encoding="utf-8")
    return bundle


class SyncAssessPinsTests(unittest.TestCase):
    def test_syncs_all_three_pins_shapes_offline(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "consumer"
            root.mkdir()
            bundle = _make_bundle(
                Path(td),
                version="4.7.0",
                commit="a" * 40,
                fact_bytes=b'{"facts": [1, 2]}\n',
                schema_bytes=b'{"schema": "c25"}\n',
                catalog_bytes=b'{"schema": "c22"}\n',
            )
            dp_hash = _sha((bundle / "datapackage.json").read_bytes())

            # Shape 1: avd-current-state (files dict + manifest + vendored datapackage.json)
            s1_dir = root / "assess"
            s1_dir.mkdir()
            (s1_dir / "datapackage.json").write_bytes(b"{}\n")
            (s1_dir / "fact-register.json").write_bytes(b'{"facts": [1]}\n')
            (s1_dir / "PINS.json").write_text(
                json.dumps(
                    {
                        "source": "https://github.com/avd-ops/avd-assess",
                        "release": "v4.6.0",
                        "commit": "b" * 40,
                        "manifest": "0" * 64,
                        "files": {"fact-register.json": "0" * 64},
                    }
                ),
                encoding="utf-8",
            )

            # Shape 1b: manifest pinned to sibling assess/datapackage.json (no local datapackage.json created)
            s1b_dir = root / "contracts"
            s1b_dir.mkdir()
            (s1b_dir / "fact-register.json").write_bytes(b'{"facts": [1]}\n')
            (s1b_dir / "PINS.json").write_text(
                json.dumps(
                    {
                        "source": "https://github.com/avd-ops/avd-assess",
                        "release": "v4.6.0",
                        "commit": "b" * 40,
                        "manifest": "0" * 64,
                        "files": {"fact-register.json": "0" * 64},
                    }
                ),
                encoding="utf-8",
            )

            # Shape 2: avd-benchmark (hashes dict + pinnedAt)
            (root / "contracts" / "benchmark-result.schema.json").write_bytes(b'{"schema": "old"}\n')
            (root / "PINS.json").write_text(
                json.dumps(
                    {
                        "source": "https://github.com/avd-ops/avd-assess",
                        "release": "v4.6.0",
                        "commit": "b" * 40,
                        "pinnedAt": "2026-12-01",
                        "hashes": {"contracts/benchmark-result.schema.json": "0" * 64},
                    }
                ),
                encoding="utf-8",
            )

            # Shape 3: avd-landing-zone (sources.avd-assess with files list + top-level files hash map)
            lz_dir = root / "lz"
            lz_dir.mkdir()
            (lz_dir / "check-catalog.schema.json").write_bytes(b'{"schema": "old"}\n')
            (lz_dir / "PINS.json").write_text(
                json.dumps(
                    {
                        "sources": {
                            "avd-assess": {
                                "url": "https://github.com/avd-ops/avd-assess",
                                "commit": "b" * 40,
                                "files": ["schemas/check-catalog.schema.json"],
                            }
                        },
                        "files": {"schemas/check-catalog.schema.json": "0" * 64},
                    }
                ),
                encoding="utf-8",
            )

            # --check fails before sync
            self.assertEqual(
                sync_assess_pins.main(["--root", str(root), "--bundle-dir", str(bundle), "--check"]),
                1,
            )

            summary_path = Path(td) / "summary.json"
            self.assertEqual(
                sync_assess_pins.main(
                    ["--root", str(root), "--bundle-dir", str(bundle), "--json", str(summary_path)]
                ),
                0,
            )
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            self.assertTrue(summary["changed"])
            self.assertEqual(summary["bump"], "minor")
            self.assertEqual(summary["targetRelease"], "v4.7.0")

            # Verify Shape 1 updated bytes, manifest, and datapackage.json
            s1_pins = json.loads((s1_dir / "PINS.json").read_text(encoding="utf-8"))
            self.assertEqual(s1_pins["release"], "v4.7.0")
            self.assertEqual(s1_pins["commit"], "a" * 40)
            self.assertEqual(s1_pins["manifest"], dp_hash)
            self.assertEqual(s1_pins["files"]["fact-register.json"], _sha(b'{"facts": [1, 2]}\n'))
            self.assertEqual((s1_dir / "datapackage.json").read_bytes(), (bundle / "datapackage.json").read_bytes())

            # Verify Shape 1b updated manifest without creating spurious datapackage.json
            s1b_pins = json.loads((s1b_dir / "PINS.json").read_text(encoding="utf-8"))
            self.assertEqual(s1b_pins["manifest"], dp_hash)
            self.assertFalse((s1b_dir / "datapackage.json").exists())

            # Verify Shape 2 updated bytes and hash
            s2_pins = json.loads((root / "PINS.json").read_text(encoding="utf-8"))
            self.assertEqual(s2_pins["release"], "v4.7.0")
            self.assertEqual(s2_pins["hashes"]["contracts/benchmark-result.schema.json"], _sha(b'{"schema": "c25"}\n'))

            # Verify Shape 3 updated commit, top-level hash map, and bytes
            s3_pins = json.loads((lz_dir / "PINS.json").read_text(encoding="utf-8"))
            self.assertEqual(s3_pins["sources"]["avd-assess"]["commit"], "a" * 40)
            self.assertEqual(s3_pins["files"]["schemas/check-catalog.schema.json"], _sha(b'{"schema": "c22"}\n'))
            self.assertEqual((lz_dir / "check-catalog.schema.json").read_bytes(), b'{"schema": "c22"}\n')

            # --check passes after sync
            self.assertEqual(
                sync_assess_pins.main(["--root", str(root), "--bundle-dir", str(bundle), "--check"]),
                0,
            )

    def test_missing_pinned_file_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "consumer"
            root.mkdir()
            bundle = _make_bundle(
                Path(td),
                version="4.7.0",
                commit="a" * 40,
                fact_bytes=b"{}\n",
                schema_bytes=b"{}\n",
                catalog_bytes=b"{}\n",
            )
            (root / "PINS.json").write_text(
                json.dumps(
                    {
                        "source": "https://github.com/avd-ops/avd-assess",
                        "release": "v4.6.0",
                        "commit": "b" * 40,
                        "files": {"does-not-exist.json": "0" * 64},
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(FileNotFoundError):
                sync_assess_pins.main(["--root", str(root), "--bundle-dir", str(bundle)])

    def test_classify_bump(self) -> None:
        self.assertEqual(sync_assess_pins.classify_bump("v4.6.0", "v4.6.0"), "none")
        self.assertEqual(sync_assess_pins.classify_bump("v4.6.0", "v4.6.1"), "patch")
        self.assertEqual(sync_assess_pins.classify_bump("v4.6.0", "v4.7.0"), "minor")
        self.assertEqual(sync_assess_pins.classify_bump("v4.6.0", "v5.0.0"), "major")
        self.assertEqual(sync_assess_pins.classify_bump("standards/v5.14.0", "standards/v5.15.0"), "minor")
        self.assertTrue(sync_assess_pins.is_assess_source("https://github.com/avd-ops/avd-toolkit"))
        self.assertTrue(sync_assess_pins.is_assess_source("https://github.com/avd-ops/avd-toolkit/standards"))
        self.assertEqual(sync_assess_pins.ASSESS_REPO, "avd-ops/avd-toolkit")


if __name__ == "__main__":
    unittest.main()
