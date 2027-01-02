"""Unit tests for scripts/ops/sbom.py."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import sbom


class SbomTests(unittest.TestCase):
    def test_generates_spdx_from_workflows_npm_python_and_terraform(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "LICENSE").write_text("MIT License\n", encoding="utf-8")
            wf_dir = root / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            (wf_dir / "ci.yml").write_text(
                "steps:\n"
                "  - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1\n"
                "  - uses: github/codeql-action/init@819595899d1cfe1cc8699600736abce75d59edb3 # v4.39.6\n"
                "  - uses: github/codeql-action/analyze@819595899d1cfe1cc8699600736abce75d59edb3 # v4.39.6\n",
                encoding="utf-8",
            )
            (root / "package-lock.json").write_text(
                json.dumps(
                    {
                        "name": "demo",
                        "lockfileVersion": 3,
                        "packages": {
                            "": {"name": "demo"},
                            "node_modules/marked": {
                                "version": "18.4.0",
                                "dev": True,
                                "license": "MIT",
                            },
                            "node_modules/@scope/pkg": {
                                "version": "1.2.3",
                                "license": "Apache-2.0",
                            },
                        },
                    }
                ),
                encoding="utf-8",
            )
            req_dir = root / "scripts" / "kb"
            req_dir.mkdir(parents=True)
            (req_dir / "requirements.txt").write_text(
                "PyYAML==6.0.4\njsonschema==4.26.0\n", encoding="utf-8"
            )
            (root / ".terraform.lock.hcl").write_text(
                'provider "registry.terraform.io/hashicorp/azurerm" {\n  version = "4.10.0"\n}\n',
                encoding="utf-8",
            )

            doc = sbom.build_sbom(
                root, repo_slug="avd-ops/demo", created="2026-12-13T00:00:00Z"
            )
            self.assertEqual(doc["spdxVersion"], "SPDX-2.3")
            purls = {
                ref["referenceLocator"]
                for pkg in doc["packages"]
                for ref in pkg.get("externalRefs", [])
                if ref.get("referenceType") == "purl"
            }
            self.assertIn("pkg:github/avd-ops/demo", purls)
            self.assertIn(
                "pkg:github/actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1",
                purls,
            )
            self.assertIn(
                "pkg:github/github/codeql-action@819595899d1cfe1cc8699600736abce75d59edb3",
                purls,
            )
            self.assertIn("pkg:npm/marked@18.4.0", purls)
            self.assertIn("pkg:npm/%40scope/pkg@1.2.3", purls)
            self.assertIn("pkg:pypi/pyyaml@6.0.4", purls)
            self.assertIn("pkg:pypi/jsonschema@4.26.0", purls)
            self.assertIn("pkg:terraform/hashicorp/azurerm@4.10.0", purls)
            # Deduplicates init + analyze from the same action repo & SHA
            self.assertEqual(
                sum(1 for p in doc["packages"] if p["name"] == "github/codeql-action"),
                1,
            )

    def test_check_detects_drift_and_passes_when_synced(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "requirements.txt").write_text("PyYAML==6.0.4\n", encoding="utf-8")
            self.assertEqual(
                sbom.main(["--root", str(root), "--repo", "avd-ops/demo", "--check"]), 1
            )
            self.assertEqual(
                sbom.main(["--root", str(root), "--repo", "avd-ops/demo"]), 0
            )
            self.assertEqual(
                sbom.main(["--root", str(root), "--repo", "avd-ops/demo", "--check"]), 0
            )
            (root / "requirements.txt").write_text("PyYAML==6.0.5\n", encoding="utf-8")
            self.assertEqual(
                sbom.main(["--root", str(root), "--repo", "avd-ops/demo", "--check"]), 1
            )

    def test_actions_only_drift_warns_by_default_and_fails_when_strict(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            wf_dir = root / ".github" / "workflows"
            wf_dir.mkdir(parents=True)
            (root / "requirements.txt").write_text("PyYAML==6.0.4\n", encoding="utf-8")
            (wf_dir / "ci.yml").write_text(
                "steps:\n"
                "  - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1\n",
                encoding="utf-8",
            )
            self.assertEqual(
                sbom.main(["--root", str(root), "--repo", "avd-ops/demo"]), 0
            )
            # Change only GitHub Action SHA: default --check warns and passes; --strict-actions fails
            (wf_dir / "ci.yml").write_text(
                "steps:\n"
                "  - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4.4.0\n",
                encoding="utf-8",
            )
            self.assertEqual(
                sbom.main(["--root", str(root), "--repo", "avd-ops/demo", "--check"]), 0
            )
            self.assertEqual(
                sbom.main(
                    [
                        "--root",
                        str(root),
                        "--repo",
                        "avd-ops/demo",
                        "--check",
                        "--strict-actions",
                    ]
                ),
                1,
            )
            # Changing runtime manifest still fails even without --strict-actions
            (root / "requirements.txt").write_text("PyYAML==6.0.5\n", encoding="utf-8")
            self.assertEqual(
                sbom.main(["--root", str(root), "--repo", "avd-ops/demo", "--check"]), 1
            )

    def test_runtime_dependency_wins_over_dev_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dev_dir = root / "a-dev"
            dev_dir.mkdir()
            (dev_dir / "requirements-dev.txt").write_text(
                "jsonschema==4.26.0\npytest==9.2.0\n", encoding="utf-8"
            )
            rt_dir = root / "z-runtime"
            rt_dir.mkdir()
            (rt_dir / "requirements.txt").write_text(
                "jsonschema==4.26.0\n", encoding="utf-8"
            )
            doc = sbom.build_sbom(
                root, repo_slug="avd-ops/demo", created="2026-12-13T00:00:00Z"
            )
            rels = {
                r["spdxElementId"]: r["relationshipType"]
                for r in doc["relationships"]
            }
            self.assertEqual(
                rels["SPDXRef-Package-pypi-jsonschema-4.26.0"], "DEPENDS_ON"
            )
            self.assertEqual(
                rels["SPDXRef-Package-pypi-pytest-9.2.0"], "BUILD_DEPENDENCY_OF"
            )

    def test_skips_avd_ops_tools_checkout_directory(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "requirements.txt").write_text("PyYAML==6.0.5\n", encoding="utf-8")
            self.assertEqual(
                sbom.main(["--root", str(root), "--repo", "avd-ops/demo"]), 0
            )
            tools_req = (
                root
                / ".avd-ops-tools"
                / "scripts"
                / "ops"
                / "requirements-dev-pip-audit.txt"
            )
            tools_req.parent.mkdir(parents=True)
            tools_req.write_text("pip-audit==2.10.1\n", encoding="utf-8")
            self.assertEqual(
                sbom.main(["--root", str(root), "--repo", "avd-ops/demo", "--check"]),
                0,
            )
            doc = sbom.build_sbom(
                root, repo_slug="avd-ops/demo", created="2026-12-13T00:00:00Z"
            )
            purls = {
                ref["referenceLocator"]
                for pkg in doc["packages"]
                for ref in pkg.get("externalRefs", [])
                if ref.get("referenceType") == "purl"
            }
            self.assertNotIn("pkg:pypi/pip-audit@2.10.1", purls)


if __name__ == "__main__":
    unittest.main()
