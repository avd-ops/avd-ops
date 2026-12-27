# Personal project, not for production, provided as is; not affiliated with the author's employer or Microsoft.
#Requires -Version 7.0

<#
.SYNOPSIS
Deterministically compiles a validated C19 avd-intake/v2 JSON artifact into a deploy-config/v1 JSON configuration.

.DESCRIPTION
Fail-closed PowerShell 7+ compiler bridging T6 deterministic interrogation (C19 avd-intake/v2) into
FederalAVD deploy-config/v1 validated against site/deploy/deploy-config.schema.json and deploy-contract.json.
Enforces readiness alignment, costGuardOutcome checks, evaluationDate-bounded waiver expiry, unambiguous
identity mapping, non-lab opt-in safety defaults, and hardened atomic output confinement.

.PARAMETER Path
Path to the input C19 avd-intake/v2 JSON file.

.PARAMETER TenantId
Explicit Microsoft Entra tenant GUID.

.PARAMETER TargetSubscriptionId
Target Azure subscription GUID (must appear in ApprovedSubscriptions).

.PARAMETER ApprovedSubscriptions
Non-empty array of unique, valid Azure subscription GUIDs authorized for deployment.

.PARAMETER Location
Target Azure region name matching deploy-contract.json patterns.region and any C19 residency constraint.

.PARAMETER Identifier
Short resource naming prefix (2-16 chars, matching deploy-contract.json patterns.prefix).

.PARAMETER VirtualMachineNamePrefix
Session host VM naming prefix (2-16 chars, <=14 for poc/standard, <=10 for automated).

.PARAMETER TeardownDeadlineUtc
Mandatory future ISO-8601 UTC Z teardown/review timestamp relative to NowUtc.

.PARAMETER FederalAvdRef
Pinned 40-character hexadecimal Azure/FederalAVD commit SHA.

.PARAMETER LabRunId
Unique lab or deployment run identifier matching deploy-contract.json patterns.labRunId.

.PARAMETER OutputPath
Optional hardened file path (or existing directory) outside git working trees and OneDrive sync roots to write deploy-config.json atomically.

.PARAMETER AllowInRepo
Explicit override permitting OutputPath inside a git working tree (not recommended for real runs).

.PARAMETER NowUtc
Optional deterministic UTC reference timestamp (ISO-8601 Z or DateTimeOffset) used for waiver evaluationDate and horizonDays calculation.

.PARAMETER IdentitySolution
Explicit deploy-config/v1 identitySolution override required when identityConstraints is undecided, entra-only, or hybrid-ad.

.PARAMETER PathOverride
Optional explicit FederalAVD deployment path override (poc, standard, or automated).

.PARAMETER AcknowledgeCostGuardTension
Explicit switch acknowledging non-positive or unknown interrogation.costGuardOutcome.

.PARAMETER NonLabOptIn
Explicit opt-in required when IsLab is $false; forces externalAttachEligible=$false and keyVaultEnablePurgeProtection=$true.

.PARAMETER IsLab
Indicates whether the deployment targets a disposable lab subscription (defaults to $true).

.PARAMETER VirtualMachineSize
Optional Azure VM SKU override matching deploy-contract.json patterns.vmSize.

.PARAMETER SessionHostCount
Optional explicit session host count (1..500); otherwise derived deterministically from C19 sampleBand.

.PARAMETER ReuseExistingKeyVault
Indicates whether an existing Key Vault is reused (forces keyVaultEnablePurgeProtection=$true and 90-day retention).

.PARAMETER DefaultRouting
Optional networking defaultRouting mode (default, nva, or nat) when networking is deployed.

.PARAMETER NvaIpAddress
Required IPv4 address when DefaultRouting is nva.

.PARAMETER ExistingVnetResourceId
Optional existing VNet ARM resource ID validated against ApprovedSubscriptions.

.PARAMETER ExistingSubnetResourceId
Optional existing subnet ARM resource ID required when deployNetworking is false on standard or automated paths.

.PARAMETER RepoRoot
Optional repository root path override for contract/schema resolution in tests.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$Path,

    [Parameter(Mandatory)]
    [string]$TenantId,

    [Parameter(Mandatory)]
    [string]$TargetSubscriptionId,

    [Parameter(Mandatory)]
    [string[]]$ApprovedSubscriptions,

    [Parameter(Mandatory)]
    [string]$Location,

    [Parameter(Mandatory)]
    [string]$Identifier,

    [Parameter(Mandatory)]
    [string]$VirtualMachineNamePrefix,

    [Parameter(Mandatory)]
    [string]$TeardownDeadlineUtc,

    [Parameter(Mandatory)]
    [string]$FederalAvdRef,

    [Parameter(Mandatory)]
    [string]$LabRunId,

    [Parameter()]
    [string]$OutputPath,

    [Parameter()]
    [switch]$AllowInRepo,

    [Parameter()]
    [DateTimeOffset]$NowUtc = [DateTimeOffset]::UtcNow,

    [Parameter()]
    [ValidateSet('ActiveDirectoryDomainServices', 'EntraDomainServices', 'EntraKerberos-Hybrid', 'EntraKerberos-CloudOnly', 'EntraId')]
    [string]$IdentitySolution,

    [Parameter()]
    [ValidateSet('poc', 'standard', 'automated')]
    [string]$PathOverride,

    [Parameter()]
    [switch]$AcknowledgeCostGuardTension,

    [Parameter()]
    [switch]$NonLabOptIn,

    [Parameter()]
    [bool]$IsLab = $true,

    [Parameter()]
    [string]$VirtualMachineSize,

    [Parameter()]
    [int]$SessionHostCount,

    [Parameter()]
    [switch]$ReuseExistingKeyVault,

    [Parameter()]
    [ValidateSet('default', 'nva', 'nat')]
    [string]$DefaultRouting,

    [Parameter()]
    [string]$NvaIpAddress,

    [Parameter()]
    [string]$ExistingVnetResourceId,

    [Parameter()]
    [string]$ExistingSubnetResourceId,

    [Parameter()]
    [string]$RepoRoot
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$modulePath = Join-Path $PSScriptRoot 'FederalAvdDeploy.psm1'
Import-Module -Name $modulePath -Force

