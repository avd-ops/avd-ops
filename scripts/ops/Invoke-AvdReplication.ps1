# Community research project, not for production, provided as is; not affiliated with the author's employer or Microsoft.
#requires -Version 7.2

<#
.SYNOPSIS
    Runnable Cloud Shell / local pwsh helper and checklist for H1.4 clean-room replication (make replicate).

    .DESCRIPTION
    Executes or prints the self-contained H1.4 replication checklist with zero dependency on any
    standing Azure run store, GitHub Actions OIDC, or private maintainer tooling (Decisions 0026 and 0032):
      - Initializes a private replication repo with -PublicSafe so git history stays open-source-safe
        from commit 1 (raw outputs stay gitignored/local or in an optional forever-private -RawArchiveRepo;
        after replication completes and passes a full-history leak check, the repo can be moved public on avd-ops).
      - Makes preflight checks explicit before deploy: 2x regional vCPU quota headroom (for rotation
        and recovery), "AVD Users" / "AVD Admins" group lookup or creation, soft-deleted Key Vault
        recovery (-Fix), and explicit Graph consent vs -Planes azure.
      - Enforces -SubscriptionNames <target> and explicit -Planes on avd_current_state_collector.ps1 so
        sibling subscriptions or unrelated tenant policies do not bleed into C21 scores.
      - Wires avd-toolkit/standards/scripts/check_evidence.py and a full-history leak check before open sourcing.

    Default mode prints the $0 preflight checklist and exact runnable commands. Pass -Execute to run
    the workflow interactively in Cloud Shell / local pwsh (supports -WhatIf).

.EXAMPLE
    ./scripts/ops/Invoke-AvdReplication.ps1 -SubscriptionName "my-lab-sub" -Location centralus -Planes azure -PrivateRepo "<owner>/avd-private"

