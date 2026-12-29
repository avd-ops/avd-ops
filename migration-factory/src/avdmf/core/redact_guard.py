# Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
"""Fail-closed redaction and wording guard for Layer A pseudonymous files and repository checks."""

from __future__ import annotations

import json
import pathlib
import re
from typing import Any

GUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
EMAIL_OR_UPN_RE = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}\b"
)
IPV4_RE = re.compile(
    r"\b(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\b"
)
UNC_PATH_RE = re.compile(r"(?:\\\\){1,2}[A-Za-z0-9._-]+(?:\\){1,2}[A-Za-z0-9$._-]+")
SAS_OR_KEY_RE = re.compile(r"(?:\bsig=[A-Za-z0-9%+/=]{16,}|\bAccountKey=[A-Za-z0-9+/=]{20,})")
JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")
AZURE_RESOURCE_ID_RE = re.compile(r"/subscriptions/[^/\s]+/resourceGroups/", re.IGNORECASE)

# IaC lane-banned terms per CLAUDE.md. Neutral interoperability/source vendor
# names (nerdio, citrix, horizon, login vsi, goliath) are permitted per ADR 0036.
BANNED_TERMS_RE = re.compile(
    r"\b(?:terraform|packer)\b",
    re.IGNORECASE,
)

BLOCKED_OVERRIDE_SCHEMA = "avd-pricing-overrides/v1"
EXPORT_POLICY_TEXT_PATTERNS = (
    (re.compile(r"avd-pricing-overrides/v1", re.IGNORECASE), "schema 'avd-pricing-overrides/v1' marker detected"),
    (re.compile(r'["\']?exportable["\']?\s*[:=]\s*false\b', re.IGNORECASE), "exportable=false marker detected"),
    (
        re.compile(r'["\']?customOverridesApplied["\']?\s*[:=]\s*true\b', re.IGNORECASE),
        "customOverridesApplied=true marker detected",
    ),
    (
        re.compile(r'["\']?exportMode["\']?\s*[:=]\s*["\']?local-attach\b', re.IGNORECASE),
        "exportMode=local-attach marker detected",
    ),
)

ALLOWED_EMAILS = {
    "nickprignano@users.noreply.github.com",
    "noreply@anthropic.com",
}

ALLOWED_DOC_GUIDS = {
    "00000000-0000-0000-0000-000000000000",
    "00000003-0000-0000-c000-000000000000",
    "9cdead84-a844-4324-93f2-b2e6bb768d07",
    "acdd72a7-3385-48ef-bd42-f606fba81ae7",
}

ALLOWED_DOC_IPS = {
    "0.0.0.0",
    "168.63.129.16",
}


class RedactionViolationError(ValueError):
    """Raised when a pseudonymous payload or tracked file contains prohibited patterns."""


def scan_text(text: str, *, allow_doc_placeholders: bool = False) -> list[str]:
    """Return a list of violation descriptions found in ``text``."""
    findings: list[str] = []

    for match in GUID_RE.finditer(text):
        guid = match.group(0)
        if allow_doc_placeholders and guid.lower() in ALLOWED_DOC_GUIDS:
            continue
        findings.append(f"GUID pattern detected: {guid}")

    for match in EMAIL_OR_UPN_RE.finditer(text):
        val = match.group(0)
        if allow_doc_placeholders and val.lower() in ALLOWED_EMAILS:
            continue
        findings.append(f"Email or UPN pattern detected: {val}")

    for match in IPV4_RE.finditer(text):
        ip = match.group(0)
        if allow_doc_placeholders and ip in ALLOWED_DOC_IPS:
            continue
        findings.append(f"IPv4 address detected: {ip}")

    for match in UNC_PATH_RE.finditer(text):
        unc = match.group(0)
        if allow_doc_placeholders and unc == r"\\s\\S":
            continue
        findings.append(f"UNC path detected: {unc}")

    for match in SAS_OR_KEY_RE.finditer(text):
        findings.append(f"Secret or SAS token detected: {match.group(0)[:16]}...")

    for match in JWT_RE.finditer(text):
        findings.append(f"JWT token detected: {match.group(0)[:16]}...")

    for match in AZURE_RESOURCE_ID_RE.finditer(text):
        findings.append(f"Raw Azure Resource ID detected: {match.group(0)}")

    if not allow_doc_placeholders:
        for match in BANNED_TERMS_RE.finditer(text):
            findings.append(f"Banned vendor or HCL term detected: {match.group(0)}")

    return findings


def _scan_export_policy_violations(obj: Any, path: str = "$") -> list[str]:
    """Recursively reject ``exportable: false``, ``customOverridesApplied: true``, ``local-attach``, and override schemas."""
    findings: list[str] = []
    if isinstance(obj, dict):
        if obj.get("exportable") is False:
            findings.append(f"{path}: exportable=false payload refused")
        if obj.get("customOverridesApplied") is True:
            findings.append(f"{path}: customOverridesApplied=true payload refused")
        if obj.get("exportMode") == "local-attach":
            findings.append(f"{path}: exportMode='local-attach' payload refused")
        if obj.get("schema") == BLOCKED_OVERRIDE_SCHEMA:
            findings.append(f"{path}: schema '{BLOCKED_OVERRIDE_SCHEMA}' refused")
        for key, value in obj.items():
            findings.extend(_scan_export_policy_violations(value, f"{path}.{key}"))
    elif isinstance(obj, (list, tuple)):
        for idx, item in enumerate(obj):
            findings.extend(_scan_export_policy_violations(item, f"{path}[{idx}]"))
    return findings


def _scan_export_policy_text(text: str) -> list[str]:
    """Scan raw non-JSON or malformed text for local-only override/export policy markers."""
    findings: list[str] = []
    for pattern, label in EXPORT_POLICY_TEXT_PATTERNS:
        if pattern.search(text):
            findings.append(label)
    return findings


def assert_clean_payload(payload: Any, context: str = "payload") -> None:
    """Serialize ``payload`` and raise :class:`RedactionViolationError` if any leak, override, or banned term exists."""
    findings: list[str] = []
    if isinstance(payload, str):
        serialized = payload
        try:
            parsed = json.loads(payload)
        except json.JSONDecodeError:
            parsed = None
        if parsed is not None:
            findings.extend(_scan_export_policy_violations(parsed))
        else:
            findings.extend(_scan_export_policy_text(payload))
    else:
        findings.extend(_scan_export_policy_violations(payload))
        serialized = json.dumps(payload, sort_keys=True)
    findings.extend(scan_text(serialized, allow_doc_placeholders=False))
    if findings:
        raise RedactionViolationError(
            f"Redaction guard refused {context} ({len(findings)} finding(s)): {'; '.join(findings[:5])}"
        )


def assert_clean_file(path: pathlib.Path, *, allow_doc_placeholders: bool = False) -> None:
    """Scan a file on disk and raise :class:`RedactionViolationError` if any violation is found."""
    text = path.read_text(encoding="utf-8")
    findings: list[str] = []
    parsed = None
    if path.suffix.lower() == ".json":
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = None
        if parsed is not None:
            findings.extend(_scan_export_policy_violations(parsed))
    if parsed is None and not allow_doc_placeholders:
        findings.extend(_scan_export_policy_text(text))
    findings.extend(scan_text(text, allow_doc_placeholders=allow_doc_placeholders))
    if findings:
        raise RedactionViolationError(
            f"Redaction guard refused {path} ({len(findings)} finding(s)): {'; '.join(findings[:5])}"
        )
