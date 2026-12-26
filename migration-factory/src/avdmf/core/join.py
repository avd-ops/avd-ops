# Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
"""Stage 1 (JOIN): builds the pseudonymous estate model from C19, C11, source-inventory, and measured-usage."""

from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
import sqlite3
from typing import Any

from avdmf.core.contracts import validate_contract
from avdmf.core.redact_guard import assert_clean_payload

SUPPORTED_INTAKE_SCHEMAS = ("avd-intake/v1", "avd-intake/v2")
VALID_WAIVER_APPROVER_ROLES = {
    "security-architect",
    "cloud-platform-lead",
    "compliance-officer",
    "risk-owner",
}
VALID_WAIVER_EXPIRY_DAYS = {30, 90, 180, 365}
ISO_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
ISO_UTC_TIMESTAMP_RE = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|\+00:00)\Z"
)
DEFAULT_MIN_EVAL_DATE = "2020-01-01"
DEFAULT_MAX_EVAL_DATE = "2100-01-01"
SHA256_PREFIXED_RE = re.compile(r"^sha256:[0-9a-f]{64}\Z")


def _sanitize_waiver_token(value: Any, fallback: str, max_len: int = 64) -> str:
    if not isinstance(value, str):
        return fallback
    cleaned = re.sub(r"[^A-Za-z0-9_.:-]+", "", value)[:max_len]
    return cleaned or fallback


def _parse_iso_date(value: Any, field_name: str) -> dt.date:
    if not isinstance(value, str) or not ISO_DATE_RE.fullmatch(value):
        raise ValueError(f"Invalid ISO date for {field_name}: {value!r}")
    try:
        return dt.date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"Invalid ISO date for {field_name}: {value!r}") from exc


def parse_utc_timestamp(
    value: Any,
    field_name: str = "now_utc",
    *,
    min_date: str = DEFAULT_MIN_EVAL_DATE,
    max_date: str = DEFAULT_MAX_EVAL_DATE,
) -> dt.datetime:
    """Strictly parse a canonical UTC ISO-8601 timestamp and enforce calendar bounds."""
    if not isinstance(value, str) or not ISO_UTC_TIMESTAMP_RE.fullmatch(value):
        raise ValueError(f"Invalid UTC timestamp for {field_name}: {value!r}")
    norm = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed_dt = dt.datetime.fromisoformat(norm).astimezone(dt.UTC)
    except ValueError as exc:
        raise ValueError(f"Invalid UTC timestamp for {field_name}: {value!r}") from exc
    min_d = _parse_iso_date(min_date, "min_date")
    max_d = _parse_iso_date(max_date, "max_date")
    if min_d > max_d:
        raise ValueError(f"min_date ({min_date}) must not exceed max_date ({max_date})")
    if parsed_dt.date() < min_d or parsed_dt.date() > max_d:
        raise ValueError(
            f"{field_name} {parsed_dt.date().isoformat()} outside allowed bounds "
            f"[{min_d.isoformat()}, {max_d.isoformat()}]"
        )
    return parsed_dt


def resolve_evaluation_date(
    evaluation_date: str | None = None,
    *,
    min_date: str = DEFAULT_MIN_EVAL_DATE,
    max_date: str = DEFAULT_MAX_EVAL_DATE,
) -> str:
    """Resolve ``evaluation_date`` to canonical ``YYYY-MM-DD``, defaulting to current UTC.

    Accepts ``YYYY-MM-DD`` or canonical UTC timestamps (``...Z`` / ``...+00:00``), fails
    closed on malformed inputs, and enforces bounded calendar sanity checks.
    """
    min_d = _parse_iso_date(min_date, "min_date")
    max_d = _parse_iso_date(max_date, "max_date")
    if min_d > max_d:
        raise ValueError(f"min_date ({min_date}) must not exceed max_date ({max_date})")

    if evaluation_date is None:
        parsed_date = dt.datetime.now(dt.UTC).date()
    elif isinstance(evaluation_date, str) and ISO_DATE_RE.fullmatch(evaluation_date):
        parsed_date = _parse_iso_date(evaluation_date, "evaluation_date")
    elif isinstance(evaluation_date, str) and ISO_UTC_TIMESTAMP_RE.fullmatch(evaluation_date):
        parsed_date = parse_utc_timestamp(
            evaluation_date,
            "evaluation_date",
            min_date=min_date,
            max_date=max_date,
        ).date()
    else:
        raise ValueError(f"Invalid evaluation_date format: {evaluation_date!r}")

    if parsed_date < min_d or parsed_date > max_d:
        raise ValueError(
            f"evaluation_date {parsed_date.isoformat()} outside allowed bounds "
            f"[{min_d.isoformat()}, {max_d.isoformat()}]"
        )
    return parsed_date.isoformat()