.EXAMPLE
    ./scripts/ops/Invoke-AvdReplication.ps1 -SubscriptionName "my-lab-sub" -Location centralus -Planes azure,entra -PrivateRepo "<owner>/avd-private" -Execute -WhatIf
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter()]
    [string]$SubscriptionName = '<target-subscription>',

    [Parameter()]
    [ValidatePattern('^[a-z0-9]+$')]
    [string]$Location = 'centralus',

    [Parameter()]
    [ValidateScript({
        foreach ($p in $_) {
            if ($p -eq 'all') { throw "Explicit -Planes required; 'all' is not allowed during clean-room replication." }
            if ($p -notin @('azure', 'entra', 'intune', 'm365', 'power-platform')) { throw "Unsupported plane '$p'." }
        }
        $true
    })]
    [string[]]$Planes = @('azure'),

    [Parameter()]
    [ValidatePattern('^[a-z0-9]{2,8}$')]
    [string]$NamePrefix = 'avdlz',

    [Parameter()]
    [ValidateSet('dev', 'test', 'prod')]
    [string]$Environment = 'dev',

    [Parameter()]
    [string]$ParameterFile = 'parameters/dev.bicepparam',

    [Parameter()]
    [ValidateRange(1, 200)]
    [int]$SessionHostCount = 1,

    [Parameter()]
    [ValidatePattern('^Standard_[A-Za-z0-9_]+$')]
    [string]$SessionHostVmSize = 'Standard_E4as_v5',

    [Parameter()]
    [string]$UsersGroup = 'AVD Users',

    [Parameter()]
    [string]$AdminsGroup = 'AVD Admins',

    [Parameter()]
    [string]$PrivateRepo = '',

    [Parameter()]
    [string]$RawArchiveRepo = '',

    [Parameter()]
    [ValidateSet('Keep')]
    [string]$TeardownLogs = 'Keep',

    [Parameter()]
    [string]$WorkspaceRoot = $HOME,

    # Ref for avd-toolkit/deploy (parameter name kept for CLI/test parity).
    [Parameter()]
    [ValidatePattern('^[A-Za-z0-9._/-]+$')]
    [string]$LandingZoneRef = 'main',

    # Ref for avd-inspect (parameter name kept for CLI/test parity).
    [Parameter()]
    [ValidatePattern('^[A-Za-z0-9._/-]+$')]
    [string]$CurrentStateRef = 'main',

    # Ref for avd-toolkit/standards (parameter name kept for CLI/test parity).
    [Parameter()]
    [ValidatePattern('^[A-Za-z0-9._/-]+$')]
    [string]$AssessRef = 'main',

    [Parameter()]
    [switch]$Execute,

    [Parameter()]
    [switch]$PassThru
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Test-AvdReplicationConfig {
    <#
    .SYNOPSIS
        Validates replication parameters (explicit subscription, explicit planes, TeardownLogs Keep).
    #>
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][AllowEmptyString()][string]$SubscriptionName,
        [Parameter(Mandatory)][AllowEmptyCollection()][string[]]$Planes,
        [string]$TeardownLogs = 'Keep',
        [string]$PrivateRepo = '',
        [string]$RawArchiveRepo = '',
        [string]$LandingZoneRef = 'main',
        [string]$CurrentStateRef = 'main',
        [string]$AssessRef = 'main',
        [switch]$RequireConcrete
    )
    if ([string]::IsNullOrWhiteSpace($SubscriptionName)) {
        throw 'SubscriptionName is required so sibling subscriptions do not bleed into C21 scores.'
    }
    if ($RequireConcrete -and $SubscriptionName -match '^<.*>$') {
        throw "Pass a concrete -SubscriptionName (got placeholder '$SubscriptionName')."
    }
    $cleanPlanes = @($Planes | Where-Object { -not [string]::IsNullOrWhiteSpace($_) } | ForEach-Object { $_.Trim().ToLowerInvariant() } | Select-Object -Unique)
    if ($cleanPlanes.Count -eq 0) {
        throw 'Pass at least one explicit plane via -Planes (e.g. azure or azure,entra).'
    }
    if ($cleanPlanes -contains 'all') {
        throw "Explicit -Planes required; 'all' is not allowed because unconsented planes alter C21 coverage."
    }
    $allowedPlanes = @('azure', 'entra', 'intune', 'm365', 'power-platform')
    foreach ($p in $cleanPlanes) {
        if ($allowedPlanes -notcontains $p) { throw "Unsupported plane '$p'." }
    }
    if ($TeardownLogs -ne 'Keep') {
        throw "Clean-room replication requires -TeardownLogs Keep so raw evidence is preserved."
    }
    if ($PrivateRepo -and $PrivateRepo -notmatch '^[A-Za-z0-9_.-]+/[A-Za-z0-9._-]+$') {
        throw "PrivateRepo must be in '<owner>/<repo>' format (got '$PrivateRepo')."
    }
    if ($RawArchiveRepo -and $RawArchiveRepo -notmatch '^[A-Za-z0-9_.-]+/[A-Za-z0-9._-]+$') {
        throw "RawArchiveRepo must be in '<owner>/<repo>' format (got '$RawArchiveRepo')."
    }
    if ($RawArchiveRepo -and $PrivateRepo -and ($RawArchiveRepo -eq $PrivateRepo)) {
        throw 'RawArchiveRepo must be a separate forever-private repo so raw C17/log exports never enter the public-safe replication repo.'
    }
    if ($RequireConcrete -and ([string]::IsNullOrWhiteSpace($PrivateRepo) -or $PrivateRepo -match '^<.*>/')) {
        throw 'Pass a concrete -PrivateRepo "<owner>/<repo>" for storing open-source-safe replication artifacts.'
    }
    $needsGraph = @($cleanPlanes | Where-Object { $_ -in @('entra', 'intune', 'm365') }).Count -gt 0
    return [pscustomobject]@{
        SubscriptionName   = $SubscriptionName
        Planes             = $cleanPlanes
        RequiresGraph      = $needsGraph
        TeardownLogs       = $TeardownLogs
        PrivateRepo        = $PrivateRepo
        RawArchiveRepo     = $RawArchiveRepo
        Pins               = [ordered]@{
            LandingZoneRef  = $LandingZoneRef
            CurrentStateRef = $CurrentStateRef
            AssessRef       = $AssessRef
        }
    }
}

function Format-AvdRepoRefSync {
    param(
        [Parameter(Mandatory)][string]$RepoDir,
        [Parameter(Mandatory)][string]$Ref
    )
    if ($Ref -in @('main', 'master')) {
        return "git -C '$RepoDir' checkout -q $Ref && git -C '$RepoDir' pull -q --ff-only"
    }
    return "git -C '$RepoDir' fetch --tags --force -q origin && git -C '$RepoDir' checkout -q $Ref"
}

