# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
"""Stage 1 (JOIN): builds the pseudonymous estate model from C19, C11, source-inventory, and measured-usage."""

from __future__ import annotations

import json
import pathlib
import sqlite3
from typing import Any

from avdmf.core.contracts import validate_contract
from avdmf.core.redact_guard import assert_clean_payload


def join_estate_model(engagement_dir: pathlib.Path) -> dict[str, Any]:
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
    validate_contract(intake, "avd-intake/v1")
    estate_id = intake["estate"]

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
        "intake": intake,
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