function Assert-NoSecureStringKeysRecursive {
    param(
        $Node,
        [string]$NodePath = '$'
    )
    $forbidden = @('virtualMachineAdminUserName', 'virtualMachineAdminPassword', 'domainJoinUserPrincipalName', 'domainJoinUserPassword')
    if ($Node -is [System.Collections.IDictionary]) {
        foreach ($k in $Node.Keys) {
            if ($forbidden -contains [string]$k) {
                throw "Rejected secureString credential key '$k' at '$NodePath.$k'."
            }
            Assert-NoSecureStringKeysRecursive -Node $Node[$k] -NodePath "$NodePath.$k"
        }
    }
    elseif ($Node -is [System.Collections.IList]) {
        for ($i = 0; $i -lt $Node.Count; $i++) {
            Assert-NoSecureStringKeysRecursive -Node $Node[$i] -NodePath "${NodePath}[$i]"
        }
    }
}

function Parse-StrictIsoDate {
    param(
        [Parameter(Mandatory)][string]$DateText,
        [Parameter(Mandatory)][string]$FieldName
    )
    $rx = [regex]::new('\A\d{4}-\d{2}-\d{2}\z', [System.Text.RegularExpressions.RegexOptions]::CultureInvariant, [timespan]::FromMilliseconds(100))
    if (-not $rx.IsMatch($DateText)) {
        throw "Invalid $FieldName '$DateText': expected YYYY-MM-DD."
    }
    $parsed = [datetime]::MinValue
    $ok = [datetime]::TryParseExact(
        $DateText,
        'yyyy-MM-dd',
        [System.Globalization.CultureInfo]::InvariantCulture,
        [System.Globalization.DateTimeStyles]::AssumeUniversal -bor [System.Globalization.DateTimeStyles]::AdjustToUniversal,
        [ref]$parsed
    )
    if (-not $ok) {
        throw "Invalid $FieldName '$DateText': not a valid calendar date."
    }
    return $parsed.Date
}

