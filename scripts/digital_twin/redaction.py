"""Fail-closed redaction and leak checks for Digital Twin contract inputs."""

from __future__ import annotations

import re
from typing import Any

GUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
IPV4_RE = re.compile(
    r"(?<![0-9.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![0-9.])"
)
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
SECRET_RE = re.compile(
    r"(?:SharedAccessKey=|AccountKey=|-----BEGIN [A-Z ]+-----|ghp_[A-Za-z0-9]{10,}|github_pat_[A-Za-z0-9_]{10,})"
)

ESTATE_ID_RE = re.compile(r"^est-[0-9a-f]{8}$")
SUB_ID_RE = re.compile(r"^sub-[0-9a-f]{8}$")
HP_ID_RE = re.compile(r"^hp-[0-9a-f]{8}$")
GRP_ID_RE = re.compile(r"^grp-[0-9a-zA-Z-]{2,16}$")


class RedactionViolationError(ValueError):
    """Raised when a contract input fails redaction or pseudonym checks."""


def _scan_strings(value: Any, path: str = "$") -> None:
    if isinstance(value, str):
        if GUID_RE.search(value):
            raise RedactionViolationError(f"GUID detected at {path}")
        if IPV4_RE.search(value):
            raise RedactionViolationError(f"IPv4 address detected at {path}")
        if EMAIL_RE.search(value):
            raise RedactionViolationError(f"Email or UPN detected at {path}")
        if SECRET_RE.search(value):
            raise RedactionViolationError(f"Secret or token pattern detected at {path}")
    elif isinstance(value, dict):
        for k, v in value.items():
            _scan_strings(k, f"{path}.<key:{k}>")
            _scan_strings(v, f"{path}.{k}")
    elif isinstance(value, list):
        for idx, item in enumerate(value):
            _scan_strings(item, f"{path}[{idx}]")


def validate_contract_redaction(doc: dict[str, Any], expected_schema: str) -> None:
    """Fail-closed validation of schema identity, pseudonyms, and leak patterns."""
    if not isinstance(doc, dict):
        raise RedactionViolationError("Contract document must be a JSON object")

    schema = doc.get("schema")
    if schema != expected_schema:
        raise RedactionViolationError(
            f"Unexpected schema {schema!r}; expected {expected_schema!r}"
        )

    _scan_strings(doc)

    if expected_schema == "avd-current-state-facts/v1":
        estate = doc.get("estate", "")
        if not ESTATE_ID_RE.match(estate):
            raise RedactionViolationError(f"Unredacted or invalid estate pseudonym: {estate!r}")
        for s_idx, sub in enumerate(doc.get("subscriptions", [])):
            sub_id = sub.get("id", "")
            if not SUB_ID_RE.match(sub_id):
                raise RedactionViolationError(
                    f"Unredacted subscription id at subscriptions[{s_idx}]: {sub_id!r}"
                )
            for h_idx, pool in enumerate(sub.get("hostPools", [])):
                hp_id = pool.get("id", "")
                if not HP_ID_RE.match(hp_id):
                    raise RedactionViolationError(
                        f"Unredacted hostPool id at subscriptions[{s_idx}].hostPools[{h_idx}]: {hp_id!r}"
                    )
    elif expected_schema == "avd-measured-usage/v1":
        estate = doc.get("estate", "")
        if not ESTATE_ID_RE.match(estate):
            raise RedactionViolationError(f"Unredacted or invalid estate pseudonym: {estate!r}")
        for g_idx, grp in enumerate(doc.get("groups", [])):
            grp_id = grp.get("id", "")
            if not GRP_ID_RE.match(grp_id):
                raise RedactionViolationError(
                    f"Invalid group id at groups[{g_idx}]: {grp_id!r}"
                )
            src_pool = grp.get("sourcePoolId", "")
            if src_pool and not HP_ID_RE.match(src_pool):
                raise RedactionViolationError(
                    f"Unredacted sourcePoolId at groups[{g_idx}]: {src_pool!r}"
                )
    elif expected_schema == "avd-benchmark-result/v1":
        if not doc.get("id"):
            raise RedactionViolationError("Missing C25 benchmark result id")
