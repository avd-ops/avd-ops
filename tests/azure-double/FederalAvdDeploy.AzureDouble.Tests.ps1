# Personal project, not for production, provided as is; not affiliated with the author's employer or Microsoft.
#Requires -Version 7.0
#Requires -Modules @{ ModuleName = 'Pester'; ModuleVersion = '5.5.0'; MaximumVersion = '5.99.99' }

BeforeAll {
    if ($env:AVDOPS_AZURE_DOUBLE_SPIKE -ne '1') {
        return
    }

    $script:TenantId = '11111111-1111-4111-8111-111111111111'
    $script:SubId = '22222222-2222-4222-8222-222222222222'
    $script:UnmarkedSubId = '22222222-2222-4222-8222-222222222223'
    $script:ClientAppId = '33333333-3333-4333-8333-333333333333'
    $script:ClientSpId = '44444444-4444-4444-8444-444444444444'
    $script:SpikeSecret = $null
    $script:Stage1RemoveRgCompat = $false
    $script:Stage1GetRgByTagCompat = $false
    $script:CreatedStubs = [System.Collections.Generic.List[string]]::new()
    $script:SpikeTempRoot = $null
    $script:AzureConfigDir = $null

    $script:PrevEnv = @{
        AZURE_CONFIG_DIR                   = $env:AZURE_CONFIG_DIR
        AZURE_CORE_COLLECT_TELEMETRY       = $env:AZURE_CORE_COLLECT_TELEMETRY
        AZURE_CORE_INSTANCE_DISCOVERY      = $env:AZURE_CORE_INSTANCE_DISCOVERY
        AZURE_PS_HTTP_MAX_RETRIES_FOR_429  = $env:AZURE_PS_HTTP_MAX_RETRIES_FOR_429
        AZURE_PS_HTTP_MAX_RETRIES          = $env:AZURE_PS_HTTP_MAX_RETRIES
    }

    function script:ConvertTo-SanitizedDiagnostic {
        [CmdletBinding()]
        param(
            [AllowEmptyString()]
            [string]$Text
        )

        if ([string]::IsNullOrEmpty($Text)) {
            return ''
        }

        $clean = $Text
        if (-not [string]::IsNullOrEmpty($script:SpikeSecret)) {
            $clean = $clean.Replace($script:SpikeSecret, '[REDACTED]')
        }

        # Strip ANSI CSI/OSC/single-char escapes, C0/C1 control chars (preserving LF/TAB), and zero-width/bidi chars
        # (aligned with scripts/ops/check_hygiene.py BIDI_CONTROLS + INVISIBLE_CHARS + U+FEFF).
        $clean = [regex]::Replace($clean, '\x1b\[[0-9;?]*[ -/]*[@-~]', '')
        $clean = [regex]::Replace($clean, '\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)', '')
        $clean = [regex]::Replace($clean, '\x1b[@-Z\\-_]', '')
        $clean = $clean.Replace("`r`n", "`n").Replace("`r", "`n")
        $clean = [regex]::Replace($clean, '[\x00-\x08\x0B\x0C\x0E-\x1F\x7F-\x9F]', '')
        $clean = [regex]::Replace($clean, '[\u00AD\u034F\u061C\u200B-\u200F\u202A-\u202E\u2060-\u2069\uFEFF\uFFF9-\uFFFB]', '')
        $clean = [regex]::Replace($clean, '(?m)^([ \t]*)::', '$1[::] ')
        return $clean
    }

    function script:Write-SpikeDiagnostic {
        [CmdletBinding()]
        param(
            [AllowEmptyString()]
            [string]$Message
        )

        $safe = ConvertTo-SanitizedDiagnostic -Text $Message
        Write-Information -MessageData $safe -InformationAction Continue
    }

    function script:Resolve-AzureDoubleBin {
        [CmdletBinding()]
        param()

        if (-not [string]::IsNullOrWhiteSpace($env:AZURE_DOUBLE_BIN) -and (Test-Path -LiteralPath $env:AZURE_DOUBLE_BIN -PathType Leaf)) {
            return $env:AZURE_DOUBLE_BIN
        }
        $cmd = Get-Command -Name 'azure-double' -ErrorAction SilentlyContinue
        if ($null -ne $cmd) {
            return $cmd.Source
        }
        throw 'Unable to locate azure-double binary via AZURE_DOUBLE_BIN or PATH.'
    }

    function script:Invoke-AzureDoubleCli {
        [CmdletBinding()]
        param(
            [Parameter(Mandatory)]
            [string[]]$Arguments,

            [switch]$IgnoreExitCode
        )

        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        try {
            $raw = & $script:AzureDoubleBin @Arguments 2>&1
            $code = $LASTEXITCODE
        }
        finally {
            $ErrorActionPreference = $prevEap
        }

        $text = (($raw | ForEach-Object { [string]$_ }) -join "`n").Trim()
        if (-not $IgnoreExitCode -and $code -ne 0) {
            $safeOut = ConvertTo-SanitizedDiagnostic -Text $text
            throw "azure-double $($Arguments[0]) failed (exit $code): $safeOut"
        }

        return [pscustomobject]@{
            ExitCode = $code
            Output   = $text
        }
    }

    function script:Clear-SpikeFaultIfPresent {
        [CmdletBinding()]
        param(
            [Parameter(Mandatory)]
            [string]$Name
        )

        $show = Invoke-AzureDoubleCli -Arguments @('fault', 'show', '--name', $Name, '--output', 'json') -IgnoreExitCode
        if ($show.ExitCode -ne 0 -or [string]::IsNullOrWhiteSpace($show.Output)) {
            return
        }

        $parsed = $show.Output | ConvertFrom-Json -AsHashtable
        $ver = ([string]$parsed['etag']).Trim().Trim('"')
        if ([string]::IsNullOrWhiteSpace($ver)) {
            throw "Fault rule '$Name' returned empty etag; cannot delete safely."
        }
        [void](Invoke-AzureDoubleCli -Arguments @('fault', 'delete', '--name', $Name, '--if-match', $ver))
    }

    function script:Invoke-SpikeDeleteRgAndWait {
        [CmdletBinding()]
        param(
            [Parameter(Mandatory)]
            [string]$ResourceGroupName,

            [Parameter(Mandatory)]
            $PinnedContext
        )

        $rgPath = "/subscriptions/$($script:SubId)/resourcegroups/${ResourceGroupName}?api-version=2024-11-01"
        $delResp = Invoke-AzRestMethod -Method DELETE -Path $rgPath -DefaultProfile $PinnedContext -ErrorAction Stop
        if ($null -eq $delResp -or ($delResp.StatusCode -notin @(200, 202, 204, 404))) {
            $sc = if ($null -eq $delResp) { 'null' } else { [string]$delResp.StatusCode }
            throw "ARM RG delete for '$ResourceGroupName' returned unexpected HTTP $sc."
        }

        if ($delResp.StatusCode -eq 202) {
            $futureUtc = [DateTimeOffset]::UtcNow.AddSeconds(15).ToString('yyyy-MM-ddTHH:mm:ssZ', [System.Globalization.CultureInfo]::InvariantCulture)
            try {
                [void](Invoke-AzureDoubleCli -Arguments @('time', 'set', '--instant', $futureUtc))
            }
            finally {
                [void](Invoke-AzureDoubleCli -Arguments @('time', 'synchronize'))
            }
        }

        for ($attempt = 1; $attempt -le 10; $attempt++) {
            $getResp = Invoke-AzRestMethod -Method GET -Path $rgPath -DefaultProfile $PinnedContext -ErrorAction SilentlyContinue
            if ($null -ne $getResp -and $getResp.StatusCode -eq 404) {
                return
            }
            Start-Sleep -Milliseconds 250
        }

        throw "Resource group '$ResourceGroupName' did not settle to HTTP 404 after delete."
    }

    function script:Initialize-SpikeCheckpointArtifact {
        [CmdletBinding()]
        param(
            [Parameter(Mandatory)]
            [string]$LabRunId,

            [Parameter(Mandatory)]
            [string]$ResourceGroupName,

            [Parameter(Mandatory)]
            [string]$DeploymentName
        )

        $artifactRoot = New-HardenedDirectory -Path (Join-Path $script:SpikeTempRoot $LabRunId)
        $cpDir = New-HardenedDirectory -Path (Join-Path $artifactRoot 'run')
        $allowDir = New-HardenedDirectory -Path (Join-Path $artifactRoot 'allowlist')
        $hmacDir = New-HardenedDirectory -Path (Join-Path $artifactRoot 'keys')

        $contractBundle = Get-DeployContract -RepoRoot $script:RepoRoot
        $pinnedSha = [string]$contractBundle.Contract['pinnedSha40']
        $fixturePath = Join-Path $script:RepoRoot 'tests/deploy/fixtures/deploy-checkpoint.valid.json'
        $cp = Read-DeployJsonSafe -Path $fixturePath

        $nowUtc = [DateTimeOffset]::UtcNow
        $startedAtUtc = $nowUtc.AddMinutes(-5).ToString('yyyy-MM-ddTHH:mm:ssZ', [System.Globalization.CultureInfo]::InvariantCulture)
        $completedAtUtc = $nowUtc.AddMinutes(-1).ToString('yyyy-MM-ddTHH:mm:ssZ', [System.Globalization.CultureInfo]::InvariantCulture)
        $deadlineUtc = $nowUtc.AddDays(2).ToString('yyyy-MM-ddTHH:mm:ssZ', [System.Globalization.CultureInfo]::InvariantCulture)
        $rgId = "/subscriptions/$($script:SubId)/resourceGroups/$ResourceGroupName"

        $cp['schema'] = 'deploy-checkpoint/v1'
        $cp['labRunId'] = $LabRunId
        $cp['federalAvdRef'] = $pinnedSha
        $cp['path'] = 'standard'
        $cp['cloud'] = 'commercial'
        $cp['tenantId'] = $script:TenantId
        $cp['approvedSubscriptions'] = @($script:SubId)
        $cp['isLab'] = $true
        $cp['teardownDeadlineUtc'] = $deadlineUtc
        $cp['startedAtUtc'] = $startedAtUtc

        $cfg = $cp['resolvedConfig']
        $cfg['federalAvdRef'] = $pinnedSha
        $cfg['labRunId'] = $LabRunId
        $cfg['path'] = 'standard'
        $cfg['cloud'] = 'commercial'
        $cfg['location'] = 'westus'
        $cfg['tenantId'] = $script:TenantId
        $cfg['approvedSubscriptions'] = @($script:SubId)
        $cfg['targetSubscriptionId'] = $script:SubId
        $cfg['isLab'] = $true
        $cfg['teardownDeadlineUtc'] = $deadlineUtc

        $cp['resolvedConfigDigest'] = Get-Sha256Hex -Text (ConvertTo-CanonicalJson -InputObject $cfg)

        $wce = $cp['writtenCostEstimate']
        $wce['pricedAtUtc'] = $startedAtUtc
        $digestWritten = [ordered]@{}
        foreach ($wk in $wce.Keys) {
            if ($wk -notin @('pricedAtUtc', 'estimateDigest', 'goBatchRef')) {
                $digestWritten[$wk] = $wce[$wk]
            }
        }
        $digestInput = [ordered]@{
            resolvedConfig      = $cfg
            writtenCostEstimate = $digestWritten
        }
        $estDigest = Get-Sha256Hex -Text (ConvertTo-CanonicalJson -InputObject $digestInput)
        $wce['estimateDigest'] = $estDigest
        $wce['goBatchRef'] = "go batch $LabRunId `$300.00"
        $cp['estimateDigest'] = $estDigest

        $cp['stages'] = @(
            [ordered]@{
                stage          = 'standard'
                deploymentName = $DeploymentName
                subscriptionId = $script:SubId
                location       = 'westus'
                status         = 'succeeded'
                startedAtUtc   = $startedAtUtc
                completedAtUtc = $completedAtUtc
                outputs        = [ordered]@{
                    hostResourceGroupId = $rgId
                }
            }
        )
        $cp['createdResourceGroups'] = @($rgId)
        $cp['taggedOwnedResources'] = @()
        $cp['roleAssignmentIds'] = @()
        $cp['roleDefinitionIds'] = @()
        $cp['policyAssignmentIds'] = @()
        $cp['policyDefinitionIds'] = @()
        $cp['locksCreated'] = @()
        $cp['keyVaults'] = @()
        $cp['managedHsms'] = @()
        $cp['blockedResources'] = @()
        $cp['blockedResourceGroups'] = @()
        $cp['completedTeardownSteps'] = @()
        $cp['outputs'] = [ordered]@{
            hostResourceGroupId = $rgId
        }

        $forHmac = [System.Collections.Specialized.OrderedDictionary]::new([System.StringComparer]::Ordinal)
        foreach ($k in $cp.Keys) {
            if ($k -ne 'checkpointHmac') {
                $forHmac[$k] = $cp[$k]
            }
        }
        $cp['checkpointHmac'] = Get-DeployCheckpointHmac -CanonicalPayload (ConvertTo-CanonicalJson -InputObject $forHmac) -KeyDirectory $hmacDir -CreateKeyIfMissing
        [void](Test-DeployJsonSchema -Data $cp -Schema $contractBundle.CheckpointSchema -ThrowOnError)

        $cpPath = Join-Path $cpDir 'deploy-checkpoint.json'
        $cpJson = [System.Text.Json.JsonSerializer]::Serialize($cp, [object], [System.Text.Json.JsonSerializerOptions]@{ WriteIndented = $true })
        [void](Write-AtomicHardenedFile -Path $cpPath -Content $cpJson -BaseDirectory $cpDir)

        $allowPath = Join-Path $allowDir 'lab-subscriptions.json'
        $allowJson = [System.Text.Json.JsonSerializer]::Serialize([ordered]@{ subscriptions = @($script:SubId) }, [object])
        [void](Write-AtomicHardenedFile -Path $allowPath -Content $allowJson -BaseDirectory $allowDir)

        return [pscustomobject]@{
            ArtifactRoot   = $artifactRoot
            CheckpointPath = $cpPath
            AllowlistPath  = $allowPath
            HmacDir        = $hmacDir
            LabRunId       = $LabRunId
            RgResourceId   = $rgId
            DeploymentName = $DeploymentName
            StartedAtUtc   = $startedAtUtc
        }
    }

    $script:RepoRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
    $script:ModulePath = Join-Path $script:RepoRoot 'scripts/deploy/FederalAvdDeploy.psm1'
    Import-Module -Name $script:ModulePath -Force

    $env:AZURE_CORE_COLLECT_TELEMETRY = 'false'
    $env:AZURE_CORE_INSTANCE_DISCOVERY = 'false'
    if ([string]::IsNullOrWhiteSpace($env:AZURE_PS_HTTP_MAX_RETRIES_FOR_429)) {
        $env:AZURE_PS_HTTP_MAX_RETRIES_FOR_429 = '2'
    }
    if ([string]::IsNullOrWhiteSpace($env:AZURE_PS_HTTP_MAX_RETRIES)) {
        $env:AZURE_PS_HTTP_MAX_RETRIES = '1'
    }
    if (Get-Command -Name 'Disable-AzContextAutosave' -ErrorAction SilentlyContinue) {
        [void](Disable-AzContextAutosave -Scope Process -ErrorAction Stop)
    }
    if (Get-Command -Name 'Disable-AzDataCollection' -ErrorAction SilentlyContinue) {
        [void](Disable-AzDataCollection -ErrorAction SilentlyContinue)
    }

    $baseTemp = if (-not [string]::IsNullOrWhiteSpace($env:RUNNER_TEMP)) { $env:RUNNER_TEMP } else { [System.IO.Path]::GetTempPath() }
    $suffix = [System.Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(6)).ToLowerInvariant()
    $script:SpikeTempRoot = New-HardenedDirectory -Path (Join-Path $baseTemp "avdops-double-spike-$suffix")
    $script:AzureConfigDir = New-HardenedDirectory -Path (Join-Path $script:SpikeTempRoot 'az-cli-config')
    $env:AZURE_CONFIG_DIR = $script:AzureConfigDir

    $script:AzureDoubleBin = Resolve-AzureDoubleBin
    if (-not [string]::IsNullOrWhiteSpace($env:AZURE_DOUBLE_SECRET_FILE) -and (Test-Path -LiteralPath $env:AZURE_DOUBLE_SECRET_FILE -PathType Leaf)) {
        $script:SpikeSecret = (Get-Content -LiteralPath $env:AZURE_DOUBLE_SECRET_FILE -Raw -Encoding utf8).Trim()
    }
    elseif (-not [string]::IsNullOrWhiteSpace($env:AVDOPS_SPIKE_SECRET)) {
        # Local manual fallback only; CI always passes AZURE_DOUBLE_SECRET_FILE (0600 file under RUNNER_TEMP).
        $script:SpikeSecret = $env:AVDOPS_SPIKE_SECRET.Trim()
    }
    if ([string]::IsNullOrWhiteSpace($script:SpikeSecret)) {
        throw 'AZURE_DOUBLE_SECRET_FILE (or local AVDOPS_SPIKE_SECRET) must be set when AVDOPS_AZURE_DOUBLE_SPIKE=1.'
    }
    $secSecret = [System.Net.NetworkCredential]::new('', $script:SpikeSecret).SecurePassword
    $cred = [pscredential]::new($script:ClientAppId, $secSecret)

    # Stub ONLY absent unemulated Step 7 cmdlets so surgical Pester Mocks can bind even if an Az.* submodule is absent.
    $optionalStep7Stubs = [ordered]@{
        'Get-AzSubscriptionDeploymentOperation'       = 'param($DeploymentName, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Get-AzResourceGroupDeploymentOperation'      = 'param($ResourceGroupName, $DeploymentName, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Get-AzResource'                              = 'param($ResourceId, $ResourceGroupName, $ResourceType, $Tag, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Get-AzResourceLock'                          = 'param($ResourceGroupName, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Get-AzRecoveryServicesVault'                 = 'param($ResourceGroupName, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Get-AzDataProtectionBackupVault'             = 'param($ResourceGroupName, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Get-AzRecoveryServicesBackupContainer'       = 'param($ContainerType, $Status, $VaultId, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Get-AzRecoveryServicesBackupItem'            = 'param($WorkloadType, $Container, $VaultId, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Disable-AzRecoveryServicesBackupProtection'  = 'param($Item, $VaultId, [switch]$RemoveRecoveryPoints, [switch]$Force, $DefaultProfile); [void]$PSBoundParameters; return $null'
        'Remove-AzDataProtectionBackupInstance'       = 'param($ResourceGroupName, $VaultName, $Name, $DefaultProfile); [void]$PSBoundParameters; return $null'
        'Remove-AzDataProtectionBackupVault'          = 'param($ResourceGroupName, $VaultName, $DefaultProfile); [void]$PSBoundParameters; return $null'
        'Get-AzVM'                                    = 'param($ResourceGroupName, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Remove-AzVM'                                 = 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile); [void]$PSBoundParameters; return $null'
        'Get-AzNetworkInterface'                      = 'param($ResourceGroupName, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Remove-AzNetworkInterface'                   = 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile); [void]$PSBoundParameters; return $null'
        'Get-AzDisk'                                  = 'param($ResourceGroupName, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Remove-AzDisk'                               = 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile); [void]$PSBoundParameters; return $null'
        'Remove-AzWvdApplicationGroup'                = 'param($ResourceGroupName, $Name, $DefaultProfile); [void]$PSBoundParameters; return $null'
        'Remove-AzWvdHostPool'                        = 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile); [void]$PSBoundParameters; return $null'
        'Remove-AzWvdScalingPlan'                     = 'param($ResourceGroupName, $Name, $DefaultProfile); [void]$PSBoundParameters; return $null'
        'Get-AzPublicIpAddress'                       = 'param($ResourceGroupName, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Get-AzNatGateway'                            = 'param($ResourceGroupName, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Get-AzKeyVault'                              = 'param($VaultName, $Location, [switch]$InRemovedState, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Remove-AzKeyVault'                           = 'param($VaultName, $ResourceGroupName, $Location, [switch]$InRemovedState, [switch]$Force, $DefaultProfile); [void]$PSBoundParameters; return $null'
        'Get-AzKeyVaultManagedHsm'                    = 'param($Name, $Location, [switch]$InRemovedState, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Remove-AzKeyVaultManagedHsm'                 = 'param($Name, $ResourceGroupName, [switch]$Force, $DefaultProfile); [void]$PSBoundParameters; return $null'
        'Get-AzOperationalInsightsWorkspace'          = 'param($ResourceGroupName, $Name, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Remove-AzOperationalInsightsWorkspace'       = 'param($ResourceGroupName, $Name, [switch]$ForceDelete, [switch]$Force, $DefaultProfile); [void]$PSBoundParameters; return $null'
        'Get-AzNetAppFilesAccount'                    = 'param($ResourceGroupName, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Get-AzNetAppFilesPool'                       = 'param($ResourceGroupName, $AccountName, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Get-AzNetAppFilesVolume'                     = 'param($ResourceGroupName, $AccountName, $PoolName, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Remove-AzNetAppFilesVolume'                  = 'param($ResourceGroupName, $AccountName, $PoolName, $Name, $DefaultProfile); [void]$PSBoundParameters; return $null'
        'Remove-AzNetAppFilesPool'                    = 'param($ResourceGroupName, $AccountName, $Name, $DefaultProfile); [void]$PSBoundParameters; return $null'
        'Remove-AzNetAppFilesAccount'                 = 'param($ResourceGroupName, $Name, $DefaultProfile); [void]$PSBoundParameters; return $null'
        'Remove-AzPrivateEndpoint'                    = 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile); [void]$PSBoundParameters; return $null'
        'Remove-AzPrivateDnsVirtualNetworkLink'       = 'param($ResourceGroupName, $ZoneName, $Name, $DefaultProfile); [void]$PSBoundParameters; return $null'
        'Get-AzRoleAssignment'                        = 'param($Scope, $DefaultProfile); [void]$PSBoundParameters; return @()'
        'Remove-AzRoleDefinition'                     = 'param($Id, [switch]$Force, $DefaultProfile); [void]$PSBoundParameters; return $null'
    }

    foreach ($entry in $optionalStep7Stubs.GetEnumerator()) {
        if ($null -eq (Get-Command -Name $entry.Key -ErrorAction SilentlyContinue)) {
            $stubSb = [scriptblock]::Create("[CmdletBinding()]`n$($entry.Value)")
            Set-Item -Path "Function:\global:$($entry.Key)" -Value $stubSb
            $script:CreatedStubs.Add($entry.Key)
        }
    }

    if (Get-AzEnvironment -Name 'AzureDouble' -ErrorAction SilentlyContinue) {
        Remove-AzEnvironment -Name 'AzureDouble' -Scope Process -ErrorAction SilentlyContinue | Out-Null
    }
    [void](Add-AzEnvironment -Name 'AzureDouble' `
        -ResourceManagerEndpoint 'https://localhost:7401/' `
        -ActiveDirectoryEndpoint 'https://localhost:7402/' `
        -ActiveDirectoryServiceEndpointResourceId 'https://management.core.windows.net/' `
        -MicrosoftGraphUrl 'https://localhost:7403/' `
        -MicrosoftGraphEndpointResourceId 'https://localhost:7403/' `
        -AzureKeyVaultDnsSuffix 'vault.azure-double.localhost:7404' `
        -AzureKeyVaultServiceEndpointResourceId 'https://vault.azure-double.localhost:7404' `
        -ErrorAction Stop)

    $script:AzContext = Connect-AzAccount -Environment 'AzureDouble' -ServicePrincipal -Credential $cred `
        -Tenant $script:TenantId -Subscription $script:SubId -Scope Process -ErrorAction Stop

    $script:PinContextFn = {
        param($SubscriptionId, $TenantId, $Cloud)
        if ($Cloud -cne 'commercial') {
            throw "Unexpected cloud '$Cloud' for AzureDouble spike."
        }
        $ctx = Set-AzContext -Scope Process -SubscriptionId $SubscriptionId -TenantId $TenantId -ErrorAction Stop
        if ($null -eq $ctx -or $null -eq $ctx.Environment -or $null -eq $ctx.Tenant -or $null -eq $ctx.Subscription) {
            throw 'AzureDouble AzContext is missing Environment, Tenant, or Subscription.'
        }
        if ($ctx.Environment.Name -cne 'AzureDouble') {
            throw "AzureDouble environment mismatch: got '$($ctx.Environment.Name)'."
        }
        if ($ctx.Tenant.Id -ine $TenantId) {
            throw "AzureDouble tenant mismatch: expected '$TenantId', got '$($ctx.Tenant.Id)'."
        }
        if ($ctx.Subscription.Id -ine $SubscriptionId) {
            throw "AzureDouble subscription mismatch: expected '$SubscriptionId', got '$($ctx.Subscription.Id)'."
        }
        return $ctx
    }
}

AfterAll {
    if ($env:AVDOPS_AZURE_DOUBLE_SPIKE -ne '1') {
        return
    }

    try {
        if (Get-Command -Name 'Clear-AzContext' -ErrorAction SilentlyContinue) {
            [void](Clear-AzContext -Scope Process -Force -ErrorAction SilentlyContinue)
        }
    }
    catch {
        Write-SpikeDiagnostic -Message "Clear-AzContext cleanup note: $($_.Exception.Message)"
    }

    try {
        if (Get-Command -Name 'Remove-AzEnvironment' -ErrorAction SilentlyContinue) {
            [void](Remove-AzEnvironment -Name 'AzureDouble' -Scope Process -ErrorAction SilentlyContinue)
        }
    }
    catch {
        Write-SpikeDiagnostic -Message "Remove-AzEnvironment cleanup note: $($_.Exception.Message)"
    }

    function script:Get-AzureDoubleRmRequest {
        [CmdletBinding()]
        param()

        $reqList = Invoke-AzureDoubleCli -Arguments @('request', 'list', '--host', 'resourceManager', '--output', 'json', '--limit', '1000')
        $reqParsed = $reqList.Output | ConvertFrom-Json
        if ($reqParsed -is [System.Collections.IList]) {
            return @($reqParsed)
        }
        elseif ($null -ne $reqParsed -and $reqParsed.PSObject.Properties['requests']) {
            return @($reqParsed.requests)
        }
        elseif ($null -ne $reqParsed -and $reqParsed.PSObject.Properties['items']) {
            return @($reqParsed.items)
        }
        elseif ($null -ne $reqParsed -and $reqParsed.PSObject.Properties['value']) {
            return @($reqParsed.value)
        }
        return @($reqParsed)
    }

    foreach ($stubName in @($script:CreatedStubs)) {
        Remove-Item -Path "Function:\global:$stubName" -Force -ErrorAction SilentlyContinue
    }

    foreach ($kv in $script:PrevEnv.GetEnumerator()) {
        if ($null -eq $kv.Value) {
            Remove-Item -Path "Env:$($kv.Key)" -ErrorAction SilentlyContinue
        }
        else {
            Set-Item -Path "Env:$($kv.Key)" -Value $kv.Value
        }
    }

    foreach ($dirPath in @($script:AzureConfigDir, $script:SpikeTempRoot)) {
        if (-not [string]::IsNullOrWhiteSpace($dirPath) -and (Test-Path -LiteralPath $dirPath)) {
            Remove-Item -LiteralPath $dirPath -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}

Describe 'Stage 1: Zero-Mock Compatibility, Empirical Gate, and 429 Baseline' -Skip:($env:AVDOPS_AZURE_DOUBLE_SPIKE -ne '1') {
    It 'registers AzureDouble in unmodified az CLI and signs in with service principal' {
        $azCmd = Get-Command -Name 'az' -ErrorAction Stop
        $azCmd | Should -Not -BeNullOrEmpty

        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        try {
            & $azCmd.Source cloud unregister --name AzureDouble 2>$null | Out-Null

            & $azCmd.Source cloud register `
                --name AzureDouble `
                --endpoint-resource-manager 'https://localhost:7401' `
                --endpoint-active-directory 'https://localhost:7402' `
                --endpoint-active-directory-resource-id 'https://management.core.windows.net/' `
                --endpoint-microsoft-graph-resource-id 'https://localhost:7403/' `
                --skip-endpoint-discovery | Out-Null
            $LASTEXITCODE | Should -Be 0

            & $azCmd.Source cloud set --name AzureDouble | Out-Null
            $LASTEXITCODE | Should -Be 0

            # --password on argv is strictly for ephemeral loopback credentials on an isolated CI runner.
            & $azCmd.Source login --service-principal `
                --username $script:ClientAppId `
                --password $script:SpikeSecret `
                --tenant $script:TenantId `
                --output none
            $LASTEXITCODE | Should -Be 0

            $acctRaw = (& $azCmd.Source account show --output json | Out-String)
            $LASTEXITCODE | Should -Be 0
            $acct = $acctRaw | ConvertFrom-Json -AsHashtable
            $acct['id'] | Should -Be $script:SubId
            $acct['tenantId'] | Should -Be $script:TenantId
        }
        finally {
            & $azCmd.Source logout 2>$null | Out-Null
            & $azCmd.Source cloud set --name AzureCloud 2>$null | Out-Null
            & $azCmd.Source cloud unregister --name AzureDouble 2>$null | Out-Null
            $ErrorActionPreference = $prevEap
        }
    }

    It 'probes Az.Accounts/Az.Resources compatibility in westus and records empirical api-version/$filter gate' {
        $sub = Get-AzSubscription -SubscriptionId $script:SubId -DefaultProfile $script:AzContext -ErrorAction Stop
        $sub.Id | Should -Be $script:SubId

        $rgProbe = 'rg-avdops-spike-stage1'
        $rgPath = "/subscriptions/$($script:SubId)/resourcegroups/${rgProbe}?api-version=2024-11-01"
        $rgPayload = [ordered]@{
            location = 'westus'
            tags     = [ordered]@{ 'avdops-lab-run' = 'spike-stage1' }
        } | ConvertTo-Json -Depth 4

        try {
            $newCmdOk = $false
            try {
                [void](New-AzResourceGroup -Name $rgProbe -Location 'westus' -Tag @{ 'avdops-lab-run' = 'spike-stage1' } -Force -DefaultProfile $script:AzContext -ErrorAction Stop)
                $newCmdOk = $true
            }
            catch {
                Write-SpikeDiagnostic -Message "Stage 1 New-AzResourceGroup empirical probe note: $($_.Exception.Message)"
                $putResp = Invoke-AzRestMethod -Method PUT -Path $rgPath -Payload $rgPayload -DefaultProfile $script:AzContext -ErrorAction Stop
                $putResp.StatusCode | Should -BeIn @(200, 201)
            }

            $getByNameOk = $false
            try {
                $rgGet = Get-AzResourceGroup -Name $rgProbe -DefaultProfile $script:AzContext -ErrorAction Stop
                $getByNameOk = ($null -ne $rgGet)
            }
            catch {
                Write-SpikeDiagnostic -Message "Stage 1 Get-AzResourceGroup -Name probe note: $($_.Exception.Message)"
            }

            $getByTagOk = $false
            try {
                $rgTagged = @(Get-AzResourceGroup -Tag @{ 'avdops-lab-run' = 'spike-stage1' } -DefaultProfile $script:AzContext -ErrorAction Stop)
                $getByTagOk = ($rgTagged.Count -ge 1)
                $script:Stage1GetRgByTagCompat = $true
            }
            catch {
                $script:Stage1GetRgByTagCompat = $false
                Write-SpikeDiagnostic -Message "Stage 1 Get-AzResourceGroup -Tag probe note: $($_.Exception.Message)"
            }

            try {
                [void](Remove-AzResourceGroup -Name $rgProbe -Force -DefaultProfile $script:AzContext -ErrorAction Stop)
                $script:Stage1RemoveRgCompat = $true
            }
            catch {
                $script:Stage1RemoveRgCompat = $false
                Write-SpikeDiagnostic -Message "Stage 1 Remove-AzResourceGroup empirical gate set Stage1RemoveRgCompat=false: $($_.Exception.Message)"
            }

            $reqList = Invoke-AzureDoubleCli -Arguments @('request', 'list', '--host', 'resourceManager', '--output', 'json', '--limit', '1000')
            $reqParsed = $reqList.Output | ConvertFrom-Json
            $entries = if ($reqParsed -is [System.Collections.IList]) {
                @($reqParsed)
            }
            elseif ($null -ne $reqParsed -and $reqParsed.PSObject.Properties['requests']) {
                @($reqParsed.requests)
            }
            elseif ($null -ne $reqParsed -and $reqParsed.PSObject.Properties['items']) {
                @($reqParsed.items)
            }
            elseif ($null -ne $reqParsed -and $reqParsed.PSObject.Properties['value']) {
                @($reqParsed.value)
            }
            else {
                @($reqParsed)
            }
            $rgReqs = @($entries | Where-Object { $null -ne $_ -and [string]$_.path -match '/resourcegroups' })
            $rgReqs.Count | Should -BeGreaterThan 0

            $apiVersions = @($rgReqs | ForEach-Object {
                $qText = if ($_.PSObject.Properties['query'] -and -not [string]::IsNullOrWhiteSpace([string]$_.query)) {
                    [string]$_.query
                }
                elseif ([string]$_.path -match '\?(.+)$') {
                    $Matches[1]
                }
                else {
                    ''
                }
                if ($qText -match 'api-version=([^&]+)') { $Matches[1] }
            } | Where-Object { -not [string]::IsNullOrWhiteSpace($_) } | Select-Object -Unique)
            $filters = @($rgReqs | ForEach-Object {
                $qText = if ($_.PSObject.Properties['query'] -and -not [string]::IsNullOrWhiteSpace([string]$_.query)) {
                    [string]$_.query
                }
                elseif ([string]$_.path -match '\?(.+)$') {
                    $Matches[1]
                }
                else {
                    ''
                }
                if ($qText -match '(?:^|&)\$filter=([^&]+)') { [System.Uri]::UnescapeDataString($Matches[1]) }
            } | Where-Object { -not [string]::IsNullOrWhiteSpace($_) } | Select-Object -Unique)

            Write-SpikeDiagnostic -Message ("Stage 1 empirical gate: NewRg=$newCmdOk GetByName=$getByNameOk GetByTag=$getByTagOk RemoveRgCompat=$($script:Stage1RemoveRgCompat) ApiVersions=[$($apiVersions -join ',')] Filters=[$($filters -join ' | ')]")
        }
        finally {
            Invoke-SpikeDeleteRgAndWait -ResourceGroupName $rgProbe -PinnedContext $script:AzContext
        }
    }

    It 'probes Key Vault ARM (2026-05-15) and classifies data-plane TLS/named-addressing cleanly' {
        $kvRg = 'rg-avdops-spike-kv'
        $kvName = 'kvavdopsspike01'
        $rgPath = "/subscriptions/$($script:SubId)/resourcegroups/${kvRg}?api-version=2024-11-01"
        $kvPath = "/subscriptions/$($script:SubId)/resourceGroups/$kvRg/providers/Microsoft.KeyVault/vaults/${kvName}?api-version=2026-05-15"

        $rgPayload = [ordered]@{
            location = 'westus'
            tags     = [ordered]@{ 'avdops-lab-run' = 'spike-stage1-kv' }
        } | ConvertTo-Json -Depth 4

        $kvPayload = [ordered]@{
            location   = 'westus'
            properties = [ordered]@{
                sku                     = [ordered]@{ family = 'A'; name = 'standard' }
                tenantId                = $script:TenantId
                enableRbacAuthorization = $false
                accessPolicies          = @(
                    [ordered]@{
                        tenantId    = $script:TenantId
                        objectId    = $script:ClientSpId
                        permissions = [ordered]@{
                            secrets = @('get', 'list', 'set', 'delete')
                        }
                    }
                )
            }
        } | ConvertTo-Json -Depth 8

        $putRg = Invoke-AzRestMethod -Method PUT -Path $rgPath -Payload $rgPayload -DefaultProfile $script:AzContext -ErrorAction Stop
        $putRg.StatusCode | Should -BeIn @(200, 201)

        try {
            $putKv = Invoke-AzRestMethod -Method PUT -Path $kvPath -Payload $kvPayload -DefaultProfile $script:AzContext -ErrorAction Stop
            $putKv.StatusCode | Should -BeIn @(200, 201)

            $dpOutcome = 'verified'
            try {
                if (Get-Command -Name 'Set-AzKeyVaultSecret' -ErrorAction SilentlyContinue) {
                    $dpSec = [System.Net.NetworkCredential]::new('', 'spike-kv-probe-value').SecurePassword
                    [void](Set-AzKeyVaultSecret -VaultName $kvName -Name 'probe-secret' -SecretValue $dpSec -DefaultProfile $script:AzContext -ErrorAction Stop)
                }
                else {
                    $dpOutcome = 'expected-gap:Az.KeyVault-not-installed'
                }
            }
            catch {
                $dpOutcome = "expected-gap:$($_.Exception.Message)"
            }
            Write-SpikeDiagnostic -Message "Stage 1 Key Vault probe: ARM=$($putKv.StatusCode) DataPlane=$dpOutcome"
        }
        finally {
            [void](Invoke-AzRestMethod -Method DELETE -Path $kvPath -DefaultProfile $script:AzContext -ErrorAction SilentlyContinue)
            Invoke-SpikeDeleteRgAndWait -ResourceGroupName $kvRg -PinnedContext $script:AzContext
        }
    }

    It 'injects a direct 429 fault on resourceManager, observes throttling, and deletes rule cleanly' {
        $faultName = 'spike-stage1-429'
        $faultBody = '{"error":{"code":"TooManyRequests","message":"Throttled by spike fault rule."}}'
        Clear-SpikeFaultIfPresent -Name $faultName

        try {
            [void](Invoke-AzureDoubleCli -Arguments @(
                'fault', 'set',
                '--name', $faultName,
                '--host', 'resourceManager',
                '--method', 'GET',
                '--path', "/subscriptions/$($script:SubId)/resourcegroups",
                '--status', '429',
                '--body', $faultBody,
                '--count', '20',
                '--retry-after', '0'
            ))

            $saw429 = $false
            try {
                $resp = Invoke-AzRestMethod -Method GET -Path "/subscriptions/$($script:SubId)/resourcegroups?api-version=2024-11-01" -DefaultProfile $script:AzContext -ErrorAction Stop
                $saw429 = ($null -ne $resp -and $resp.StatusCode -eq 429)
            }
            catch {
                $saw429 = ($_.Exception.Message -match '429|TooManyRequests')
            }
            $saw429 | Should -BeTrue

            $show = Invoke-AzureDoubleCli -Arguments @('fault', 'show', '--name', $faultName, '--output', 'json')
            $showObj = $show.Output | ConvertFrom-Json -AsHashtable
            [int]$showObj['remaining'] | Should -BeLessThan 20
            [int]$showObj['remaining'] | Should -BeGreaterThan 0
        }
        finally {
            Clear-SpikeFaultIfPresent -Name $faultName
        }
    }
}

Describe 'Stage 1b: Context Pinning, Lab Marker, and RG Tag-Ownership Guards' -Skip:($env:AVDOPS_AZURE_DOUBLE_SPIKE -ne '1') {
    It 'fails closed in unmodified Assert-PinnedAzContext on AzureDouble cloud for commercial and usgov' {
        {
            Assert-PinnedAzContext `
                -PinnedContext $script:AzContext `
                -ExpectedSubscriptionId $script:SubId `
                -ExpectedTenantId $script:TenantId `
                -ExpectedCloud 'commercial' `
                -ApprovedSubscriptions @($script:SubId)
        } | Should -Throw "*Azure context cloud mismatch: expected 'AzureCloud', got 'AzureDouble'*"

        {
            Assert-PinnedAzContext `
                -PinnedContext $script:AzContext `
                -ExpectedSubscriptionId $script:SubId `
                -ExpectedTenantId $script:TenantId `
                -ExpectedCloud 'usgov' `
                -ApprovedSubscriptions @($script:SubId)
        } | Should -Throw "*Azure context cloud mismatch: expected 'AzureUSGovernment', got 'AzureDouble'*"
    }

    It 'verifies Test-IsLabSubscription wire behavior for tagged, untagged, and local-allowlist subscriptions' {
        $markerRoot = New-HardenedDirectory -Path (Join-Path $script:SpikeTempRoot 'stage1b-lab-marker')
        $missingAllowlist = Join-Path $markerRoot 'missing-lab-subscriptions.json'
        $allowlistPath = Join-Path $markerRoot 'lab-subscriptions.json'
        try {
            # On Azure/double v0.1.1-next.169, GET /subscriptions/{id} omits tags (200) and tags/default returns 501.
            $taggedInteractive = Test-IsLabSubscription `
                -SubscriptionId $script:SubId `
                -PinnedContext $script:AzContext `
                -LabSubscriptionsPath $missingAllowlist
            $taggedInteractive.Verified | Should -BeFalse
            $taggedInteractive.Source | Should -Be 'none'

            {
                Test-IsLabSubscription `
                    -SubscriptionId $script:SubId `
                    -PinnedContext $script:AzContext `
                    -LabSubscriptionsPath $missingAllowlist `
                    -Unattended
            } | Should -Throw '*Out-of-band isLab marker not found*'

            # Cross-subscription GET from the ...2222 context returns 200 here because Azure/double does not emulate RBAC.
            $unmarkedInteractive = Test-IsLabSubscription `
                -SubscriptionId $script:UnmarkedSubId `
                -PinnedContext $script:AzContext `
                -LabSubscriptionsPath $missingAllowlist
            $unmarkedInteractive.Verified | Should -BeFalse
            $unmarkedInteractive.Source | Should -Be 'none'

            {
                Test-IsLabSubscription `
                    -SubscriptionId $script:UnmarkedSubId `
                    -PinnedContext $script:AzContext `
                    -LabSubscriptionsPath $missingAllowlist `
                    -Unattended
            } | Should -Throw '*Out-of-band isLab marker not found*'

            $rmEntries = @(Get-AzureDoubleRmRequest)
            $sub2222 = @($rmEntries | Where-Object {
                $null -ne $_ -and [string]$_.method -ieq 'GET' -and ([string]$_.path -split '\?')[0] -ieq "/subscriptions/$($script:SubId)" -and [int]$_.status -eq 200
            })
            $sub2222.Count | Should -BeGreaterThan 0

            $tagsDefault501 = @($rmEntries | Where-Object {
                $null -ne $_ -and [string]$_.method -ieq 'GET' -and ([string]$_.path -split '\?')[0] -ieq "/subscriptions/$($script:SubId)/providers/Microsoft.Resources/tags/default" -and [int]$_.status -eq 501
            })
            $tagsDefault501.Count | Should -BeGreaterThan 0

            $sub2223 = @($rmEntries | Where-Object {
                $null -ne $_ -and [string]$_.method -ieq 'GET' -and ([string]$_.path -split '\?')[0] -ieq "/subscriptions/$($script:UnmarkedSubId)" -and [int]$_.status -eq 200
            })
            $sub2223.Count | Should -BeGreaterThan 0

            $allowJson = [System.Text.Json.JsonSerializer]::Serialize([ordered]@{ subscriptions = @($script:UnmarkedSubId) }, [object])
            [void](Write-AtomicHardenedFile -Path $allowlistPath -Content $allowJson -BaseDirectory $markerRoot)
            $allowRes = Test-IsLabSubscription `
                -SubscriptionId $script:UnmarkedSubId `
                -PinnedContext $script:AzContext `
                -LabSubscriptionsPath $allowlistPath `
                -Unattended
            $allowRes.Verified | Should -BeTrue
            $allowRes.Source | Should -Be 'local-allowlist'
        }
        finally {
            if (Test-Path -LiteralPath $markerRoot) {
                Remove-Item -LiteralPath $markerRoot -Recurse -Force -ErrorAction SilentlyContinue
            }
        }
    }

    It 'enforces live 2024-11-01 RG avdops-lab-run tag ownership in Resolve-CheckpointLifecycleResources' {
        $rgOk = 'rg-avdops-spike-lc-ok'
        $rgBad = 'rg-avdops-spike-lc-bad'
        $rgMissing = 'rg-avdops-spike-lc-404'
        $rgOkPath = "/subscriptions/$($script:SubId)/resourcegroups/${rgOk}?api-version=2024-11-01"
        $rgBadPath = "/subscriptions/$($script:SubId)/resourcegroups/${rgBad}?api-version=2024-11-01"

        $putOk = Invoke-AzRestMethod -Method PUT -Path $rgOkPath -Payload ([ordered]@{
            location = 'westus'
            tags     = [ordered]@{ 'avdops-lab-run' = 'spike-lc-01' }
        } | ConvertTo-Json -Depth 4) -DefaultProfile $script:AzContext -ErrorAction Stop
        $putOk.StatusCode | Should -BeIn @(200, 201)

        $putBad = Invoke-AzRestMethod -Method PUT -Path $rgBadPath -Payload ([ordered]@{
            location = 'westus'
            tags     = [ordered]@{ 'avdops-lab-run' = 'other-run' }
        } | ConvertTo-Json -Depth 4) -DefaultProfile $script:AzContext -ErrorAction Stop
        $putBad.StatusCode | Should -BeIn @(200, 201)

        $artOk = Initialize-SpikeCheckpointArtifact -LabRunId 'spike-lc-01' -ResourceGroupName $rgOk -DeploymentName 'avdlab-spike-lc-ok'
        $artBad = Initialize-SpikeCheckpointArtifact -LabRunId 'spike-lc-01' -ResourceGroupName $rgBad -DeploymentName 'avdlab-spike-lc-bad'
        $artMissing = Initialize-SpikeCheckpointArtifact -LabRunId 'spike-lc-01' -ResourceGroupName $rgMissing -DeploymentName 'avdlab-spike-lc-404'
        $pinnedContexts = @{ $script:SubId = $script:AzContext }

        try {
            $script:LcOkRgId = $artOk.RgResourceId
            $script:LcBadRgId = $artBad.RgResourceId
            $script:LcMissingRgId = $artMissing.RgResourceId
            $script:LcOkVmId = "$($artOk.RgResourceId)/providers/Microsoft.Compute/virtualMachines/vm-spike-01"
            $script:LcBadVmId = "$($artBad.RgResourceId)/providers/Microsoft.Compute/virtualMachines/vm-spike-01"
            $script:LcMissingVmId = "$($artMissing.RgResourceId)/providers/Microsoft.Compute/virtualMachines/vm-spike-01"
            $script:LcStartedAt = [DateTimeOffset]::Parse($artOk.StartedAtUtc)
            $script:LcMode = 'ok'

            Mock -ModuleName FederalAvdDeploy Get-AzSubscriptionDeploymentOperation {
                switch ($script:LcMode) {
                    'ok' {
                        @(
                            [pscustomobject]@{ TargetResource = $script:LcOkRgId; Timestamp = $script:LcStartedAt },
                            [pscustomobject]@{ TargetResource = $script:LcOkVmId; Timestamp = $script:LcStartedAt }
                        )
                    }
                    'bad' {
                        @(
                            [pscustomobject]@{ TargetResource = $script:LcBadRgId; Timestamp = $script:LcStartedAt },
                            [pscustomobject]@{ TargetResource = $script:LcBadVmId; Timestamp = $script:LcStartedAt }
                        )
                    }
                    'missing' {
                        @(
                            [pscustomobject]@{ TargetResource = $script:LcMissingRgId; Timestamp = $script:LcStartedAt },
                            [pscustomobject]@{ TargetResource = $script:LcMissingVmId; Timestamp = $script:LcStartedAt }
                        )
                    }
                }
            }
            Mock -ModuleName FederalAvdDeploy Get-AzResourceGroupDeploymentOperation { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzResource { $null }

            $cpOk = Read-DeployJsonSafe -Path $artOk.CheckpointPath
            $resOk = Resolve-CheckpointLifecycleResources -CheckpointData $cpOk -PinnedContexts $pinnedContexts -RepoRoot $script:RepoRoot
            $resOk.VirtualMachines | Should -Contain $script:LcOkVmId

            $rmEntries = @(Get-AzureDoubleRmRequest)
            $rgOkGet = @($rmEntries | Where-Object {
                $null -ne $_ -and [string]$_.method -ieq 'GET' -and ([string]$_.path -split '\?')[0] -ieq "/subscriptions/$($script:SubId)/resourcegroups/$rgOk" -and [int]$_.status -eq 200
            })
            $rgOkGet.Count | Should -BeGreaterThan 0

            $script:LcMode = 'bad'
            $cpBad = Read-DeployJsonSafe -Path $artBad.CheckpointPath
            {
                Resolve-CheckpointLifecycleResources -CheckpointData $cpBad -PinnedContexts $pinnedContexts -RepoRoot $script:RepoRoot
            } | Should -Throw '*mismatches checkpoint labRunId*'

            $script:LcMode = 'missing'
            $cpMissing = Read-DeployJsonSafe -Path $artMissing.CheckpointPath
            {
                Resolve-CheckpointLifecycleResources -CheckpointData $cpMissing -PinnedContexts $pinnedContexts -RepoRoot $script:RepoRoot
            } | Should -Throw '*lacks verified avdops-lab-run*'
        }
        finally {
            foreach ($rgToClean in @($rgOk, $rgBad)) {
                try {
                    Invoke-SpikeDeleteRgAndWait -ResourceGroupName $rgToClean -PinnedContext $script:AzContext
                }
                catch {
                    Write-SpikeDiagnostic -Message "Stage 1b cleanup note for '$rgToClean': $($_.Exception.Message)"
                }
            }
            foreach ($dirToClean in @($artOk.ArtifactRoot, $artBad.ArtifactRoot, $artMissing.ArtifactRoot)) {
                if (Test-Path -LiteralPath $dirToClean) {
                    Remove-Item -LiteralPath $dirToClean -Recurse -Force -ErrorAction SilentlyContinue
                }
            }
        }
    }
}

Describe 'Stage 2a: Zero-Mock Fail-Closed on 501 Deployment History' -Skip:($env:AVDOPS_AZURE_DOUBLE_SPIKE -ne '1') {
    It 'fails closed with unable to verify live deployment operation history when unmocked' {
        $art = Initialize-SpikeCheckpointArtifact -LabRunId 'spike-2a-01' -ResourceGroupName 'rg-avdops-spike-2a' -DeploymentName 'avdlab-spike-2a'
        try {
            {
                Invoke-FederalAvdTeardown `
                    -CheckpointPath $art.CheckpointPath `
                    -TenantId $script:TenantId `
                    -ApprovedSubscriptions @($script:SubId) `
                    -Execute `
                    -DiscardLastCopy `
                    -Unattended `
                    -LabSubscriptionsPath $art.AllowlistPath `
                    -HmacKeyDirectory $art.HmacDir `
                    -PinContextFn $script:PinContextFn `
                    -RepoRoot $script:RepoRoot
            } | Should -Throw '*unable to verify live deployment operation history*'
        }
        finally {
            if (Test-Path -LiteralPath $art.ArtifactRoot) {
                Remove-Item -LiteralPath $art.ArtifactRoot -Recurse -Force -ErrorAction SilentlyContinue
            }
        }
    }
}

Describe 'Stage 2b: Surgical Mocks + Live Resource Group Deletion (Step 7.7)' -Skip:($env:AVDOPS_AZURE_DOUBLE_SPIKE -ne '1') {
    It 'runs Step 7 with live Get-AzResourceGroup/Remove-AzResourceGroup and confirms RG deletion' {
        $rgName = 'rg-avdops-spike-2b'
        $art = Initialize-SpikeCheckpointArtifact -LabRunId 'spike-2b-01' -ResourceGroupName $rgName -DeploymentName 'avdlab-spike-2b'
        $rgPath = "/subscriptions/$($script:SubId)/resourcegroups/${rgName}?api-version=2024-11-01"
        $rgPayload = [ordered]@{
            location = 'westus'
            tags     = [ordered]@{ 'avdops-lab-run' = $art.LabRunId }
        } | ConvertTo-Json -Depth 4

        $putRg = Invoke-AzRestMethod -Method PUT -Path $rgPath -Payload $rgPayload -DefaultProfile $script:AzContext -ErrorAction Stop
        $putRg.StatusCode | Should -BeIn @(200, 201)

        try {
            $script:Stage2bRgId = $art.RgResourceId
            $script:Stage2bStartedAt = [DateTimeOffset]::Parse($art.StartedAtUtc)

            Mock -ModuleName FederalAvdDeploy Get-AzSubscriptionDeploymentOperation {
                @([pscustomobject]@{ TargetResource = $script:Stage2bRgId; Timestamp = $script:Stage2bStartedAt })
            }
            Mock -ModuleName FederalAvdDeploy Get-AzResourceGroupDeploymentOperation { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzResource { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzResourceLock { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzRecoveryServicesVault { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzDataProtectionBackupVault { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzRecoveryServicesBackupContainer { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzRecoveryServicesBackupItem { @() }
            Mock -ModuleName FederalAvdDeploy Disable-AzRecoveryServicesBackupProtection { $null }
            Mock -ModuleName FederalAvdDeploy Remove-AzDataProtectionBackupInstance { $null }
            Mock -ModuleName FederalAvdDeploy Remove-AzDataProtectionBackupVault { $null }
            Mock -ModuleName FederalAvdDeploy Get-AzVM { @() }
            Mock -ModuleName FederalAvdDeploy Remove-AzVM { $null }
            Mock -ModuleName FederalAvdDeploy Get-AzNetworkInterface { @() }
            Mock -ModuleName FederalAvdDeploy Remove-AzNetworkInterface { $null }
            Mock -ModuleName FederalAvdDeploy Get-AzDisk { @() }
            Mock -ModuleName FederalAvdDeploy Remove-AzDisk { $null }
            Mock -ModuleName FederalAvdDeploy Remove-AzWvdApplicationGroup { $null }
            Mock -ModuleName FederalAvdDeploy Remove-AzWvdHostPool { $null }
            Mock -ModuleName FederalAvdDeploy Remove-AzWvdScalingPlan { $null }
            Mock -ModuleName FederalAvdDeploy Get-AzPublicIpAddress { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzNatGateway { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzKeyVault { @() }
            Mock -ModuleName FederalAvdDeploy Remove-AzKeyVault { $null }
            Mock -ModuleName FederalAvdDeploy Get-AzKeyVaultManagedHsm { @() }
            Mock -ModuleName FederalAvdDeploy Remove-AzKeyVaultManagedHsm { $null }
            Mock -ModuleName FederalAvdDeploy Get-AzOperationalInsightsWorkspace { @() }
            Mock -ModuleName FederalAvdDeploy Remove-AzOperationalInsightsWorkspace { $null }
            Mock -ModuleName FederalAvdDeploy Get-AzNetAppFilesAccount { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzNetAppFilesPool { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzNetAppFilesVolume { @() }
            Mock -ModuleName FederalAvdDeploy Remove-AzNetAppFilesVolume { $null }
            Mock -ModuleName FederalAvdDeploy Remove-AzNetAppFilesPool { $null }
            Mock -ModuleName FederalAvdDeploy Remove-AzNetAppFilesAccount { $null }
            Mock -ModuleName FederalAvdDeploy Remove-AzPrivateEndpoint { $null }
            Mock -ModuleName FederalAvdDeploy Remove-AzPrivateDnsVirtualNetworkLink { $null }
            Mock -ModuleName FederalAvdDeploy Get-AzRoleAssignment { @() }
            Mock -ModuleName FederalAvdDeploy Remove-AzRoleDefinition { $null }

            $res = Invoke-FederalAvdTeardown `
                -CheckpointPath $art.CheckpointPath `
                -TenantId $script:TenantId `
                -ApprovedSubscriptions @($script:SubId) `
                -Execute `
                -DiscardLastCopy `
                -Unattended `
                -LabSubscriptionsPath $art.AllowlistPath `
                -HmacKeyDirectory $art.HmacDir `
                -PinContextFn $script:PinContextFn `
                -SleepFn { param($Seconds) [void]$Seconds } `
                -RepoRoot $script:RepoRoot

            $res.Checkpoint['completedTeardownSteps'] | Should -Contain '7.6'
            $res.Checkpoint['completedTeardownSteps'] | Should -Contain '7.7'
            $res.Checkpoint['checkpointHmac'] | Should -Not -BeNullOrEmpty

            if ($script:Stage1RemoveRgCompat) {
                $res.ExitCode | Should -Be 0
                $res.UnexpectedResiduals.Count | Should -Be 0

                $futureUtc = [DateTimeOffset]::UtcNow.AddSeconds(15).ToString('yyyy-MM-ddTHH:mm:ssZ', [System.Globalization.CultureInfo]::InvariantCulture)
                try {
                    [void](Invoke-AzureDoubleCli -Arguments @('time', 'set', '--instant', $futureUtc))
                }
                finally {
                    [void](Invoke-AzureDoubleCli -Arguments @('time', 'synchronize'))
                }
                $checkResp = Invoke-AzRestMethod -Method GET -Path $rgPath -DefaultProfile $script:AzContext -ErrorAction SilentlyContinue
                $checkResp.StatusCode | Should -Be 404
                (Get-AzResourceGroup -Name $rgName -DefaultProfile $script:AzContext -ErrorAction SilentlyContinue) | Should -BeNullOrEmpty
            }
            else {
                if ($script:Stage1GetRgByTagCompat) {
                    $res.ExitCode | Should -Be 1
                    $res.UnexpectedResiduals | Should -Contain $art.RgResourceId
                }
                else {
                    $res.ExitCode | Should -Be 1
                    $res.UnexpectedResiduals | Should -Contain "residual-query-failed:Get-AzResourceGroup:$($script:SubId)"
                }
                @($res.BlockedResources | ForEach-Object { [string]$_['resourceId'] }) | Should -Contain $art.RgResourceId
                Invoke-SpikeDeleteRgAndWait -ResourceGroupName $rgName -PinnedContext $script:AzContext
                (Get-AzResourceGroup -Name $rgName -DefaultProfile $script:AzContext -ErrorAction SilentlyContinue) | Should -BeNullOrEmpty
            }
        }
        finally {
            try {
                Invoke-SpikeDeleteRgAndWait -ResourceGroupName $rgName -PinnedContext $script:AzContext
            }
            catch {
                Write-SpikeDiagnostic -Message "Stage 2b cleanup note: $($_.Exception.Message)"
            }
            if (Test-Path -LiteralPath $art.ArtifactRoot) {
                Remove-Item -LiteralPath $art.ArtifactRoot -Recurse -Force -ErrorAction SilentlyContinue
            }
        }
    }
}

