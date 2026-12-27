# Personal project, not for production, provided as is; not affiliated with the author's employer or Microsoft.
#Requires -Version 7.0

<#
.SYNOPSIS
Orchestrates pinned Azure/FederalAVD deployments, spend gates, resume reconciliation, handoff exports, and ordered lab teardown.

.DESCRIPTION
PowerShell 7+ CLI orchestration harness backed by FederalAvdDeploy.psm1.
Implements the same Azure/FederalAVD state machine, written-cost-estimate/v2 spend gates, security guardrails,
and federalavd-handoff/v1 contract as /deploy/ with zero external TUI, JSON-Schema, or az CLI dependencies.

.PARAMETER ConfigFile
Path to a deploy-config/v1 JSON configuration file validated against site/deploy/deploy-config.schema.json.

.PARAMETER IntakeFile
Optional Step 0 local intake JSON file (for example, avd-assess C19 or avd-current-state C11 facts).

.PARAMETER FederalAvdPath
Path to a local Azure/FederalAVD git checkout verified fail-closed against the pinned 40-character commit SHA.

.PARAMETER Resume
Path to an existing deploy-checkpoint.json file validated against site/deploy/deploy-checkpoint.schema.json.

.PARAMETER TenantId
Explicit Microsoft Entra tenant GUID required alongside ApprovedSubscriptions in unattended Resume or Teardown runs.

.PARAMETER ApprovedSubscriptions
Explicit array of approved Azure subscription GUIDs allowed to receive queries, deployments, or teardown actions.

.PARAMETER ApprovedKeyVaults
Explicit Key Vault name allowlist required when UseKeyVaultLookup is enabled in unattended runs.

.PARAMETER Teardown
Runs Step 7 ordered multi-resource-group teardown in dry-run mode by default unless Execute is also supplied.

.PARAMETER Execute
Executes Step 7 teardown mutations after verifying lab markers, live deployment-operation ownership, and DiscardLastCopy.

.PARAMETER DiscardLastCopy
Explicit confirmation required before Teardown with Execute deletes logs, evidence, or backup recovery points.

.PARAMETER Unattended
Enables non-interactive execution, prohibiting Read-Host prompts and enforcing deterministic exit-code precedence.

.PARAMETER LivePricing
Opt-in live query to the Azure Retail Prices API for Commercial standing and active meters with atomic snapshot fallback.

.PARAMETER OutputPath
Hardened local directory outside git working trees for checkpoints, handoffs, summary reports, and optional masked logs.

.PARAMETER AllowInRepo
Explicit override allowing OutputPath inside a git working tree while restricting output to summary-public-redacted.md only.

.PARAMETER Log
Enables the opt-in structured write-through masked JSONL logger inside OutputPath (incompatible with Debug).

.PARAMETER HeadlessDeviceCode
Uses device-code authentication instead of interactive browser or WAM sign-in for Az.Accounts.

.PARAMETER UseKeyVaultLookup
Retrieves active secureString deployment parameters from Azure Key Vault SecretValue after vault and expiry validation.

.PARAMETER ApproveEstimate
Pre-approved finite positive USD spending ceiling compared against totalCeilingUsd in unattended runs.

.PARAMETER ApproveEstimateDigest
Lowercase 64-character SHA-256 hex digest matching canonical resolvedConfig plus written-cost-estimate/v2.

.PARAMETER ApprovalExpiresUtc
Optional ISO-8601 UTC Z expiration timestamp bounding unattended approval validity.

.PARAMETER ConfirmManagedHsmSoftDeleteBilling
Explicit acknowledgment required whenever resolved defaults activate CustomerManagedHSM soft-delete hourly billing.

.PARAMETER GoBatchRef
Auditable operator spend-approval reference matching 'go batch <id> $<amount>' with amount >= totalCeilingUsd.

.PARAMETER AllowSmallUnknownCeiling
Explicit opt-in allowing an unknown meter ceiling below the contract-pinned minFloorUsd threshold.

