"""OS-isolated storage layout, hardened read-only SQLite connections, advisory write lock,
UUID-only reader leases, catalog.sqlite, publication state machine, dual retention prune,
and Cloud Shell preflight probes (foundation contract C36).

Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import time
import urllib.parse
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from ._c36_validators import parse_json_strict, validate_estate_index
from .security import (
    C36Error,
    assert_no_symlink_ancestors,
    assert_safe_file_path,
    check_sentinel,
    compute_current_mac,
    ensure_owner_only_dir,
    read_file_bounded,
    reject_unsafe_root_string,
    sanitize_text,
    validate_snapshot_id,
    verify_current_mac,
)

DEFAULT_RESERVE_BYTES = 256 * 1024 * 1024
DEFAULT_KEEP_SNAPSHOTS = 5
DEFAULT_MAX_STORAGE_MB = 1024
DEFAULT_LEASE_TTL_SECONDS = 60
MAX_ACTIVE_LEASES = 128

VALID_C21_INPUT_PROVENANCE = frozenset({"observed", "declared-confirmed", "declared-prior", "mixed"})

ESTATE_SCHEMA_SQL = """
CREATE TABLE meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE facts_c11 (
    hostPoolId TEXT PRIMARY KEY,
    region TEXT NOT NULL,
    poolType TEXT NOT NULL,
    loadBalancer TEXT NOT NULL,
    vmSku TEXT NOT NULL,
    sessionHostCount INTEGER NOT NULL,
    maxSessionLimit INTEGER,
    drainModeCount INTEGER NOT NULL,
    scalingPlanMethod TEXT,
    entraSso TEXT,
    tagDigest TEXT,
    rawTags TEXT,
    rawError TEXT,
    rawName TEXT,
    provenance TEXT NOT NULL CHECK (provenance = 'observed'),
    source_privacy_class TEXT NOT NULL
);

CREATE TABLE findings_c21 (
    rowId INTEGER PRIMARY KEY AUTOINCREMENT,
    checkId TEXT NOT NULL,
    hostPoolId TEXT,
    scope_kind TEXT NOT NULL DEFAULT 'estate' CHECK (scope_kind IN ('estate', 'host-pool', 'multi-subject', 'other')),
    pillar TEXT NOT NULL,
    plane TEXT,
    severity TEXT NOT NULL,
    severityRank INTEGER NOT NULL,
    outcome TEXT NOT NULL,
    reason TEXT,
    subjectCount INTEGER NOT NULL,
    input_provenance TEXT NOT NULL CHECK (input_provenance IN ('observed', 'declared-confirmed', 'declared-prior', 'mixed')),
    rule_set_sha256 TEXT,
    design_fingerprint TEXT,
    assessment_scope_digest TEXT,
    interrogation_status TEXT,
    cost_guard_outcome TEXT,
    provenance TEXT NOT NULL,
    source_privacy_class TEXT NOT NULL
);

CREATE TABLE finding_subjects_c21 (
    finding_row_id INTEGER NOT NULL,
    subject_id TEXT NOT NULL,
    subject_kind TEXT NOT NULL,
    outcome TEXT NOT NULL,
    PRIMARY KEY (finding_row_id, subject_id)
);

CREATE TABLE benchmarks_c25 (
    runId TEXT PRIMARY KEY,
    hostPoolId TEXT,
    tier TEXT NOT NULL,
    status TEXT NOT NULL,
    vmSku TEXT NOT NULL,
    logonP95Sec REAL,
    rttP95Ms REAL,
    completedUtc TEXT NOT NULL,
    provenance TEXT NOT NULL,
    source_privacy_class TEXT NOT NULL
);

CREATE TABLE fitness_c35 (
    planId TEXT PRIMARY KEY,
    sourceContract TEXT NOT NULL,
    ring TEXT NOT NULL,
    soakStage TEXT,
    verdict TEXT NOT NULL,
    rollbackTriggered INTEGER NOT NULL,
    generatedUtc TEXT NOT NULL,
    notes TEXT,
    provenance TEXT NOT NULL,
    source_privacy_class TEXT NOT NULL
);

