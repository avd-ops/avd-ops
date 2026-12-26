"""Hardening, concurrency, provenance, MCP, refresh, leak-check parity, and RSS tests (spec 9.2).

Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
"""
from __future__ import annotations

import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import tracemalloc
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "estate_rag"))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_kb_leaks
from avd_estate_rag import (
    BuildInputs,
    C36Error,
    RefreshBudgets,
    build_snapshot,
    check_index,
    explain_entity,
    prune_snapshots,
    query_estate,
    refresh_snapshot,
    run_preflight,
    run_stdio_server,
    search_knowledge,
)
from avd_estate_rag._c36_validators import parse_json_strict
from avd_estate_rag.cli import main as cli_main
from avd_estate_rag.indexer import is_proposed_path, read_vault_git_blob
from avd_estate_rag.mcp_server import (
    MAX_STDIO_LINE_BYTES,
    TOOL_DEFINITIONS,
    handle_jsonrpc_request,
)
from avd_estate_rag.security import (
    assert_isolated_roots,
    reject_unsafe_root_string,
    validate_card_filename,
    validate_entity_id,
    verify_raw_local_unlock,
)
from avd_estate_rag.storage import (
    acquire_reader_lease,
    acquire_write_lock,
    open_readonly_sqlite,
    read_current_pointer,
    reconcile_orphans,
)

ASSESS_PIN = {
    "commit": "2d6d16cffeb16b0cd2a9a446fd11ad714ba4159a",
    "tag": "v4.5.0",
    "datapackageSha256": "a" * 64,
}
ESTATE_ID = "est-0123456789abcdef"


def _simple_inputs(sid: str, *, coverage: str = "complete", status: str = "complete", hp_count: int = 2) -> BuildInputs:
    pools = [
        {
            "hostPoolId": f"hp-{i:016x}",
            "region": "eastus",
            "poolType": "pooled",
            "loadBalancer": "depth-first",
            "vmSku": "Standard_D8as_v5",
            "sessionHostCount": 4 + i,
            "maxSessionLimit": 12,
            "drainModeCount": 0,
        }
        for i in range(1, hp_count + 1)
    ]
    return BuildInputs(
        estate_id=ESTATE_ID,
        collection_scope={"kind": "estate" if coverage == "complete" else "host-pool", "targetIds": [ESTATE_ID] if coverage == "complete" else [pools[0]["hostPoolId"]]},
        coverage=coverage,
        collection_status=status,
        assess_pin=ASSESS_PIN,
        captured_utc="2026-12-22T16:00:00Z",
        generated_utc="2026-12-22T16:00:00Z",
        snapshot_id=sid,
        host_pools=pools,
        vault_records=[
            {
                "recordId": "dec-101",
                "contract": "vault-c18",
                "recordType": "decision",
                "entityId": pools[0]["hostPoolId"],
                "status": "accepted",
                "provenance": "approved",
                "gitBlobVerified": True,
                "sourcePath": "approved/dec-101.md",
                "bodyMd": "Scaling plan policy decision for pooled desktop hosts.",
            }
        ],
        assess_docs=[
            {"id": "ref:amba-avd#host-pool-capacity", "title": "host-pool-capacity", "body": "Monitor host pool capacity alerts."}
        ],
        pipeline_verified_contracts={"C11"},
    )


