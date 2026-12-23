# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
"""Phase 7 multicloud & on-premises hypervisor/VDI source normalizers for C28 and C27."""

from __future__ import annotations

import hashlib
import hmac
from typing import Any

from avdmf.core.contracts import validate_contract
from avdmf.core.synthetic import HOURLY_OFFICE_CURVE

SUPPORTED_MULTICLOUD_PLATFORMS = (
    "aws-workspaces",
    "aws-appstream",
    "gcp-vdi",
    "vsphere-rvtools",
    "hyper-v",
    "physical-pc",
    "multi-tenant-avd",
)


def compute_source_pseudonym(key_bytes: bytes, prefix: str, raw_identifier: str) -> str:
    """Compute an 8-hex HMAC-SHA256 pseudonym (``src-xxxxxxxx`` or ``est-xxxxxxxx``)."""
    msg = f"{prefix}:{raw_identifier.strip().lower()}".encode("utf-8")
    digest = hmac.new(key_bytes, msg, hashlib.sha256).hexdigest()[:8]
    return f"{prefix}-{digest}"


def _map_aws_region_to_azure(aws_region: str) -> str:
    mapping = {
        "us-east-1": "eastus",
        "us-east-2": "eastus2",
        "us-west-1": "westus",
        "us-west-2": "westus2",
        "ca-central-1": "canadacentral",
        "eu-west-1": "northeurope",
        "eu-central-1": "germanywestcentral",
        "uk-south": "uksouth",
        "eu-west-2": "uksouth",
        "ap-southeast-1": "southeastasia",
        "ap-northeast-1": "japaneast",
    }
    return mapping.get(aws_region.strip().lower(), "eastus2")


def _map_gcp_region_to_azure(gcp_region: str) -> str:
    r = gcp_region.strip().lower()
    if r.startswith("us-east4") or r.startswith("us-east1"):
        return "eastus2"
    if r.startswith("us-central1"):
        return "centralus"
    if r.startswith("us-west"):
        return "westus2"
    if r.startswith("europe-west"):
        return "westeurope"
    return "eastus2"


