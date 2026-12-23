# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
"""Multi-workspace, multi-pool .bicepparam renderer for avd-landing-zone/bicep/main.bicep."""

from __future__ import annotations

import json
import pathlib
import re
from typing import Any

from avdmf.core.contracts import get_repo_root


# Parameters supported by avd-landing-zone/bicep/main.bicep beyond the legacy single-pool lz-parameters.json snapshot.
EXTENDED_MAIN_BICEP_PARAMS: dict[str, dict[str, Any]] = {
    "sessionHostImageId": {"type": "string"},
    "sessionHostGeneration": {"type": "string", "allowed": ["", "a", "b"]},
    "hostPoolStateTags": {"type": "object"},
    "profileBackupTier": {"type": "string", "allowed": ["Snapshot", "Vaulted"]},
    "deployJumpbox": {"type": "bool"},
    "jumpboxSubnetPrefix": {"type": "string"},
    "jumpboxOs": {"type": "string", "allowed": ["Linux", "Windows"]},
    "jumpboxVmSize": {"type": "string"},
    "jumpboxAutoShutdownTime": {"type": "string"},
    "jumpboxKeepRunningUntil": {"type": "string"},
    "jumpboxExists": {"type": "bool"},
    "jumpboxAdminPassword": {"type": "string", "secure": True},
    "recoveryLocation": {"type": "string"},
    "topology": {"type": "object"},
}


def compute_stamp_network_slices(stamp_index: int) -> dict[str, str]:
    """Compute non-overlapping /22 spoke VNet and subnet CIDR slices for 1-based ``stamp_index``."""
    oct_a = 10
    oct_b = 100 + ((stamp_index - 1) * 4) // 256
    base_third = ((stamp_index - 1) * 4) % 256
    pe_third = base_third + 2
    return {
        "spokeAddressPrefix": f"{oct_a}.{oct_b}.{base_third}.0/22",
        "sessionHostSubnetPrefix": f"{oct_a}.{oct_b}.{base_third}.0/23",
        "privateEndpointSubnetPrefix": f"{oct_a}.{oct_b}.{pe_third}.0/27",
        "jumpboxSubnetPrefix": f"{oct_a}.{oct_b}.{pe_third}.32/28",
        "imageBuildSubnetPrefix": f"{oct_a}.{oct_b}.{pe_third}.128/27",
        "imageBuildAciSubnetPrefix": f"{oct_a}.{oct_b}.{pe_third}.160/27",
    }


def _to_bicep_literal(value: Any, indent: int = 0) -> str:
    """Format a Python value as a Bicep ``.bicepparam`` literal."""
    pad = "  " * indent
    inner_pad = "  " * (indent + 1)

    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return str(int(round(value)))
    if isinstance(value, str):
        escaped = value.replace("\\", "\\\\").replace("'", "\\'")
        return f"'{escaped}'"
    if isinstance(value, list):
        if not value:
            return "[]"
        lines = ["["]
        for item in value:
            lines.append(f"{inner_pad}{_to_bicep_literal(item, indent + 1)}")
        lines.append(f"{pad}]")
        return "\n".join(lines)
    if isinstance(value, dict):
        if not value:
            return "{}"
        lines = ["{"]
        for k, v in value.items():
            key_str = k if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", str(k)) else f"'{k}'"
            lines.append(f"{inner_pad}{key_str}: {_to_bicep_literal(v, indent + 1)}")
        lines.append(f"{pad}}}")
        return "\n".join(lines)
    return "''"