function Get-AvdReplicationPreflightChecklist {
    <#
    .SYNOPSIS
        Builds the explicit pre-deploy preflight checklist (2x vCPU headroom, AVD groups, Key Vault -Fix, Graph vs -Planes azure).
    #>
    [CmdletBinding()]
    [OutputType([object[]])]
    param(
        [Parameter(Mandatory)][string]$SubscriptionName,
        [Parameter(Mandatory)][string]$Location,
        [Parameter(Mandatory)][string[]]$Planes,
        [int]$SessionHostCount = 1,
        [string]$SessionHostVmSize = 'Standard_E4as_v5',
        [string]$UsersGroup = 'AVD Users',
        [string]$AdminsGroup = 'AVD Admins'
    )
    $needsGraph = @($Planes | Where-Object { $_ -in @('entra', 'intune', 'm365') }).Count -gt 0
    $headroomHosts = $SessionHostCount * 2
    $graphNote = if ($needsGraph) {
        "Explicit Graph consent required (Planes: $($Planes -join ', ')): run Connect-AvdLandingZone.ps1 and verify read scopes via Get-MgContext before running collector."
    } else {
        "Collector scoped to -Planes azure (zero Graph read consent needed for C11/C21 Azure collection); pass -SkipTenant on post-deploy readiness if tenant Graph consent is withheld."
    }
    return @(
        [pscustomobject]@{
            Id     = 'preflight-quota-2x'
            Check  = "Regional vCPU quota in '$Location' with 2x headroom ($headroomHosts x $SessionHostVmSize)"
            Detail = "Blue/green rotation and recovery drills temporarily run 2x hosts concurrently; preflight checks $headroomHosts hosts."
        }
        [pscustomobject]@{
            Id     = 'preflight-entra-groups'
            Check  = "Entra groups '$UsersGroup' and '$AdminsGroup' lookup or creation"
            Detail = 'Test-AvdLandingZoneReadiness.ps1 -PreDeployment -Fix looks up or creates both groups by name and adds the operator with -AddMeToGroups.'
        }
        [pscustomobject]@{
            Id     = 'preflight-keyvault-recover'
            Check  = 'Soft-deleted purge-protected Key Vault recovery (-Fix)'
            Detail = 'Recovers any 90-day soft-deleted Key Vault blocking the prefix before deploy.sh runs.'
        }
        [pscustomobject]@{
            Id     = 'preflight-graph-scope'
            Check  = 'Explicit Graph consent vs -Planes azure'
            Detail = $graphNote
        }
        [pscustomobject]@{
            Id     = 'preflight-sub-scope'
            Check  = "Subscription scope pinned to '$SubscriptionName'"
            Detail = 'Enforces -SubscriptionNames on collector and -SubscriptionName on validator so sibling subscriptions never bleed into C21 scores.'
        }
    )
}

