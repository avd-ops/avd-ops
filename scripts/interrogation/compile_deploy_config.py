"""Pure-stdlib deterministic C19 (+ T4 philosophy + C37 CAF bindings) -> deploy-config/v1 compiler.

Personal project, not for production, as is, not affiliated with the author's
employer or Microsoft.

Dual-Compiler Ownership Boundary (M3 / Slice 2):
  - `compile_deploy_config.py` (Python stdlib, T6/T2 Authoritative Design Compiler)
    owns `constraints.yaml` K_3/GAC feasibility checks (`exists_completion` +
    QuickXPlain MUS), T4 `avd-design-philosophy/v1` coherence gating, `C37`
    (`avd-caf-binding/v1`) `org` + `stamp` layered merge and
    `subscriptionGovernance` checks, integrated offline CAF name-limit preview
    (`preview_caf_names.py` + `--strict-naming`), template projection warnings,
    and `avd-intake/v1` + `avd-intake/v2` ingestion.
  - `avd-toolkit/deploy/scripts/deploy/ConvertFrom-AvdIntakeToDeployConfig.ps1` (PowerShell 7+, T2/T1
    Cloud Shell & Deployer Bridge) owns the Cloud Shell adopter bridge
    (`Check-PsHelpParity.ps1` compliant), `FederalAvdDeploy.psm1`
    `Read-DeployJsonSafe` / `Test-DeployJsonSchema` / `Write-AtomicHardenedFile`
    / `New-HardenedDirectory` confinement, offline retail-price `unknownCeilings`
    resolution (`Get-DeployPrices` + `Get-DeployCostEstimate`), and `-EstimateOnly`
    compatibility with `avd-toolkit/deploy/scripts/deploy/Invoke-FederalAvdDeploy.ps1`.
  - Both compilers enforce shared parity over C19 v2 readiness/cost-guard
    alignment, fail-closed waiver evaluation, C37 layered bindings,
    `caf-audit-retention-gate`, and RFC 8785 JCS `deploy-config/v1` output.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import math
import os
import re
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from scripts.interrogation.interrogate import (
    DEFAULT_CONSTRAINTS_PATH,
    _hard_rules,
    exists_completion,
    load_constraints,
    load_philosophy_profile,
    quick_xplain,
)
from scripts.interrogation.preview_caf_names import (
    DEFAULT_NAMING_SNAPSHOT_PATH,
    preview_caf_names,
)
from scripts.sizing_cost_engine.pricing import PricingError, verify_and_load_catalog

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_DEPLOY_CONTRACT_PATH = REPO_ROOT / "site" / "deploy" / "deploy-contract.json"
DEFAULT_DEPLOY_SCHEMA_PATH = REPO_ROOT / "site" / "deploy" / "deploy-config.schema.json"
DEFAULT_BYO_HANDOFF_SCHEMA_PATH = REPO_ROOT / "site" / "deploy" / "byo-deployer-handoff.schema.json"
DEFAULT_CAF_BINDING_SCHEMA_PATH = REPO_ROOT / "site" / "deploy" / "caf-binding.schema.json"
DEFAULT_RETAIL_PRICES_PATH = REPO_ROOT / "site" / "deploy" / "retail-prices.snapshot.json"
DEFAULT_PRICING_CATALOG_PATH = REPO_ROOT / "data" / "pricing" / "retail-catalog.snapshot.json"
DEFAULT_PRICING_LOCK_PATH = REPO_ROOT / "data" / "pricing" / "retail-catalog.lock.json"

BYO_HOST_PLACEMENTS = frozenset({"azure-local", "avd-hybrid", "mixed"})
VALID_HOST_PLACEMENTS = frozenset({"azure", "azure-local", "avd-hybrid", "mixed"})
VALID_CONNECTIVITIES = frozenset({"connected", "intermittent"})
VALID_BYO_STORAGE_TYPES = frozenset({"azure-files", "anf", "local-smb"})
VALID_BYO_IDENTITY_CONSTRAINTS = frozenset({"entra-only", "hybrid-ad", "entra-ds", "undecided"})
BYO_REASON_MAP: dict[str, tuple[str, str]] = {
    "azure-local": (
        "azure-local-byo-required",
        "Option 1 BYO-Deployer handoff: Azure/FederalAVD v1 templates target Azure IaaS only; deploy Azure Local (L1/L2) via external BYO tooling (L3 disconnected excluded).",
    ),
    "avd-hybrid": (
        "avd-hybrid-byo-required",
        "Option 1 BYO-Deployer handoff: Azure/FederalAVD v1 templates target Azure IaaS only; onboard AVD Hybrid hosts via external BYO tooling and Azure Arc.",
    ),
    "mixed": (
        "mixed-placement-byo-required",
        "Option 1 BYO-Deployer handoff: mixed hostPlacement pools require splitting into homogeneous pools and external BYO deployment.",
    ),
}

MAX_JSON_BYTES = 524288
MAX_JSON_DEPTH = 12

ESTATE_ID_RE = re.compile(r"^est-[0-9a-z]{4,12}\Z")
SHA256_PREFIXED_RE = re.compile(r"^sha256:[0-9a-f]{64}\Z")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}\Z")
VM_APP_REF_RE = re.compile(
    r"^/[sS][uU][bB][sS][cC][rR][iI][pP][tT][iI][oO][nN][sS]/([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})/[rR][eE][sS][oO][uU][rR][cC][eE][gG][rR][oO][uU][pP][sS]/[A-Za-z0-9._()-]{1,90}/[pP][rR][oO][vV][iI][dD][eE][rR][sS]/[mM][iI][cC][rR][oO][sS][oO][fF][tT]\.[cC][oO][mM][pP][uU][tT][eE]/[gG][aA][lL][lL][eE][rR][iI][eE][sS]/[A-Za-z0-9._-]{1,80}/[aA][pP][pP][lL][iI][cC][aA][tT][iI][oO][nN][sS]/[A-Za-z0-9._-]{1,80}/[vV][eE][rR][sS][iI][oO][nN][sS]/(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z"
)
WAIVER_CHECK_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,60}\Z")
WAIVER_SCOPE_ID_RE = re.compile(r"^(?:est|sub|hp)-[0-9a-z]{4,12}\Z")
WAIVER_CTRL_CLASS_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,50}\Z")
VALID_WAIVER_ROLES = frozenset({"security-architect", "cloud-platform-lead", "compliance-officer", "risk-owner"})
VALID_WAIVER_REASONS = frozenset(
    {"regulatory-boundary", "third-party-equivalent", "product-unsupported", "accepted-risk", "transitional"}
)
VALID_WAIVER_EXPIRY_DAYS = frozenset({30, 90, 180, 365})
ALLOWED_WAIVER_KEYS = frozenset(
    {
        "checkId",
        "scopeId",
        "reasonCode",
        "compensatingControlClass",
        "approverRole",
        "expiryDays",
        "approvedOn",
        "evidenceHash",
    }
)
VALID_IDENTITY_SOLUTIONS = frozenset(
    {
        "ActiveDirectoryDomainServices",
        "EntraDomainServices",
        "EntraKerberos-Hybrid",
        "EntraKerberos-CloudOnly",
        "EntraId",
    }
)
PREFERRED_CEILING_DEFAULTS: dict[str, float] = {
    "managedHsm:StandardB1": 3000.0,
    "anf:capacityPoolTiB": 600.0,
    "anf:flexibleThroughput": 50.0,
    "recoveryServicesVault:Base": 25.0,
    "backupVault:Base": 15.0,
    "logAnalytics:PerGB2018": 15.0,
    "dcr:DropProcessing": 5.0,
    "privateEndpoint:DataProcessed": 5.0,
    "privateDnsZone:Zone": 1.0,
    "privateDns:Queries": 1.0,
    "natGateway:DataProcessed": 5.0,
    "nva:DataProcessed": 5.0,
    "network:InterAzEgress": 5.0,
    "logAnalytics:ExtendedRetention": 1.0,
}

SECURE_STRING_KEYS = frozenset(
    {
        "virtualMachineAdminUserName",
        "virtualMachineAdminPassword",
        "domainJoinUserPrincipalName",
        "domainJoinUserPassword",
    }
)

RESERVED_JSON_KEYS = frozenset(
    {
        "__proto__",
        "constructor",
        "prototype",
        "psobject",
        "psbase",
        "psadapted",
        "psextended",
        "pstypenames",
    }
)

RESERVED_LAB_TAG_KEYS = frozenset(
    {
        "avdops-lab-run",
        "teardowndeadlineutc",
        "avdops-lab-subscription",
    }
)

SECRET_KEY_SUBSTRINGS = (
    "virtualmachineadminusername",
    "virtualmachineadminpassword",
    "domainjoinuserprincipalname",
    "domainjoinuserpassword",
    "password",
    "passwd",
    "pwd",
    "clientsecret",
    "client_secret",
    "sastoken",
    "sas_token",
    "apikey",
    "api_key",
    "sharedaccesskey",
    "accountkey",
    "instrumentationkey",
    "connectionstring",
    "connection_string",
)

SMUGGLING_CHAR_RE = re.compile(
    r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\U000e0000-\U000e007f]"
)
TAG_KEY_DISALLOWED_CHARS_RE = re.compile(r"[<>%&\\?/]")
TAG_KEY_ASCII_RE = re.compile(r"^[\x20-\x24\x27-\x2e\x30-\x3b=\x40-\x5b\x5d-\x7e]{1,512}\Z")

PEM_RE = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----", re.IGNORECASE)
AZURE_CONN_SECRET_RE = re.compile(
    r"(?:AccountKey|SharedAccessKey|SharedAccessSignature|DefaultEndpointsProtocol|InstrumentationKey)\s*=",
    re.IGNORECASE,
)
AUTH_HEADER_RE = re.compile(r"\bAuthorization\s*:\s*\S+", re.IGNORECASE)
JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}(?:\.[A-Za-z0-9_-]*)?")
SAS_SIG_RE = re.compile(r"(?:^|[?&;\s])sig(?:=|%3D)[A-Za-z0-9%+/=_-]{4,}", re.IGNORECASE)
PROVIDER_TOKEN_RE = re.compile(
    r"\b(?:AKIA[0-9A-Z]{16}|(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{10,}|github_pat_[A-Za-z0-9_]{10,}|glpat-[A-Za-z0-9_-]{10,}|sk-[A-Za-z0-9_-]{16,}|xoxb-[A-Za-z0-9-]{10,})\b"
)
HEX_SECRET_RE = re.compile(r"\b[0-9a-fA-F]{64,}\b")
BASE64_CANDIDATE_RE = re.compile(r"(?<![A-Za-z0-9/_.-])[A-Za-z0-9+/]{40,}={0,2}(?![A-Za-z0-9/_.-])")

OPAQUE_KEY_MAPS = frozenset({"tags", "customTags", "resourceTypeCodes"})


class CompileConfigError(ValueError):
    """Raised when C19 / T4 / C37 compilation or deploy-config/v1 validation fails."""


def _scan_json_depth_linear(text: str, max_depth: int = MAX_JSON_DEPTH) -> None:
    depth = 0
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == '"':
            i += 1
            while i < n:
                c = text[i]
                if c == "\\":
                    i += 2
                    continue
                if c == '"':
                    i += 1
                    break
                i += 1
            continue
        if ch in "{[":
            depth += 1
            if depth > max_depth:
                raise CompileConfigError("E_CONFINEMENT_DEPTH at input_path")
        elif ch in "}]":
            depth = max(0, depth - 1)
        i += 1


def _check_parsed_depth(val: Any, depth: int = 1, max_depth: int = MAX_JSON_DEPTH) -> None:
    if depth > max_depth:
        raise CompileConfigError("E_CONFINEMENT_DEPTH at input_path")
    if isinstance(val, dict):
        for v in val.values():
            _check_parsed_depth(v, depth + 1, max_depth)
    elif isinstance(val, list):
        for item in val:
            _check_parsed_depth(item, depth + 1, max_depth)


def _json_pairs_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    seen_lower: set[str] = set()
    for k, v in pairs:
        lower = k.lower()
        if lower in RESERVED_JSON_KEYS:
            raise CompileConfigError("E_RESERVED_KEY at input_json")
        if lower in seen_lower:
            raise CompileConfigError("E_DUPLICATE_KEY at input_json")
        seen_lower.add(lower)
        out[k] = v
    return out


def _check_onedrive_path(raw_path: Path, resolved: Path) -> None:
    for p in (raw_path, resolved):
        for part in p.parts:
            low = part.lower()
            if low == "onedrive" or low.startswith("onedrive - "):
                raise CompileConfigError("E_CONFINEMENT_ONEDRIVE at input_path")
    for env_name in ("OneDrive", "OneDriveCommercial", "OneDriveConsumer"):
        env_val = os.environ.get(env_name, "").strip()
        if env_val:
            try:
                env_resolved = Path(env_val).resolve()
                resolved.relative_to(env_resolved)
                raise CompileConfigError("E_CONFINEMENT_ONEDRIVE at input_path")
            except ValueError:
                pass


def _read_confined_json(
    file_path: str | Path,
    *,
    reject_git_tree: bool = True,
    allow_test_repo_fixtures: bool = False,
) -> Any:
    raw_path = Path(file_path)
    for candidate in (raw_path, *raw_path.parents):
        if candidate.is_symlink() or os.path.islink(str(candidate)):
            raise CompileConfigError("E_CONFINEMENT_SYMLINK at input_path")

    resolved = raw_path.resolve()
    _check_onedrive_path(raw_path, resolved)

    in_tests_dir = False
    if allow_test_repo_fixtures:
        try:
            resolved.relative_to((REPO_ROOT / "tests").resolve())
            in_tests_dir = True
        except ValueError:
            in_tests_dir = False

    if reject_git_tree and not in_tests_dir:
        for ancestor in (resolved, *resolved.parents):
            if (ancestor / ".git").exists():
                raise CompileConfigError("E_CONFINEMENT_GIT_TREE at input_path")

    if not resolved.is_file():
        raise CompileConfigError("E_CONFINEMENT_NOT_FILE at input_path")

    raw_bytes = resolved.read_bytes()
    if len(raw_bytes) > MAX_JSON_BYTES:
        raise CompileConfigError("E_CONFINEMENT_MAX_BYTES at input_path")
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        raise CompileConfigError("E_CONFINEMENT_BOM at input_path")

    try:
        raw_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CompileConfigError("E_CONFINEMENT_UTF8 at input_path") from exc

    _scan_json_depth_linear(raw_text, MAX_JSON_DEPTH)
    try:
        parsed = json.loads(raw_text, object_pairs_hook=_json_pairs_hook)
    except CompileConfigError:
        raise
    except json.JSONDecodeError as exc:
        raise CompileConfigError("E_INVALID_JSON at input_path") from exc
    _check_parsed_depth(parsed, 1, MAX_JSON_DEPTH)
    return parsed


def _looks_like_secret_value(val: str) -> bool:
    if PEM_RE.search(val):
        return True
    if AZURE_CONN_SECRET_RE.search(val):
        return True
    if AUTH_HEADER_RE.search(val):
        return True
    if JWT_RE.search(val):
        return True
    if SAS_SIG_RE.search(val):
        return True
    if PROVIDER_TOKEN_RE.search(val):
        return True
    if HEX_SECRET_RE.search(val):
        return True
    for match in BASE64_CANDIDATE_RE.finditer(val):
        tok = match.group(0)
        has_upper = any("A" <= ch <= "Z" for ch in tok)
        has_lower = any("a" <= ch <= "z" for ch in tok)
        has_digit = any("0" <= ch <= "9" for ch in tok)
        if has_upper and has_lower and has_digit:
            return True
    return False


def _scan_security_and_smuggling(
    obj: Any,
    path: str = "$",
    *,
    opaque_keys: bool = False,
) -> None:
    if isinstance(obj, dict):
        seen_lower: set[str] = set()
        for idx, (k, v) in enumerate(obj.items()):
            if not isinstance(k, str):
                raise CompileConfigError(f"E_NON_STRING_KEY at {path}[{idx}]")
            child_path = f"{path}[{idx}]" if opaque_keys else f"{path}.{k}"
            lower = k.lower()
            if lower in RESERVED_JSON_KEYS:
                raise CompileConfigError(f"E_RESERVED_KEY at {child_path}")
            if lower in seen_lower:
                raise CompileConfigError(f"E_DUPLICATE_KEY at {child_path}")
            seen_lower.add(lower)
            if SMUGGLING_CHAR_RE.search(k):
                raise CompileConfigError(f"E_SMUGGLING_CHAR at {child_path}")
            if k in SECURE_STRING_KEYS or any(sub in lower for sub in SECRET_KEY_SUBSTRINGS):
                raise CompileConfigError(f"E_SECRET_KEY at {child_path}")
            _scan_security_and_smuggling(
                v,
                child_path,
                opaque_keys=(k in OPAQUE_KEY_MAPS),
            )
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _scan_security_and_smuggling(item, f"{path}[{idx}]", opaque_keys=False)
    elif isinstance(obj, str):
        if SMUGGLING_CHAR_RE.search(obj):
            raise CompileConfigError(f"E_SMUGGLING_CHAR at {path}")
        is_c19_digest = (
            path
            in (
                "$.c19.interrogation.ruleSetSha256",
                "$.c19.interrogation.designFingerprint",
                "$.interrogation.ruleSetSha256",
                "$.interrogation.designFingerprint",
            )
            or bool(re.match(r"^\$\.c19\.waivers\[\d+\]\.evidenceHash\Z", path))
        )
        if is_c19_digest and SHA256_PREFIXED_RE.match(obj):
            return
        if _looks_like_secret_value(obj):
            raise CompileConfigError(f"E_SECRET_VALUE at {path}")


def _assert_no_secure_strings(obj: Any, path: str = "$") -> None:
    _scan_security_and_smuggling(obj, path)


def _assert_no_explicit_nulls(obj: Any, path: str = "$") -> None:
    if obj is None:
        raise CompileConfigError(f"E_EXPLICIT_NULL at {path}")
    if isinstance(obj, dict):
        for idx, (k, v) in enumerate(obj.items()):
            child_path = f"{path}[{idx}]" if k in OPAQUE_KEY_MAPS else f"{path}.{k}"
            if v is None:
                raise CompileConfigError(f"E_EXPLICIT_NULL at {child_path}")
            _assert_no_explicit_nulls(v, child_path)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _assert_no_explicit_nulls(item, f"{path}[{idx}]")


def _load_deploy_contract(contract_path: Path = DEFAULT_DEPLOY_CONTRACT_PATH) -> dict[str, Any]:
    data = json.loads(contract_path.read_text(encoding="utf-8"))
    if data.get("schema") != "avdops-deploy-contract/v1":
        raise CompileConfigError("Invalid deploy-contract.json schema.")
    return data


def _check_pattern(value: str, pattern_spec: dict[str, Any], field_name: str) -> str:
    flags = 0 if pattern_spec.get("caseSensitive", True) else re.IGNORECASE
    regex = re.compile(rf"^(?:{pattern_spec['core']})\Z", flags)
    if not isinstance(value, str) or "\n" in value or "\r" in value or not regex.match(value):
        raise CompileConfigError(f"E_CONTRACT_PATTERN at $.{field_name}")
    return value


def _check_arm_resource_id(value: str, pattern_spec: dict[str, Any], field_name: str) -> str:
    _check_pattern(value, pattern_spec, field_name)
    segs = value.split("/")
    if any(seg in (".", "..") for seg in segs):
        raise CompileConfigError(f"E_ARM_ID_TRAVERSAL at $.{field_name}")
    return value


def _validate_arm_id_and_sub(
    value: str,
    pattern_spec: dict[str, Any],
    field_path: str,
    expected_provider: str,
    expected_types: tuple[str, ...],
    allowed_subs_lower: set[str],
) -> str:
    _check_pattern(value, pattern_spec, field_path.lstrip("$."))
    segs = value.split("/")
    if any(seg in (".", "..") for seg in segs):
        raise CompileConfigError(f"E_ARM_ID_TRAVERSAL at {field_path}")
    # /subscriptions/<sub>/resourceGroups/<rg>/providers/<provider>/<type>/<name>[/<subType>/<subName>]
    if len(segs) < 9 or segs[1].lower() != "subscriptions" or segs[3].lower() != "resourcegroups" or segs[5].lower() != "providers":
        raise CompileConfigError(f"E_ARM_ID_SHAPE at {field_path}")
    sub_id = segs[2].lower()
    if sub_id not in allowed_subs_lower:
        raise CompileConfigError(f"E_ARM_ID_UNAPPROVED_SUB at {field_path}")
    provider = segs[6]
    if provider.lower() != expected_provider.lower():
        raise CompileConfigError(f"E_ARM_ID_PROVIDER at {field_path}")
    if len(expected_types) == 1:
        if len(segs) != 9 or segs[7].lower() != expected_types[0].lower():
            raise CompileConfigError(f"E_ARM_ID_TYPE at {field_path}")
    elif len(expected_types) == 2 and (
        len(segs) != 11
        or segs[7].lower() != expected_types[0].lower()
        or segs[9].lower() != expected_types[1].lower()
    ):
        raise CompileConfigError(f"E_ARM_ID_TYPE at {field_path}")
    return value


def _resolve_schema_ref(spec: dict[str, Any], defs: dict[str, Any]) -> dict[str, Any]:
    seen: set[str] = set()
    cur = spec
    while "$ref" in cur:
        ref = cur["$ref"]
        if ref in seen or not isinstance(ref, str) or not ref.startswith("#/$defs/"):
            raise CompileConfigError("E_SCHEMA_REF_CYCLE at $ref")
        seen.add(ref)
        ref_name = ref.split("/")[-1]
        if ref_name not in defs:
            raise CompileConfigError(f"E_SCHEMA_REF_MISSING at {ref}")
        cur = defs[ref_name]
    return cur


def _matches_schema_silent(value: Any, spec: dict[str, Any], defs: dict[str, Any]) -> bool:
    try:
        _validate_schema_node(value, spec, defs, "$")
        return True
    except CompileConfigError:
        return False


def _validate_schema_node(
    value: Any,
    raw_spec: dict[str, Any],
    defs: dict[str, Any],
    path: str,
) -> None:
    spec = _resolve_schema_ref(raw_spec, defs)

    if "const" in spec and value != spec["const"]:
        raise CompileConfigError(f"E_SCHEMA_CONST at {path}")
    if "enum" in spec and value not in spec["enum"]:
        raise CompileConfigError(f"E_SCHEMA_ENUM at {path}")

    expected_type = spec.get("type")
    if expected_type == "string":
        if not isinstance(value, str):
            raise CompileConfigError(f"E_SCHEMA_TYPE at {path}")
    elif expected_type == "boolean":
        if not isinstance(value, bool):
            raise CompileConfigError(f"E_SCHEMA_TYPE at {path}")
    elif expected_type == "integer":
        if not isinstance(value, int) or isinstance(value, bool):
            raise CompileConfigError(f"E_SCHEMA_TYPE at {path}")
    elif expected_type == "number":
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(float(value)):
            raise CompileConfigError(f"E_SCHEMA_TYPE at {path}")
    elif expected_type == "array":
        if not isinstance(value, list):
            raise CompileConfigError(f"E_SCHEMA_TYPE at {path}")
    elif expected_type == "object" and not isinstance(value, dict):
        raise CompileConfigError(f"E_SCHEMA_TYPE at {path}")

    if isinstance(value, str):
        if "minLength" in spec and len(value) < spec["minLength"]:
            raise CompileConfigError(f"E_SCHEMA_MIN_LENGTH at {path}")
        if "maxLength" in spec and len(value) > spec["maxLength"]:
            raise CompileConfigError(f"E_SCHEMA_MAX_LENGTH at {path}")
        if "pattern" in spec and (
            "\n" in value or "\r" in value or not re.match(rf"^(?:{spec['pattern']})\Z", value)
        ):
            raise CompileConfigError(f"E_SCHEMA_PATTERN at {path}")
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        if not math.isfinite(float(value)):
            raise CompileConfigError(f"E_SCHEMA_TYPE at {path}")
        if "minimum" in spec and value < spec["minimum"]:
            raise CompileConfigError(f"E_SCHEMA_MINIMUM at {path}")
        if "exclusiveMinimum" in spec and value <= spec["exclusiveMinimum"]:
            raise CompileConfigError(f"E_SCHEMA_EXCLUSIVE_MINIMUM at {path}")
        if "maximum" in spec and value > spec["maximum"]:
            raise CompileConfigError(f"E_SCHEMA_MAXIMUM at {path}")
    elif isinstance(value, list):
        if "minItems" in spec and len(value) < spec["minItems"]:
            raise CompileConfigError(f"E_SCHEMA_MIN_ITEMS at {path}")
        if "maxItems" in spec and len(value) > spec["maxItems"]:
            raise CompileConfigError(f"E_SCHEMA_MAX_ITEMS at {path}")
        if spec.get("uniqueItems"):
            canonical_items = [json.dumps(item, sort_keys=True) for item in value]
            if len(set(canonical_items)) != len(canonical_items):
                raise CompileConfigError(f"E_SCHEMA_UNIQUE_ITEMS at {path}")
        if "items" in spec:
            for idx, item in enumerate(value):
                _validate_schema_node(item, spec["items"], defs, f"{path}[{idx}]")
    elif isinstance(value, dict):
        if "maxProperties" in spec and len(value) > spec["maxProperties"]:
            raise CompileConfigError(f"E_SCHEMA_MAX_PROPERTIES at {path}")
        for req in spec.get("required", []):
            if req not in value:
                raise CompileConfigError(f"E_SCHEMA_REQUIRED at {path}.{req}")
        props = spec.get("properties", {})
        prop_names_spec = spec.get("propertyNames")
        addl_props = spec.get("additionalProperties", True)
        is_opaque = path.split(".")[-1] in OPAQUE_KEY_MAPS
        for idx, (k, v) in enumerate(value.items()):
            key_path = f"{path}[{idx}]" if is_opaque else f"{path}.{k}"
            if prop_names_spec is not None:
                _validate_schema_node(k, prop_names_spec, defs, key_path)
            if k in props:
                _validate_schema_node(v, props[k], defs, key_path)
            else:
                if addl_props is False:
                    raise CompileConfigError(f"E_SCHEMA_ADDITIONAL_PROPERTY at {key_path}")
                if isinstance(addl_props, dict):
                    _validate_schema_node(v, addl_props, defs, key_path)

    if "not" in spec and _matches_schema_silent(value, spec["not"], defs):
        raise CompileConfigError(f"E_SCHEMA_NOT at {path}")

    if "allOf" in spec:
        for sub_spec in spec["allOf"]:
            _validate_schema_node(value, sub_spec, defs, path)

    if "if" in spec:
        if _matches_schema_silent(value, spec["if"], defs):
            if "then" in spec:
                _validate_schema_node(value, spec["then"], defs, path)
        elif "else" in spec:
            _validate_schema_node(value, spec["else"], defs, path)


def _check_tag_key_rules(key: str, path: str) -> str:
    if not isinstance(key, str) or not key:
        raise CompileConfigError(f"E_TAG_KEY_INVALID at {path}")
    if SMUGGLING_CHAR_RE.search(key) or TAG_KEY_DISALLOWED_CHARS_RE.search(key) or not TAG_KEY_ASCII_RE.match(key):
        raise CompileConfigError(f"E_TAG_KEY_INVALID at {path}")
    if key.casefold() in RESERVED_LAB_TAG_KEYS:
        raise CompileConfigError(f"E_RESERVED_LAB_TAG at {path}")
    return key


def _validate_extra_tag_invariants(obj: dict[str, Any], path_prefix: str = "$") -> None:
    tags = obj.get("tags")
    if isinstance(tags, dict):
        for idx, k in enumerate(tags.keys()):
            _check_tag_key_rules(k, f"{path_prefix}.tags[{idx}]")
    req_tags = obj.get("requiredTagKeys")
    if isinstance(req_tags, list):
        seen: set[str] = set()
        for idx, k in enumerate(req_tags):
            _check_tag_key_rules(k, f"{path_prefix}.requiredTagKeys[{idx}]")
            cf = k.casefold()
            if cf in seen:
                raise CompileConfigError(f"E_DUPLICATE_TAG_KEY at {path_prefix}.requiredTagKeys[{idx}]")
            seen.add(cf)


def _validate_c37_doc(
    doc: Any,
    schema_path: Path = DEFAULT_CAF_BINDING_SCHEMA_PATH,
    label: str = "c37",
) -> dict[str, Any]:
    if not isinstance(doc, dict):
        raise CompileConfigError(f"E_SCHEMA_TYPE at $.{label}")
    _assert_no_explicit_nulls(doc, f"$.{label}")
    _scan_security_and_smuggling(doc, f"$.{label}")
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    _validate_schema_node(doc, schema, schema.get("$defs", {}), f"$.{label}")
    tagging = doc.get("tagging")
    if isinstance(tagging, dict):
        for idx, k in enumerate(tagging.get("requiredTagKeys") or []):
            _check_tag_key_rules(k, f"$.{label}.tagging.requiredTagKeys[{idx}]")
        for idx, k in enumerate((tagging.get("customTags") or {}).keys()):
            _check_tag_key_rules(k, f"$.{label}.tagging.customTags[{idx}]")
    return doc


def _map_c19_to_solver_facts(
    c19: dict[str, Any],
    t4_mapped: dict[str, Any],
    cloud: str,
    domains: dict[str, list[Any]],
) -> dict[str, Any]:
    facts: dict[str, Any] = dict(t4_mapped)
    facts["cloud"] = cloud

    direct_keys = (
        "isolationClass",
        "hostPlacement",
        "connectivity",
        "legacyAuthRequired",
        "infraPosture",
        "licenseTier",
        "licenseSku",
        "hasWindowsClientAddOn",
        "desktopOfficeDeployed",
        "poolType",
        "profileAuth",
        "externalB2B",
        "regulatedData",
        "endpointPosture",
        "usbRedirection",
        "clipboardRedirection",
        "scpEnabled",
        "intuneMamByod",
        "clientType",
        "gpuVendor",
        "maxSessionLimit",
        "cloudOnlyServiceEnabled",
        "sharesBoundaryWithStandard",
        "availabilityClass",
        "hostAgent",
        "sentinelGrantMisuseDetected",
        "appMultiSessionCompat",
        "bcdrModel",
        "delivery",
    )
    for k in direct_keys:
        if k in c19 and c19[k] is not None:
            val = c19[k]
            if k in domains and val in domains[k]:
                facts[k] = val
            elif k in domains and val not in ("unknown", "undecided"):
                raise CompileConfigError(f"Invalid C19 value {val!r} for constraint domain {k!r}.")

    ident_c = c19.get("identityConstraints")
    if ident_c in ("entra-only", "hybrid-ad", "entra-ds"):
        facts["identityLane"] = ident_c

    if (
        "profileAuth" not in facts
        and c19.get("profileSolution") == "fslogix"
        and ident_c == "entra-only"
    ):
        facts["profileAuth"] = "aadkerb"

    return facts


def _validate_session_host_vm_applications(
    apps: Any,
    path: str,
    approved_subscriptions: list[str] | None = None,
    read_only_platform_subscriptions: list[str] | None = None,
) -> list[dict[str, Any]]:
    if apps is None:
        return []
    if not isinstance(apps, list):
        raise CompileConfigError("sessionHostVmApplications must be an array.")
    if len(apps) == 0:
        return []
    if path != "automated":
        raise CompileConfigError(f"sessionHostVmApplications is only supported on path 'automated' (got {path!r}).")
    if len(apps) > 25:
        raise CompileConfigError(f"sessionHostVmApplications count ({len(apps)}) exceeds maximum 25.")

    allowed_subs = {
        str(s).strip().lower()
        for s in (*(approved_subscriptions or ()), *(read_only_platform_subscriptions or ()))
        if str(s).strip()
    }
    seen_orders: set[int] = set()
    seen_app_defs: set[str] = set()
    normalized: list[dict[str, Any]] = []
    allowed_keys = {"packageReferenceId", "order", "treatFailureAsDeploymentFailure"}

    for idx, item in enumerate(apps):
        if not isinstance(item, dict):
            raise CompileConfigError(f"sessionHostVmApplications[{idx}] must be an object.")
        extra = set(item.keys()) - allowed_keys
        if extra:
            raise CompileConfigError(f"sessionHostVmApplications[{idx}] contains unexpected properties: {sorted(extra)!r}.")
        for req in allowed_keys:
            if req not in item:
                raise CompileConfigError(f"sessionHostVmApplications[{idx}] missing required property {req!r}.")
        pkg_ref = item["packageReferenceId"]
        if (
            not isinstance(pkg_ref, str)
            or len(pkg_ref) > 512
            or SMUGGLING_CHAR_RE.search(pkg_ref)
            or any(seg in (".", "..") for seg in pkg_ref.split("/"))
        ):
            raise CompileConfigError(f"sessionHostVmApplications[{idx}].packageReferenceId is invalid.")
        m = VM_APP_REF_RE.match(pkg_ref)
        if not m:
            raise CompileConfigError(
                f"sessionHostVmApplications[{idx}].packageReferenceId must be a Compute Gallery application version ARM ID with strict SemVer (rejecting /versions/latest)."
            )
        sub_id = m.group(1).lower()
        if allowed_subs and sub_id not in allowed_subs:
            raise CompileConfigError(
                f"sessionHostVmApplications[{idx}].packageReferenceId subscription {sub_id!r} is outside approvedSubscriptions and readOnlyPlatformSubscriptions."
            )
        order_val = item["order"]
        if isinstance(order_val, bool) or not isinstance(order_val, int) or order_val < 1 or order_val > 25:
            raise CompileConfigError(f"sessionHostVmApplications[{idx}].order must be an integer 1..25.")
        if order_val in seen_orders:
            raise CompileConfigError(f"Duplicate order ({order_val}) in sessionHostVmApplications.")
        seen_orders.add(order_val)
        app_def_id = re.sub(r"/[vV][eE][rR][sS][iI][oO][nN][sS]/[^/]+\Z", "", pkg_ref).lower()
        if app_def_id in seen_app_defs:
            raise CompileConfigError(f"Duplicate Gallery application definition ID in sessionHostVmApplications[{idx}].")
        seen_app_defs.add(app_def_id)
        treat_fail = item["treatFailureAsDeploymentFailure"]
        if not isinstance(treat_fail, bool):
            raise CompileConfigError(
                f"sessionHostVmApplications[{idx}].treatFailureAsDeploymentFailure must be a boolean."
            )
        normalized.append(
            {
                "packageReferenceId": pkg_ref,
                "order": int(order_val),
                "treatFailureAsDeploymentFailure": bool(treat_fail),
            }
        )
    return normalized


def validate_deploy_config(
    config: dict[str, Any],
    schema_path: Path = DEFAULT_DEPLOY_SCHEMA_PATH,
    allow_v1: bool = True,
) -> None:
    """Validate emitted config against site/deploy/deploy-config.schema.json (stdlib Draft 2020-12 subset)."""
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        raise CompileConfigError("Compiled deploy-config must be a JSON object.")

    if allow_v1 and config.get("schema") == "deploy-config/v1":
        schema = json.loads(json.dumps(schema))
        schema.get("properties", {})["schema"] = {"type": "string", "enum": ["deploy-config/v1", "deploy-config/v2"]}

    _scan_security_and_smuggling(config, "$")
    _validate_schema_node(config, schema, schema.get("$defs", {}), "$")
    _validate_extra_tag_invariants(config, "$")

    approved_lower = {s.lower() for s in config.get("approvedSubscriptions", [])}
    ro_lower = {s.lower() for s in config.get("readOnlyPlatformSubscriptions", [])}
    if approved_lower & ro_lower:
        raise CompileConfigError("E_SUB_DISJOINTNESS at $.readOnlyPlatformSubscriptions")
    if config.get("path") == "poc" and config.get("keyManagementDisks") == "CustomerManaged":
        raise CompileConfigError("Unsupported keyManagementDisks 'CustomerManaged' for path 'poc'.")
    if "sessionHostVmApplications" in config:
        _validate_session_host_vm_applications(
            config["sessionHostVmApplications"],
            str(config.get("path") or ""),
            list(config.get("approvedSubscriptions") or []),
            list(config.get("readOnlyPlatformSubscriptions") or []),
        )


_RFC1918_NETS = (
    ipaddress.IPv4Network("10.0.0.0/8"),
    ipaddress.IPv4Network("172.16.0.0/12"),
    ipaddress.IPv4Network("192.168.0.0/16"),
)


def is_valid_rfc1918_cidr(cidr: str) -> bool:
    """Strict RFC1918 IPv4 CIDR validator (strict=True, zero host bits; never ipaddress.is_private)."""
    if not isinstance(cidr, str):
        return False
    raw = cidr.strip()
    if not raw or "/" not in raw:
        return False
    try:
        net = ipaddress.IPv4Network(raw, strict=True)
    except ValueError:
        return False
    return any(net.subnet_of(base) for base in _RFC1918_NETS)


def _ceil_pow2(n: int) -> int:
    target = max(1, math.ceil(n))
    val = 1
    while val < target:
        val *= 2
    return val


def _prefix_for_block(block_size: int) -> int:
    return 32 - round(math.log2(block_size))


def derive_greenfield_subnets(config: dict[str, Any]) -> dict[str, Any]:
    """Deterministic single-CIDR greenfield subnet carving matching site/deploy/deploy-core.js byte-for-byte."""
    vnet_prefix = str(config.get("vnetAddressPrefix") or "").strip()
    if not is_valid_rfc1918_cidr(vnet_prefix):
        raise CompileConfigError(
            f"Invalid RFC1918 vnetAddressPrefix {vnet_prefix!r} (must be strict 10/8, 172.16/12, or 192.168/16 with zero host bits)."
        )
    vnet = ipaddress.IPv4Network(vnet_prefix, strict=True)
    vnet_start = int(vnet.network_address)
    vnet_end = int(vnet.broadcast_address)

    hosts_count = max(1, int(config.get("sessionHostCount") or 2))
    ua = config.get("usageAssumptions") if isinstance(config.get("usageAssumptions"), dict) else {}
    pe_count = int(ua.get("privateEndpointCount") or 0)
    bastion_count = int(ua.get("bastionCount") or 0)
    path = str(config.get("path") or "standard")
    routing = str(config.get("defaultRouting") or "nat")
    raw_sb = str(config.get("storageBackend") or "azureFiles")
    storage_backend = "azureFiles" if raw_sb == "azurefiles" else raw_sb
    fw_sku = config.get("firewallSku") or ("Standard" if routing == "nva" else None)
    forced_tunneling = bool(config.get("forcedTunneling"))

    hosts_block = max(64, _ceil_pow2(hosts_count * 3 + 5))
    pe_prefix = 26 if pe_count > 20 else 27

    specs: list[dict[str, Any]] = [
        {
            "order": 0,
            "name": "snet-avd-hosts",
            "purpose": "hosts",
            "prefix": _prefix_for_block(hosts_block),
            "managedBy": "federalavd",
            "note": f"peak + 2x surge + 5 reserved (min /26, {hosts_block - 5} usable IPs)",
        },
        {
            "order": 1,
            "name": "snet-private-endpoints",
            "purpose": "privateEndpoints",
            "prefix": pe_prefix,
            "managedBy": "federalavd",
            "note": "Private Endpoints (>20 PEs)" if pe_count > 20 else "Private Endpoints (<=20 PEs)",
        },
    ]
    if path == "automated":
        specs.append(
            {
                "order": 2,
                "name": "snet-function-app",
                "purpose": "functionApp",
                "prefix": 28,
                "managedBy": "federalavd",
                "note": "Automated host pool lifecycle Function App delegation",
            }
        )
    if routing == "nva" or fw_sku:
        specs.append(
            {
                "order": 3,
                "name": "AzureFirewallSubnet",
                "purpose": "AzureFirewallSubnet",
                "prefix": 26,
                "managedBy": "out-of-band",
                "note": "Out-of-band hub reservation; NOT emitted into networking.parameters.json",
            }
        )
    if fw_sku == "Basic" or (forced_tunneling and fw_sku in ("Standard", "Premium")):
        specs.append(
            {
                "order": 4,
                "name": "AzureFirewallManagementSubnet",
                "purpose": "AzureFirewallManagementSubnet",
                "prefix": 26,
                "managedBy": "out-of-band",
                "note": "Required for Azure Firewall Basic SKU or forced-tunneled Standard/Premium (out-of-band)",
            }
        )
    if bastion_count > 0:
        specs.append(
            {
                "order": 5,
                "name": "AzureBastionSubnet",
                "purpose": "AzureBastionSubnet",
                "prefix": 26,
                "managedBy": "out-of-band",
                "note": "Out-of-band Azure Bastion reservation; NOT emitted into networking.parameters.json",
            }
        )
    if storage_backend == "anf":
        specs.append(
            {
                "order": 6,
                "name": "snet-anf-delegated",
                "purpose": "anf-delegated",
                "prefix": 28,
                "managedBy": "out-of-band",
                "note": "ANF minimum /28; plan /26-/27 for multi-volume estates (Learn: delegate-subnet)",
            }
        )

    specs.sort(key=lambda s: (s["prefix"], s["order"]))
    cursor = vnet_start
    total_blocks = 0
    all_subnets: list[dict[str, Any]] = []
    for spec in specs:
        block_size = 1 << (32 - spec["prefix"])
        total_blocks += block_size
        aligned = ((cursor + block_size - 1) // block_size) * block_size
        if aligned + block_size - 1 > vnet_end:
            min_prefix = max(8, _prefix_for_block(_ceil_pow2(total_blocks)))
            raise CompileConfigError(
                f"vnetAddressPrefix {vnet_prefix} cannot fit all required and reserved subnets without overlap; minimum recommended prefix is /{min_prefix}."
            )
        all_subnets.append(
            {
                "name": spec["name"],
                "addressPrefix": f"{ipaddress.IPv4Address(aligned)}/{spec['prefix']}",
                "purpose": spec["purpose"],
                "prefix": spec["prefix"],
                "usableIps": block_size - 5,
                "managedBy": spec["managedBy"],
                "note": spec["note"],
            }
        )
        cursor = aligned + block_size

    return {
        "vnetAddressPrefix": vnet_prefix,
        "managedSubnets": [s for s in all_subnets if s["managedBy"] == "federalavd"],
        "reservedOutOfBandSubnets": [s for s in all_subnets if s["managedBy"] == "out-of-band"],
        "allSubnets": all_subnets,
    }


def check_brownfield_capacity(
    subnet_prefix: str,
    session_host_count: int,
    helper_count: int = 0,
    used_ips: int = 0,
) -> dict[str, Any]:
    """Unified brownfield subnet IP capacity check matching deploy-core.js and FederalAvdDeploy.psm1."""
    if not is_valid_rfc1918_cidr(subnet_prefix):
        raise CompileConfigError(f"Invalid RFC1918 existingSubnetPrefix {subnet_prefix!r}.")
    net = ipaddress.IPv4Network(subnet_prefix.strip(), strict=True)
    hosts = max(1, int(session_host_count))
    helpers = max(0, int(helper_count))
    used = max(0, int(used_ips))
    available = net.num_addresses - 5 - used
    required = (hosts * 3) + helpers + 1
    return {
        "subnetPrefix": subnet_prefix.strip(),
        "prefix": net.prefixlen,
        "totalIps": net.num_addresses,
        "usedIps": used,
        "availableIps": available,
        "requiredIps": required,
        "sufficient": available >= required,
        "note": "Offline check assumes usedIps=0; Wave 2 Tier 1 queries live usedIps from ARM.",
    }


def _merge_c37_tagging(
    org_doc: dict[str, Any] | None,
    stamp_doc: dict[str, Any] | None,
    is_lab: bool,
) -> tuple[list[str] | None, dict[str, str] | None]:
    org_tagging = (org_doc or {}).get("tagging") or {}
    stamp_tagging = (stamp_doc or {}).get("tagging") or {}

    req_map: dict[str, str] = {}
    for layer_name, t_obj in (("org", org_tagging), ("stamp", stamp_tagging)):
        seen_layer: set[str] = set()
        for idx, raw_k in enumerate(t_obj.get("requiredTagKeys") or []):
            _check_tag_key_rules(raw_k, f"$.{layer_name}.tagging.requiredTagKeys[{idx}]")
            cf = raw_k.casefold()
            if cf in seen_layer:
                raise CompileConfigError(f"E_DUPLICATE_TAG_KEY at $.{layer_name}.tagging.requiredTagKeys[{idx}]")
            seen_layer.add(cf)
            if cf in req_map and req_map[cf] != raw_k:
                raise CompileConfigError(f"E_TAG_CASING_CONFLICT at $.{layer_name}.tagging.requiredTagKeys[{idx}]")
            req_map[cf] = raw_k

    org_std = org_tagging.get("standardTags") or {}
    stamp_std = stamp_tagging.get("standardTags") or {}
    org_cust = org_tagging.get("customTags") or {}
    stamp_cust = stamp_tagging.get("customTags") or {}

    std_keys_cf: set[str] = set()
    for layer_name, s_map in (("org", org_std), ("stamp", stamp_std)):
        for k in s_map:
            _check_tag_key_rules(k, f"$.{layer_name}.tagging.standardTags.{k}")
            std_keys_cf.add(k.casefold())

    for layer_name, c_map in (("org", org_cust), ("stamp", stamp_cust)):
        seen_cust: set[str] = set()
        for idx, k in enumerate(c_map.keys()):
            _check_tag_key_rules(k, f"$.{layer_name}.tagging.customTags[{idx}]")
            cf = k.casefold()
            if cf in seen_cust:
                raise CompileConfigError(f"E_DUPLICATE_TAG_KEY at $.{layer_name}.tagging.customTags[{idx}]")
            seen_cust.add(cf)
            if cf in std_keys_cf:
                raise CompileConfigError(f"E_TAG_STD_CUSTOM_COLLISION at $.{layer_name}.tagging.customTags[{idx}]")

    merged_tags_cf: dict[str, tuple[str, str]] = {}
    for k, v in org_std.items():
        merged_tags_cf[k.casefold()] = (k, v)
    for k, v in stamp_std.items():
        merged_tags_cf[k.casefold()] = (k, v)
    for k, v in org_cust.items():
        merged_tags_cf[k.casefold()] = (k, v)
    for k, v in stamp_cust.items():
        merged_tags_cf[k.casefold()] = (k, v)

    merged_tags = {orig_k: val for orig_k, val in merged_tags_cf.values()}
    max_tags = 45 if is_lab else 50
    if len(merged_tags) > max_tags:
        raise CompileConfigError("E_TAG_LIMIT at $.tags")

    out_req = sorted(req_map.values(), key=str.casefold) if req_map else None
    out_tags = merged_tags if (merged_tags or org_std or stamp_std or org_cust or stamp_cust) else None
    return out_req, out_tags


def _collect_template_projection_warnings(
    config: dict[str, Any],
    preview_warnings: list[str],
) -> list[str]:
    warnings: list[str] = list(preview_warnings)
    path = config["path"]
    naming = config.get("namingConvention") or {}
    rg_overrides = config.get("resourceGroupOverrides") or {}
    deploy_net = bool(config.get("deployNetworking", False))
    deploy_shared = bool(config.get("deploySharedServices", False))

    if path == "poc":
        if naming.get("resourceTypeCodes"):
            warnings.append("hostpoolPoc does not consume namingConvention.resourceTypeCodes.")
        if naming.get("keyVaultNameOverride"):
            warnings.append("hostpoolPoc does not consume namingConvention.keyVaultNameOverride.")
        return warnings

    if deploy_net:
        if naming.get("resourceTypeCodes"):
            warnings.append("networking template does not consume namingConvention.resourceTypeCodes.")
        if naming.get("keyVaultNameOverride"):
            warnings.append("networking template does not consume namingConvention.keyVaultNameOverride.")
    else:
        for net_rg in ("vnetResourceGroupName", "privateDNSZonesResourceGroupName"):
            if rg_overrides.get(net_rg):
                warnings.append(f"deployNetworking=false: resourceGroupOverrides.{net_rg} is unused.")

    if deploy_shared:
        if naming.get("resourceTypeCodes"):
            warnings.append("sharedServices template does not consume namingConvention.resourceTypeCodes.")
    else:
        for ss_rg in (
            "consolidatedResourceGroupName",
            "avdControlPlaneResourceGroupNameOverride",
            "globalFeedResourceGroupNameOverride",
        ):
            if rg_overrides.get(ss_rg):
                warnings.append(f"deploySharedServices=false: resourceGroupOverrides.{ss_rg} is unused.")

    if path == "automated" and naming.get("resourceTypeCodes"):
        warnings.append("automatedHostPool template does not consume namingConvention.resourceTypeCodes.")

    return warnings


def _parse_strict_iso_date(date_text: Any, field_name: str) -> date:
    if not isinstance(date_text, str) or not ISO_DATE_RE.match(date_text):
        raise CompileConfigError(f"Invalid {field_name} {date_text!r}: expected YYYY-MM-DD.")
    try:
        return date.fromisoformat(date_text)
    except ValueError as exc:
        raise CompileConfigError(f"Invalid {field_name} {date_text!r}: not a valid calendar date.") from exc


def _parse_utc_timestamp(ts_val: datetime | str, field_name: str) -> datetime:
    if isinstance(ts_val, datetime):
        if ts_val.tzinfo is None:
            raise CompileConfigError(f"Invalid {field_name}: naive datetime without UTC timezone.")
        return ts_val.astimezone(UTC)
    if not isinstance(ts_val, str) or not ts_val.strip():
        raise CompileConfigError(f"Invalid {field_name}: expected ISO-8601 UTC timestamp.")
    raw = ts_val.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise CompileConfigError(f"Invalid {field_name} {ts_val!r}: malformed ISO-8601 timestamp.") from exc
    if parsed.tzinfo is None:
        raise CompileConfigError(f"Invalid {field_name} {ts_val!r}: timezone offset required.")
    return parsed.astimezone(UTC)


def _validate_c19_waivers(waivers: Any, evaluation_date: date) -> None:
    if waivers is None:
        return
    if not isinstance(waivers, list):
        raise CompileConfigError("C19 waivers must be a JSON array.")
    eval_str = evaluation_date.isoformat()
    for idx, w in enumerate(waivers):
        if not isinstance(w, dict):
            raise CompileConfigError(f"C19 waivers[{idx}] must be a JSON object.")
        for wk in w:
            if wk not in ALLOWED_WAIVER_KEYS:
                raise CompileConfigError(f"C19 waivers[{idx}] contains disallowed property {wk!r}.")
        check_id = w.get("checkId")
        if not isinstance(check_id, str) or not WAIVER_CHECK_ID_RE.match(check_id):
            raise CompileConfigError(f"C19 waivers[{idx}] has missing or invalid checkId.")
        scope_id = w.get("scopeId")
        if not isinstance(scope_id, str) or not WAIVER_SCOPE_ID_RE.match(scope_id):
            raise CompileConfigError(f"C19 waivers[{idx}] has missing or invalid scopeId.")
        reason_code = w.get("reasonCode")
        if reason_code not in VALID_WAIVER_REASONS:
            raise CompileConfigError(f"C19 waivers[{idx}] has missing or invalid reasonCode.")
        comp_cls = w.get("compensatingControlClass")
        if comp_cls is not None and (not isinstance(comp_cls, str) or not WAIVER_CTRL_CLASS_RE.match(comp_cls)):
            raise CompileConfigError(f"C19 waivers[{idx}] has invalid compensatingControlClass.")
        approver_role = w.get("approverRole")
        if approver_role not in VALID_WAIVER_ROLES:
            raise CompileConfigError(f"C19 waivers[{idx}] failed closed: missing or invalid approverRole.")
        ev_hash = w.get("evidenceHash")
        if not isinstance(ev_hash, str) or not SHA256_PREFIXED_RE.match(ev_hash):
            raise CompileConfigError(f"C19 waivers[{idx}] failed closed: missing or malformed evidenceHash.")
        exp_days = w.get("expiryDays")
        if isinstance(exp_days, bool) or not isinstance(exp_days, int) or exp_days not in VALID_WAIVER_EXPIRY_DAYS:
            raise CompileConfigError(f"C19 waivers[{idx}] failed closed: expiryDays must be one of 30, 90, 180, 365.")
        approved_on = w.get("approvedOn")
        approved_dt = _parse_strict_iso_date(approved_on, f"waivers[{idx}].approvedOn")
        if approved_dt > evaluation_date:
            raise CompileConfigError(
                f"C19 waivers[{idx}] failed closed: approvedOn {approved_on!r} is in the future relative to evaluationDate {eval_str!r}."
            )
        try:
            expiry_dt = approved_dt + timedelta(days=exp_days)
        except OverflowError as exc:
            raise CompileConfigError(f"C19 waivers[{idx}] failed closed: waiver expiry date overflow.") from exc
        if expiry_dt < evaluation_date:
            raise CompileConfigError(
                f"C19 waivers[{idx}] failed closed: expired on {expiry_dt.isoformat()!r} before evaluationDate {eval_str!r}."
            )


def _resolve_meter_needs_for_config(config: dict[str, Any], contract: dict[str, Any]) -> dict[str, float]:
    """Mirror FederalAvdDeploy.psm1 Resolve-MeterNeedsForConfig for offline unknownCeilings parity."""
    path_key = str(config["path"])
    mat = contract["pathMatrix"][path_key]
    needed: dict[str, float] = {}

    deploy_fs = bool(config.get("deployFSLogixStorage", mat["defaultDeployFSLogixStorage"]))
    hosts = 2 if (path_key == "poc" and deploy_fs) else int(config.get("sessionHostCount") or 1)
    vm_sku = str(config.get("virtualMachineSize") or "Standard_D4ads_v5")
    needed[f"vm:{vm_sku}"] = float(hosts)

    deploy_net = bool(config.get("deployNetworking", mat["supportsNetworkingStep"]))
    deploy_ss = bool(config.get("deploySharedServices", mat["supportsSharedServicesStep"]))
    default_routing = str(config.get("defaultRouting") or ("nat" if deploy_net else "default"))
    ua = config.get("usageAssumptions") if isinstance(config.get("usageAssumptions"), dict) else {}

    nat_active = (
        path_key == "poc"
        or (deploy_net and default_routing == "nat")
        or float(ua.get("natGatewayCount") or 0) > 0
    )
    if nat_active:
        ng_qty = float(ua["natGatewayCount"]) if float(ua.get("natGatewayCount") or 0) > 0 else 1.0
        pip_qty = float(ua["publicIpCount"]) if float(ua.get("publicIpCount") or 0) > 0 else 1.0
        needed["natGateway:Standard"] = ng_qty
        needed["publicIp:Static"] = pip_qty

    if deploy_net and default_routing == "nva":
        nva_gb = float(ua.get("nvaDataProcessedGb") or 0)
        if nva_gb > 0:
            needed["nva:DataProcessed"] = nva_gb

    monitoring = bool(config.get("enableMonitoring", mat["defaultEnableMonitoring"]))
    is_lab_meter = config.get("isLab") is True
    auto_lab_new_mon = (
        path_key == "automated"
        and is_lab_meter
        and monitoring
        and config.get("reuseExistingLogAnalyticsWorkspace") is not True
    )
    if monitoring:
        if config.get("reuseExistingLogAnalyticsWorkspace") is True:
            ing = float(config.get("estimatedMonthlyIngestionGb") or 0)
            needed["logAnalytics:PerGB2018"] = ing if ing > 0 else 1.0
        else:
            default_quota = (
                max(0.5, float(contract["safeLimits"]["defaultDailyQuotaGb"]))
                if auto_lab_new_mon
                else float(contract["safeLimits"]["defaultDailyQuotaGb"])
            )
            daily_quota = float(
                config["logAnalyticsDailyQuotaGb"]
                if config.get("logAnalyticsDailyQuotaGb") is not None
                else default_quota
            )
            if auto_lab_new_mon and daily_quota < 0.5:
                raise CompileConfigError(
                    f"Invalid logAnalyticsDailyQuotaGb {daily_quota} for automated lab monitoring; minimum is 0.5 GB/day."
                )
            needed["logAnalytics:PerGB2018"] = round(daily_quota * float(contract["safeLimits"]["ceilingMonthDays"]), 4)

    storage_backend = str(config.get("storageBackend") or "azureFiles")
    if deploy_fs:
        if storage_backend == "anf":
            anf_min = float(contract["safeLimits"]["anfPoolSizeTiBMin"])
            anf_def = float(contract["safeLimits"]["anfPoolSizeTiBDefault"])
            has_explicit_anf = float(ua.get("anfCapacityPoolTiB") or 0) > 0
            actual_anf = float(ua["anfCapacityPoolTiB"]) if has_explicit_anf else anf_def
            eff_min = anf_min if has_explicit_anf else anf_def
            needed["anf:capacityPoolTiB"] = max(actual_anf, eff_min)
            anf_flex = float(ua["anfFlexibleThroughputMiBps"]) if "anfFlexibleThroughputMiBps" in ua else 1.0
            if anf_flex > 0:
                needed["anf:flexibleThroughput"] = anf_flex
        else:
            files_gib = float(ua["filesProvisionedGiB"]) if "filesProvisionedGiB" in ua else 100.0
            if files_gib > 0:
                needed["files:Premium_LRS"] = files_gib

    if config.get("deployDDoSNetworkProtection") is True:
        needed["ddos:NetworkProtection"] = 1.0
    if config.get("virtualNetworkGatewayOnHub") is True or float(ua.get("vpnGatewayCount") or 0) > 0:
        vpn_qty = float(ua["vpnGatewayCount"]) if float(ua.get("vpnGatewayCount") or 0) > 0 else 1.0
        needed["vpnGateway:VpnGw1"] = vpn_qty
    explicit_helper_count = float(ua["helperVmCount"]) if float(ua.get("helperVmCount") or 0) > 0 else 0.0
    if path_key == "automated":
        helper_hosts = max(1.0, explicit_helper_count)
    elif config.get("enableHelperVm") is True or explicit_helper_count > 0:
        helper_hosts = explicit_helper_count if explicit_helper_count > 0 else 1.0
    else:
        helper_hosts = 0.0
    if helper_hosts > 0:
        helper_sku = str(config.get("deploymentVirtualMachineSize") or "Standard_D2ads_v5").strip() or "Standard_D2ads_v5"
        if not re.fullmatch(r"Standard_[A-Za-z0-9_]{2,40}", helper_sku):
            raise CompileConfigError(f"Invalid deploymentVirtualMachineSize '{helper_sku}'.")
        needed[f"helperVm:{helper_sku}"] = helper_hosts

    os_disk_count = float(hosts) + helper_hosts
    if config.get("diskSku") == "StandardSSD_LRS":
        e10_qty = float(ua["standardSsdDiskCount"]) if "standardSsdDiskCount" in ua else os_disk_count
        if e10_qty > 0:
            needed["disk:E10_LRS"] = e10_qty
        if float(ua.get("premiumDiskCount") or 0) > 0:
            needed["disk:P10_LRS"] = float(ua["premiumDiskCount"])
    else:
        p10_qty = float(ua["premiumDiskCount"]) if "premiumDiskCount" in ua else os_disk_count
        if p10_qty > 0:
            needed["disk:P10_LRS"] = p10_qty
        if float(ua.get("standardSsdDiskCount") or 0) > 0:
            needed["disk:E10_LRS"] = float(ua["standardSsdDiskCount"])

    disk_km = str(config.get("keyManagementDisks") or mat["defaultKeyManagementDisks"])
    fs_km = str(config.get("fslogixKeyManagementStorage") or "PlatformManaged")
    if disk_km == "CustomerManagedHSM" or fs_km == "CustomerManagedHSM":
        needed["managedHsm:StandardB1"] = 1.0

    def add_stage_implied(meter_key: str, q_src: str, active: bool, default_qty: float, strict_gate: bool = False) -> None:
        if active:
            qty_val = float(ua[q_src]) if q_src in ua else default_qty
            if qty_val > 0:
                needed[meter_key] = qty_val
        elif not strict_gate and q_src in ua and float(ua[q_src]) > 0:
            needed[meter_key] = float(ua[q_src])

    pe_active = deploy_ss or deploy_fs or disk_km == "CustomerManagedHSM" or fs_km == "CustomerManagedHSM"
    add_stage_implied("privateEndpoint:Standard", "privateEndpointCount", pe_active, 1.0)
    add_stage_implied("privateEndpoint:DataProcessed", "privateEndpointDataProcessedGb", pe_active, 1.0)
    add_stage_implied("privateDnsZone:Zone", "privateDnsZoneCount", deploy_net, 1.0)
    add_stage_implied("privateDns:Queries", "privateDnsQueryCount", deploy_net, 1000000.0)
    add_stage_implied("natGateway:DataProcessed", "natGatewayDataProcessedGb", nat_active, 1.0)

    backup_vm = (
        config.get("recoveryServices") is True
        or config.get("enableFSLogixBackup") is True
        or config.get("deployFSLogixBackupVault") is True
    )
    rsv_active = (path_key in ("standard", "automated") and deploy_fs) or backup_vm
    add_stage_implied("recoveryServicesVault:Base", "recoveryServicesVaultCount", rsv_active, 1.0)

    bv_active = deploy_ss and deploy_fs
    add_stage_implied("backupVault:Base", "backupVaultCount", bv_active, 1.0)

    egress_active = deploy_net or hosts > 1 or deploy_fs
    add_stage_implied("network:InterAzEgress", "networkInterAzEgressGb", egress_active, 1.0)

    add_stage_implied("dcr:DropProcessing", "dcrDropProcessingGb", monitoring, 1.0, strict_gate=True)

    feature_gated_sources = {
        "sessionHostCount",
        "filesProvisionedGiB",
        "anfCapacityPoolTiB",
        "anfFlexibleThroughputMiBps",
        "natGatewayCount",
        "publicIpCount",
        "helperVmCount",
        "vpnGatewayCount",
        "recoveryServicesVaultCount",
        "backupVaultCount",
        "managedHsmCount",
        "ddosCount",
        "logAnalyticsMonthlyGb",
        "premiumDiskCount",
        "standardSsdDiskCount",
        "privateEndpointCount",
        "privateEndpointDataProcessedGb",
        "privateDnsZoneCount",
        "privateDnsQueryCount",
        "natGatewayDataProcessedGb",
        "networkInterAzEgressGb",
        "dcrDropProcessingGb",
    }
    for m_def in contract["meterDefinitions"]:
        q_src = str(m_def["quantitySource"])
        m_key = str(m_def["meterKey"])
        if q_src in feature_gated_sources:
            continue
        if q_src == "nvaDataProcessedGb" and default_routing != "nva":
            continue
        if q_src in ua and float(ua[q_src]) > 0 and m_key not in needed:
            needed[m_key] = float(ua[q_src])

    return needed


def _load_price_items(
    prices_path: Path = DEFAULT_RETAIL_PRICES_PATH,
    *,
    catalog_path: Path = DEFAULT_PRICING_CATALOG_PATH,
    lock_path: Path = DEFAULT_PRICING_LOCK_PATH,
) -> list[dict[str, Any]]:
    """Load deploy price items via lockfile-verified canonical catalog when using default path.

    Explicitly passed federalavd-retail-prices/v1 paths (e.g. site/deploy/retail-prices.snapshot.json)
    remain fully supported without requiring a catalog lockfile.
    """
    use_catalog = (
        Path(prices_path) == DEFAULT_RETAIL_PRICES_PATH
        and catalog_path.is_file()
        and lock_path.is_file()
    ) or (Path(prices_path) == catalog_path and lock_path.is_file())
    if use_catalog:
        try:
            catalog = verify_and_load_catalog(catalog_path, lock_path, strict_stale=False)
        except PricingError as exc:
            raise CompileConfigError(f"E_CATALOG_INTEGRITY: {exc}") from exc
        items = catalog.get("deploySnapshotItems")
        if not isinstance(items, list):
            raise CompileConfigError("E_CATALOG_INTEGRITY: catalog missing deploySnapshotItems list.")
        return items

    snapshot = json.loads(Path(prices_path).read_text(encoding="utf-8"))
    if snapshot.get("schema") == "avd-pricing-catalog/v1":
        if not lock_path.is_file():
            raise CompileConfigError(
                f"E_CATALOG_INTEGRITY: missing lockfile {lock_path} for avd-pricing-catalog/v1."
            )
        try:
            catalog = verify_and_load_catalog(prices_path, lock_path, strict_stale=False)
        except PricingError as exc:
            raise CompileConfigError(f"E_CATALOG_INTEGRITY: {exc}") from exc
        items = catalog.get("deploySnapshotItems")
        if not isinstance(items, list):
            raise CompileConfigError("E_CATALOG_INTEGRITY: catalog missing deploySnapshotItems list.")
        return items
    return list(snapshot.get("items", []))


def _compute_unknown_ceilings(
    config: dict[str, Any],
    contract: dict[str, Any],
    prices_path: Path = DEFAULT_RETAIL_PRICES_PATH,
) -> dict[str, float]:
    """Compute deterministic unknownCeilings matching avd-toolkit/deploy/scripts/deploy/ConvertFrom-AvdIntakeToDeployConfig.ps1."""
    items = _load_price_items(prices_path)
    cloud = str(config["cloud"])
    region = str(config["location"])
    lookup = {
        f"{it['cloud']}|{it['region']}|{it['meterKey']}": it
        for it in items
    }
    needed = _resolve_meter_needs_for_config(config, contract)
    meter_by_key = {str(m["meterKey"]): m for m in contract.get("meterDefinitions", [])}
    short_hours = float(contract["cleanupDefaults"]["shortMonthDivisorHours"])

    ceilings: dict[str, float] = {}
    for mk in needed:
        exact_key = f"{cloud}|{region}|{mk}"
        global_key = f"{cloud}|Global|{mk}"
        hit = lookup.get(exact_key)
        if hit is None and cloud == "commercial":
            hit = lookup.get(global_key)
        if hit is not None:
            continue
        if mk in PREFERRED_CEILING_DEFAULTS:
            ceilings[mk] = float(PREFERRED_CEILING_DEFAULTS[mk])
        elif mk in meter_by_key:
            floor = float(meter_by_key[mk]["minFloorUsd"])
            eff_floor = floor * short_hours if mk == "managedHsm:StandardB1" else floor
            ceilings[mk] = round(max(eff_floor * 1.5, 1.0), 2)
        else:
            ceilings[mk] = 200.0
    return ceilings


def _validate_c19_pre_branch(
    c19: dict[str, Any],
    *,
    strict_interrogation: bool,
    acknowledge_cost_guard_tension: bool,
    now_utc: datetime | str | None,
) -> tuple[datetime | None, str, str]:
    """Run strict C19/waiver/L3/placement/storage pre-branch validation before BYO handoff or Azure compile."""
    if not isinstance(c19, dict):
        raise CompileConfigError("C19 intake document must be a JSON object.")
    _scan_security_and_smuggling(c19, "$.c19")

    if strict_interrogation:
        if c19.get("schema") != "avd-intake/v2":
            raise CompileConfigError(
                f"Unsupported C19 intake schema {c19.get('schema')!r}; expected 'avd-intake/v2'."
            )
        for req_key in (
            "estate",
            "answeredOn",
            "residency",
            "preferredRegions",
            "existingHub",
            "identityConstraints",
            "workingHours",
        ):
            if req_key not in c19 or c19[req_key] is None:
                raise CompileConfigError(f"C19 avd-intake/v2 missing required field {req_key!r}.")
        if not isinstance(c19["estate"], str) or not ESTATE_ID_RE.match(c19["estate"]):
            raise CompileConfigError(f"Invalid C19 estate pseudonym {c19['estate']!r}.")
        _parse_strict_iso_date(c19["answeredOn"], "c19.answeredOn")
    elif c19.get("schema") not in ("avd-intake/v1", "avd-intake/v2"):
        raise CompileConfigError(
            f"Unsupported C19 schema {c19.get('schema')!r}; expected 'avd-intake/v1' or 'avd-intake/v2'."
        )

    interrogation_meta = c19.get("interrogation")
    if strict_interrogation:
        if not isinstance(interrogation_meta, dict):
            raise CompileConfigError("C19 avd-intake/v2 missing required interrogation metadata block.")
        for fp_key in ("ruleSetSha256", "designFingerprint"):
            fp_val = interrogation_meta.get(fp_key)
            if not isinstance(fp_val, str) or not SHA256_PREFIXED_RE.match(fp_val):
                raise CompileConfigError(f"C19 interrogation.{fp_key} is missing or malformed.")
        int_status = str(interrogation_meta.get("status") or "")
        if int_status != "aligned":
            raise CompileConfigError(
                f"Refusing to compile C19 intake with interrogation.status={int_status!r} (requires 'aligned')."
            )
        cg_outcome = str(interrogation_meta.get("costGuardOutcome") or "")
        if cg_outcome == "positive":
            pass
        elif cg_outcome in ("unknown", "non-positive", "tension"):
            if not acknowledge_cost_guard_tension:
                raise CompileConfigError(
                    f"Refusing to compile C19 intake with interrogation.costGuardOutcome={cg_outcome!r} without acknowledge_cost_guard_tension."
                )
        else:
            raise CompileConfigError(
                f"Refusing to compile C19 intake with invalid interrogation.costGuardOutcome={cg_outcome!r}."
            )
    elif isinstance(interrogation_meta, dict) and interrogation_meta.get("status") in (
        "blocked",
        "unsupported-environment",
    ):
        raise CompileConfigError(
            f"Refusing to compile blocked/unsupported C19 interrogation status: {interrogation_meta.get('status')!r}."
        )

    now_dt: datetime | None = None
    if now_utc is not None or strict_interrogation:
        now_dt = _parse_utc_timestamp(now_utc, "now_utc") if now_utc is not None else datetime.now(UTC)
        _validate_c19_waivers(c19.get("waivers"), now_dt.date())

    raw_connectivity = c19.get("connectivity")
    if raw_connectivity == "disconnected":
        raise CompileConfigError(
            "connectivity='disconnected' (L3 disconnected Azure Local) is unsupported-environment for AVD."
        )
    if raw_connectivity not in (None, "") and raw_connectivity not in VALID_CONNECTIVITIES:
        raise CompileConfigError(
            f"Invalid connectivity={raw_connectivity!r}; expected 'connected' or 'intermittent'."
        )

    raw_hp = c19.get("hostPlacement")
    if raw_hp is None or raw_hp == "":
        norm_hp = "azure"
    elif raw_hp in VALID_HOST_PLACEMENTS:
        norm_hp = str(raw_hp)
    else:
        raise CompileConfigError(
            f"hostPlacement={raw_hp!r} is invalid (expected 'azure', 'azure-local', 'avd-hybrid', 'mixed', or omitted)."
        )

    raw_pst = c19.get("profileStorageType")
    if raw_pst is None or raw_pst in ("", "azureFiles"):
        norm_pst = "azure-files"
    elif raw_pst in VALID_BYO_STORAGE_TYPES:
        norm_pst = str(raw_pst)
    else:
        raise CompileConfigError(
            f"profileStorageType={raw_pst!r} is unsupported (expected 'azure-files', 'azureFiles', 'anf', or 'local-smb' on BYO)."
        )

    if norm_hp == "azure" and norm_pst == "local-smb":
        raise CompileConfigError(
            "profileStorageType='local-smb' is unsupported with hostPlacement='azure' (expected 'azure-files', 'azureFiles', or 'anf')."
        )

    return now_dt, norm_hp, norm_pst


def validate_byo_deployer_handoff(
    handoff: dict[str, Any],
    schema_path: Path = DEFAULT_BYO_HANDOFF_SCHEMA_PATH,
    contract_path: Path = DEFAULT_DEPLOY_CONTRACT_PATH,
) -> None:
    """Validate emitted byo-deployer-handoff/v1 document against schema and contract allowlists."""
    if not isinstance(handoff, dict):
        raise CompileConfigError("BYO handoff artifact must be a JSON object.")
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    contract = _load_deploy_contract(contract_path)
    _scan_security_and_smuggling(handoff, "$")
    _validate_schema_node(handoff, schema, schema.get("$defs", {}), "$")
    allowed_links = set(contract.get("learnLinks") or [])
    for url in handoff.get("learnLinks") or []:
        if url not in allowed_links:
            raise CompileConfigError(f"E_BYO_UNALLOWED_LEARN_LINK: {url!r}")


def compile_byo_deployer_handoff(
    c19: dict[str, Any],
    *,
    contract_path: Path = DEFAULT_DEPLOY_CONTRACT_PATH,
    handoff_schema_path: Path = DEFAULT_BYO_HANDOFF_SCHEMA_PATH,
    strict_interrogation: bool = False,
    acknowledge_cost_guard_tension: bool = False,
    now_utc: datetime | str | None = None,
) -> dict[str, Any]:
    """Deterministically compile non-Azure C19 intake into a validated byo-deployer-handoff/v1 JSON artifact."""
    _, norm_hp, norm_pst = _validate_c19_pre_branch(
        c19,
        strict_interrogation=strict_interrogation,
        acknowledge_cost_guard_tension=acknowledge_cost_guard_tension,
        now_utc=now_utc,
    )
    if norm_hp not in BYO_HOST_PLACEMENTS:
        raise CompileConfigError(
            f"compile_byo_deployer_handoff requires non-Azure hostPlacement, got {norm_hp!r}."
        )

    if c19.get("schema") != "avd-intake/v2":
        raise CompileConfigError(
            f"BYO handoff requires C19 avd-intake/v2 schema, got {c19.get('schema')!r}."
        )
    estate = c19.get("estate")
    if not isinstance(estate, str) or not ESTATE_ID_RE.match(estate):
        raise CompileConfigError(f"Invalid C19 estate pseudonym {estate!r}.")
    answered_on = c19.get("answeredOn")
    _parse_strict_iso_date(answered_on, "c19.answeredOn")

    interrogation_meta = c19.get("interrogation")
    if not isinstance(interrogation_meta, dict):
        raise CompileConfigError("C19 avd-intake/v2 missing required interrogation metadata block.")
    for fp_key in ("ruleSetSha256", "designFingerprint"):
        fp_val = interrogation_meta.get(fp_key)
        if not isinstance(fp_val, str) or not SHA256_PREFIXED_RE.match(fp_val):
            raise CompileConfigError(f"C19 interrogation.{fp_key} is missing or malformed.")
    int_status = str(interrogation_meta.get("status") or "")
    if int_status != "aligned":
        raise CompileConfigError(
            f"Refusing BYO handoff with interrogation.status={int_status!r} (requires 'aligned')."
        )
    cg_outcome = str(interrogation_meta.get("costGuardOutcome") or "")
    if cg_outcome not in ("positive", "unknown", "non-positive", "tension"):
        raise CompileConfigError(f"Invalid interrogation.costGuardOutcome={cg_outcome!r}.")
    if cg_outcome != "positive" and not acknowledge_cost_guard_tension:
        raise CompileConfigError(
            f"Refusing BYO handoff with interrogation.costGuardOutcome={cg_outcome!r} without acknowledge_cost_guard_tension."
        )

    isolation_class = c19.get("isolationClass")
    if isolation_class == "sovereign-enclave":
        raise CompileConfigError("isolationClass='sovereign-enclave' is unsupported.")
    if c19.get("cloud") == "commercial" and isolation_class == "sovereign-usgov":
        raise CompileConfigError("Cloud/isolation contradiction: cloud='commercial' with isolationClass='sovereign-usgov'.")
    cloud = c19.get("cloud") or ("usgov" if isolation_class == "sovereign-usgov" else "commercial")
    if cloud not in ("commercial", "usgov"):
        raise CompileConfigError(f"Unsupported cloud {cloud!r}; expected 'commercial' or 'usgov'.")

    raw_connectivity = c19.get("connectivity")
    connectivity = "connected" if raw_connectivity in (None, "") else str(raw_connectivity)

    identity_constraints = c19.get("identityConstraints")
    if identity_constraints not in VALID_BYO_IDENTITY_CONSTRAINTS:
        raise CompileConfigError(f"Unsupported identityConstraints {identity_constraints!r}.")

    contract = _load_deploy_contract(contract_path)
    byo_cat = contract.get("byoDeployerHandoff")
    if not isinstance(byo_cat, dict) or not byo_cat:
        raise CompileConfigError("deploy-contract.json missing required byoDeployerHandoff catalog.")
    reason_code, reason_text = BYO_REASON_MAP[norm_hp]

    handoff: dict[str, Any] = {
        "schema": "byo-deployer-handoff/v1",
        "deployerContract": "none",
        "estate": estate,
        "answeredOn": answered_on,
        "hostPlacement": norm_hp,
        "cloud": cloud,
        "connectivity": connectivity,
        "identityConstraints": identity_constraints,
        "profileStorageType": norm_pst,
        "reasonCode": reason_code,
        "reason": reason_text,
        "interrogation": {
            "ruleSetSha256": interrogation_meta["ruleSetSha256"],
            "designFingerprint": interrogation_meta["designFingerprint"],
            "status": "aligned",
            "costGuardOutcome": cg_outcome,
        },
        "learnLinks": list(contract["learnLinks"]),
        **json.loads(json.dumps(byo_cat)),
        "redactionStatus": "public-redacted",
    }
    validate_byo_deployer_handoff(handoff, handoff_schema_path, contract_path)
    return handoff


def compile_deploy_config(
    c19: dict[str, Any],
    *,
    tenant_id: str | None = None,
    target_subscription_id: str | None = None,
    approved_subscriptions: list[str] | None = None,
    lab_run_id: str | None = None,
    identifier: str | None = None,
    vm_prefix: str | None = None,
    deadline_utc: str | None = None,
    is_lab: bool = True,
    philosophy: dict[str, Any] | str | Path | None = None,
    constraints_path: str | Path | None = None,
    contract_path: Path = DEFAULT_DEPLOY_CONTRACT_PATH,
    schema_path: Path = DEFAULT_DEPLOY_SCHEMA_PATH,
    caf_binding_schema_path: Path = DEFAULT_CAF_BINDING_SCHEMA_PATH,
    naming_snapshot_path: Path = DEFAULT_NAMING_SNAPSHOT_PATH,
    retail_prices_path: Path = DEFAULT_RETAIL_PRICES_PATH,
    org_caf_binding: dict[str, Any] | str | Path | None = None,
    caf_binding: dict[str, Any] | str | Path | None = None,
    strict_naming: bool = False,
    strict_interrogation: bool = False,
    acknowledge_cost_guard_tension: bool = False,
    now_utc: datetime | str | None = None,
    identity_solution: str | None = None,
    resolve_estimate_ceilings: bool = False,
    estimated_monthly_ingestion_gb: float | None = None,
    audit_retention_days: int | None = None,
    path_override: str | None = None,
    location_override: str | None = None,
    vm_size: str | None = None,
    deployment_vm_size: str | None = None,
    session_host_count: int | None = None,
    default_routing: str | None = None,
    nva_ip_address: str | None = None,
    existing_vnet_id: str | None = None,
    existing_subnet_id: str | None = None,
    reuse_existing_key_vault: bool = False,
    key_management_disks: str | None = None,
    session_host_vm_applications: list[dict[str, Any]] | None = None,
    warnings_out: list[str] | None = None,
    _allow_test_repo_fixtures: bool = False,
) -> dict[str, Any]:
    """Deterministically compile C19 (+ optional T4 profile + optional C37 bindings) into deploy-config/v2."""
    now_dt, norm_hp, _ = _validate_c19_pre_branch(
        c19,
        strict_interrogation=strict_interrogation,
        acknowledge_cost_guard_tension=acknowledge_cost_guard_tension,
        now_utc=now_utc,
    )
    parity_mode = bool(strict_interrogation or resolve_estimate_ceilings or now_utc is not None)

    if norm_hp in BYO_HOST_PLACEMENTS:
        raise CompileConfigError(
            f"hostPlacement={norm_hp!r} is unsupported by FederalAVD v1 Azure IaaS templates (expected 'azure' or omitted; use BYO handoff)."
        )
    if not lab_run_id:
        raise CompileConfigError("lab_run_id (--lab-run-id) is required for deploy-config/v2.")
    if not deadline_utc:
        raise CompileConfigError("deadline_utc (--deadline-utc) is required for deploy-config/v2.")

    org_doc: dict[str, Any] | None = None
    stamp_doc: dict[str, Any] | None = None
    if org_caf_binding is not None:
        raw_org = (
            _read_confined_json(
                org_caf_binding,
                reject_git_tree=True,
                allow_test_repo_fixtures=_allow_test_repo_fixtures,
            )
            if isinstance(org_caf_binding, (str, Path))
            else org_caf_binding
        )
        org_doc = _validate_c37_doc(raw_org, caf_binding_schema_path, "org")
        if org_doc.get("layer") != "org":
            raise CompileConfigError("E_CAF_LAYER at $.org.layer")

    if caf_binding is not None:
        raw_stamp = (
            _read_confined_json(
                caf_binding,
                reject_git_tree=True,
                allow_test_repo_fixtures=_allow_test_repo_fixtures,
            )
            if isinstance(caf_binding, (str, Path))
            else caf_binding
        )
        stamp_doc = _validate_c37_doc(raw_stamp, caf_binding_schema_path, "stamp")
        if stamp_doc.get("layer") != "stamp":
            raise CompileConfigError("E_CAF_LAYER at $.stamp.layer")

    # Cross-layer C37 identity and allowlist resolution
    org_tenant = org_doc.get("tenantId") if org_doc else None
    stamp_tenant = stamp_doc.get("tenantId") if stamp_doc else None
    if org_tenant and stamp_tenant and org_tenant.lower() != stamp_tenant.lower():
        raise CompileConfigError("E_CAF_TENANT_CONFLICT at $.stamp.tenantId")
    c37_tenant = stamp_tenant or org_tenant
    if tenant_id is not None and c37_tenant is not None and tenant_id.lower() != c37_tenant.lower():
        raise CompileConfigError("E_CLI_C37_CONFLICT at $.tenantId")
    resolved_tenant_id = tenant_id or c37_tenant
    if not resolved_tenant_id:
        raise CompileConfigError("tenantId is required (CLI or C37).")

    org_approved = org_doc.get("approvedSubscriptions") if org_doc else None
    stamp_approved = stamp_doc.get("approvedSubscriptions") if stamp_doc else None
    if org_approved and stamp_approved:
        if not {s.lower() for s in stamp_approved}.issubset({s.lower() for s in org_approved}):
            raise CompileConfigError("E_CAF_SUB_ALLOWLIST at $.stamp.approvedSubscriptions")
        c37_approved = list(stamp_approved)
    else:
        c37_approved = list(stamp_approved) if stamp_approved else (list(org_approved) if org_approved else None)

    if (
        approved_subscriptions is not None
        and len(approved_subscriptions) > 0
        and c37_approved is not None
        and {s.lower() for s in approved_subscriptions} != {s.lower() for s in c37_approved}
    ):
        raise CompileConfigError("E_CLI_C37_CONFLICT at $.approvedSubscriptions")
    resolved_approved_raw = (
        approved_subscriptions if (approved_subscriptions is not None and len(approved_subscriptions) > 0) else c37_approved
    )
    if not resolved_approved_raw:
        raise CompileConfigError("approvedSubscriptions must contain at least one subscription GUID.")

    c37_target_sub = (stamp_doc or {}).get("targetSubscriptionId") or (org_doc or {}).get("targetSubscriptionId")
    if (
        target_subscription_id is not None
        and c37_target_sub is not None
        and target_subscription_id.lower() != c37_target_sub.lower()
    ):
        raise CompileConfigError("E_CLI_C37_CONFLICT at $.targetSubscriptionId")
    resolved_target_sub = target_subscription_id or c37_target_sub
    if not resolved_target_sub:
        raise CompileConfigError("targetSubscriptionId is required (CLI or C37).")

    c37_identifier = (stamp_doc or {}).get("identifier") or (org_doc or {}).get("identifier")
    if identifier is not None and c37_identifier is not None and identifier != c37_identifier:
        raise CompileConfigError("E_CLI_C37_CONFLICT at $.identifier")
    resolved_identifier = identifier or c37_identifier
    if not resolved_identifier:
        raise CompileConfigError("identifier is required (CLI or C37).")

    c37_vm_prefix = (stamp_doc or {}).get("virtualMachineNamePrefix") or (org_doc or {}).get("virtualMachineNamePrefix")
    if vm_prefix is not None and c37_vm_prefix is not None and vm_prefix != c37_vm_prefix:
        raise CompileConfigError("E_CLI_C37_CONFLICT at $.virtualMachineNamePrefix")
    resolved_vm_prefix = vm_prefix or c37_vm_prefix
    if not resolved_vm_prefix:
        raise CompileConfigError("virtualMachineNamePrefix is required (CLI or C37).")

    constraints_data = load_constraints(constraints_path or DEFAULT_CONSTRAINTS_PATH)
    t4_result: dict[str, Any] | None = None
    t4_mapped: dict[str, Any] = {}
    if philosophy is not None:
        if isinstance(philosophy, dict):
            _scan_security_and_smuggling(philosophy, "$.philosophy")
        t4_result = load_philosophy_profile(philosophy, constraints_data)
        t4_mapped = dict(t4_result["mappedPriors"])
        if t4_result["coherenceStatus"] != "SAT":
            raise CompileConfigError(
                f"T4 philosophy profile {t4_result['profileId']!r} failed coherence gate: MUS={t4_result['mus']}"
            )

    isolation_class = c19.get("isolationClass") or t4_mapped.get("isolationClass")
    if isolation_class == "sovereign-enclave":
        raise CompileConfigError("isolationClass='sovereign-enclave' is unsupported.")
    if c19.get("cloud") == "commercial" and isolation_class == "sovereign-usgov":
        raise CompileConfigError("Cloud/isolation contradiction: cloud='commercial' with isolationClass='sovereign-usgov'.")

    cloud = c19.get("cloud") or ("usgov" if isolation_class == "sovereign-usgov" else "commercial")
    if cloud not in ("commercial", "usgov"):
        raise CompileConfigError(f"Unsupported cloud {cloud!r}; expected 'commercial' or 'usgov'.")

    contract = _load_deploy_contract(contract_path)
    patterns = contract["patterns"]
    path_matrix = contract["pathMatrix"]

    residency = c19.get("residency") or {}
    residency_required = bool(residency.get("required"))
    residency_regions = list(residency.get("regions") or [])
    if residency_required and not residency_regions:
        raise CompileConfigError("residency.required=true requires non-empty residency.regions.")

    preferred_regions = list(c19.get("preferredRegions") or [])
    if location_override is not None:
        location = location_override
        if residency_required and location not in residency_regions:
            raise CompileConfigError(
                f"Explicit location {location!r} is outside required residency.regions {residency_regions}."
            )
    elif residency_required:
        location = residency_regions[0]
    elif preferred_regions:
        location = preferred_regions[0]
    else:
        location = "usgovvirginia" if cloud == "usgov" else "centralus"

    _check_pattern(location, patterns["region"], "location")
    if cloud == "usgov" and not location.startswith("usgov"):
        raise CompileConfigError(f"Cloud/location contradiction: cloud='usgov' requires usgov* region, got {location!r}.")
    if cloud == "commercial" and location.startswith("usgov"):
        raise CompileConfigError(
            f"Cloud/location contradiction: cloud='commercial' cannot target usgov region {location!r}."
        )

    # C37 subscriptionGovernance & caf-residency-allowed-locations
    merged_gov: dict[str, Any] = {}
    if org_doc and isinstance(org_doc.get("subscriptionGovernance"), dict):
        merged_gov.update(org_doc["subscriptionGovernance"])
    if stamp_doc and isinstance(stamp_doc.get("subscriptionGovernance"), dict):
        merged_gov.update(stamp_doc["subscriptionGovernance"])

    allowed_locations = merged_gov.get("allowedLocations")
    if residency_required:
        if c19.get("platformGovernance") == "avd-self-contained" and not allowed_locations:
            raise CompileConfigError("E_CAF_RESIDENCY_ALLOWED_LOCATIONS at $.subscriptionGovernance.allowedLocations")
        if allowed_locations:
            if location not in allowed_locations:
                raise CompileConfigError("E_CAF_RESIDENCY_LOCATION_EXCLUDED at $.subscriptionGovernance.allowedLocations")
            if any(loc not in residency_regions for loc in allowed_locations):
                raise CompileConfigError("E_CAF_RESIDENCY_OUTSIDE_REGION at $.subscriptionGovernance.allowedLocations")
    elif allowed_locations and location not in allowed_locations:
        raise CompileConfigError("E_CAF_ALLOWED_LOCATIONS_EXCLUDED at $.subscriptionGovernance.allowedLocations")

    # Pre-compile T6 constraints.yaml feasibility gate
    hard_rules = _hard_rules(constraints_data)
    solver_facts = _map_c19_to_solver_facts(c19, t4_mapped, cloud, constraints_data["domains"])
    sat_status, _ = exists_completion(hard_rules, constraints_data["domains"], solver_facts)
    if sat_status != "SAT":
        mus = (
            quick_xplain(hard_rules, constraints_data["domains"], {}, sorted(solver_facts.items()))
            if sat_status == "UNSAT"
            else []
        )
        raise CompileConfigError(
            f"Pre-compile T6 feasibility gate failed ({sat_status}): MUS={mus}"
        )

    # Path & identitySolution resolution
    identity_constraints = c19.get("identityConstraints", "undecided")
    existing_hub = c19.get("existingHub", "none")
    infra_posture = c19.get("infraPosture") or t4_mapped.get("infraPosture")
    host_lifecycle = (t4_result or {}).get("stances", {}).get("hostLifecycle")
    compliance_profile = c19.get("complianceProfile") or "standard"
    use_hsm_by_posture = (
        compliance_profile == "itar-cui"
        or isolation_class in ("regulated-itar-cui", "cleanroom")
    )

    if identity_solution is not None and identity_solution not in VALID_IDENTITY_SOLUTIONS:
        raise CompileConfigError(f"Invalid identitySolution {identity_solution!r}.")

    if identity_constraints == "entra-ds":
        if identity_solution is not None and identity_solution != "EntraDomainServices":
            raise CompileConfigError(
                f"Incompatible identitySolution {identity_solution!r} for identityConstraints='entra-ds' (requires EntraDomainServices)."
            )
        resolved_identity = "EntraDomainServices"
    elif identity_constraints == "entra-only":
        if identity_solution is not None:
            if identity_solution not in ("EntraId", "EntraKerberos-CloudOnly"):
                raise CompileConfigError(
                    f"Incompatible identitySolution {identity_solution!r} for identityConstraints='entra-only'."
                )
            resolved_identity = identity_solution
        elif strict_interrogation:
            raise CompileConfigError(
                "Ambiguous identityConstraints='entra-only' requires explicit identitySolution ('EntraId' or 'EntraKerberos-CloudOnly')."
            )
        else:
            profile_solution_tmp = c19.get("profileSolution", "fslogix")
            legacy_auth_tmp = c19.get("legacyAuthRequired", t4_mapped.get("legacyAuthRequired", "none"))
            if cloud == "usgov" and profile_solution_tmp == "fslogix":
                raise CompileConfigError(
                    "Refusing implicit EntraKerberos-CloudOnly fallback for cloud='usgov' with identityConstraints='entra-only' and profileSolution='fslogix' (usgov-aadkerb-ineligible); specify an eligible identity/profile configuration explicitly."
                )
            if (
                profile_solution_tmp == "fslogix"
                or legacy_auth_tmp == "entra-kerberos-only"
                or path_override == "poc"
                or (
                    path_override is None
                    and is_lab
                    and existing_hub == "none"
                    and infra_posture in (None, "near-zero")
                    and not use_hsm_by_posture
                )
            ):
                resolved_identity = "EntraKerberos-CloudOnly"
            else:
                resolved_identity = "EntraId"
    elif identity_constraints == "hybrid-ad":
        if identity_solution is not None:
            if identity_solution not in ("ActiveDirectoryDomainServices", "EntraKerberos-Hybrid"):
                raise CompileConfigError(
                    f"Incompatible identitySolution {identity_solution!r} for identityConstraints='hybrid-ad'."
                )
            resolved_identity = identity_solution
        elif strict_interrogation:
            raise CompileConfigError(
                "Ambiguous identityConstraints='hybrid-ad' requires explicit identitySolution ('ActiveDirectoryDomainServices' or 'EntraKerberos-Hybrid')."
            )
        else:
            profile_solution_tmp = c19.get("profileSolution", "fslogix")
            legacy_auth_tmp = c19.get("legacyAuthRequired", t4_mapped.get("legacyAuthRequired", "none"))
            if profile_solution_tmp == "fslogix" and legacy_auth_tmp != "ad-ds-ntlm-ldap":
                resolved_identity = "EntraKerberos-Hybrid"
            else:
                resolved_identity = "ActiveDirectoryDomainServices"
    elif identity_constraints == "undecided":
        if identity_solution is not None:
            resolved_identity = identity_solution
        elif not strict_interrogation and (
            path_override == "poc"
            or (
                path_override is None
                and is_lab
                and existing_hub == "none"
                and infra_posture in (None, "near-zero")
                and not use_hsm_by_posture
            )
        ):
            resolved_identity = "EntraKerberos-CloudOnly"
        else:
            raise CompileConfigError(
                "undecided identityConstraints cannot compile to deploy-config/v1 without explicit identitySolution."
            )
    else:
        raise CompileConfigError(f"Unsupported identityConstraints {identity_constraints!r}.")

    if path_override is not None:
        if path_override not in ("poc", "standard", "automated"):
            raise CompileConfigError(f"Invalid path override {path_override!r}.")
        path = path_override
    elif (
        is_lab
        and existing_hub == "none"
        and infra_posture in (None, "near-zero")
        and resolved_identity == "EntraKerberos-CloudOnly"
        and not use_hsm_by_posture
    ):
        path = "poc"
    elif (
        cloud == "commercial"
        and identity_constraints != "undecided"
        and infra_posture == "enterprise"
        and host_lifecycle == "ephemeral-cattle"
    ):
        path = "automated"
    else:
        path = "standard"

    if path == "poc" and resolved_identity != "EntraKerberos-CloudOnly":
        if path_override == "poc":
            raise CompileConfigError(
                f"Explicit path='poc' requires EntraKerberos-CloudOnly, incompatible with identitySolution={resolved_identity!r}."
            )
        path = "standard"

    profile_solution = c19.get("profileSolution", "fslogix")

    if path == "automated":
        if cloud != "commercial":
            raise CompileConfigError("path='automated' is supported only on cloud='commercial'.")
        if resolved_identity == "EntraId":
            raise CompileConfigError("path='automated' forbids identitySolution='EntraId'.")

    # Validate caller deployment bindings against deploy-contract patterns
    _check_pattern(resolved_tenant_id, patterns["guid"], "tenantId")
    _check_pattern(resolved_target_sub, patterns["guid"], "targetSubscriptionId")
    if parity_mode:
        resolved_tenant_id = resolved_tenant_id.lower()
        resolved_target_sub = resolved_target_sub.lower()
    deduped_approved: list[str] = []
    seen_subs: set[str] = set()
    for idx, sub in enumerate(resolved_approved_raw):
        _check_pattern(sub, patterns["guid"], f"approvedSubscriptions[{idx}]")
        lowered = sub.lower()
        if lowered not in seen_subs:
            seen_subs.add(lowered)
            deduped_approved.append(lowered if parity_mode else sub)
    if resolved_target_sub.lower() not in seen_subs:
        raise CompileConfigError("targetSubscriptionId must be listed in approvedSubscriptions.")

    # C37 cross-subscription refs and read-only separation
    ro_subs: list[str] = []
    seen_ro: set[str] = set()
    monitoring_sub_id: str | None = None
    private_dns_sub_id: str | None = None

    for ref_key in ("monitoringSubscription", "privateDnsZonesSubscription", "connectivitySubscription"):
        ref_obj = (stamp_doc or {}).get(ref_key) or (org_doc or {}).get(ref_key)
        if ref_obj:
            sub_id = str(ref_obj["subscriptionId"])
            _check_pattern(sub_id, patterns["guid"], f"{ref_key}.subscriptionId")
            sub_low = sub_id.lower()
            norm_sub = sub_low if parity_mode else sub_id
            is_ro = bool(ref_obj.get("readOnlyPlatformSubscription", False))
            if is_ro:
                if sub_low in seen_subs:
                    raise CompileConfigError(f"E_SUB_DISJOINTNESS at $.c37.{ref_key}")
                if sub_low not in seen_ro:
                    seen_ro.add(sub_low)
                    ro_subs.append(norm_sub)
            else:
                if sub_low not in seen_subs:
                    raise CompileConfigError(f"E_UNAPPROVED_SUB at $.c37.{ref_key}")
                if sub_low in seen_ro:
                    raise CompileConfigError(f"E_SUB_DISJOINTNESS at $.c37.{ref_key}")
            if ref_key == "monitoringSubscription":
                monitoring_sub_id = norm_sub
            elif ref_key == "privateDnsZonesSubscription":
                private_dns_sub_id = norm_sub

    if seen_subs & seen_ro:
        raise CompileConfigError("E_SUB_DISJOINTNESS at $.readOnlyPlatformSubscriptions")
    authorized_arm_subs = seen_subs | seen_ro

    _check_pattern(lab_run_id, patterns["labRunId"], "labRunId")
    _check_pattern(resolved_identifier, patterns["prefix"], "identifier")
    _check_pattern(resolved_vm_prefix, patterns["prefix"], "virtualMachineNamePrefix")
    max_vm_prefix_len = 10 if path == "automated" else 14
    if len(resolved_vm_prefix) > max_vm_prefix_len:
        raise CompileConfigError(
            f"virtualMachineNamePrefix length ({len(resolved_vm_prefix)}) exceeds maximum {max_vm_prefix_len} for path={path!r}."
        )
    _check_pattern(deadline_utc, patterns["isoUtcTimestamp"], "teardownDeadlineUtc")
    if now_dt is not None:
        deadline_dt = _parse_utc_timestamp(deadline_utc, "teardownDeadlineUtc")
        if deadline_dt <= now_dt:
            raise CompileConfigError(
                f"Invalid teardownDeadlineUtc {deadline_utc!r}: must be strictly in the future relative to now_utc."
            )
        horizon_days = max(1, math.ceil((deadline_dt - now_dt).total_seconds() / 86400.0))
        if horizon_days > 365:
            raise CompileConfigError(
                f"Computed horizonDays ({horizon_days}) exceeds deploy-config/v1 maximum (365 days)."
            )
    else:
        horizon_days = 1 if is_lab else 31

    if vm_size:
        resolved_vm_size = vm_size
    elif parity_mode:
        resolved_vm_size = "Standard_D2as_v6" if (path == "poc" and location == "centralus") else "Standard_D4ads_v5"
    else:
        resolved_vm_size = "Standard_D2as_v6" if path == "poc" else "Standard_D4ads_v5"
    _check_pattern(resolved_vm_size, patterns["vmSize"], "virtualMachineSize")

    # Platform references from C37 + CLI conflict checks
    merged_plat_refs: dict[str, str] = {}
    if org_doc and isinstance(org_doc.get("platformReferences"), dict):
        merged_plat_refs.update(org_doc["platformReferences"])
    if stamp_doc and isinstance(stamp_doc.get("platformReferences"), dict):
        merged_plat_refs.update(stamp_doc["platformReferences"])

    c37_vnet_id = merged_plat_refs.get("existingVnetResourceId")
    c37_subnet_id = merged_plat_refs.get("existingSubnetResourceId")
    c37_hub_vnet_id = merged_plat_refs.get("hubVnetResourceId")
    c37_la_id = merged_plat_refs.get("existingLogAnalyticsWorkspaceResourceId")
    c37_kv_id = merged_plat_refs.get("existingKeyVaultResourceId")
    budget_ag_id = merged_gov.get("budgetActionGroupId")

    if c37_vnet_id is not None:
        _validate_arm_id_and_sub(
            c37_vnet_id, patterns["armResourceId"], "$.platformReferences.existingVnetResourceId",
            "Microsoft.Network", ("virtualNetworks",), authorized_arm_subs,
        )
    if c37_subnet_id is not None:
        _validate_arm_id_and_sub(
            c37_subnet_id, patterns["armResourceId"], "$.platformReferences.existingSubnetResourceId",
            "Microsoft.Network", ("virtualNetworks", "subnets"), authorized_arm_subs,
        )
    if c37_hub_vnet_id is not None:
        _validate_arm_id_and_sub(
            c37_hub_vnet_id, patterns["armResourceId"], "$.platformReferences.hubVnetResourceId",
            "Microsoft.Network", ("virtualNetworks",), authorized_arm_subs,
        )
    if c37_la_id is not None:
        _validate_arm_id_and_sub(
            c37_la_id, patterns["armResourceId"], "$.platformReferences.existingLogAnalyticsWorkspaceResourceId",
            "Microsoft.OperationalInsights", ("workspaces",), authorized_arm_subs,
        )
    if c37_kv_id is not None:
        _validate_arm_id_and_sub(
            c37_kv_id, patterns["armResourceId"], "$.platformReferences.existingKeyVaultResourceId",
            "Microsoft.KeyVault", ("vaults",), authorized_arm_subs,
        )
    if budget_ag_id is not None:
        _validate_arm_id_and_sub(
            budget_ag_id, patterns["armResourceId"], "$.subscriptionGovernance.budgetActionGroupId",
            "Microsoft.Insights", ("actionGroups",), authorized_arm_subs,
        )

    if existing_vnet_id is not None and c37_vnet_id is not None and existing_vnet_id.lower() != c37_vnet_id.lower():
        raise CompileConfigError("E_CLI_C37_CONFLICT at $.existingVnetResourceId")
    if existing_subnet_id is not None and c37_subnet_id is not None and existing_subnet_id.lower() != c37_subnet_id.lower():
        raise CompileConfigError("E_CLI_C37_CONFLICT at $.existingSubnetResourceId")

    resolved_vnet_id = existing_vnet_id or c37_vnet_id
    resolved_subnet_id = existing_subnet_id or c37_subnet_id

    # Networking parity with deploy-core.js
    if path == "poc" or existing_hub in ("azure-hub", "vwan", "other") or resolved_subnet_id is not None:
        deploy_networking = False
    else:
        deploy_networking = True

    if path in ("standard", "automated") and not deploy_networking and not resolved_subnet_id:
        raise CompileConfigError(
            "standard/automated path with deployNetworking=false requires existingSubnetResourceId."
        )
    if resolved_subnet_id is not None:
        _check_arm_resource_id(resolved_subnet_id, patterns["armResourceId"], "existingSubnetResourceId")
    if resolved_vnet_id is not None:
        _check_arm_resource_id(resolved_vnet_id, patterns["armResourceId"], "existingVnetResourceId")

    resolved_routing: str | None = None
    if deploy_networking:
        resolved_routing = default_routing or "nat"
        if resolved_routing not in ("default", "nva", "nat"):
            raise CompileConfigError(f"Unsupported defaultRouting {resolved_routing!r}.")
        if resolved_routing == "nva":
            if not nva_ip_address:
                raise CompileConfigError("defaultRouting='nva' requires nvaIpAddress.")
            _check_pattern(nva_ip_address, patterns["ipv4"], "nvaIpAddress")

    # Shared services, Key Vault, FSLogix, Monitoring, HSM
    deploy_shared_services = path != "poc"
    kv_purge_protection = not (is_lab and not reuse_existing_key_vault)

    mat = path_matrix[path]
    if profile_solution == "fslogix":
        deploy_fslogix = True
    elif profile_solution == "local-only":
        deploy_fslogix = False
    else:
        deploy_fslogix = bool(mat["defaultDeployFSLogixStorage"])

    storage_backend = "anf" if c19.get("profileStorageType") == "anf" else "azureFiles"
    enable_monitoring = True if (path == "standard" or infra_posture == "enterprise") else bool(mat["defaultEnableMonitoring"])

    if key_management_disks is not None:
        if key_management_disks not in ("PlatformManaged", "CustomerManaged", "CustomerManagedHSM"):
            raise CompileConfigError(f"Unsupported keyManagementDisks {key_management_disks!r}.")
        if path == "automated" and key_management_disks == "PlatformManaged":
            raise CompileConfigError(
                "Unsupported keyManagementDisks 'PlatformManaged' for path 'automated': "
                "pinned Azure/FederalAVD automatedHostPool.bicep omits pure PlatformManaged "
                "(use CustomerManaged or CustomerManagedHSM)."
            )
        if path == "poc" and key_management_disks == "CustomerManaged":
            raise CompileConfigError(
                "Unsupported keyManagementDisks 'CustomerManaged' for path 'poc' "
                "(hostpoolPoc.json has no keyManagementDisks parameter)."
            )
        key_mgmt_disks = key_management_disks
    elif path == "automated":
        key_mgmt_disks = "CustomerManaged" if (is_lab and not use_hsm_by_posture) else "CustomerManagedHSM"
    else:
        key_mgmt_disks = "CustomerManagedHSM" if use_hsm_by_posture else "PlatformManaged"

    fslogix_key_mgmt = (
        "CustomerManagedHSM"
        if (use_hsm_by_posture or (path == "automated" and not is_lab))
        else "PlatformManaged"
    )
    hsm_active = (key_mgmt_disks == "CustomerManagedHSM") or (deploy_fslogix and fslogix_key_mgmt == "CustomerManagedHSM")
    limits = contract["safeLimits"]
    kv_retention_days = (
        int(limits["hsmPurgeProtectedDefaultRetentionDays"])
        if kv_purge_protection
        else int(limits["hsmMinRetentionDays"])
    )
    if parity_mode:
        hsm_retention_days = (
            int(limits["hsmMinRetentionDays"])
            if (is_lab and not reuse_existing_key_vault and not (path == "automated" and hsm_active))
            else int(limits["hsmPurgeProtectedDefaultRetentionDays"])
        )
    else:
        hsm_retention_days = 90 if (not is_lab or (path == "automated" and hsm_active)) else 7

    norm_dep_vm_size: str | None = None
    if deployment_vm_size is not None and str(deployment_vm_size).strip() != "":
        norm_dep_vm_size = str(deployment_vm_size).strip()
        if not re.fullmatch(r"Standard_[A-Za-z0-9_]{2,40}", norm_dep_vm_size):
            raise CompileConfigError(f"Invalid deploymentVirtualMachineSize '{norm_dep_vm_size}'.")
        if path == "poc":
            raise CompileConfigError("deploymentVirtualMachineSize is not supported for path 'poc'.")

    norm_vm_apps: list[dict[str, Any]] = []
    if session_host_vm_applications is not None:
        norm_vm_apps = _validate_session_host_vm_applications(
            session_host_vm_applications,
            path,
            deduped_approved,
            ro_subs,
        )

    sample_band = str(c19.get("sampleBand") or "")
    derived_hosts = {"10-25": 2, "26-100": 4, "100+": 8}.get(sample_band, 1)
    derived_files_gib = {"10-25": 250.0, "26-100": 500.0, "100+": 1000.0}.get(sample_band, 100.0)

    # C37 naming merge & validation
    merged_naming: dict[str, Any] | None = None
    if (org_doc and "naming" in org_doc) or (stamp_doc and "naming" in stamp_doc):
        org_naming = (org_doc or {}).get("naming") or {}
        stamp_naming = (stamp_doc or {}).get("naming") or {}
        merged_naming = dict(org_naming)
        for k, v in stamp_naming.items():
            if k == "resourceTypeCodes":
                continue
            merged_naming[k] = list(v) if isinstance(v, list) else v
        merged_codes: dict[str, str] = {}
        if isinstance(org_naming.get("resourceTypeCodes"), dict):
            merged_codes.update(org_naming["resourceTypeCodes"])
        if isinstance(stamp_naming.get("resourceTypeCodes"), dict):
            merged_codes.update(stamp_naming["resourceTypeCodes"])
        if merged_codes:
            merged_naming["resourceTypeCodes"] = merged_codes

        eff_components = merged_naming.get("components") or ["resourceType", "workload", "purpose", "location"]
        if "purpose" not in eff_components:
            raise CompileConfigError("E_CAF_NAMING_PURPOSE at $.namingConvention.components")
        for req_tok in ("environment", "customToken1", "customToken2"):
            if req_tok in eff_components and not merged_naming.get(req_tok):
                raise CompileConfigError(f"E_CAF_UNSET_TOKEN at $.namingConvention.{req_tok}")
        if merged_naming.get("fslogixOfficeStoragePrefix") and (not deploy_fslogix or storage_backend == "anf"):
            raise CompileConfigError("E_CAF_INACTIVE_FEATURE at $.namingConvention.fslogixOfficeStoragePrefix")
        if merged_naming.get("imageManagementStoragePrefix"):
            raise CompileConfigError("E_CAF_INACTIVE_FEATURE at $.namingConvention.imageManagementStoragePrefix")

    # C37 tagging merge & rules
    merged_req_tags, merged_tags = _merge_c37_tagging(org_doc, stamp_doc, is_lab)

    # C37 resourceGroups parity & lab bans
    c19_rg_strategy = c19.get("resourceGroupStrategy")
    org_rg = (org_doc or {}).get("resourceGroups") or {}
    stamp_rg = (stamp_doc or {}).get("resourceGroups") or {}
    org_rg_strategy = org_rg.get("strategy")
    stamp_rg_strategy = stamp_rg.get("strategy")
    eff_c37_strategy = stamp_rg_strategy if (stamp_rg_strategy and stamp_rg_strategy != "undecided") else org_rg_strategy
    if (
        c19_rg_strategy
        and c19_rg_strategy != "undecided"
        and eff_c37_strategy
        and eff_c37_strategy != "undecided"
        and c19_rg_strategy != eff_c37_strategy
    ):
        raise CompileConfigError("E_RG_STRATEGY_CONFLICT at $.resourceGroupStrategy")
    final_rg_strategy = (
        c19_rg_strategy
        if (c19_rg_strategy and c19_rg_strategy != "undecided")
        else eff_c37_strategy
    )

    merged_rg_overrides: dict[str, str] = {}
    if isinstance(org_rg.get("overrides"), dict):
        merged_rg_overrides.update(org_rg["overrides"])
    if isinstance(stamp_rg.get("overrides"), dict):
        merged_rg_overrides.update(stamp_rg["overrides"])

    if is_lab and (
        final_rg_strategy == "existing-precreated"
        or bool(merged_rg_overrides.get("consolidatedResourceGroupName"))
    ):
        raise CompileConfigError("E_CAF_PRECREATED_RG_LAB_BAN at $.resourceGroupOverrides")

    if (not is_lab) and final_rg_strategy == "existing-precreated" and not merged_rg_overrides:
        raise CompileConfigError("E_CAF_PRECREATED_RG_REQUIRED at $.resourceGroupOverrides")

    # caf-audit-retention-gate & metering
    resolved_retention = audit_retention_days if audit_retention_days is not None else c19.get("auditRetentionDays")
    if resolved_retention is not None:
        if isinstance(resolved_retention, bool) or not isinstance(resolved_retention, int) or resolved_retention < 0 or resolved_retention > 4383:
            raise CompileConfigError("E_AUDIT_RETENTION_RANGE at $.auditRetentionDays")
        if is_lab and resolved_retention > 31:
            raise CompileConfigError("E_CAF_AUDIT_RETENTION_LAB_GATE at $.auditRetentionDays")

    resolved_ingestion_gb: float | None = None
    if estimated_monthly_ingestion_gb is not None:
        if (
            isinstance(estimated_monthly_ingestion_gb, bool)
            or not isinstance(estimated_monthly_ingestion_gb, (int, float))
            or not math.isfinite(float(estimated_monthly_ingestion_gb))
            or float(estimated_monthly_ingestion_gb) <= 0
            or float(estimated_monthly_ingestion_gb) > 100000
        ):
            raise CompileConfigError("E_ESTIMATED_INGESTION_RANGE at $.estimatedMonthlyIngestionGb")
        resolved_ingestion_gb = float(estimated_monthly_ingestion_gb)

    extended_retention_gb_months: float | None = None
    if (not is_lab) and resolved_retention is not None and resolved_retention > 31:
        if resolved_ingestion_gb is None or resolved_ingestion_gb <= 0:
            raise CompileConfigError("E_CAF_AUDIT_RETENTION_INGESTION_REQUIRED at $.estimatedMonthlyIngestionGb")
        interactive_extra_days = max(0, min(resolved_retention, 730) - 31)
        archive_days = max(0, resolved_retention - 730)
        extended_retention_gb_months = round(
            resolved_ingestion_gb * ((interactive_extra_days + archive_days) / 30.4375),
            4,
        )

    config: dict[str, Any] = {
        "schema": "deploy-config/v2",
        "federalAvdRef": contract["pinnedSha40"],
        "labRunId": lab_run_id,
        "path": path,
        "cloud": cloud,
        "location": location,
        "tenantId": resolved_tenant_id,
        "approvedSubscriptions": deduped_approved,
        "targetSubscriptionId": resolved_target_sub,
        "identifier": resolved_identifier,
        "virtualMachineNamePrefix": resolved_vm_prefix,
        "identitySolution": resolved_identity,
        "isLab": is_lab,
        "teardownDeadlineUtc": deadline_utc,
        "horizonDays": horizon_days,
        "virtualMachineSize": resolved_vm_size,
        "deployNetworking": deploy_networking,
        "deploySharedServices": deploy_shared_services,
        "reuseExistingKeyVault": bool(reuse_existing_key_vault),
        "keyVaultEnablePurgeProtection": kv_purge_protection,
        "deployFSLogixStorage": deploy_fslogix,
        "enableMonitoring": enable_monitoring,
        "keyManagementDisks": key_mgmt_disks,
    }

    if session_host_count is not None:
        if isinstance(session_host_count, bool) or session_host_count < 1 or session_host_count > 500:
            raise CompileConfigError(f"sessionHostCount ({session_host_count}) must be between 1 and 500.")
        config["sessionHostCount"] = int(session_host_count)
    elif parity_mode:
        config["sessionHostCount"] = derived_hosts

    if parity_mode:
        config["keyVaultRetentionInDays"] = kv_retention_days
        config["enableVmAutoShutdown"] = True
        config["externalAttachEligible"] = bool(is_lab)
    elif not is_lab:
        config["externalAttachEligible"] = False

    if deploy_networking and resolved_routing is not None:
        config["defaultRouting"] = resolved_routing
        if resolved_routing == "nva" and nva_ip_address:
            config["nvaIpAddress"] = nva_ip_address
    if resolved_vnet_id is not None:
        config["existingVnetResourceId"] = resolved_vnet_id
    if resolved_subnet_id is not None:
        config["existingSubnetResourceId"] = resolved_subnet_id
    if c37_hub_vnet_id is not None:
        config["hubVnetResourceId"] = c37_hub_vnet_id
    if c37_la_id is not None:
        config["existingLogAnalyticsWorkspaceResourceId"] = c37_la_id
    if deploy_fslogix:
        config["storageBackend"] = storage_backend
        config["fslogixKeyManagementStorage"] = fslogix_key_mgmt
    if hsm_active:
        config["hsmRetentionDays"] = hsm_retention_days
    if path == "automated":
        config["failedSessionHostCleanupPolicy"] = "KeepOne"
    if parity_mode and enable_monitoring:
        config["logAnalyticsDailyQuotaGb"] = (
            max(0.5, float(limits["defaultDailyQuotaGb"]))
            if (path == "automated" and is_lab)
            else float(limits["defaultDailyQuotaGb"])
        )
        config["logAnalyticsOverrunUsd"] = float(limits["defaultLogAnalyticsOverrunUsd"])
    if norm_vm_apps:
        config["sessionHostVmApplications"] = norm_vm_apps
    if norm_dep_vm_size is not None:
        config["deploymentVirtualMachineSize"] = norm_dep_vm_size
    if merged_naming is not None:
        config["namingConvention"] = merged_naming
    if merged_tags is not None:
        config["tags"] = merged_tags
    if merged_req_tags is not None:
        config["requiredTagKeys"] = merged_req_tags
    if merged_rg_overrides:
        config["resourceGroupOverrides"] = merged_rg_overrides
    if monitoring_sub_id is not None:
        config["monitoringSubscriptionId"] = monitoring_sub_id
    if private_dns_sub_id is not None:
        config["privateDnsZonesSubscriptionId"] = private_dns_sub_id
    if ro_subs:
        config["readOnlyPlatformSubscriptions"] = ro_subs
    if resolved_retention is not None:
        config["auditRetentionDays"] = resolved_retention
    if resolved_ingestion_gb is not None:
        config["estimatedMonthlyIngestionGb"] = resolved_ingestion_gb

    usage_assumptions: dict[str, float] = {}
    if parity_mode:
        if deploy_fslogix:
            if storage_backend == "anf":
                usage_assumptions["anfCapacityPoolTiB"] = float(limits["anfPoolSizeTiBDefault"])
            else:
                usage_assumptions["filesProvisionedGiB"] = float(derived_files_gib)
        if deploy_networking and resolved_routing == "nat":
            usage_assumptions["natGatewayDataProcessedGb"] = 1.0
        elif deploy_networking and resolved_routing == "nva":
            usage_assumptions["nvaDataProcessedGb"] = 1.0
        if enable_monitoring:
            usage_assumptions["dcrDropProcessingGb"] = 1.0
    if extended_retention_gb_months is not None:
        usage_assumptions["logAnalyticsExtendedRetentionGb"] = extended_retention_gb_months
    if usage_assumptions:
        config["usageAssumptions"] = usage_assumptions

    if parity_mode:
        unknown_ceilings = _compute_unknown_ceilings(config, contract, retail_prices_path)
        if unknown_ceilings:
            config["unknownCeilings"] = unknown_ceilings

    validate_deploy_config(config, schema_path)

    # Integrated offline CAF name preview & per-template projection warnings
    preview = preview_caf_names(config, snapshot_path=naming_snapshot_path, strict=False)
    if preview["errors"]:
        raise CompileConfigError("E_CAF_NAME_LIMIT: " + "; ".join(preview["errors"]))

    all_warnings = _collect_template_projection_warnings(config, preview["warnings"])
    if warnings_out is not None:
        warnings_out.extend(all_warnings)
    if strict_naming and all_warnings:
        raise CompileConfigError("E_STRICT_NAMING: " + "; ".join(all_warnings))

    return config


def compile_deploy_or_handoff(
    c19: dict[str, Any],
    **kwargs: Any,
) -> tuple[str, dict[str, Any]]:
    """Compile C19 into either ('deploy-config', deploy-config/v2) or ('byo-handoff', byo-deployer-handoff/v1)."""
    _, norm_hp, _ = _validate_c19_pre_branch(
        c19,
        strict_interrogation=bool(kwargs.get("strict_interrogation", False)),
        acknowledge_cost_guard_tension=bool(kwargs.get("acknowledge_cost_guard_tension", False)),
        now_utc=kwargs.get("now_utc"),
    )
    if norm_hp in BYO_HOST_PLACEMENTS:
        handoff = compile_byo_deployer_handoff(
            c19,
            contract_path=kwargs.get("contract_path", DEFAULT_DEPLOY_CONTRACT_PATH),
            handoff_schema_path=kwargs.get("handoff_schema_path", DEFAULT_BYO_HANDOFF_SCHEMA_PATH),
            strict_interrogation=bool(kwargs.get("strict_interrogation", False)),
            acknowledge_cost_guard_tension=bool(kwargs.get("acknowledge_cost_guard_tension", False)),
            now_utc=kwargs.get("now_utc"),
        )
        return "byo-handoff", handoff
    config = compile_deploy_config(c19, **kwargs)
    return "deploy-config", config


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Deterministic fail-closed C19 (+ T4 profile + C37 CAF bindings) -> deploy-config/v2 or "
            "byo-deployer-handoff/v1 compiler. On exit 3 (BYO handoff), --out is never written and any "
            "pre-existing --out file is left untouched; callers must ignore or clean stale --out files."
        )
    )
    parser.add_argument("--c19", required=True, help="Path to C19 avd-intake/v1 or v2 JSON file")
    parser.add_argument("--philosophy", default=None, help="Optional T4 avd-design-philosophy/v1 JSON/YAML file")
    parser.add_argument("--constraints", default=str(DEFAULT_CONSTRAINTS_PATH), help="Path to constraints.yaml")
    parser.add_argument("--org-caf-binding", default=None, help="Optional C37 layer='org' JSON file")
    parser.add_argument("--caf-binding", default=None, help="Optional C37 layer='stamp' JSON file")
    parser.add_argument("--strict-naming", action="store_true", help="Promote template/naming warnings to errors")
    parser.add_argument(
        "--strict-interrogation",
        action="store_true",
        help="Enforce strict avd-intake/v2 aligned status, costGuardOutcome, waivers, and identitySolution parity",
    )
    parser.add_argument(
        "--acknowledge-cost-guard-tension",
        action="store_true",
        help="Acknowledge non-positive or unknown interrogation.costGuardOutcome",
    )
    parser.add_argument(
        "--now-utc",
        default=None,
        help="Deterministic UTC reference timestamp (ISO-8601 Z) for waiver expiry and horizonDays",
    )
    parser.add_argument(
        "--identity-solution",
        default=None,
        choices=tuple(sorted(VALID_IDENTITY_SOLUTIONS)),
        help="Explicit deploy-config/v1 identitySolution override",
    )
    parser.add_argument(
        "--prices",
        default=None,
        help="Optional explicit retail prices JSON path (defaults to lock-verified data/pricing/retail-catalog.snapshot.json)",
    )
    parser.add_argument(
        "--resolve-estimate-ceilings",
        action="store_true",
        help="Emit offline cost defaults and unknownCeilings for avd-toolkit/deploy/scripts/deploy/Invoke-FederalAvdDeploy.ps1 -EstimateOnly",
    )
    parser.add_argument(
        "--estimated-monthly-ingestion-gb",
        type=float,
        default=None,
        help="Optional positive monthly Log Analytics ingestion estimate in GB",
    )
    parser.add_argument(
        "--audit-retention-days",
        type=int,
        default=None,
        help="Optional audit log retention in days (0..4383), overriding C19.auditRetentionDays",
    )
    parser.add_argument("--tenant-id", default=None, help="Target Entra tenant GUID (optional when supplied by C37)")
    parser.add_argument("--subscription-id", default=None, help="Target Azure subscription GUID (optional when supplied by C37)")
    parser.add_argument(
        "--approved-subscriptions",
        default=None,
        help="Comma-separated approved subscription GUIDs (optional when supplied by C37)",
    )
    parser.add_argument("--lab-run-id", default=None, help="Lab/deployment run ID (required for Azure deploy-config/v2)")
    parser.add_argument("--identifier", default=None, help="Resource naming prefix (2..16 chars; optional when supplied by C37)")
    parser.add_argument(
        "--vm-prefix",
        default=None,
        help="VM name prefix (<=14 poc/standard, <=10 automated; optional when supplied by C37)",
    )
    parser.add_argument(
        "--deadline-utc",
        default=None,
        help="Teardown/review ISO UTC timestamp (YYYY-MM-DDTHH:MM:SSZ; required for Azure deploy-config/v2)",
    )
    lab_group = parser.add_mutually_exclusive_group()
    lab_group.add_argument("--is-lab", dest="is_lab", action="store_true", default=True, help="Lab mode (default)")
    lab_group.add_argument("--production", dest="is_lab", action="store_false", help="Non-lab mode")
    parser.add_argument("--path", default=None, choices=("poc", "standard", "automated"), help="Optional path override")
    parser.add_argument("--location", default=None, help="Optional Azure region override")
    parser.add_argument("--vm-size", default=None, help="Optional VM SKU override (Standard_...)")
    parser.add_argument(
        "--deployment-vm-size",
        default=None,
        help="Optional deployment helper VM SKU override (Standard_...; rejected on poc)",
    )
    parser.add_argument("--session-host-count", type=int, default=None, help="Optional sessionHostCount (1..500)")
    parser.add_argument("--default-routing", default=None, choices=("default", "nva", "nat"), help="Networking defaultRouting")
    parser.add_argument("--nva-ip", default=None, help="Required when --default-routing nva")
    parser.add_argument("--existing-vnet-id", default=None, help="Existing VNet ARM resource ID")
    parser.add_argument("--existing-subnet-id", default=None, help="Existing Subnet ARM resource ID")
    parser.add_argument("--reuse-existing-key-vault", action="store_true", help="Reuse existing Key Vault")
    parser.add_argument(
        "--key-management-disks",
        default=None,
        choices=("PlatformManaged", "CustomerManaged", "CustomerManagedHSM"),
        help="Optional OS disk key management override",
    )
    parser.add_argument(
        "--session-host-vm-applications",
        default=None,
        help="Optional JSON array of Gallery VM application assignments for automated host pools",
    )
    parser.add_argument("--out", default=None, help="Optional deploy-config output file path (never written on BYO handoff)")
    parser.add_argument(
        "--handoff-out",
        default=None,
        help="Optional byo-deployer-handoff/v1 output file path (used when hostPlacement is non-Azure)",
    )
    parser.add_argument(
        "--allow-byo-handoff",
        action="store_true",
        help="Exit 0 instead of 3 when emitting a byo-deployer-handoff/v1 artifact",
    )
    return parser


def _paths_collide(path_a: str | None, path_b: str | None) -> bool:
    if not path_a or not path_b:
        return False
    res_a = os.path.normcase(str(Path(path_a).resolve()))
    res_b = os.path.normcase(str(Path(path_b).resolve()))
    return res_a == res_b


def main(argv: list[str] | None = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)
    if _paths_collide(args.out, args.handoff_out):
        sys.stderr.write("ERROR: --out and --handoff-out must not resolve to the same path.\n")
        return 1

    try:
        c19_doc = _read_confined_json(args.c19, reject_git_tree=False)
        approved = (
            [s.strip() for s in args.approved_subscriptions.split(",") if s.strip()]
            if args.approved_subscriptions is not None
            else None
        )
        parsed_vm_apps: list[dict[str, Any]] | None = None
        if args.session_host_vm_applications is not None:
            try:
                parsed_vm_apps = json.loads(args.session_host_vm_applications, object_pairs_hook=_json_pairs_hook)
            except json.JSONDecodeError as exc:
                raise CompileConfigError(f"Invalid JSON for --session-host-vm-applications: {exc}") from exc
            _check_parsed_depth(parsed_vm_apps)
        warnings_list: list[str] = []
        compile_extra: dict[str, Any] = {}
        if args.prices:
            compile_extra["retail_prices_path"] = Path(args.prices)
        kind, artifact = compile_deploy_or_handoff(
            c19_doc,
            tenant_id=args.tenant_id,
            target_subscription_id=args.subscription_id,
            approved_subscriptions=approved,
            lab_run_id=args.lab_run_id,
            identifier=args.identifier,
            vm_prefix=args.vm_prefix,
            deadline_utc=args.deadline_utc,
            is_lab=args.is_lab,
            philosophy=args.philosophy,
            constraints_path=args.constraints,
            org_caf_binding=args.org_caf_binding,
            caf_binding=args.caf_binding,
            strict_naming=args.strict_naming,
            strict_interrogation=args.strict_interrogation,
            acknowledge_cost_guard_tension=args.acknowledge_cost_guard_tension,
            now_utc=args.now_utc,
            identity_solution=args.identity_solution,
            resolve_estimate_ceilings=args.resolve_estimate_ceilings,
            estimated_monthly_ingestion_gb=args.estimated_monthly_ingestion_gb,
            audit_retention_days=args.audit_retention_days,
            path_override=args.path,
            location_override=args.location,
            vm_size=args.vm_size,
            deployment_vm_size=args.deployment_vm_size,
            session_host_count=args.session_host_count,
            default_routing=args.default_routing,
            nva_ip_address=args.nva_ip,
            existing_vnet_id=args.existing_vnet_id,
            existing_subnet_id=args.existing_subnet_id,
            reuse_existing_key_vault=args.reuse_existing_key_vault,
            key_management_disks=args.key_management_disks,
            session_host_vm_applications=parsed_vm_apps,
            warnings_out=warnings_list,
            **compile_extra,
        )
    except CompileConfigError as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1

    for w in warnings_list:
        sys.stderr.write(f"WARNING: {w}\n")

    rendered = json.dumps(artifact, indent=2, sort_keys=True) + "\n"
    if kind == "byo-handoff":
        sys.stderr.write(
            "NOTICE: Emitted byo-deployer-handoff/v1 (Option 1 BYO-Deployer Only); --out was not written "
            "(callers must ignore or remove any pre-existing --out file).\n"
        )
        if args.handoff_out:
            Path(args.handoff_out).write_text(rendered, encoding="utf-8", newline="\n")
        else:
            sys.stdout.write(rendered)
        return 0 if args.allow_byo_handoff else 3

    if args.out:
        Path(args.out).write_text(rendered, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