CREATE TABLE vault_records (
    recordId TEXT PRIMARY KEY,
    contract TEXT NOT NULL,
    recordType TEXT NOT NULL,
    entityId TEXT,
    severity TEXT,
    severityRank INTEGER NOT NULL,
    status TEXT NOT NULL,
    provenance TEXT NOT NULL,
    body_md TEXT NOT NULL,
    source_path TEXT,
    source_commit TEXT,
    blob_sha TEXT,
    assess_refs_json TEXT NOT NULL
);

CREATE TABLE cards (
    card_id TEXT PRIMARY KEY,
    snapshot_id TEXT NOT NULL,
    card_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    provenance_tiers_json TEXT NOT NULL,
    privacy_mode TEXT NOT NULL,
    metadata_sha256 TEXT NOT NULL,
    body_sha256 TEXT NOT NULL,
    metadata_json TEXT NOT NULL,
    body_md TEXT NOT NULL
);

CREATE VIRTUAL TABLE docs_fts USING fts5(
    doc_id UNINDEXED,
    scope UNINDEXED,
    entity_id UNINDEXED,
    provenance UNINDEXED,
    privacy_mode UNINDEXED,
    title,
    body,
    tokenize='porter unicode61 remove_diacritics 2'
);

CREATE VIEW v_host_pools AS
SELECT
    p.hostPoolId,
    p.region,
    p.poolType,
    p.loadBalancer,
    p.sessionHostCount,
    p.maxSessionLimit,
    p.drainModeCount,
    p.scalingPlanMethod,
    p.entraSso,
    COALESCE((
        SELECT COUNT(*) FROM findings_c21 f
        WHERE f.severity = 'high' AND f.outcome IN ('gap', 'warn')
          AND (
              f.scope_kind = 'estate'
              OR f.hostPoolId = p.hostPoolId
              OR EXISTS (
                  SELECT 1 FROM finding_subjects_c21 fs
                  WHERE fs.finding_row_id = f.rowId
                    AND fs.subject_id = p.hostPoolId
                    AND fs.outcome IN ('gap', 'warn')
              )
          )
          AND f.provenance IN ('observed', 'approved')
    ), 0) AS highFindingCount,
    COALESCE((
        SELECT COUNT(*) FROM findings_c21 f
        WHERE f.severity = 'medium' AND f.outcome IN ('gap', 'warn')
          AND (
              f.scope_kind = 'estate'
              OR f.hostPoolId = p.hostPoolId
              OR EXISTS (
                  SELECT 1 FROM finding_subjects_c21 fs
                  WHERE fs.finding_row_id = f.rowId
                    AND fs.subject_id = p.hostPoolId
                    AND fs.outcome IN ('gap', 'warn')
              )
          )
          AND f.provenance IN ('observed', 'approved')
    ), 0) AS mediumFindingCount,
    p.provenance
FROM facts_c11 p
WHERE p.provenance = 'observed';

CREATE VIEW v_findings_summary AS
SELECT
    checkId,
    pillar,
    plane,
    severity,
    severityRank,
    outcome,
    subjectCount,
    input_provenance,
    provenance
FROM findings_c21
WHERE provenance IN ('observed', 'approved');

CREATE VIEW v_benchmarks_latest AS
SELECT
    runId,
    hostPoolId,
    tier,
    status,
    vmSku,
    logonP95Sec,
    rttP95Ms,
    completedUtc,
    provenance
FROM benchmarks_c25
WHERE status IN ('completed', 'passed')
  AND provenance IN ('observed', 'approved')
ORDER BY completedUtc DESC, runId DESC;

CREATE VIEW v_fitness_outcomes AS
SELECT
    planId,
    sourceContract,
    ring,
    soakStage,
    verdict,
    rollbackTriggered,
    generatedUtc,
    provenance
FROM fitness_c35
WHERE provenance IN ('observed', 'approved')
ORDER BY generatedUtc DESC, planId ASC;

CREATE VIEW v_raid_open AS
SELECT
    recordId,
    recordType,
    entityId,
    severity,
    severityRank,
    status,
    provenance
FROM vault_records
WHERE contract = 'vault-raid'
  AND status IN ('open', 'mitigating', 'blocked')
  AND provenance IN ('observed', 'approved')
