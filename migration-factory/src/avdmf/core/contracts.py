# Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
"""Contract schema validation and dependency pin verification."""

from __future__ import annotations

import hashlib
import json
import pathlib
from typing import Any

import jsonschema
import yaml

from avdmf.core.redact_guard import assert_clean_payload


def get_repo_root() -> pathlib.Path:
    """Return the root directory of avd-migration-factory."""
    return pathlib.Path(__file__).resolve().parents[3]


PINNED_SCHEMAS: dict[str, str] = {
    "avd-current-state-facts/v1": "contracts/pinned/avd-assess/contracts/schemas/current-state-facts.schema.json",
    "avd-intake/v1": "contracts/pinned/avd-assess/contracts/schemas/intake.schema.json",
    "avd-intake/v2": "contracts/pinned/avd-assess/contracts/schemas/intake-v2.schema.json",
    "avd-assessment/v2": "contracts/pinned/avd-assess/contracts/schemas/assessment.schema.json",
    "avd-remediation-plan/v1": "contracts/pinned/avd-assess/contracts/schemas/remediation-plan.schema.json",
    "avd-fact-register/v1": "contracts/pinned/avd-assess/contracts/schemas/fact-register.schema.json",
    "avd-wave-plan/v1": "contracts/pinned/avd-assess/contracts/schemas/wave-plan.schema.json",
    "avd-source-inventory/v1": "contracts/pinned/avd-assess/contracts/schemas/source-inventory.schema.json",
    "avd-assess-migration-scenarios/v1": "contracts/pinned/avd-assess/contracts/schemas/migration-scenarios.schema.json",
    "avd-target-state/v1": "contracts/pinned/avd-landing-zone/contracts/schemas/target-state.schema.json",
    "avd-target-approval/v1": "contracts/pinned/avd-landing-zone/contracts/schemas/target-approval.schema.json",
    "avd-sizing-evidence/v1": "contracts/pinned/avd-second-brain/contracts/schemas/sizing-evidence.schema.json",
}

INCUBATING_SCHEMAS: dict[str, str] = {
    "avd-measured-usage/v1": "contracts/incubating/measured-usage.schema.json",
    "avd-target-state/v1.1": "contracts/incubating/target-state-v1.1.schema.json",
    "avd-gate-report/v1": "contracts/incubating/gate-report.schema.json",
    "avd-analysis-report/v1": "contracts/incubating/analysis-report.schema.json",
    "avd-run-record/v1": "contracts/incubating/run-record.schema.json",
    "avd-forensic-facts/v1": "contracts/incubating/forensic-facts.schema.json",
    "avd-verify-report/v1": "contracts/incubating/verify-report.schema.json",
}


def load_schema(schema_id: str, repo_root: pathlib.Path | None = None) -> dict[str, Any]:
    """Load a pinned or incubating JSON Schema by its ``schema`` identifier."""
    root = repo_root or get_repo_root()
    rel_path = PINNED_SCHEMAS.get(schema_id) or INCUBATING_SCHEMAS.get(schema_id)
    if not rel_path:
        raise KeyError(f"Unknown contract schema identifier: {schema_id}")
    schema_path = root / rel_path
    return json.loads(schema_path.read_text(encoding="utf-8"))


def validate_contract(payload: dict[str, Any], expected_schema: str | None = None, repo_root: pathlib.Path | None = None) -> None:
    """Validate ``payload`` against its JSON Schema Draft 2020-12 contract and the redaction guard."""
    schema_id = expected_schema or payload.get("schema")
    if not schema_id:
        raise ValueError("Contract payload is missing a 'schema' field.")
    if payload.get("schema") != schema_id:
        raise ValueError(f"Expected schema '{schema_id}', got '{payload.get('schema')}'.")
    assert_clean_payload(payload, context=schema_id)
    schema = load_schema(schema_id, repo_root=repo_root)
    validator = jsonschema.Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(payload), key=lambda e: list(e.path))
    if errors:
        first = errors[0]
        loc = "/".join(str(p) for p in first.path) or "<root>"
        raise jsonschema.ValidationError(f"{schema_id} validation failed at {loc}: {first.message}")


def check_pinned_dependencies(repo_root: pathlib.Path | None = None) -> list[str]:
    """Verify every pinned file in ``dependencies.json`` exists and matches its SHA-256 hash."""
    root = repo_root or get_repo_root()
    deps_path = root / "dependencies.json"
    if not deps_path.exists():
        return ["dependencies.json is missing"]

    deps = json.loads(deps_path.read_text(encoding="utf-8"))
    failures: list[str] = []
    for repo_name, repo_info in deps.get("repositories", {}).items():
        for rel_file, meta in repo_info.get("files", {}).items():
            pinned_path = root / meta["pinnedPath"]
            if not pinned_path.exists():
                failures.append(f"{repo_name}:{rel_file} missing at {meta['pinnedPath']}")
                continue
            raw_bytes = pinned_path.read_bytes().replace(b"\r\n", b"\n")
            actual_sha = hashlib.sha256(raw_bytes).hexdigest()
            if actual_sha.lower() != meta["sha256"].lower():
                failures.append(
                    f"{repo_name}:{rel_file} SHA-256 mismatch (expected {meta['sha256']}, got {actual_sha})"
                )
    return failures


