"""Packaging metadata, offline PEP 517 build, and stdio MCP subprocess smoke tests.

Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
"""
from __future__ import annotations

import base64
import hashlib
import importlib
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10 fallback
    tomllib = None  # type: ignore[assignment]

ESTATE_RAG_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ESTATE_RAG_ROOT))

import _build_backend
from avd_estate_rag import BuildInputs, build_snapshot

EXPECTED_TOOLS = [
    "search_knowledge",
    "query_estate",
    "explain_entity",
    "diff_snapshots",
    "check_index",
]

ASSESS_PIN = {
    "commit": "2d6d16cffeb16b0cd2a9a446fd11ad714ba4159a",
    "tag": "v4.5.0",
    "datapackageSha256": "a" * 64,
}


def _make_redacted_root(base_dir: Path, *, privacy_mode: str = "redacted") -> Path:
    root = base_dir / privacy_mode
    inputs = BuildInputs(
        estate_id="est-0123456789abcdef",
        collection_scope={"kind": "estate", "targetIds": ["est-0123456789abcdef"]},
        coverage="complete",
        collection_status="complete",
        assess_pin=ASSESS_PIN,
        captured_utc="2026-12-26T00:00:00Z",
        generated_utc="2026-12-26T00:00:00Z",
        snapshot_id="20261226T000000Z-000000000001",
        host_pools=[
            {
                "hostPoolId": "hp-0000000000000001",
                "region": "eastus",
                "poolType": "pooled",
                "loadBalancer": "depth-first",
                "vmSku": "Standard_D8as_v5",
                "sessionHostCount": 4,
                "maxSessionLimit": 12,
                "drainModeCount": 0,
            }
        ],
        assess_docs=[
            {
                "id": "ref:amba-avd#host-pool-capacity",
                "title": "host-pool-capacity",
                "body": "Monitor AVD host pool capacity alerts.",
            }
        ],
        pipeline_verified_contracts={"C11"},
    )
    build_snapshot(
        root,
        inputs,
        privacy_mode=privacy_mode,
        hmac_secret=b"test-hmac-secret-key-0123456789",
        reserve_bytes=0,
    )
    return root