.PARAMETER SmallCeilingJustification
Mandatory rationale (max 240 characters) recorded in writtenCostEstimate when AllowSmallUnknownCeiling is supplied.

.PARAMETER AllowExtendedDeadline
Explicit opt-in allowing teardownDeadlineUtc beyond the 14-day lab maximum on Interactive or Config runs; requires ExtendedDeadlineJustification.

.PARAMETER ExtendedDeadlineJustification
Mandatory non-empty rationale (max 240 characters, control/ANSI stripped) persisted in deploy-checkpoint.json when AllowExtendedDeadline is supplied.

.PARAMETER NowUtc
Optional deterministic UTC reference timestamp (ISO-8601 Z or DateTimeOffset) used for deadline, horizon, pricing, and resume checks.

.PARAMETER EstimateOnly
Validates ConfigFile against deploy-config.schema.json and runs offline Get-DeployCostEstimate without Azure mutations or Az sign-in.
#>
[CmdletBinding(DefaultParameterSetName = 'Interactive')]
param(
    [Parameter(Mandatory, ParameterSetName = 'Config')]
    [string]$ConfigFile,

    [Parameter(ParameterSetName = 'Interactive')]
    [Parameter(ParameterSetName = 'Config')]
    [string]$IntakeFile,

    [Parameter(ParameterSetName = 'Interactive')]
    [Parameter(ParameterSetName = 'Config')]
    [Parameter(ParameterSetName = 'Resume')]
    [string]$FederalAvdPath,

    [Parameter(Mandatory, ParameterSetName = 'Resume')]
    [Parameter(ParameterSetName = 'Teardown')]
    [string]$Resume,

    [Parameter(ParameterSetName = 'Resume')]
    [Parameter(ParameterSetName = 'Teardown')]
    [string]$TenantId,

    [Parameter(ParameterSetName = 'Resume')]
    [Parameter(ParameterSetName = 'Teardown')]
    [string[]]$ApprovedSubscriptions = @(),

    [Parameter(ParameterSetName = 'Interactive')]
    [Parameter(ParameterSetName = 'Config')]
    [Parameter(ParameterSetName = 'Resume')]
    [string[]]$ApprovedKeyVaults = @(),

    [Parameter(Mandatory, ParameterSetName = 'Teardown')]
    [switch]$Teardown,

    [Parameter(ParameterSetName = 'Teardown')]
    [switch]$Execute,

    [Parameter(ParameterSetName = 'Teardown')]
    [switch]$DiscardLastCopy,

    [Parameter(ParameterSetName = 'Config')]
    [Parameter(ParameterSetName = 'Resume')]
    [Parameter(ParameterSetName = 'Teardown')]
    [switch]$Unattended,

    [Parameter(ParameterSetName = 'Interactive')]
    [Parameter(ParameterSetName = 'Config')]
    [Parameter(ParameterSetName = 'Resume')]
    [switch]$LivePricing,

    [Parameter()]
    [string]$OutputPath,

    [Parameter()]
    [switch]$AllowInRepo,

    [Parameter()]
    [switch]$Log,

    [Parameter()]
    [switch]$HeadlessDeviceCode,

    [Parameter(ParameterSetName = 'Interactive')]
    [Parameter(ParameterSetName = 'Config')]
    [Parameter(ParameterSetName = 'Resume')]
    [switch]$UseKeyVaultLookup,

    [Parameter(ParameterSetName = 'Config')]
    [Parameter(ParameterSetName = 'Resume')]
    [decimal]$ApproveEstimate = 0,

    [Parameter(ParameterSetName = 'Config')]
    [Parameter(ParameterSetName = 'Resume')]
    [string]$ApproveEstimateDigest,

    [Parameter(ParameterSetName = 'Config')]
    [Parameter(ParameterSetName = 'Resume')]
    [string]$ApprovalExpiresUtc,

    [Parameter(ParameterSetName = 'Config')]
    [Parameter(ParameterSetName = 'Resume')]
    [switch]$ConfirmManagedHsmSoftDeleteBilling,

    [Parameter(ParameterSetName = 'Config')]
    [Parameter(ParameterSetName = 'Resume')]
    [string]$GoBatchRef,

    [Parameter(ParameterSetName = 'Config')]
    [Parameter(ParameterSetName = 'Resume')]
    [switch]$AllowSmallUnknownCeiling,

    [Parameter(ParameterSetName = 'Config')]
    [Parameter(ParameterSetName = 'Resume')]
    [string]$SmallCeilingJustification,

    [Parameter(ParameterSetName = 'Interactive')]
    [Parameter(ParameterSetName = 'Config')]
    [switch]$AllowExtendedDeadline,

    [Parameter(ParameterSetName = 'Interactive')]
    [Parameter(ParameterSetName = 'Config')]
    [string]$ExtendedDeadlineJustification,

    [Parameter()]
    [DateTimeOffset]$NowUtc = [DateTimeOffset]::UtcNow,

    [Parameter(ParameterSetName = 'Config')]
    [switch]$EstimateOnly
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$modulePath = Join-Path $PSScriptRoot 'FederalAvdDeploy.psm1'
Import-Module -Name $modulePath -Force

$exitCode = 0
$debugRequested = $PSBoundParameters.ContainsKey('Debug')

try {
    if ($Log -and $debugRequested) {
        throw 'Cannot combine -Log with -Debug.'
    }

    Register-DeployCancellationHandlers

    $cliParams = @{
        ParameterSetName                   = $PSCmdlet.ParameterSetName
        ConfigFile                         = $ConfigFile
        IntakeFile                         = $IntakeFile
        FederalAvdPath                     = $FederalAvdPath
        Resume                             = $Resume
        TenantId                           = $TenantId
        ApprovedSubscriptions              = $ApprovedSubscriptions
        ApprovedKeyVaults                  = $ApprovedKeyVaults
        Teardown                           = $Teardown
        Execute                            = $Execute
        DiscardLastCopy                    = $DiscardLastCopy
        Unattended                         = $Unattended
        LivePricing                        = $LivePricing
        OutputPath                         = $OutputPath
        AllowInRepo                        = $AllowInRepo
        Log                                = $Log
        HeadlessDeviceCode                 = $HeadlessDeviceCode
        UseKeyVaultLookup                  = $UseKeyVaultLookup
        ApproveEstimate                    = $ApproveEstimate
        ApproveEstimateDigest              = $ApproveEstimateDigest
        ApprovalExpiresUtc                 = $ApprovalExpiresUtc
        ConfirmManagedHsmSoftDeleteBilling = $ConfirmManagedHsmSoftDeleteBilling
        GoBatchRef                         = $GoBatchRef
        AllowSmallUnknownCeiling           = $AllowSmallUnknownCeiling
        SmallCeilingJustification          = $SmallCeilingJustification
        AllowExtendedDeadline              = $AllowExtendedDeadline
        ExtendedDeadlineJustification      = $ExtendedDeadlineJustification
        NowUtc                             = $NowUtc
        EstimateOnly                       = $EstimateOnly
        DebugRequested                     = $debugRequested
    }

    $resultCode = Invoke-FederalAvdCli @cliParams
    $exitCode = Resolve-DeployExitCodePrecedence -CurrentCode $exitCode -CandidateCode ([int]$resultCode)
}
catch {
    $safeErr = Protect-DeploySecrets -InputText $_.Exception.Message
    Write-Error $safeErr -ErrorAction Continue
    $exitCode = Resolve-DeployExitCodePrecedence -CurrentCode $exitCode -CandidateCode 1
}
finally {
    try {
        Close-DeployLogger
        Unregister-DeployCancellationHandlers
        Clear-RunScopedMaskValues
    }
    catch {
        $exitCode = Resolve-DeployExitCodePrecedence -CurrentCode $exitCode -CandidateCode 1
    }
}

exit $exitCode