def build_stamp_lz_parameters(
    stamp: dict[str, Any],
    *,
    stamp_index: int,
    engagement_id: str,
    telemetry_tier: str,
    vault_stamp_binding: dict[str, Any],
    scaling_time_zone: str = "Central Standard Time",
) -> dict[str, Any]:
    """Build the parameter dictionary targeting ``avd-landing-zone/bicep/main.bicep`` for one ``stamp``."""
    raw_prefix = str(vault_stamp_binding.get("namePrefix") or f"avdz{stamp_index:02d}").lower()
    clean_prefix = re.sub(r"[^a-z0-9]", "", raw_prefix)[:8]
    if len(clean_prefix) < 2:
        clean_prefix = f"avdz{stamp_index:02d}"

    env_name = str(vault_stamp_binding.get("environmentName", "prod"))
    if env_name not in ("dev", "test", "prod"):
        env_name = "prod"

    cidrs = compute_stamp_network_slices(stamp_index)
    cidrs.update(vault_stamp_binding.get("networkCidrs", {}))

    users_group_id = str(vault_stamp_binding["avdUsersGroupObjectId"])
    admins_group_id = str(vault_stamp_binding["avdAdminsGroupObjectId"])
    sp_object_id = str(vault_stamp_binding["avdServicePrincipalObjectId"])
    pool_group_map: dict[str, str] = dict(vault_stamp_binding.get("poolUsersGroupObjectIds", {}))

    host_pools = stamp["hostPools"]
    profile_shares = stamp["profileShares"]
    primary_pool = host_pools[0]
    primary_share = profile_shares[0]

    # Build multi-pool, multi-app-group, multi-workspace topology object for main.bicep
    topo_workspaces: list[dict[str, Any]] = [
        {
            "name": f"ws-{stamp['id']}",
            "friendlyName": f"AVD Workspace ({stamp['region']})",
            "publicNetworkAccess": "Enabled",
            "enableFeedPrivateEndpoint": False,
            "enableGlobalPrivateEndpoint": False,
        }
    ]
    topo_host_pools: list[dict[str, Any]] = []
    topo_app_groups: list[dict[str, Any]] = []

    for p_idx, hp in enumerate(host_pools, start=1):
        pool_id = hp["id"]
        hp_type = hp["type"]
        ag_type = hp["appGroup"]
        pref_ag = "RailApplications" if ag_type == "RemoteApp" else "Desktop"
        lb_type = "Persistent" if hp_type == "Personal" else "BreadthFirst"
        pool_name = f"{pool_id}-{hp['personaId']}"[:24].strip("-")
        sh_prefix = re.sub(r"[^a-z0-9]", "", f"{clean_prefix}p{p_idx}sh")[:11]

        topo_host_pools.append(
            {
                "name": pool_name,
                "friendlyName": f"{hp['personaId']} ({pool_id})",
                "hostPoolType": hp_type,
                "personalDesktopAssignmentType": "Automatic",
                "loadBalancerType": lb_type,
                "preferredAppGroupType": pref_ag,
                "maxSessionLimit": int(hp["maxSessions"]),
                "sessionHostCount": min(200, int(hp["hosts"])),
                "sessionHostVmSize": hp["vmSize"],
                "sessionHostNamePrefix": sh_prefix,
                "startVmOnConnect": True,
                "scalingTimeZone": scaling_time_zone,
                "deployScalingPlan": hp_type == "Pooled",
                "enablePrivateEndpoint": True,
                "publicNetworkAccess": "EnabledForClientsOnly",
            }
        )

        ag_suffix = "remoteapp" if ag_type == "RemoteApp" else "desktop"
        topo_app_groups.append(
            {
                "name": f"{pool_id}-{ag_suffix}",
                "friendlyName": f"{hp['personaId']} {ag_type}",
                "applicationGroupType": ag_type,
                "hostPoolName": pool_name,
                "workspaceName": topo_workspaces[0]["name"],
                "usersGroupObjectId": pool_group_map.get(pool_id, users_group_id),
            }
        )

    connectivity_mode = stamp["networkMode"]
    params: dict[str, Any] = {
        "namePrefix": clean_prefix,
        "environmentName": env_name,
        "location": stamp["region"],
        "tags": {
            "avdbrain-engagement": engagement_id,
            "avdbrain-tier": telemetry_tier,
            "avdmf-stamp": stamp["id"],
        },
        "avdUsersGroupObjectId": users_group_id,
        "avdAdminsGroupObjectId": admins_group_id,
        "avdServicePrincipalObjectId": sp_object_id,
        "enrollInIntune": True,
        "connectivityMode": connectivity_mode,
        "spokeAddressPrefix": cidrs["spokeAddressPrefix"],
        "sessionHostSubnetPrefix": cidrs["sessionHostSubnetPrefix"],
        "privateEndpointSubnetPrefix": cidrs["privateEndpointSubnetPrefix"],
        "deployImageBuildSubnets": False,
        "hubVnetResourceId": str(vault_stamp_binding.get("hubVnetResourceId", "")) if connectivity_mode == "HubPeered" else "",
        "createHubToSpokePeering": connectivity_mode == "HubPeered",
        "hubFirewallPrivateIp": str(vault_stamp_binding.get("hubFirewallPrivateIp", "")) if connectivity_mode == "HubPeered" else "",
        "dnsServers": list(vault_stamp_binding.get("dnsServers", [])) if connectivity_mode == "HubPeered" else [],
        "centralPrivateDnsZoneResourceIds": dict(vault_stamp_binding.get("centralPrivateDnsZoneResourceIds", {}))
        if connectivity_mode == "HubPeered"
        else {},
        "enableAvdPrivateLink": True,
        "sessionHostCount": min(200, int(primary_pool["hosts"])),
        "sessionHostVmSize": primary_pool["vmSize"],
        "maxSessionLimit": int(primary_pool["maxSessions"]),
        "encryptionAtHost": True,
        "validationEnvironment": False,
        "profileStorageSku": "Premium_ZRS",
        "profileShareQuotaGiB": max(100, int(primary_share["quotaGiB"])),
        "fslogixProfileSizeMiB": 30720,
        "enableProfileBackup": True,
        "profileBackupRetentionDays": 30,
        "profileBackupTier": "Snapshot",
        "startVmOnConnect": True,
        "scalingTimeZone": scaling_time_zone,
        "logRetentionDays": 90,
        "enableAutoShutdown": True,
        "autoShutdownTime": "18:00" if primary_pool["type"] == "Personal" else "",
        "autoShutdownScheduleAction": "Stop",
        "autoShutdownBudgetAction": "None",
        "enableDefenderForCloud": True,
        "deploySubscriptionSettings": True,
        "enablePolicyGuardrails": True,
        "topology": {
            "privateLink": {
                "enableConnectionPrivateEndpoint": True,
                "enableFeedPrivateEndpoint": False,
                "enableGlobalPrivateEndpoint": False,
                "hostPoolPublicNetworkAccess": "EnabledForClientsOnly",
                "workspacePublicNetworkAccess": "Enabled",
            },
            "workspaces": topo_workspaces,
            "hostPools": topo_host_pools,
            "appGroups": topo_app_groups,
        },
    }
    return params


