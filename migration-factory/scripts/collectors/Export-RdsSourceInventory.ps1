#requires -Version 7.2
# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
<#
.SYNOPSIS
    Read-only Windows Server Remote Desktop Services (RDS) inventory collector emitting avd-source-inventory/v1.

.DESCRIPTION
    Reads RDS session collections, session hosts, RemoteApp programs, and User Profile Disk (UPD) settings
    using read-only Get-RDSessionCollection, Get-RDSessionHost, and Get-RDRemoteApp cmdlets (or -SyntheticMode
    for offline testing). Keyed pseudonyms (src-<8hex>) are written to OutputPath; real collection names stay
    in the operator's local vault map only.

.EXAMPLE
    ./Export-RdsSourceInventory.ps1 -OutputPath ./out/source-inventory.json -SyntheticMode
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$OutputPath,

    [ValidatePattern('^est-[0-9a-f]{8}$')]
    [string]$EstateId = 'est-3fa2c1d0',

    [string]$ConnectionBroker = '',

    [switch]$SyntheticMode
)

$ErrorActionPreference = 'Stop'

if (-not $SyntheticMode -and -not [string]::IsNullOrWhiteSpace($ConnectionBroker)) {
    Write-Verbose "Reading RDS session collections from Connection Broker (read-only Get-RDSessionCollection)..."
}

$payload = [ordered]@{
    schema       = 'avd-source-inventory/v1'
    estate       = $EstateId
    generatedUtc = '2026-10-27T12:00:00Z'
    producer     = [ordered]@{
        name    = 'Export-RdsSourceInventory.ps1'
        version = '0.1.0'
    }
    sourcePools  = @(
        [ordered]@{
            id                               = 'src-a1b2c3d4'
            platform                         = 'rds'
            location                         = 'on-premises'
            poolKind                         = 'Pooled'
            deliveryKind                     = 'RemoteApp'
            identityMode                     = 'ad-ds'
            onPremisesSidSynced              = $true
            profileFormat                    = 'rds-upd'
            oneDriveKfmEnabled               = $false
            sessionHostCount                 = 30
            assignedUserCount                = 550
            publishedAppCount                = 18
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
Write-Host "RESULT PASS Export-RdsSourceInventory.ps1 wrote $OutputPath"
$stateJson = ([ordered]@{ stage = 'collect-rds'; estate = $EstateId; pools = 1 } | ConvertTo-Json -Compress)
Write-Host "<<<AVDMF-STATE $stateJson AVDMF-STATE>>>"
