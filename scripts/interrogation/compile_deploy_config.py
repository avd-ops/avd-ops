"""Pure-stdlib deterministic C19 (+ T4 philosophy + C37 CAF bindings) -> deploy-config/v1 compiler.

Personal project, not for production, as is, not affiliated with the author's
employer or Microsoft.

Fail-closed compiler targeting `site/deploy/deploy-config.schema.json` and
`site/deploy/deploy-contract.json` (`FederalAVD` pinned ref and `deploy-core.js`
parameter parity).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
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

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_DEPLOY_CONTRACT_PATH = REPO_ROOT / "site" / "deploy" / "deploy-contract.json"
DEFAULT_DEPLOY_SCHEMA_PATH = REPO_ROOT / "site" / "deploy" / "deploy-config.schema.json"
DEFAULT_CAF_BINDING_SCHEMA_PATH = REPO_ROOT / "site" / "deploy" / "caf-binding.schema.json"

MAX_JSON_BYTES = 524288
MAX_JSON_DEPTH = 12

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

    return facts


def validate_deploy_config(
    config: dict[str, Any],
    schema_path: Path = DEFAULT_DEPLOY_SCHEMA_PATH,
) -> None:
    """Validate emitted config against site/deploy/deploy-config.schema.json (stdlib Draft 2020-12 subset)."""
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        raise CompileConfigError("Compiled deploy-config must be a JSON object.")

    _scan_security_and_smuggling(config, "$")
    _validate_schema_node(config, schema, schema.get("$defs", {}), "$")
    _validate_extra_tag_invariants(config, "$")

    approved_lower = {s.lower() for s in config.get("approvedSubscriptions", [])}
    ro_lower = {s.lower() for s in config.get("readOnlyPlatformSubscriptions", [])}
    if approved_lower & ro_lower:
        raise CompileConfigError("E_SUB_DISJOINTNESS at $.readOnlyPlatformSubscriptions")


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


def compile_deploy_config(
    c19: dict[str, Any],
    *,
    tenant_id: str | None = None,
    target_subscription_id: str | None = None,
    approved_subscriptions: list[str] | None = None,
    lab_run_id: str,
    identifier: str | None = None,
    vm_prefix: str | None = None,
    deadline_utc: str,
    is_lab: bool = True,
    philosophy: dict[str, Any] | str | Path | None = None,
    constraints_path: str | Path | None = None,
    contract_path: Path = DEFAULT_DEPLOY_CONTRACT_PATH,
    schema_path: Path = DEFAULT_DEPLOY_SCHEMA_PATH,
    caf_binding_schema_path: Path = DEFAULT_CAF_BINDING_SCHEMA_PATH,
    naming_snapshot_path: Path = DEFAULT_NAMING_SNAPSHOT_PATH,
    org_caf_binding: dict[str, Any] | str | Path | None = None,
    caf_binding: dict[str, Any] | str | Path | None = None,
    strict_naming: bool = False,
    estimated_monthly_ingestion_gb: float | None = None,
    audit_retention_days: int | None = None,
    path_override: str | None = None,
    location_override: str | None = None,
    vm_size: str | None = None,
    session_host_count: int | None = None,
    default_routing: str | None = None,
    nva_ip_address: str | None = None,
    existing_vnet_id: str | None = None,
    existing_subnet_id: str | None = None,
    reuse_existing_key_vault: bool = False,
    warnings_out: list[str] | None = None,
    _allow_test_repo_fixtures: bool = False,
) -> dict[str, Any]:
    """Deterministically compile C19 (+ optional T4 profile + optional C37 bindings) into deploy-config/v1."""
    if not isinstance(c19, dict):
        raise CompileConfigError("C19 intake document must be a JSON object.")
    _scan_security_and_smuggling(c19, "$.c19")

    if c19.get("schema") not in ("avd-intake/v1", "avd-intake/v2"):
        raise CompileConfigError(
            f"Unsupported C19 schema {c19.get('schema')!r}; expected 'avd-intake/v1' or 'avd-intake/v2'."
        )

    interrogation_meta = c19.get("interrogation")
    if isinstance(interrogation_meta, dict) and interrogation_meta.get("status") in (
        "blocked",
        "unsupported-environment",
    ):
        raise CompileConfigError(
            f"Refusing to compile blocked/unsupported C19 interrogation status: {interrogation_meta.get('status')!r}."
        )

    if c19.get("hostPlacement") == "azure-local":
        raise CompileConfigError(
            "hostPlacement='azure-local' is unsupported by FederalAVD v1 Azure IaaS templates."
        )
    if c19.get("profileStorageType") == "local-smb":
        raise CompileConfigError(
            "profileStorageType='local-smb' is unsupported by FederalAVD v1 (use azureFiles or anf)."
        )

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

    if path_override is not None:
        if path_override not in ("poc", "standard", "automated"):
            raise CompileConfigError(f"Invalid path override {path_override!r}.")
        path = path_override
    elif is_lab and existing_hub == "none" and infra_posture in (None, "near-zero") and identity_constraints == "entra-only":
        path = "poc"
    elif cloud == "commercial" and identity_constraints != "undecided" and infra_posture == "enterprise" and host_lifecycle == "ephemeral-cattle":
        path = "automated"
    else:
        path = "standard"

    if identity_constraints in ("hybrid-ad", "entra-ds") and path == "poc":
        if path_override == "poc":
            raise CompileConfigError(
                f"Explicit path='poc' requires EntraKerberos-CloudOnly, incompatible with identityConstraints={identity_constraints!r}."
            )
        path = "standard"

    profile_solution = c19.get("profileSolution", "fslogix")
    legacy_auth = c19.get("legacyAuthRequired", t4_mapped.get("legacyAuthRequired", "none"))

    if identity_constraints == "entra-only":
        if profile_solution == "fslogix" or legacy_auth == "entra-kerberos-only" or path == "poc":
            identity_solution = "EntraKerberos-CloudOnly"
        else:
            identity_solution = "EntraId"
    elif identity_constraints == "hybrid-ad":
        if profile_solution == "fslogix" and legacy_auth != "ad-ds-ntlm-ldap":
            identity_solution = "EntraKerberos-Hybrid"
        else:
            identity_solution = "ActiveDirectoryDomainServices"
    elif identity_constraints == "entra-ds":
        identity_solution = "EntraDomainServices"
    elif identity_constraints == "undecided":
        if path == "poc":
            identity_solution = "EntraKerberos-CloudOnly"
        else:
            raise CompileConfigError(
                "undecided identityConstraints cannot compile to deploy-config/v1 without explicit identitySolution."
            )
    else:
        raise CompileConfigError(f"Unsupported identityConstraints {identity_constraints!r}.")

    if path == "automated":
        if cloud != "commercial":
            raise CompileConfigError("path='automated' is supported only on cloud='commercial'.")
        if identity_solution == "EntraId":
            raise CompileConfigError("path='automated' forbids identitySolution='EntraId'.")

    # Validate caller deployment bindings against deploy-contract patterns
    _check_pattern(resolved_tenant_id, patterns["guid"], "tenantId")
    _check_pattern(resolved_target_sub, patterns["guid"], "targetSubscriptionId")
    deduped_approved: list[str] = []
    seen_subs: set[str] = set()
    for idx, sub in enumerate(resolved_approved_raw):
        _check_pattern(sub, patterns["guid"], f"approvedSubscriptions[{idx}]")
        lowered = sub.lower()
        if lowered not in seen_subs:
            seen_subs.add(lowered)
            deduped_approved.append(sub)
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
            is_ro = bool(ref_obj.get("readOnlyPlatformSubscription", False))
            if is_ro:
                if sub_low in seen_subs:
                    raise CompileConfigError(f"E_SUB_DISJOINTNESS at $.c37.{ref_key}")
                if sub_low not in seen_ro:
                    seen_ro.add(sub_low)
                    ro_subs.append(sub_id)
            else:
                if sub_low not in seen_subs:
                    raise CompileConfigError(f"E_UNAPPROVED_SUB at $.c37.{ref_key}")
                if sub_low in seen_ro:
                    raise CompileConfigError(f"E_SUB_DISJOINTNESS at $.c37.{ref_key}")
            if ref_key == "monitoringSubscription":
                monitoring_sub_id = sub_id
            elif ref_key == "privateDnsZonesSubscription":
                private_dns_sub_id = sub_id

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

    resolved_vm_size = vm_size or ("Standard_D2as_v6" if path == "poc" else "Standard_D4ads_v5")
    _check_pattern(resolved_vm_size, patterns["vmSize"], "virtualMachineSize")

    # Platform references from C37 + CLI conflict checks
    merged_plat_refs: dict[str, str] = {}
    if org_doc and isinstance(org_doc.get("platformReferences"), dict):
        merged_plat_refs.update(org_doc["platformReferences"])
    if stamp_doc and isinstance(stamp_doc.get("platformReferences"), dict):
        merged_plat_refs.update(stamp_doc["platformReferences"])

    c37_vnet_id = merged_plat_refs.get("existingVnetResourceId")
    c37_subnet_id = merged_plat_refs.get("existingSubnetResourceId")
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

    use_hsm = (
        path == "automated"
        or c19.get("complianceProfile") == "itar-cui"
        or isolation_class in ("regulated-itar-cui", "cleanroom")
    )
    key_mgmt_disks = "CustomerManagedHSM" if use_hsm else "PlatformManaged"
    fslogix_key_mgmt = "CustomerManagedHSM" if use_hsm else "PlatformManaged"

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
        "schema": "deploy-config/v1",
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
        "identitySolution": identity_solution,
        "isLab": is_lab,
        "teardownDeadlineUtc": deadline_utc,
        "horizonDays": 1 if is_lab else 31,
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
        config["sessionHostCount"] = int(session_host_count)
    if not is_lab:
        config["externalAttachEligible"] = False
    if deploy_networking and resolved_routing is not None:
        config["defaultRouting"] = resolved_routing
        if resolved_routing == "nva" and nva_ip_address:
            config["nvaIpAddress"] = nva_ip_address
    if resolved_vnet_id is not None:
        config["existingVnetResourceId"] = resolved_vnet_id
    if resolved_subnet_id is not None:
        config["existingSubnetResourceId"] = resolved_subnet_id
    if c37_la_id is not None:
        config["existingLogAnalyticsWorkspaceResourceId"] = c37_la_id
    if deploy_fslogix:
        config["storageBackend"] = storage_backend
        config["fslogixKeyManagementStorage"] = fslogix_key_mgmt
    if use_hsm:
        config["hsmRetentionDays"] = 7 if is_lab else 90
    if path == "automated":
        config["failedSessionHostCleanupPolicy"] = "KeepOne"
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
    if extended_retention_gb_months is not None:
        config["usageAssumptions"] = {
            "logAnalyticsExtendedRetentionGb": extended_retention_gb_months,
        }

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


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Deterministic fail-closed C19 (+ T4 profile + C37 CAF bindings) -> deploy-config/v1 compiler."
    )
    parser.add_argument("--c19", required=True, help="Path to C19 avd-intake/v1 or v2 JSON file")
    parser.add_argument("--philosophy", default=None, help="Optional T4 avd-design-philosophy/v1 JSON/YAML file")
    parser.add_argument("--constraints", default=str(DEFAULT_CONSTRAINTS_PATH), help="Path to constraints.yaml")
    parser.add_argument("--org-caf-binding", default=None, help="Optional C37 layer='org' JSON file")
    parser.add_argument("--caf-binding", default=None, help="Optional C37 layer='stamp' JSON file")
    parser.add_argument("--strict-naming", action="store_true", help="Promote template/naming warnings to errors")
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
    parser.add_argument("--lab-run-id", required=True, help="Lab/deployment run ID")
    parser.add_argument("--identifier", default=None, help="Resource naming prefix (2..16 chars; optional when supplied by C37)")
    parser.add_argument(
        "--vm-prefix",
        default=None,
        help="VM name prefix (<=14 poc/standard, <=10 automated; optional when supplied by C37)",
    )
    parser.add_argument("--deadline-utc", required=True, help="Teardown/review ISO UTC timestamp (YYYY-MM-DDTHH:MM:SSZ)")
    lab_group = parser.add_mutually_exclusive_group()
    lab_group.add_argument("--is-lab", dest="is_lab", action="store_true", default=True, help="Lab mode (default)")
    lab_group.add_argument("--production", dest="is_lab", action="store_false", help="Non-lab mode")
    parser.add_argument("--path", default=None, choices=("poc", "standard", "automated"), help="Optional path override")
    parser.add_argument("--location", default=None, help="Optional Azure region override")
    parser.add_argument("--vm-size", default=None, help="Optional VM SKU override (Standard_...)")
    parser.add_argument("--session-host-count", type=int, default=None, help="Optional sessionHostCount (1..500)")
    parser.add_argument("--default-routing", default=None, choices=("default", "nva", "nat"), help="Networking defaultRouting")
    parser.add_argument("--nva-ip", default=None, help="Required when --default-routing nva")
    parser.add_argument("--existing-vnet-id", default=None, help="Existing VNet ARM resource ID")
    parser.add_argument("--existing-subnet-id", default=None, help="Existing Subnet ARM resource ID")
    parser.add_argument("--reuse-existing-key-vault", action="store_true", help="Reuse existing Key Vault")
    parser.add_argument("--out", default=None, help="Optional output file path")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)
    try:
        c19_doc = _read_confined_json(args.c19, reject_git_tree=False)
        approved = (
            [s.strip() for s in args.approved_subscriptions.split(",") if s.strip()]
            if args.approved_subscriptions is not None
            else None
        )
        warnings_list: list[str] = []
        config = compile_deploy_config(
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
            estimated_monthly_ingestion_gb=args.estimated_monthly_ingestion_gb,
            audit_retention_days=args.audit_retention_days,
            path_override=args.path,
            location_override=args.location,
            vm_size=args.vm_size,
            session_host_count=args.session_host_count,
            default_routing=args.default_routing,
            nva_ip_address=args.nva_ip,
            existing_vnet_id=args.existing_vnet_id,
            existing_subnet_id=args.existing_subnet_id,
            reuse_existing_key_vault=args.reuse_existing_key_vault,
            warnings_out=warnings_list,
        )
    except CompileConfigError as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1

    for w in warnings_list:
        sys.stderr.write(f"WARNING: {w}\n")

    rendered = json.dumps(config, indent=2, sort_keys=True) + "\n"
    if args.out:
        Path(args.out).write_text(rendered, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