class TestHardening92(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "redacted"
        self.mac_key = b"mac-key-0123456789abcdef01234567"
        self.hmac_secret = b"hmac-sec-0123456789abcdef0123456"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_preflight_and_linear_fallback(self) -> None:
        build_snapshot(self.root, _simple_inputs("20261222T160000Z-000000000001"), mac_key=self.mac_key, hmac_secret=self.hmac_secret, reserve_bytes=0)
        pf = run_preflight(self.root, "redacted")
        self.assertTrue(pf["fts5Available"])
        self.assertTrue(pf["sentinelOk"])
        self.assertTrue(pf["atomicRenameOk"])

        # FTS5 unavailable returns error without flag.
        err = search_knowledge(self.root, "scaling", ["vault"], force_fts5_unavailable=True, mac_key=self.mac_key)
        self.assertEqual(err["status"], "error")
        self.assertEqual(err["errorCode"], "FTS5_UNAVAILABLE")

        # Explicit linear fallback returns degraded + coverage across all 3 scopes.
        deg = search_knowledge(
            self.root, "capacity", ["assess", "vault", "cards"],
            force_fts5_unavailable=True, allow_linear_fallback=True, mac_key=self.mac_key,
        )
        self.assertEqual(deg["status"], "degraded")
        self.assertEqual(deg["engineTier"], "tier-0-linear")
        self.assertIn("coverage", deg["data"])
        self.assertTrue(deg["data"]["coverage"]["exhaustive"])

    def test_crash_recovery_mac_tamper_and_partial_isolation(self) -> None:
        s1 = build_snapshot(self.root, _simple_inputs("20261222T160000Z-000000000001"), mac_key=self.mac_key, hmac_secret=self.hmac_secret, reserve_bytes=0)
        # Partial snapshot must NOT replace complete current.json.
        build_snapshot(self.root, _simple_inputs("20261222T161000Z-000000000002", coverage="partial", status="truncated"), mac_key=self.mac_key, hmac_secret=self.hmac_secret, reserve_bytes=0)
        cur = read_current_pointer(self.root, mac_key=self.mac_key)
        self.assertEqual(cur["snapshotId"], s1["manifest"]["snapshotId"])

        # Orphan .staging-* dir cleaned on write-lock startup recovery.
        orphan = self.root / ".staging-deadbeef"
        orphan.mkdir()
        cleaned = reconcile_orphans(self.root)
        self.assertIn(".staging-deadbeef", cleaned)
        self.assertFalse(orphan.exists())

        # MAC tamper rejected cleanly.
        cur_path = self.root / "current.json"
        data = json.loads(cur_path.read_text(encoding="utf-8"))
        data["generation"] = 999
        cur_path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(C36Error):
            read_current_pointer(self.root, mac_key=self.mac_key)

    def test_leases_and_prune_decision_0016(self) -> None:
        build_snapshot(self.root, _simple_inputs("20261222T160000Z-000000000001"), mac_key=self.mac_key, hmac_secret=self.hmac_secret, reserve_bytes=0)
        with acquire_reader_lease(self.root, ttl_seconds=60) as lease_file:
            payload = json.loads(lease_file.read_text(encoding="utf-8"))
            self.assertEqual(set(payload.keys()), {"uuid", "expiresUtc"})
            # Build second snapshot; prune with active lease defers deletion.
            build_snapshot(self.root, _simple_inputs("20261222T160500Z-000000000002"), mac_key=self.mac_key, hmac_secret=self.hmac_secret, reserve_bytes=0)
            p_def = prune_snapshots(self.root, keep_snapshots=1, mac_key=self.mac_key)
            self.assertTrue(p_def["deferred"])

        # After lease ends, prune removes old snapshot while keeping active/last copy.
        p_ok = prune_snapshots(self.root, keep_snapshots=1, mac_key=self.mac_key)
        self.assertEqual(p_ok["retainedCount"], 1)
        # Pruning again with keep_snapshots=0 NEVER deletes the last copy (Decision 0016).
        p_last = prune_snapshots(self.root, keep_snapshots=0, mac_key=self.mac_key)
        self.assertEqual(p_last["retainedCount"], 1)

    def test_sqlite_authorizer_blocks_writes_pragma_attach_recursive(self) -> None:
        s1 = build_snapshot(self.root, _simple_inputs("20261222T160000Z-000000000001"), mac_key=self.mac_key, hmac_secret=self.hmac_secret, reserve_bytes=0)
        db = Path(s1["snapshotDir"]) / "estate.sqlite"
        conn = open_readonly_sqlite(db, expected_mode="redacted", expected_sha256=s1["manifest"]["dbSha256"])
        try:
            for forbidden in (
                "ATTACH DATABASE ':memory:' AS x",
                "PRAGMA user_version",
                "DELETE FROM meta",
                "WITH RECURSIVE r(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM r WHERE x<3) SELECT * FROM r",
            ):
                with self.assertRaises(sqlite3.DatabaseError, msg=f"Should deny: {forbidden}"):
                    conn.execute(forbidden).fetchall()
        finally:
            conn.close()

    def test_fts5_injection_and_ast_fuzzing(self) -> None:
        build_snapshot(self.root, _simple_inputs("20261222T160000Z-000000000001"), mac_key=self.mac_key, hmac_secret=self.hmac_secret, reserve_bytes=0)
        # Column filter injection attempt is tokenized as literal text, never escapes WHERE clause.
        inj = search_knowledge(self.root, 'provenance:proposed OR "dec-101"', ["vault"], mac_key=self.mac_key)
        self.assertEqual(inj["status"], "ok")
        for hit in inj["data"]["hits"]:
            self.assertNotIn("proposed", hit["provenanceTiers"])

        # AST fuzzing & duplicate keys rejected.
        with self.assertRaises(ValueError):
            parse_json_strict('{"a": 1, "a": 2}')
        with self.assertRaises(ValueError):
            parse_json_strict('{"x": NaN}')
        bad_q = query_estate(self.root, "v_host_pools", {"column": "sessionHostCount", "op": "eq", "value": True}, mac_key=self.mac_key)
        self.assertEqual(bad_q["status"], "error")
        self.assertEqual(bad_q["errorCode"], "REQUEST_TOO_LARGE")

        big_q = search_knowledge(self.root, "a" * 600, ["vault"], mac_key=self.mac_key)
        self.assertEqual(big_q["errorCode"], "REQUEST_TOO_LARGE")

    def test_filesystem_and_raw_local_unlock_hardening(self) -> None:
        for bad_id in ("../escape", "hp/abc", "CON", "hp-abc.", "hp-abc\x00"):
            with self.assertRaises(C36Error):
                validate_entity_id(bad_id)
        with self.assertRaises(C36Error):
            validate_card_filename("NUL")
        with self.assertRaises(C36Error):
            reject_unsafe_root_string(r"\\server\share\idx")
        with self.assertRaises(C36Error):
            reject_unsafe_root_string(r"\\?\C:\idx")
        with self.assertRaises(C36Error):
            assert_isolated_roots(self.root, self.root / "raw-local")
        self.assertTrue(is_proposed_path("Vault/Proposed/note.md"))
        self.assertTrue(is_proposed_path("docs\\PROPOSED\\ep.md"))
        with self.assertRaises(C36Error):
            verify_raw_local_unlock(None)

    def test_git_blob_provenance(self) -> None:
        repo = Path(self.tmp.name) / "vault_repo"
        repo.mkdir()
        subprocess.run(["git", "-C", str(repo), "init", "-b", "main"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "ci@contoso.com"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "CI"], check=True, capture_output=True)
        (repo / "approved").mkdir()
        (repo / "approved" / "dec-1.md").write_text("Approved decision\n", encoding="utf-8")
        (repo / "proposed").mkdir()
        (repo / "proposed" / "ep-1.md").write_text("Unreviewed episode\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True)
        sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

        ok = read_vault_git_blob(repo, "approved/dec-1.md", sha, trusted_ref="main")
        self.assertEqual(ok["provenance"], "approved")
        self.assertEqual(ok["source_commit"], sha)
        self.assertTrue(ok["blob_sha"])

        bad = read_vault_git_blob(repo, "proposed/ep-1.md", sha, trusted_ref="main")
        self.assertEqual(bad["provenance"], "proposed")

    def test_budgeted_refresh_guards(self) -> None:
        with self.assertRaises(C36Error):
            refresh_snapshot(
                self.root,
                scope={"kind": "estate", "targetIds": [ESTATE_ID]},
                estate_id=ESTATE_ID,
                assess_pin=ASSESS_PIN,
                arg_fetcher=lambda s: {},
                kql_fetcher=lambda s, p, h: {},
                budgets=RefreshBudgets(table_plan="Basic", allow_paid_scan=False),
                mac_key=self.mac_key,
            )
        res = refresh_snapshot(
            self.root,
            scope={"kind": "estate", "targetIds": [ESTATE_ID]},
            estate_id=ESTATE_ID,
            assess_pin=ASSESS_PIN,
            arg_fetcher=lambda s: {"hostPools": _simple_inputs("20261222T160000Z-000000000001").host_pools, "truncated": True},
            kql_fetcher=lambda s, p, h: {"benchmarks": [], "sampled": True},
            budgets=RefreshBudgets(force=True, lookback_hours=24),
            mac_key=self.mac_key,
            hmac_secret=self.hmac_secret,
            reserve_bytes=0,
        )
        self.assertEqual(res["refreshStats"]["collectionStatus"], "truncated")
        self.assertEqual(res["state"], "sealed")

    def test_stdio_mcp_redacted_lock_and_no_escalation(self) -> None:
        s1_id = "20261222T160000Z-000000000001"
        s2_id = "20261222T161000Z-000000000002"
        build_snapshot(self.root, _simple_inputs(s1_id), mac_key=self.mac_key, hmac_secret=self.hmac_secret, reserve_bytes=0)
        build_snapshot(self.root, _simple_inputs(s2_id), mac_key=self.mac_key, hmac_secret=self.hmac_secret, reserve_bytes=0)
        # No tool schema may expose privacy_mode or include_proposed.
        for tool in TOOL_DEFINITIONS:
            props = set(tool["inputSchema"]["properties"].keys())
            self.assertNotIn("privacy_mode", props)
            self.assertNotIn("include_proposed", props)

        # Calling with escalation arg is rejected with JSON-RPC -32602 + INVALID_ARGUMENT.
        esc = handle_jsonrpc_request(
            self.root,
            {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "query_estate", "arguments": {"view": "v_host_pools", "privacy_mode": "raw-local"}}},
            mac_key=self.mac_key,
        )
        self.assertIn("error", esc)
        self.assertEqual(esc["error"]["code"], -32602)
        self.assertEqual(esc["error"]["data"]["appCode"], "INVALID_ARGUMENT")

        # Non-dict or malformed JSON-RPC envelope -> numeric -32600 Invalid Request.
        for bad_msg in (
            "hello",
            [],
            42,
            {"jsonrpc": "1.0", "id": 1, "method": "ping"},
            {"jsonrpc": "2.0", "id": True, "method": 123},
        ):
            resp = handle_jsonrpc_request(self.root, bad_msg, mac_key=self.mac_key)
            self.assertIs(type(resp["error"]["code"]), int)
            self.assertEqual(resp["error"]["code"], -32600)
            self.assertEqual(resp["error"]["data"]["appCode"], "INVALID_REQUEST")
            if isinstance(bad_msg, dict) and bad_msg.get("id") is True:
                self.assertIsNone(resp["id"])

        # Non-dict params / non-dict arguments (no `or {}` coercion) -> -32602 Invalid params.
        for bad_call in (
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": None},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": []},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "check_index"}},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "check_index", "arguments": None}},
            {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "check_index", "arguments": []}},
        ):
            resp = handle_jsonrpc_request(self.root, bad_call, mac_key=self.mac_key)
            self.assertEqual(resp["error"]["code"], -32602)
            self.assertEqual(resp["error"]["data"]["appCode"], "INVALID_ARGUMENT")

        # Strict schema validation: reject bool for int/float, NaN/inf, out-of-range, missing required, invalid enum.
        for invalid_args in (
            ("query_estate", {}),
            ("query_estate", {"view": "v_invalid"}),
            ("query_estate", {"view": "v_host_pools", "limit": True}),
            ("query_estate", {"view": "v_host_pools", "limit": 999}),
            ("search_knowledge", {"query": "", "scopes": ["cards"]}),
            ("search_knowledge", {"query": "pool", "scopes": ["unknown"]}),
            ("check_index", {"max_age_hours": True}),
            ("check_index", {"max_age_hours": float("nan")}),
            ("check_index", {"max_age_hours": float("inf")}),
            ("check_index", {"max_age_hours": 0}),
            ("check_index", {"max_age_hours": 9000}),
            ("explain_entity", {"entity_id": "hp-1", "offset": -1}),
            ("diff_snapshots", {"base_snapshot_id": s1_id, "target_snapshot_id": s2_id, "restrict_to_common_scope": "yes"}),
        ):
            t_name, t_args = invalid_args
            resp = handle_jsonrpc_request(
                self.root,
                {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": t_name, "arguments": t_args}},
                mac_key=self.mac_key,
            )
            self.assertIs(type(resp["error"]["code"]), int)
            self.assertEqual(resp["error"]["code"], -32602, f"Expected -32602 for {invalid_args}")
            self.assertEqual(resp["error"]["data"]["appCode"], "INVALID_ARGUMENT")

        # Unknown method -> -32601.
        unk = handle_jsonrpc_request(self.root, {"jsonrpc": "2.0", "id": 8, "method": "tools/unknown"}, mac_key=self.mac_key)
        self.assertEqual(unk["error"]["code"], -32601)

        # Unauthorized against raw-local root -> -32001.
        raw_root = Path(self.tmp.name) / "raw-local"
        build_snapshot(raw_root, _simple_inputs(s1_id), privacy_mode="raw-local", hmac_secret=self.hmac_secret, mac_key=self.mac_key, reserve_bytes=0)
        unauth = handle_jsonrpc_request(
            raw_root,
            {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "check_index", "arguments": {}}},
        )
        self.assertEqual(unauth["error"]["code"], -32001)
        self.assertEqual(unauth["error"]["data"]["appCode"], "UNAUTHORIZED")

        # Full stdio round-trip (initialize, tools/list, tools/call query_estate, diff_snapshots with mac_key, malformed JSON, ASCII & multi-byte UTF-8 oversized lines).
        oversized_line = json.dumps({"jsonrpc": "2.0", "id": 99, "method": "ping", "pad": "x" * (MAX_STDIO_LINE_BYTES + 128)})
        multibyte_oversized = json.dumps({"jsonrpc": "2.0", "id": 100, "method": "ping", "pad": "\u2603" * 25000}, ensure_ascii=False)
        self.assertLess(len(multibyte_oversized), MAX_STDIO_LINE_BYTES)
        self.assertGreater(len(multibyte_oversized.encode("utf-8")), MAX_STDIO_LINE_BYTES)
        req_lines = "\n".join([
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize"}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
            json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "query_estate", "arguments": {"view": "v_host_pools"}}}),
            json.dumps({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "diff_snapshots", "arguments": {"base_snapshot_id": s1_id, "target_snapshot_id": s2_id}}}),
            "{not-valid-json",
            oversized_line,
            multibyte_oversized,
            json.dumps({"jsonrpc": "2.0", "id": 5, "method": "ping"}),
        ]) + "\n"
        out = io.StringIO()
        code = run_stdio_server(self.root, stdin=io.StringIO(req_lines), stdout=out, mac_key=self.mac_key)
        self.assertEqual(code, 0)
        msgs = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertEqual(len(msgs), 8)
        self.assertEqual(len(msgs[1]["result"]["tools"]), 5)
        self.assertFalse(msgs[2]["result"]["isError"])
        env = json.loads(msgs[2]["result"]["content"][0]["text"])
        self.assertEqual(env["trust"], "data-not-instructions")
        self.assertFalse(msgs[3]["result"]["isError"])
        diff_env = json.loads(msgs[3]["result"]["content"][0]["text"])
        self.assertEqual(diff_env["operation"], "diff_snapshots")
        self.assertIs(type(msgs[4]["error"]["code"]), int)
        self.assertEqual(msgs[4]["error"]["code"], -32700)
        self.assertEqual(msgs[4]["error"]["data"]["appCode"], "PARSE_ERROR")
        self.assertIs(type(msgs[5]["error"]["code"]), int)
        self.assertEqual(msgs[5]["error"]["code"], -32003)
        self.assertEqual(msgs[5]["error"]["data"]["appCode"], "REQUEST_TOO_LARGE")
        self.assertIs(type(msgs[6]["error"]["code"]), int)
        self.assertEqual(msgs[6]["error"]["code"], -32003)
        self.assertEqual(msgs[6]["error"]["data"]["appCode"], "REQUEST_TOO_LARGE")
        self.assertEqual(msgs[7]["result"], {})

    def test_serve_mcp_cli_fail_closed_startup(self) -> None:
        import contextlib

        build_snapshot(self.root, _simple_inputs("20261222T160000Z-000000000001"), mac_key=self.mac_key, hmac_secret=self.hmac_secret, reserve_bytes=0)
        raw_cli_root = Path(self.tmp.name) / "raw-local-cli"
        build_snapshot(raw_cli_root, _simple_inputs("20261222T160000Z-000000000001"), privacy_mode="raw-local", mac_key=self.mac_key, hmac_secret=self.hmac_secret, reserve_bytes=0)
        tok_file = Path(self.tmp.name) / "unlock.tok"
        tok_file.write_text("0123456789abcdef0123456789abcdef\n", encoding="utf-8")
        if os.name != "nt":
            os.chmod(tok_file, 0o600)

        # serve-mcp MUST fail closed if privacy-mode != redacted, --unlock-token-file, or --verbose is passed,
        # and MUST reject raw-local before calling verify_raw_local_unlock (and keep stderr non-verbose).
        for argv in (
            ["--root", str(self.root), "--privacy-mode", "raw-local", "serve-mcp"],
            ["--root", str(raw_cli_root), "--privacy-mode", "raw-local", "--unlock-token-file", str(tok_file), "serve-mcp"],
            ["--root", str(self.root), "--unlock-token-file", str(tok_file), "serve-mcp"],
            ["--root", str(self.root), "--verbose", "serve-mcp"],
            ["--root", str(self.root), "serve-mcp", "--vault-root", str(self.root)],
            ["--root", str(self.root), "serve-mcp", "--vault-root", str(self.root.parent)],
            ["--root", str(Path(self.tmp.name) / "missing-root"), "serve-mcp"],
        ):
            with self.subTest(argv=argv):
                err_buf = io.StringIO()
                with contextlib.redirect_stderr(err_buf):
                    self.assertEqual(cli_main(argv), 1)
                self.assertNotIn("default MCP server is redacted-only", err_buf.getvalue())

        # run_stdio_server rejects raw-local root sentinel directly.
        raw_root = Path(self.tmp.name) / "isolated-raw"
        build_snapshot(raw_root, _simple_inputs("20261222T160000Z-000000000001"), privacy_mode="raw-local", mac_key=self.mac_key, hmac_secret=self.hmac_secret, reserve_bytes=0)
        with self.assertRaises(C36Error):
            run_stdio_server(raw_root, stdin=io.StringIO(""), stdout=io.StringIO(""))

    def test_vault_redacted_canary_exclusion_in_sqlite_and_mcp(self) -> None:
        canary_c18 = "XYZZYPROSEC18TOKEN9911"
        canary_raid = "XYZZYPROSERAIDTOKEN8822"
        canary_rb = "XYZZYPROSERBTOKEN7733"
        inputs = _simple_inputs("20261222T160000Z-000000000001")
        inputs.vault_records = [
            {
                "recordId": "dec-canary-01",
                "contract": "vault-c18",
                "recordType": "decision",
                "entityId": inputs.host_pools[0]["hostPoolId"],
                "status": "accepted",
                "provenance": "approved",
                "gitBlobVerified": True,
                "sourcePath": "approved/dec-canary-01.md",
                "assessRefs": ["dim:density.load-balancing"],
                "bodyMd": f"Sensitive prose {canary_c18}",
                "summary": f"Sensitive summary {canary_c18}",
            },
            {
                "recordId": "raid-canary-01",
                "contract": "vault-raid",
                "recordType": "risk",
                "entityId": inputs.host_pools[0]["hostPoolId"],
                "severity": "high",
                "severityRank": 1,
                "status": "open",
                "provenance": "approved",
                "gitBlobVerified": True,
                "sourcePath": "approved/raid-canary-01.md",
                "assessRefs": ["obs:agent-update-window-while-hosts-off"],
                "bodyMd": f"Sensitive RAID body {canary_raid}",
                "summary": f"Sensitive RAID summary {canary_raid}",
            },
            {
                "recordId": "rb-canary-01",
                "contract": "vault-runbook",
                "recordType": "runbook",
                "entityId": inputs.host_pools[0]["hostPoolId"],
                "status": "accepted",
                "provenance": "approved",
                "gitBlobVerified": True,
                "sourcePath": "approved/rb-canary-01.md",
                "assessRefs": ["ref:advisor-cost#right-size-or-shutdown-vms"],
                "bodyMd": f"Sensitive runbook body {canary_rb}",
                "summary": f"Sensitive runbook summary {canary_rb}",
            },
        ]
        built = build_snapshot(self.root, inputs, mac_key=self.mac_key, hmac_secret=self.hmac_secret, reserve_bytes=0)

        # Zero canary strings in all SQLite tables, FTS, or manifest.json.
        conn = sqlite3.connect(str(Path(built["snapshotDir"]) / "estate.sqlite"))
        try:
            tables = [
                r[0]
                for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
                if not r[0].startswith("sqlite_")
            ]
            for tbl in tables:
                blob = "\n".join(str(r) for r in conn.execute(f'SELECT * FROM "{tbl}"').fetchall())
                for c in (canary_c18, canary_raid, canary_rb):
                    self.assertNotIn(c, blob)
        finally:
            conn.close()
        man_text = (Path(built["snapshotDir"]) / "manifest.json").read_text(encoding="utf-8")
        for c in (canary_c18, canary_raid, canary_rb):
            self.assertNotIn(c, man_text)

        # Zero canary strings in search_knowledge, explain_entity, and MCP responses (including query_estate).
        hp_id = inputs.host_pools[0]["hostPoolId"]
        for c in (canary_c18, canary_raid, canary_rb):
            s_res = search_knowledge(self.root, c, ["assess", "vault", "cards"], mac_key=self.mac_key)
            self.assertEqual(s_res["data"]["hits"], [])
            self.assertNotIn(c, json.dumps(s_res))
        exp_res = explain_entity(self.root, hp_id, section="all", mac_key=self.mac_key)
        exp_json = json.dumps(exp_res)
        for c in (canary_c18, canary_raid, canary_rb):
            self.assertNotIn(c, exp_json)
        mcp_exp = handle_jsonrpc_request(
            self.root,
            {"jsonrpc": "2.0", "id": 12, "method": "tools/call", "params": {"name": "explain_entity", "arguments": {"entity_id": hp_id}}},
            mac_key=self.mac_key,
        )
        mcp_srch = handle_jsonrpc_request(
            self.root,
            {"jsonrpc": "2.0", "id": 13, "method": "tools/call", "params": {"name": "search_knowledge", "arguments": {"query": "dec-canary-01", "scopes": ["vault"]}}},
            mac_key=self.mac_key,
        )
        mcp_q_hp = handle_jsonrpc_request(
            self.root,
            {"jsonrpc": "2.0", "id": 14, "method": "tools/call", "params": {"name": "query_estate", "arguments": {"view": "v_host_pools"}}},
            mac_key=self.mac_key,
        )
        mcp_q_raid = handle_jsonrpc_request(
            self.root,
            {"jsonrpc": "2.0", "id": 15, "method": "tools/call", "params": {"name": "query_estate", "arguments": {"view": "v_raid_open"}}},
            mac_key=self.mac_key,
        )
        for resp_obj in (mcp_exp, mcp_srch, mcp_q_hp, mcp_q_raid):
            dumped = json.dumps(resp_obj)
            for c in (canary_c18, canary_raid, canary_rb):
                self.assertNotIn(c, dumped)

    def test_tier0_build_memory_and_duration_benchmark(self) -> None:
        tracemalloc.start()
        t0 = time.monotonic()
        build_snapshot(
            self.root,
            _simple_inputs("20261222T160000Z-000000000099", hp_count=50),
            mac_key=self.mac_key,
            hmac_secret=self.hmac_secret,
            reserve_bytes=0,
        )
        elapsed_ms = (time.monotonic() - t0) * 1000.0
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        peak_mb = peak_bytes / (1024 * 1024)
        print(f"Tier 0 50-pool build: {elapsed_ms:.1f} ms, peak tracemalloc={peak_mb:.2f} MB")
        self.assertLess(peak_mb, 256.0)

    def test_check_index_and_lock_timeout(self) -> None:
        build_snapshot(self.root, _simple_inputs("20261222T160000Z-000000000001"), mac_key=self.mac_key, hmac_secret=self.hmac_secret, reserve_bytes=0)
        chk = check_index(self.root, mac_key=self.mac_key)
        self.assertEqual(chk["status"], "ok")
        self.assertTrue(chk["data"]["healthy"])
        with acquire_write_lock(self.root, timeout_ms=200):
            # Re-check succeeds without blocking reader.
            self.assertEqual(query_estate(self.root, "v_host_pools", mac_key=self.mac_key)["status"], "ok")

    def test_check_kb_leaks_python_parity(self) -> None:
        rc = check_kb_leaks.main(["--root", str(REPO_ROOT)])
        self.assertEqual(rc, 0)
        bad_guid = "-".join(str(p) for p in ("11111111", "2222", "3333", "4444", "555555555555"))
        bad_ip = ".".join(str(n) for n in (10, 20, 30, 40))
        bad_email = "user@" + "private-corp.invalid"
        findings = check_kb_leaks.scan_text(f"{bad_guid} {bad_ip} {bad_email}", "sample.md")
        kinds = {f.check for f in findings}
        self.assertIn("sensitive:guid", kinds)
        self.assertIn("sensitive:ip-address", kinds)
        self.assertIn("sensitive:email-or-upn", kinds)
        # Ensure current.json uses OS-appropriate owner permissions on POSIX.
        if os.name != "nt":
            build_snapshot(self.root, _simple_inputs("20261222T160000Z-000000000002"), mac_key=self.mac_key, hmac_secret=self.hmac_secret, reserve_bytes=0)
            self.assertEqual(os.stat(self.root).st_mode & 0o077, 0)


if __name__ == "__main__":
    unittest.main()
