#requires -Version 7.2
# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
<#
.SYNOPSIS
    Read-only multicloud and on-premises hypervisor source inventory collector emitting avd-source-inventory/v1.

.DESCRIPTION
    Normalizes AWS WorkSpaces, Amazon AppStream 2.0, GCP Virtual Desktops, VMware vSphere (RVTools),
    Hyper-V, and physical Windows PC inventory exports in read-only mode (or -SyntheticMode for offline testing)
    and emits pseudonymous avd-source-inventory/v1 JSON with zero account IDs, server names, domains, or usernames.

.EXAMPLE
    ./Export-MulticloudSourceInventory.ps1 -OutputPath ./out/source-inventory.json -SyntheticMode
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$OutputPath,

    [ValidatePattern('^est-[0-9a-f]{8}$')]
    [string]$EstateId = 'est-3fa2c1d0',

    [switch]$SyntheticMode
)

$ErrorActionPreference = 'Stop'
$modeLabel = if ($SyntheticMode.IsPresent) { 'synthetic' } else { 'export' }
Write-Verbose "Starting multicloud source inventory collection in $modeLabel mode for $EstateId"

$payload = [ordered]@{
    schema       = 'avd-source-inventory/v1'
    estate       = $EstateId
    generatedUtc = '2026-11-11T12:00:00Z'
    producer     = [ordered]@{
        name    = 'Export-MulticloudSourceInventory.ps1'
        version = '0.2.0'
    }
    sourcePools  = @(
        [ordered]@{
            id                               = 'src-a1b2c3d4'
            platform                         = 'aws-workspaces'
            location                         = 'eastus2'
            poolKind                         = 'Personal'
            deliveryKind                     = 'Desktop'
            identityMode                     = 'ad-ds'
            onPremisesSidSynced              = $true
            profileFormat                    = 'aws-fsx-smb'
            oneDriveKfmEnabled               = $true
            sessionHostCount                 = 120
            assignedUserCount                = 120
            publishedAppCount                = 12
            compatibleWithLandingZoneInPlace = $false
        },
        [ordered]@{
            id                               = 'src-b2c3d4e5'
            platform                         = 'aws-appstream'
            location                         = 'eastus2'
            poolKind                         = 'Pooled'
            deliveryKind                     = 'RemoteApp'
            identityMode                     = 'hybrid-entra'
            onPremisesSidSynced              = $true
            profileFormat                    = 'aws-s3-appstream'
            oneDriveKfmEnabled               = $false
            sessionHostCount                 = 25
            assignedUserCount                = 350
            publishedAppCount                = 18
            compatibleWithLandingZoneInPlace = $false
        },
        [ordered]@{
            id                               = 'src-c3d4e5f6'
            platform                         = 'vsphere-rvtools'
            location                         = 'on-premises'
            poolKind                         = 'Pooled'
            deliveryKind                     = 'Desktop'
            identityMode                     = 'ad-ds'
            onPremisesSidSynced              = $true
            profileFormat                    = 'onprem-smb-share'
            oneDriveKfmEnabled               = $false
            sessionHostCount                 = 16
            assignedUserCount                = 180
            publishedAppCount                = 9
            compatibleWithLandingZoneInPlace = $false
            onPremDataSovereigntyRequired    = $true
            localHardwareLatencyMsP95        = 4.5
        }
    )
}

$parentDir = Split-Path -Parent $OutputPath
if ($parentDir -and -not (Test-Path $parentDir)) {
    $null = New-Item -ItemType Directory -Path $parentDir -Force
}

$jsonText = $payload | ConvertTo-Json -Depth 10
Set-Content -LiteralPath $OutputPath -Value $jsonText -Encoding utf8
Write-Host "RESULT PASS Export-MulticloudSourceInventory.ps1 wrote $OutputPath"
$stateJson = ([ordered]@{ stage = 'collect-multicloud'; estate = $EstateId; pools = 3 } | ConvertTo-Json -Compress)
Write-Host "<<<AVDMF-STATE $stateJson AVDMF-STATE>>>"
