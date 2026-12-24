"""Pure-stdlib deterministic C19 (+ T4 philosophy) -> deploy-config/v1 compiler.

Personal project, not for production, as is, not affiliated with the author's
employer or Microsoft.

Fail-closed compiler targeting `site/deploy/deploy-config.schema.json` and
`site/deploy/deploy-contract.json` (`FederalAVD` pinned ref and `deploy-core.js`
parameter parity).
"""

from __future__ import annotations

import argparse
import json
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

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_DEPLOY_CONTRACT_PATH = REPO_ROOT / "site" / "deploy" / "deploy-contract.json"
DEFAULT_DEPLOY_SCHEMA_PATH = REPO_ROOT / "site" / "deploy" / "deploy-config.schema.json"

SECURE_STRING_KEYS = frozenset(
    {
        "virtualMachineAdminUserName",
        "virtualMachineAdminPassword",
        "domainJoinUserPrincipalName",
        "domainJoinUserPassword",
    }
)


class CompileConfigError(ValueError):
    """Raised when C19 / T4 compilation or deploy-config/v1 validation fails."""


def _assert_no_secure_strings(obj: Any, path: str = "$") -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in SECURE_STRING_KEYS:
                raise CompileConfigError(
                    f"Rejected secureString credential key {k!r} at {path}.{k} (never allowed in intake/config)."
                )
            _assert_no_secure_strings(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _assert_no_secure_strings(item, f"{path}[{idx}]")


def _load_deploy_contract(contract_path: Path = DEFAULT_DEPLOY_CONTRACT_PATH) -> dict[str, Any]:
    data = json.loads(contract_path.read_text(encoding="utf-8"))
    if data.get("schema") != "avdops-deploy-contract/v1":
        raise CompileConfigError("Invalid deploy-contract.json schema.")
    return data


def _check_pattern(value: str, pattern_spec: dict[str, Any], field_name: str) -> str:
    flags = 0 if pattern_spec.get("caseSensitive", True) else re.IGNORECASE
    regex = re.compile(rf"^{pattern_spec['core']}$", flags)
    if not isinstance(value, str) or "\n" in value or "\r" in value or not regex.match(value):
        raise CompileConfigError(f"Field {field_name!r} value {value!r} failed contract pattern check.")
    return value


def _check_arm_resource_id(value: str, pattern_spec: dict[str, Any], field_name: str) -> str:
    _check_pattern(value, pattern_spec, field_name)
    if any(seg == ".." for seg in value.split("/")):
        raise CompileConfigError(f"Field {field_name!r} must not contain '..' traversal segments.")
    return value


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

    _assert_no_secure_strings(config)

    max_props = schema.get("maxProperties")
    if max_props is not None and len(config) > max_props:
        raise CompileConfigError(f"deploy-config has {len(config)} properties (max {max_props}).")

    for req in schema.get("required", []):
        if req not in config:
            raise CompileConfigError(f"deploy-config missing required field {req!r}.")

    allowed_props = schema.get("properties", {})
    if schema.get("additionalProperties") is False:
        extra = set(config.keys()) - set(allowed_props.keys())
        if extra:
            raise CompileConfigError(f"deploy-config contains disallowed extra properties: {sorted(extra)}.")

    defs = schema.get("$defs", {})

    def resolve_spec(spec: dict[str, Any]) -> dict[str, Any]:
        if "$ref" in spec:
            ref_name = spec["$ref"].split("/")[-1]
            return defs[ref_name]
        return spec

    for key, val in config.items():
        spec = resolve_spec(allowed_props[key])
        expected_type = spec.get("type")
        if expected_type == "string":
            if not isinstance(val, str):
                raise CompileConfigError(f"{key} must be a string.")
            if "const" in spec and val != spec["const"]:
                raise CompileConfigError(f"{key} must equal {spec['const']!r}, got {val!r}.")
            if "enum" in spec and val not in spec["enum"]:
                raise CompileConfigError(f"{key} value {val!r} not in {spec['enum']}.")
            if "maxLength" in spec and len(val) > spec["maxLength"]:
                raise CompileConfigError(f"{key} exceeds maxLength {spec['maxLength']}.")
            if "pattern" in spec and ("\n" in val or "\r" in val or not re.match(rf"^(?:{spec['pattern']})$", val)):
                raise CompileConfigError(f"{key} value {val!r} failed schema pattern.")
        elif expected_type == "boolean":
            if not isinstance(val, bool):
                raise CompileConfigError(f"{key} must be a boolean.")
        elif expected_type == "integer":
            if not isinstance(val, int) or isinstance(val, bool):
                raise CompileConfigError(f"{key} must be an integer.")
            if "minimum" in spec and val < spec["minimum"]:
                raise CompileConfigError(f"{key}={val} below minimum {spec['minimum']}.")
            if "maximum" in spec and val > spec["maximum"]:
                raise CompileConfigError(f"{key}={val} above maximum {spec['maximum']}.")
        elif expected_type == "number":
            if not isinstance(val, (int, float)) or isinstance(val, bool):
                raise CompileConfigError(f"{key} must be a number.")
            if "minimum" in spec and val < spec["minimum"]:
                raise CompileConfigError(f"{key}={val} below minimum {spec['minimum']}.")
            if "exclusiveMinimum" in spec and val <= spec["exclusiveMinimum"]:
                raise CompileConfigError(f"{key}={val} not > {spec['exclusiveMinimum']}.")
            if "maximum" in spec and val > spec["maximum"]:
                raise CompileConfigError(f"{key}={val} above maximum {spec['maximum']}.")
        elif expected_type == "array":
            if not isinstance(val, list):
                raise CompileConfigError(f"{key} must be an array.")
            if "minItems" in spec and len(val) < spec["minItems"]:
                raise CompileConfigError(f"{key} requires at least {spec['minItems']} items.")
            if "maxItems" in spec and len(val) > spec["maxItems"]:
                raise CompileConfigError(f"{key} exceeds maxItems {spec['maxItems']}.")
            if spec.get("uniqueItems") and len(set(val)) != len(val):
                raise CompileConfigError(f"{key} items must be unique.")
            item_spec = resolve_spec(spec["items"])
            for idx, item in enumerate(val):
                if not isinstance(item, str):
                    raise CompileConfigError(f"{key}[{idx}] must be a string.")
                if "maxLength" in item_spec and len(item) > item_spec["maxLength"]:
                    raise CompileConfigError(f"{key}[{idx}] exceeds maxLength.")
                if "pattern" in item_spec and (
                    "\n" in item or "\r" in item or not re.match(rf"^(?:{item_spec['pattern']})$", item)
                ):
                    raise CompileConfigError(f"{key}[{idx}] failed pattern check.")

    # Enforce allOf conditional invariants from deploy-config.schema.json
    if config.get("path") == "automated":
        if config.get("cloud") != "commercial":
            raise CompileConfigError("path='automated' requires cloud='commercial'.")
        if config.get("identitySolution") == "EntraId":
            raise CompileConfigError("path='automated' forbids identitySolution='EntraId'.")
        if config.get("keyManagementDisks") != "CustomerManagedHSM":
            raise CompileConfigError("path='automated' requires keyManagementDisks='CustomerManagedHSM'.")

    if config.get("path") == "poc" and config.get("identitySolution") != "EntraKerberos-CloudOnly":
        raise CompileConfigError("path='poc' requires identitySolution='EntraKerberos-CloudOnly'.")

    if config.get("isLab") is False:
        if "externalAttachEligible" in config and config["externalAttachEligible"] is not False:
            raise CompileConfigError("isLab=false requires externalAttachEligible=false.")
        if "keyVaultEnablePurgeProtection" in config and config["keyVaultEnablePurgeProtection"] is not True:
            raise CompileConfigError("isLab=false requires keyVaultEnablePurgeProtection=true.")

    if (
        config.get("reuseExistingKeyVault") is True
        and "keyVaultEnablePurgeProtection" in config
        and config["keyVaultEnablePurgeProtection"] is not True
    ):
        raise CompileConfigError("reuseExistingKeyVault=true requires keyVaultEnablePurgeProtection=true.")

    if config.get("defaultRouting") == "nva" and not config.get("nvaIpAddress"):
        raise CompileConfigError("defaultRouting='nva' requires nvaIpAddress.")


def compile_deploy_config(
    c19: dict[str, Any],
    *,
    tenant_id: str,
    target_subscription_id: str,
    approved_subscriptions: list[str],
    lab_run_id: str,
    identifier: str,
    vm_prefix: str,
    deadline_utc: str,
    is_lab: bool = True,
    philosophy: dict[str, Any] | str | Path | None = None,
    constraints_path: str | Path | None = None,
    contract_path: Path = DEFAULT_DEPLOY_CONTRACT_PATH,
    schema_path: Path = DEFAULT_DEPLOY_SCHEMA_PATH,
    path_override: str | None = None,
    location_override: str | None = None,
    vm_size: str | None = None,
    session_host_count: int | None = None,
    default_routing: str | None = None,
    nva_ip_address: str | None = None,
    existing_vnet_id: str | None = None,
    existing_subnet_id: str | None = None,
    reuse_existing_key_vault: bool = False,
) -> dict[str, Any]:
    """Deterministically compile C19 (+ optional T4 profile) into deploy-config/v1."""
    if not isinstance(c19, dict):
        raise CompileConfigError("C19 intake document must be a JSON object.")
    _assert_no_secure_strings(c19, "c19")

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

    constraints_data = load_constraints(constraints_path or DEFAULT_CONSTRAINTS_PATH)
    t4_result: dict[str, Any] | None = None
    t4_mapped: dict[str, Any] = {}
    if philosophy is not None:
        if isinstance(philosophy, dict):
            _assert_no_secure_strings(philosophy, "philosophy")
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
    _check_pattern(tenant_id, patterns["guid"], "tenantId")
    _check_pattern(target_subscription_id, patterns["guid"], "targetSubscriptionId")
    if not approved_subscriptions:
        raise CompileConfigError("approvedSubscriptions must contain at least one subscription GUID.")
    deduped_approved: list[str] = []
    seen_subs: set[str] = set()
    for idx, sub in enumerate(approved_subscriptions):
        _check_pattern(sub, patterns["guid"], f"approvedSubscriptions[{idx}]")
        lowered = sub.lower()
        if lowered not in seen_subs:
            seen_subs.add(lowered)
            deduped_approved.append(sub)
    if target_subscription_id.lower() not in seen_subs:
        raise CompileConfigError("targetSubscriptionId must be listed in approvedSubscriptions.")
    _check_pattern(lab_run_id, patterns["labRunId"], "labRunId")
    _check_pattern(identifier, patterns["prefix"], "identifier")
    _check_pattern(vm_prefix, patterns["prefix"], "virtualMachineNamePrefix")
    max_vm_prefix_len = 10 if path == "automated" else 14
    if len(vm_prefix) > max_vm_prefix_len:
        raise CompileConfigError(
            f"virtualMachineNamePrefix {vm_prefix!r} length ({len(vm_prefix)}) exceeds maximum {max_vm_prefix_len} for path={path!r}."
        )
    _check_pattern(deadline_utc, patterns["isoUtcTimestamp"], "teardownDeadlineUtc")

    resolved_vm_size = vm_size or ("Standard_D2as_v6" if path == "poc" else "Standard_D4ads_v5")
    _check_pattern(resolved_vm_size, patterns["vmSize"], "virtualMachineSize")

    # Networking parity with deploy-core.js
    if path == "poc" or existing_hub in ("azure-hub", "vwan", "other") or existing_subnet_id is not None:
        deploy_networking = False
    else:
        deploy_networking = True

    if path in ("standard", "automated") and not deploy_networking and not existing_subnet_id:
        raise CompileConfigError(
            "standard/automated path with deployNetworking=false requires existingSubnetResourceId."
        )
    if existing_subnet_id is not None:
        _check_arm_resource_id(existing_subnet_id, patterns["armResourceId"], "existingSubnetResourceId")
    if existing_vnet_id is not None:
        _check_arm_resource_id(existing_vnet_id, patterns["armResourceId"], "existingVnetResourceId")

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

    config: dict[str, Any] = {
        "schema": "deploy-config/v1",
        "federalAvdRef": contract["pinnedSha40"],
        "labRunId": lab_run_id,
        "path": path,
        "cloud": cloud,
        "location": location,
        "tenantId": tenant_id,
        "approvedSubscriptions": deduped_approved,
        "targetSubscriptionId": target_subscription_id,
        "identifier": identifier,
        "virtualMachineNamePrefix": vm_prefix,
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
    if existing_vnet_id is not None:
        config["existingVnetResourceId"] = existing_vnet_id
    if existing_subnet_id is not None:
        config["existingSubnetResourceId"] = existing_subnet_id
    if deploy_fslogix:
        config["storageBackend"] = storage_backend
        config["fslogixKeyManagementStorage"] = fslogix_key_mgmt
    if use_hsm:
        config["hsmRetentionDays"] = 7 if is_lab else 90
    if path == "automated":
        config["failedSessionHostCleanupPolicy"] = "KeepOne"

    validate_deploy_config(config, schema_path)
    return config


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Deterministic fail-closed C19 (+ T4 profile) -> deploy-config/v1 compiler."
    )
    parser.add_argument("--c19", required=True, help="Path to C19 avd-intake/v1 or v2 JSON file")
    parser.add_argument("--philosophy", default=None, help="Optional T4 avd-design-philosophy/v1 JSON/YAML file")
    parser.add_argument("--constraints", default=str(DEFAULT_CONSTRAINTS_PATH), help="Path to constraints.yaml")
    parser.add_argument("--tenant-id", required=True, help="Target Entra tenant GUID")
    parser.add_argument("--subscription-id", required=True, help="Target Azure subscription GUID")
    parser.add_argument("--approved-subscriptions", required=True, help="Comma-separated approved subscription GUIDs")
    parser.add_argument("--lab-run-id", required=True, help="Lab/deployment run ID")
    parser.add_argument("--identifier", required=True, help="Resource naming prefix (2..16 chars)")
    parser.add_argument("--vm-prefix", required=True, help="VM name prefix (<=14 poc/standard, <=10 automated)")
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
    c19_doc = json.loads(Path(args.c19).read_text(encoding="utf-8"))
    approved = [s.strip() for s in args.approved_subscriptions.split(",") if s.strip()]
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
        path_override=args.path,
        location_override=args.location,
        vm_size=args.vm_size,
        session_host_count=args.session_host_count,
        default_routing=args.default_routing,
        nva_ip_address=args.nva_ip,
        existing_vnet_id=args.existing_vnet_id,
        existing_subnet_id=args.existing_subnet_id,
        reuse_existing_key_vault=args.reuse_existing_key_vault,
    )
    rendered = json.dumps(config, indent=2, sort_keys=True) + "\n"
    if args.out:
        Path(args.out).write_text(rendered, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
