#Requires -Version 7.4
# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
<#
.SYNOPSIS
    Runs the AVD Migration Factory pipeline (or an individual stage) from PowerShell 7.4+ or Azure Cloud Shell.

.DESCRIPTION
    Top-level PowerShell entry point for avd-migration-factory, matching the operator workflow of
    avd-landing-zone and avd-current-state.

    Wraps the Layer A and Layer B engine stages (check-pins, generate-synthetic, join, gate, analyze,
    design, waves, approve, bind, runbooks, verify) and emits structured <<<AVDMF-STATE {...} AVDMF-STATE>>>
    blocks for operator review and downstream tooling.

.EXAMPLE
    ./Invoke-AvdMigrationFactory.ps1 -Stage All -SyntheticSize hybrid-rds-vdi

.EXAMPLE
    ./Invoke-AvdMigrationFactory.ps1 -Stage Waves -EngagementPath ./run/engagement -Affinity enforce -Bandwidth warn -Capacity enforce -StampReady enforce

.EXAMPLE
    ./Invoke-AvdMigrationFactory.ps1 -Stage Verify -EngagementPath ./run/engagement -Wave 0
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [ValidateSet('All', 'CheckPins', 'Synthetic', 'Join', 'Gate', 'Analyze', 'Design', 'Waves', 'Approve', 'Bind', 'Runbooks', 'Verify')]
    [string] $Stage = 'All',

    [string] $EngagementPath = './run/engagement',

    [string] $VaultPath = './run/vault',

    [string] $OutputPath = './run/bound',

    [ValidateSet('small-avd', 'small-rds', 'hybrid-rds-vdi', 'enterprise-scale')]
    [string] $SyntheticSize = 'hybrid-rds-vdi',

    [ValidateSet('tier-1-config', 'tier-1-none', 'tier-2-insights', 'tier-3-external')]
    [string] $TelemetryTier = 'tier-3-external',

    [int] $Seed = 42,

    [ValidateSet('enforce', 'warn', 'off')]
    [string] $Affinity = 'enforce',

    [ValidateSet('enforce', 'warn', 'off')]
    [string] $Bandwidth = 'enforce',

    [ValidateSet('enforce', 'warn', 'off')]
    [string] $Capacity = 'enforce',

    [ValidateSet('enforce', 'warn', 'off')]
    [string] $StampReady = 'enforce',

    [string] $Reviewer = 'lead-architect',

    [ValidateSet('approved', 'rejected')]
    [string] $Decision = 'approved',

    [string] $Rationale = 'Approved via Invoke-AvdMigrationFactory.ps1',

    [switch] $AcceptLowConfidence,

    [int] $Wave = 0,

    [string] $AfterUsagePath = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$repoRoot = $PSScriptRoot
$srcPath = Join-Path $repoRoot 'src'
if (-not (Test-Path -LiteralPath $srcPath)) {
    throw "Cannot locate src directory at '$srcPath'. Run Invoke-AvdMigrationFactory.ps1 from the repository root."
}

function Resolve-PythonCommand {
    if (Get-Command 'py' -ErrorAction SilentlyContinue) {
        $null = & py -3.12 --version 2>$null
        if ($LASTEXITCODE -eq 0) {
            return @{ Exe = 'py'; PrefixArgs = @('-3.12') }
        }
    }
    foreach ($candidate in @('python3', 'python')) {
        if (Get-Command $candidate -ErrorAction SilentlyContinue) {
            return @{ Exe = $candidate; PrefixArgs = @() }
        }
    }
    throw 'Python 3.12+ is required on PATH (python3, py -3.12, or python).'
}

function Invoke-AvdmfCli {
    [CmdletBinding(SupportsShouldProcess = $true)]
    param(
        [Parameter(Mandatory)]
        [string[]] $CliArgs,
        [Parameter(Mandatory)]
        [string] $Description
    )
    if (-not $PSCmdlet.ShouldProcess($EngagementPath, $Description)) {
        $dryRunState = @{
            stage      = ($CliArgs[0])
            status     = 'whatif-skipped'
            engagement = $EngagementPath
        } | ConvertTo-Json -Compress
        Write-Output "<<<AVDMF-STATE $dryRunState AVDMF-STATE>>>"
        return
    }

    $py = Resolve-PythonCommand
    $prevPythonPath = $env:PYTHONPATH
    try {
        $env:PYTHONPATH = $srcPath
        $fullArgs = @() + $py.PrefixArgs + @('-m', 'avdmf.cli') + $CliArgs
        & $py.Exe @fullArgs
        if ($LASTEXITCODE -ne 0) {
            throw "avdmf.cli $($CliArgs -join ' ') exited with code $LASTEXITCODE."
        }
    }
    finally {
        $env:PYTHONPATH = $prevPythonPath
    }
}

$normalizedArchetype = if ($SyntheticSize -eq 'small-rds') { 'small-avd' } else { $SyntheticSize }