$effectiveRepoRoot = if ([string]::IsNullOrWhiteSpace($RepoRoot)) {
    [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
}
else {
    [System.IO.Path]::GetFullPath($RepoRoot)
}

$bundle = Get-DeployContract -RepoRoot $effectiveRepoRoot
$contract = $bundle.Contract
$limits = $contract['safeLimits']
$nowUtcRef = $NowUtc.ToUniversalTime()
$evaluationDateStr = $nowUtcRef.ToString('yyyy-MM-dd', [System.Globalization.CultureInfo]::InvariantCulture)
$evaluationDate = Parse-StrictIsoDate -DateText $evaluationDateStr -FieldName 'evaluationDate'

# 1. Validate caller-supplied deployment bindings
$guidRx = Get-DeployContractRegex -Name 'guid' -RepoRoot $effectiveRepoRoot
$sha40Rx = Get-DeployContractRegex -Name 'sha40' -RepoRoot $effectiveRepoRoot
$labRunRx = Get-DeployContractRegex -Name 'labRunId' -RepoRoot $effectiveRepoRoot
$prefixRx = Get-DeployContractRegex -Name 'prefix' -RepoRoot $effectiveRepoRoot
$regionRx = Get-DeployContractRegex -Name 'region' -RepoRoot $effectiveRepoRoot
$vmSizeRx = Get-DeployContractRegex -Name 'vmSize' -RepoRoot $effectiveRepoRoot
$ipv4Rx = Get-DeployContractRegex -Name 'ipv4' -RepoRoot $effectiveRepoRoot

if (-not $guidRx.IsMatch($TenantId)) {
    throw "Invalid TenantId '$TenantId': expected GUID."
}
$normTenantId = $TenantId.ToLowerInvariant()

if (-not $guidRx.IsMatch($TargetSubscriptionId)) {
    throw "Invalid TargetSubscriptionId '$TargetSubscriptionId': expected GUID."
}
$normTargetSub = $TargetSubscriptionId.ToLowerInvariant()

if ($null -eq $ApprovedSubscriptions -or $ApprovedSubscriptions.Count -eq 0) {
    throw 'ApprovedSubscriptions must contain at least one valid subscription GUID.'
}
$seenSubs = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
$normApprovedSubs = [System.Collections.Generic.List[string]]::new()
for ($i = 0; $i -lt $ApprovedSubscriptions.Count; $i++) {
    $subItem = $ApprovedSubscriptions[$i]
    if ([string]::IsNullOrWhiteSpace($subItem)) {
        throw "ApprovedSubscriptions[$i] cannot be empty or whitespace."
    }
    if (-not $guidRx.IsMatch($subItem)) {
        throw "ApprovedSubscriptions[$i] ('$subItem') is not a valid GUID."
    }
    $subLower = $subItem.ToLowerInvariant()
    if (-not $seenSubs.Add($subLower)) {
        throw "Duplicate subscription GUID '$subLower' in ApprovedSubscriptions is not allowed."
    }
    $normApprovedSubs.Add($subLower)
}
if (-not $seenSubs.Contains($normTargetSub)) {
    throw "TargetSubscriptionId '$normTargetSub' must be included in ApprovedSubscriptions."
}

if (-not $sha40Rx.IsMatch($FederalAvdRef)) {
    throw "Invalid FederalAvdRef '$FederalAvdRef': expected 40-character hex commit SHA."
}
$normFederalAvdRef = $FederalAvdRef.ToLowerInvariant()

if (-not $labRunRx.IsMatch($LabRunId)) {
    throw "Invalid LabRunId '$LabRunId'."
}
if (-not $prefixRx.IsMatch($Identifier)) {
    throw "Invalid Identifier '$Identifier'."
}
if (-not $prefixRx.IsMatch($VirtualMachineNamePrefix)) {
    throw "Invalid VirtualMachineNamePrefix '$VirtualMachineNamePrefix'."
}
if (-not $regionRx.IsMatch($Location)) {
    throw "Invalid Location '$Location'."
}

$dlCheck = Test-IsoUtcTimestamp -Value $TeardownDeadlineUtc -ReferenceUtc $nowUtcRef -RequireFuture
if (-not $dlCheck.Valid) {
    throw "Invalid TeardownDeadlineUtc: $($dlCheck.Reason)"
}
$deadlineUtc = $dlCheck.ParsedUtc
$horizonDays = [int][math]::Max(1, [math]::Ceiling(($deadlineUtc - $nowUtcRef).TotalDays))
if ($horizonDays -gt 365) {
    throw "Computed horizonDays ($horizonDays) exceeds deploy-config/v1 maximum (365 days)."
}

if (-not $IsLab -and -not $NonLabOptIn) {
    throw 'Non-lab configuration (-IsLab:$false) requires explicit -NonLabOptIn.'
}

# 2. Parse and fail-closed validate C19 avd-intake/v2 input
$c19 = Read-DeployJsonSafe -Path $Path
if ($c19 -isnot [System.Collections.IDictionary]) {
    throw 'C19 intake file must be a JSON object.'
}
Assert-NoSecureStringKeysRecursive -Node $c19 -NodePath 'c19'

if (-not $c19.Contains('schema') -or ([string]$c19['schema'] -cne 'avd-intake/v2')) {
    $actualSchema = if ($c19.Contains('schema')) { [string]$c19['schema'] } else { '<missing>' }
    throw "Unsupported C19 intake schema '$actualSchema'; expected 'avd-intake/v2'."
}

foreach ($reqKey in @('estate', 'answeredOn', 'residency', 'preferredRegions', 'existingHub', 'identityConstraints', 'workingHours')) {
    if (-not $c19.Contains($reqKey) -or $null -eq $c19[$reqKey]) {
        throw "C19 avd-intake/v2 missing required field '$reqKey'."
    }
}

$estateRx = [regex]::new('\Aest-[0-9a-z]{4,12}\z', [System.Text.RegularExpressions.RegexOptions]::CultureInvariant, [timespan]::FromMilliseconds(100))
if (-not $estateRx.IsMatch([string]$c19['estate'])) {
    throw "Invalid C19 estate pseudonym '$($c19['estate'])'."
}
[void](Parse-StrictIsoDate -DateText ([string]$c19['answeredOn']) -FieldName 'c19.answeredOn')

# 3. Fail-closed readiness and costGuardOutcome gate
if (-not $c19.Contains('interrogation') -or $c19['interrogation'] -isnot [System.Collections.IDictionary]) {
    throw 'C19 avd-intake/v2 missing required interrogation metadata block.'
}
$interrogation = $c19['interrogation']
$shaPrefixedRx = [regex]::new('\Asha256:[0-9a-f]{64}\z', [System.Text.RegularExpressions.RegexOptions]::CultureInvariant, [timespan]::FromMilliseconds(100))
foreach ($fpKey in @('ruleSetSha256', 'designFingerprint')) {
    if (-not $interrogation.Contains($fpKey) -or -not $shaPrefixedRx.IsMatch([string]$interrogation[$fpKey])) {
        throw "C19 interrogation.$fpKey is missing or malformed."
    }
}

$intStatus = if ($interrogation.Contains('status')) { [string]$interrogation['status'] } else { '' }
if ($intStatus -cne 'aligned') {
    throw "Refusing to compile C19 intake with interrogation.status='$intStatus' (requires 'aligned')."
}

$costGuardOutcome = if ($interrogation.Contains('costGuardOutcome')) { [string]$interrogation['costGuardOutcome'] } else { '' }
if ($costGuardOutcome -ceq 'positive') {
    # Clean cost guard pass
}
elseif ($costGuardOutcome -in @('unknown', 'non-positive', 'tension')) {
    if (-not $AcknowledgeCostGuardTension) {
        throw "Refusing to compile C19 intake with interrogation.costGuardOutcome='$costGuardOutcome' without -AcknowledgeCostGuardTension."
    }
}
else {
    throw "Refusing to compile C19 intake with invalid interrogation.costGuardOutcome='$costGuardOutcome'."
}

# 4. Fail-closed waiver validation against evaluationDate
if ($c19.Contains('waivers') -and $null -ne $c19['waivers']) {
    if ($c19['waivers'] -is [string] -or $c19['waivers'] -is [System.Collections.IDictionary] -or $c19['waivers'] -isnot [System.Collections.IList]) {
        throw 'C19 waivers must be a JSON array.'
    }
    $checkIdRx = [regex]::new('\A[a-z0-9][a-z0-9-]{2,60}\z', [System.Text.RegularExpressions.RegexOptions]::CultureInvariant, [timespan]::FromMilliseconds(100))
    $scopeIdRx = [regex]::new('\A(?:est|sub|hp)-[0-9a-z]{4,12}\z', [System.Text.RegularExpressions.RegexOptions]::CultureInvariant, [timespan]::FromMilliseconds(100))
    $ctrlClassRx = [regex]::new('\A[a-z0-9][a-z0-9-]{2,50}\z', [System.Text.RegularExpressions.RegexOptions]::CultureInvariant, [timespan]::FromMilliseconds(100))
    $validRoles = @('security-architect', 'cloud-platform-lead', 'compliance-officer', 'risk-owner')
    $validReasons = @('regulatory-boundary', 'third-party-equivalent', 'product-unsupported', 'accepted-risk', 'transitional')
    $validExpiryDays = @(30, 90, 180, 365)
    $allowedWaiverKeys = @('checkId', 'scopeId', 'reasonCode', 'compensatingControlClass', 'approverRole', 'expiryDays', 'approvedOn', 'evidenceHash')

    for ($wi = 0; $wi -lt $c19['waivers'].Count; $wi++) {
        $w = $c19['waivers'][$wi]
        if ($w -isnot [System.Collections.IDictionary]) {
            throw "C19 waivers[$wi] must be a JSON object."
        }
        foreach ($wk in $w.Keys) {
            if ($allowedWaiverKeys -notcontains [string]$wk) {
                throw "C19 waivers[$wi] contains disallowed property '$wk'."
            }
        }
        if (-not $w.Contains('checkId') -or -not $checkIdRx.IsMatch([string]$w['checkId'])) {
            throw "C19 waivers[$wi] has missing or invalid checkId."
        }
        if (-not $w.Contains('scopeId') -or -not $scopeIdRx.IsMatch([string]$w['scopeId'])) {
            throw "C19 waivers[$wi] has missing or invalid scopeId."
        }
        if (-not $w.Contains('reasonCode') -or ($validReasons -cnotcontains [string]$w['reasonCode'])) {
            throw "C19 waivers[$wi] has missing or invalid reasonCode."
        }
        if ($w.Contains('compensatingControlClass') -and $null -ne $w['compensatingControlClass']) {
            if (-not $ctrlClassRx.IsMatch([string]$w['compensatingControlClass'])) {
                throw "C19 waivers[$wi] has invalid compensatingControlClass."
            }
        }
        if (-not $w.Contains('approverRole') -or ($validRoles -cnotcontains [string]$w['approverRole'])) {
            throw "C19 waivers[$wi] failed closed: missing or invalid approverRole."
        }
        if (-not $w.Contains('evidenceHash') -or -not $shaPrefixedRx.IsMatch([string]$w['evidenceHash'])) {
            throw "C19 waivers[$wi] failed closed: missing or malformed evidenceHash."
        }
        if (-not $w.Contains('expiryDays') -or $null -eq $w['expiryDays']) {
            throw "C19 waivers[$wi] failed closed: missing expiryDays."
        }
        $rawExp = $w['expiryDays']
        if ($rawExp -is [bool] -or $rawExp -is [string] -or ([decimal]$rawExp -ne [math]::Truncate([decimal]$rawExp))) {
            throw "C19 waivers[$wi] failed closed: expiryDays must be an integer."
        }
        $expDaysInt = [int]$rawExp
        if ($validExpiryDays -notcontains $expDaysInt) {
            throw "C19 waivers[$wi] failed closed: expiryDays '$expDaysInt' must be one of 30, 90, 180, 365."
        }
        if (-not $w.Contains('approvedOn') -or $w['approvedOn'] -isnot [string]) {
            throw "C19 waivers[$wi] failed closed: missing or malformed approvedOn."
        }
        $approvedDate = Parse-StrictIsoDate -DateText ([string]$w['approvedOn']) -FieldName "waivers[$wi].approvedOn"
        if ($approvedDate -gt $evaluationDate) {
            throw "C19 waivers[$wi] failed closed: approvedOn '$($w['approvedOn'])' is in the future relative to evaluationDate '$evaluationDateStr'."
        }
        try {
            $expiryDate = $approvedDate.AddDays($expDaysInt)
        }
        catch {
            throw "C19 waivers[$wi] failed closed: waiver expiry date overflow."
        }
        if ($expiryDate -lt $evaluationDate) {
            throw "C19 waivers[$wi] failed closed: expired on '$($expiryDate.ToString('yyyy-MM-dd', [System.Globalization.CultureInfo]::InvariantCulture))' before evaluationDate '$evaluationDateStr'."
        }
    }
}

# 5. Environment, residency, and unsupported target checks
if ($c19.Contains('hostPlacement') -and [string]$c19['hostPlacement'] -ceq 'azure-local') {
    throw "Unsupported C19 hostPlacement 'azure-local' for FederalAVD v1 Azure IaaS templates."
}
if ($c19.Contains('profileStorageType') -and [string]$c19['profileStorageType'] -ceq 'local-smb') {
    throw "Unsupported C19 profileStorageType 'local-smb' for FederalAVD v1 (expected azure-files or anf)."
}
$isolationClass = if ($c19.Contains('isolationClass') -and $null -ne $c19['isolationClass']) { [string]$c19['isolationClass'] } else { 'standard' }
if ($isolationClass -ceq 'sovereign-enclave') {
    throw "Unsupported C19 isolationClass 'sovereign-enclave'."
}

$cloud = if ($c19.Contains('cloud') -and -not [string]::IsNullOrWhiteSpace([string]$c19['cloud'])) {
    [string]$c19['cloud']
}
elseif ($isolationClass -ceq 'sovereign-usgov') {
    'usgov'
}
else {
    'commercial'
}
if ($cloud -cnotin @('commercial', 'usgov')) {
    throw "Unsupported C19 cloud '$cloud'."
}
if ($cloud -ceq 'commercial' -and $isolationClass -ceq 'sovereign-usgov') {
    throw "Contradiction: C19 cloud='commercial' cannot combine with isolationClass='sovereign-usgov'."
}
if ($cloud -ceq 'usgov' -and $Location -notmatch '\Ausgov') {
    throw "Cloud/location contradiction: cloud='usgov' requires usgov* region, got '$Location'."
}
if ($cloud -ceq 'commercial' -and $Location -match '\Ausgov') {
    throw "Cloud/location contradiction: cloud='commercial' cannot target usgov region '$Location'."
}

$residency = $c19['residency']
if ($residency -isnot [System.Collections.IDictionary] -or -not $residency.Contains('required') -or $residency['required'] -isnot [bool]) {
    throw 'C19 residency.required must be a boolean.'
}
$resRegions = @($residency['regions'] | ForEach-Object { [string]$_ })
if ([bool]$residency['required']) {
    if ($resRegions.Count -eq 0) {
        throw 'C19 residency.required=true requires non-empty residency.regions.'
    }
    if ($resRegions -cnotcontains $Location) {
        throw "Location '$Location' is outside required C19 residency.regions [$($resRegions -join ', ')]."
    }
}

# 6. Strict identity mapping
$idConstraints = [string]$c19['identityConstraints']
$hasExplicitId = $PSBoundParameters.ContainsKey('IdentitySolution') -and -not [string]::IsNullOrWhiteSpace($IdentitySolution)
$resolvedIdentity = switch ($idConstraints) {
    'entra-ds' {
        if ($hasExplicitId -and $IdentitySolution -cne 'EntraDomainServices') {
            throw "Incompatible -IdentitySolution '$IdentitySolution' for identityConstraints='entra-ds' (requires EntraDomainServices)."
        }
        'EntraDomainServices'
    }
    'entra-only' {
        if (-not $hasExplicitId) {
            throw "Ambiguous identityConstraints='entra-only' requires explicit -IdentitySolution ('EntraId' or 'EntraKerberos-CloudOnly')."
        }
        if ($IdentitySolution -cnotin @('EntraId', 'EntraKerberos-CloudOnly')) {
            throw "Incompatible -IdentitySolution '$IdentitySolution' for identityConstraints='entra-only'."
        }
        $IdentitySolution
    }
    'hybrid-ad' {
        if (-not $hasExplicitId) {
            throw "Ambiguous identityConstraints='hybrid-ad' requires explicit -IdentitySolution ('ActiveDirectoryDomainServices' or 'EntraKerberos-Hybrid')."
        }
        if ($IdentitySolution -cnotin @('ActiveDirectoryDomainServices', 'EntraKerberos-Hybrid')) {
            throw "Incompatible -IdentitySolution '$IdentitySolution' for identityConstraints='hybrid-ad'."
        }
        $IdentitySolution
    }
    'undecided' {
        if (-not $hasExplicitId) {
            throw "identityConstraints='undecided' requires explicit -IdentitySolution."
        }
        $IdentitySolution
    }
    default {
        throw "Unsupported C19 identityConstraints '$idConstraints'."
    }
}

# 7. Resolve deployment path, safety defaults, networking, storage, monitoring, and meters
$existingHub = [string]$c19['existingHub']
$infraPosture = if ($c19.Contains('infraPosture') -and $null -ne $c19['infraPosture']) { [string]$c19['infraPosture'] } else { '' }
$complianceProfile = if ($c19.Contains('complianceProfile') -and $null -ne $c19['complianceProfile']) { [string]$c19['complianceProfile'] } else { 'standard' }
$useHsmByPosture = ($complianceProfile -ceq 'itar-cui') -or ($isolationClass -in @('regulated-itar-cui', 'cleanroom'))

$resolvedPath = if ($PSBoundParameters.ContainsKey('PathOverride') -and -not [string]::IsNullOrWhiteSpace($PathOverride)) {
    $PathOverride
}
elseif ($IsLab -and $existingHub -ceq 'none' -and ($infraPosture -in @('', 'near-zero')) -and $resolvedIdentity -ceq 'EntraKerberos-CloudOnly' -and -not $useHsmByPosture) {
    'poc'
}
else {
    'standard'
}

$mat = $contract['pathMatrix'][$resolvedPath]
if (@($mat['clouds']) -cnotcontains $cloud) {
    throw "Cloud '$cloud' is not supported for resolved path '$resolvedPath'."
}
if (@($mat['identitySolutions']) -cnotcontains $resolvedIdentity) {
    throw "IdentitySolution '$resolvedIdentity' is not compatible with path '$resolvedPath'."
}
if ($resolvedPath -ceq 'automated' -and $resolvedIdentity -ceq 'EntraId') {
    throw "Path 'automated' forbids identitySolution='EntraId'."
}

$maxPrefixLen = if ($resolvedPath -ceq 'automated') { 10 } else { 14 }
if ($VirtualMachineNamePrefix.Length -gt $maxPrefixLen) {
    throw "VirtualMachineNamePrefix '$VirtualMachineNamePrefix' length ($($VirtualMachineNamePrefix.Length)) exceeds maximum $maxPrefixLen for path '$resolvedPath'."
}

$useHsm = $useHsmByPosture -or ($resolvedPath -ceq 'automated')

# Networking & ARM resource IDs
if (-not [string]::IsNullOrWhiteSpace($ExistingVnetResourceId)) {
    [void](Test-ArmResourceIdSemantic -ResourceId $ExistingVnetResourceId -ExpectedProviderAndType 'Microsoft.Network/virtualNetworks' -ApprovedSubscriptions @($normApprovedSubs) -RepoRoot $effectiveRepoRoot)
}
if (-not [string]::IsNullOrWhiteSpace($ExistingSubnetResourceId)) {
    [void](Test-ArmResourceIdSemantic -ResourceId $ExistingSubnetResourceId -ExpectedProviderAndType 'Microsoft.Network/virtualNetworks/subnets' -ApprovedSubscriptions @($normApprovedSubs) -RepoRoot $effectiveRepoRoot)
}

$deployNetworking = if ($resolvedPath -ceq 'poc' -or $existingHub -in @('azure-hub', 'vwan', 'other') -or -not [string]::IsNullOrWhiteSpace($ExistingSubnetResourceId)) {
    $false
}
else {
    $true
}

if ($resolvedPath -in @('standard', 'automated') -and -not $deployNetworking -and [string]::IsNullOrWhiteSpace($ExistingSubnetResourceId)) {
    throw "Path '$resolvedPath' with deployNetworking=false (existingHub='$existingHub') requires -ExistingSubnetResourceId."
}

$resolvedRouting = $null
if ($deployNetworking) {
    $resolvedRouting = if ($PSBoundParameters.ContainsKey('DefaultRouting') -and -not [string]::IsNullOrWhiteSpace($DefaultRouting)) { $DefaultRouting } else { 'nat' }
    if ($resolvedRouting -ceq 'nva') {
        if ([string]::IsNullOrWhiteSpace($NvaIpAddress) -or -not $ipv4Rx.IsMatch($NvaIpAddress)) {
            throw "DefaultRouting='nva' requires a valid -NvaIpAddress."
        }
    }
}

# Safety defaults
$externalAttachEligible = [bool]$IsLab
$keyVaultEnablePurgeProtection = (-not $IsLab) -or [bool]$ReuseExistingKeyVault
$kvRetentionDays = if ($keyVaultEnablePurgeProtection) {
    [int]$limits['hsmPurgeProtectedDefaultRetentionDays']
}
else {
    [int]$limits['hsmMinRetentionDays']
}
$keyManagementDisks = if ($useHsm) { 'CustomerManagedHSM' } else { 'PlatformManaged' }
$hsmRetentionDays = if ($IsLab -and -not $ReuseExistingKeyVault -and $resolvedPath -cne 'automated') {
    [int]$limits['hsmMinRetentionDays']
}
else {
    [int]$limits['hsmPurgeProtectedDefaultRetentionDays']
}

# Sizing, Storage, Monitoring
$sampleBand = if ($c19.Contains('sampleBand') -and $null -ne $c19['sampleBand']) { [string]$c19['sampleBand'] } else { '' }
$derivedHosts = switch ($sampleBand) {
    '10-25'  { 2 }
    '26-100' { 4 }
    '100+'   { 8 }
    default  { 1 }
}
$resolvedHosts = if ($PSBoundParameters.ContainsKey('SessionHostCount')) {
    if ($SessionHostCount -lt 1 -or $SessionHostCount -gt 500) {
        throw "SessionHostCount ($SessionHostCount) must be between 1 and 500."
    }
    $SessionHostCount
}
else {
    $derivedHosts
}

$derivedFilesGiB = switch ($sampleBand) {
    '10-25'  { 250 }
    '26-100' { 500 }
    '100+'   { 1000 }
    default  { 100 }
}

$resolvedVmSize = if ($PSBoundParameters.ContainsKey('VirtualMachineSize') -and -not [string]::IsNullOrWhiteSpace($VirtualMachineSize)) {
    if (-not $vmSizeRx.IsMatch($VirtualMachineSize)) {
        throw "Invalid VirtualMachineSize '$VirtualMachineSize'."
    }
    $VirtualMachineSize
}
elseif ($resolvedPath -ceq 'poc' -and $Location -ceq 'centralus') {
    'Standard_D2as_v6'
}
else {
    'Standard_D4ads_v5'
}

$profileSolution = if ($c19.Contains('profileSolution') -and $null -ne $c19['profileSolution']) { [string]$c19['profileSolution'] } else { '' }
$deployFSLogix = switch ($profileSolution) {
    'fslogix'    { $true }
    'local-only' { $false }
    default      { [bool]$mat['defaultDeployFSLogixStorage'] }
}

$storageBackend = if ($c19.Contains('profileStorageType') -and [string]$c19['profileStorageType'] -ceq 'anf') { 'anf' } else { 'azureFiles' }
$deploySharedServices = ($resolvedPath -cne 'poc')
$enableMonitoring = if ($resolvedPath -ceq 'standard' -or $infraPosture -ceq 'enterprise') { $true } else { [bool]$mat['defaultEnableMonitoring'] }

$usageAssumptions = [ordered]@{}
if ($deployFSLogix) {
    if ($storageBackend -ceq 'anf') {
        $usageAssumptions['anfCapacityPoolTiB'] = [double]$limits['anfPoolSizeTiBDefault']
    }
    else {
        $usageAssumptions['filesProvisionedGiB'] = [double]$derivedFilesGiB
    }
}
if ($deployNetworking -and $resolvedRouting -ceq 'nat') {
    $usageAssumptions['natGatewayDataProcessedGb'] = 1.0
}
elseif ($deployNetworking -and $resolvedRouting -ceq 'nva') {
    $usageAssumptions['nvaDataProcessedGb'] = 1.0
}
if ($enableMonitoring) {
    $usageAssumptions['dcrDropProcessingGb'] = 1.0
}

$config = [ordered]@{
    schema                       = 'deploy-config/v1'
    federalAvdRef                = $normFederalAvdRef
    labRunId                     = $LabRunId
    path                         = $resolvedPath
    cloud                        = $cloud
    location                     = $Location
    tenantId                     = $normTenantId
    approvedSubscriptions        = @($normApprovedSubs.ToArray())
    targetSubscriptionId         = $normTargetSub
    identifier                   = $Identifier
    virtualMachineNamePrefix     = $VirtualMachineNamePrefix
    identitySolution             = $resolvedIdentity
    isLab                        = [bool]$IsLab
    teardownDeadlineUtc          = $TeardownDeadlineUtc
    horizonDays                  = $horizonDays
    sessionHostCount             = $resolvedHosts
    virtualMachineSize           = $resolvedVmSize
    deployNetworking             = $deployNetworking
    deploySharedServices         = $deploySharedServices
    deployFSLogixStorage         = $deployFSLogix
    enableMonitoring             = $enableMonitoring
    reuseExistingKeyVault        = [bool]$ReuseExistingKeyVault
    keyVaultEnablePurgeProtection = $keyVaultEnablePurgeProtection
    keyVaultRetentionInDays      = $kvRetentionDays
    keyManagementDisks           = $keyManagementDisks
    enableVmAutoShutdown         = $true
    externalAttachEligible       = $externalAttachEligible
}

if ($deployNetworking -and -not [string]::IsNullOrWhiteSpace($resolvedRouting)) {
    $config['defaultRouting'] = $resolvedRouting
    if ($resolvedRouting -ceq 'nva') {
        $config['nvaIpAddress'] = $NvaIpAddress
    }
}
if (-not [string]::IsNullOrWhiteSpace($ExistingVnetResourceId)) {
    $config['existingVnetResourceId'] = $ExistingVnetResourceId
}
if (-not [string]::IsNullOrWhiteSpace($ExistingSubnetResourceId)) {
    $config['existingSubnetResourceId'] = $ExistingSubnetResourceId
}
if ($deployFSLogix) {
    $config['storageBackend'] = $storageBackend
    $config['fslogixKeyManagementStorage'] = if ($useHsm) { 'CustomerManagedHSM' } else { 'PlatformManaged' }
}
if ($useHsm) {
    $config['hsmRetentionDays'] = $hsmRetentionDays
}
if ($resolvedPath -ceq 'automated') {
    $config['failedSessionHostCleanupPolicy'] = 'KeepOne'
}
if ($enableMonitoring) {
    $config['logAnalyticsDailyQuotaGb'] = [double]$limits['defaultDailyQuotaGb']
    $config['logAnalyticsOverrunUsd'] = [double]$limits['defaultLogAnalyticsOverrunUsd']
}
if ($usageAssumptions.Count -gt 0) {
    $config['usageAssumptions'] = $usageAssumptions
}

# Populate deterministic unknownCeilings >= minFloorUsd for every unresolved offline meter
$prices = Get-DeployPrices -Config $config -NowUtc $nowUtcRef -RepoRoot $effectiveRepoRoot
$estProbe = Get-DeployCostEstimate -Config $config -PriceData $prices -RepoRoot $effectiveRepoRoot
if ($estProbe.UnresolvedUnknowns.Count -gt 0) {
    $shortHours = [decimal]$contract['cleanupDefaults']['shortMonthDivisorHours']
    $ceilings = [ordered]@{}
    $preferredDefaults = @{
        'managedHsm:StandardB1'       = 3000.0
        'anf:capacityPoolTiB'         = 600.0
        'anf:flexibleThroughput'      = 50.0
        'recoveryServicesVault:Base'  = 25.0
        'backupVault:Base'            = 15.0
        'logAnalytics:PerGB2018'      = 15.0
        'dcr:DropProcessing'          = 5.0
        'privateEndpoint:DataProcessed' = 5.0
        'privateDnsZone:Zone'         = 1.0
        'privateDns:Queries'          = 1.0
        'natGateway:DataProcessed'    = 5.0
        'nva:DataProcessed'           = 5.0
        'network:InterAzEgress'       = 5.0
    }
    foreach ($mk in $estProbe.UnresolvedUnknowns) {
        $mDef = $contract['meterDefinitions'] | Where-Object { [string]$_['meterKey'] -eq $mk } | Select-Object -First 1
        if ($preferredDefaults.ContainsKey($mk)) {
            $ceilings[$mk] = [double]$preferredDefaults[$mk]
        }
        elseif ($null -ne $mDef) {
            $floor = [decimal]$mDef['minFloorUsd']
            $effFloor = if ($mk -eq 'managedHsm:StandardB1') { $floor * $shortHours } else { $floor }
            $ceilings[$mk] = [double][math]::Round([math]::Max($effFloor * [decimal]1.5, [decimal]1.0), 2)
        }
        else {
            $ceilings[$mk] = 200.0
        }
    }
    $config['unknownCeilings'] = $ceilings
}

# Validate against deploy-config.schema.json and verify zero unresolved cost unknowns
[void](Test-DeployJsonSchema -Data $config -Schema $bundle.ConfigSchema -ThrowOnError)
$estVerified = Get-DeployCostEstimate -Config $config -PriceData $prices -RepoRoot $effectiveRepoRoot
if ($estVerified.UnresolvedUnknowns.Count -gt 0) {
    throw "Compiled deploy-config/v1 still has unresolved unknown cost meters: $($estVerified.UnresolvedUnknowns -join ', ')."
}
if ($estVerified.SmallCeilingWarnings.Count -gt 0) {
    throw "Compiled deploy-config/v1 triggered small unknown ceiling warnings: $($estVerified.SmallCeilingWarnings -join '; ')."
}

# 8. Optional hardened atomic write
if (-not [string]::IsNullOrWhiteSpace($OutputPath)) {
    $safeOut = Assert-SafeLocalPath -Path $OutputPath -Purpose 'OutputPath'
    if ((Test-IsInsideGitRepo -Path $safeOut) -and -not $AllowInRepo) {
        throw "Refusing -OutputPath inside a git working tree ('$safeOut') without -AllowInRepo."
    }
    if (Test-IsOneDrivePath -Path $safeOut) {
        throw "Refusing OneDrive-synced -OutputPath '$safeOut'."
    }
    $targetFile = if (Test-Path -LiteralPath $safeOut -PathType Container) {
        Join-Path $safeOut 'deploy-config.json'
    }
    else {
        $safeOut
    }
    $parentDir = [System.IO.Path]::GetDirectoryName($targetFile)
    $jsonOut = [System.Text.Json.JsonSerializer]::Serialize(
        $config,
        [object],
        [System.Text.Json.JsonSerializerOptions]@{ WriteIndented = $true }
    )
    [void](Write-AtomicHardenedFile -Path $targetFile -Content ($jsonOut + "`n") -BaseDirectory $parentDir)
}

return $config