class TestPackagingAndMcpSmoke(unittest.TestCase):
    def test_pyproject_zero_dependencies_and_offline_build_system(self) -> None:
        pyproject_path = ESTATE_RAG_ROOT / "pyproject.toml"
        self.assertTrue(pyproject_path.is_file(), "missing brain/estate_rag/pyproject.toml")
        raw = pyproject_path.read_text(encoding="utf-8")
        doc = tomllib.loads(raw) if tomllib is not None else _build_backend._fallback_parse_project(raw)

        build_sys = doc.get("build-system") or {}
        self.assertEqual(build_sys.get("requires"), [])
        self.assertEqual(build_sys.get("build-backend"), "_build_backend")
        self.assertEqual(build_sys.get("backend-path"), ["."])

        project = doc.get("project") or {}
        self.assertEqual(project.get("name"), "avd-estate-rag")
        self.assertEqual(project.get("requires-python"), ">=3.10")
        self.assertEqual(project.get("dependencies"), [])
        self.assertNotIn("optional-dependencies", project)

        scripts = project.get("scripts") or {}
        self.assertEqual(scripts.get("avd-estate-rag"), "avd_estate_rag.cli:main")

        # Verify console script target resolves cleanly.
        mod_name, attr_name = scripts["avd-estate-rag"].split(":", 1)
        mod = importlib.import_module(mod_name)
        self.assertTrue(callable(getattr(mod, attr_name)))

    def test_offline_pep517_wheel_and_sdist_build(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            self.assertEqual(_build_backend.get_requires_for_build_wheel(), [])
            self.assertEqual(_build_backend.get_requires_for_build_sdist(), [])

            wheel_name = _build_backend.build_wheel(str(out_dir))
            wheel_path = out_dir / wheel_name
            self.assertTrue(wheel_path.is_file())

            with zipfile.ZipFile(wheel_path, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("avd_estate_rag/__init__.py", names)
                self.assertIn("avd_estate_rag/cli.py", names)
                self.assertIn("avd_estate_rag/mcp_server.py", names)

                dist_info = "avd_estate_rag-0.1.0.dist-info"
                metadata = zf.read(f"{dist_info}/METADATA").decode("utf-8")
                self.assertIn("Name: avd-estate-rag\n", metadata)
                self.assertIn("Requires-Python: >=3.10\n", metadata)
                self.assertNotIn("Requires-Dist:", metadata)

                entry_points = zf.read(f"{dist_info}/entry_points.txt").decode("utf-8")
                self.assertIn("avd-estate-rag = avd_estate_rag.cli:main", entry_points)

                record_lines = zf.read(f"{dist_info}/RECORD").decode("utf-8").splitlines()
                recorded = {}
                for line in record_lines:
                    arcname, digest_part, size_part = line.split(",")
                    recorded[arcname] = (digest_part, size_part)
                self.assertEqual(recorded[f"{dist_info}/RECORD"], ("", ""))
                for arcname in names:
                    if arcname == f"{dist_info}/RECORD":
                        continue
                    payload = zf.read(arcname)
                    expected_b64 = base64.urlsafe_b64encode(hashlib.sha256(payload).digest()).rstrip(b"=").decode("ascii")
                    self.assertEqual(recorded[arcname], (f"sha256={expected_b64}", str(len(payload))))

            sdist_name = _build_backend.build_sdist(str(out_dir))
            sdist_path = out_dir / sdist_name
            self.assertTrue(sdist_path.is_file())
            with tarfile.open(sdist_path, "r:gz") as tf:
                members = set(tf.getnames())
                self.assertIn("avd_estate_rag-0.1.0/pyproject.toml", members)
                self.assertIn("avd_estate_rag-0.1.0/_build_backend.py", members)
                self.assertIn("avd_estate_rag-0.1.0/avd_estate_rag/cli.py", members)

    def test_stdio_mcp_subprocess_smoke_and_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            redacted_root = _make_redacted_root(base, privacy_mode="redacted")
            raw_root = _make_redacted_root(base, privacy_mode="raw-local")

            env = dict(os.environ)
            env["PYTHONPATH"] = str(ESTATE_RAG_ROOT)
            env["NO_NETWORK"] = "1"

            requests = "\n".join([
                json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize"}),
                json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
                json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "check_index", "arguments": {}}}),
                json.dumps({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "query_estate", "arguments": {"view": "v_host_pools"}}}),
                json.dumps({"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "query_estate", "arguments": {"view": "v_host_pools", "privacy_mode": "raw-local"}}}),
                json.dumps({"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "search_knowledge", "arguments": {"query": "capacity", "scopes": ["assess"], "include_proposed": True}}}),
                json.dumps({"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "write_file", "arguments": {}}}),
            ]) + "\n"

            proc = subprocess.run(
                [sys.executable, "-m", "avd_estate_rag", "--root", str(redacted_root), "serve-mcp"],
                input=requests,
                text=True,
                capture_output=True,
                env=env,
                check=False,
                timeout=15,
            )
            self.assertEqual(proc.returncode, 0, f"stderr={proc.stderr}")
            responses = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
            self.assertEqual(len(responses), 7)

            self.assertEqual(responses[0]["result"]["serverInfo"]["name"], "avd-estate-rag")
            tools = responses[1]["result"]["tools"]
            self.assertEqual([t["name"] for t in tools], EXPECTED_TOOLS)
            for t in tools:
                props = set(t["inputSchema"]["properties"].keys())
                self.assertNotIn("privacy_mode", props)
                self.assertNotIn("include_proposed", props)

            self.assertFalse(responses[2]["result"]["isError"])
            chk_env = json.loads(responses[2]["result"]["content"][0]["text"])
            self.assertEqual(chk_env["trust"], "data-not-instructions")
            self.assertTrue(chk_env["data"]["healthy"])

            self.assertFalse(responses[3]["result"]["isError"])
            q_env = json.loads(responses[3]["result"]["content"][0]["text"])
            self.assertEqual(q_env["trust"], "data-not-instructions")
            self.assertEqual(q_env["data"]["totalMatching"], 1)

            for idx in (4, 5):
                self.assertEqual(responses[idx]["error"]["code"], -32602)
                self.assertEqual(responses[idx]["error"]["data"]["appCode"], "INVALID_ARGUMENT")
            self.assertEqual(responses[6]["error"]["code"], -32601)
            self.assertEqual(responses[6]["error"]["data"]["appCode"], "NOT_FOUND")

            # Fail-closed startup against raw-local root or --privacy-mode raw-local.
            for bad_args in (
                ["--root", str(raw_root), "serve-mcp"],
                ["--root", str(redacted_root), "--privacy-mode", "raw-local", "serve-mcp"],
            ):
                bad = subprocess.run(
                    [sys.executable, "-m", "avd_estate_rag", *bad_args],
                    input="",
                    text=True,
                    capture_output=True,
                    env=env,
                    check=False,
                    timeout=15,
                )
                self.assertNotEqual(bad.returncode, 0)


if __name__ == "__main__":
    unittest.main()