switch ($Stage) {
    'CheckPins' {
        Invoke-AvdmfCli -CliArgs @('check-pins') -Description 'Verify pinned upstream schemas and standards'
    }
    'Synthetic' {
        Invoke-AvdmfCli -CliArgs @(
            'generate-synthetic',
            '--engagement', $EngagementPath,
            '--archetype', $normalizedArchetype,
            '--telemetry-tier', $TelemetryTier,
            '--seed', "$Seed",
            '--vault', $VaultPath
        ) -Description "Generate synthetic estate ($normalizedArchetype)"
    }
    'Join' {
        Invoke-AvdmfCli -CliArgs @('join', '--engagement', $EngagementPath) -Description 'Join C11, C19, C21 and measured-usage'
    }
    'Gate' {
        Invoke-AvdmfCli -CliArgs @('gate', '--engagement', $EngagementPath) -Description 'Evaluate 7-category readiness gate'
    }
    'Analyze' {
        Invoke-AvdmfCli -CliArgs @('analyze', '--engagement', $EngagementPath) -Description 'Analyze personas, concurrency and sizing'
    }
    'Design' {
        Invoke-AvdmfCli -CliArgs @('design', '--engagement', $EngagementPath) -Description 'Shard stamps and emit C14 target-state-manifest'
    }
    'Waves' {
        Invoke-AvdmfCli -CliArgs @(
            'waves',
            '--engagement', $EngagementPath,
            '--affinity', $Affinity,
            '--bandwidth', $Bandwidth,
            '--capacity', $Capacity,
            '--stamp-ready', $StampReady
        ) -Description 'Solve migration waves with 4-factor constraints'
    }
    'Approve' {
        $appArgs = @(
            'approve',
            '--engagement', $EngagementPath,
            '--reviewer', $Reviewer,
            '--decision', $Decision,
            '--rationale', $Rationale
        )
        if ($AcceptLowConfidence) {
            $appArgs += '--accept-low-confidence'
        }
        Invoke-AvdmfCli -CliArgs $appArgs -Description 'Record C14 manifest approval'
    }
    'Bind' {
        Invoke-AvdmfCli -CliArgs @(
            'bind',
            '--engagement', $EngagementPath,
            '--vault', $VaultPath,
            '--output', $OutputPath
        ) -Description 'Bind Layer B Bicep parameters, cutover scripts, Wave Runbook Packages and C17 run records'
    }
    'Runbooks' {
        Invoke-AvdmfCli -CliArgs @(
            'runbooks',
            '--engagement', $EngagementPath,
            '--vault', $VaultPath,
            '--output', $OutputPath
        ) -Description 'Render Wave Runbook Packages (MOP, CAB change package, comms, hypercare/BAU)'
    }
    'Verify' {
        $verArgs = @(
            'verify',
            '--engagement', $EngagementPath,
            '--wave', "$Wave"
        )
        if ($AfterUsagePath) {
            $verArgs += @('--after', $AfterUsagePath)
        }
        Invoke-AvdmfCli -CliArgs $verArgs -Description "Verify post-cutover parity for wave $Wave"
    }
    'All' {
        Invoke-AvdmfCli -CliArgs @('check-pins') -Description 'Verify pinned upstream schemas and standards'
        if (-not (Test-Path -LiteralPath (Join-Path $EngagementPath 'c11-facts.json'))) {
            Invoke-AvdmfCli -CliArgs @(
                'generate-synthetic',
                '--engagement', $EngagementPath,
                '--archetype', $normalizedArchetype,
                '--telemetry-tier', $TelemetryTier,
                '--seed', "$Seed",
                '--vault', $VaultPath
            ) -Description "Generate synthetic estate ($normalizedArchetype)"
        }
        Invoke-AvdmfCli -CliArgs @('join', '--engagement', $EngagementPath) -Description 'Join C11, C19, C21 and measured-usage'
        Invoke-AvdmfCli -CliArgs @('gate', '--engagement', $EngagementPath) -Description 'Evaluate 7-category readiness gate'
        Invoke-AvdmfCli -CliArgs @('analyze', '--engagement', $EngagementPath) -Description 'Analyze personas, concurrency and sizing'
        Invoke-AvdmfCli -CliArgs @('design', '--engagement', $EngagementPath) -Description 'Shard stamps and emit C14 target-state-manifest'
        Invoke-AvdmfCli -CliArgs @(
            'waves',
            '--engagement', $EngagementPath,
            '--affinity', $Affinity,
            '--bandwidth', $Bandwidth,
            '--capacity', $Capacity,
            '--stamp-ready', $StampReady
        ) -Description 'Solve migration waves with 4-factor constraints'
        $appArgs = @(
            'approve',
            '--engagement', $EngagementPath,
            '--reviewer', $Reviewer,
            '--decision', $Decision,
            '--rationale', $Rationale
        )
        if ($AcceptLowConfidence) {
            $appArgs += '--accept-low-confidence'
        }
        Invoke-AvdmfCli -CliArgs $appArgs -Description 'Record C14 manifest approval'
        Invoke-AvdmfCli -CliArgs @(
            'bind',
            '--engagement', $EngagementPath,
            '--vault', $VaultPath,
            '--output', $OutputPath
        ) -Description 'Bind Layer B Bicep parameters, cutover scripts and C17 run records'
        Invoke-AvdmfCli -CliArgs @(
            'verify',
            '--engagement', $EngagementPath,
            '--wave', "$Wave"
        ) -Description "Verify post-cutover parity for wave $Wave"
    }
}