def render_stamp_bicepparam(
    params: dict[str, Any],
    *,
    bicep_template_path: str = "main.bicep",
) -> str:
    """Render a complete ``.bicepparam`` file for ``avd-landing-zone/bicep/main.bicep``."""
    lines = [
        "// Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.",
        "// Generated by avdmf bind for avd-landing-zone/bicep/main.bicep.",
        f"using '{bicep_template_path}'",
        "",
    ]
    for key, val in params.items():
        lines.append(f"param {key} = {_to_bicep_literal(val)}")
    lines.append(
        "param localAdminPassword = readEnvironmentVariable('AVD_LOCAL_ADMIN_PASSWORD', '')"
    )
    return "\n".join(lines) + "\n"


def load_lz_parameter_specs(repo_root: pathlib.Path | None = None) -> dict[str, dict[str, Any]]:
    """Load pinned ``lz-parameters.json`` merged with ``main.bicep`` extended topology parameters."""
    root = repo_root or get_repo_root()
    path = root / "contracts/pinned/avd-current-state/rebuild/lz-parameters.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    specs: dict[str, dict[str, Any]] = {}
    for p in data.get("parameters", []):
        specs[p["name"]] = dict(p)
    specs.update(EXTENDED_MAIN_BICEP_PARAMS)
    return specs


def validate_bicepparam_against_lz(
    bicepparam_text: str,
    params_dict: dict[str, Any] | None = None,
    *,
    repo_root: pathlib.Path | None = None,
) -> list[str]:
    """Validate a rendered ``.bicepparam`` file and its parameter dictionary against ``main.bicep`` rules."""
    errors: list[str] = []
    specs = load_lz_parameter_specs(repo_root=repo_root)

    if "using '" not in bicepparam_text:
        errors.append("Missing `using '<template>'` declaration in .bicepparam")

    declared_params = re.findall(r"^param\s+([A-Za-z0-9_]+)\s*=", bicepparam_text, flags=re.MULTILINE)
    if not declared_params:
        errors.append("No `param <name> = ...` declarations found in .bicepparam")

    for pname in declared_params:
        if pname not in specs:
            errors.append(f"Unknown parameter '{pname}' not present in avd-landing-zone/bicep/main.bicep")

    required_no_default = [
        name
        for name, meta in specs.items()
        if "default" not in meta and name not in EXTENDED_MAIN_BICEP_PARAMS
    ]
    for req_name in required_no_default:
        if req_name not in declared_params:
            errors.append(f"Missing required parameter '{req_name}' with no default in main.bicep")

    if "readEnvironmentVariable('AVD_LOCAL_ADMIN_PASSWORD'" not in bicepparam_text:
        errors.append("localAdminPassword must use readEnvironmentVariable('AVD_LOCAL_ADMIN_PASSWORD', '')")

    if params_dict is not None:
        prefix = str(params_dict.get("namePrefix", ""))
        if not re.match(r"^[a-z0-9]{2,8}$", prefix):
            errors.append(f"namePrefix '{prefix}' violates @minLength(2) @maxLength(8) lowercase alphanumeric rule")

        for pname, pval in params_dict.items():
            meta = specs.get(pname, {})
            allowed = meta.get("allowed")
            if allowed and pval not in allowed:
                errors.append(f"Parameter '{pname}' value '{pval}' not in allowed {allowed}")

        sh_count = int(params_dict.get("sessionHostCount", 0))
        if not (0 <= sh_count <= 200):
            errors.append(f"sessionHostCount {sh_count} outside @minValue(0) @maxValue(200)")

        quota = int(params_dict.get("profileShareQuotaGiB", 0))
        if quota < 100:
            errors.append(f"profileShareQuotaGiB {quota} below @minValue(100)")

        topo = params_dict.get("topology", {})
        for hp in topo.get("hostPools", []):
            if hp.get("hostPoolType") not in ("Pooled", "Personal"):
                errors.append(f"Invalid topology hostPoolType: {hp.get('hostPoolType')}")
            if hp.get("preferredAppGroupType") not in ("Desktop", "RailApplications", "None"):
                errors.append(f"Invalid topology preferredAppGroupType: {hp.get('preferredAppGroupType')}")
            if not (0 <= int(hp.get("sessionHostCount", 0)) <= 200):
                errors.append(f"Invalid topology sessionHostCount: {hp.get('sessionHostCount')}")
        for ag in topo.get("appGroups", []):
            if ag.get("applicationGroupType") not in ("Desktop", "RemoteApp"):
                errors.append(f"Invalid topology applicationGroupType: {ag.get('applicationGroupType')}")

    return errors