function Get-AvdReplicationPlan {
    <#
    .SYNOPSIS
        Generates the deterministic, zero-OIDC / zero-standing-run-store replication stages and commands.
    #>
    [CmdletBinding()]
    [OutputType([object[]])]
    param(
        [Parameter(Mandatory)][string]$SubscriptionName,
        [Parameter(Mandatory)][string]$Location,
        [Parameter(Mandatory)][string[]]$Planes,
        [string]$NamePrefix = 'avdlz',
        [string]$Environment = 'dev',
        [string]$ParameterFile = 'parameters/dev.bicepparam',
        [int]$SessionHostCount = 1,
        [string]$SessionHostVmSize = 'Standard_E4as_v5',
        [string]$UsersGroup = 'AVD Users',
        [string]$AdminsGroup = 'AVD Admins',
        [string]$PrivateRepo = '<owner>/avd-private',
        [string]$RawArchiveRepo = '',
        [string]$WorkspaceRoot = '$HOME',
        [string]$LandingZoneRef = 'main',
        [string]$CurrentStateRef = 'main',
        [string]$AssessRef = 'main'
    )
    $repoParts = $PrivateRepo -split '/', 2
    $privateOwner = if ($repoParts.Count -eq 2) { $repoParts[0] } else { '<owner>' }
    $privateName = if ($repoParts.Count -eq 2) { $repoParts[1] } else { 'avd-private' }
    $planeArg = ($Planes -join ',')
    $needsGraph = @($Planes | Where-Object { $_ -in @('entra', 'intune', 'm365') }).Count -gt 0
    $headroomHosts = $SessionHostCount * 2
    $tkDeployDir = if ($LandingZoneRef -eq $AssessRef) { "$WorkspaceRoot/avd-toolkit" } else { "$WorkspaceRoot/avd-toolkit-deploy" }
    $tkStandardsDir = if ($LandingZoneRef -eq $AssessRef) { "$WorkspaceRoot/avd-toolkit" } else { "$WorkspaceRoot/avd-toolkit-standards" }
    $lzDir = "$tkDeployDir/deploy"
    $csDir = "$WorkspaceRoot/avd-inspect"
    $opsDir = "$WorkspaceRoot/avd-ops"
    $assessDir = "$tkStandardsDir/standards"
    $privDir = "$WorkspaceRoot/$privateName"
    $rawOut = "$privDir/runs/raw"
    $redactedOut = "$privDir/runs/redacted"

    $preflightLines = @(
        "Set-Location '$lzDir'"
    )
    if ($needsGraph) {
        $preflightLines += './scripts/ops/Connect-AvdLandingZone.ps1'
    }
    $preflightLines += @(
        "./scripts/ops/Test-AvdLandingZoneReadiness.ps1 -PreDeployment -ParameterFile '$ParameterFile' -Location '$Location' -UsersGroup '$UsersGroup' -AdminsGroup '$AdminsGroup' -SessionHostCount $headroomHosts -SessionHostVmSize '$SessionHostVmSize' -Fix -AddMeToGroups"
        "Set-Location '$csDir'"
        "./avd_deployment_validator.ps1 -Mode PreDeployment -SubscriptionName '$SubscriptionName' -Location '$Location' -SessionHostCount $headroomHosts -SessionHostVmSize '$SessionHostVmSize' -OutputPath '$rawOut'"
    )

    $postLines = @(
        "Set-Location '$lzDir'"
    )
    if ($needsGraph) {
        $postLines += "./scripts/ops/Test-AvdLandingZoneReadiness.ps1 -NamePrefix '$NamePrefix' -Environment '$Environment' -Fix -AllowHostStart"
    } else {
        $postLines += "./scripts/ops/Test-AvdLandingZoneReadiness.ps1 -NamePrefix '$NamePrefix' -Environment '$Environment' -Fix -SkipTenant -AllowHostStart"
    }
    $postLines += @(
        "Set-Location '$csDir'"
        "./avd_current_state_collector.ps1 -SubscriptionNames '$SubscriptionName' -Planes $planeArg -OutputPath '$rawOut'"
        "./avd_deployment_validator.ps1 -Mode PostDeployment -SubscriptionName '$SubscriptionName' -Planes $planeArg -OutputPath '$rawOut'"
        "./avd_current_state_facts.ps1 -PackagePath '$rawOut' -KeyPath '$privDir/vault/.brain/facts.key' -NewKey -OutputPath '$redactedOut' -Assess"
        "./avd_current_state_drift.ps1 -ProposeBaseline -OutputPath '$privDir/config'"
    )

    $stage4Commands = @(
        "Set-Location '$lzDir'"
        "./scripts/ops/Stop-AvdRunRecorder.ps1 -Local -BeforeCleanup -NamePrefix '$NamePrefix' -Environment '$Environment'"
        "./scripts/ops/Remove-AvdDemo.ps1 -NamePrefix '$NamePrefix' -Environment '$Environment' -IncludeLandingZone -DiscardLastCopy -Force"
        "./scripts/ops/Stop-AvdRunRecorder.ps1 -Local -Status torn-down"
    )
    if ($RawArchiveRepo) {
        $stage4Commands += "./scripts/ops/Stop-AvdRunRecorder.ps1 -Local -Status torn-down -CopyTo github -PrivateRepo '$RawArchiveRepo'"
    }
    $stage4Commands += "git -C '$privDir' add runs/redacted/ && git -C '$privDir' commit -m 'Record H1.4 redacted replication summary' && git -C '$privDir' push"

    return @(
        [pscustomobject]@{
            Stage    = '0-private-companion-and-c17'
            Title    = 'Pin release tags/refs, initialize public-safe replication repo, and start local C17 run recorder'
            Commands = @(
                (Format-AvdRepoRefSync -RepoDir $tkDeployDir -Ref $LandingZoneRef)
                $(if ($AssessRef -ne $LandingZoneRef) { Format-AvdRepoRefSync -RepoDir $tkStandardsDir -Ref $AssessRef })
                (Format-AvdRepoRefSync -RepoDir $csDir -Ref $CurrentStateRef)
                "Set-Location '$opsDir'"
                "./scripts/ops/Initialize-AvdPrivateRepo.ps1 -RepoName '$privateName' -Owner '$privateOwner' -Path '$privDir' -PublicSafe"
                "Set-Location '$lzDir'"
                "./scripts/ops/Start-AvdRunRecorder.ps1 -Local -ParameterFile '$ParameterFile' -Location '$Location'"
            )
        }
        [pscustomobject]@{
            Stage    = '1-preflight'
            Title    = 'Run explicit preflight (2x vCPU headroom, AVD groups, soft-deleted KV -Fix, Graph vs -Planes)'
            Commands = $preflightLines
        }
        [pscustomobject]@{
            Stage    = '2-deploy'
            Title    = 'Deploy baseline landing zone into isolated target subscription'
            Commands = @(
                "Set-Location '$lzDir'"
                "bash ./scripts/deploy/deploy.sh -p '$ParameterFile' -l '$Location' -s '$SubscriptionName' --users-group '$UsersGroup' --admins-group '$AdminsGroup'"
            )
        }
        [pscustomobject]@{
            Stage    = '3-collect-assess-baseline'
            Title    = 'Collect with enforced -SubscriptionNames and explicit -Planes, emit C11/C21, propose drift baseline'
            Commands = $postLines
        }
        [pscustomobject]@{
            Stage    = '4-teardown-keep-logs'
            Title    = 'Export logs locally (-TeardownLogs Keep), tear down, and commit only redacted summaries'
            Commands = $stage4Commands
        }
        [pscustomobject]@{
            Stage    = '5-validate-and-open-source'
            Title    = 'Validate redacted evidence, run full-history leak check, and publish to avd-ops'
            Commands = @(
                "python3 '$assessDir/scripts/check_evidence.py' '$redactedOut/submission.json'"
                "git -C '$privDir' log -p --all | rg -n '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}' ; gitleaks detect --source '$privDir'"
            )
        }
    )
}