def load_use_cases_library(repo_root: pathlib.Path | None = None) -> dict[str, Any]:
    """Load the pinned avd-assess use-cases.yaml library."""
    root = repo_root or get_repo_root()
    path = root / "contracts/pinned/avd-assess/use-cases.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if data.get("schema") != "avd-assess-use-cases/v1":
        raise ValueError(f"Unsupported use-cases.yaml schema: {data.get('schema')}")
    return data


def load_fact_register(repo_root: pathlib.Path | None = None) -> dict[str, Any]:
    """Load the pinned avd-assess fact-register.json (Contract C15)."""
    root = repo_root or get_repo_root()
    path = root / "contracts/pinned/avd-assess/contracts/fact-register.json"
    return json.loads(path.read_text(encoding="utf-8"))


def load_baselines(repo_root: pathlib.Path | None = None) -> dict[str, Any]:
    """Load the pinned avd-assess baselines.yaml."""
    root = repo_root or get_repo_root()
    path = root / "contracts/pinned/avd-assess/baselines.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if data.get("schema") != "avd-assess-baselines/v1":
        raise ValueError(f"Unsupported baselines.yaml schema: {data.get('schema')}")
    return data


def load_workload_tiers(repo_root: pathlib.Path | None = None) -> dict[str, Any]:
    """Load the pinned avd-second-brain workload-tiers.json rule."""
    root = repo_root or get_repo_root()
    path = root / "contracts/pinned/avd-second-brain/knowledge/rules/workload-tiers.json"
    return json.loads(path.read_text(encoding="utf-8"))


def load_app_catalog(repo_root: pathlib.Path | None = None) -> dict[str, Any]:
    """Load the pinned avd-second-brain apps.json catalog."""
    root = repo_root or get_repo_root()
    path = root / "contracts/pinned/avd-second-brain/knowledge/catalog/apps.json"
    return json.loads(path.read_text(encoding="utf-8"))


def load_landing_zone_capabilities(repo_root: pathlib.Path | None = None) -> dict[str, Any]:
    """Load the pinned avd-landing-zone target-state-capabilities.json."""
    root = repo_root or get_repo_root()
    path = root / "contracts/pinned/avd-landing-zone/contracts/target-state-capabilities.json"
    return json.loads(path.read_text(encoding="utf-8"))


def load_dependencies(repo_root: pathlib.Path | None = None) -> dict[str, Any]:
    """Load dependencies.json."""
    root = repo_root or get_repo_root()
    path = root / "dependencies.json"
    return json.loads(path.read_text(encoding="utf-8"))


def load_scale_and_sharding_standards(repo_root: pathlib.Path | None = None) -> dict[str, Any]:
    """Load staged scale, sharding, sizing, and retail meter standards for avd-assess."""
    root = repo_root or get_repo_root()
    path = root / "contracts/incubating/assess-staging/scale-and-sharding.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if data.get("schema") != "avd-assess-scale-sharding/v1":
        raise ValueError(f"Unsupported scale-and-sharding.yaml schema: {data.get('schema')}")
    assert_clean_payload(data, context="avd-assess-scale-sharding/v1")
    return data


def load_migration_readiness_standards(repo_root: pathlib.Path | None = None) -> dict[str, Any]:
    """Load staged AD-to-Entra gate, brownfield disposition, and profile transition standards for avd-assess."""
    root = repo_root or get_repo_root()
    path = root / "contracts/incubating/assess-staging/migration-readiness.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if data.get("schema") != "avd-assess-migration-readiness/v1":
        raise ValueError(f"Unsupported migration-readiness.yaml schema: {data.get('schema')}")
    assert_clean_payload(data, context="avd-assess-migration-readiness/v1")
    return data


def load_migration_scenarios(repo_root: pathlib.Path | None = None) -> dict[str, Any]:
    """Load and schema-validate the pinned avd-assess migration-scenarios.yaml catalog.

    Intentionally skips assert_clean_payload() because pinned SOT catalogs may name released
    third-party VDI products factually as interoperability targets (avd-ops Decision 0036/0053).
    """
    root = repo_root or get_repo_root()
    path = root / "contracts/pinned/avd-assess/migration-scenarios.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if data.get("schema") != "avd-assess-migration-scenarios/v1":
        raise ValueError(f"Unsupported migration-scenarios.yaml schema: {data.get('schema')}")
    schema = load_schema("avd-assess-migration-scenarios/v1", repo_root=root)
    jsonschema.Draft202012Validator(schema).validate(data)
    return data


def load_fact_register_additions(repo_root: pathlib.Path | None = None) -> dict[str, Any]:
    """Load staged C15 fact register additions for avd-assess."""
    root = repo_root or get_repo_root()
    path = root / "contracts/incubating/assess-staging/fact-register-additions.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != "avd-fact-register-additions/v1":
        raise ValueError(f"Unsupported fact-register-additions.json schema: {data.get('schema')}")
    assert_clean_payload(data, context="avd-fact-register-additions/v1")
    return data
