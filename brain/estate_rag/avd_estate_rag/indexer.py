"""Tier 0 snapshot indexer, git-blob provenance tagger, publication state machine,
and budgeted deterministic refresh orchestrator (foundation contract C36).

Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import os
import re
import shutil
import sqlite3
import subprocess
import time
import unicodedata
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ._c36_validators import validate_estate_index
from .cards import export_card_file, generate_card, render_host_pool_body
from .security import (
    MAX_RAW_LOCAL_FREE_TEXT,
    C36Error,
    Pseudonymizer,
    assert_no_symlink_ancestors,
    compute_current_mac,
    derive_source_privacy_class,
    get_c15_field_rule,
    is_reparse_or_symlink,
    read_file_bounded,
    sanitize_text,
    validate_estate_id,
    validate_snapshot_id,
)
from .storage import (
    DEFAULT_RESERVE_BYTES,
    VALID_C21_INPUT_PROVENANCE,
    _default_mac_key,
    acquire_write_lock,
    atomic_write_bytes,
    check_build_capacity,
    create_estate_schema,
    dir_size_bytes,
    ensure_mode_root,
    fsync_dir,
    next_generation,
    read_current_pointer,
    record_catalog_entry,
    sha256_file,
    write_current_pointer,
)

MAX_ROWS_PER_TABLE = 50000
MAX_FTS_BODY_BYTES = 64 * 1024

SEVERITY_RANK_MAP: dict[str, int] = {"high": 1, "medium": 2, "low": 3}

_SHA256_PREFIXED_RE = re.compile(r"^sha256:[0-9a-f]{64}\Z")
_FORBIDDEN_INTERROGATION_SCHEMA_PREFIXES = (
    "avd-interrogation-bundle/",
    "avd-interrogation-session/",
    "avd-intake/",
)
_FORBIDDEN_INTERROGATION_FILENAMES = frozenset({
    "interrogation-bundle.json",
    "intake.json",
    "intake-v2.json",
    "decision-register.md",
})
_FORBIDDEN_INTERROGATION_CONTRACTS = frozenset({
    "interrogation-bundle",
    "avd-interrogation-bundle",
    "avd-interrogation-session",
    "intake",
    "avd-intake",
    "decision-register",
})
_FORBIDDEN_RAW_INTERROGATION_KEYS = frozenset({
    "evidenceSaltHex",
    "resolvedScopeVectors",
    "scopeDeclarations",
    "controlSubstitutes",
    "preferredRegions",
    "existingHub",
    "identityConstraints",
})
_FORBIDDEN_RAW_INTERROGATION_KEYS_CF = frozenset(k.casefold() for k in _FORBIDDEN_RAW_INTERROGATION_KEYS)
_SUBJECT_KIND_BY_PREFIX = {
    "est": "estate",
    "sub": "subscription",
    "hp": "host-pool",
    "st": "storage",
}


@dataclass
class BuildInputs:
    """Offline immutable inputs for building one sealed estate snapshot."""

    estate_id: str
    collection_scope: dict[str, Any]
    coverage: str
    collection_status: str
    assess_pin: dict[str, str]
    captured_utc: str
    host_pools: list[dict[str, Any]] = field(default_factory=list)
    findings: list[dict[str, Any]] = field(default_factory=list)
    benchmarks: list[dict[str, Any]] = field(default_factory=list)
    fitness_outcomes: list[dict[str, Any]] = field(default_factory=list)
    vault_records: list[dict[str, Any]] = field(default_factory=list)
    assess_docs: list[dict[str, Any]] = field(default_factory=list)
    parent_snapshot_id: str | None = None
    snapshot_id: str | None = None
    generated_utc: str | None = None
    pipeline_verified_contracts: set[str] = field(default_factory=set)
    detached_signatures_valid: set[str] = field(default_factory=set)
    source_window_start_utc: str | None = None
    source_window_end_utc: str | None = None
    raw_canaries: list[str] = field(default_factory=list)
    assessment_scope_digest: str | None = None
    c21_interrogation: dict[str, Any] | None = None


@dataclass
class RefreshBudgets:
    cooldown_minutes: int = 15
    lookback_hours: int = 24
    max_lookback_hours: int = 168  # 7d hard max
    max_arg_requests: int = 50
    max_kql_queries: int = 20
    max_concurrency: int = 2
    max_retries: int = 3
    deadline_seconds: int = 600
    allow_paid_scan: bool = False
    table_plan: str = "Analytics"
    force: bool = False


def make_snapshot_id(when_utc: str | None = None) -> str:
    if when_utc:
        parsed = dt.datetime.strptime(when_utc, "%Y-%m-%dT%H:%M:%SZ")
    else:
        parsed = dt.datetime.now(dt.UTC)
    return f"{parsed.strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:12]}"


def is_proposed_path(rel_path: str) -> bool:
    """Casefolded NFC check for proposed/ directories."""
    norm = unicodedata.normalize("NFC", rel_path).replace("\\", "/").casefold()
    parts = [p for p in norm.split("/") if p]
    return "proposed" in parts


def read_vault_git_blob(
    vault_repo: Path,
    rel_path: str,
    commit: str,
    trusted_ref: str = "origin/main",
) -> dict[str, Any]:
    """Read vault Markdown strictly as a git blob and classify provenance (spec 7.2).

    Returns provenance='approved' ONLY when commit is an ancestor of trusted_ref,
    the path is not under casefolded NFC proposed/, and no symlink is involved.
    Otherwise returns provenance='proposed'.
    """
    norm_rel = rel_path.replace("\\", "/")
    if is_proposed_path(norm_rel):
        return {"provenance": "proposed", "body_md": "", "source_commit": commit, "blob_sha": ""}
    full = vault_repo / norm_rel
    if full.exists() and is_reparse_or_symlink(full):
        return {"provenance": "proposed", "body_md": "", "source_commit": commit, "blob_sha": ""}
    anc = subprocess.run(
        ["git", "-C", str(vault_repo), "merge-base", "--is-ancestor", commit, trusted_ref],
        capture_output=True,
        check=False,
    )
    if anc.returncode != 0:
        return {"provenance": "proposed", "body_md": "", "source_commit": commit, "blob_sha": ""}
    blob_sha_proc = subprocess.run(
        ["git", "-C", str(vault_repo), "rev-parse", f"{commit}:{norm_rel}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if blob_sha_proc.returncode != 0:
        return {"provenance": "proposed", "body_md": "", "source_commit": commit, "blob_sha": ""}
    blob_proc = subprocess.run(
        ["git", "-C", str(vault_repo), "show", f"{commit}:{norm_rel}"],
        capture_output=True,
        check=False,
    )
    if blob_proc.returncode != 0:
        return {"provenance": "proposed", "body_md": "", "source_commit": commit, "blob_sha": ""}
    body_md = blob_proc.stdout.decode("utf-8", errors="replace")
    return {
        "provenance": "approved",
        "body_md": body_md,
        "source_commit": commit,
        "blob_sha": blob_sha_proc.stdout.strip(),
        "source_path": norm_rel,
    }


def _classify_contract_provenance(contract: str, inputs: BuildInputs) -> str:
    if contract == "C35":
        return "observed" if "C35" in inputs.pipeline_verified_contracts else "proposed"
    if contract in inputs.pipeline_verified_contracts or contract in inputs.detached_signatures_valid:
        return "observed"
    return "proposed"


def _classify_vault_provenance(rec: dict[str, Any]) -> str:
    source_path = str(rec.get("sourcePath", ""))
    if source_path and is_proposed_path(source_path):
        return "proposed"
    if rec.get("dirty") or rec.get("isSymlink"):
        return "proposed"
    # Self-claimed provenance is never trusted without verified git-blob origin.
    if rec.get("gitBlobVerified") and rec.get("provenance") == "approved":
        return "approved"
    return "proposed"


def _truncate_fts_body(text: str) -> str:
    clean = sanitize_text(text, max_code_points=MAX_FTS_BODY_BYTES, max_utf8_bytes=MAX_FTS_BODY_BYTES)
    return clean


def _validate_sha256_prefixed(value: Any, label: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not _SHA256_PREFIXED_RE.fullmatch(value):
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", f"invalid sha256 digest for {label}")
    return value


def _validate_c21_field(field_path: str, value: Any, *, allow_none: bool = True) -> str | None:
    if value is None:
        if allow_none:
            return None
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", f"missing required C21 field {field_path}")
    if not isinstance(value, str):
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", f"invalid C21 field type for {field_path}")
    rule = get_c15_field_rule("C21", field_path)
    if rule is not None and "pattern" in rule and re.fullmatch(rule["pattern"], value) is None:
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", f"invalid C21 field value for {field_path}")
    return value


_ALLOWLISTED_TEMPLATE_PATHS = frozenset({
    "brain/vault/template/_templates/decision-register.md",
    "vault/template/_templates/decision-register.md",
})
_DECISION_REGISTER_TEMPLATE_SHA256 = "fa18d410a87c1dc6cafd44ae63ac5100d81a242d0d1c3d21d51c438b9b51cbca"
_REDACT_DROP_VAULT_CONTRACTS = frozenset({"vault-c18", "vault-raid", "vault-runbook"})


def _normalize_interrogation_path(raw_path: str) -> str:
    norm = unicodedata.normalize("NFC", raw_path).replace("\\", "/").casefold().strip()
    while norm.startswith("./"):
        norm = norm[2:]
    return norm


def _verify_allowlisted_template_content(content: str) -> None:
    lf_bytes = content.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")
    digest = hashlib.sha256(lf_bytes).hexdigest()
    if digest != _DECISION_REGISTER_TEMPLATE_SHA256:
        raise C36Error(
            "RAW_INTERROGATION_ARTIFACT",
            "allowlisted template path content hash mismatch",
        )


def _is_forbidden_interrogation_path(raw_path: str) -> bool:
    norm = _normalize_interrogation_path(raw_path)
    if not norm:
        return False
    if norm in _ALLOWLISTED_TEMPLATE_PATHS:
        return False
    parts = [p for p in norm.split("/") if p]
    if not parts:
        return False
    if "_templates" in parts:
        return True
    base = parts[-1]
    if base in _FORBIDDEN_INTERROGATION_FILENAMES:
        return True
    if base.startswith("interrogation-bundle") and base.endswith(".json"):
        return True
    return bool(base.startswith("interrogation-session") and base.endswith(".json"))


def _validate_allowlisted_template_node(node: Any) -> None:
    if not isinstance(node, dict):
        raise C36Error(
            "RAW_INTERROGATION_ARTIFACT",
            "allowlisted template payload must be an object",
        )
    present_bodies: list[Any] = [
        node[key]
        for key in ("bodyMd", "body_md", "summary")
        if key in node and node[key] is not None
    ]
    if not present_bodies:
        raise C36Error(
            "RAW_INTERROGATION_ARTIFACT",
            "allowlisted template payload missing template body",
        )
    for bval in present_bodies:
        if not isinstance(bval, str):
            raise C36Error(
                "RAW_INTERROGATION_ARTIFACT",
                "allowlisted template payload has non-string body",
            )
        _verify_allowlisted_template_content(bval)


def reject_raw_interrogation_payload(
    payload: Any,
    *,
    source_path: str | Path | None = None,
    max_depth: int = 64,
) -> None:
    """Explicitly reject raw interrogation-bundle, avd-interrogation-session/v1 (evidenceSaltHex),
    intake.json, or decision-register.md artifacts from entering C36 estate_rag (ADR 0062).
    """
    if source_path is not None:
        sp_str = str(source_path)
        if _is_forbidden_interrogation_path(sp_str):
            raise C36Error(
                "RAW_INTERROGATION_ARTIFACT",
                "raw interrogation artifact rejected: capture only through enriched C21",
            )
        if _normalize_interrogation_path(sp_str) in _ALLOWLISTED_TEMPLATE_PATHS:
            if isinstance(source_path, Path) and source_path.is_file():
                assert_no_symlink_ancestors(source_path)
                raw_bytes, _ = read_file_bounded(source_path)
                _verify_allowlisted_template_content(raw_bytes.decode("utf-8"))
            if isinstance(payload, dict):
                _validate_allowlisted_template_node(payload)
            elif isinstance(payload, list):
                if not payload:
                    raise C36Error(
                        "RAW_INTERROGATION_ARTIFACT",
                        "allowlisted template payload list cannot be empty",
                    )
                for item in payload:
                    _validate_allowlisted_template_node(item)
            else:
                raise C36Error(
                    "RAW_INTERROGATION_ARTIFACT",
                    "allowlisted template payload must be an object or non-empty list of objects",
                )

    def _walk(node: Any, depth: int) -> None:
        if depth > max_depth:
            raise C36Error(
                "RAW_INTERROGATION_ARTIFACT",
                "raw interrogation payload exceeded recursion limit",
            )
        if isinstance(node, dict):
            schema_val = node.get("schema")
            if isinstance(schema_val, str) and schema_val.casefold().startswith(_FORBIDDEN_INTERROGATION_SCHEMA_PREFIXES):
                raise C36Error(
                    "RAW_INTERROGATION_ARTIFACT",
                    "forbidden raw interrogation schema rejected: capture only through enriched C21",
                )
            for key in ("contract", "recordType", "record_type"):
                val = node.get(key)
                if isinstance(val, str) and val.casefold() in _FORBIDDEN_INTERROGATION_CONTRACTS:
                    raise C36Error(
                        "RAW_INTERROGATION_ARTIFACT",
                        f"forbidden raw interrogation {key} rejected",
                    )
            for path_key in ("sourcePath", "source_path"):
                sp = node.get(path_key)
                if isinstance(sp, str):
                    if _is_forbidden_interrogation_path(sp):
                        raise C36Error(
                            "RAW_INTERROGATION_ARTIFACT",
                            "forbidden raw interrogation source path rejected",
                        )
                    if _normalize_interrogation_path(sp) in _ALLOWLISTED_TEMPLATE_PATHS:
                        _validate_allowlisted_template_node(node)
            for body_key in ("bodyMd", "body_md", "summary", "notes", "rawError", "rawTags"):
                bval = node.get(body_key)
                if isinstance(bval, str) and "evidencesalthex" in bval.casefold():
                    raise C36Error(
                        "RAW_INTERROGATION_ARTIFACT",
                        "forbidden evidenceSaltHex material in payload",
                    )
            for k, v in node.items():
                if isinstance(k, str) and k.casefold() in _FORBIDDEN_RAW_INTERROGATION_KEYS_CF:
                    raise C36Error(
                        "RAW_INTERROGATION_ARTIFACT",
                        "forbidden raw interrogation key rejected: capture only through enriched C21",
                    )
                _walk(v, depth + 1)
        elif isinstance(node, list):
            for item in node:
                _walk(item, depth + 1)

    _walk(payload, 0)


def _reject_forbidden_interrogation_inputs(inputs: BuildInputs) -> None:
    for collection in (
        inputs.host_pools,
        inputs.findings,
        inputs.benchmarks,
        inputs.fitness_outcomes,
        inputs.vault_records,
        inputs.assess_docs,
    ):
        reject_raw_interrogation_payload(collection)
    if inputs.c21_interrogation is not None:
        reject_raw_interrogation_payload(inputs.c21_interrogation)


def _infer_c21_input_provenance(finding: dict[str, Any]) -> str:
    raw = finding.get("inputProvenance", finding.get("input_provenance"))
    if raw is not None:
        if not isinstance(raw, str) or raw not in VALID_C21_INPUT_PROVENANCE:
            raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "invalid C21 inputProvenance")
        return raw
    facts = finding.get("facts")
    if not isinstance(facts, list) or not facts or not all(isinstance(fid, str) and fid for fid in facts):
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "C21 finding missing explicit inputProvenance or non-empty facts")
    has_c11 = any(fid.startswith("c11.") for fid in facts)
    has_intake = any(fid.startswith("intake.") for fid in facts)
    has_other = any(not fid.startswith(("c11.", "intake.")) for fid in facts)
    if has_other:
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "C21 finding has unrecognized fact prefix without inputProvenance")
    if has_c11 and has_intake:
        return "mixed"
    if has_intake:
        raise C36Error(
            "INCOMPATIBLE_SCHEMA_VERSION",
            "C21 intake.* finding requires explicit inputProvenance (declared-confirmed or declared-prior)",
        )
    if has_c11:
        return "observed"
    raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "cannot infer C21 inputProvenance")


def _subject_kind_from_id(subject_id: str) -> str:
    prefix = subject_id.split("-", 1)[0] if "-" in subject_id else ""
    return _SUBJECT_KIND_BY_PREFIX.get(prefix, "other")


def ingest_c21_assessment(
    payload: dict[str, Any],
    *,
    pillar_map: dict[str, str] | None = None,
    severity_map: dict[str, tuple[str, int]] | None = None,
    source_path: str | Path | None = None,
) -> dict[str, Any]:
    """Validate and project an enriched C21 avd-assessment/v2 report into BuildInputs fields.

    Explicitly rejects raw interrogation-bundle, avd-interrogation-session/v1, intake.json,
    and decision-register.md artifacts.
    """
    reject_raw_interrogation_payload(payload, source_path=source_path)
    if not isinstance(payload, dict) or payload.get("schema") != "avd-assessment/v2":
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "expected avd-assessment/v2 C21 payload")

    scope_digest = _validate_sha256_prefixed(payload.get("assessmentScopeDigest"), "assessmentScopeDigest")
    interrogation_raw = payload.get("interrogation")
    c21_interrogation: dict[str, Any] | None = None
    if interrogation_raw is not None:
        if not isinstance(interrogation_raw, dict):
            raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "invalid C21 interrogation metadata")
        c21_interrogation = {
            "ruleSetSha256": _validate_sha256_prefixed(
                interrogation_raw.get("ruleSetSha256"), "interrogation.ruleSetSha256"
            ),
            "designFingerprint": _validate_sha256_prefixed(
                interrogation_raw.get("designFingerprint"), "interrogation.designFingerprint"
            ),
            "status": _validate_c21_field("/interrogation/status", interrogation_raw.get("status"), allow_none=False),
            "costGuardOutcome": _validate_c21_field(
                "/interrogation/costGuardOutcome", interrogation_raw.get("costGuardOutcome"), allow_none=False
            ),
        }

    results_raw = payload.get("results")
    if not isinstance(results_raw, list):
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "expected list for C21 results")

    p_map = pillar_map or {}
    s_map = severity_map or {}
    findings: list[dict[str, Any]] = []
    for res in results_raw:
        if not isinstance(res, dict) or "check" not in res or "outcome" not in res:
            raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "invalid C21 result row")
        cid = str(res["check"])
        outcome = _validate_c21_field("/results/*/outcome", res.get("outcome"), allow_none=False)
        reason = _validate_c21_field("/results/*/reason", res.get("reason"), allow_none=True)
        plane = _validate_c21_field("/results/*/plane", res.get("plane"), allow_none=True)
        sev, rank = s_map.get(cid, ("medium", SEVERITY_RANK_MAP["medium"]))
        subjects_raw = res.get("subjects")
        if subjects_raw is None:
            subjects_raw = []
        if not isinstance(subjects_raw, list):
            raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "invalid C21 subjects list")
        norm_subjects: list[dict[str, str]] = []
        for subj in subjects_raw:
            if not isinstance(subj, dict):
                raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "invalid C21 subject entry")
            sid = subj.get("id")
            if not isinstance(sid, str) or not sid:
                raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "invalid C21 subject id")
            s_out = _validate_c21_field("/results/*/subjects/*/outcome", subj.get("outcome"), allow_none=False)
            norm_subjects.append({"id": sid, "kind": _subject_kind_from_id(sid), "outcome": str(s_out)})

        hp_id: str | None = None
        if len(norm_subjects) > 1:
            scope_kind = "multi-subject"
        elif len(norm_subjects) == 1:
            only = norm_subjects[0]
            if only["id"].startswith("hp-"):
                scope_kind = "host-pool"
                hp_id = only["id"]
            elif only["id"].startswith("est-"):
                scope_kind = "estate"
            else:
                scope_kind = "other"
        else:
            scope_kind = "estate"

        row: dict[str, Any] = {
            "checkId": cid,
            "hostPoolId": hp_id,
            "scopeKind": scope_kind,
            "subjects": norm_subjects,
            "pillar": p_map.get(cid, "security"),
            "plane": plane,
            "severity": sev,
            "severityRank": rank,
            "outcome": outcome,
            "reason": reason,
            "subjectCount": len(norm_subjects),
            "inputProvenance": _infer_c21_input_provenance(res),
        }
        if c21_interrogation is not None:
            if c21_interrogation.get("ruleSetSha256"):
                row["ruleSetSha256"] = c21_interrogation["ruleSetSha256"]
            if c21_interrogation.get("designFingerprint"):
                row["designFingerprint"] = c21_interrogation["designFingerprint"]
            if c21_interrogation.get("status"):
                row["interrogationStatus"] = c21_interrogation["status"]
            if c21_interrogation.get("costGuardOutcome"):
                row["costGuardOutcome"] = c21_interrogation["costGuardOutcome"]
        if scope_digest:
            row["assessmentScopeDigest"] = scope_digest
        findings.append(row)

    return {
        "findings": findings,
        "c21_interrogation": c21_interrogation,
        "assessment_scope_digest": scope_digest,
    }


def _create_schema(conn: sqlite3.Connection) -> None:
    create_estate_schema(conn)


def _hash_records_sha(records: list[dict[str, Any]]) -> str:
    payload = json.dumps(records, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return hashlib.sha256(payload).hexdigest()


def build_snapshot(
    mode_root: Path,
    inputs: BuildInputs,
    *,
    privacy_mode: str = "redacted",
    hmac_secret: bytes | None = None,
    mac_key: bytes | None = None,
    export_cards: bool = False,
    reserve_bytes: int = DEFAULT_RESERVE_BYTES,
    engine_tier: str = "tier-0-fts5",
    tier1_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a sealed, immutable snapshot through the staging -> sealed -> published state machine."""
    if privacy_mode not in ("redacted", "raw-local"):
        raise C36Error("NOT_FOUND", "invalid privacy_mode")
    if len(inputs.host_pools) > MAX_ROWS_PER_TABLE or len(inputs.findings) > MAX_ROWS_PER_TABLE:
        raise C36Error("REQUEST_TOO_LARGE", "row count exceeds 50,000 limit")

    _reject_forbidden_interrogation_inputs(inputs)
    c11_prov = _classify_contract_provenance("C11", inputs)
    if inputs.host_pools and c11_prov != "observed":
        raise C36Error("UNVERIFIED_C11_INPUT", "C11 host_pools require verified observed provenance")
    default_scope_digest = _validate_sha256_prefixed(inputs.assessment_scope_digest, "assessmentScopeDigest")
    default_rule_sha = _validate_sha256_prefixed(
        (inputs.c21_interrogation or {}).get("ruleSetSha256"), "c21_interrogation.ruleSetSha256"
    )
    default_design_fp = _validate_sha256_prefixed(
        (inputs.c21_interrogation or {}).get("designFingerprint"), "c21_interrogation.designFingerprint"
    )
    default_interr_status = _validate_c21_field(
        "/interrogation/status", (inputs.c21_interrogation or {}).get("status"), allow_none=True
    )
    default_cost_guard = _validate_c21_field(
        "/interrogation/costGuardOutcome", (inputs.c21_interrogation or {}).get("costGuardOutcome"), allow_none=True
    )

    root = ensure_mode_root(mode_root, privacy_mode)
    assert_no_symlink_ancestors(root)

    secret = hmac_secret if hmac_secret is not None else os.urandom(32)
    pseudo = Pseudonymizer(secret)
    estate_id = validate_estate_id(inputs.estate_id)
    snapshot_id = validate_snapshot_id(inputs.snapshot_id or make_snapshot_id(inputs.generated_utc))
    generated_utc = inputs.generated_utc or dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    estimated_bytes = max(
        65536,
        len(json.dumps(inputs.host_pools)) * 4
        + len(json.dumps(inputs.findings)) * 4
        + len(json.dumps(inputs.vault_records)) * 4,
    )

    with acquire_write_lock(root):
        check_build_capacity(root, estimated_bytes, reserve_bytes=reserve_bytes)
        staging_dir = root / f".staging-{uuid.uuid4().hex}"
        staging_dir.mkdir(parents=True, exist_ok=False)
        if os.name != "nt":
            os.chmod(staging_dir, 0o700)

        try:
            db_path = staging_dir / "estate.sqlite"
            conn = sqlite3.connect(str(db_path))
            try:
                if hasattr(conn, "enable_load_extension"):
                    conn.enable_load_extension(False)
                _create_schema(conn)

                # Meta (NO dbSha256, dbSizeBytes, or totalFootprintBytes!)
                meta_items = {
                    "schemaVersion": "1.0.0",
                    "dbSchemaVersion": "3",
                    "privacyMode": privacy_mode,
                    "estateId": estate_id,
                    "snapshotId": snapshot_id,
                    "generatedUtc": generated_utc,
                    "assessPin": json.dumps(inputs.assess_pin, sort_keys=True, separators=(",", ":")),
                    "collectionScope": json.dumps(inputs.collection_scope, sort_keys=True, separators=(",", ":")),
                    "coverage": inputs.coverage,
                    "collectionStatus": inputs.collection_status,
                }
                conn.execute("PRAGMA user_version = 3")
                conn.executemany("INSERT INTO meta (key, value) VALUES (?, ?)", list(meta_items.items()))

                sources: list[dict[str, Any]] = []
                inv_counts = {"observed": 0, "approved": 0, "proposed": 0}

                def track_source(contract: str, prov: str, recs: list[dict[str, Any]], comp: str = "complete") -> None:
                    if not recs:
                        return
                    s_entry: dict[str, Any] = {
                        "contract": contract,
                        "schemaVersion": "1.0.0",
                        "provenance": prov,
                        "sourcePrivacyClass": derive_source_privacy_class(contract),
                        "sha256": _hash_records_sha(recs),
                        "capturedUtc": inputs.captured_utc,
                        "completeness": comp,
                        "recordCount": len(recs),
                    }
                    if inputs.source_window_start_utc:
                        s_entry["windowStartUtc"] = inputs.source_window_start_utc
                    if inputs.source_window_end_utc:
                        s_entry["windowEndUtc"] = inputs.source_window_end_utc
                    sources.append(s_entry)
                    inv_counts[prov] += len(recs)

                # 1. C11 host pools (built-in C15 default-deny in redacted mode).
                c11_class = derive_source_privacy_class("C11")
                c11_comp = "truncated" if inputs.collection_status == "truncated" else (
                    "partial-scope" if inputs.coverage == "partial" else "complete"
                )
                norm_pools: list[dict[str, Any]] = []
                for p in inputs.host_pools:
                    hp_id = pseudo.pseudonymize("hp", p["hostPoolId"]) if privacy_mode == "redacted" else p["hostPoolId"]
                    raw_tags_str = p.get("rawTags") or ""
                    tag_digest = hmac.new(secret, f"tg:{raw_tags_str}".encode(), hashlib.sha256).hexdigest()[:16]
                    # Drop raw tags, errors, and raw hostnames completely in redacted mode!
                    kept_tags = sanitize_text(raw_tags_str, MAX_RAW_LOCAL_FREE_TEXT, MAX_RAW_LOCAL_FREE_TEXT) if privacy_mode == "raw-local" else None
                    kept_err = sanitize_text(p.get("rawError") or "", MAX_RAW_LOCAL_FREE_TEXT, MAX_RAW_LOCAL_FREE_TEXT) if privacy_mode == "raw-local" else None
                    kept_name = sanitize_text(p.get("rawName") or "", MAX_RAW_LOCAL_FREE_TEXT, MAX_RAW_LOCAL_FREE_TEXT) if privacy_mode == "raw-local" else None
                    row = {
                        "hostPoolId": hp_id,
                        "region": sanitize_text(p.get("region", "unknown"), 40, 40),
                        "poolType": sanitize_text(p.get("poolType", "pooled"), 20, 20),
                        "loadBalancer": sanitize_text(p.get("loadBalancer", "breadth-first"), 32, 32),
                        "vmSku": sanitize_text(p.get("vmSku", "Standard_D4s_v5"), 48, 48),
                        "sessionHostCount": int(p.get("sessionHostCount", 0)),
                        "maxSessionLimit": p.get("maxSessionLimit"),
                        "drainModeCount": int(p.get("drainModeCount", 0)),
                        "scalingPlanMethod": p.get("scalingPlanMethod"),
                        "entraSso": p.get("entraSso"),
                        "tagDigest": f"tg-{tag_digest}",
                        "rawTags": kept_tags,
                        "rawError": kept_err,
                        "rawName": kept_name,
                        "assessRefs": sorted(set(p.get("assessRefs", []))),
                    }
                    norm_pools.append(row)
                    conn.execute(
                        """
                        INSERT INTO facts_c11 (
                            hostPoolId, region, poolType, loadBalancer, vmSku, sessionHostCount,
                            maxSessionLimit, drainModeCount, scalingPlanMethod, entraSso,
                            tagDigest, rawTags, rawError, rawName, provenance, source_privacy_class
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            row["hostPoolId"], row["region"], row["poolType"], row["loadBalancer"],
                            row["vmSku"], row["sessionHostCount"], row["maxSessionLimit"],
                            row["drainModeCount"], row["scalingPlanMethod"], row["entraSso"],
                            row["tagDigest"], row["rawTags"], row["rawError"], row["rawName"],
                            c11_prov, c11_class,
                        ),
                    )
                track_source("C11", c11_prov, inputs.host_pools, comp=c11_comp)

                # 2. C21 findings (with input_provenance + interrogation fingerprints + subjects).
                c21_prov = _classify_contract_provenance("C21", inputs)
                c21_class = derive_source_privacy_class("C21")
                norm_findings: list[dict[str, Any]] = []
                for f in inputs.findings:
                    subjects_raw = f.get("subjects") or []
                    if not isinstance(subjects_raw, list):
                        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "invalid subjects list on C21 finding")
                    norm_subjects: list[dict[str, str]] = []
                    for subj in subjects_raw:
                        if not isinstance(subj, dict) or not isinstance(subj.get("id"), str) or not subj["id"]:
                            raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "invalid subject entry on C21 finding")
                        raw_sid = subj["id"]
                        prefix = raw_sid.split("-", 1)[0] if "-" in raw_sid else ""
                        skind = str(subj.get("kind") or _subject_kind_from_id(raw_sid))
                        if privacy_mode == "redacted":
                            sid = pseudo.pseudonymize(prefix if prefix in _SUBJECT_KIND_BY_PREFIX else "ent", raw_sid)
                        else:
                            sid = raw_sid
                        s_out = _validate_c21_field(
                            "/results/*/subjects/*/outcome",
                            subj.get("outcome", f["outcome"]),
                            allow_none=False,
                        )
                        norm_subjects.append({"id": sid, "kind": skind, "outcome": str(s_out)})

                    explicit_scope_kind = f.get("scopeKind")
                    raw_hp = f.get("hostPoolId")
                    if len(norm_subjects) > 1 or explicit_scope_kind == "multi-subject":
                        scope_kind = "multi-subject"
                        hp_ref: str | None = None
                    elif raw_hp:
                        scope_kind = "host-pool"
                        hp_ref = pseudo.pseudonymize("hp", str(raw_hp)) if privacy_mode == "redacted" else str(raw_hp)
                    elif explicit_scope_kind == "other" or (
                        len(norm_subjects) == 1 and not norm_subjects[0]["id"].startswith("est-")
                    ):
                        if len(norm_subjects) == 1 and norm_subjects[0]["id"].startswith("hp-") and explicit_scope_kind != "other":
                            scope_kind = "host-pool"
                            hp_ref = norm_subjects[0]["id"]
                        else:
                            scope_kind = "other"
                            hp_ref = None
                    else:
                        scope_kind = "estate"
                        hp_ref = None

                    input_prov = _infer_c21_input_provenance(f)
                    f_interr = f.get("interrogation") if isinstance(f.get("interrogation"), dict) else {}
                    rule_set_sha = _validate_sha256_prefixed(
                        f.get("ruleSetSha256") or f.get("rule_set_sha256") or f_interr.get("ruleSetSha256") or default_rule_sha,
                        "findings[].ruleSetSha256",
                    )
                    design_fp = _validate_sha256_prefixed(
                        f.get("designFingerprint") or f.get("design_fingerprint") or f_interr.get("designFingerprint") or default_design_fp,
                        "findings[].designFingerprint",
                    )
                    scope_dig = _validate_sha256_prefixed(
                        f.get("assessmentScopeDigest") or f.get("assessment_scope_digest") or default_scope_digest,
                        "findings[].assessmentScopeDigest",
                    )
                    f_reason = _validate_c21_field("/results/*/reason", f.get("reason"), allow_none=True)
                    f_interr_status = _validate_c21_field(
                        "/interrogation/status",
                        f.get("interrogationStatus")
                        or f.get("interrogation_status")
                        or f_interr.get("status")
                        or default_interr_status,
                        allow_none=True,
                    )
                    f_cost_guard = _validate_c21_field(
                        "/interrogation/costGuardOutcome",
                        f.get("costGuardOutcome")
                        or f.get("cost_guard_outcome")
                        or f_interr.get("costGuardOutcome")
                        or default_cost_guard,
                        allow_none=True,
                    )
                    sev = str(f["severity"])
                    sev_rank = int(f["severityRank"]) if f.get("severityRank") is not None else SEVERITY_RANK_MAP.get(sev, 2)
                    cur = conn.execute(
                        """
                        INSERT INTO findings_c21 (
                            checkId, hostPoolId, scope_kind, pillar, plane, severity, severityRank,
                            outcome, reason, subjectCount, input_provenance, rule_set_sha256,
                            design_fingerprint, assessment_scope_digest, interrogation_status,
                            cost_guard_outcome, provenance, source_privacy_class
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            f["checkId"], hp_ref, scope_kind, f["pillar"], f.get("plane"),
                            sev, sev_rank, f["outcome"], f_reason,
                            int(f.get("subjectCount", len(norm_subjects) if norm_subjects else 1)),
                            input_prov, rule_set_sha, design_fp, scope_dig,
                            f_interr_status, f_cost_guard, c21_prov, c21_class,
                        ),
                    )
                    finding_row_id = cur.lastrowid
                    for subj in norm_subjects:
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO finding_subjects_c21 (
                                finding_row_id, subject_id, subject_kind, outcome
                            ) VALUES (?, ?, ?, ?)
                            """,
                            (finding_row_id, subj["id"], subj["kind"], subj["outcome"]),
                        )
                    norm_findings.append({
                        "checkId": f["checkId"],
                        "hostPoolId": hp_ref,
                        "scopeKind": scope_kind,
                        "subjects": norm_subjects,
                        "pillar": f["pillar"],
                        "plane": f.get("plane"),
                        "severity": sev,
                        "severityRank": sev_rank,
                        "outcome": f["outcome"],
                        "reason": f_reason,
                        "inputProvenance": input_prov,
                    })
                track_source("C21", c21_prov, inputs.findings, comp=c11_comp)

                # 3. C25 benchmarks.
                c25_prov = _classify_contract_provenance("C25", inputs)
                c25_class = derive_source_privacy_class("C25")
                for b in inputs.benchmarks:
                    hp_ref = b.get("hostPoolId")
                    if hp_ref and privacy_mode == "redacted":
                        hp_ref = pseudo.pseudonymize("hp", hp_ref)
                    conn.execute(
                        """
                        INSERT INTO benchmarks_c25 (
                            runId, hostPoolId, tier, status, vmSku, logonP95Sec,
                            rttP95Ms, completedUtc, provenance, source_privacy_class
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            b["runId"], hp_ref, b["tier"], b["status"], b["vmSku"],
                            b.get("logonP95Sec"), b.get("rttP95Ms"), b["completedUtc"],
                            c25_prov, c25_class,
                        ),
                    )
                track_source("C25", c25_prov, inputs.benchmarks)

                # 4. C35 fitness outcomes (default-deny /notes in redacted mode!).
                c35_class = derive_source_privacy_class("C35")
                c35_by_prov: dict[str, list[dict[str, Any]]] = {}
                for fo in inputs.fitness_outcomes:
                    fo_prov = fo.get("provenance") if "C35" in inputs.pipeline_verified_contracts else "proposed"
                    if fo_prov not in ("observed", "proposed"):
                        fo_prov = "proposed"
                    kept_notes = (
                        sanitize_text(fo.get("notes") or "", MAX_RAW_LOCAL_FREE_TEXT, MAX_RAW_LOCAL_FREE_TEXT)
                        if privacy_mode == "raw-local"
                        else None
                    )
                    conn.execute(
                        """
                        INSERT INTO fitness_c35 (
                            planId, sourceContract, ring, soakStage, verdict,
                            rollbackTriggered, generatedUtc, notes, provenance, source_privacy_class
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            fo["planId"], fo["sourceContract"], fo["ring"], fo.get("soakStage"),
                            fo["verdict"], 1 if fo.get("rollbackTriggered") else 0,
                            fo["generatedUtc"], kept_notes, fo_prov, c35_class,
                        ),
                    )
                    c35_by_prov.setdefault(fo_prov, []).append(fo)
                for prov, recs in sorted(c35_by_prov.items()):
                    track_source("C35", prov, recs)

                # 5. Vault records (C18 / RAID / runbooks / episodes) + FTS5.
                vault_by_key: dict[tuple[str, str], list[dict[str, Any]]] = {}
                norm_vault_records: list[dict[str, Any]] = []
                for vr in inputs.vault_records:
                    prov = _classify_vault_provenance(vr)
                    contract = vr.get("contract", "vault-runbook")
                    ent = vr.get("entityId")
                    if ent and privacy_mode == "redacted":
                        prefix = ent.split("-", 1)[0] if "-" in ent else "ent"
                        ent = pseudo.pseudonymize(prefix if prefix in _SUBJECT_KIND_BY_PREFIX else "ent", ent)
                    assess_refs = sorted(set(vr.get("assessRefs", [])))
                    norm_vr = dict(vr)
                    norm_vr["entityId"] = ent
                    norm_vr["provenance"] = prov
                    if privacy_mode == "redacted":
                        if contract in _REDACT_DROP_VAULT_CONTRACTS:
                            norm_vr["bodyMd"] = None
                            norm_vr["summary"] = None
                        else:
                            norm_vr["bodyMd"] = None
                            norm_vr["summary"] = None
                        body_clean = ""
                        source_path_val = None
                        meta_tokens = [
                            sanitize_text(tok, 128, 128)
                            for tok in (vr.get("recordType"), vr.get("severity"), vr.get("status"), *assess_refs)
                            if isinstance(tok, str) and tok
                        ]
                        fts_body = sanitize_text(" ".join(meta_tokens), MAX_FTS_BODY_BYTES, MAX_FTS_BODY_BYTES)
                    else:
                        body_clean = _truncate_fts_body(vr.get("bodyMd", vr.get("summary", "")) or "")
                        source_path_val = vr.get("sourcePath")
                        fts_body = sanitize_text(f"{body_clean} {' '.join(assess_refs)}", MAX_FTS_BODY_BYTES, MAX_FTS_BODY_BYTES)

                    conn.execute(
                        """
                        INSERT INTO vault_records (
                            recordId, contract, recordType, entityId, severity, severityRank,
                            status, provenance, body_md, source_path, source_commit, blob_sha,
                            assess_refs_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            vr["recordId"], contract, vr.get("recordType", "runbook"), ent,
                            vr.get("severity"), int(vr.get("severityRank", 3)),
                            vr.get("status", "accepted"), prov, body_clean,
                            source_path_val, vr.get("sourceCommit"), vr.get("blobSha"),
                            json.dumps(assess_refs),
                        ),
                    )
                    fts_title = sanitize_text(f"{vr['recordId']} {vr.get('recordType', '')}", 160, 160)
                    conn.execute(
                        """
                        INSERT INTO docs_fts (doc_id, scope, entity_id, provenance, privacy_mode, title, body)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (vr["recordId"], "vault", ent or "", prov, privacy_mode, fts_title, fts_body),
                    )
                    norm_vault_records.append(norm_vr)
                    vault_by_key.setdefault((contract, prov), []).append(norm_vr)
                for (contract, prov), recs in sorted(vault_by_key.items()):
                    track_source(contract, prov, recs)

                # 6. Pinned avd-assess bundle docs (approved).
                if inputs.assess_docs:
                    for ad in inputs.assess_docs:
                        clean_body = _truncate_fts_body(ad.get("body", ""))
                        conn.execute(
                            """
                            INSERT INTO docs_fts (doc_id, scope, entity_id, provenance, privacy_mode, title, body)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                ad["id"], "assess", "", "approved", privacy_mode,
                                sanitize_text(ad.get("title", ad["id"]), 200, 200),
                                clean_body,
                            ),
                        )
                    track_source("avd-assess-bundle", "approved", inputs.assess_docs)

                # 7. Canonical Estate Cards (one per host pool, excluding proposed records from default cards!).
                card_count = 0
                built_cards: list[dict[str, Any]] = []
                approved_vault = [vr for vr in norm_vault_records if vr.get("provenance") == "approved"]
                obs_findings = norm_findings if c21_prov == "observed" else []
                obs_benchmarks = inputs.benchmarks if c25_prov == "observed" else []
                for p in norm_pools:
                    hp_id = p["hostPoolId"]
                    hp_findings = [
                        f for f in obs_findings
                        if f.get("scopeKind") == "estate"
                        or f.get("hostPoolId") == hp_id
                        or any(s["id"] == hp_id for s in f.get("subjects", []))
                    ]
                    hp_bench = [b for b in obs_benchmarks if b.get("hostPoolId") == hp_id and b.get("status") in ("completed", "passed")]
                    hp_dec = [v for v in approved_vault if v.get("contract") == "vault-c18" and v.get("entityId") == hp_id]
                    hp_raid = [v for v in approved_vault if v.get("contract") == "vault-raid" and v.get("entityId") == hp_id]
                    hp_refs = sorted(set(p.get("assessRefs", []) + [r for v in hp_dec + hp_raid for r in v.get("assessRefs", [])]))
                    body_md = render_host_pool_body(
                        hp_id,
                        snapshot_id,
                        p,
                        hp_findings,
                        hp_bench,
                        hp_dec,
                        hp_raid,
                        privacy_mode,
                    )
                    # Add searchable benchmark/fitness/finding identifiers into card body cleanly.
                    extra_tokens = []
                    for b in hp_bench:
                        extra_tokens.append(b["runId"])
                    for fo in inputs.fitness_outcomes:
                        if fo.get("provenance") == "observed" and "C35" in inputs.pipeline_verified_contracts:
                            extra_tokens.append(fo["planId"])
                    if extra_tokens:
                        body_md += f"- **Linked runs:** {', '.join(f'`{t}`' for t in sorted(set(extra_tokens)))}.\n"
                    if hp_refs:
                        body_md += f"- **Assess refs:** {', '.join(f'`{r}`' for r in hp_refs)}.\n"

                    prov_tiers = ["observed"]
                    if hp_dec or hp_raid or hp_refs:
                        prov_tiers.append("approved")
                    contracts_used = ["C11"]
                    if hp_findings:
                        contracts_used.append("C21")
                    if hp_bench:
                        contracts_used.append("C25")
                    vault_used = sorted({v["contract"] for v in hp_dec + hp_raid})
                    card = generate_card(
                        card_type="host-pool",
                        entity_id=hp_id,
                        estate_id=estate_id,
                        snapshot_id=snapshot_id,
                        privacy_mode=privacy_mode,
                        provenance_tiers=prov_tiers,
                        structured_source_contracts=contracts_used,
                        vault_sources=vault_used,
                        assess_refs=hp_refs,
                        tags=[p["region"], p["poolType"], p["loadBalancer"]],
                        body_md=body_md,
                    )
                    conn.execute(
                        """
                        INSERT INTO cards (
                            card_id, snapshot_id, card_type, entity_id, provenance_tiers_json,
                            privacy_mode, metadata_sha256, body_sha256, metadata_json, body_md
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            card["card_id"], card["snapshot_id"], card["card_type"], card["entity_id"],
                            json.dumps(card["provenance_tiers"]), card["privacy_mode"],
                            card["metadata_sha256"], card["body_sha256"],
                            card["metadata_json"], card["body_md"],
                        ),
                    )
                    conn.execute(
                        """
                        INSERT INTO docs_fts (doc_id, scope, entity_id, provenance, privacy_mode, title, body)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            hp_id, "cards", hp_id, "observed", privacy_mode,
                            sanitize_text(f"host-pool {hp_id} {p['region']} {p['vmSku']}", 200, 200),
                            _truncate_fts_body(card["body_md"]),
                        ),
                    )
                    built_cards.append(card)
                    card_count += 1

                conn.commit()
            finally:
                conn.close()

            # Export cards only when explicitly requested.
            if export_cards:
                for card in built_cards:
                    export_card_file(staging_dir, card)

            # Finalize hashes strictly AFTER closing estate.sqlite (non-circular!).
            db_sha = sha256_file(db_path)
            db_size = db_path.stat().st_size
            empty_index = len(sources) == 0

            manifest: dict[str, Any] = {
                "schema": "avd-estate-index/v1",
                "schemaVersion": "1.0.0",
                "estateId": estate_id,
                "snapshotId": snapshot_id,
                "generatedUtc": generated_utc,
                "emptyIndex": empty_index,
                "collectionScope": inputs.collection_scope,
                "coverage": inputs.coverage,
                "collectionStatus": inputs.collection_status,
                "engineTier": engine_tier,
                "privacyMode": privacy_mode,
                "assessPin": inputs.assess_pin,
                "sources": sources,
                "inventoryProvenanceCounts": inv_counts,
                "defaultVisibleProvenanceCounts": {
                    "observed": inv_counts["observed"],
                    "approved": inv_counts["approved"],
                },
                "cardCount": card_count,
                "cardsExported": export_cards,
                "dbSha256": db_sha,
                "dbSizeBytes": db_size,
                "totalFootprintBytes": db_size,
            }
            if inputs.parent_snapshot_id:
                manifest["parentSnapshotId"] = inputs.parent_snapshot_id
            if tier1_config is not None:
                manifest["tier1Config"] = tier1_config

            # Compute manifest byte size accurately for totalFootprintBytes.
            pre_man = json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True).encode("ascii")
            cards_bytes = dir_size_bytes(staging_dir / "cards") if export_cards else 0
            manifest["totalFootprintBytes"] = db_size + len(pre_man) + cards_bytes
            man_bytes = json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True).encode("ascii")
            manifest["totalFootprintBytes"] = db_size + len(man_bytes) + cards_bytes
            # Pad length mismatch stably to exact byte count.
            for _ in range(3):
                man_bytes = json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True).encode("ascii")
                target_fp = db_size + len(man_bytes) + cards_bytes
                if target_fp == manifest["totalFootprintBytes"]:
                    break
                manifest["totalFootprintBytes"] = target_fp

            val_errs = validate_estate_index(manifest)
            if val_errs:
                raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "; ".join(val_errs[:3]))

            atomic_write_bytes(staging_dir / "manifest.json", man_bytes)
            effective_mac_key = mac_key if mac_key is not None else _default_mac_key(root)
            manifest_mac = compute_current_mac(manifest, effective_mac_key)
            atomic_write_bytes(staging_dir / "manifest.mac", (manifest_mac + "\n").encode("ascii"))

            # Transition staging -> sealed
            final_dir = root / "snapshots" / snapshot_id
            os.replace(staging_dir, final_dir)
            fsync_dir(root / "snapshots")

            gen = next_generation(root / "catalog.sqlite")
            state = "sealed"
            if inputs.coverage == "complete" and inputs.collection_status == "complete":
                state = "published"
            record_catalog_entry(root / "catalog.sqlite", manifest, gen, state)

            if state == "published":
                write_current_pointer(
                    root,
                    snapshot_id=snapshot_id,
                    db_sha256=db_sha,
                    generation=gen,
                    estate_id=estate_id,
                    privacy_mode=privacy_mode,
                    mac_key=mac_key,
                )

            return {"manifest": manifest, "snapshotDir": str(final_dir), "state": state, "generation": gen}
        except OSError as exc:
            shutil.rmtree(staging_dir, ignore_errors=True)
            raise C36Error("INSUFFICIENT_CAPACITY", str(exc)) from exc
        except Exception:
            shutil.rmtree(staging_dir, ignore_errors=True)
            raise