ORDER BY severityRank ASC, recordId ASC;
"""


def create_estate_schema(conn: sqlite3.Connection) -> None:
    """Create the C36 SQLite tables and views with provenance CHECK constraints."""
    conn.execute("PRAGMA journal_mode=DELETE")
    conn.executescript(ESTATE_SCHEMA_SQL)

_VERIFIED_DB_SHA_CACHE: set[tuple[str, str]] = set()

ALLOWED_RELATIONS = frozenset({
    "meta",
    "facts_c11",
    "findings_c21",
    "finding_subjects_c21",
    "benchmarks_c25",
    "fitness_c35",
    "vault_records",
    "cards",
    "docs_fts",
    "docs_fts_data",
    "docs_fts_idx",
    "docs_fts_content",
    "docs_fts_docsize",
    "docs_fts_config",
    "v_host_pools",
    "v_findings_summary",
    "v_benchmarks_latest",
    "v_fitness_outcomes",
    "v_raid_open",
    "snapshot_catalog",
})

ALLOWED_SQL_FUNCTIONS = frozenset({
    "bm25",
    "match",
    "snippet",
    "highlight",
    "rank",
    "fts5",
    "count",
    "sum",
    "min",
    "max",
    "avg",
    "coalesce",
    "ifnull",
    "nullif",
    "lower",
    "upper",
    "substr",
    "substring",
    "length",
    "instr",
    "typeof",
    "abs",
    "round",
    "json_extract",
    "json_array_length",
    "like",
    "glob",
    "trim",
    "ltrim",
    "rtrim",
    "replace",
    "printf",
})

_DENIED_AUTHORIZER_ACTIONS = frozenset(
    getattr(sqlite3, name)
    for name in (
        "SQLITE_ATTACH",
        "SQLITE_DETACH",
        "SQLITE_PRAGMA",
        "SQLITE_RECURSIVE",
        "SQLITE_CREATE_VTABLE",
        "SQLITE_DROP_VTABLE",
        "SQLITE_TRANSACTION",
        "SQLITE_SAVEPOINT",
        "SQLITE_ANALYZE",
        "SQLITE_REINDEX",
        "SQLITE_INSERT",
        "SQLITE_UPDATE",
        "SQLITE_DELETE",
        "SQLITE_CREATE_TABLE",
        "SQLITE_CREATE_INDEX",
        "SQLITE_CREATE_TEMP_TABLE",
        "SQLITE_CREATE_TEMP_INDEX",
        "SQLITE_CREATE_TEMP_TRIGGER",
        "SQLITE_CREATE_TEMP_VIEW",
        "SQLITE_CREATE_TRIGGER",
        "SQLITE_CREATE_VIEW",
        "SQLITE_DROP_TABLE",
        "SQLITE_DROP_INDEX",
        "SQLITE_DROP_TEMP_TABLE",
        "SQLITE_DROP_TEMP_INDEX",
        "SQLITE_DROP_TEMP_TRIGGER",
        "SQLITE_DROP_TEMP_VIEW",
        "SQLITE_DROP_TRIGGER",
        "SQLITE_DROP_VIEW",
        "SQLITE_ALTER_TABLE",
    )
    if hasattr(sqlite3, name)
)


def _make_authorizer(allowed_relations: frozenset[str]):
    def authorizer(action: int, arg1: str | None, arg2: str | None, db_name: str | None, source: str | None) -> int:
        # FTS5 internally reads PRAGMA data_version (arg2=None); deny every other PRAGMA.
        if action == sqlite3.SQLITE_PRAGMA and arg1 and arg1.lower() == "data_version" and arg2 is None:
            return sqlite3.SQLITE_OK
        if action in _DENIED_AUTHORIZER_ACTIONS:
            return sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ:
            if arg1 and arg1.lower() in allowed_relations:
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_FUNCTION:
            if arg2 and arg2.lower() in ALLOWED_SQL_FUNCTIONS:
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_DENY

    return authorizer


def build_readonly_sqlite_uri(db_path: Path) -> str:
    """Build a hardened SQLite read-only immutable URI with urllib.parse.quote."""
    posix = db_path.resolve().as_posix()
    if posix.startswith("/"):
        quoted = urllib.parse.quote(posix.lstrip("/"), safe="/:")
        return f"file:///{quoted}?mode=ro&immutable=1"
    quoted = urllib.parse.quote(posix, safe="/:")
    return f"file:///{quoted}?mode=ro&immutable=1"


def apply_sqlite_limits(conn: sqlite3.Connection) -> None:
    if not hasattr(conn, "setlimit"):
        return
    limits = [
        ("SQLITE_LIMIT_LENGTH", 1 * 1024 * 1024),
        ("SQLITE_LIMIT_SQL_LENGTH", 32 * 1024),
        ("SQLITE_LIMIT_EXPR_DEPTH", 32),
        ("SQLITE_LIMIT_COMPOUND_SELECT", 16),
        ("SQLITE_LIMIT_LIKE_PATTERN_LENGTH", 256),
        ("SQLITE_LIMIT_VARIABLE_NUMBER", 128),
        ("SQLITE_LIMIT_ATTACHED", 0),
    ]
    for name, cap in limits:
        cat = getattr(sqlite3, name, None)
        if cat is not None:
            conn.setlimit(cat, cap)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def fsync_dir(path: Path) -> None:
    if os.name == "nt":
        return
    fd = os.open(str(path), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_write_bytes(dest: Path, data: bytes) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.parent / f".tmp-{uuid.uuid4().hex}"
    try:
        with tmp.open("wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, dest)
        fsync_dir(dest.parent)
    except OSError:
        with contextlib.suppress(OSError):
            tmp.unlink(missing_ok=True)
        raise


def ensure_mode_root(mode_root: Path, privacy_mode: str) -> Path:
    """Create or verify an OS-isolated privacy root and its .privacy-mode sentinel."""
    if privacy_mode not in ("redacted", "raw-local"):
        raise C36Error("NOT_FOUND", "invalid privacy mode")
    root = reject_unsafe_root_string(mode_root)
    ensure_owner_only_dir(root)
    sentinel = root / ".privacy-mode"
    if not sentinel.exists():
        atomic_write_bytes(sentinel, f"{privacy_mode}\n".encode("ascii"))
    else:
        check_sentinel(root, privacy_mode)
    ensure_owner_only_dir(root / "snapshots")
    ensure_owner_only_dir(root / ".leases")
    init_catalog_db(root / "catalog.sqlite")
    return root


def _default_mac_key(mode_root: Path) -> bytes:
    """Per-root HMAC key file stored outside snapshots/ (owner-only)."""
    key_path = mode_root / ".current.mac.key"
    if key_path.exists():
        assert_safe_file_path(key_path)
        return key_path.read_bytes()
    key = os.urandom(32)
    atomic_write_bytes(key_path, key)
    if os.name != "nt":
        os.chmod(key_path, 0o600)
    return key


def read_current_pointer(mode_root: Path, mac_key: bytes | None = None) -> dict[str, Any] | None:
    cur_path = mode_root / "current.json"
    if not cur_path.exists():
        return None
    assert_safe_file_path(cur_path)
    payload = parse_json_strict(cur_path.read_bytes().decode("utf-8"))
    if not isinstance(payload, dict):
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "current.json is not an object")
    key = mac_key if mac_key is not None else _default_mac_key(mode_root)
    if not verify_current_mac(payload, key):
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "current.json MAC verification failed")
    validate_snapshot_id(payload["snapshotId"])
    return payload


def write_current_pointer(
    mode_root: Path,
    snapshot_id: str,
    db_sha256: str,
    generation: int,
    estate_id: str,
    privacy_mode: str,
    mac_key: bytes | None = None,
) -> dict[str, Any]:
    key = mac_key if mac_key is not None else _default_mac_key(mode_root)
    payload: dict[str, Any] = {
        "schema": "avd-estate-current/v1",
        "snapshotId": snapshot_id,
        "dbSha256": db_sha256,
        "generation": generation,
        "estateId": estate_id,
        "privacyMode": privacy_mode,
        "publishedUtc": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    payload["mac"] = compute_current_mac(payload, key)
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    atomic_write_bytes(mode_root / "current.json", raw)
    return payload


def open_readonly_sqlite(
    db_path: Path,
    *,
    expected_mode: str,
    expected_sha256: str | None = None,
    verify_sha_once: bool = True,
    allowed_relations: frozenset[str] = ALLOWED_RELATIONS,
) -> sqlite3.Connection:
    """Open an immutable sealed SQLite DB with full symlink, URI, limit, and authorizer hardening."""
    db_path = reject_unsafe_root_string(db_path)
    assert_no_symlink_ancestors(db_path)
    assert_safe_file_path(db_path)

    if expected_sha256 is not None:
        cache_key = (str(db_path.resolve()), expected_sha256)
        if not verify_sha_once or cache_key not in _VERIFIED_DB_SHA_CACHE:
            actual_sha = sha256_file(db_path)
            if actual_sha != expected_sha256:
                raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "dbSha256 mismatch")
            _VERIFIED_DB_SHA_CACHE.add(cache_key)

    uri = build_readonly_sqlite_uri(db_path)
    conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
    try:
        if hasattr(conn, "enable_load_extension"):
            conn.enable_load_extension(False)
        apply_sqlite_limits(conn)
        conn.row_factory = sqlite3.Row
        try:
            ver_row = conn.execute("SELECT value FROM meta WHERE key = ?", ("dbSchemaVersion",)).fetchone()
            if ver_row is None or int(ver_row["value"]) < 3:
                raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "snapshot SQLite schema is incompatible; rebuild snapshot")
            uv_row = conn.execute("PRAGMA user_version").fetchone()
            if uv_row is None or int(uv_row[0]) < 3:
                raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "snapshot SQLite user_version is incompatible; rebuild snapshot")
            conn.execute(
                "SELECT input_provenance, scope_kind, reason, interrogation_status, cost_guard_outcome "
                "FROM findings_c21 LIMIT 0"
            )
            conn.execute("SELECT finding_row_id FROM finding_subjects_c21 LIMIT 0")
            if expected_mode == "redacted":
                leaked_vr = conn.execute(
                    "SELECT COUNT(*) FROM vault_records WHERE body_md != ''"
                ).fetchone()
                if leaked_vr is None or int(leaked_vr[0]) != 0:
                    raise C36Error(
                        "INCOMPATIBLE_SCHEMA_VERSION",
                        "redacted snapshot contains non-empty vault body_md; rebuild snapshot",
                    )
                fts_rows = conn.execute(
                    "SELECT df.doc_id, df.title, df.body, vr.recordId, vr.recordType, vr.severity, vr.status, vr.assess_refs_json "
                    "FROM docs_fts df "
                    "LEFT JOIN vault_records vr ON vr.recordId = df.doc_id "
                    "WHERE df.scope = 'vault'"
                ).fetchall()
                for frow in fts_rows:
                    if frow["recordId"] is None:
                        raise C36Error(
                            "INCOMPATIBLE_SCHEMA_VERSION",
                            "redacted snapshot docs_fts contains unverified vault entry; rebuild snapshot",
                        )
                    refs = json.loads(frow["assess_refs_json"])
                    allowed_body_tokens = {
                        part
                        for tok in (frow["recordId"], frow["recordType"], frow["severity"], frow["status"], *refs)
                        if isinstance(tok, str) and tok
                        for part in sanitize_text(tok, 128, 128).split()
                    }
                    body_val = frow["body"] or ""
                    if any(part not in allowed_body_tokens for part in body_val.split()):
                        raise C36Error(
                            "INCOMPATIBLE_SCHEMA_VERSION",
                            "redacted snapshot docs_fts contains unredacted vault body text; rebuild snapshot",
                        )
                    allowed_title_tokens = {
                        part
                        for tok in (frow["recordId"], frow["recordType"])
                        if isinstance(tok, str) and tok
                        for part in sanitize_text(tok, 160, 160).split()
                    }
                    title_val = frow["title"] or ""
                    if any(part not in allowed_title_tokens for part in title_val.split()):
                        raise C36Error(
                            "INCOMPATIBLE_SCHEMA_VERSION",
                            "redacted snapshot docs_fts contains unredacted vault title text; rebuild snapshot",
                        )
        except (sqlite3.DatabaseError, ValueError, TypeError) as exc:
            raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "snapshot SQLite schema is incompatible; rebuild snapshot") from exc
        conn.set_authorizer(_make_authorizer(allowed_relations))
        row = conn.execute("SELECT value FROM meta WHERE key = ?", ("privacyMode",)).fetchone()
        if row is None or row["value"] != expected_mode:
            raise C36Error("NOT_FOUND", "database privacyMode does not match active profile")
        return conn
    except Exception:
        conn.close()
        raise


def init_catalog_db(catalog_path: Path) -> None:
    conn = sqlite3.connect(str(catalog_path))
    try:
        if hasattr(conn, "enable_load_extension"):
            conn.enable_load_extension(False)
        conn.execute("PRAGMA journal_mode=DELETE")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS snapshot_catalog (
                snapshot_id TEXT PRIMARY KEY,
                parent_snapshot_id TEXT,
                generation INTEGER NOT NULL,
                state TEXT NOT NULL,
                coverage TEXT NOT NULL,
                collection_status TEXT NOT NULL,
                captured_min_utc TEXT,
                captured_max_utc TEXT,
                db_sha256 TEXT NOT NULL,
                db_size_bytes INTEGER NOT NULL,
                total_footprint_bytes INTEGER NOT NULL,
                assess_commit TEXT NOT NULL
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def record_catalog_entry(catalog_path: Path, manifest: dict[str, Any], generation: int, state: str) -> None:
    init_catalog_db(catalog_path)
    captured = [s["capturedUtc"] for s in manifest.get("sources", [])] or [manifest["generatedUtc"]]
    conn = sqlite3.connect(str(catalog_path))
    try:
        conn.execute(
            """
            INSERT OR REPLACE INTO snapshot_catalog (
                snapshot_id, parent_snapshot_id, generation, state, coverage, collection_status,
                captured_min_utc, captured_max_utc, db_sha256, db_size_bytes,
                total_footprint_bytes, assess_commit
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                manifest["snapshotId"],
                manifest.get("parentSnapshotId"),
                generation,
                state,
                manifest["coverage"],
                manifest["collectionStatus"],
                min(captured),
                max(captured),
                manifest["dbSha256"],
                manifest["dbSizeBytes"],
                manifest["totalFootprintBytes"],
                manifest["assessPin"]["commit"],
            ),
        )
        conn.commit()
    finally:
        conn.close()