if ($MyInvocation.InvocationName -ne '.') {
    $cfg = Test-AvdReplicationConfig -SubscriptionName $SubscriptionName -Planes $Planes -TeardownLogs $TeardownLogs -PrivateRepo $PrivateRepo -RawArchiveRepo $RawArchiveRepo -LandingZoneRef $LandingZoneRef -CurrentStateRef $CurrentStateRef -AssessRef $AssessRef -RequireConcrete:$Execute
    $checklist = Get-AvdReplicationPreflightChecklist -SubscriptionName $cfg.SubscriptionName -Location $Location -Planes $cfg.Planes -SessionHostCount $SessionHostCount -SessionHostVmSize $SessionHostVmSize -UsersGroup $UsersGroup -AdminsGroup $AdminsGroup
    $effectivePrivateRepo = if ($cfg.PrivateRepo) { $cfg.PrivateRepo } else { '<owner>/avd-private' }
    $stages = Get-AvdReplicationPlan -SubscriptionName $cfg.SubscriptionName -Location $Location -Planes $cfg.Planes -NamePrefix $NamePrefix -Environment $Environment -ParameterFile $ParameterFile -SessionHostCount $SessionHostCount -SessionHostVmSize $SessionHostVmSize -UsersGroup $UsersGroup -AdminsGroup $AdminsGroup -PrivateRepo $effectivePrivateRepo -RawArchiveRepo $cfg.RawArchiveRepo -WorkspaceRoot $WorkspaceRoot -LandingZoneRef $LandingZoneRef -CurrentStateRef $CurrentStateRef -AssessRef $AssessRef

    if (-not $Execute) {
        Write-Host "H1.4 Clean-Room Replication Checklist (make replicate) [$($cfg.Planes -join ',')]" -ForegroundColor White
        Write-Host "  Subscription  : $($cfg.SubscriptionName)"
        Write-Host "  Location      : $Location"
        Write-Host "  TeardownLogs  : $($cfg.TeardownLogs)"
        Write-Host "  PrivateRepo   : $effectivePrivateRepo"
        Write-Host "  Pins          : avd-toolkit/deploy=$LandingZoneRef, avd-inspect=$CurrentStateRef, avd-toolkit/standards=$AssessRef"
        Write-Host ''
        Write-Host 'Explicit Preflight Checks:' -ForegroundColor Cyan
        foreach ($item in $checklist) {
            Write-Host "  [ ] $($item.Check)"
            Write-Host "      $($item.Detail)" -ForegroundColor DarkGray
        }
        foreach ($st in $stages) {
            Write-Host ''
            Write-Host "Stage $($st.Stage): $($st.Title)" -ForegroundColor Cyan
            foreach ($cmd in $st.Commands) {
                Write-Host "  $cmd"
            }
        }
        if ($PassThru) {
            [pscustomobject]@{ Config = $cfg; Checklist = $checklist; Stages = $stages }
        }
        exit 0
    }

    $tkDeployRoot = if ($LandingZoneRef -eq $AssessRef) { Join-Path $WorkspaceRoot 'avd-toolkit' } else { Join-Path $WorkspaceRoot 'avd-toolkit-deploy' }
    $tkStandardsRoot = if ($LandingZoneRef -eq $AssessRef) { Join-Path $WorkspaceRoot 'avd-toolkit' } else { Join-Path $WorkspaceRoot 'avd-toolkit-standards' }
    $lzRoot = Join-Path $tkDeployRoot 'deploy'
    $csRoot = Join-Path $WorkspaceRoot 'avd-inspect'
    $assessRoot = Join-Path $tkStandardsRoot 'standards'
    foreach ($reqDir in @($lzRoot, $csRoot, $assessRoot)) {
        if (-not (Test-Path -LiteralPath $reqDir -PathType Container)) {
            throw "Required sibling repo checkout not found at '$reqDir'. Clone avd-toolkit and avd-inspect under '$WorkspaceRoot'."
        }
    }

    $initPrivate = Join-Path $PSScriptRoot 'Initialize-AvdPrivateRepo.ps1'
    $repoParts = $cfg.PrivateRepo -split '/', 2
    $privDir = Join-Path $WorkspaceRoot $repoParts[1]
    if ($PSCmdlet.ShouldProcess($cfg.PrivateRepo, 'Initialize public-safe replication repo and local C17 run folder')) {
        & $initPrivate -RepoName $repoParts[1] -Owner $repoParts[0] -Path $privDir -PublicSafe
        & (Join-Path $lzRoot 'scripts/ops/Start-AvdRunRecorder.ps1') -Local -ParameterFile (Join-Path $lzRoot $ParameterFile) -Location $Location
    }

    if ($PSCmdlet.ShouldProcess($cfg.SubscriptionName, 'Run explicit preflight checks (2x quota headroom, AVD groups, soft-deleted KV -Fix)')) {
        if ($cfg.RequiresGraph) {
            & (Join-Path $lzRoot 'scripts/ops/Connect-AvdLandingZone.ps1')
        }
        $readinessArgs = @{
            PreDeployment     = $true
            ParameterFile     = (Join-Path $lzRoot $ParameterFile)
            Location          = $Location
            UsersGroup        = $UsersGroup
            AdminsGroup       = $AdminsGroup
            SessionHostCount  = ($SessionHostCount * 2)
            SessionHostVmSize = $SessionHostVmSize
            Fix               = $true
            AddMeToGroups     = $true
        }
        & (Join-Path $lzRoot 'scripts/ops/Test-AvdLandingZoneReadiness.ps1') @readinessArgs
        & (Join-Path $csRoot 'avd_deployment_validator.ps1') -Mode PreDeployment -SubscriptionName $cfg.SubscriptionName -Location $Location -SessionHostCount ($SessionHostCount * 2) -SessionHostVmSize $SessionHostVmSize -OutputPath (Join-Path $privDir 'runs/raw')
    }

    Write-Host ''
    Write-Host 'Preflight complete. Continue Stages 2-5 from the checklist above when ready to incur Azure spend:' -ForegroundColor Yellow
    foreach ($st in ($stages | Where-Object { $_.Stage -notin @('0-private-companion-and-c17', '1-preflight') })) {
        Write-Host "  [$($st.Stage)] $($st.Title)"
        foreach ($cmd in $st.Commands) { Write-Host "    $cmd" }
    }
    if ($PassThru) {
        [pscustomobject]@{ Config = $cfg; Checklist = $checklist; Stages = $stages }
    }
}
