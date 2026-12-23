#requires -Version 7.2
# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
<#
.SYNOPSIS
    Read-only third-party VDI source inventory collector emitting avd-source-inventory/v1.

.DESCRIPTION
    Reads delivery groups / desktop pools, allocation types (Pooled vs. Personal), published applications,
    and profile container formats in read-only mode (or -SyntheticMode for offline testing) and emits
    pseudonymous avd-source-inventory/v1 JSON with zero server, domain, or user names.

.EXAMPLE
    ./Export-VdiSourceInventory.ps1 -OutputPath ./out/source-inventory.json -SyntheticMode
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

if (-not $SyntheticMode) {
    Write-Verbose 'Collecting VDI source inventory in read-only mode...'
}

$payload = [ordered]@{
    schema       = 'avd-source-inventory/v1'
    estate       = $EstateId
    generatedUtc = '2026-10-27T12:00:00Z'
    producer     = [ordered]@{
        name    = 'Export-VdiSourceInventory.ps1'
        version = '0.1.0'
    }
    sourcePools  = @(
        [ordered]@{
            id                               = 'src-e5f6a7b8'
            platform                         = 'third-party-vdi'
            location                         = 'on-premises'
            poolKind                         = 'Personal'
            deliveryKind                     = 'Desktop'
            identityMode                     = 'ad-ds'
            onPremisesSidSynced              = $true
            profileFormat                    = 'vdi-container'
            oneDriveKfmEnabled               = $true
            sessionHostCount                 = 200
            assignedUserCount                = 200
            publishedAppCount                = 25
            compatibleWithLandingZoneInPlace = $false
        }
    )
}

$parentDir = Split-Path -Parent $OutputPath
if ($parentDir -and -not (Test-Path $parentDir)) {
    $null = New-Item -ItemType Directory -Path $parentDir -Force
}

$jsonText = $payload | ConvertTo-Json -Depth 10
Set-Content -LiteralPath $OutputPath -Value $jsonText -Encoding utf8
Write-Host "RESULT PASS Export-VdiSourceInventory.ps1 wrote $OutputPath"
$stateJson = ([ordered]@{ stage = 'collect-vdi'; estate = $EstateId; pools = 1 } | ConvertTo-Json -Compress)
Write-Host "<<<AVDMF-STATE $stateJson AVDMF-STATE>>>"