def next_generation(catalog_path: Path) -> int:
    init_catalog_db(catalog_path)
    conn = sqlite3.connect(str(catalog_path))
    try:
        row = conn.execute("SELECT COALESCE(MAX(generation), 0) FROM snapshot_catalog").fetchone()
        return int(row[0]) + 1
    finally:
        conn.close()


def list_catalog_entries(catalog_path: Path) -> list[dict[str, Any]]:
    if not catalog_path.exists():
        return []
    conn = sqlite3.connect(str(catalog_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT * FROM snapshot_catalog ORDER BY generation DESC, snapshot_id DESC"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def verify_catalog_against_manifests(mode_root: Path) -> list[dict[str, Any]]:
    """Fail closed if catalog.sqlite disagrees with on-disk sealed/published manifest.json."""
    entries = list_catalog_entries(mode_root / "catalog.sqlite")
    verified: list[dict[str, Any]] = []
    for entry in entries:
        if entry["state"] == "retired":
            continue
        snap_dir = mode_root / "snapshots" / entry["snapshot_id"]
        man_path = snap_dir / "manifest.json"
        if not man_path.is_file():
            raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "catalog references missing manifest")
        assert_no_symlink_ancestors(man_path)
        raw_man, _ = read_file_bounded(man_path)
        manifest = parse_json_strict(raw_man.decode("utf-8"))
        if validate_estate_index(manifest):
            raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "manifest failed C36 validation")
        if manifest["dbSha256"] != entry["db_sha256"] or manifest["snapshotId"] != entry["snapshot_id"]:
            raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "catalog/manifest hash mismatch")
        verified.append({**entry, "manifest": manifest})
    return verified