Describe 'Stage 3: Surgical Mocks + Step 7 Residual-Scan 429 Fault Handling' -Skip:($env:AVDOPS_AZURE_DOUBLE_SPIKE -ne '1') {
    It 'fails closed with ExitCode 1 and records residual-query-failed:Get-AzResourceGroup on 429 throttling' {
        $rgName = 'rg-avdops-spike-3'
        $faultName = 'spike-stage3-429'
        $faultBody = '{"error":{"code":"TooManyRequests","message":"Throttled by spike fault rule."}}'
        $art = Initialize-SpikeCheckpointArtifact -LabRunId 'spike-3-01' -ResourceGroupName $rgName -DeploymentName 'avdlab-spike-3'

        Clear-SpikeFaultIfPresent -Name $faultName
        try {
            $script:Stage3RgId = $art.RgResourceId
            $script:Stage3StartedAt = [DateTimeOffset]::Parse($art.StartedAtUtc)

            Mock -ModuleName FederalAvdDeploy Get-AzSubscriptionDeploymentOperation {
                @([pscustomobject]@{ TargetResource = $script:Stage3RgId; Timestamp = $script:Stage3StartedAt })
            }
            Mock -ModuleName FederalAvdDeploy Get-AzResourceGroupDeploymentOperation { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzResource { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzResourceLock { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzRecoveryServicesVault { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzDataProtectionBackupVault { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzRecoveryServicesBackupContainer { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzRecoveryServicesBackupItem { @() }
            Mock -ModuleName FederalAvdDeploy Disable-AzRecoveryServicesBackupProtection { $null }
            Mock -ModuleName FederalAvdDeploy Remove-AzDataProtectionBackupInstance { $null }
            Mock -ModuleName FederalAvdDeploy Remove-AzDataProtectionBackupVault { $null }
            Mock -ModuleName FederalAvdDeploy Get-AzVM { @() }
            Mock -ModuleName FederalAvdDeploy Remove-AzVM { $null }
            Mock -ModuleName FederalAvdDeploy Get-AzNetworkInterface { @() }
            Mock -ModuleName FederalAvdDeploy Remove-AzNetworkInterface { $null }
            Mock -ModuleName FederalAvdDeploy Get-AzDisk { @() }
            Mock -ModuleName FederalAvdDeploy Remove-AzDisk { $null }
            Mock -ModuleName FederalAvdDeploy Remove-AzWvdApplicationGroup { $null }
            Mock -ModuleName FederalAvdDeploy Remove-AzWvdHostPool { $null }
            Mock -ModuleName FederalAvdDeploy Remove-AzWvdScalingPlan { $null }
            Mock -ModuleName FederalAvdDeploy Get-AzPublicIpAddress { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzNatGateway { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzKeyVault { @() }
            Mock -ModuleName FederalAvdDeploy Remove-AzKeyVault { $null }
            Mock -ModuleName FederalAvdDeploy Get-AzKeyVaultManagedHsm { @() }
            Mock -ModuleName FederalAvdDeploy Remove-AzKeyVaultManagedHsm { $null }
            Mock -ModuleName FederalAvdDeploy Get-AzOperationalInsightsWorkspace { @() }
            Mock -ModuleName FederalAvdDeploy Remove-AzOperationalInsightsWorkspace { $null }
            Mock -ModuleName FederalAvdDeploy Get-AzNetAppFilesAccount { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzNetAppFilesPool { @() }
            Mock -ModuleName FederalAvdDeploy Get-AzNetAppFilesVolume { @() }
            Mock -ModuleName FederalAvdDeploy Remove-AzNetAppFilesVolume { $null }
            Mock -ModuleName FederalAvdDeploy Remove-AzNetAppFilesPool { $null }
            Mock -ModuleName FederalAvdDeploy Remove-AzNetAppFilesAccount { $null }
            Mock -ModuleName FederalAvdDeploy Remove-AzPrivateEndpoint { $null }
            Mock -ModuleName FederalAvdDeploy Remove-AzPrivateDnsVirtualNetworkLink { $null }
            Mock -ModuleName FederalAvdDeploy Get-AzRoleAssignment { @() }
            Mock -ModuleName FederalAvdDeploy Remove-AzRoleDefinition { $null }

            [void](Invoke-AzureDoubleCli -Arguments @(
                'fault', 'set',
                '--name', $faultName,
                '--host', 'resourceManager',
                '--method', 'GET',
                '--path', "/subscriptions/$($script:SubId)/resourcegroups",
                '--status', '429',
                '--body', $faultBody,
                '--count', '20',
                '--retry-after', '0'
            ))

            $res = Invoke-FederalAvdTeardown `
                -CheckpointPath $art.CheckpointPath `
                -TenantId $script:TenantId `
                -ApprovedSubscriptions @($script:SubId) `
                -Execute `
                -DiscardLastCopy `
                -Unattended `
                -LabSubscriptionsPath $art.AllowlistPath `
                -HmacKeyDirectory $art.HmacDir `
                -PinContextFn $script:PinContextFn `
                -SleepFn { param($Seconds) [void]$Seconds } `
                -RepoRoot $script:RepoRoot

            $res.ExitCode | Should -Be 1
            $res.UnexpectedResiduals | Should -Contain "residual-query-failed:Get-AzResourceGroup:$($script:SubId)"

            $show = Invoke-AzureDoubleCli -Arguments @('fault', 'show', '--name', $faultName, '--output', 'json')
            $showObj = $show.Output | ConvertFrom-Json -AsHashtable
            [int]$showObj['remaining'] | Should -BeLessThan 20
            [int]$showObj['remaining'] | Should -BeGreaterThan 0
        }
        finally {
            Clear-SpikeFaultIfPresent -Name $faultName
            if (Test-Path -LiteralPath $art.ArtifactRoot) {
                Remove-Item -LiteralPath $art.ArtifactRoot -Recurse -Force -ErrorAction SilentlyContinue
            }
        }
    }
}
