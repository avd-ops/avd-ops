"""Thin stdlib stdio MCP JSON-RPC 2.0 server for C36 (LOCKED redacted-only default).

Exposes strictly the 5 typed operations with NEITHER privacy_mode NOR include_proposed
arguments in tool schemas or handlers. Any escalation or invalid argument is rejected.

Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

from ._c36_validators import parse_json_strict
from .query import (
    check_index,
    diff_snapshots,
    explain_entity,
    query_estate,
    search_knowledge,
)
from .security import (
    C36Error,
    assert_isolated_roots,
    assert_no_symlink_ancestors,
    check_sentinel,
    reject_unsafe_root_string,
)

MCP_PROTOCOL_VERSION = "2024-11-05"
MAX_STDIO_LINE_BYTES = 65536

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "search_knowledge",
        "description": "Search pinned avd-assess docs, approved vault Markdown, and Estate Cards (redacted-only, observed+approved).",
        "inputSchema": {
            "type": "object",
            "required": ["query", "scopes"],
            "additionalProperties": False,
            "properties": {
                "query": {"type": "string", "minLength": 1, "maxLength": 512},
                "scopes": {"type": "array", "minItems": 1, "maxItems": 3, "items": {"enum": ["assess", "vault", "cards"]}},
                "limit": {"type": "integer", "minimum": 1, "maximum": 25},
                "snapshot_id": {"type": "string"},
            },
        },
    },
    {
        "name": "query_estate",
        "description": "Exact filtering over allowlisted preaggregated C36 SQLite views (redacted-only, no raw SQL; projects input_provenance in v_findings_summary).",
        "inputSchema": {
            "type": "object",
            "required": ["view"],
            "additionalProperties": False,
            "properties": {
                "view": {"enum": ["v_host_pools", "v_findings_summary", "v_benchmarks_latest", "v_fitness_outcomes", "v_raid_open"]},
                "filters": {"type": "object"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 200},
                "offset": {"type": "integer", "minimum": 0, "maximum": 10000},
                "snapshot_id": {"type": "string"},
            },
        },
    },
    {
        "name": "explain_entity",
        "description": "One-call join uniting C11 facts, C21 findings (with input_provenance), C25 benchmarks, C35 fitness, assess links, C18 decisions, and RAID items.",
        "inputSchema": {
            "type": "object",
            "required": ["entity_id"],
            "additionalProperties": False,
            "properties": {
                "entity_id": {"type": "string"},
                "section": {"enum": ["all", "facts", "findings", "benchmarks", "fitness", "assessLinks", "decisions", "raidItems", "remediationHints"]},
                "section_limit": {"type": "integer", "minimum": 1, "maximum": 50},
                "offset": {"type": "integer", "minimum": 0, "maximum": 10000},
                "snapshot_id": {"type": "string"},
            },
        },
    },
    {
        "name": "diff_snapshots",
        "description": "Compare two immutable snapshots inside the same redacted estate, separating estate drift from methodology change.",
        "inputSchema": {
            "type": "object",
            "required": ["base_snapshot_id", "target_snapshot_id"],
            "additionalProperties": False,
            "properties": {
                "base_snapshot_id": {"type": "string"},
                "target_snapshot_id": {"type": "string"},
                "restrict_to_common_scope": {"type": "boolean"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 200},
                "offset": {"type": "integer", "minimum": 0, "maximum": 10000},
            },
        },
    },
    {
        "name": "check_index",
        "description": "Inspect index health, freshness, lineage, integrity, storage footprint, and environment preflight.",
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "max_age_hours": {"type": "number", "exclusiveMinimum": 0, "maximum": 8760},
            },
        },
    },
]

_TOOL_SCHEMA_MAP: dict[str, dict[str, Any]] = {
    t["name"]: t["inputSchema"] for t in TOOL_DEFINITIONS
}
_ALLOWED_ARGS: dict[str, frozenset[str]] = {
    name: frozenset(schema["properties"].keys()) for name, schema in _TOOL_SCHEMA_MAP.items()
}


def _jsonrpc_error(req_id: Any, code: int, message_text: str, app_code: str) -> dict[str, Any]:
    safe_id = req_id if (req_id is None or (isinstance(req_id, (str, int)) and not isinstance(req_id, bool))) else None
    return {
        "jsonrpc": "2.0",
        "id": safe_id,
        "error": {
            "code": int(code),
            "message": message_text,
            "data": {"appCode": app_code},
        },
    }


def _validate_mcp_root(redacted_root: Path, vault_root: Path | None = None) -> Path:
    root = reject_unsafe_root_string(redacted_root)
    if any(p.casefold() == "raw-local" for p in root.parts):
        raise C36Error("NOT_FOUND", "raw-local path segment rejected for redacted MCP server")
    assert_no_symlink_ancestors(root)
    check_sentinel(root, "redacted")
    if vault_root is not None:
        vroot = reject_unsafe_root_string(vault_root)
        assert_no_symlink_ancestors(vroot)
        assert_isolated_roots(root, vroot)
    return root


def _validate_schema_value(value: Any, schema: dict[str, Any], key: str) -> str | None:
    if "enum" in schema and (isinstance(value, bool) or value not in schema["enum"]):
        return f"invalid enum value for {key}"
    stype = schema.get("type")
    if stype == "string":
        if not isinstance(value, str):
            return f"expected string for {key}"
        if "minLength" in schema and len(value) < schema["minLength"]:
            return f"string too short for {key}"
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            return f"string too long for {key}"
    elif stype == "integer":
        if not isinstance(value, int) or isinstance(value, bool):
            return f"expected integer for {key}"
        if "minimum" in schema and value < schema["minimum"]:
            return f"integer below minimum for {key}"
        if "maximum" in schema and value > schema["maximum"]:
            return f"integer above maximum for {key}"
    elif stype == "number":
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
            return f"expected finite number for {key}"
        if "exclusiveMinimum" in schema and value <= schema["exclusiveMinimum"]:
            return f"number at or below exclusiveMinimum for {key}"
        if "minimum" in schema and value < schema["minimum"]:
            return f"number below minimum for {key}"
        if "maximum" in schema and value > schema["maximum"]:
            return f"number above maximum for {key}"
    elif stype == "boolean":
        if not isinstance(value, bool):
            return f"expected boolean for {key}"
    elif stype == "object":
        if not isinstance(value, dict):
            return f"expected object for {key}"
    elif stype == "array":
        if not isinstance(value, list):
            return f"expected array for {key}"
        if "minItems" in schema and len(value) < schema["minItems"]:
            return f"array too short for {key}"
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            return f"array too long for {key}"
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for idx, item in enumerate(value):
                err = _validate_schema_value(item, item_schema, f"{key}[{idx}]")
                if err is not None:
                    return err
    return None


def validate_tool_arguments(name: str, arguments: Any) -> str | None:
    if name not in _TOOL_SCHEMA_MAP:
        return f"unknown tool {name!r}"
    if not isinstance(arguments, dict):
        return "arguments must be a JSON object"
    schema = _TOOL_SCHEMA_MAP[name]
    unknown = set(arguments.keys()) - _ALLOWED_ARGS[name]
    if unknown:
        return f"unexpected argument(s): {', '.join(sorted(unknown))}"
    for req in schema.get("required", ()):
        if req not in arguments:
            return f"missing required argument {req!r}"
    props = schema["properties"]
    for key, val in arguments.items():
        err = _validate_schema_value(val, props[key], key)
        if err is not None:
            return err
    return None


def dispatch_tool(
    redacted_root: Path,
    name: str,
    arguments: dict[str, Any],
    *,
    mac_key: bytes | None = None,
) -> dict[str, Any]:
    """Dispatch a locked redacted-only tool call; reject unknown or invalid arguments."""
    err = validate_tool_arguments(name, arguments)
    if err is not None:
        raise ValueError(err)

    if name == "search_knowledge":
        return search_knowledge(
            redacted_root,
            arguments["query"],
            arguments["scopes"],
            limit=arguments.get("limit", 10),
            snapshot_id=arguments.get("snapshot_id"),
            privacy_mode="redacted",
            include_proposed=False,
            mac_key=mac_key,
        )
    if name == "query_estate":
        return query_estate(
            redacted_root,
            arguments["view"],
            arguments.get("filters"),
            limit=arguments.get("limit", 50),
            offset=arguments.get("offset", 0),
            snapshot_id=arguments.get("snapshot_id"),
            privacy_mode="redacted",
            include_proposed=False,
            mac_key=mac_key,
        )
    if name == "explain_entity":
        return explain_entity(
            redacted_root,
            arguments["entity_id"],
            section=arguments.get("section", "all"),
            section_limit=arguments.get("section_limit", 20),
            offset=arguments.get("offset", 0),
            snapshot_id=arguments.get("snapshot_id"),
            privacy_mode="redacted",
            include_proposed=False,
            mac_key=mac_key,
        )
    if name == "diff_snapshots":
        return diff_snapshots(
            redacted_root,
            arguments["base_snapshot_id"],
            arguments["target_snapshot_id"],
            restrict_to_common_scope=bool(arguments.get("restrict_to_common_scope", False)),
            limit=arguments.get("limit", 50),
            offset=arguments.get("offset", 0),
            privacy_mode="redacted",
            include_proposed=False,
            mac_key=mac_key,
        )
    return check_index(
        redacted_root,
        max_age_hours=float(arguments.get("max_age_hours", 24.0)),
        privacy_mode="redacted",
        mac_key=mac_key,
    )


def handle_jsonrpc_request(
    redacted_root: Path,
    message: Any,
    *,
    mac_key: bytes | None = None,
) -> dict[str, Any] | None:
    if not isinstance(message, dict):
        return _jsonrpc_error(None, -32600, "Invalid Request", "INVALID_REQUEST")
    req_id = message.get("id")
    if "jsonrpc" in message and message["jsonrpc"] != "2.0":
        return _jsonrpc_error(req_id, -32600, "Invalid Request", "INVALID_REQUEST")
    method = message.get("method")
    if not isinstance(method, str) or not method:
        return _jsonrpc_error(req_id, -32600, "Invalid Request", "INVALID_REQUEST")

    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "avd-estate-rag", "version": "1.0.0"},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOL_DEFINITIONS}}
    if method == "tools/call":
        try:
            _validate_mcp_root(redacted_root)
        except C36Error:
            return _jsonrpc_error(req_id, -32001, "Unauthorized", "UNAUTHORIZED")

        params = message.get("params")
        if not isinstance(params, dict):
            return _jsonrpc_error(req_id, -32602, "Invalid params", "INVALID_ARGUMENT")
        tool_name = params.get("name")
        if not isinstance(tool_name, str) or not tool_name:
            return _jsonrpc_error(req_id, -32602, "Invalid params", "INVALID_ARGUMENT")
        if tool_name not in _ALLOWED_ARGS:
            return _jsonrpc_error(req_id, -32601, "Method not found", "NOT_FOUND")
        args = params.get("arguments")
        if not isinstance(args, dict):
            return _jsonrpc_error(req_id, -32602, "Invalid params", "INVALID_ARGUMENT")
        if validate_tool_arguments(tool_name, args) is not None:
            return _jsonrpc_error(req_id, -32602, "Invalid params", "INVALID_ARGUMENT")

        envelope = dispatch_tool(redacted_root, tool_name, args, mac_key=mac_key)
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(envelope, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False),
                    }
                ],
                "isError": envelope["status"] == "error",
            },
        }
    return _jsonrpc_error(req_id, -32601, "Method not found", "NOT_FOUND")


def run_stdio_server(
    redacted_root: Path,
    stdin=None,
    stdout=None,
    vault_root: Path | None = None,
    mac_key: bytes | None = None,
) -> int:
    _validate_mcp_root(redacted_root, vault_root=vault_root)
    in_stream = stdin if stdin is not None else sys.stdin
    out_stream = stdout if stdout is not None else sys.stdout
    while True:
        chunk = in_stream.readline(MAX_STDIO_LINE_BYTES + 1)
        if not chunk:
            break
        oversized = (not chunk.endswith("\n") and len(chunk) > MAX_STDIO_LINE_BYTES) or (
            len(chunk.rstrip("\r\n").encode("utf-8")) > MAX_STDIO_LINE_BYTES
        )
        if oversized:
            while chunk and not chunk.endswith("\n"):
                chunk = in_stream.readline(MAX_STDIO_LINE_BYTES + 1)
            err = _jsonrpc_error(None, -32003, "Request too large", "REQUEST_TOO_LARGE")
            out_stream.write(json.dumps(err, ensure_ascii=True, allow_nan=False) + "\n")
            out_stream.flush()
            continue

        raw = chunk.strip()
        if not raw:
            continue
        try:
            msg = parse_json_strict(raw)
        except ValueError:
            err = _jsonrpc_error(None, -32700, "Parse error", "PARSE_ERROR")
            out_stream.write(json.dumps(err, ensure_ascii=True, allow_nan=False) + "\n")
            out_stream.flush()
            continue
        resp = handle_jsonrpc_request(redacted_root, msg, mac_key=mac_key)
        if resp is not None:
            out_stream.write(json.dumps(resp, ensure_ascii=True, allow_nan=False) + "\n")
            out_stream.flush()
    return 0