def reconcile_orphans(mode_root: Path) -> list[str]:
    """Startup recovery on write-lock acquisition: remove .staging-* leftovers and mark missing retired."""
    cleaned: list[str] = []
    for child in list(mode_root.iterdir()):
        if child.is_dir() and child.name.startswith(".staging-"):
            shutil.rmtree(child, ignore_errors=True)
            cleaned.append(child.name)
    cat_path = mode_root / "catalog.sqlite"
    if cat_path.exists():
        conn = sqlite3.connect(str(cat_path))
        try:
            rows = conn.execute(
                "SELECT snapshot_id FROM snapshot_catalog WHERE state IN ('staging', 'sealed')"
            ).fetchall()
            for (sid,) in rows:
                if not (mode_root / "snapshots" / sid / "manifest.json").is_file():
                    conn.execute("UPDATE snapshot_catalog SET state = 'retired' WHERE snapshot_id = ?", (sid,))
                    cleaned.append(f"retired:{sid}")
            conn.commit()
        finally:
            conn.close()
    return cleaned


@contextlib.contextmanager
def acquire_write_lock(mode_root: Path, timeout_ms: int = 5000) -> Iterator[Path]:
    """Non-blocking advisory .write.lock polled against a monotonic deadline."""
    lock_path = mode_root / ".write.lock"
    deadline = time.monotonic() + (timeout_ms / 1000.0)
    fh = lock_path.open("a+b")
    locked = False
    try:
        while True:
            try:
                if os.name == "nt":
                    import msvcrt

                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                locked = True
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise C36Error("OPERATION_TIMEOUT", "could not acquire write lock within deadline") from None
                time.sleep(0.025)
        reconcile_orphans(mode_root)
        yield lock_path
    finally:
        if locked:
            with contextlib.suppress(OSError):
                if os.name == "nt":
                    import msvcrt

                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        fh.close()


