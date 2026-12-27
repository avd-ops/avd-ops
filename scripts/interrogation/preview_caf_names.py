"""Pure-stdlib offline CAF resource name previewer matching Azure/FederalAVD internal.bicep.

Personal project, not for production, as is, not affiliated with the author's
employer or Microsoft.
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

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_NAMING_SNAPSHOT_PATH = REPO_ROOT / "site" / "deploy" / "federalavd-naming-snapshot.json"

UNIQUE_PLACEHOLDER = "h60000"

RG_RE = re.compile(r"^(?!\.\.?$)[A-Za-z0-9._()-]{0,89}[A-Za-z0-9_()-]\Z")
KV_RE = re.compile(r"^[a-zA-Z](?!.*--)[a-zA-Z0-9-]{1,22}[a-zA-Z0-9]\Z")
STORAGE_RE = re.compile(r"^[a-z0-9]{3,24}\Z")
VM_NETBIOS_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9-]{0,13}[a-zA-Z0-9]\Z")
GALLERY_RE = re.compile(r"^[A-Za-z0-9._]{1,80}\Z")
LAW_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{2,61}[A-Za-z0-9]\Z")
AUTOMATION_RE = re.compile(r"^[a-zA-Z][A-Za-z0-9-]{5,49}\Z")
RSV_RE = re.compile(r"^[a-zA-Z][A-Za-z0-9-]{1,49}\Z")
START_LETTER_RE = re.compile(r"^[a-zA-Z]")
STORAGE_PREFIX_RE = re.compile(r"^[a-z0-9]+\Z")
DISK_NIC_CONV_RE = re.compile(r"^[A-Za-z0-9._-]{1,80}\Z")


class CafNamePreviewError(ValueError):
    """Raised when snapshot loading or preview input structure is invalid."""


def _load_naming_snapshot(snapshot_path: Path = DEFAULT_NAMING_SNAPSHOT_PATH) -> dict[str, Any]:
    if not snapshot_path.exists():
        raise CafNamePreviewError(f"Naming snapshot not found: {snapshot_path}")
    data = json.loads(snapshot_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != "federalavd-naming-snapshot/v1":
        raise CafNamePreviewError("Invalid federalavd-naming-snapshot.json schema.")
    return data


def _map_cloud(cloud: str) -> str:
    lowered = cloud.strip().lower()
    if lowered in ("commercial", "azurecloud"):
        return "AzureCloud"
    if lowered in ("usgov", "azureusgovernment"):
        return "AzureUSGovernment"
    if lowered.startswith("us"):
        return cloud.strip()
    raise CafNamePreviewError(f"Unsupported cloud value {cloud!r}.")


def _region_abbreviation(
    region: str,
    cloud_azure: str,
    snapshot: dict[str, Any],
    warnings: list[str],
) -> str:
    reg_l = region.strip().lower()
    locations = snapshot.get("locations", {})
    cloud_map = locations.get(cloud_azure, {})
    if reg_l in cloud_map and isinstance(cloud_map[reg_l], dict):
        return str(cloud_map[reg_l]["abbreviation"])
    other_map = locations.get("other", {})
    if cloud_azure.lower().startswith("us") and reg_l.startswith("us"):
        suffix = reg_l[5:]
        if suffix in other_map and isinstance(other_map[suffix], dict):
            return str(other_map[suffix]["abbreviation"])
    if reg_l in other_map and isinstance(other_map[reg_l], dict):
        return str(other_map[reg_l]["abbreviation"])
    warnings.append(f"Region {reg_l!r} missing from naming snapshot; using truncated fallback abbreviation.")
    return reg_l[:6]


def _resolve_convention(naming_conv: dict[str, Any], snapshot: dict[str, Any]) -> dict[str, Any]:
    defaults = snapshot["defaults"]
    raw_comps = naming_conv.get("components")
    components = list(raw_comps) if isinstance(raw_comps, list) and raw_comps else list(defaults["components"])
    mapped_comps = [
        "freeform1" if c == "customToken1" else ("freeform2" if c == "customToken2" else c)
        for c in components
    ]
    delimiter = naming_conv["delimiter"] if "delimiter" in naming_conv and naming_conv["delimiter"] is not None else defaults["delimiter"]
    workload = naming_conv.get("workload") or defaults["workload"]
    environment = naming_conv.get("environment") or ""
    ff1 = naming_conv.get("customToken1") if naming_conv.get("customToken1") is not None else (naming_conv.get("freeform1") or "")
    ff2 = naming_conv.get("customToken2") if naming_conv.get("customToken2") is not None else (naming_conv.get("freeform2") or "")
    rt_codes = dict(snapshot["resourceAbbreviations"])
    if isinstance(naming_conv.get("resourceTypeCodes"), dict):
        rt_codes.update(naming_conv["resourceTypeCodes"])
    return {
        "components": mapped_comps,
        "delimiter": delimiter,
        "workload": workload,
        "environment": environment,
        "freeform1": ff1,
        "freeform2": ff2,
        "resourceTypeCodes": rt_codes,
        "locationAbbreviation": naming_conv.get("locationAbbreviation") or "",
        "cpLocationAbbreviation": naming_conv.get("cpLocationAbbreviation") or "",
        "vmsLocationAbbreviation": naming_conv.get("vmsLocationAbbreviation") or "",
        "fslogixProfileStoragePrefix": naming_conv.get("fslogixProfileStoragePrefix") or "",
        "fslogixOfficeStoragePrefix": naming_conv.get("fslogixOfficeStoragePrefix") or "",
        "imageManagementStoragePrefix": naming_conv.get("imageManagementStoragePrefix") or "",
        "keyVaultNameOverride": naming_conv.get("keyVaultNameOverride") or "",
        "virtualMachineNameConvOverride": naming_conv.get("virtualMachineNameConvOverride") or "",
        "virtualMachineDiskNameConvOverride": naming_conv.get("virtualMachineDiskNameConvOverride") or "",
        "virtualMachineNicNameConvOverride": naming_conv.get("virtualMachineNicNameConvOverride") or "",
    }


def _resolve_component(
    comp: str,
    rt_code: str,
    purpose: str,
    loc: str,
    conv: dict[str, Any],
) -> str:
    if comp == "resourceType":
        return rt_code
    if comp == "purpose":
        return purpose
    if comp == "location":
        return loc
    if comp in ("freeform1", "customToken1"):
        return str(conv["freeform1"])
    if comp == "environment":
        return str(conv["environment"])
    if comp in ("freeform2", "customToken2"):
        return str(conv["freeform2"])
    if comp == "workload":
        return str(conv["workload"])
    return ""


def _cnv(
    components: list[str],
    delimiter: str,
    rt_code: str,
    purpose: str,
    loc: str,
    conv: dict[str, Any],
) -> str:
    parts = [
        _resolve_component(c, rt_code, purpose, loc, conv)
        for c in components
        if c != "none"
    ]
    return delimiter.join(p for p in parts if p != "")


def _apply_format(value: str, fmt: str, preserve_case: bool = True) -> str:
    if fmt == "storage":
        formatted = value.replace("-", "").replace("_", "").replace(".", "")
    elif fmt == "gallery":
        formatted = value.replace("-", "_")
    elif fmt == "hyphen":
        formatted = value.replace("_", "-").replace(".", "-")
    elif fmt == "literal":
        formatted = value
    else:
        raise CafNamePreviewError(f"Unsupported resource-type format {fmt!r}.")
    if not preserve_case and fmt != "literal":
        return formatted.lower()
    return formatted


def _resource_name(
    conv: dict[str, Any],
    role_key: str,
    region_abbr: str,
    identifier: str,
    unique: str,
    snapshot: dict[str, Any],
) -> str:
    rule = snapshot["resources"][role_key]
    rtype = rule["type"]
    omit_workload = bool(rule.get("omitWorkload", False))
    omit_empty = bool(rule.get("omitEmptyPurposeParts", False))
    comps = [c for c in conv["components"] if not (omit_workload and c == "workload")]

    purpose_parts: list[str] = []
    for raw_part in rule["purpose"]:
        rendered = raw_part.replace("{identifier}", identifier).replace("{unique}", unique)
        if not omit_empty or rendered != "":
            purpose_parts.append(rendered)
    purpose = conv["delimiter"].join(p for p in purpose_parts if p != "")
    rt_code = conv["resourceTypeCodes"][rtype] if rtype else ""
    if rtype in ("keyVaults", "computeGalleries"):
        fmt = snapshot["resourceTypes"][rtype]["format"]
    else:
        fmt = "literal"
    raw = _cnv(comps, conv["delimiter"], rt_code, purpose, region_abbr, conv)
    return _apply_format(raw, fmt, preserve_case=True)


def _avd_key_vault_name(
    conv: dict[str, Any],
    loc_abbr: str,
    unique: str,
    snapshot: dict[str, Any],
) -> str:
    override = conv.get("keyVaultNameOverride") or ""
    if override:
        return override
    rt_code = conv["resourceTypeCodes"]["keyVaults"]
    raw = _cnv(conv["components"], conv["delimiter"], rt_code, unique, loc_abbr, conv)
    return _apply_format(raw, snapshot["resourceTypes"]["keyVaults"]["format"], preserve_case=False)


def _resource_type_first(conv: dict[str, Any]) -> bool:
    non_none = [c for c in conv["components"] if c != "none"]
    return not non_none or non_none[-1] != "resourceType"


def _validate_resource_name(
    role: str,
    rtype: str,
    name: str,
    snapshot: dict[str, Any],
    errors: list[str],
) -> None:
    if not name:
        errors.append(f"{role} ({rtype}): generated name is empty.")
        return

    rt_meta = snapshot["resourceTypes"].get(rtype, {})
    limit = int(rt_meta.get("lengthLimit", 80))
    if len(name) > limit:
        errors.append(f"{role} ({rtype}): length {len(name)} exceeds Azure limit {limit}.")

    if rtype == "resourceGroups":
        if not RG_RE.match(name):
            errors.append(f"{role} (resourceGroups): invalid resource group name syntax or trailing period.")
    elif rtype == "keyVaults":
        if not KV_RE.match(name):
            errors.append(f"{role} (keyVaults): must be 3..24 alphanumeric/hyphen chars, start with a letter, end with alphanumeric, and contain no '--'.")
    elif rtype == "storageAccounts":
        if not STORAGE_RE.match(name):
            errors.append(f"{role} (storageAccounts): must be 3..24 lowercase alphanumeric chars [a-z0-9].")
    elif rtype == "computeGalleries":
        if not GALLERY_RE.match(name):
            errors.append(f"{role} (computeGalleries): must match ^[A-Za-z0-9._]{{1,80}}$.")
    elif rtype == "logAnalyticsWorkspaces":
        if not LAW_RE.match(name):
            errors.append(f"{role} (logAnalyticsWorkspaces): must be 4..63 alphanumeric/hyphen chars starting and ending with alphanumeric.")
    elif rtype == "automationAccounts":
        if not AUTOMATION_RE.match(name):
            errors.append(
                f"{role} (automationAccounts): must be 6..50 [A-Za-z0-9-] chars and start with an ASCII letter."
            )
    elif rtype == "recoveryServicesVaults":
        if not RSV_RE.match(name):
            errors.append(
                f"{role} (recoveryServicesVaults): must be 2..50 [A-Za-z0-9-] chars and start with an ASCII letter."
            )
    elif rt_meta.get("startWithLetter") and not START_LETTER_RE.match(name):
        errors.append(f"{role} ({rtype}): must start with an ASCII letter.")
    elif rt_meta.get("noConsecutiveHyphens") and "--" in name:
        errors.append(f"{role} ({rtype}): must not contain consecutive hyphens '--'.")


def preview_caf_names(
    config_or_inputs: dict[str, Any],
    *,
    snapshot_path: Path = DEFAULT_NAMING_SNAPSHOT_PATH,
    strict: bool = False,
) -> dict[str, Any]:
    """Preview FederalAVD resource names offline and validate all Azure naming limits."""
    if not isinstance(config_or_inputs, dict):
        raise CafNamePreviewError("config_or_inputs must be a dict.")

    snapshot = _load_naming_snapshot(snapshot_path)
    warnings: list[str] = []
    errors: list[str] = []
    names: dict[str, str] = {}

    path = str(config_or_inputs.get("path") or "standard")
    if path not in ("poc", "standard", "automated"):
        raise CafNamePreviewError(f"Unsupported path {path!r}; expected 'poc', 'standard', or 'automated'.")

    cloud_raw = str(config_or_inputs.get("cloud") or "commercial")
    cloud_azure = _map_cloud(cloud_raw)
    default_loc = "usgovvirginia" if cloud_azure == "AzureUSGovernment" else "centralus"
    location = str(config_or_inputs.get("location") or default_loc).strip().lower()
    identifier = str(config_or_inputs.get("identifier") or "avd")
    vm_prefix = str(config_or_inputs.get("virtualMachineNamePrefix") or identifier)

    raw_naming = config_or_inputs.get("namingConvention") or {}
    if not isinstance(raw_naming, dict):
        raise CafNamePreviewError("namingConvention must be an object.")
    rg_overrides = config_or_inputs.get("resourceGroupOverrides") or {}
    if not isinstance(rg_overrides, dict):
        raise CafNamePreviewError("resourceGroupOverrides must be an object.")

    deploy_networking = bool(config_or_inputs.get("deployNetworking", path != "poc"))
    deploy_shared = bool(config_or_inputs.get("deploySharedServices", path != "poc"))
    deploy_fslogix = bool(config_or_inputs.get("deployFSLogixStorage", path in ("poc", "automated")))
    storage_backend = str(config_or_inputs.get("storageBackend") or "azureFiles")
    enable_monitoring = bool(config_or_inputs.get("enableMonitoring", path == "standard"))
    reuse_kv = bool(config_or_inputs.get("reuseExistingKeyVault", False))
    reuse_la = bool(config_or_inputs.get("reuseExistingLogAnalyticsWorkspace", False))
    deploy_image_mgmt = bool(config_or_inputs.get("deployImageManagement", False))

    raw_shc = config_or_inputs.get("sessionHostCount")
    if raw_shc is None:
        session_host_count = 2 if (path == "poc" and deploy_fslogix) else 1
    else:
        if isinstance(raw_shc, bool) or not isinstance(raw_shc, int) or raw_shc < 1 or raw_shc > 500:
            raise CafNamePreviewError("sessionHostCount must be an integer 1..500.")
        session_host_count = raw_shc

    conv = _resolve_convention(raw_naming, snapshot)
    default_conv = _resolve_convention({}, snapshot)
    base_loc_abbr = _region_abbreviation(location, cloud_azure, snapshot, warnings)
    loc_abbr = conv["locationAbbreviation"] or base_loc_abbr
    vms_loc_abbr = conv["vmsLocationAbbreviation"] or base_loc_abbr
    cp_loc_abbr = conv["cpLocationAbbreviation"] or base_loc_abbr

    def record(role: str, rtype: str, value: str) -> None:
        names[role] = value
        _validate_resource_name(role, rtype, value, snapshot, errors)

    if path == "poc":
        if raw_naming:
            warnings.append("hostpoolPoc ignores namingConvention; preview uses FederalAVD defaults.")
        if rg_overrides:
            warnings.append("hostpoolPoc ignores resourceGroupOverrides; preview uses FederalAVD defaults.")
        hp_base = identifier.lower()
        poc_loc = base_loc_abbr

        record("consolidatedResourceGroup", "resourceGroups", _resource_name(default_conv, "consolidatedResourceGroup", poc_loc, hp_base, "", snapshot))
        record("pocVirtualNetwork", "virtualNetworks", _resource_name(default_conv, "pocVirtualNetwork", poc_loc, hp_base, "", snapshot))
        record("pocHostsSubnet", "subnets", _resource_name(default_conv, "pocHostsSubnet", poc_loc, hp_base, "", snapshot))
        record("pocNatGateway", "natGateways", _resource_name(default_conv, "pocNatGateway", poc_loc, hp_base, "", snapshot))
        record("pocPublicIP", "publicIPAddresses", _resource_name(default_conv, "pocPublicIP", poc_loc, hp_base, "", snapshot))
        record("pocSecurityGroup", "networkSecurityGroups", _resource_name(default_conv, "pocSecurityGroup", poc_loc, hp_base, "", snapshot))
        record("hostWorkspace", "workspaces", _resource_name(default_conv, "hostWorkspace", poc_loc, hp_base, "", snapshot))
        record("hostPool", "hostPools", _resource_name(default_conv, "hostPool", poc_loc, hp_base, "", snapshot))
        record("desktopApplicationGroup", "desktopApplicationGroups", _resource_name(default_conv, "desktopApplicationGroup", poc_loc, hp_base, "", snapshot))

        if enable_monitoring:
            record("logAnalyticsWorkspace", "logAnalyticsWorkspaces", _resource_name(default_conv, "logAnalyticsWorkspace", poc_loc, hp_base, "", snapshot))
            record("dataCollectionEndpoint", "dataCollectionEndpoints", _resource_name(default_conv, "dataCollectionEndpoint", poc_loc, hp_base, "", snapshot))
        if deploy_fslogix:
            fsl_prefix = f"fslpc{UNIQUE_PLACEHOLDER}"
            record("fslogixProfileStorageAccount", "storageAccounts", f"{fsl_prefix}01")
    else:
        if deploy_networking:
            net_loc = conv["locationAbbreviation"] or vms_loc_abbr
            record("networkNatGateway", "natGateways", _resource_name(conv, "networkNatGateway", net_loc, "", "", snapshot))
            record("networkPublicIP", "publicIPAddresses", _resource_name(conv, "networkPublicIP", net_loc, "", "", snapshot))
            record("networkRouteTable", "routeTables", _resource_name(conv, "networkRouteTable", net_loc, "", "", snapshot))
            record("networkSecurityGroup", "networkSecurityGroups", _resource_name(conv, "networkSecurityGroup", net_loc, "", "", snapshot))
            if rg_overrides.get("vnetResourceGroupName"):
                record("vnetResourceGroup", "resourceGroups", str(rg_overrides["vnetResourceGroupName"]))
            if rg_overrides.get("privateDNSZonesResourceGroupName"):
                record("privateDNSZonesResourceGroup", "resourceGroups", str(rg_overrides["privateDNSZonesResourceGroupName"]))

        if deploy_shared:
            consolidated_rg = str(rg_overrides.get("consolidatedResourceGroupName") or "")
            ops_rg = consolidated_rg or _resource_name(conv, "operationsResourceGroup", loc_abbr, "", "", snapshot)
            mon_rg = consolidated_rg or _resource_name(conv, "monitoringResourceGroup", loc_abbr, "", "", snapshot)
            cp_rg = consolidated_rg or str(rg_overrides.get("avdControlPlaneResourceGroupNameOverride") or "") or _resource_name(conv, "controlPlaneResourceGroup", loc_abbr, "", "", snapshot)
            gf_rg = str(rg_overrides.get("globalFeedResourceGroupNameOverride") or "") or _resource_name(conv, "globalFeedResourceGroup", "", "", "", snapshot)
            record("operationsResourceGroup", "resourceGroups", ops_rg)
            record("monitoringResourceGroup", "resourceGroups", mon_rg)
            record("sharedControlPlaneResourceGroup", "resourceGroups", cp_rg)
            record("globalFeedResourceGroup", "resourceGroups", gf_rg)
            record("avdWorkspace", "workspaces", _resource_name(conv, "workspace", loc_abbr, "", "", snapshot))
            record("globalFeedWorkspace", "workspaces", _resource_name(conv, "globalFeedWorkspace", "", "", "", snapshot))
            if not reuse_kv:
                record("sharedKeyVault", "keyVaults", _avd_key_vault_name(conv, loc_abbr, UNIQUE_PLACEHOLDER, snapshot))
            if enable_monitoring and not reuse_la:
                record("logAnalyticsWorkspace", "logAnalyticsWorkspaces", _resource_name(conv, "logAnalyticsWorkspace", loc_abbr, "", "", snapshot))
                record("dataCollectionEndpoint", "dataCollectionEndpoints", _resource_name(conv, "dataCollectionEndpoint", loc_abbr, "", "", snapshot))
            if deploy_fslogix:
                record("filesBackupVault", "recoveryServicesVaults", _resource_name(conv, "filesBackupVault", loc_abbr, "", "", snapshot))

        record("hostsResourceGroup", "resourceGroups", _resource_name(conv, "hostsResourceGroup", vms_loc_abbr, identifier, "", snapshot))
        hp_cp_rg = str(rg_overrides.get("avdControlPlaneResourceGroupNameOverride") or "") or _resource_name(conv, "controlPlaneResourceGroup", cp_loc_abbr, identifier, "", snapshot)
        record("controlPlaneResourceGroup", "resourceGroups", hp_cp_rg)
        record("hostPool", "hostPools", _resource_name(conv, "hostPool", cp_loc_abbr, identifier, "", snapshot))
        record("hostWorkspace", "workspaces", _resource_name(conv, "hostWorkspace", cp_loc_abbr, identifier, "", snapshot))
        record("desktopApplicationGroup", "desktopApplicationGroups", _resource_name(conv, "desktopApplicationGroup", cp_loc_abbr, identifier, "", snapshot))
        record("scalingPlan", "scalingPlans", _resource_name(conv, "scalingPlan", cp_loc_abbr, identifier, "", snapshot))
        record("vmBackupVault", "recoveryServicesVaults", _resource_name(conv, "vmBackupVault", vms_loc_abbr, identifier, "", snapshot))
        record("availabilitySet", "availabilitySets", _resource_name(conv, "availabilitySet", vms_loc_abbr, identifier, "", snapshot))
        record("diskAccess", "diskAccesses", _resource_name(conv, "diskAccess", vms_loc_abbr, identifier, "", snapshot))

        if path == "automated" or config_or_inputs.get("deployAutomation"):
            record("alertsAutomation", "automationAccounts", _resource_name(conv, "alertsAutomation", vms_loc_abbr, identifier, "", snapshot))

        if deploy_fslogix:
            record("storageResourceGroup", "resourceGroups", _resource_name(conv, "storageResourceGroup", vms_loc_abbr, identifier, "", snapshot))
            if storage_backend == "anf":
                record("netAppAccount", "netAppAccounts", _resource_name(conv, "netAppAccount", vms_loc_abbr, identifier, "", snapshot))
                record("netAppCapacityPool", "netAppCapacityPools", _resource_name(conv, "netAppCapacityPool", vms_loc_abbr, identifier, "", snapshot))
            else:
                prof_raw = conv["fslogixProfileStoragePrefix"]
                if prof_raw:
                    if "-" in prof_raw:
                        warnings.append("fslogixProfileStoragePrefix hyphens are stripped for Azure storage account naming.")
                    prof_clean = prof_raw.replace("-", "").lower()
                    if not STORAGE_PREFIX_RE.match(prof_clean):
                        errors.append("fslogixProfileStoragePrefix: must contain only lowercase [a-z0-9].")
                    if len(prof_clean) > 13:
                        errors.append(f"fslogixProfileStoragePrefix: length {len(prof_clean)} exceeds limit 13.")
                    prof_prefix = prof_clean[:13]
                else:
                    prof_prefix = f"fslpc{UNIQUE_PLACEHOLDER}"
                record("fslogixProfileStorageAccount", "storageAccounts", f"{prof_prefix}01")

                off_raw = conv["fslogixOfficeStoragePrefix"]
                if off_raw:
                    if "-" in off_raw:
                        warnings.append("fslogixOfficeStoragePrefix hyphens are stripped for Azure storage account naming.")
                    off_clean = off_raw.replace("-", "").lower()
                    if not STORAGE_PREFIX_RE.match(off_clean):
                        errors.append("fslogixOfficeStoragePrefix: must contain only lowercase [a-z0-9].")
                    if len(off_clean) > 13:
                        errors.append(f"fslogixOfficeStoragePrefix: length {len(off_clean)} exceeds limit 13.")
                    off_prefix = off_clean[:13]
                    record("fslogixOfficeStorageAccount", "storageAccounts", f"{off_prefix}01")

        # Validate keyVaultNameOverride even when sharedServices is disabled or KV reused.
        if conv["keyVaultNameOverride"] and "sharedKeyVault" not in names:
            record("keyVaultNameOverride", "keyVaults", conv["keyVaultNameOverride"])

        # Preview image management resources if requested or configured.
        img_prefix = conv["imageManagementStoragePrefix"]
        if deploy_image_mgmt or img_prefix or "computeGalleries" in (raw_naming.get("resourceTypeCodes") or {}):
            img_id = snapshot["identifiers"]["imageManagement"]
            record("imageManagementResourceGroup", "resourceGroups", _resource_name(conv, "imageManagementResourceGroup", loc_abbr, img_id, "", snapshot))
            record("imageGallery", "computeGalleries", _resource_name(conv, "imageGallery", loc_abbr, img_id, "", snapshot))
            if img_prefix:
                if len(img_prefix) > 5 or not STORAGE_PREFIX_RE.match(img_prefix):
                    errors.append("imageManagementStoragePrefix: must be 1..5 lowercase [a-z0-9] chars.")
                if len(loc_abbr) > 4:
                    errors.append(f"imageManagementStoragePrefix: location abbreviation length {len(loc_abbr)} exceeds limit 4.")
                img_art = f"{img_prefix}imgassets{UNIQUE_PLACEHOLDER}{loc_abbr}"
                img_log = f"{img_prefix}imglogs{UNIQUE_PLACEHOLDER}{loc_abbr}"
            else:
                sa_code = conv["resourceTypeCodes"]["storageAccounts"].lower()
                if _resource_type_first(conv):
                    img_art = f"{sa_code}imgassets{UNIQUE_PLACEHOLDER}{loc_abbr}"
                    img_log = f"{sa_code}imglogs{UNIQUE_PLACEHOLDER}{loc_abbr}"
                else:
                    img_art = f"imgassets{UNIQUE_PLACEHOLDER}{loc_abbr}{sa_code}"
                    img_log = f"imglogs{UNIQUE_PLACEHOLDER}{loc_abbr}{sa_code}"
            record("imageArtifactsStorageAccount", "storageAccounts", img_art)
            record("imageLogsStorageAccount", "storageAccounts", img_log)

    # Session host VM NetBIOS naming (<= 15 chars, tightened dynamically by sessionHostCount digit width).
    digit_width = len(str(session_host_count))
    base_prefix_cap = 10 if path == "automated" else 14
    dynamic_prefix_cap = min(base_prefix_cap, 15 - digit_width)
    if dynamic_prefix_cap < base_prefix_cap:
        warnings.append(
            f"sessionHostCount={session_host_count} ({digit_width} digits) tightens max virtualMachineNamePrefix from {base_prefix_cap} to {dynamic_prefix_cap}."
        )
    if len(vm_prefix) > dynamic_prefix_cap:
        errors.append(
            f"virtualMachineNamePrefix length {len(vm_prefix)} exceeds effective NetBIOS limit {dynamic_prefix_cap} for path={path!r} and sessionHostCount={session_host_count}."
        )

    sh_sample = f"{vm_prefix}{'0' * digit_width}"
    vm_conv_override = conv["virtualMachineNameConvOverride"] if path != "poc" else ""
    if vm_conv_override:
        if "SHNAME" not in vm_conv_override:
            errors.append("virtualMachineNameConvOverride must contain 'SHNAME' placeholder.")
            vm_sample = vm_conv_override
        else:
            vm_sample = vm_conv_override.replace("SHNAME", sh_sample)
    else:
        vm_sample = sh_sample

    names["sessionHostVm"] = vm_sample
    if len(vm_sample) > 15:
        errors.append(f"sessionHostVm (NetBIOS): length {len(vm_sample)} exceeds Windows NetBIOS limit 15.")
    if not VM_NETBIOS_RE.match(vm_sample):
        errors.append("sessionHostVm (NetBIOS): must match ^[a-zA-Z0-9][a-zA-Z0-9-]{{0,13}}[a-zA-Z0-9]$ with no trailing hyphen.")
    if vm_sample.isdigit():
        errors.append("sessionHostVm (NetBIOS): must not be all digits.")

    disk_conv = (conv["virtualMachineDiskNameConvOverride"] if path != "poc" else "") or snapshot["patterns"]["osDiskNamePattern"]
    disk_sample = disk_conv.replace("SHNAME", vm_sample)
    names["sessionHostOsDisk"] = disk_sample
    if not DISK_NIC_CONV_RE.match(disk_sample):
        errors.append("sessionHostOsDisk: must match ^[A-Za-z0-9._-]{1,80}$.")

    nic_conv = (conv["virtualMachineNicNameConvOverride"] if path != "poc" else "") or snapshot["patterns"]["nic"]
    nic_sample = nic_conv.replace("SHNAME", vm_sample)
    names["sessionHostNic"] = nic_sample
    if not DISK_NIC_CONV_RE.match(nic_sample):
        errors.append("sessionHostNic: must match ^[A-Za-z0-9._-]{1,80}$.")

    if strict and warnings:
        for w in warnings:
            errors.append(f"strict-naming: {w}")

    return {
        "schema": "caf-name-preview/v1",
        "federalAvdRef": snapshot["ref"],
        "path": path,
        "names": names,
        "warnings": warnings,
        "errors": errors,
        "ok": len(errors) == 0,
    }


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Offline Azure/FederalAVD CAF resource name previewer and length-limit validator."
    )
    parser.add_argument("--config", default=None, help="Path to deploy-config/v1 JSON file")
    parser.add_argument("--path", default="standard", choices=("poc", "standard", "automated"), help="Deployment path")
    parser.add_argument("--cloud", default="commercial", choices=("commercial", "usgov"), help="Target cloud")
    parser.add_argument("--location", default=None, help="Azure region")
    parser.add_argument("--identifier", default="avd", help="Resource identifier prefix")
    parser.add_argument("--vm-prefix", default=None, help="Session host VM name prefix")
    parser.add_argument("--session-host-count", type=int, default=None, help="Session host count (1..500)")
    parser.add_argument("--snapshot", default=str(DEFAULT_NAMING_SNAPSHOT_PATH), help="Path to federalavd-naming-snapshot.json")
    parser.add_argument("--strict", action="store_true", help="Treat naming warnings as errors")
    parser.add_argument("--json", dest="as_json", action="store_true", help="Emit JSON output")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)
    if args.config:
        cfg_inputs = json.loads(Path(args.config).read_text(encoding="utf-8"))
        if not isinstance(cfg_inputs, dict):
            raise CafNamePreviewError("--config file must contain a JSON object.")
    else:
        cfg_inputs = {
            "path": args.path,
            "cloud": args.cloud,
            "identifier": args.identifier,
            "virtualMachineNamePrefix": args.vm_prefix or args.identifier,
        }
        if args.location is not None:
            cfg_inputs["location"] = args.location
        if args.session_host_count is not None:
            cfg_inputs["sessionHostCount"] = args.session_host_count

    result = preview_caf_names(cfg_inputs, snapshot_path=Path(args.snapshot), strict=args.strict)
    if args.as_json:
        sys.stdout.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    else:
        sys.stdout.write(f"path={result['path']} ref={result['federalAvdRef']} ok={result['ok']}\n")
        for role in sorted(result["names"]):
            sys.stdout.write(f"  {role}: {result['names'][role]}\n")
        for w in result["warnings"]:
            sys.stdout.write(f"WARNING: {w}\n")
        for e in result["errors"]:
            sys.stdout.write(f"ERROR: {e}\n")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