def normalize_multicloud_sources(
    raw_sources: list[dict[str, Any]],
    *,
    estate_key: str = "synthetic-estate-key",
    estate_id: str | None = None,
    generated_utc: str = "2026-11-11T12:00:00Z",
    window_start: str = "2026-10-12",
    window_end: str = "2026-11-09",
    repo_root: Any = None,
) -> dict[str, Any]:
    """Normalize raw AWS WorkSpaces, AppStream 2.0, GCP VDI, vSphere/RVTools, Hyper-V, physical PC, and multi-tenant AVD records into ``avd-source-inventory/v1`` and ``avd-measured-usage/v1``."""
    key_bytes = estate_key.encode("utf-8")
    resolved_estate_id = estate_id or compute_source_pseudonym(key_bytes, "est", "multicloud-estate")

    source_pools: list[dict[str, Any]] = []
    measured_groups: list[dict[str, Any]] = []
    suppressed_groups = 0

    for idx, item in enumerate(raw_sources, start=1):
        platform = str(item.get("platform", "aws-workspaces")).strip().lower()
        if platform not in SUPPORTED_MULTICLOUD_PLATFORMS and platform not in ("avd", "rds", "third-party-vdi"):
            raise ValueError(f"Unsupported source platform: {platform}")

        raw_id = str(item.get("rawId") or item.get("directoryId") or item.get("fleetName") or f"pool-{idx}")
        pool_prefix = "hp" if platform in ("avd", "multi-tenant-avd") else "src"
        pool_id = item.get("id") or compute_source_pseudonym(key_bytes, pool_prefix, f"{platform}:{raw_id}")

        raw_loc = str(item.get("location") or item.get("region") or "on-premises").strip().lower()
        if platform in ("aws-workspaces", "aws-appstream"):
            location = _map_aws_region_to_azure(raw_loc)
        elif platform == "gcp-vdi":
            location = _map_gcp_region_to_azure(raw_loc)
        elif platform in ("vsphere-rvtools", "hyper-v", "physical-pc", "rds", "third-party-vdi"):
            if raw_loc in ("on-premises", "onprem", "local", ""):
                location = "on-premises"
            elif "-" in raw_loc:
                location = _map_aws_region_to_azure(raw_loc)
            else:
                location = raw_loc
        else:
            location = raw_loc

        # Determine poolKind and deliveryKind by platform defaults or explicit fields
        if platform == "aws-appstream":
            pool_kind = str(item.get("poolKind", "Pooled"))
            delivery_kind = str(item.get("deliveryKind", "RemoteApp"))
            default_profile_fmt = "aws-s3-appstream"
        elif platform == "aws-workspaces":
            running_mode = str(item.get("runningMode", "AUTO_STOP")).upper()
            is_pools = bool(item.get("isWorkSpacesPool", False))
            pool_kind = "Pooled" if is_pools else str(item.get("poolKind", "Personal"))
            delivery_kind = str(item.get("deliveryKind", "Desktop"))
            default_profile_fmt = "aws-fsx-smb" if running_mode or is_pools else "aws-fsx-smb"
        elif platform == "gcp-vdi":
            pool_kind = str(item.get("poolKind", "Pooled"))
            delivery_kind = str(item.get("deliveryKind", "Desktop"))
            default_profile_fmt = "gcp-filestore-smb"
        elif platform in ("vsphere-rvtools", "hyper-v"):
            pool_kind = str(item.get("poolKind", "Pooled"))
            delivery_kind = str(item.get("deliveryKind", "Desktop"))
            default_profile_fmt = "onprem-smb-share"
        elif platform == "physical-pc":
            pool_kind = "Personal"
            delivery_kind = "Desktop"
            default_profile_fmt = "local-only"
        else:
            pool_kind = str(item.get("poolKind", "Pooled"))
            delivery_kind = str(item.get("deliveryKind", "Desktop"))
            default_profile_fmt = "fslogix-vhdx"

        raw_id_mode = str(item.get("identityMode", "ad-ds" if platform != "multi-tenant-avd" else "hybrid-entra"))
        identity_mode = "hybrid-entra" if raw_id_mode == "hybrid-entra-ad" else raw_id_mode
        sid_synced = bool(item.get("onPremisesSidSynced", True))
        profile_format = str(item.get("profileFormat", default_profile_fmt))
        kfm_enabled = bool(item.get("oneDriveKfmEnabled", platform == "physical-pc"))
        hosts = max(1, int(item.get("sessionHostCount", item.get("instanceCount", 10))))
        users = max(1, int(item.get("assignedUserCount", item.get("userCount", hosts))))
        apps_count = max(0, int(item.get("publishedAppCount", len(item.get("apps", [])))))

        pool_entry: dict[str, Any] = {
            "id": pool_id,
            "platform": platform,
            "location": location,
            "poolKind": pool_kind,
            "deliveryKind": delivery_kind,
            "identityMode": identity_mode,
            "onPremisesSidSynced": sid_synced,
            "profileFormat": profile_format,
            "oneDriveKfmEnabled": kfm_enabled,
            "sessionHostCount": hosts,
            "assignedUserCount": users,
            "publishedAppCount": apps_count,
            "compatibleWithLandingZoneInPlace": False,
        }
        if item.get("onPremDataSovereigntyRequired") is not None:
            pool_entry["onPremDataSovereigntyRequired"] = bool(item["onPremDataSovereigntyRequired"])
        if item.get("localHardwareLatencyMsP95") is not None:
            pool_entry["localHardwareLatencyMsP95"] = float(item["localHardwareLatencyMsP95"])
        if item.get("shiftBasedFrontline") is not None:
            pool_entry["shiftBasedFrontline"] = bool(item["shiftBasedFrontline"])
        if item.get("requiresAdDs") is not None:
            pool_entry["requiresAdDs"] = bool(item["requiresAdDs"])

        source_pools.append(pool_entry)

        # Enforce k >= 10 privacy floor for measured-usage groups
        if users < 10:
            suppressed_groups += 1
            continue

        peak_conc = max(1, int(item.get("peakConcurrency", round(users * (0.45 if item.get("shiftBasedFrontline") else 0.80)))))
        cpu_p50 = float(item.get("cpuP50", 0.40))
        cpu_p95 = float(item.get("cpuP95", 1.15))
        mem_p50 = float(item.get("memP50", 2.8))
        mem_p95 = float(item.get("memP95", 5.6))
        prof_p95 = float(item.get("profileGiBP95", 16.0))
        rtt_region = location if location != "on-premises" else str(item.get("targetRegionHint", "eastus2"))
        rtt_p50 = float(item.get("rttP50", 24.0))
        rtt_p95 = float(item.get("rttP95", 42.0))

        grp_entry: dict[str, Any] = {
            "id": f"grp-{len(measured_groups) + 1:02d}",
            "sourcePoolId": pool_id,
            "userCount": users,
            "peakConcurrency": peak_conc,
            "hourlyConcurrency": list(HOURLY_OFFICE_CURVE),
            "cpuPerUserCores": {"p50": cpu_p50, "p95": cpu_p95},
            "memoryPerUserGiB": {"p50": mem_p50, "p95": mem_p95},
            "steadyStateIopsPerUser": {
                "p50": float(item.get("steadyIopsP50", 8.0)),
                "p95": float(item.get("steadyIopsP95", 18.0)),
            },
            "logonStormIopsPerUser": {
                "p50": float(item.get("stormIopsP50", 35.0)),
                "p95": float(item.get("stormIopsP95", 65.0)),
            },
            "profileSizeGiB": {"p50": round(prof_p95 * 0.55, 1), "p95": prof_p95},
            "dailyProfileChurnPercent": float(item.get("dailyProfileChurnPercent", 8.0)),
            "logonDurationSeconds": {
                "p50": float(item.get("logonP50", 16.0)),
                "p95": float(item.get("logonP95", 31.0)),
            },
            "experienceScore": {"p50": 84.0, "p95": 72.0},
            "gpuRequired": bool(item.get("gpuRequired", False)),
            "needsLocalAdmin": bool(item.get("needsLocalAdmin", False)),
            "rttMsByRegion": {
                rtt_region: {"p50": rtt_p50, "p95": rtt_p95},
            },
            "sharedBackendIds": list(item.get("sharedBackendIds", ["dep-01"])),
        }
        if item.get("apps"):
            grp_entry["appFingerprint"] = list(item["apps"])
        measured_groups.append(grp_entry)

    source_inventory_doc: dict[str, Any] = {
        "schema": "avd-source-inventory/v1",
        "estate": resolved_estate_id,
        "generatedUtc": generated_utc,
        "producer": {
            "name": "avdmf-multicloud-ingest",
            "version": "0.2.0",
        },
        "sourcePools": source_pools,
    }
    validate_contract(source_inventory_doc, "avd-source-inventory/v1", repo_root=repo_root)

    measured_usage_doc: dict[str, Any] | None = None
    if measured_groups:
        measured_usage_doc = {
            "schema": "avd-measured-usage/v1",
            "estate": resolved_estate_id,
            "generatedUtc": generated_utc,
            "tier": "tier-3-external",
            "producer": {
                "name": "avdmf-multicloud-ingest",
                "version": "0.2.0",
            },
            "measurementGate": {
                "windowStart": window_start,
                "windowEnd": window_end,
                "daysObserved": 28,
                "coveragePercent": 95.0,
                "peakIncluded": True,
                "passed": True,
            },
            "groups": measured_groups,
        }
        validate_contract(measured_usage_doc, "avd-measured-usage/v1", repo_root=repo_root)

    return {
        "sourceInventory": source_inventory_doc,
        "measuredUsage": measured_usage_doc,
        "suppressedGroups": suppressed_groups,
    }