def _cleanup_expired_leases(leases_dir: Path, now_utc: dt.datetime) -> set[str]:
    active_ids: set[str] = set()
    if not leases_dir.is_dir():
        return active_ids
    for p in list(leases_dir.glob("*.json")):
        try:
            data = parse_json_strict(p.read_bytes().decode("utf-8"))
            exp = dt.datetime.strptime(data["expiresUtc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.UTC)
            if exp <= now_utc:
                with contextlib.suppress(OSError):
                    p.unlink(missing_ok=True)
            else:
                active_ids.add(str(data["uuid"]))
        except (OSError, ValueError, KeyError, TypeError):
            with contextlib.suppress(OSError):
                p.unlink(missing_ok=True)
    return active_ids


@contextlib.contextmanager
def acquire_reader_lease(mode_root: Path, ttl_seconds: int = DEFAULT_LEASE_TTL_SECONDS) -> Iterator[Path]:
    """Register a UUID-only TTL-capped reader lease (zero PID/host/user strings)."""
    leases_dir = mode_root / ".leases"
    ensure_owner_only_dir(leases_dir)
    now = dt.datetime.now(dt.UTC)
    active = _cleanup_expired_leases(leases_dir, now)
    if len(active) >= MAX_ACTIVE_LEASES:
        raise C36Error("INSUFFICIENT_CAPACITY", "too many active reader leases")
    ttl = max(1, min(int(ttl_seconds), DEFAULT_LEASE_TTL_SECONDS))
    lease_uuid = uuid.uuid4().hex
    lease_path = leases_dir / f"{lease_uuid}.json"
    expires = (now + dt.timedelta(seconds=ttl)).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {"uuid": lease_uuid, "expiresUtc": expires}
    atomic_write_bytes(lease_path, json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("ascii"))
    try:
        yield lease_path
    finally:
        with contextlib.suppress(OSError):
            lease_path.unlink(missing_ok=True)


def active_lease_count(mode_root: Path) -> int:
    return len(_cleanup_expired_leases(mode_root / ".leases", dt.datetime.now(dt.UTC)))


def check_build_capacity(mode_root: Path, estimated_build_bytes: int, reserve_bytes: int = DEFAULT_RESERVE_BYTES) -> int:
    """Enforce dynamic peak-storage check: 2.5 * estimatedBuildBytes + reserveBytes."""
    usage = shutil.disk_usage(mode_root)
    required = int(2.5 * max(estimated_build_bytes, 4096)) + reserve_bytes
    if usage.free < required:
        raise C36Error("INSUFFICIENT_CAPACITY", "insufficient disk space for staging build")
    return usage.free


def dir_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def prune_snapshots(
    mode_root: Path,
    *,
    keep_snapshots: int = DEFAULT_KEEP_SNAPSHOTS,
    max_storage_mb: int = DEFAULT_MAX_STORAGE_MB,
    has_external_active_leases: bool | None = None,
    mac_key: bytes | None = None,
) -> dict[str, Any]:
    """Dual count+capacity retention prune respecting Decision 0016 (never delete last copy),
    active current.json, active leases, and Windows open-handle deferral."""
    max_bytes = max_storage_mb * 1024 * 1024
    removed: list[str] = []
    deferred: list[str] = []
    with acquire_write_lock(mode_root):
        cur = read_current_pointer(mode_root, mac_key=mac_key)
        active_sid = cur["snapshotId"] if cur else None
        leases_active = (
            has_external_active_leases
            if has_external_active_leases is not None
            else (active_lease_count(mode_root) > 0)
        )
        entries = [e for e in list_catalog_entries(mode_root / "catalog.sqlite") if e["state"] != "retired"]
        total_bytes = sum(dir_size_bytes(mode_root / "snapshots" / e["snapshot_id"]) for e in entries)

        # Keep newest entries first; iterate oldest-first for deletion eligibility.
        remaining = list(entries)
        for idx in range(len(entries) - 1, -1, -1):
            need_count = len(remaining) > max(1, keep_snapshots)
            need_space = total_bytes > max_bytes
            if not (need_count or need_space):
                break
            entry = entries[idx]
            sid = entry["snapshot_id"]
            if len(remaining) <= 1:
                continue  # Decision 0016: never delete the last copy.
            if sid == active_sid:
                continue
            if leases_active:
                deferred.append(sid)
                continue
            snap_dir = mode_root / "snapshots" / sid
            sz = dir_size_bytes(snap_dir)
            try:
                if snap_dir.exists():
                    shutil.rmtree(snap_dir)
                conn = sqlite3.connect(str(mode_root / "catalog.sqlite"))
                try:
                    conn.execute("UPDATE snapshot_catalog SET state = 'retired' WHERE snapshot_id = ?", (sid,))
                    conn.commit()
                finally:
                    conn.close()
                removed.append(sid)
                remaining.remove(entry)
                total_bytes = max(0, total_bytes - sz)
            except PermissionError:
                deferred.append(sid)

        if total_bytes > max_bytes:
            raise C36Error("INSUFFICIENT_CAPACITY", "protected snapshots prevent meeting max_storage_mb")

        vec_removed = 0
        if removed and (mode_root / "vec.sqlite").is_file():
            sentinel_path = mode_root / ".privacy-mode"
            vec_mode = sentinel_path.read_text(encoding="utf-8").strip() if sentinel_path.is_file() else "redacted"
            from .tier1_vec import prune_vec_orphans

            vec_removed = prune_vec_orphans(mode_root, vec_mode)["removed"]

    return {
        "removed": removed,
        "deferred": deferred,
        "retainedCount": len(remaining),
        "totalManagedBytes": total_bytes,
        "vecOrphansPruned": vec_removed,
    }


def probe_fts5_available() -> bool:
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("CREATE VIRTUAL TABLE temp._fts_probe USING fts5(x)")
        conn.execute("INSERT INTO temp._fts_probe VALUES ('ok')")
        row = conn.execute("SELECT x FROM temp._fts_probe WHERE _fts_probe MATCH '\"ok\"'").fetchone()
        return row is not None and row[0] == "ok"
    except sqlite3.OperationalError:
        return False
    finally:
        conn.close()


def run_preflight(mode_root: Path, expected_mode: str) -> dict[str, Any]:
    """Environment & Cloud Shell preflight probe (spec 6.1)."""
    root = reject_unsafe_root_string(mode_root)
    sentinel_ok = False
    with contextlib.suppress(C36Error):
        check_sentinel(root, expected_mode)
        sentinel_ok = True
    atomic_ok = False
    if root.is_dir():
        try:
            with tempfile.NamedTemporaryFile(dir=root, prefix=".preflight-", delete=False) as tf:
                tmp_a = Path(tf.name)
                tf.write(b"ok")
            tmp_b = root / f".preflight-dst-{uuid.uuid4().hex}"
            os.replace(tmp_a, tmp_b)
            tmp_b.unlink(missing_ok=True)
            atomic_ok = True
        except OSError:
            atomic_ok = False
    free_bytes = shutil.disk_usage(root).free if root.exists() else None
    ephemeral_markers = ("/tmp", "temp")
    posix = root.resolve().as_posix().lower()
    persistence = "ephemeral" if any(posix.startswith(m) or "/temp/" in posix for m in ephemeral_markers) else "persistent"
    return {
        "fts5Available": probe_fts5_available(),
        "persistenceMode": persistence,
        "freeDiskBytes": free_bytes,
        "atomicRenameOk": atomic_ok,
        "sentinelOk": sentinel_ok,
    }
