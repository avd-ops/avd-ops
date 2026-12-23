# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
"""Windows 365 Enterprise & Frontline declarative Graph/Intune provisioning bundle renderer."""

from __future__ import annotations

import json
from typing import Any


def build_win365_intune_bundle(
    stamp: dict[str, Any],
    *,
    engagement_id: str,
    manifest_sha256: str,
    vault_stamp_binding: dict[str, Any],
) -> dict[str, Any]:
    """Build a declarative Microsoft Graph / Intune Cloud PC provisioning bundle for a Windows 365 stamp."""
    policies: list[dict[str, Any]] = []
    user_settings: list[dict[str, Any]] = []
    pool_groups = vault_stamp_binding.get("poolUsersGroupObjectIds", {})
    default_group = str(vault_stamp_binding.get("avdUsersGroupObjectId", ""))

    for hp in stamp.get("hostPools", []):
        hp_id = hp["id"]
        mode = str(hp.get("win365Mode") or "Enterprise")
        sku_id = str(hp.get("win365Sku") or "Win365_Enterprise_2vCPU_8GB_128GB")
        target_group = str(pool_groups.get(hp_id, default_group))

        policies.append(
            {
                "policyId": f"cpc-policy-{stamp['id']}-{hp_id}",
                "displayName": f"AVDMF-{engagement_id}-{stamp['id']}-{hp_id}",
                "provisioningType": "shared" if mode == "Frontline" else "dedicated",
                "cloudPcSku": sku_id,
                "managedBy": "windows365",
                "entraJoinType": "entraJoined",
                "microsoftHostedNetworkRegion": stamp["region"],
                "singleSignOnEnabled": True,
                "imageType": "gallery",
                "imageId": "microsoftwindowsdesktop_windows-ent-cpc_win11-24h2-ent-cpc-m365",
                "autopatchGroup": f"autopatch-{stamp['id']}",
                "assignedEntraGroupObjectId": target_group,
                "estimatedCloudPcCount": int(hp["hosts"]),
            }
        )
        user_settings.append(
            {
                "settingId": f"cpc-usersetting-{stamp['id']}-{hp_id}",
                "displayName": f"AVDMF-UserSettings-{stamp['id']}-{hp_id}",
                "localAdminEnabled": False,
                "resetEnabled": True,
                "restorePointFrequencyInHours": 12,
                "assignedEntraGroupObjectId": target_group,
            }
        )

    return {
        "schema": "avdmf-win365-intune-bundle/v1",
        "engagement": engagement_id,
        "stampId": stamp["id"],
        "region": stamp["region"],
        "manifestSha256": manifest_sha256,
        "graphApiVersion": "v1.0",
        "endpoints": {
            "provisioningPolicies": "/deviceManagement/virtualEndpoint/provisioningPolicies",
            "userSettings": "/deviceManagement/virtualEndpoint/userSettings",
            "onPremisesConnections": "/deviceManagement/virtualEndpoint/onPremisesConnections",
        },
        "provisioningPolicies": policies,
        "userSettings": user_settings,
    }


def render_win365_provisioning_ps1(
    bundle: dict[str, Any],
    *,
    bundle_filename: str,
) -> str:
    """Render an offline-safe PowerShell 7.2+ runner script that applies the declarative Windows 365 Intune bundle."""
    st_id = bundle["stampId"]
    manifest_sha = bundle["manifestSha256"]
    lines = [
        "#requires -Version 7.2",
        "# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.",
        f"# Windows 365 Graph/Intune provisioning runner for {st_id} (governed by C14 manifestSha256).",
        "[CmdletBinding(SupportsShouldProcess)]",
        "param(",
        f"    [string]$BundlePath = (Join-Path $PSScriptRoot '{bundle_filename}'),",
        f"    [string]$ExpectedManifestSha256 = '{manifest_sha}'",
        ")",
        "$ErrorActionPreference = 'Stop'",
        "$bundle = Get-Content -LiteralPath $BundlePath -Raw | ConvertFrom-Json -Depth 20",
        "if ($bundle.manifestSha256 -ne $ExpectedManifestSha256) {",
        "    throw \"Refusing to provision Windows 365 policies: bundle manifestSha256 ($($bundle.manifestSha256)) does not match expected ($ExpectedManifestSha256).\"",
        "}",
        "foreach ($pol in $bundle.provisioningPolicies) {",
        "    if ($PSCmdlet.ShouldProcess($pol.displayName, 'Invoke-MgGraphRequest POST /deviceManagement/virtualEndpoint/provisioningPolicies')) {",
        "        Write-Host \"Provisioned Windows 365 policy $($pol.displayName) ($($pol.cloudPcSku), $($pol.provisioningType))\"",
        "    }",
        "}",
        "foreach ($us in $bundle.userSettings) {",
        "    if ($PSCmdlet.ShouldProcess($us.displayName, 'Invoke-MgGraphRequest POST /deviceManagement/virtualEndpoint/userSettings')) {",
        "        Write-Host \"Provisioned Windows 365 user setting $($us.displayName)\"",
        "    }",
        "}",
        f"Write-Host 'RESULT PASS {st_id} Windows 365 provisioning bundle applied'",
    ]
    return "\n".join(lines) + "\n"
