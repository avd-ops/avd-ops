# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
"""Synthetic estate generator for offline testing across 3 archetypes and 3 telemetry tiers."""

from __future__ import annotations

import hashlib
import json
import pathlib
from typing import Any

from avdmf.core.contracts import validate_contract

ARCHETYPES = ("small-avd", "hybrid-rds-vdi", "enterprise-scale")
ALL_ARCHETYPES = ARCHETYPES + ("multicloud-hybrid",)
TELEMETRY_TIERS = ("tier-1-config", "tier-2-insights", "tier-3-external")

HOURLY_OFFICE_CURVE: list[float] = [
    0.02, 0.01, 0.01, 0.01, 0.02, 0.05, 0.15, 0.45,
    0.82, 0.95, 1.00, 0.96, 0.85, 0.94, 0.98, 0.92,
    0.75, 0.40, 0.18, 0.08, 0.05, 0.03, 0.02, 0.02,
]


def _pseudonym(prefix: str, seed: int, label: str) -> str:
    digest = hashlib.sha256(f"synthetic:{seed}:{prefix}:{label}".encode("utf-8")).hexdigest()[:8]
    return f"{prefix}-{digest}"


def generate_synthetic_estate(
    output_dir: pathlib.Path,
    *,
    archetype: str = "small-avd",
    telemetry_tier: str = "tier-3-external",
    seed: int = 42,
) -> dict[str, pathlib.Path]:
    """Generate a deterministic, schema-validated synthetic estate in ``output_dir``."""
    if archetype not in ALL_ARCHETYPES:
        raise ValueError(f"Unknown archetype '{archetype}'. Must be one of {ALL_ARCHETYPES}.")
    if telemetry_tier not in TELEMETRY_TIERS:
        raise ValueError(f"Unknown telemetry_tier '{telemetry_tier}'. Must be one of {TELEMETRY_TIERS}.")

    output_dir.mkdir(parents=True, exist_ok=True)
    estate_id = _pseudonym("est", seed, archetype)
    generated_utc = "2026-10-27T12:00:00Z"

    if archetype == "small-avd":
        regions = ["eastus2"]
        existing_hub = "none"
        identity_constraints = "entra-only"
        pool_specs = [
            {
                "id": _pseudonym("hp", seed, "pool-1"),
                "platform": "avd",
                "location": "eastus2",
                "poolKind": "Pooled",
                "deliveryKind": "Desktop",
                "identityMode": "entra-only",
                "onPremisesSidSynced": True,
                "profileFormat": "fslogix-vhdx",
                "oneDriveKfmEnabled": True,
                "sessionHostCount": 12,
                "assignedUserCount": 150,
                "publishedAppCount": 6,
                "compatibleWithLandingZoneInPlace": True,
                "vmSize": "Standard_E8as_v5",
                "maxSessionLimit": 16,
                "apps": ["microsoft-365-apps", "microsoft-teams", "microsoft-edge"],
                "cpuP50": 0.35,
                "cpuP95": 0.85,
                "memP50": 2.4,
                "memP95": 4.2,
                "profileGiBP95": 12.0,
                "gpuRequired": False,
                "needsLocalAdmin": False,
                "deps": ["dep-01"],
            }
        ]
    elif archetype == "hybrid-rds-vdi":
        regions = ["eastus2", "centralus"]
        existing_hub = "azure-hub"
        identity_constraints = "entra-only"
        pool_specs = [
            {
                "id": _pseudonym("hp", seed, "avd-legacy"),
                "platform": "avd",
                "location": "eastus2",
                "poolKind": "Pooled",
                "deliveryKind": "Desktop",
                "identityMode": "ad-ds",
                "onPremisesSidSynced": True,
                "profileFormat": "fslogix-vhdx",
                "oneDriveKfmEnabled": False,
                "sessionHostCount": 45,
                "assignedUserCount": 800,
                "publishedAppCount": 14,
                "compatibleWithLandingZoneInPlace": False,
                "vmSize": "Standard_D8s_v5",
                "maxSessionLimit": 20,
                "apps": ["microsoft-365-apps", "microsoft-teams", "adobe-acrobat-reader"],
                "cpuP50": 0.45,
                "cpuP95": 1.10,
                "memP50": 3.0,
                "memP95": 5.5,
                "profileGiBP95": 18.5,
                "gpuRequired": False,
                "needsLocalAdmin": False,
                "deps": ["dep-01", "dep-02"],
            },
            {
                "id": _pseudonym("src", seed, "rds-farm-1"),
                "platform": "rds",
                "location": "on-premises",
                "poolKind": "Pooled",
                "deliveryKind": "RemoteApp",
                "identityMode": "ad-ds",
                "onPremisesSidSynced": True,
                "profileFormat": "rds-upd",
                "oneDriveKfmEnabled": False,
                "sessionHostCount": 60,
                "assignedUserCount": 1100,
                "publishedAppCount": 22,
                "compatibleWithLandingZoneInPlace": False,
                "vmSize": "Standard_E8as_v5",
                "maxSessionLimit": 24,
                "apps": ["microsoft-365-apps", "sap-gui"],
                "cpuP50": 0.25,
                "cpuP95": 0.60,
                "memP50": 1.8,
                "memP95": 3.2,
                "profileGiBP95": 8.0,
                "gpuRequired": False,
                "needsLocalAdmin": False,
                "deps": ["dep-02"],
            },
            {
                "id": _pseudonym("src", seed, "vdi-devs"),
                "platform": "third-party-vdi",
                "location": "on-premises",
                "poolKind": "Personal",
                "deliveryKind": "Desktop",
                "identityMode": "ad-ds",
                "onPremisesSidSynced": True,
                "profileFormat": "vdi-container",
                "oneDriveKfmEnabled": True,
                "sessionHostCount": 600,
                "assignedUserCount": 600,
                "publishedAppCount": 35,
                "compatibleWithLandingZoneInPlace": False,
                "vmSize": "Standard_D4s_v5",
                "maxSessionLimit": 1,
                "apps": ["visual-studio-code", "git", "microsoft-teams"],
                "cpuP50": 1.20,
                "cpuP95": 3.10,
                "memP50": 7.5,
                "memP95": 13.5,
                "profileGiBP95": 25.0,
                "gpuRequired": False,
                "needsLocalAdmin": True,
                "deps": ["dep-03"],
            },
        ]
    elif archetype == "multicloud-hybrid":
        regions = ["eastus2", "centralus"]
        existing_hub = "azure-hub"
        identity_constraints = "entra-only"
        pool_specs = [
            {
                "id": _pseudonym("src", seed, "aws-appstream-fin"),
                "platform": "aws-appstream",
                "location": "eastus2",
                "poolKind": "Pooled",
                "deliveryKind": "RemoteApp",
                "identityMode": "hybrid-entra",
                "onPremisesSidSynced": True,
                "profileFormat": "aws-s3-appstream",
                "oneDriveKfmEnabled": False,
                "sessionHostCount": 20,
                "assignedUserCount": 300,
                "publishedAppCount": 14,
                "compatibleWithLandingZoneInPlace": False,
                "vmSize": "Standard_E8as_v5",
                "maxSessionLimit": 16,
                "apps": ["microsoft-365-apps", "sap-gui"],
                "cpuP50": 0.35,
                "cpuP95": 0.75,
                "memP50": 2.2,
                "memP95": 3.8,
                "profileGiBP95": 10.0,
                "gpuRequired": False,
                "needsLocalAdmin": False,
                "deps": ["dep-01"],
            },
            {
                "id": _pseudonym("src", seed, "vsphere-plant-hci"),
                "platform": "vsphere-rvtools",
                "location": "on-premises",
                "poolKind": "Pooled",
                "deliveryKind": "Desktop",
                "identityMode": "ad-ds",
                "onPremisesSidSynced": True,
                "profileFormat": "onprem-smb-share",
                "oneDriveKfmEnabled": False,
                "sessionHostCount": 16,
                "assignedUserCount": 160,
                "publishedAppCount": 8,
                "compatibleWithLandingZoneInPlace": False,
                "onPremDataSovereigntyRequired": True,
                "localHardwareLatencyMsP95": 3.8,
                "vmSize": "Standard_E8as_v5",
                "maxSessionLimit": 12,
                "apps": ["microsoft-edge", "microsoft-365-apps"],
                "cpuP50": 0.40,
                "cpuP95": 0.90,
                "memP50": 2.5,
                "memP95": 4.5,
                "profileGiBP95": 12.0,
                "gpuRequired": False,
                "needsLocalAdmin": False,
                "deps": ["dep-02"],
            },
            {
                "id": _pseudonym("src", seed, "rds-legacy-adds"),
                "platform": "rds",
                "location": "on-premises",
                "poolKind": "Pooled",
                "deliveryKind": "Desktop",
                "identityMode": "ad-ds",
                "onPremisesSidSynced": False,
                "profileFormat": "fslogix-vhdx",
                "oneDriveKfmEnabled": False,
                "requiresAdDs": True,
                "sessionHostCount": 18,
                "assignedUserCount": 220,
                "publishedAppCount": 15,
                "compatibleWithLandingZoneInPlace": False,
                "vmSize": "Standard_E8as_v5",
                "maxSessionLimit": 14,
                "apps": ["microsoft-365-apps", "adobe-acrobat-reader"],
                "cpuP50": 0.42,
                "cpuP95": 0.95,
                "memP50": 2.8,
                "memP95": 5.0,
                "profileGiBP95": 15.0,
                "gpuRequired": False,
                "needsLocalAdmin": False,
                "deps": ["dep-03"],
            },
            {
                "id": _pseudonym("src", seed, "aws-workspaces-exec"),
                "platform": "aws-workspaces",
                "location": "eastus2",
                "poolKind": "Personal",
                "deliveryKind": "Desktop",
                "identityMode": "entra-only",
                "onPremisesSidSynced": True,
                "profileFormat": "aws-fsx-smb",
                "oneDriveKfmEnabled": True,
                "sessionHostCount": 80,
                "assignedUserCount": 80,
                "publishedAppCount": 12,
                "compatibleWithLandingZoneInPlace": False,
                "vmSize": "Standard_D4s_v5",
                "maxSessionLimit": 1,
                "apps": ["microsoft-365-apps", "microsoft-teams", "microsoft-edge"],
                "cpuP50": 0.50,
                "cpuP95": 1.40,
                "memP50": 4.0,
                "memP95": 7.2,
                "profileGiBP95": 14.0,
                "gpuRequired": False,
                "needsLocalAdmin": False,
                "deps": ["dep-04"],
            },
        ]
    else:  # enterprise-scale (25,000 users)
        regions = ["eastus2", "westus3"]
        existing_hub = "azure-hub"
        identity_constraints = "entra-only"
        pool_specs = []
        persona_templates = [
            ("task", "avd", "eastus2", "Pooled", "Desktop", "fslogix-vhdx", True, 4500, 250, 0.25, 0.55, 1.5, 2.8, 6.0, False, False, ["microsoft-edge", "microsoft-teams"]),
            ("knowledge-east-1", "avd", "eastus2", "Pooled", "Desktop", "fslogix-vhdx", False, 6000, 400, 0.45, 0.95, 2.8, 5.2, 16.0, False, False, ["microsoft-365-apps", "microsoft-teams"]),
            ("knowledge-east-2", "rds", "on-premises", "Pooled", "Desktop", "rds-upd", False, 4500, 300, 0.40, 0.90, 2.6, 4.8, 14.0, False, False, ["microsoft-365-apps", "sap-gui"]),
            ("knowledge-west-1", "third-party-vdi", "on-premises", "Pooled", "Desktop", "vdi-container", False, 5500, 380, 0.42, 0.92, 2.7, 5.0, 15.0, False, False, ["microsoft-365-apps", "microsoft-teams"]),
            ("remoteapp-fin", "rds", "on-premises", "Pooled", "RemoteApp", "fslogix-vhdx", True, 2500, 140, 0.30, 0.70, 2.0, 3.6, 9.0, False, False, ["sap-gui", "microsoft-365-apps"]),
            ("developers", "third-party-vdi", "on-premises", "Personal", "Desktop", "vdi-container", True, 1500, 1500, 1.30, 3.20, 8.0, 14.0, 28.0, False, True, ["visual-studio-code", "git"]),
            ("graphics", "third-party-vdi", "on-premises", "Pooled", "Desktop", "fslogix-vhdx", False, 500, 80, 1.50, 3.60, 10.0, 22.0, 35.0, True, False, ["autocad", "microsoft-teams"]),
        ]
        for idx, (label, plat, loc, pkind, dkind, pfmt, kfm, ucount, hcount, cp50, cp95, mp50, mp95, prof, gpu, admin, apps) in enumerate(persona_templates, start=1):
            prefix = "hp" if plat == "avd" else "src"
            pool_specs.append({
                "id": _pseudonym(prefix, seed, label),
                "platform": plat,
                "location": loc,
                "poolKind": pkind,
                "deliveryKind": dkind,
                "identityMode": "ad-ds" if plat != "avd" else "hybrid-entra",
                "onPremisesSidSynced": True,
                "profileFormat": pfmt,
                "oneDriveKfmEnabled": kfm,
                "sessionHostCount": hcount,
                "assignedUserCount": ucount,
                "publishedAppCount": len(apps) + 4,
                "compatibleWithLandingZoneInPlace": False,
                "vmSize": "Standard_E8as_v5" if pkind == "Pooled" else "Standard_D4s_v5",
                "maxSessionLimit": 16 if pkind == "Pooled" else 1,
                "apps": apps,
                "cpuP50": cp50,
                "cpuP95": cp95,
                "memP50": mp50,
                "memP95": mp95,
                "profileGiBP95": prof,
                "gpuRequired": gpu,
                "needsLocalAdmin": admin,
                "deps": [f"dep-0{(idx % 4) + 1}"],
            })

    # 1. C19 Intake (avd-intake/v1)
    intake: dict[str, Any] = {
        "schema": "avd-intake/v1",
        "estate": estate_id,
        "answeredOn": "2026-10-27",
        "residency": {
            "required": True,
            "regions": regions,
        },
        "preferredRegions": regions,
        "existingHub": existing_hub,
        "identityConstraints": identity_constraints,
        "workingHours": {
            "start": "08:00",
            "end": "18:00",
            "days": ["Mon", "Tue", "Wed", "Thu", "Fri"],
            "timeZone": "America/Chicago",
        },
        "hostSharing": "one-org-standard",
        "avdMfa": "required",
        "appDelivery": ["image", "app-attach"],
        "appCompatibility": "all-tested",
        "profileSolution": "fslogix",
        "extensions": {
            "avdmf": {
                "archetype": archetype,
                "maxUsersPerWave": 1000 if archetype == "enterprise-scale" else 250,
                "weeklyHelpDeskCapacity": 2500 if archetype == "enterprise-scale" else 500,
                "maintenanceWindowHours": 6,
                "profileBandwidthGiBPerHour": 250,
                "stampMaxUsers": 5000,
            }
        },
    }
    validate_contract(intake, "avd-intake/v1")

    # 2. C11 Current-state facts (avd-current-state-facts/v1)
    sub_id = _pseudonym("sub", seed, "primary")
    st_id = _pseudonym("st", seed, "profiles")
    avd_pools_c11 = []
    total_vms = 0
    vm_sizes_map: dict[str, int] = {}
    for p in pool_specs:
        if p["platform"] == "avd":
            total_vms += p["sessionHostCount"]
            vm_sizes_map[p["vmSize"]] = vm_sizes_map.get(p["vmSize"], 0) + p["sessionHostCount"]
            avd_pools_c11.append({
                "id": p["id"],
                "region": p["location"] if p["location"] != "on-premises" else regions[0],
                "type": p["poolKind"],
                "loadBalancer": "BreadthFirst" if p["poolKind"] == "Pooled" else "Persistent",
                "preferredAppGroupType": "Desktop" if p["deliveryKind"] == "Desktop" else "RailApplications",
                "maxSessionLimit": p["maxSessionLimit"],
                "validationEnvironment": False,
                "startVmOnConnect": True,
                "entraSso": "enabled" if p["identityMode"] == "entra-only" else "disabled",
                "appGroups": {"Desktop": 1} if p["deliveryKind"] == "Desktop" else {"RemoteApp": 1},
                "sessionHosts": {
                    "total": p["sessionHostCount"],
                    "status": {"Available": p["sessionHostCount"]},
                    "allowNewSession": p["sessionHostCount"],
                    "sessions": int(p["assignedUserCount"] * 0.75),
                    "trustedLaunch": p["sessionHostCount"],
                    "entraJoined": p["sessionHostCount"] if p["identityMode"] == "entra-only" else 0,
                    "domainJoined": 0 if p["identityMode"] == "entra-only" else p["sessionHostCount"],
                },
                "vmSizes": {p["vmSize"]: p["sessionHostCount"]},
                "images": [
                    {
                        "publisher": "MicrosoftWindowsDesktop",
                        "offer": "office-365",
                        "sku": "win11-24h2-avd-m365",
                        "hosts": p["sessionHostCount"],
                    }
                ],
            })

    c11: dict[str, Any] = {
        "schema": "avd-current-state-facts/v1",
        "estate": estate_id,
        "generatedUtc": generated_utc,
        "producer": {
            "name": "avd_current_state_facts.ps1",
            "version": "1.0.0",
        },
        "sources": [
            {
                "kind": "collector",
                "generatedUtc": generated_utc,
                "manifestSha256": hashlib.sha256(f"collector:{estate_id}".encode("utf-8")).hexdigest(),
            }
        ],
        "subscriptions": [
            {
                "id": sub_id,
                "collectedUtc": generated_utc,
                "regions": regions,
                "counts": {
                    "hostPools": len(avd_pools_c11),
                    "sessionHosts": total_vms,
                    "storageAccounts": 1,
                },
                "hostPools": avd_pools_c11,
                "virtualMachines": {
                    "total": total_vms,
                    "sizes": vm_sizes_map,
                    "powerStates": {"running": total_vms} if total_vms else {},
                    "osTypes": {"Windows": total_vms} if total_vms else {},
                },
                "storageAccounts": [
                    {
                        "id": st_id,
                        "region": regions[0],
                        "kind": "FileStorage",
                        "sku": "Premium_ZRS",
                        "httpsOnly": True,
                        "minimumTls": "TLS1_2",
                        "blobPublicAccess": False,
                        "networkDefaultAction": "Deny",
                        "largeFileShares": "Enabled",
                        "privateEndpoint": True,
                        "smbChannelEncryption": "gcm",
                        "filesIdentity": "AADKERB",
                    }
                ],
                "network": {
                    "virtualNetworks": 1,
                    "customDnsVirtualNetworks": 0 if existing_hub == "none" else 1,
                    "ddosProtectedVirtualNetworks": 0,
                    "subnets": 2,
                    "subnetsWithNsg": 2,
                    "subnetsWithRouteTable": 0 if existing_hub == "none" else 1,
                    "defaultRoutes": {"Internet": 1} if existing_hub == "none" else {"VirtualAppliance": 1},
                    "publicIps": 1 if existing_hub == "none" else 0,
                    "privateEndpoints": {"file": 1},
                },
                "keyVaults": {"total": 1, "softDelete": 1, "purgeProtection": 1},
                "logAnalytics": {"total": 1, "retentionDays": {"30": 1}},
                "policy": {"assignments": 2, "doNotEnforce": 0},
                "roleAssignments": {
                    "roles": {"Reader": 2, "Desktop Virtualization User": len(avd_pools_c11) or 1},
                    "objectTypes": {"Group": 2},
                },
            }
        ],
        "validations": [],
        "redactedValues": 0,
    }
    validate_contract(c11, "avd-current-state-facts/v1")

    # 3. Source inventory (avd-source-inventory/v1)
    src_pools_out: list[dict[str, Any]] = []
    for p in pool_specs:
        sp_entry: dict[str, Any] = {
            "id": p["id"],
            "platform": p["platform"],
            "location": p["location"],
            "poolKind": p["poolKind"],
            "deliveryKind": p["deliveryKind"],
            "identityMode": p["identityMode"],
            "onPremisesSidSynced": p["onPremisesSidSynced"],
            "profileFormat": p["profileFormat"],
            "oneDriveKfmEnabled": p["oneDriveKfmEnabled"],
            "sessionHostCount": p["sessionHostCount"],
            "assignedUserCount": p["assignedUserCount"],
            "publishedAppCount": p["publishedAppCount"],
            "compatibleWithLandingZoneInPlace": p["compatibleWithLandingZoneInPlace"],
        }
        for opt_key in (
            "onPremDataSovereigntyRequired",
            "localHardwareLatencyMsP95",
            "shiftBasedFrontline",
            "requiresAdDs",
        ):
            if opt_key in p:
                sp_entry[opt_key] = p[opt_key]
        src_pools_out.append(sp_entry)

    source_inventory: dict[str, Any] = {
        "schema": "avd-source-inventory/v1",
        "estate": estate_id,
        "generatedUtc": generated_utc,
        "producer": {
            "name": "avdmf-synthetic",
            "version": "0.1.0",
        },
        "sourcePools": src_pools_out,
    }
    validate_contract(source_inventory, "avd-source-inventory/v1")

    written_files: dict[str, pathlib.Path] = {}
    intake_path = output_dir / "intake.json"
    c11_path = output_dir / "current-state-facts.json"
    src_inv_path = output_dir / "source-inventory.json"

    intake_path.write_text(json.dumps(intake, indent=2) + "\n", encoding="utf-8")
    c11_path.write_text(json.dumps(c11, indent=2) + "\n", encoding="utf-8")
    src_inv_path.write_text(json.dumps(source_inventory, indent=2) + "\n", encoding="utf-8")

    written_files["intake"] = intake_path
    written_files["c11"] = c11_path
    written_files["sourceInventory"] = src_inv_path

    # 4. Measured Usage (when telemetry_tier is tier-2-insights or tier-3-external)
    if telemetry_tier in ("tier-2-insights", "tier-3-external"):
        groups = []
        for idx, p in enumerate(pool_specs, start=1):
            peak_conc = max(1, int(round(p["assignedUserCount"] * 0.82)))
            rtt_map = {}
            for r_idx, reg in enumerate(regions):
                base_rtt = 22.0 + (r_idx * 18.0)
                rtt_map[reg] = {"p50": base_rtt, "p95": base_rtt + 14.0}
            group_obj: dict[str, Any] = {
                "id": f"grp-{idx:02d}",
                "sourcePoolId": p["id"],
                "userCount": p["assignedUserCount"],
                "peakConcurrency": peak_conc,
                "hourlyConcurrency": HOURLY_OFFICE_CURVE,
                "cpuPerUserCores": {"p50": p["cpuP50"], "p95": p["cpuP95"]},
                "memoryPerUserGiB": {"p50": p["memP50"], "p95": p["memP95"]},
                "steadyStateIopsPerUser": {"p50": 8.0, "p95": 18.0},
                "logonStormIopsPerUser": {"p50": 35.0, "p95": 65.0},
                "profileSizeGiB": {"p50": round(p["profileGiBP95"] * 0.55, 1), "p95": p["profileGiBP95"]},
                "dailyProfileChurnPercent": 8.0,
                "logonDurationSeconds": {"p50": 14.0, "p95": 26.0},
                "experienceScore": {"p50": 88.0, "p95": 76.0} if telemetry_tier == "tier-3-external" else None,
                "gpuRequired": p["gpuRequired"],
                "needsLocalAdmin": p["needsLocalAdmin"],
                "rttMsByRegion": rtt_map,
                "sharedBackendIds": p["deps"],
            }
            if telemetry_tier == "tier-3-external":
                group_obj["appFingerprint"] = p["apps"]
            groups.append(group_obj)

        measured_usage: dict[str, Any] = {
            "schema": "avd-measured-usage/v1",
            "estate": estate_id,
            "generatedUtc": generated_utc,
            "tier": telemetry_tier,
            "producer": {
                "name": "Export-AvdInsightsUsage.ps1" if telemetry_tier == "tier-2-insights" else "avdmf-synthetic-external",
                "version": "0.1.0",
            },
            "measurementGate": {
                "windowStart": "2026-10-01",
                "windowEnd": "2026-10-21",
                "daysObserved": 21,
                "coveragePercent": 96.5,
                "peakIncluded": True,
                "passed": True,
            },
            "groups": groups,
        }
        validate_contract(measured_usage, "avd-measured-usage/v1")
        mu_path = output_dir / "measured-usage.json"
        mu_path.write_text(json.dumps(measured_usage, indent=2) + "\n", encoding="utf-8")
        written_files["measuredUsage"] = mu_path

    return written_files