def cached_evaluation_date_matches(payload: Any, expected_eval_date: str) -> bool:
    """Return True iff ``payload['evaluationDate']`` is valid and normalizes to ``expected_eval_date``."""
    if not isinstance(payload, dict):
        return False
    raw = payload.get("evaluationDate")
    if not isinstance(raw, str) or not raw:
        return False
    try:
        return resolve_evaluation_date(raw) == expected_eval_date
    except ValueError:
        return False


def _classify_intake_waivers(
    waivers: list[dict[str, Any]],
    evaluation_date: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """Fail-closed validation for C19 intake waivers relative to ``evaluation_date``.

    A waiver is active if and only if ``approvedOn``, ``approverRole``, ``expiryDays``,
    and ``evidenceHash`` are all present and valid, and
    ``approvedOn <= evaluation_date <= approvedOn + expiryDays``.
    """
    if not isinstance(waivers, list):
        raise ValueError("waivers must be a list")  # noqa: TRY004

    eval_date = _parse_iso_date(evaluation_date, "evaluation_date")
    active: list[dict[str, Any]] = []
    inactive: list[dict[str, Any]] = []
    warnings: list[str] = []

    for idx, raw in enumerate(waivers):
        if not isinstance(raw, dict):
            raise ValueError(f"waivers[{idx}] must be an object")  # noqa: TRY004
        waiver = dict(raw)
        check_id = _sanitize_waiver_token(waiver.get("checkId"), f"waiver-{idx}")
        scope_id = _sanitize_waiver_token(waiver.get("scopeId"), "<unknown-scope>")

        missing: list[str] = []
        approved_on = waiver.get("approvedOn")
        if approved_on is None or approved_on == "":
            missing.append("approvedOn")
        approver_role = waiver.get("approverRole")
        if approver_role is None or approver_role == "":
            missing.append("approverRole")
        expiry_days = waiver.get("expiryDays")
        if expiry_days is None:
            missing.append("expiryDays")
        evidence_hash = waiver.get("evidenceHash")
        if evidence_hash is None or evidence_hash == "":
            missing.append("evidenceHash")

        if missing:
            inactive.append(waiver)
            warnings.append(
                f"C19 waiver for {check_id} ({scope_id}) is informational/inactive: missing {', '.join(missing)}"
            )
            continue

        if not isinstance(approver_role, str) or approver_role not in VALID_WAIVER_APPROVER_ROLES:
            inactive.append(waiver)
            warnings.append(
                f"C19 waiver for {check_id} ({scope_id}) is inactive: invalid approverRole"
            )
            continue

        if isinstance(expiry_days, bool) or not isinstance(expiry_days, int) or expiry_days not in VALID_WAIVER_EXPIRY_DAYS:
            inactive.append(waiver)
            warnings.append(
                f"C19 waiver for {check_id} ({scope_id}) is inactive: invalid expiryDays"
            )
            continue

        if not isinstance(evidence_hash, str) or not SHA256_PREFIXED_RE.fullmatch(evidence_hash):
            inactive.append(waiver)
            warnings.append(
                f"C19 waiver for {check_id} ({scope_id}) is inactive: invalid evidenceHash"
            )
            continue

        try:
            approved_date = _parse_iso_date(approved_on, f"waivers[{idx}].approvedOn")
        except ValueError:
            inactive.append(waiver)
            warnings.append(
                f"C19 waiver for {check_id} ({scope_id}) is inactive: invalid approvedOn"
            )
            continue

        if approved_date > eval_date:
            inactive.append(waiver)
            warnings.append(
                f"C19 waiver for {check_id} ({scope_id}) is inactive: approvedOn is after evaluation_date ({eval_date.isoformat()})"
            )
            continue

        try:
            expires_on = approved_date + dt.timedelta(days=expiry_days)
        except OverflowError:
            inactive.append(waiver)
            warnings.append(
                f"C19 waiver for {check_id} ({scope_id}) is inactive: expiry date overflow"
            )
            continue

        if expires_on < eval_date:
            inactive.append(waiver)
            warnings.append(
                f"C19 waiver for {check_id} ({scope_id}) expired on {expires_on.isoformat()} "
                f"(evaluation_date={eval_date.isoformat()})"
            )
            continue

        active.append(waiver)

    return active, inactive, warnings


def join_estate_model(
    engagement_dir: pathlib.Path,
    *,
    evaluation_date: str | None = None,
) -> dict[str, Any]:
    """Validate and join pseudonymous inputs in ``engagement_dir`` into the estate model."""
    intake_path = engagement_dir / "intake.json"
    c11_path = engagement_dir / "current-state-facts.json"
    src_inv_path = engagement_dir / "source-inventory.json"
    mu_path = engagement_dir / "measured-usage.json"

    if not intake_path.exists():
        raise FileNotFoundError(f"Missing required C19 intake file at {intake_path}")
    if not c11_path.exists() and not src_inv_path.exists():
        raise FileNotFoundError(
            f"At least one of current-state-facts.json (C11) or source-inventory.json must exist in {engagement_dir}"
        )

    intake = json.loads(intake_path.read_text(encoding="utf-8"))
    intake_schema = intake.get("schema")
    if intake_schema not in SUPPORTED_INTAKE_SCHEMAS:
        raise ValueError(
            f"Unsupported C19 intake schema {intake_schema!r}; expected one of {SUPPORTED_INTAKE_SCHEMAS}"
        )
    validate_contract(intake, intake_schema)
    estate_id = intake["estate"]

    eval_date_str = resolve_evaluation_date(evaluation_date)
    active_waivers, inactive_waivers, warnings = _classify_intake_waivers(
        intake.get("waivers", []),
        eval_date_str,
    )

    c11: dict[str, Any] | None = None
    if c11_path.exists():
        c11 = json.loads(c11_path.read_text(encoding="utf-8"))
        validate_contract(c11, "avd-current-state-facts/v1")
        if c11["estate"] != estate_id:
            raise ValueError(f"Estate mismatch: intake is {estate_id} but C11 is {c11['estate']}")

    source_inventory: dict[str, Any] | None = None
    if src_inv_path.exists():
        source_inventory = json.loads(src_inv_path.read_text(encoding="utf-8"))
        validate_contract(source_inventory, "avd-source-inventory/v1")
        if source_inventory["estate"] != estate_id:
            raise ValueError(
                f"Estate mismatch: intake is {estate_id} but source-inventory is {source_inventory['estate']}"
            )

    measured_usage: dict[str, Any] | None = None
    telemetry_tier = "tier-1-config"
    if mu_path.exists():
        measured_usage = json.loads(mu_path.read_text(encoding="utf-8"))
        validate_contract(measured_usage, "avd-measured-usage/v1")
        if measured_usage["estate"] != estate_id:
            raise ValueError(
                f"Estate mismatch: intake is {estate_id} but measured-usage is {measured_usage['estate']}"
            )
        telemetry_tier = measured_usage["tier"]

    # Merge source pools from C11 and source-inventory, keyed by pseudonym
    pools_by_id: dict[str, dict[str, Any]] = {}
    if c11:
        for sub in c11.get("subscriptions", []):
            for hp in sub.get("hostPools", []):
                hp_id = hp["id"]
                sh = hp.get("sessionHosts", {})
                pools_by_id[hp_id] = {
                    "id": hp_id,
                    "platform": "avd",
                    "location": hp.get("region", "unknown"),
                    "poolKind": hp.get("type", "Pooled"),
                    "deliveryKind": "Desktop" if hp.get("preferredAppGroupType") != "RailApplications" else "RemoteApp",
                    "identityMode": "entra-only" if sh.get("domainJoined", 0) == 0 else "ad-ds",
                    "onPremisesSidSynced": True,
                    "profileFormat": "fslogix-vhdx",
                    "oneDriveKfmEnabled": False,
                    "sessionHostCount": sh.get("total", 1),
                    "assignedUserCount": max(1, sh.get("sessions", 10)),
                    "publishedAppCount": 0,
                    "compatibleWithLandingZoneInPlace": sh.get("domainJoined", 0) == 0,
                }

    if source_inventory:
        for sp in source_inventory.get("sourcePools", []):
            pools_by_id[sp["id"]] = dict(sp)

    groups = measured_usage["groups"] if measured_usage else []

    model: dict[str, Any] = {
        "estate": estate_id,
        "telemetryTier": telemetry_tier,
        "evaluationDate": eval_date_str,
        "intake": intake,
        "activeWaivers": active_waivers,
        "inactiveWaivers": inactive_waivers,
        "warnings": warnings,
        "c11": c11,
        "sourcePools": list(pools_by_id.values()),
        "measuredGate": measured_usage.get("measurementGate") if measured_usage else None,
        "measuredGroups": groups,
    }
    assert_clean_payload(model, context="estate-model")

    model_path = engagement_dir / "estate-model.json"
    model_path.write_text(json.dumps(model, indent=2) + "\n", encoding="utf-8")

    # Write relational store (SQLite built-in, plus DuckDB if available)
    db_path = engagement_dir / "estate.sqlite"
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute(
            """
            CREATE TABLE source_pools (
                id TEXT PRIMARY KEY,
                platform TEXT,
                location TEXT,
                pool_kind TEXT,
                delivery_kind TEXT,
                identity_mode TEXT,
                on_premises_sid_synced INTEGER,
                profile_format TEXT,
                onedrive_kfm_enabled INTEGER,
                session_host_count INTEGER,
                assigned_user_count INTEGER,
                compatible_in_place INTEGER
            )
            """
        )
        for p in model["sourcePools"]:
            conn.execute(
                """
                INSERT INTO source_pools VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    p["id"],
                    p["platform"],
                    p["location"],
                    p["poolKind"],
                    p["deliveryKind"],
                    p["identityMode"],
                    int(bool(p["onPremisesSidSynced"])),
                    p["profileFormat"],
                    int(bool(p["oneDriveKfmEnabled"])),
                    p["sessionHostCount"],
                    p["assignedUserCount"],
                    int(bool(p["compatibleWithLandingZoneInPlace"])),
                ),
            )
        conn.execute(
            """
            CREATE TABLE measured_groups (
                id TEXT PRIMARY KEY,
                source_pool_id TEXT,
                user_count INTEGER,
                peak_concurrency INTEGER,
                cpu_p95 REAL,
                memory_p95 REAL,
                profile_gib_p95 REAL,
                gpu_required INTEGER,
                needs_local_admin INTEGER
            )
            """
        )
        for g in groups:
            conn.execute(
                """
                INSERT INTO measured_groups VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    g["id"],
                    g["sourcePoolId"],
                    g["userCount"],
                    g["peakConcurrency"],
                    g["cpuPerUserCores"]["p95"] if g.get("cpuPerUserCores") else None,
                    g["memoryPerUserGiB"]["p95"] if g.get("memoryPerUserGiB") else None,
                    g["profileSizeGiB"]["p95"] if g.get("profileSizeGiB") else None,
                    int(bool(g.get("gpuRequired", False))),
                    int(bool(g.get("needsLocalAdmin", False))),
                ),
            )
        conn.commit()
    finally:
        conn.close()

    return model