def refresh_snapshot(
    mode_root: Path,
    *,
    scope: dict[str, Any],
    estate_id: str,
    assess_pin: dict[str, str],
    arg_fetcher: Callable[[dict[str, Any]], dict[str, Any]],
    kql_fetcher: Callable[[dict[str, Any], str, int], dict[str, Any]],
    budgets: RefreshBudgets | None = None,
    privacy_mode: str = "redacted",
    hmac_secret: bytes | None = None,
    mac_key: bytes | None = None,
    reserve_bytes: int = DEFAULT_RESERVE_BYTES,
) -> dict[str, Any]:
    """Budgeted deterministic refresh feeding into the exact same single-read build pipeline."""
    b = budgets or RefreshBudgets()
    root = ensure_mode_root(mode_root, privacy_mode)

    if b.lookback_hours <= 0 or b.lookback_hours > b.max_lookback_hours:
        raise C36Error("REQUEST_TOO_LARGE", "lookback_hours must be within 1..168 (7d max)")
    if b.table_plan != "Analytics" and not b.allow_paid_scan:
        raise C36Error("REQUEST_TOO_LARGE", "Basic/Auxiliary Log Analytics plans require allow_paid_scan=True")
    if b.max_concurrency > 2 or b.max_concurrency < 1:
        raise C36Error("REQUEST_TOO_LARGE", "refresh concurrency must be 1..2")

    # Minimum cooldown check (override with --force).
    if not b.force:
        cur = read_current_pointer(root, mac_key=mac_key)
        if cur:
            pub = dt.datetime.strptime(cur["publishedUtc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.UTC)
            age_min = (dt.datetime.now(dt.UTC) - pub).total_seconds() / 60.0
            if age_min < b.cooldown_minutes:
                raise C36Error("OPERATION_TIMEOUT", f"refresh cooldown active ({age_min:.1f}m < {b.cooldown_minutes}m)")

    deadline = time.monotonic() + b.deadline_seconds
    arg_calls = 0
    kql_calls = 0
    truncated = False
    incomplete = False

    def _call_with_retry(fn: Callable[[], dict[str, Any]]) -> dict[str, Any]:
        nonlocal incomplete
        for attempt in range(b.max_retries + 1):
            if time.monotonic() >= deadline:
                incomplete = True
                return {"truncated": True, "incomplete": True, "items": []}
            try:
                return fn()
            except TimeoutError:
                if attempt >= b.max_retries:
                    incomplete = True
                    return {"truncated": True, "incomplete": True, "items": []}
                time.sleep(0.01 * (2 ** attempt))
        return {"items": []}

    # Paginated ARG call(s) bounded by max_arg_requests.
    arg_resp = {"items": []}
    if arg_calls < b.max_arg_requests:
        arg_calls += 1
        arg_resp = _call_with_retry(lambda: arg_fetcher(scope))
        if arg_resp.get("truncated"):
            truncated = True
        if arg_resp.get("incomplete"):
            incomplete = True
        if int(arg_resp.get("requestsUsed", 1)) > b.max_arg_requests:
            incomplete = True
            truncated = True

    # Server-side KQL call(s) bounded by max_kql_queries.
    kql_resp = {"items": []}
    if not incomplete and kql_calls < b.max_kql_queries:
        kql_calls += 1
        kql_resp = _call_with_retry(lambda: kql_fetcher(scope, b.table_plan, b.lookback_hours))
        if kql_resp.get("truncated") or kql_resp.get("sampled"):
            truncated = True
        if kql_resp.get("incomplete"):
            incomplete = True

    status = "incomplete" if incomplete else ("truncated" if truncated else "complete")
    coverage = "complete" if scope.get("kind") == "estate" and status == "complete" else "partial"
    now_utc = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    inputs = BuildInputs(
        estate_id=estate_id,
        collection_scope=scope,
        coverage=coverage,
        collection_status=status,
        assess_pin=assess_pin,
        captured_utc=now_utc,
        host_pools=arg_resp.get("hostPools", []),
        findings=arg_resp.get("findings", []),
        benchmarks=kql_resp.get("benchmarks", []),
        pipeline_verified_contracts={"C11", "C21", "C25"} if not incomplete else {"C11"},
    )
    res = build_snapshot(
        root,
        inputs,
        privacy_mode=privacy_mode,
        hmac_secret=hmac_secret,
        mac_key=mac_key,
        reserve_bytes=reserve_bytes,
    )
    res["refreshStats"] = {
        "argRequests": arg_calls,
        "kqlQueries": kql_calls,
        "tablePlan": b.table_plan,
        "lookbackHours": b.lookback_hours,
        "collectionStatus": status,
        "coverage": coverage,
    }
    return res
