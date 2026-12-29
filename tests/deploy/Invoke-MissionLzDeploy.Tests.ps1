# Personal project, not for production, provided as is; not affiliated with the author's employer or Microsoft.
#Requires -Version 7.0
#Requires -Modules @{ ModuleName = 'Pester'; ModuleVersion = '5.5.0'; MaximumVersion = '5.99.99' }

BeforeAll {
    $script:RepoRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
    $script:ModulePath = Join-Path $script:RepoRoot 'scripts/deploy/MissionLzDeploy.psm1'
    $script:FedModulePath = Join-Path $script:RepoRoot 'scripts/deploy/FederalAvdDeploy.psm1'
    $script:EntryScriptPath = Join-Path $script:RepoRoot 'scripts/deploy/Invoke-MissionLzDeploy.ps1'

    $script:SubHub = '11111111-1111-1111-1111-111111111111'
    $script:SubOps = '33333333-3333-3333-3333-333333333333'
    $script:SubOther = '44444444-4444-4444-4444-444444444444'
    $script:SubForeign = '99999999-9999-9999-9999-999999999999'
    $script:TenantId = '22222222-2222-2222-2222-222222222222'
    $script:ForeignTenantId = '88888888-8888-8888-8888-888888888888'
    $script:PinnedSha = '31545b31b8ba08c6acc35e2114f68864917c5e38'
    $script:FixedNow = [DateTimeOffset]::Parse('2026-12-28T22:00:00Z', [System.Globalization.CultureInfo]::InvariantCulture)

    function script:New-MlzTempDir {
        param([string]$Prefix = 'mlz-pester-')
        $name = $Prefix + [System.Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(6)).ToLowerInvariant()
        $dir = Join-Path ([System.IO.Path]::GetTempPath()) $name
        [void][System.IO.Directory]::CreateDirectory($dir)
        return [System.IO.Path]::GetFullPath($dir)
    }

    $script:SuiteTemp = New-MlzTempDir -Prefix 'mlz-suite-'
    $script:HmacKeyDir = Join-Path $script:SuiteTemp 'keys'

    # Use real repo site/deploy/missionlz-*.json when present (post-merge); otherwise seed exact contract & snapshot in temp repo root
    if (Test-Path -LiteralPath (Join-Path $script:RepoRoot 'site/deploy/missionlz-contract.json') -PathType Leaf) {
        $script:TestRepoRoot = $script:RepoRoot
    }
    else {
        $script:TestRepoRoot = Join-Path $script:SuiteTemp 'repo'
        $sdDir = Join-Path $script:TestRepoRoot 'site/deploy'
        [void][System.IO.Directory]::CreateDirectory($sdDir)
        foreach ($jf in (Get-ChildItem -LiteralPath (Join-Path $script:RepoRoot 'site/deploy') -Filter '*.json' -File)) {
            if ($jf.Name -eq 'caf-binding.schema.json') { continue }
            Copy-Item -LiteralPath $jf.FullName -Destination (Join-Path $sdDir $jf.Name)
        }

        $contractObj = [ordered]@{
            schema                    = 'avdops-missionlz-contract/v1'
            pinnedRepoUrl             = 'https://github.com/Azure/missionlz'
            pinnedSha40               = $script:PinnedSha
            stageTemplates            = [ordered]@{
                mlzCore    = [ordered]@{ path = 'src/mlz.json'; scope = 'subscription' }
                natGateway = [ordered]@{ path = 'src/add-ons/nat-gateway/solution.json'; scope = 'subscription' }
                vpnGateway = [ordered]@{ path = 'src/add-ons/virtual-network-gateway/solution.json'; scope = 'subscription' }
            }
            requiredResourceProviders = @(
                'Microsoft.Authorization', 'Microsoft.Compute', 'Microsoft.KeyVault',
                'Microsoft.ManagedIdentity', 'Microsoft.Network', 'Microsoft.OperationalInsights',
                'Microsoft.Insights', 'Microsoft.Security', 'Microsoft.Storage', 'Microsoft.PolicyInsights'
            )
            avdFirewallRulePresets    = [ordered]@{
                ruleCollectionGroupName     = 'AVD-WorkloadCollectionGroup'
                ruleCollectionGroupPriority = 200
                clouds                      = [ordered]@{
                    commercial = [ordered]@{
                        networkRules     = [ordered]@{
                            collectionName = 'AVD-NetworkRules'
                            priority       = 140
                            rules          = @(
                                [ordered]@{ name = 'AVD-KMS'; condition = 'always'; protocols = @('TCP'); destinationFqdns = @('azkms.core.windows.net'); destinationPorts = @('1688') },
                                [ordered]@{ name = 'AVD-TimeSync'; condition = 'always'; protocols = @('UDP'); destinationFqdns = @('time.windows.com'); destinationPorts = @('123') },
                                [ordered]@{ name = 'AVD-RelayedShortpath-TURN'; condition = 'enableShortpathTurnRule'; protocols = @('UDP'); destinationAddresses = @('51.5.0.0/16'); destinationPorts = @('3478') },
                                [ordered]@{ name = 'AVD-MonitorToLAW'; condition = 'always'; protocols = @('TCP'); destinationAddresses = @('__DISCOVERED_LAW_PE_IP__'); destinationPorts = @('443') }
                            )
                        }
                        applicationRules = [ordered]@{
                            collectionName = 'AVD-ApplicationRules'
                            priority       = 150
                            terminateTLS   = $false
                            rules          = @(
                                [ordered]@{ name = 'AVD-CoreServiceEndpoints'; condition = 'always'; protocols = @([ordered]@{ protocolType = 'Https'; port = 443 }); targetFqdns = @('*.wvd.microsoft.com', 'login.microsoftonline.com', 'mrsglobalsteus2prod.blob.core.windows.net') },
                                [ordered]@{ name = 'AVD-CertificateValidation'; condition = 'always'; protocols = @([ordered]@{ protocolType = 'Http'; port = 80 }); targetFqdns = @('oneocsp.microsoft.com', 'ctldl.windowsupdate.com') },
                                [ordered]@{ name = 'AVD-EntraIdJoin'; condition = 'enableEntraJoinRules'; protocols = @([ordered]@{ protocolType = 'Https'; port = 443 }); targetFqdns = @('enterpriseregistration.windows.net', 'device.login.microsoftonline.com') },
                                [ordered]@{ name = 'AVD-WindowsUpdate'; condition = 'enableWindowsUpdateRules'; protocols = @([ordered]@{ protocolType = 'Https'; port = 443 }, [ordered]@{ protocolType = 'Http'; port = 80 }); fqdnTags = @('WindowsUpdate') }
                            )
                        }
                    }
                    usgov      = [ordered]@{
                        networkRules     = [ordered]@{
                            collectionName = 'AVD-NetworkRules'
                            priority       = 140
                            rules          = @(
                                [ordered]@{ name = 'AVD-KMS'; condition = 'always'; protocols = @('TCP'); destinationFqdns = @('azkms.core.usgovcloudapi.net'); destinationPorts = @('1688') },
                                [ordered]@{ name = 'AVD-TimeSync'; condition = 'always'; protocols = @('UDP'); destinationFqdns = @('time.windows.com'); destinationPorts = @('123') },
                                [ordered]@{ name = 'AVD-RelayedShortpath-TURN'; condition = 'enableShortpathTurnRule'; protocols = @('UDP'); destinationAddresses = @('20.140.236.0/22'); destinationPorts = @('3478') },
                                [ordered]@{ name = 'AVD-MonitorToLAW'; condition = 'always'; protocols = @('TCP'); destinationAddresses = @('__DISCOVERED_LAW_PE_IP__'); destinationPorts = @('443') }
                            )
                        }
                        applicationRules = [ordered]@{
                            collectionName = 'AVD-ApplicationRules'
                            priority       = 150
                            terminateTLS   = $false
                            rules          = @(
                                [ordered]@{ name = 'AVD-CoreServiceEndpoints'; condition = 'always'; protocols = @([ordered]@{ protocolType = 'Https'; port = 443 }); targetFqdns = @('*.wvd.azure.us', 'login.microsoftonline.us', 'mrsglobalstugviffx.blob.core.usgovcloudapi.net') },
                                [ordered]@{ name = 'AVD-CertificateValidation'; condition = 'always'; protocols = @([ordered]@{ protocolType = 'Http'; port = 80 }); targetFqdns = @('ctldl.windowsupdate.com', 'ocsp.msocsp.com') },
                                [ordered]@{ name = 'AVD-EntraIdJoin'; condition = 'enableEntraJoinRules'; protocols = @([ordered]@{ protocolType = 'Https'; port = 443 }); targetFqdns = @('enterpriseregistration.windows.net', 'device.login.microsoftonline.us') },
                                [ordered]@{ name = 'AVD-WindowsUpdate'; condition = 'enableWindowsUpdateRules'; protocols = @([ordered]@{ protocolType = 'Https'; port = 443 }, [ordered]@{ protocolType = 'Http'; port = 80 }); fqdnTags = @('WindowsUpdate') }
                            )
                        }
                    }
                }
            }
        }
        [System.IO.File]::WriteAllText((Join-Path $sdDir 'missionlz-contract.json'), ($contractObj | ConvertTo-Json -Depth 20), [System.Text.UTF8Encoding]::new($false))

        $pricesObj = [ordered]@{
            schema           = 'missionlz-retail-prices/v1'
            pricedAtUtc      = '2026-12-28T21:20:00Z'
            snapshotWarnDays = 30
            currencyCode     = 'USD'
            defaults         = [ordered]@{ logAnalyticsOverrunUsd = 5.0 }
            items            = @(
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'firewall:Standard'; unit = '1 Hour'; retailPrice = 1.25 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'firewall:Premium'; unit = '1 Hour'; retailPrice = 1.75 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'nva:DataProcessed'; unit = '1 GB'; retailPrice = 0.016 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'bastion:Standard'; unit = '1 Hour'; retailPrice = 0.29 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'vpnGateway:VpnGw2'; unit = '1 Hour'; retailPrice = 0.49 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'vpnGateway:VpnGw3'; unit = '1 Hour'; retailPrice = 1.25 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'vpnGateway:S2SConnection'; unit = '1 Hour'; retailPrice = 0.015 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'publicIp:Static'; unit = '1 Hour'; retailPrice = 0.005 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'publicIpPrefix:Standard'; unit = '1 Hour'; retailPrice = 0.006 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'natGateway:Standard'; unit = '1 Hour'; retailPrice = 0.045 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'privateEndpoint:Standard'; unit = '1 Hour'; retailPrice = 0.01 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'privateDnsZone:Zone'; unit = '1/Month'; retailPrice = 0.50 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'logAnalytics:PerGB2018'; unit = '1 GB'; retailPrice = 2.30 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'sentinel:PerGB'; unit = '1 GB'; retailPrice = 4.76 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'flowLogs:PerGB'; unit = '1 GB'; retailPrice = 0.50 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'trafficAnalytics:PerGB'; unit = '1 GB'; retailPrice = 2.30 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'storage:LRS'; unit = '1 GB/Month'; retailPrice = 0.018 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'storage:GRS'; unit = '1 GB/Month'; retailPrice = 0.036 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'keyVault:HsmKey'; unit = '1/Month'; retailPrice = 5.0 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'vm:Standard_D2s_v3'; unit = '1 Hour'; retailPrice = 0.188 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'vm:Standard_DS1_v2'; unit = '1 Hour'; retailPrice = 0.119 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'cmkTempVm:Standard_D2ds_v5'; unit = '1 Hour'; retailPrice = 0.205 },
                @{ cloud = 'commercial'; region = 'eastus2'; meterKey = 'disk:P10_LRS'; unit = '1/Month'; retailPrice = 17.92 },

                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'firewall:Standard'; unit = '1 Hour'; retailPrice = 1.5625 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'firewall:Premium'; unit = '1 Hour'; retailPrice = 2.187 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'nva:DataProcessed'; unit = '1 GB'; retailPrice = 0.02 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'bastion:Standard'; unit = '1 Hour'; retailPrice = 0.362 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'vpnGateway:VpnGw2'; unit = '1 Hour'; retailPrice = 0.61 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'vpnGateway:S2SConnection'; unit = '1 Hour'; retailPrice = 0.019 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'publicIp:Static'; unit = '1 Hour'; retailPrice = 0.006 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'publicIpPrefix:Standard'; unit = '1 Hour'; retailPrice = 0.0072 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'natGateway:Standard'; unit = '1 Hour'; retailPrice = 0.054 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'privateEndpoint:Standard'; unit = '1 Hour'; retailPrice = 0.012 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'privateDnsZone:Zone'; unit = '1/Month'; retailPrice = 0.50 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'logAnalytics:PerGB2018'; unit = '1 GB'; retailPrice = 2.88 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'sentinel:PerGB'; unit = '1 GB'; retailPrice = 5.95 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'flowLogs:PerGB'; unit = '1 GB'; retailPrice = 0.60 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'trafficAnalytics:PerGB'; unit = '1 GB'; retailPrice = 3.50 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'storage:LRS'; unit = '1 GB/Month'; retailPrice = 0.022 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'storage:GRS'; unit = '1 GB/Month'; retailPrice = 0.044 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'keyVault:HsmKey'; unit = '1/Month'; retailPrice = 6.0 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'vm:Standard_D2s_v3'; unit = '1 Hour'; retailPrice = 0.235 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'vm:Standard_DS1_v2'; unit = '1 Hour'; retailPrice = 0.149 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'cmkTempVm:Standard_D2ds_v5'; unit = '1 Hour'; retailPrice = 0.256 },
                @{ cloud = 'usgov'; region = 'usgovvirginia'; meterKey = 'disk:P10_LRS'; unit = '1/Month'; retailPrice = 23.66 }
            )
        }
        [System.IO.File]::WriteAllText((Join-Path $sdDir 'missionlz-retail-prices.snapshot.json'), ($pricesObj | ConvertTo-Json -Depth 10), [System.Text.UTF8Encoding]::new($false))
    }

    # Global untyped Az.* stubs so Pester mocks never collide with preinstalled Az module parameter sets
    $script:CreatedGlobalStubs = [System.Collections.Generic.List[string]]::new()
    $azStubDefs = [ordered]@{
        'Get-AzProviderFeature'                   = 'param($ProviderNamespace, $FeatureName, $DefaultProfile)'
        'Get-AzResourceProvider'                  = 'param($ProviderNamespace, $DefaultProfile)'
        'Get-AzRoleAssignment'                    = 'param($Scope, $DefaultProfile)'
        'Remove-AzRoleAssignment'                 = 'param($Id, $DefaultProfile)'
        'Get-AzVMUsage'                           = 'param($Location, $DefaultProfile)'
        'Get-AzNetworkUsage'                      = 'param($Location, $DefaultProfile)'
        'Get-AzComputeResourceSku'                = 'param($Location, $DefaultProfile)'
        'Get-AzKeyVault'                          = 'param($VaultName, $Location, [switch]$InRemovedState, $DefaultProfile)'
        'Get-AzKeyVaultSecret'                    = 'param($VaultName, $Name, $DefaultProfile)'
        'Remove-AzKeyVault'                       = 'param($VaultName, $ResourceGroupName, $Location, [switch]$InRemovedState, [switch]$Force, $DefaultProfile)'
        'Get-AzSubscriptionDeploymentWhatIfResult'= 'param($Name, $Location, $TemplateFile, $TemplateParameterFile, $DefaultProfile, $sharedKey, $addsAdministratorPassword, $addsSafeModeAdminPassword, $windowsVmAdminPassword, $linuxVmAdminPasswordOrKey)'
        'New-AzSubscriptionDeployment'            = 'param($Name, $Location, $TemplateFile, $TemplateParameterFile, $DefaultProfile, $sharedKey, $addsAdministratorPassword, $addsSafeModeAdminPassword, $windowsVmAdminPassword, $linuxVmAdminPasswordOrKey)'
        'Get-AzSubscriptionDeploymentOperation'   = 'param($DeploymentName, $DefaultProfile)'
        'Get-AzResourceGroupDeploymentOperation'  = 'param($ResourceGroupName, $DeploymentName, $DefaultProfile)'
        'Invoke-AzRestMethod'                     = 'param($Method, $Path, $Payload, $DefaultProfile)'
        'Get-AzOperationalInsightsWorkspace'      = 'param($ResourceGroupName, $Name, $DefaultProfile)'
        'Remove-AzOperationalInsightsWorkspace'   = 'param($ResourceGroupName, $Name, [switch]$ForceDelete, [switch]$Force, $DefaultProfile)'
        'Get-AzVM'                                = 'param($ResourceGroupName, $Name, [switch]$Status, $DefaultProfile)'
        'Stop-AzVM'                               = 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile)'
        'Start-AzVM'                              = 'param($ResourceGroupName, $Name, $DefaultProfile)'
        'Remove-AzVM'                             = 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile)'
        'Get-AzDisk'                              = 'param($ResourceGroupName, $DefaultProfile)'
        'Remove-AzDisk'                           = 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile)'
        'Get-AzFirewall'                          = 'param($ResourceGroupName, $Name, $DefaultProfile)'
        'Set-AzFirewall'                          = 'param($AzureFirewall, $DefaultProfile)'
        'Remove-AzFirewall'                       = 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile)'
        'Get-AzFirewallPolicy'                    = 'param($ResourceGroupName, $Name, $DefaultProfile)'
        'Remove-AzFirewallPolicy'                 = 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile)'
        'Get-AzVirtualNetwork'                    = 'param($ResourceGroupName, $Name, $DefaultProfile)'
        'Set-AzVirtualNetwork'                    = 'param($VirtualNetwork, $DefaultProfile)'
        'Get-AzVirtualNetworkPeering'             = 'param($ResourceGroupName, $VirtualNetworkName, $DefaultProfile)'
        'Remove-AzVirtualNetworkPeering'          = 'param($ResourceGroupName, $VirtualNetworkName, $Name, [switch]$Force, $DefaultProfile)'
        'Get-AzPublicIpAddress'                   = 'param($ResourceGroupName, $Name, $DefaultProfile)'
        'Remove-AzPublicIpAddress'                = 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile)'
        'Remove-AzPublicIpPrefix'                 = 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile)'
        'Remove-AzNatGateway'                     = 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile)'
        'Get-AzVirtualNetworkGatewayConnection'   = 'param($ResourceGroupName, $DefaultProfile)'
        'Remove-AzVirtualNetworkGatewayConnection'= 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile)'
        'Remove-AzLocalNetworkGateway'            = 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile)'
        'Remove-AzVirtualNetworkGateway'          = 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile)'
        'Remove-AzRouteTable'                     = 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile)'
        'Remove-AzBastion'                        = 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile)'
        'Get-AzPrivateDnsZone'                    = 'param($ResourceGroupName, $DefaultProfile)'
        'Remove-AzPrivateDnsZone'                 = 'param($ResourceGroupName, $Name, $DefaultProfile)'
        'Get-AzPrivateDnsVirtualNetworkLink'      = 'param($ResourceGroupName, $ZoneName, $DefaultProfile)'
        'Remove-AzPrivateDnsVirtualNetworkLink'   = 'param($ResourceGroupName, $ZoneName, $Name, $DefaultProfile)'
        'Remove-AzPrivateEndpoint'                = 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile)'
        'Remove-AzStorageAccount'                 = 'param($ResourceGroupName, $Name, [switch]$Force, $DefaultProfile)'
        'Remove-AzNetworkWatcherFlowLog'          = 'param($ResourceGroupName, $NetworkWatcherName, $Name, $DefaultProfile)'
        'Get-AzResourceLock'                      = 'param($ResourceGroupName, $DefaultProfile)'
        'Remove-AzResourceLock'                   = 'param($LockId, [switch]$Force, $DefaultProfile)'
        'Remove-AzPolicyAssignment'               = 'param($Id, $DefaultProfile)'
        'Get-AzResource'                          = 'param($ResourceGroupName, $ResourceType, $DefaultProfile)'
        'Get-AzResourceGroup'                     = 'param($Name, $DefaultProfile)'
        'Remove-AzResourceGroup'                  = 'param($Name, [switch]$Force, $DefaultProfile)'
        'Get-AzSubscription'                      = 'param($SubscriptionId, $DefaultProfile)'
    }
    foreach ($kv in $azStubDefs.GetEnumerator()) {
        if (Test-Path -Path "Alias:\$($kv.Key)") { Remove-Item -Path "Alias:\$($kv.Key)" -Force -ErrorAction SilentlyContinue }
        $sb = [scriptblock]::Create("[CmdletBinding()]`n$($kv.Value)`nreturn `$null")
        if (-not (Test-Path -Path "Function:\global:$($kv.Key)")) { $script:CreatedGlobalStubs.Add($kv.Key) }
        Set-Item -Path "Function:\global:$($kv.Key)" -Value $sb
    }

    Import-Module -Name $script:FedModulePath -Force
    Import-Module -Name $script:ModulePath -Force
    [void](New-HardenedDirectory -Path $script:HmacKeyDir)

    function script:New-MockMlzContext {
        param(
            [string]$SubId = $script:SubHub,
            [string]$TenantId = $script:TenantId,
            [string]$EnvName = 'AzureCloud'
        )
        return [pscustomobject]@{
            Subscription = [pscustomobject]@{ Id = $SubId; Name = "lab-sub-$($SubId.Substring(0,8))" }
            Tenant       = [pscustomobject]@{ Id = $TenantId }
            Environment  = [pscustomobject]@{ Name = $EnvName }
            Account      = [pscustomobject]@{ Id = 'operator@contoso.com' }
        }
    }

    function script:New-BaseMlzConfig {
        param([hashtable]$Overrides = @{})
        $cfg = [ordered]@{
            schema                                  = 'missionlz-config/v1'
            missionLzRef                            = $script:PinnedSha
            labRunId                                = 'mlz-lab-01'
            cloud                                   = 'commercial'
            location                                = 'eastus2'
            tenantId                                = $script:TenantId
            approvedSubscriptions                   = @($script:SubHub)
            hubSubscriptionId                       = $script:SubHub
            operationsSubscriptionId                = $script:SubHub
            sharedServicesSubscriptionId            = $script:SubHub
            identifier                              = 'mlz01'
            environmentAbbreviation                 = 'dev'
            isLab                                   = $true
            teardownDeadlineUtc                     = '2026-12-29T02:00:00Z'
            horizonHours                            = 4
            firewallSupernetIPAddress               = '10.0.128.0/18'
            hubVirtualNetworkAddressPrefix          = '10.0.128.0/23'
            operationsVirtualNetworkAddressPrefix   = '10.0.131.0/24'
            sharedServicesVirtualNetworkAddressPrefix = '10.0.132.0/24'
            plannedAvdSpokePrefixes                 = @('10.0.140.0/23')
            firewallSkuTier                         = 'Standard'
            firewallIntrusionDetectionMode          = 'Off'
            firewallThreatIntelMode                 = 'Alert'
            enableProxy                             = $true
            dnsServers                              = @('168.63.129.16')
            additionalFwPipCount                    = 0
            enableAvdFirewallRules                  = $true
            enableEntraJoinRules                    = $true
            enableShortpathTurnRule                 = $true
            enableWindowsUpdateRules                = $true
            deployBastion                           = $false
            deployWindowsVirtualMachine             = $false
            deployLinuxVirtualMachine               = $false
            deployIdentity                          = $false
            deployActiveDirectoryDomainServices     = $false
            deployPolicy                            = $false
            policy                                  = 'NISTRev4'
            deployDefender                          = $false
            defenderSkuTier                         = 'Free'
            deploySentinel                          = $false
            deployNetworkWatcherTrafficAnalytics    = $false
            logAnalyticsDailyQuotaGb                = 0.05
            logStorageSkuName                       = 'Standard_LRS'
            deployHubNatGateway                     = $false
            deployVpnGateway                        = $false
            emitCafBindingReadOnlyPlatform          = $false
        }
        foreach ($k in $Overrides.Keys) { $cfg[$k] = $Overrides[$k] }
        return $cfg
    }

    function script:New-Mock15DnsZones {
        param([string]$SubId = $script:SubHub, [string]$Rg = 'rg-mlz01-hub')
        $names = @(
            'privatelink.agentsvc.azure-automation.net',
            'privatelink.azure-automation.net',
            'privatelink.azurewebsites.net',
            'scm.privatelink.azurewebsites.net',
            'privatelink.wvd.microsoft.com',
            'privatelink-global.wvd.microsoft.com',
            'privatelink.file.core.windows.net',
            'privatelink.queue.core.windows.net',
            'privatelink.table.core.windows.net',
            'privatelink.blob.core.windows.net',
            'privatelink.vaultcore.azure.net',
            'privatelink.monitor.azure.com',
            'privatelink.ods.opinsights.azure.com',
            'privatelink.oms.opinsights.azure.com',
            'privatelink.database.windows.net'
        )
        return @(foreach ($n in $names) {
            [pscustomobject]@{
                Name       = $n
                ResourceId = "/subscriptions/$SubId/resourceGroups/$Rg/providers/Microsoft.Network/privateDnsZones/$n"
            }
        })
    }

    function script:New-SignedMlzCheckpoint {
        param(
            [System.Collections.IDictionary]$Config,
            [string]$Dir,
            [hashtable]$Extra = @{}
        )
        $zones15 = [ordered]@{}
        foreach ($z in (New-Mock15DnsZones -SubId ([string]$Config['hubSubscriptionId']))) {
            $k = if ($z.Name.StartsWith('privatelink.agentsvc.')) { 'agentSvc' }
            elseif ($z.Name.StartsWith('privatelink.azure-automation.')) { 'azureAutomation' }
            elseif ($z.Name.StartsWith('scm.privatelink.azurewebsites.')) { 'websitesScm' }
            elseif ($z.Name.StartsWith('privatelink.azurewebsites.')) { 'websites' }
            elseif ($z.Name.StartsWith('privatelink-global.wvd.')) { 'avdGlobalFeed' }
            elseif ($z.Name.StartsWith('privatelink.wvd.')) { 'avdFeed' }
            elseif ($z.Name.StartsWith('privatelink.file.')) { 'file' }
            elseif ($z.Name.StartsWith('privatelink.queue.')) { 'queue' }
            elseif ($z.Name.StartsWith('privatelink.table.')) { 'table' }
            elseif ($z.Name.StartsWith('privatelink.blob.')) { 'blob' }
            elseif ($z.Name.StartsWith('privatelink.vaultcore.')) { 'vault' }
            elseif ($z.Name.StartsWith('privatelink.monitor.')) { 'monitor' }
            elseif ($z.Name.StartsWith('privatelink.ods.')) { 'ods' }
            elseif ($z.Name.StartsWith('privatelink.oms.')) { 'oms' }
            else { 'sql' }
            $zones15[$k] = $z.ResourceId
        }
        $hSub = [string]$Config['hubSubscriptionId']
        $oSub = if ($Config.Contains('operationsSubscriptionId')) { [string]$Config['operationsSubscriptionId'] } else { $hSub }
        $cp = [ordered]@{
            schema               = 'missionlz-checkpoint/v1'
            resolvedConfig       = $Config
            resolvedConfigDigest = Get-Sha256Hex -Text (ConvertTo-CanonicalJson -InputObject $Config)
            estimateDigest       = 'bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb'
            stages               = @(
                [ordered]@{ stage = 'mlzCore'; deploymentName = 'mlz-mlz01-mlzCore-lab01'; subscriptionId = $hSub; status = 'succeeded' }
            )
            ownershipManifest    = [ordered]@{
                deploymentNames = @('mlz-mlz01-mlzCore-lab01')
                resourceGroups  = @('rg-mlz01-hub', 'rg-mlz01-ops')
                resourceIds     = @(
                    "/subscriptions/$hSub/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/virtualNetworks/vnet-mlz01-hub",
                    "/subscriptions/$hSub/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/azureFirewalls/afw-mlz01-hub"
                )
            }
            discoveredHubOutputs = [ordered]@{
                hubVirtualNetworkResourceId      = "/subscriptions/$hSub/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/virtualNetworks/vnet-mlz01-hub"
                azureFirewallResourceId          = "/subscriptions/$hSub/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/azureFirewalls/afw-mlz01-hub"
                nvaIpAddress                     = '10.0.128.4'
                hubDnsServers                    = @('10.0.128.4')
                firewallPolicyResourceId         = "/subscriptions/$hSub/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/firewallPolicies/afwp-mlz01-hub"
                logAnalyticsWorkspaceResourceId  = "/subscriptions/$oSub/resourceGroups/rg-mlz01-ops/providers/Microsoft.OperationalInsights/workspaces/log-mlz01-ops"
                lawPrivateEndpointIpAddress      = '10.0.131.3'
                privateLinkScopeResourceId       = "/subscriptions/$oSub/resourceGroups/rg-mlz01-ops/providers/Microsoft.Insights/privateLinkScopes/ampls-mlz01-ops"
                privateDnsZonesResourceGroupName = 'rg-mlz01-hub'
                privateDnsZoneResourceIds        = $zones15
                virtualNetworkGatewayOnHub       = $false
            }
            completedTeardownSteps = @()
        }
        foreach ($ek in $Extra.Keys) { $cp[$ek] = $Extra[$ek] }
        $cpPath = Join-Path $Dir 'missionlz-checkpoint.json'
        [void](Save-MissionLzCheckpoint -CheckpointPath $cpPath -CheckpointData $cp -OutputPath $Dir -HmacKeyDirectory $script:HmacKeyDir)
        return [pscustomobject]@{ Path = $cpPath; Data = $cp }
    }
}

AfterAll {
    if (Test-Path -LiteralPath $script:SuiteTemp) {
        Remove-Item -LiteralPath $script:SuiteTemp -Recurse -Force -ErrorAction SilentlyContinue
    }
    foreach ($fnName in $script:CreatedGlobalStubs) {
        Remove-Item -Path "Function:\global:$fnName" -Force -ErrorAction SilentlyContinue
    }
}

Describe 'MissionLzDeploy Static Hygiene & Checkout Pinning' {
    It 'contains zero az CLI invocations in MissionLzDeploy.psm1 and Invoke-MissionLzDeploy.ps1' {
        foreach ($f in @($script:ModulePath, $script:EntryScriptPath)) {
            $tokens = $null; $errs = $null
            $ast = [System.Management.Automation.Language.Parser]::ParseFile($f, [ref]$tokens, [ref]$errs)
            @($errs).Count | Should -Be 0
            $azCmds = $ast.FindAll({
                param($node)
                $node -is [System.Management.Automation.Language.CommandAst] -and ($node.GetCommandName() -ieq 'az')
            }, $true)
            @($azCmds).Count | Should -Be 0
        }
    }

    It 'rejects missing .git, wrong origin remote, forbidden local git config, and mismatched SHA in Test-MissionLzCheckout' {
        $noGitDir = Join-Path $script:SuiteTemp 'no-git'
        [void][System.IO.Directory]::CreateDirectory($noGitDir)
        { Test-MissionLzCheckout -MissionLzPath $noGitDir -RepoRoot $script:TestRepoRoot -OfflineOnly } | Should -Throw '*Missing .git*'

        $fakeRepo = Join-Path $script:SuiteTemp 'fake-mlz-repo'
        [void][System.IO.Directory]::CreateDirectory($fakeRepo)
        & git -C $fakeRepo init -q
        & git -C $fakeRepo config user.email 'test@contoso.com'
        & git -C $fakeRepo config user.name 'Test'
        & git -C $fakeRepo remote add origin 'https://github.com/evil/missionlz'
        Set-Content -LiteralPath (Join-Path $fakeRepo 'README.md') -Value 'test'
        & git -C $fakeRepo add README.md
        & git -C $fakeRepo commit -q -m 'init'
        { Test-MissionLzCheckout -MissionLzPath $fakeRepo -RepoRoot $script:TestRepoRoot -OfflineOnly } | Should -Throw '*Unexpected MissionLZ origin remote*'

        & git -C $fakeRepo remote set-url origin 'https://github.com/Azure/missionlz'
        & git -C $fakeRepo config core.sshCommand 'evil'
        { Test-MissionLzCheckout -MissionLzPath $fakeRepo -RepoRoot $script:TestRepoRoot -OfflineOnly } | Should -Throw '*Forbidden local git config*'

        & git -C $fakeRepo config --unset core.sshCommand
        { Test-MissionLzCheckout -MissionLzPath $fakeRepo -RepoRoot $script:TestRepoRoot -OfflineOnly } | Should -Throw '*does not match pinned SHA*'
    }
}

Describe 'Test-MissionLzConfig Validation Invariants' {
    It 'accepts a valid commercial lab config' {
        $cfg = New-BaseMlzConfig
        $res = Test-MissionLzConfig -Config $cfg -RepoRoot $script:TestRepoRoot -NowUtc $script:FixedNow
        $res.Valid | Should -BeTrue -Because ($res.Errors -join '; ')
    }

    It 'rejects uppercase identifier, IL5 on commercial, IDPS on Standard, and enableProxy=false with AVD rules' {
        $r1 = Test-MissionLzConfig -Config (New-BaseMlzConfig @{ identifier = 'MLZ01' }) -RepoRoot $script:TestRepoRoot -NowUtc $script:FixedNow
        $r1.Valid | Should -BeFalse
        ($r1.Errors -join "`n") | Should -Match 'lowercase alphanumeric'

        $r2 = Test-MissionLzConfig -Config (New-BaseMlzConfig @{ cloud = 'commercial'; policy = 'IL5' }) -RepoRoot $script:TestRepoRoot -NowUtc $script:FixedNow
        $r2.Valid | Should -BeFalse
        ($r2.Errors -join "`n") | Should -Match 'IL5.*usgov'

        $r2Ok = Test-MissionLzConfig -Config (New-BaseMlzConfig @{ cloud = 'usgov'; location = 'usgovvirginia'; policy = 'IL5' }) -RepoRoot $script:TestRepoRoot -NowUtc $script:FixedNow
        $r2Ok.Valid | Should -BeTrue -Because ($r2Ok.Errors -join '; ')

        $r3 = Test-MissionLzConfig -Config (New-BaseMlzConfig @{ firewallSkuTier = 'Standard'; firewallIntrusionDetectionMode = 'Alert' }) -RepoRoot $script:TestRepoRoot -NowUtc $script:FixedNow
        $r3.Valid | Should -BeFalse
        ($r3.Errors -join "`n") | Should -Match "firewallSkuTier 'Premium'"

        $r4 = Test-MissionLzConfig -Config (New-BaseMlzConfig @{ enableAvdFirewallRules = $true; enableProxy = $false }) -RepoRoot $script:TestRepoRoot -NowUtc $script:FixedNow
        $r4.Valid | Should -BeFalse
        ($r4.Errors -join "`n") | Should -Match 'enableProxy must be true'
    }

    It 'enforces horizonHours/horizonDays mutual exclusion, unified 24h AzFW cap, isLab prod lock, and lab Defender Free' {
        $rBoth = Test-MissionLzConfig -Config (New-BaseMlzConfig @{ horizonHours = 4; horizonDays = 1 }) -RepoRoot $script:TestRepoRoot -NowUtc $script:FixedNow
        $rBoth.Valid | Should -BeFalse
        ($rBoth.Errors -join "`n") | Should -Match 'mutually exclusive'

        $rCap = Test-MissionLzConfig -Config (New-BaseMlzConfig @{ horizonHours = 36; teardownDeadlineUtc = '2026-12-30T10:00:00Z' }) -RepoRoot $script:TestRepoRoot -NowUtc $script:FixedNow
        $rCap.Valid | Should -BeFalse
        ($rCap.Errors -join "`n") | Should -Match 'unified 24h cap'

        $extCfg = New-BaseMlzConfig @{ horizonDays = 2; extendedDeadlineJustification = 'Multi-day AVD burn-in validation'; teardownDeadlineUtc = '2026-12-30T22:00:00Z' }
        $extCfg.Remove('horizonHours')
        $rExtOk = Test-MissionLzConfig -Config $extCfg `
            -AllowExtendedDeadline -ExtendedDeadlineJustification 'Multi-day AVD burn-in validation' -RepoRoot $script:TestRepoRoot -NowUtc $script:FixedNow
        $rExtOk.Valid | Should -BeTrue -Because ($rExtOk.Errors -join '; ')

        $rProd = Test-MissionLzConfig -Config (New-BaseMlzConfig @{ isLab = $true; environmentAbbreviation = 'prod' }) -RepoRoot $script:TestRepoRoot -NowUtc $script:FixedNow
        $rProd.Valid | Should -BeFalse
        ($rProd.Errors -join "`n") | Should -Match '90-day Key Vault'

        $rDef = Test-MissionLzConfig -Config (New-BaseMlzConfig @{ isLab = $true; deployDefender = $true; defenderSkuTier = 'Standard' }) -RepoRoot $script:TestRepoRoot -NowUtc $script:FixedNow
        $rDef.Valid | Should -BeFalse
        ($rDef.Errors -join "`n") | Should -Match 'Defender Free'
    }

    It 'enforces plaintext secret ban, strict 5-key keyVaultSecretRefs, CIDR non-overlap, Hub /23, and SSH public key check' {
        $rSec = Test-MissionLzConfig -Config (New-BaseMlzConfig @{ sharedKey = 'not-allowed-plaintext' }) -RepoRoot $script:TestRepoRoot -NowUtc $script:FixedNow
        $rSec.Valid | Should -BeFalse
        ($rSec.Errors -join "`n") | Should -Match 'Plaintext secret field.*sharedKey'

        $rBadKvKey = Test-MissionLzConfig -Config (New-BaseMlzConfig @{
            keyVaultSecretRefs = [ordered]@{ unknownKey = [ordered]@{ vaultName = 'kvmlz01'; secretName = 'sec1' } }
        }) -RepoRoot $script:TestRepoRoot -NowUtc $script:FixedNow
        $rBadKvKey.Valid | Should -BeFalse
        ($rBadKvKey.Errors -join "`n") | Should -Match 'Unsupported keyVaultSecretRefs key'

        $rGoodKv = Test-MissionLzConfig -Config (New-BaseMlzConfig @{
            keyVaultSecretRefs = [ordered]@{ sharedKey = [ordered]@{ vaultName = 'kvmlz01'; secretName = 'vpn-psk' } }
        }) -RepoRoot $script:TestRepoRoot -NowUtc $script:FixedNow
        $rGoodKv.Valid | Should -BeTrue -Because ($rGoodKv.Errors -join '; ')

        $rOverlap = Test-MissionLzConfig -Config (New-BaseMlzConfig @{ plannedAvdSpokePrefixes = @('10.0.128.0/24') }) -RepoRoot $script:TestRepoRoot -NowUtc $script:FixedNow
        $rOverlap.Valid | Should -BeFalse
        ($rOverlap.Errors -join "`n") | Should -Match 'CIDR overlap'

        $rSmallHub = Test-MissionLzConfig -Config (New-BaseMlzConfig @{ hubVirtualNetworkAddressPrefix = '10.0.128.0/24' }) -RepoRoot $script:TestRepoRoot -NowUtc $script:FixedNow
        $rSmallHub.Valid | Should -BeFalse
        ($rSmallHub.Errors -join "`n") | Should -Match '/23 or larger'

        Test-MlzSshPublicKey -Value 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl user@contoso' | Should -BeTrue
        Test-MlzSshPublicKey -Value '-----BEGIN OPENSSH PRIVATE KEY-----' | Should -BeFalse
    }
}

Describe 'Test-MissionLzPreflight Checks' {
    BeforeEach {
        Mock -ModuleName MissionLzDeploy Get-AzProviderFeature { [pscustomobject]@{ RegistrationState = 'Registered' } }
        Mock -ModuleName MissionLzDeploy Get-AzResourceProvider {
            @(
                'Microsoft.Authorization','Microsoft.Compute','Microsoft.KeyVault','Microsoft.ManagedIdentity',
                'Microsoft.Network','Microsoft.OperationalInsights','Microsoft.OperationsManagement','Microsoft.Insights','Microsoft.Security',
                'Microsoft.Storage','Microsoft.PolicyInsights','Microsoft.Resources','Microsoft.SecurityInsights'
            ) | ForEach-Object { [pscustomobject]@{ ProviderNamespace = $_; RegistrationState = 'Registered' } }
        }
        Mock -ModuleName MissionLzDeploy Get-AzRoleAssignment { @([pscustomobject]@{ RoleDefinitionName = 'Owner' }) }
        Mock -ModuleName MissionLzDeploy Get-AzVMUsage {
            @(
                [pscustomobject]@{ Name = [pscustomobject]@{ Value = 'standardDDSv5Family' }; CurrentValue = 0; Limit = 10 },
                [pscustomobject]@{ Name = [pscustomobject]@{ Value = 'standardDSv3Family' }; CurrentValue = 0; Limit = 10 },
                [pscustomobject]@{ Name = [pscustomobject]@{ Value = 'standardDSv2Family' }; CurrentValue = 0; Limit = 10 }
            )
        }
        Mock -ModuleName MissionLzDeploy Get-AzNetworkUsage {
            @(
                [pscustomobject]@{ Name = [pscustomobject]@{ Value = 'PublicIPAddresses' }; CurrentValue = 0; Limit = 20 },
                [pscustomobject]@{ Name = [pscustomobject]@{ Value = 'PublicIPPrefixes' }; CurrentValue = 0; Limit = 5 }
            )
        }
        Mock -ModuleName MissionLzDeploy Get-AzKeyVault { @() }
    }

    It 'passes when EncryptionAtHost is Registered, RPs/RBAC/quotas pass, and no soft-deleted KV collides' {
        $cfg = New-BaseMlzConfig
        $ctxs = @{ $script:SubHub = New-MockMlzContext -SubId $script:SubHub }
        $pf = Test-MissionLzPreflight -Config $cfg -PinnedContexts $ctxs -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot
        $pf.Passed | Should -BeTrue -Because ($pf.Errors -join '; ')
    }

    It 'fails closed when EncryptionAtHost is NotRegistered, soft-deleted KV collides, or -Log and -Debug combine' {
        $cfg = New-BaseMlzConfig
        $ctxs = @{ $script:SubHub = New-MockMlzContext -SubId $script:SubHub }

        Mock -ModuleName MissionLzDeploy Get-AzProviderFeature { [pscustomobject]@{ RegistrationState = 'NotRegistered' } }
        $pf1 = Test-MissionLzPreflight -Config $cfg -PinnedContexts $ctxs -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot
        $pf1.Passed | Should -BeFalse
        ($pf1.Errors -join "`n") | Should -Match 'EncryptionAtHost.*NotRegistered'

        Mock -ModuleName MissionLzDeploy Get-AzProviderFeature { [pscustomobject]@{ RegistrationState = 'Registered' } }
        Mock -ModuleName MissionLzDeploy Get-AzKeyVault {
            param($InRemovedState)
            if ($InRemovedState) {
                @([pscustomobject]@{ VaultName = 'kvmlz01abc1234'; Location = 'eastus2'; EnablePurgeProtection = $true })
            }
        }
        $pf2 = Test-MissionLzPreflight -Config $cfg -PinnedContexts $ctxs -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot
        $pf2.Passed | Should -BeFalse
        ($pf2.Errors -join "`n") | Should -Match 'Soft-deleted purge-protected Key Vault'

        $pf3 = Test-MissionLzPreflight -Config $cfg -PinnedContexts $ctxs -Log -DebugRequested -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot
        $pf3.Passed | Should -BeFalse
        ($pf3.Errors -join "`n") | Should -Match 'Cannot combine -Log with -Debug'
    }

    It 'enforces -ApprovedKeyVaults, TenantId, and expired/disabled secret checks on keyVaultSecretRefs' {
        $cfg = New-BaseMlzConfig @{
            keyVaultSecretRefs = [ordered]@{ sharedKey = [ordered]@{ vaultName = 'kvmlz01'; secretName = 'vpn-psk' } }
        }
        $ctxs = @{ $script:SubHub = New-MockMlzContext -SubId $script:SubHub }

        $pfDeny = Test-MissionLzPreflight -Config $cfg -PinnedContexts $ctxs -UseKeyVaultLookup -ApprovedKeyVaults @('kvother') -Unattended -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot
        $pfDeny.Passed | Should -BeFalse
        ($pfDeny.Errors -join "`n") | Should -Match 'not in -ApprovedKeyVaults'

        Mock -ModuleName MissionLzDeploy Get-AzKeyVault {
            param($VaultName, $InRemovedState)
            if ($InRemovedState) { return @() }
            if ($VaultName -eq 'kvmlz01') {
                return [pscustomobject]@{
                    VaultName  = 'kvmlz01'
                    TenantId   = $script:TenantId
                    ResourceId = "/subscriptions/$($script:SubHub)/resourceGroups/rg-sec/providers/Microsoft.KeyVault/vaults/kvmlz01"
                }
            }
        }
        Mock -ModuleName MissionLzDeploy Get-AzKeyVaultSecret {
            [pscustomobject]@{
                Attributes  = [pscustomobject]@{ Enabled = $true; NotBefore = $script:FixedNow.AddDays(-5); Expires = $script:FixedNow.AddHours(-1) }
                SecretValue = (ConvertTo-SecureString 'TestSecret-123456!' -AsPlainText -Force)
            }
        }
        $pfExp = Test-MissionLzPreflight -Config $cfg -PinnedContexts $ctxs -UseKeyVaultLookup -ApprovedKeyVaults @('kvmlz01') -Unattended -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot
        $pfExp.Passed | Should -BeFalse
        ($pfExp.Errors -join "`n") | Should -Match 'is expired'
    }
}

Describe 'Get-MissionLzCostEstimate Fail-Closed Snapshot Engine' {
    It 'computes eastus2 minimal Core lab ceiling with 14 PEs, 15 DNS zones, $5.00 LAW overrun reserve, and canApproveGoBatch=true' {
        $cfg = New-BaseMlzConfig
        $est = Get-MissionLzCostEstimate -Config $cfg -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot
        $est['canApproveGoBatch'] | Should -BeTrue
        $est['logAnalyticsOverrunUsd'] | Should -Be 5.0D
        $peLine = @($est['lineItems'] | Where-Object { $_['meterKey'] -eq 'privateEndpoint:Standard' })[0]
        $peLine['quantity'] | Should -Be 14
        $dnsLine = @($est['lineItems'] | Where-Object { $_['meterKey'] -eq 'privateDnsZone:Zone' })[0]
        $dnsLine['quantity'] | Should -Be 15
        $est['totalCeilingUsd'] | Should -BeGreaterThan 15
    }

    It 'prices usgovvirginia with VPN GW (2 PIPs), NAT GW (/30 prefix), Sentinel, Traffic Analytics, and ADDS (3x CMK VMs + 2x P10 disks)' {
        $cfg = New-BaseMlzConfig @{
            cloud                                = 'usgov'
            location                             = 'usgovvirginia'
            deployBastion                        = $true
            deployWindowsVirtualMachine          = $true
            deployIdentity                       = $true
            deployActiveDirectoryDomainServices  = $true
            addsDomainName                       = 'corp.contoso.us'
            deployHubNatGateway                  = $true
            natGatewayPublicIpPrefixLength       = 30
            deployVpnGateway                     = $true
            vpnGatewaySku                        = 'VpnGw2'
            vpnLocalGatewayIpAddress             = '198.51.100.10'
            vpnLocalAddressPrefixes              = @('10.200.0.0/16')
            deploySentinel                       = $true
            deployNetworkWatcherTrafficAnalytics = $true
            additionalFwPipCount                 = 2
            logStorageSkuName                    = 'Standard_GRS'
        }
        $est = Get-MissionLzCostEstimate -Config $cfg -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot
        $est['canApproveGoBatch'] | Should -BeTrue
        $fwLine = @($est['lineItems'] | Where-Object { $_['meterKey'] -eq 'firewall:Standard' })[0]
        $fwLine['unitPriceUsd'] | Should -Be 1.5625D
        $pipLine = @($est['lineItems'] | Where-Object { $_['meterKey'] -eq 'publicIp:Static' })[0]
        $pipLine['quantity'] | Should -Be 7  # 2 AzFW + 2 additional + 1 Bastion + 2 active-active VPN GW
        $cmkLine = @($est['lineItems'] | Where-Object { $_['meterKey'] -eq 'cmkTempVm:Standard_D2ds_v5' })[0]
        $cmkLine['quantity'] | Should -Be 3  # Hub + Jumpbox + ADDS
        $diskLine = @($est['lineItems'] | Where-Object { $_['meterKey'] -eq 'disk:P10_LRS' })[0]
        $diskLine['quantity'] | Should -Be 2
        $diskLine['unitPriceUsd'] | Should -Be 23.66D
    }

    It 'prices centralus Core lab with NAT GW (/31 prefix) cleanly with zero missing meters' {
        $cfg = New-BaseMlzConfig @{
            location                       = 'centralus'
            deployHubNatGateway            = $true
            natGatewayPublicIpPrefixLength = 31
        }
        $est = Get-MissionLzCostEstimate -Config $cfg -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot
        $est['canApproveGoBatch'] | Should -BeTrue
        @($est['missingMeters']).Count | Should -Be 0
        $cmkLine = @($est['lineItems'] | Where-Object { $_['meterKey'] -eq 'cmkTempVm:Standard_D2ds_v5' })[0]
        $cmkLine['unitPriceUsd'] | Should -Be 0.22D
        $natLine = @($est['lineItems'] | Where-Object { $_['meterKey'] -eq 'natGateway:Standard' })[0]
        $natLine['unitPriceUsd'] | Should -Be 0.045D
        $est['totalCeilingUsd'] | Should -BeGreaterThan 15
    }

    It 'fails closed on missing region/meter and stale snapshot (>30 days)' {
        $cfgMiss = New-BaseMlzConfig @{ location = 'westus3' }
        $estMiss = Get-MissionLzCostEstimate -Config $cfgMiss -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot
        $estMiss['canApproveGoBatch'] | Should -BeFalse
        @($estMiss['missingMeters']).Count | Should -BeGreaterThan 0

        $estStale = Get-MissionLzCostEstimate -Config (New-BaseMlzConfig) -NowUtc $script:FixedNow.AddDays(45) -RepoRoot $script:TestRepoRoot
        $estStale['isStaleSnapshot'] | Should -BeTrue
        $estStale['canApproveGoBatch'] | Should -BeFalse
    }
}

Describe 'Build-MissionLzFirewallRuleCollectionGroups & New-MissionLzInertParametersFile' {
    It 'preserves deduplicated MLZ-DefaultCollectionGroup, builds commercial & usgov AVD rules with terminateTLS=false and AVD-MonitorToLAW, and rejects wildcards' {
        $commGroups = Build-MissionLzFirewallRuleCollectionGroups -Config (New-BaseMlzConfig) -LawPrivateEndpointIp '10.0.131.10' -RepoRoot $script:TestRepoRoot
        $commGroups.Count | Should -Be 2
        $defRules = $commGroups[0]['properties']['ruleCollections'][0]['rules']
        @($defRules | Where-Object { $_['name'] -eq 'Allow-KV-TCP' }).Count | Should -Be 1

        $avdNet = $commGroups[1]['properties']['ruleCollections'][0]['rules']
        $avdApp = $commGroups[1]['properties']['ruleCollections'][1]['rules']
        (@($avdNet | Where-Object { $_['name'] -eq 'AVD-MonitorToLAW' })[0]['destinationAddresses']) | Should -Be @('10.0.131.10')
        (@($avdNet | Where-Object { $_['name'] -eq 'AVD-RelayedShortpath-TURN' })[0]['destinationAddresses']) | Should -Be @('51.5.0.0/16')
        foreach ($ar in $avdApp) { $ar['terminateTLS'] | Should -BeFalse }

        $govGroups = Build-MissionLzFirewallRuleCollectionGroups -Config (New-BaseMlzConfig @{ cloud = 'usgov'; location = 'usgovvirginia' }) -RepoRoot $script:TestRepoRoot
        $govNet = $govGroups[1]['properties']['ruleCollections'][0]['rules']
        (@($govNet | Where-Object { $_['name'] -eq 'AVD-RelayedShortpath-TURN' })[0]['destinationAddresses']) | Should -Be @('20.140.236.0/22')
        (@($govNet | Where-Object { $_['name'] -eq 'AVD-KMS' })[0]['destinationFqdns']) | Should -Be @('azkms.core.usgovcloudapi.net')

        $badWildcardCfg = New-BaseMlzConfig @{
            extraFirewallRuleCollectionGroups = @(
                [ordered]@{
                    name       = 'BadGroup'
                    properties = [ordered]@{
                        priority        = 300
                        ruleCollections = @(
                            [ordered]@{
                                name  = 'BadNet'
                                rules = @([ordered]@{ name = 'AllowAll'; ruleType = 'NetworkRule'; destinationAddresses = @('0.0.0.0/0') })
                            }
                        )
                    }
                }
            )
        }
        { Build-MissionLzFirewallRuleCollectionGroups -Config $badWildcardCfg -RepoRoot $script:TestRepoRoot } | Should -Throw '*wildcard/any violation*'
    }

    It 'emits mlzCore inert params (dailyQuotaGb=1, deployDefender=false, lab diag dedup), natGateway 11-segment subnet ID quirk, and vpnGateway without sharedKey' {
        $stageDir = Join-Path $script:SuiteTemp 'inert-params'
        $cfg = New-BaseMlzConfig @{
            deployVpnGateway         = $true
            vpnGatewaySku            = 'VpnGw2'
            vpnLocalGatewayIpAddress = '198.51.100.10'
            vpnLocalAddressPrefixes  = @('10.200.0.0/16')
        }
        $coreFile = New-MissionLzInertParametersFile -Stage 'mlzCore' -Config $cfg -StagingDirectory $stageDir -RepoRoot $script:TestRepoRoot
        $coreDoc = Read-DeployJsonSafe -Path $coreFile -MaxDepth 24
        $cp = $coreDoc['parameters']
        $cp['logAnalyticsWorkspaceCappingDailyQuotaGb']['value'] | Should -Be 1
        $cp['deployDefender']['value'] | Should -BeFalse
        $cp['defenderSkuTier']['value'] | Should -Be 'Free'
        $cp['logStorageSkuName']['value'] | Should -Be 'Standard_LRS'
        $fwDiagCats = @($cp['firewallDiagnosticsLogs']['value'] | ForEach-Object { $_['category'] })
        $fwDiagCats | Should -Contain 'AZFWApplicationRule'
        $fwDiagCats | Should -Not -Contain 'AzureFirewallApplicationRule'

        $hubVnetId = "/subscriptions/$($script:SubHub)/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/virtualNetworks/vnet-mlz01-hub"
        $lawId = "/subscriptions/$($script:SubHub)/resourceGroups/rg-mlz01-ops/providers/Microsoft.OperationalInsights/workspaces/log-mlz01-ops"
        $hubOut = [ordered]@{ hubVirtualNetworkResourceId = $hubVnetId; logAnalyticsWorkspaceResourceId = $lawId }

        $natFile = New-MissionLzInertParametersFile -Stage 'natGateway' -Config $cfg -StagingDirectory $stageDir -DiscoveredHubOutputs $hubOut -RepoRoot $script:TestRepoRoot
        $natDoc = Read-DeployJsonSafe -Path $natFile
        $natDoc['parameters']['hubVirtualNetworkResourceId']['value'] | Should -Be "$hubVnetId/subnets/AzureFirewallSubnet"

        $vpnFile = New-MissionLzInertParametersFile -Stage 'vpnGateway' -Config $cfg -StagingDirectory $stageDir -DiscoveredHubOutputs $hubOut -RepoRoot $script:TestRepoRoot
        $vpnDoc = Read-DeployJsonSafe -Path $vpnFile
        $vpnDoc['parameters']['hubVirtualNetworkResourceId']['value'] | Should -Be $hubVnetId
        $vpnDoc['parameters'].Contains('sharedKey') | Should -BeFalse
    }
}

Describe 'Invoke-MissionLzStage & Export-MissionLzCafBinding' {
    It 'fails Stage 1 hard on LAW dailyQuotaGb read-back mismatch and on Private DNS zone count != 15, and succeeds with all 15 zones + ipconfig-client' {
        $stageOut = Join-Path $script:SuiteTemp 'stage1-test'
        [void](New-HardenedDirectory -Path $stageOut)
        $cfg = New-BaseMlzConfig
        $cpPath = Join-Path $stageOut 'missionlz-checkpoint.json'
        $cpData = [ordered]@{
            schema                 = 'missionlz-checkpoint/v1'
            resolvedConfig         = $cfg
            resolvedConfigDigest   = Get-Sha256Hex -Text (ConvertTo-CanonicalJson -InputObject $cfg)
            stages                 = [ordered]@{}
            ownershipManifest      = [ordered]@{ deploymentNames = @(); resourceGroups = @(); resourceIds = @() }
            discoveredHubOutputs   = [ordered]@{}
            completedTeardownSteps = @()
        }
        $fakeTpl = Join-Path $stageOut 'mlz.json'
        [System.IO.File]::WriteAllText($fakeTpl, '{"parameters":{}}')
        $checkout = [pscustomobject]@{ VerifiedTemplates = @{ mlzCore = [pscustomobject]@{ FullPath = $fakeTpl } } }
        $ctxs = @{ $script:SubHub = New-MockMlzContext -SubId $script:SubHub }
        $hubVnetId = "/subscriptions/$($script:SubHub)/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/virtualNetworks/vnet-mlz01-hub"
        $azfwId = "/subscriptions/$($script:SubHub)/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/azureFirewalls/afw-mlz01-hub"
        $lawId = "/subscriptions/$($script:SubHub)/resourceGroups/rg-mlz01-ops/providers/Microsoft.OperationalInsights/workspaces/log-mlz01-ops"
        $amplsId = "/subscriptions/$($script:SubHub)/resourceGroups/rg-mlz01-ops/providers/Microsoft.Insights/privateLinkScopes/ampls-mlz01-ops"

        Mock -ModuleName MissionLzDeploy Get-AzSubscriptionDeploymentWhatIfResult { [pscustomobject]@{ Status = 'Succeeded'; Changes = @() } }
        Mock -ModuleName MissionLzDeploy New-AzSubscriptionDeployment {
            [pscustomobject]@{
                ProvisioningState = 'Succeeded'
                Outputs           = @{
                    hubVirtualNetworkResourceId     = @{ Value = $hubVnetId }
                    azureFirewallResourceId         = @{ Value = $azfwId }
                    logAnalyticsWorkspaceResourceId = @{ Value = $lawId }
                    privateLinkScopeResourceId      = @{ Value = $amplsId }
                }
            }
        }
        Mock -ModuleName MissionLzDeploy Get-RecursiveDeploymentResources { [pscustomobject]@{ ResourceGroups = @('rg-mlz01-hub'); ResourceIds = @($hubVnetId, $azfwId) } }
        Mock -ModuleName MissionLzDeploy Get-AzVM { @() }
        Mock -ModuleName MissionLzDeploy Get-AzFirewall {
            [pscustomobject]@{
                Name           = 'afw-mlz01-hub'
                FirewallPolicy = [pscustomobject]@{ Id = "/subscriptions/$($script:SubHub)/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/firewallPolicies/afwp-mlz01-hub" }
                IpConfigurations = @(
                    [pscustomobject]@{ Name = 'ipconfig-client'; PrivateIPAddress = '10.0.128.4'; Subnet = [pscustomobject]@{ Id = "$hubVnetId/subnets/AzureFirewallSubnet" } }
                )
            }
        }

        # 1. Fail on LAW read-back mismatch
        Mock -ModuleName FederalAvdDeploy Invoke-AzRestMethod { [pscustomobject]@{ StatusCode = 200; Content = '{}' } }
        Mock -ModuleName FederalAvdDeploy Get-AzOperationalInsightsWorkspace {
            [pscustomobject]@{ RetentionInDays = 30; WorkspaceCapping = [pscustomobject]@{ DailyQuotaGb = 1.0 } }
        }
        { Invoke-MissionLzStage -Stage 'mlzCore' -Config $cfg -CheckoutInfo $checkout -PinnedContexts $ctxs -OutputPath $stageOut -CheckpointPath $cpPath -CheckpointData $cpData -HmacKeyDirectory $script:HmacKeyDir -SleepFn { param($s) } -RepoRoot $script:TestRepoRoot } | Should -Throw '*failed dailyQuotaGb=0.05*'

        # 2. Fail when discovered Private DNS zone count != 15
        Mock -ModuleName FederalAvdDeploy Get-AzOperationalInsightsWorkspace {
            [pscustomobject]@{ RetentionInDays = 30; WorkspaceCapping = [pscustomobject]@{ DailyQuotaGb = 0.05 } }
        }
        Mock -ModuleName MissionLzDeploy Get-AzPrivateDnsZone { (New-Mock15DnsZones -SubId $script:SubHub) | Select-Object -First 14 }
        { Invoke-MissionLzStage -Stage 'mlzCore' -Config $cfg -CheckoutInfo $checkout -PinnedContexts $ctxs -OutputPath $stageOut -CheckpointPath $cpPath -CheckpointData $cpData -HmacKeyDirectory $script:HmacKeyDir -SleepFn { param($s) } -RepoRoot $script:TestRepoRoot } | Should -Throw '*expected exactly 15 Private DNS zones*'

        # 3. Succeed with all 15 zones
        Mock -ModuleName MissionLzDeploy Get-AzPrivateDnsZone { New-Mock15DnsZones -SubId $script:SubHub }
        $res = Invoke-MissionLzStage -Stage 'mlzCore' -Config $cfg -CheckoutInfo $checkout -PinnedContexts $ctxs -OutputPath $stageOut -CheckpointPath $cpPath -CheckpointData $cpData -HmacKeyDirectory $script:HmacKeyDir -SleepFn { param($s) } -RepoRoot $script:TestRepoRoot
        $res.Status | Should -Be 'Succeeded'
        $res.DiscoveredHubOutputs['nvaIpAddress'] | Should -Be '10.0.128.4'
        $res.DiscoveredHubOutputs['privateDnsZoneResourceIds'].Count | Should -Be 15
    }

    It 'exports C37 keyed strictly on subscription writability (never isLab) and blocks degraded pausePhase or in-repo write' {
        $expDir = Join-Path $script:SuiteTemp 'c37-export'
        [void](New-HardenedDirectory -Path $expDir)

        # isLab=true BUT Hub sub is NOT in AvdApprovedSubscriptions -> MUST be readOnlyPlatformSubscription=true
        $cfgLab = New-BaseMlzConfig @{ isLab = $true; emitCafBindingReadOnlyPlatform = $false }
        $signed = New-SignedMlzCheckpoint -Config $cfgLab -Dir $expDir
        $out1 = Export-MissionLzCafBinding -Config $cfgLab -CheckpointData $signed.Data -OutputPath $expDir -AvdApprovedSubscriptions @($script:SubOther) -RepoRoot $script:TestRepoRoot
        $out1.Binding['bindingOrigin'] | Should -Be 'missionlz'
        $out1.Binding['isLab'] | Should -BeTrue
        $out1.Binding['privateDnsZonesSubscription']['readOnlyPlatformSubscription'] | Should -BeTrue
        $out1.Binding['platformReferences']['privateDnsZoneResourceIds'].Count | Should -Be 15

        # isLab=false BUT Hub sub IS in AvdApprovedSubscriptions -> readOnlyPlatformSubscription=false
        $cfgProd = New-BaseMlzConfig @{ isLab = $false; environmentAbbreviation = 'prod' }
        $out2 = Export-MissionLzCafBinding -Config $cfgProd -CheckpointData $signed.Data -OutputPath $expDir -AvdApprovedSubscriptions @($script:SubHub) -RepoRoot $script:TestRepoRoot
        $out2.Binding['isLab'] | Should -BeFalse
        $out2.Binding['privateDnsZonesSubscription']['readOnlyPlatformSubscription'] | Should -BeFalse

        # Refuses in-repo write without -AllowInRepo
        { Export-MissionLzCafBinding -Config $cfgLab -CheckpointData $signed.Data -OutputPath $script:RepoRoot -RepoRoot $script:TestRepoRoot } | Should -Throw '*inside a git repository*'

        # Refuses degraded pausePhase
        $degradedCp = Read-DeployJsonSafe -RawText ($signed.Data | ConvertTo-Json -Depth 20)
        $degradedCp['pausedState'] = [ordered]@{ pausePhase = 'degraded'; isPaused = $false }
        { Export-MissionLzCafBinding -Config $cfgLab -CheckpointData $degradedCp -OutputPath $expDir -RepoRoot $script:TestRepoRoot } | Should -Throw "*pausePhase is 'degraded'*"
    }
}

Describe 'Invoke-MissionLzPause & Invoke-MissionLzResumePaused Guards' {
    It 'captures all ipConfigurations, enforces typed shared-hub confirmation, and transitions to degraded on IP drift during ResumePaused' {
        $pDir = Join-Path $script:SuiteTemp 'pause-test'
        [void](New-HardenedDirectory -Path $pDir)
        $cfg = New-BaseMlzConfig @{ additionalFwPipCount = 1 }
        $signed = New-SignedMlzCheckpoint -Config $cfg -Dir $pDir
        $ctxs = @{ $script:SubHub = New-MockMlzContext -SubId $script:SubHub }
        $hubVnetId = "/subscriptions/$($script:SubHub)/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/virtualNetworks/vnet-mlz01-hub"
        $pip1 = "/subscriptions/$($script:SubHub)/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/publicIPAddresses/pip-client-1"
        $pip2 = "/subscriptions/$($script:SubHub)/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/publicIPAddresses/pip-client-2"
        $pipMgmt = "/subscriptions/$($script:SubHub)/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/publicIPAddresses/pip-mgmt"

        $script:AllocPipCount = 0
        $mockFw = [pscustomobject]@{
            Name                      = 'afw-mlz01-hub'
            IpConfigurations          = @(
                [pscustomobject]@{ Name = 'ipconfig-client'; PrivateIPAddress = '10.0.128.4'; Subnet = [pscustomobject]@{ Id = "$hubVnetId/subnets/AzureFirewallSubnet" }; PublicIPAddress = [pscustomobject]@{ Id = $pip1 } },
                [pscustomobject]@{ Name = 'ipconfig-extra1'; PrivateIPAddress = ''; Subnet = [pscustomobject]@{ Id = "$hubVnetId/subnets/AzureFirewallSubnet" }; PublicIPAddress = [pscustomobject]@{ Id = $pip2 } }
            )
            ManagementIpConfiguration = [pscustomobject]@{ PublicIPAddress = [pscustomobject]@{ Id = $pipMgmt } }
        }
        $mockFw | Add-Member -MemberType ScriptMethod -Name Deallocate -Value { }
        $mockFw | Add-Member -MemberType ScriptMethod -Name Allocate -Value { param($v, $pips, $mgmt) $script:AllocPipCount = @($pips).Count }

        Mock -ModuleName MissionLzDeploy Get-AzFirewall { $mockFw }
        Mock -ModuleName MissionLzDeploy Set-AzFirewall {
            [pscustomobject]@{
                IpConfigurations = @([pscustomobject]@{ Name = 'ipconfig-client'; PrivateIPAddress = '10.0.128.9' })
            }
        }
        Mock -ModuleName MissionLzDeploy Get-AzVirtualNetwork { [pscustomobject]@{ Name = 'vnet-mlz01-hub' } }
        Mock -ModuleName MissionLzDeploy Get-AzPublicIpAddress { param($Name) [pscustomobject]@{ Name = $Name } }
        Mock -ModuleName MissionLzDeploy Get-AzVirtualNetworkPeering {
            @([pscustomobject]@{ Name = 'peer-ext'; RemoteVirtualNetwork = [pscustomobject]@{ Id = "/subscriptions/$($script:SubOther)/resourceGroups/rg-spoke/providers/Microsoft.Network/virtualNetworks/vnet-avd" } })
        }

        # Unattended fails closed on external peering
        { Invoke-MissionLzPause -CheckpointPath $signed.Path -PinnedContexts $ctxs -TenantId $script:TenantId -ApprovedSubscriptions @($script:SubHub) -Unattended -HmacKeyDirectory $script:HmacKeyDir -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot } | Should -Throw '*shared-hub guard*'

        # Interactive succeeds when typed confirmation matches 'PAUSE SHARED HUB FIREWALL'
        $pRes = Invoke-MissionLzPause -CheckpointPath $signed.Path -PinnedContexts $ctxs -TenantId $script:TenantId -ApprovedSubscriptions @($script:SubHub) -HmacKeyDirectory $script:HmacKeyDir -NowUtc $script:FixedNow -PromptFn { param($m) 'PAUSE SHARED HUB FIREWALL' } -RepoRoot $script:TestRepoRoot
        $pRes.ExitCode | Should -Be 0
        $pRes.CapturedIpConfigCount | Should -Be 2
        $pRes.PausePhase | Should -Be 'paused'

        # ResumePaused allocates BOTH client PIPs, detects private IP drift (10.0.128.4 -> 10.0.128.9), and marks degraded
        $rRes = Invoke-MissionLzResumePaused -CheckpointPath $signed.Path -PinnedContexts $ctxs -TenantId $script:TenantId -ApprovedSubscriptions @($script:SubHub) -HmacKeyDirectory $script:HmacKeyDir -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot
        $script:AllocPipCount | Should -Be 2
        $rRes.ExitCode | Should -Be 2
        $rRes.PausePhase | Should -Be 'degraded'
        { Export-MissionLzCafBinding -Config $cfg -CheckpointData $rRes.CheckpointData -OutputPath $pDir -RepoRoot $script:TestRepoRoot } | Should -Throw "*pausePhase is 'degraded'*"
    }

    It 'rejects -Force in -Unattended and strips ANSI/bidi when enforcing 10-500 rune ForceRationale' {
        $pDir = Join-Path $script:SuiteTemp 'pause-force'
        [void](New-HardenedDirectory -Path $pDir)
        $cfg = New-BaseMlzConfig @{ isLab = $false; environmentAbbreviation = 'prod' }
        $signed = New-SignedMlzCheckpoint -Config $cfg -Dir $pDir
        $ctxs = @{ $script:SubHub = New-MockMlzContext -SubId $script:SubHub }

        { Invoke-MissionLzPause -CheckpointPath $signed.Path -PinnedContexts $ctxs -Force -ForceRationale 'Valid rationale for maintenance window' -Unattended -HmacKeyDirectory $script:HmacKeyDir -RepoRoot $script:TestRepoRoot } | Should -Throw '*interactive-only*'
        { ConvertTo-MlzSanitizedRationale -Text ("`e[31m" + [char]0x202E + 'short') -MinRunes 10 -MaxRunes 500 } | Should -Throw '*between 10 and 500 Unicode runes*'
    }
}

Describe 'Invoke-MissionLzTeardown Safety Gates & Ordered M.1..M.8 Execution' {
    It 'refuses tag-only teardown, external Connected/Disconnected peerings, external DNS links, and executes M.1..M.8 with NAT detach, Flow Logs before storage, and non-fatal KV purge protection' {
        $tdDir = Join-Path $script:SuiteTemp 'teardown-test'
        [void](New-HardenedDirectory -Path $tdDir)
        $cfg = New-BaseMlzConfig @{ deployHubNatGateway = $true; deployDefender = $false }
        $signed = New-SignedMlzCheckpoint -Config $cfg -Dir $tdDir
        $ctxs = @{ $script:SubHub = New-MockMlzContext -SubId $script:SubHub }
        $hSub = $script:SubHub
        $hubVnetId = "/subscriptions/$hSub/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/virtualNetworks/vnet-mlz01-hub"
        $natGwId = "/subscriptions/$hSub/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/natGateways/nat-mlz01-hub"
        $flowLogId = "/subscriptions/$hSub/resourceGroups/NetworkWatcherRG/providers/Microsoft.Network/networkWatchers/NetworkWatcher_eastus2/flowLogs/fl-mlz01-hub"
        $diagStId = "/subscriptions/$hSub/resourceGroups/rg-mlz01-hub/providers/Microsoft.Storage/storageAccounts/stmlz01diag"
        $kvId = "/subscriptions/$hSub/resourceGroups/rg-mlz01-hub/providers/Microsoft.KeyVault/vaults/kvmlz01cmk"
        $lawId = "/subscriptions/$hSub/resourceGroups/rg-mlz01-ops/providers/Microsoft.OperationalInsights/workspaces/log-mlz01-ops"

        Mock -ModuleName MissionLzDeploy Test-IsLabSubscription { [pscustomobject]@{ Verified = $true; Source = 'subscription-tag' } }
        Mock -ModuleName MissionLzDeploy Invoke-AzRestMethod { [pscustomobject]@{ StatusCode = 200; Content = '{}' } }

        # 1. Refuses tag-only / zero deployment-op ownership
        Mock -ModuleName MissionLzDeploy Get-RecursiveDeploymentResources { [pscustomobject]@{ ResourceGroups = @(); ResourceIds = @() } }
        { Invoke-MissionLzTeardown -CheckpointPath $signed.Path -PinnedContexts $ctxs -Execute -DiscardLastCopy -HmacKeyDirectory $script:HmacKeyDir -RepoRoot $script:TestRepoRoot } | Should -Throw '*tag-only teardown is strictly forbidden*'

        # 2. Refuses external Hub peering distinguishing Connected vs Disconnected
        Mock -ModuleName MissionLzDeploy Get-RecursiveDeploymentResources {
            [pscustomobject]@{
                ResourceGroups = @('rg-mlz01-hub', 'rg-mlz01-ops')
                ResourceIds    = @($hubVnetId, $natGwId, $flowLogId, $diagStId, $kvId, $lawId)
            }
        }
        Mock -ModuleName MissionLzDeploy Get-AzPrivateDnsVirtualNetworkLink { @() }
        Mock -ModuleName MissionLzDeploy Get-AzVirtualNetworkPeering {
            @(
                [pscustomobject]@{ Id = "$hubVnetId/virtualNetworkPeerings/p-conn"; Name = 'p-conn'; PeeringState = 'Connected'; RemoteVirtualNetwork = [pscustomobject]@{ Id = "/subscriptions/$($script:SubOther)/resourceGroups/rg-avd/providers/Microsoft.Network/virtualNetworks/vnet-avd1" } },
                [pscustomobject]@{ Id = "$hubVnetId/virtualNetworkPeerings/p-disc"; Name = 'p-disc'; PeeringState = 'Disconnected'; RemoteVirtualNetwork = [pscustomobject]@{ Id = "/subscriptions/$($script:SubOther)/resourceGroups/rg-avd/providers/Microsoft.Network/virtualNetworks/vnet-avd2" } }
            )
        }
        { Invoke-MissionLzTeardown -CheckpointPath $signed.Path -PinnedContexts $ctxs -Execute -DiscardLastCopy -HmacKeyDirectory $script:HmacKeyDir -RepoRoot $script:TestRepoRoot } | Should -Throw '*Connected*Disconnected*'

        # 3. Refuses external Private DNS VNet link
        Mock -ModuleName MissionLzDeploy Get-AzVirtualNetworkPeering { @() }
        Mock -ModuleName MissionLzDeploy Get-AzPrivateDnsVirtualNetworkLink {
            @([pscustomobject]@{ Name = 'ext-link'; VirtualNetworkId = "/subscriptions/$($script:SubOther)/resourceGroups/rg-avd/providers/Microsoft.Network/virtualNetworks/vnet-avd1" })
        }
        { Invoke-MissionLzTeardown -CheckpointPath $signed.Path -PinnedContexts $ctxs -Execute -DiscardLastCopy -HmacKeyDirectory $script:HmacKeyDir -RepoRoot $script:TestRepoRoot } | Should -Throw '*external Private DNS VNet links*'

        # 4. Full ordered M.1..M.8 execution: verify NAT detach before NAT delete, Flow Logs before Storage, non-fatal KV PurgeProtectionEnabled
        $script:CallOrder = [System.Collections.Generic.List[string]]::new()
        Mock -ModuleName MissionLzDeploy Get-AzPrivateDnsVirtualNetworkLink { @() }
        Mock -ModuleName MissionLzDeploy Get-AzResourceLock { @() }
        Mock -ModuleName MissionLzDeploy Get-AzVirtualNetwork {
            [pscustomobject]@{
                Name    = 'vnet-mlz01-hub'
                Subnets = @([pscustomobject]@{ Name = 'AzureFirewallSubnet'; NatGateway = [pscustomobject]@{ Id = $natGwId } })
            }
        }
        Mock -ModuleName MissionLzDeploy Set-AzVirtualNetwork { $script:CallOrder.Add('DetachNatGw') }
        Mock -ModuleName MissionLzDeploy Remove-AzNatGateway { $script:CallOrder.Add('RemoveNatGw') }
        Mock -ModuleName MissionLzDeploy Get-AzVM { @() }
        Mock -ModuleName MissionLzDeploy Get-AzResource { @() }
        Mock -ModuleName MissionLzDeploy Get-AzDisk { @() }
        Mock -ModuleName MissionLzDeploy Remove-AzNetworkWatcherFlowLog { $script:CallOrder.Add('RemoveFlowLog') }
        Mock -ModuleName MissionLzDeploy Remove-AzOperationalInsightsWorkspace { $script:CallOrder.Add('RemoveLaw') }
        Mock -ModuleName MissionLzDeploy Remove-AzStorageAccount { $script:CallOrder.Add('RemoveStorage') }
        Mock -ModuleName MissionLzDeploy Remove-AzKeyVault {
            param($InRemovedState)
            if ($InRemovedState) {
                $script:CallOrder.Add('PurgeKvAttempt')
                throw 'Operation failed: PurgeProtectionEnabled is set on this vault.'
            }
            $script:CallOrder.Add('SoftDeleteKv')
        }
        Mock -ModuleName MissionLzDeploy Get-AzResourceGroup { param($Name) [pscustomobject]@{ ResourceGroupName = $Name } }
        Mock -ModuleName MissionLzDeploy Remove-AzResourceGroup { param($Name) $script:CallOrder.Add("RemoveRg:$Name") }

        $tdRes = Invoke-MissionLzTeardown -CheckpointPath $signed.Path -PinnedContexts $ctxs -Execute -DiscardLastCopy -HmacKeyDirectory $script:HmacKeyDir -RepoRoot $script:TestRepoRoot
        $tdRes.ExitCode | Should -Be 0
        @($tdRes.ExecutedSteps) | Should -Be @('M.1', 'M.2', 'M.3', 'M.4', 'M.5', 'M.6', 'M.7', 'M.8')
        $script:CallOrder.IndexOf('DetachNatGw') | Should -BeLessThan $script:CallOrder.IndexOf('RemoveNatGw')
        $script:CallOrder.IndexOf('RemoveFlowLog') | Should -BeLessThan $script:CallOrder.IndexOf('RemoveStorage')
        $tdRes.SoftDeletedKeyVaults.Count | Should -Be 1
        $tdRes.SoftDeletedKeyVaults[0]['state'] | Should -Be 'softDeletedPurgeProtected'
        $tdRes.SoftDeletedKeyVaults[0]['standingChargeUsd'] | Should -Be 0
    }

    It 'enforces vpnGateway [SecureString] sharedKey splatting and external LAW diagnostic / -ForceRemoveExternalPeerings teardown gates' {
        $vDir = Join-Path $script:SuiteTemp 'vpn-and-gates'
        [void](New-HardenedDirectory -Path $vDir)
        $cfg = New-BaseMlzConfig @{
            deployVpnGateway         = $true
            vpnGatewaySku            = 'VpnGw2'
            vpnLocalGatewayIpAddress = '198.51.100.10'
            vpnLocalAddressPrefixes  = @('10.200.0.0/16')
        }
        $signed = New-SignedMlzCheckpoint -Config $cfg -Dir $vDir
        $ctxs = @{ $script:SubHub = New-MockMlzContext -SubId $script:SubHub }
        $fakeTpl = Join-Path $vDir 'vgw.json'
        [System.IO.File]::WriteAllText($fakeTpl, '{"parameters":{"sharedKey":{"type":"securestring"}}}')
        $checkout = [pscustomobject]@{ VerifiedTemplates = @{ vpnGateway = [pscustomobject]@{ FullPath = $fakeTpl } } }

        # Rejects missing or plaintext sharedKey
        { Invoke-MissionLzStage -Stage 'vpnGateway' -Config $cfg -CheckoutInfo $checkout -PinnedContexts $ctxs -OutputPath $vDir -CheckpointPath $signed.Path -CheckpointData $signed.Data -SecretParameters @{ sharedKey = 'plaintext-forbidden' } -HmacKeyDirectory $script:HmacKeyDir -RepoRoot $script:TestRepoRoot } | Should -Throw '*SecureString*'

        # Succeeds with [SecureString] sharedKey and sets virtualNetworkGatewayOnHub=true
        $script:SeenSecureKey = $false
        Mock -ModuleName MissionLzDeploy Get-AzSubscriptionDeploymentWhatIfResult { [pscustomobject]@{ Status = 'Succeeded'; Changes = @() } }
        Mock -ModuleName MissionLzDeploy New-AzSubscriptionDeployment {
            param($sharedKey)
            if ($sharedKey -is [System.Security.SecureString]) { $script:SeenSecureKey = $true }
            [pscustomobject]@{ ProvisioningState = 'Succeeded'; Outputs = @{} }
        }
        Mock -ModuleName MissionLzDeploy Get-RecursiveDeploymentResources { [pscustomobject]@{ ResourceGroups = @('rg-mlz01-hub'); ResourceIds = @() } }
        $secKey = ConvertTo-SecureString 'S2S-Psk-Test-999!' -AsPlainText -Force
        $vpnRes = Invoke-MissionLzStage -Stage 'vpnGateway' -Config $cfg -CheckoutInfo $checkout -PinnedContexts $ctxs -OutputPath $vDir -CheckpointPath $signed.Path -CheckpointData $signed.Data -SecretParameters @{ sharedKey = $secKey } -HmacKeyDirectory $script:HmacKeyDir -RepoRoot $script:TestRepoRoot
        $script:SeenSecureKey | Should -BeTrue
        $vpnRes.DiscoveredHubOutputs['virtualNetworkGatewayOnHub'] | Should -BeTrue

        # Teardown refuses external LAW diagnostic consumer
        $hSub = $script:SubHub
        $hubVnetId = "/subscriptions/$hSub/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/virtualNetworks/vnet-mlz01-hub"
        Mock -ModuleName MissionLzDeploy Test-IsLabSubscription { [pscustomobject]@{ Verified = $true; Source = 'subscription-tag' } }
        Mock -ModuleName MissionLzDeploy Get-RecursiveDeploymentResources { [pscustomobject]@{ ResourceGroups = @('rg-mlz01-hub'); ResourceIds = @($hubVnetId) } }
        Mock -ModuleName MissionLzDeploy Get-AzVirtualNetworkPeering { @() }
        Mock -ModuleName MissionLzDeploy Get-AzPrivateDnsVirtualNetworkLink { @() }
        Mock -ModuleName MissionLzDeploy Invoke-AzRestMethod {
            [pscustomobject]@{ StatusCode = 200; Content = '{"externalConsumerResourceIds":["/subscriptions/44444444-4444-4444-4444-444444444444/resourceGroups/rg-ext/providers/Microsoft.DesktopVirtualization/hostPools/hp-ext"]}' }
        }
        { Invoke-MissionLzTeardown -CheckpointPath $signed.Path -PinnedContexts $ctxs -Execute -DiscardLastCopy -HmacKeyDirectory $script:HmacKeyDir -RepoRoot $script:TestRepoRoot } | Should -Throw '*external diagnostic consumers*'

        # -ForceRemoveExternalPeerings forbidden in -Unattended and requires explicit peering ID list
        Mock -ModuleName MissionLzDeploy Invoke-AzRestMethod { [pscustomobject]@{ StatusCode = 200; Content = '{}' } }
        $extPeerId = "$hubVnetId/virtualNetworkPeerings/p-ext"
        Mock -ModuleName MissionLzDeploy Get-AzVirtualNetworkPeering {
            @([pscustomobject]@{ Id = $extPeerId; Name = 'p-ext'; PeeringState = 'Connected'; RemoteVirtualNetwork = [pscustomobject]@{ Id = "/subscriptions/$($script:SubOther)/resourceGroups/rg-avd/providers/Microsoft.Network/virtualNetworks/vnet-avd" } })
        }
        { Invoke-MissionLzTeardown -CheckpointPath $signed.Path -PinnedContexts $ctxs -Execute -DiscardLastCopy -ForceRemoveExternalPeerings -ConfirmedExternalPeeringIds @($extPeerId) -Unattended -HmacKeyDirectory $script:HmacKeyDir -RepoRoot $script:TestRepoRoot } | Should -Throw '*interactive-only*'
        { Invoke-MissionLzTeardown -CheckpointPath $signed.Path -PinnedContexts $ctxs -Execute -DiscardLastCopy -ForceRemoveExternalPeerings -ConfirmedExternalPeeringIds @() -HmacKeyDirectory $script:HmacKeyDir -RepoRoot $script:TestRepoRoot } | Should -Throw '*missing from explicit -ConfirmedExternalPeeringIds*'
    }
}

Describe 'PR #536 Copilot Review Regressions' {
    It 'reads top-level usage fields (firewallDataProcessedGb, sentinelIngestionGb, flowLogsGb, diagStorageGb) in Get-MissionLzCostEstimate' {
        $baseCfg = New-BaseMlzConfig @{ deploySentinel = $true }
        $ovrCfg = New-BaseMlzConfig @{
            deploySentinel          = $true
            firewallDataProcessedGb = 250
            sentinelIngestionGb     = 10
            flowLogsGb              = 50
            diagStorageGb           = 200
        }
        $estBase = Get-MissionLzCostEstimate -Config $baseCfg -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot
        $estOvr = Get-MissionLzCostEstimate -Config $ovrCfg -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot
        [decimal]$estOvr['totalCeilingUsd'] | Should -BeGreaterThan ([decimal]$estBase['totalCeilingUsd'])
        ($estOvr['lineItems'] | Where-Object { $_['meterKey'] -eq 'nva:DataProcessed' })['quantity'] | Should -Be 250
        ($estOvr['lineItems'] | Where-Object { $_['meterKey'] -eq 'sentinel:PerGB' })['quantity'] | Should -Be 10
        ($estOvr['lineItems'] | Where-Object { $_['meterKey'] -eq 'flowLogs:PerGB' })['quantity'] | Should -Be 50
        ($estOvr['lineItems'] | Where-Object { $_['meterKey'] -eq 'storage:LRS' })['quantity'] | Should -Be 200
    }

    It 'allows extended horizonHours up to 336 with justification and opt-in, and rejects without justification' {
        $noJustCfg = New-BaseMlzConfig @{ horizonHours = 48; teardownDeadlineUtc = '2026-12-30T22:00:00Z' }
        $rNoJust = Test-MissionLzConfig -Config $noJustCfg -AllowExtendedDeadline -ExtendedDeadlineJustification 'Testing' -RepoRoot $script:TestRepoRoot -NowUtc $script:FixedNow
        $rNoJust.Valid | Should -BeFalse

        $okCfg = New-BaseMlzConfig @{ horizonHours = 48; extendedDeadlineJustification = 'Extended 48h AVD soak validation'; teardownDeadlineUtc = '2026-12-30T22:00:00Z' }
        $rOk = Test-MissionLzConfig -Config $okCfg -AllowExtendedDeadline -ExtendedDeadlineJustification 'Extended 48h AVD soak validation' -RepoRoot $script:TestRepoRoot -NowUtc $script:FixedNow
        $rOk.Valid | Should -BeTrue -Because ($rOk.Errors -join '; ')
    }

    It 'validates initialized, running-stage, paused, and degraded checkpoints against missionlz-checkpoint.schema.json' {
        $cpSchema = Read-DeployJsonSafe -Path (Join-Path $script:RepoRoot 'site/deploy/missionlz-checkpoint.schema.json')
        $cfg = New-BaseMlzConfig
        $est = Get-MissionLzCostEstimate -Config $cfg -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot
        $wce = ConvertTo-MissionLzWrittenCostEstimate -Estimate $est -Config $cfg
        $cp = [ordered]@{
            schema                 = 'missionlz-checkpoint/v1'
            labRunId               = [string]$cfg['labRunId']
            missionLzRef           = [string]$cfg['missionLzRef']
            cloud                  = [string]$cfg['cloud']
            tenantId               = [string]$cfg['tenantId']
            approvedSubscriptions  = [string[]]@($cfg['approvedSubscriptions'])
            isLab                  = $true
            teardownDeadlineUtc    = [string]$cfg['teardownDeadlineUtc']
            startedAtUtc           = '2026-12-28T22:00:00Z'
            resolvedConfig         = $cfg
            resolvedConfigDigest   = ('a' * 64)
            estimateDigest         = [string]$est['estimateDigest']
            writtenCostEstimate    = $wce
            stages                 = @(
                [ordered]@{
                    stage          = 'mlzCore'
                    deploymentName = 'mlz01-core-test01'
                    subscriptionId = $script:SubHub
                    location       = 'eastus2'
                    status         = 'running'
                    startedAtUtc   = '2026-12-28T22:01:00Z'
                }
            )
            ownershipManifest      = [ordered]@{
                subscriptionIds         = [string[]]@($script:SubHub)
                deploymentNames         = [string[]]@('mlz01-core-test01')
                resourceGroupIds        = [string[]]@("/subscriptions/$($script:SubHub)/resourceGroups/rg-mlz01-hub")
                resourceIds             = [string[]]@()
                verifiedByDeploymentOps = $true
            }
            pausedState            = [ordered]@{
                isPaused                = $true
                pausePhase              = 'paused'
                wasDeallocated          = $true
                pausedStandingHourlyUsd = 0.25
                driftedPrivateIp        = '10.0.128.9'
            }
            discoveredHubOutputs   = [ordered]@{}
            completedTeardownSteps = @()
        }
        $check = Test-DeployJsonSchema -Data $cp -Schema $cpSchema
        $check.Valid | Should -BeTrue -Because ($check.Errors -join '; ')
    }

    It 'does not mark M.1 complete when Remove-AzResourceLock throws' {
        $mDir = Join-Path $script:SuiteTemp 'm1-fail-test'
        [void](New-HardenedDirectory -Path $mDir)
        $cfg = New-BaseMlzConfig
        $signed = New-SignedMlzCheckpoint -Config $cfg -Dir $mDir
        $ctxs = @{ $script:SubHub = New-MockMlzContext -SubId $script:SubHub }
        $hubVnetId = "/subscriptions/$($script:SubHub)/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/virtualNetworks/vnet-mlz01-hub"
        Mock -ModuleName MissionLzDeploy Test-IsLabSubscription { [pscustomobject]@{ Verified = $true; Source = 'subscription-tag' } }
        Mock -ModuleName MissionLzDeploy Get-RecursiveDeploymentResources { [pscustomobject]@{ ResourceGroups = @('rg-mlz01-hub'); ResourceIds = @($hubVnetId) } }
        Mock -ModuleName MissionLzDeploy Get-AzVirtualNetworkPeering { @() }
        Mock -ModuleName MissionLzDeploy Get-AzPrivateDnsVirtualNetworkLink { @() }
        Mock -ModuleName MissionLzDeploy Invoke-AzRestMethod { [pscustomobject]@{ StatusCode = 200; Content = '{}' } }
        Mock -ModuleName MissionLzDeploy Get-AzResourceLock { @([pscustomobject]@{ LockId = "/subscriptions/$($script:SubHub)/resourceGroups/rg-mlz01-hub/providers/Microsoft.Authorization/locks/lk1" }) }
        Mock -ModuleName MissionLzDeploy Remove-AzResourceLock { throw 'Simulated RBAC failure removing lock' }

        { Invoke-MissionLzTeardown -CheckpointPath $signed.Path -PinnedContexts $ctxs -Execute -DiscardLastCopy -HmacKeyDirectory $script:HmacKeyDir -RepoRoot $script:TestRepoRoot } | Should -Throw '*M.1 NOT marked complete*'
        $reloaded = Read-DeployJsonSafe -Path $signed.Path
        @($reloaded['completedTeardownSteps']) | Should -Not -Contain 'M.1'
    }

    It 'forces readOnlyPlatformSubscription=true for subs in readOnlyPlatformSubscriptions even without -AvdApprovedSubscriptions' {
        $roDir = Join-Path $script:SuiteTemp 'ro-c37-test'
        [void](New-HardenedDirectory -Path $roDir)
        $cfg = New-BaseMlzConfig @{
            emitCafBindingReadOnlyPlatform = $false
            readOnlyPlatformSubscriptions  = @($script:SubHub)
            approvedSubscriptions          = @($script:SubHub, $script:SubOther)
        }
        $signed = New-SignedMlzCheckpoint -Config $cfg -Dir $roDir
        $out = Export-MissionLzCafBinding -Config $cfg -CheckpointData $signed.Data -OutputPath $roDir -RepoRoot $script:TestRepoRoot
        $out.Binding['connectivitySubscription']['readOnlyPlatformSubscription'] | Should -BeTrue
        $out.Binding['privateDnsZonesSubscription']['readOnlyPlatformSubscription'] | Should -BeTrue
    }

    It 'runs Invoke-MissionLzDeploy.ps1 -EstimateOnly in a fresh child pwsh process without pre-importing FederalAvdDeploy.psm1' {
        $cliDir = New-MlzTempDir -Prefix 'mlz-cli-smoke-'
        try {
            $cfg = New-BaseMlzConfig @{
                location                       = 'centralus'
                deployHubNatGateway            = $true
                natGatewayPublicIpPrefixLength = 31
            }
            $cfgPath = Join-Path $cliDir 'missionlz-config.json'
            [System.IO.File]::WriteAllText($cfgPath, ($cfg | ConvertTo-Json -Depth 10), [System.Text.UTF8Encoding]::new($false))
            $rawOut = & pwsh -NoProfile -NonInteractive -File $script:EntryScriptPath -ConfigFile $cfgPath -EstimateOnly -NowUtc $script:FixedNow.ToString('o') 2>&1
            $childExit = $LASTEXITCODE
            $outText = ($rawOut | ForEach-Object { [string]$_ }) -join "`n"
            $childExit | Should -Be 0 -Because "fresh child Invoke-MissionLzDeploy.ps1 failed: $outText"
            $est = $outText | ConvertFrom-Json
            $est.canApproveGoBatch | Should -BeTrue
            @($est.missingMeters).Count | Should -Be 0
        }
        finally {
            Remove-Item -LiteralPath $cliDir -Recurse -Force -ErrorAction SilentlyContinue
        }
    }

    It 'fails closed on Teardown -Execute when Test-IsLabSubscription returns PSCustomObject Verified=false' {
        $labDir = Join-Path $script:SuiteTemp 'lab-gate-deny-test'
        [void](New-HardenedDirectory -Path $labDir)
        $cfg = New-BaseMlzConfig
        $signed = New-SignedMlzCheckpoint -Config $cfg -Dir $labDir
        $ctxs = @{ $script:SubHub = New-MockMlzContext -SubId $script:SubHub }
        $hubVnetId = "/subscriptions/$($script:SubHub)/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/virtualNetworks/vnet-mlz01-hub"
        $script:SeenUnattendedFlag = $false
        Mock -ModuleName MissionLzDeploy Get-RecursiveDeploymentResources { [pscustomobject]@{ ResourceGroups = @('rg-mlz01-hub'); ResourceIds = @($hubVnetId) } }
        Mock -ModuleName MissionLzDeploy Get-AzVirtualNetworkPeering { @() }
        Mock -ModuleName MissionLzDeploy Get-AzPrivateDnsVirtualNetworkLink { @() }
        Mock -ModuleName MissionLzDeploy Invoke-AzRestMethod { [pscustomobject]@{ StatusCode = 200; Content = '{}' } }
        Mock -ModuleName MissionLzDeploy Test-IsLabSubscription {
            $script:SeenUnattendedFlag = [bool]$Unattended
            [pscustomobject]@{ Verified = $false; Source = 'none' }
        }
        { Invoke-MissionLzTeardown -CheckpointPath $signed.Path -PinnedContexts $ctxs -Execute -DiscardLastCopy -Unattended -HmacKeyDirectory $script:HmacKeyDir -RepoRoot $script:TestRepoRoot } | Should -Throw '*failed out-of-band Test-IsLabSubscription check*'
        $script:SeenUnattendedFlag | Should -BeTrue
    }
}

Describe 'MissionLZ CLI Context Binding, Pause/Resume Real-SDK & AST Guards' {
    It 'passes mandatory -LabRunId to Initialize-DeployAzContext for single-sub lab and multi-sub non-lab configs' {
        $cliDir = New-MlzTempDir -Prefix 'mlz-cli-ctx-'
        try {
            $script:CapturedCtxCalls = [System.Collections.Generic.List[hashtable]]::new()
            Mock -ModuleName MissionLzDeploy Initialize-DeployAzContext {
                param($LabRunId, $SubscriptionId, $TenantId, $Cloud, [switch]$HeadlessDeviceCode)
                $script:CapturedCtxCalls.Add(@{ LabRunId = $LabRunId; SubscriptionId = $SubscriptionId })
                return (New-MockMlzContext -SubId $SubscriptionId)
            }
            Mock -ModuleName MissionLzDeploy Test-MissionLzPreflight {
                return [pscustomobject]@{ Passed = $true; Errors = @() }
            }

            # Case 1: single-sub lab config with explicit labRunId
            $singleCfg = New-BaseMlzConfig @{ labRunId = 'mlz-single-lab' }
            $singlePath = Join-Path $cliDir 'single.json'
            [System.IO.File]::WriteAllText($singlePath, ($singleCfg | ConvertTo-Json -Depth 10), [System.Text.UTF8Encoding]::new($false))
            $rc1 = Invoke-MissionLzCli -ParameterSetName 'Config' -ConfigFile $singlePath -PreflightOnly -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot
            $rc1 | Should -Be 0
            $script:CapturedCtxCalls.Count | Should -Be 1
            $script:CapturedCtxCalls[0].LabRunId | Should -Be 'mlz-single-lab'
            $script:CapturedCtxCalls[0].SubscriptionId | Should -Be $script:SubHub

            # Case 2: multi-sub non-lab config without labRunId -> distinct suffixed LabRunId per sub
            $script:CapturedCtxCalls.Clear()
            $multiCfg = New-BaseMlzConfig @{
                isLab                    = $false
                environmentAbbreviation  = 'prod'
                hubSubscriptionId        = $script:SubHub
                operationsSubscriptionId = $script:SubOps
                approvedSubscriptions    = @($script:SubHub, $script:SubOps)
            }
            $multiCfg.Remove('labRunId')
            $multiCfg.Remove('teardownDeadlineUtc')
            $multiPath = Join-Path $cliDir 'multi.json'
            [System.IO.File]::WriteAllText($multiPath, ($multiCfg | ConvertTo-Json -Depth 10), [System.Text.UTF8Encoding]::new($false))
            $rc2 = Invoke-MissionLzCli -ParameterSetName 'Config' -ConfigFile $multiPath -PreflightOnly -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot
            $rc2 | Should -Be 0
            $script:CapturedCtxCalls.Count | Should -Be 2
            $expectedHubId = "mlz-mlz01-prod-$($script:SubHub.Substring(0, 8))"
            $expectedOpsId = "mlz-mlz01-prod-$($script:SubOps.Substring(0, 8))"
            @($script:CapturedCtxCalls | ForEach-Object { $_.LabRunId }) | Should -Contain $expectedHubId
            @($script:CapturedCtxCalls | ForEach-Object { $_.LabRunId }) | Should -Contain $expectedOpsId
            ($script:CapturedCtxCalls[0].LabRunId -cne $script:CapturedCtxCalls[1].LabRunId) | Should -BeTrue
        }
        finally {
            Remove-Item -LiteralPath $cliDir -Recurse -Force -ErrorAction SilentlyContinue
        }
    }

    It 'skips already-deleted VMs (such as deleted CMK temp VMs) in ownershipManifest.resourceIds during Invoke-MissionLzPause' {
        $pDir = Join-Path $script:SuiteTemp 'pause-missing-vm'
        [void](New-HardenedDirectory -Path $pDir)
        $cfg = New-BaseMlzConfig
        $hSub = $script:SubHub
        $deletedVmId = "/subscriptions/$hSub/resourceGroups/rg-mlz01-hub/providers/Microsoft.Compute/virtualMachines/vm-cmk-temp"
        $liveVmId = "/subscriptions/$hSub/resourceGroups/rg-mlz01-hub/providers/Microsoft.Compute/virtualMachines/vm-jumpbox-live"
        $hubVnetId = "/subscriptions/$hSub/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/virtualNetworks/vnet-mlz01-hub"
        $pip1 = "/subscriptions/$hSub/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/publicIPAddresses/pip-client-1"

        $signed = New-SignedMlzCheckpoint -Config $cfg -Dir $pDir -Extra @{
            ownershipManifest = [ordered]@{
                deploymentNames = @('mlz-mlz01-mlzCore-lab01')
                resourceGroups  = @('rg-mlz01-hub', 'rg-mlz01-ops')
                resourceIds     = @(
                    $hubVnetId,
                    "/subscriptions/$hSub/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/azureFirewalls/afw-mlz01-hub",
                    $deletedVmId,
                    $liveVmId
                )
            }
        }
        $ctxs = @{ $hSub = New-MockMlzContext -SubId $hSub }

        $mockFw = [pscustomobject]@{
            Name                      = 'afw-mlz01-hub'
            IpConfigurations          = @(
                [pscustomobject]@{ Name = 'ipconfig-client'; PrivateIPAddress = '10.0.128.4'; Subnet = [pscustomobject]@{ Id = "$hubVnetId/subnets/AzureFirewallSubnet" }; PublicIPAddress = [pscustomobject]@{ Id = $pip1 } }
            )
            ManagementIpConfiguration = $null
        }
        $mockFw | Add-Member -MemberType ScriptMethod -Name Deallocate -Value { }
        $script:StoppedVmNames = [System.Collections.Generic.List[string]]::new()

        Mock -ModuleName MissionLzDeploy Get-AzFirewall { $mockFw }
        Mock -ModuleName MissionLzDeploy Set-AzFirewall { $mockFw }
        Mock -ModuleName MissionLzDeploy Get-AzVirtualNetworkPeering { @() }
        Mock -ModuleName MissionLzDeploy Get-AzVM {
            param($ResourceGroupName, $Name)
            if ($Name -eq 'vm-cmk-temp') { return $null }
            return [pscustomobject]@{ Name = $Name; ResourceGroupName = $ResourceGroupName }
        }
        Mock -ModuleName MissionLzDeploy Stop-AzVM {
            param($ResourceGroupName, $Name)
            $script:StoppedVmNames.Add($Name)
        }

        $pRes = Invoke-MissionLzPause -CheckpointPath $signed.Path -PinnedContexts $ctxs -TenantId $script:TenantId -ApprovedSubscriptions @($hSub) -Unattended -HmacKeyDirectory $script:HmacKeyDir -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot
        $pRes.ExitCode | Should -Be 0
        $pRes.PausePhase | Should -Be 'paused'
        @($script:StoppedVmNames) | Should -Be @('vm-jumpbox-live')
        @($pRes.CheckpointData['pausedState']['deallocatedVmResourceIds']) | Should -Be @($liveVmId)
    }

    It 'invokes 3-arg Allocate with null ManagementPublicIpAddress in mocked ResumePaused' {
        $pDir = Join-Path $script:SuiteTemp 'resume-null-mgmt'
        [void](New-HardenedDirectory -Path $pDir)
        $cfg = New-BaseMlzConfig
        $hSub = $script:SubHub
        $signed = New-SignedMlzCheckpoint -Config $cfg -Dir $pDir
        $ctxs = @{ $hSub = New-MockMlzContext -SubId $hSub }
        $hubVnetId = "/subscriptions/$hSub/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/virtualNetworks/vnet-mlz01-hub"
        $pip1 = "/subscriptions/$hSub/resourceGroups/rg-mlz01-hub/providers/Microsoft.Network/publicIPAddresses/pip-client-1"

        $script:CapturedAllocArgCount = -1
        $script:CapturedAllocMgmt = 'UNSET'
        $mockFw = [pscustomobject]@{
            Name                      = 'afw-mlz01-hub'
            IpConfigurations          = @(
                [pscustomobject]@{ Name = 'ipconfig-client'; PrivateIPAddress = '10.0.128.4'; Subnet = [pscustomobject]@{ Id = "$hubVnetId/subnets/AzureFirewallSubnet" }; PublicIPAddress = [pscustomobject]@{ Id = $pip1 } }
            )
            ManagementIpConfiguration = $null
        }
        $mockFw | Add-Member -MemberType ScriptMethod -Name Deallocate -Value { }
        $mockFw | Add-Member -MemberType ScriptMethod -Name Allocate -Value {
            $script:CapturedAllocArgCount = $args.Count
            $script:CapturedAllocMgmt = if ($args.Count -ge 3) { $args[2] } else { 'MISSING' }
        }

        Mock -ModuleName MissionLzDeploy Get-AzFirewall { $mockFw }
        Mock -ModuleName MissionLzDeploy Set-AzFirewall {
            [pscustomobject]@{
                IpConfigurations = @([pscustomobject]@{ Name = 'ipconfig-client'; PrivateIPAddress = '10.0.128.4' })
            }
        }
        Mock -ModuleName MissionLzDeploy Get-AzVirtualNetwork { [pscustomobject]@{ Name = 'vnet-mlz01-hub' } }
        Mock -ModuleName MissionLzDeploy Get-AzPublicIpAddress { param($Name) [pscustomobject]@{ Name = $Name } }
        Mock -ModuleName MissionLzDeploy Get-AzVirtualNetworkPeering { @() }

        $pRes = Invoke-MissionLzPause -CheckpointPath $signed.Path -PinnedContexts $ctxs -TenantId $script:TenantId -ApprovedSubscriptions @($hSub) -Unattended -HmacKeyDirectory $script:HmacKeyDir -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot
        $pRes.ExitCode | Should -Be 0
        $rRes = Invoke-MissionLzResumePaused -CheckpointPath $signed.Path -PinnedContexts $ctxs -TenantId $script:TenantId -ApprovedSubscriptions @($hSub) -HmacKeyDirectory $script:HmacKeyDir -NowUtc $script:FixedNow -RepoRoot $script:TestRepoRoot
        $rRes.ExitCode | Should -Be 0
        $rRes.PausePhase | Should -Be 'active'
        $script:CapturedAllocArgCount | Should -Be 3
        $script:CapturedAllocMgmt | Should -BeNullOrEmpty
    }

    It 'invokes real Az.Network PSAzureFirewall.Allocate with typed PSPublicIpAddress[] and both null and non-null management PIP' {
        $hasNetwork = $null -ne (Get-Module -ListAvailable -Name 'Az.Network' | Select-Object -First 1)
        if (-not $hasNetwork) {
            Set-ItResult -Skipped -Because 'Az.Network module is not installed in this environment.'
            return
        }

        $tmpScript = [System.IO.Path]::GetTempFileName() + '.ps1'
        $childCode = @'
$ErrorActionPreference = 'Stop'
Import-Module Az.Network -ErrorAction Stop
$subId = '11111111-1111-1111-1111-111111111111'
$vnet = [Microsoft.Azure.Commands.Network.Models.PSVirtualNetwork]::new()
$vnet.Id = "/subscriptions/$subId/resourceGroups/rg-hub/providers/Microsoft.Network/virtualNetworks/vnet-hub"
$subFw = [Microsoft.Azure.Commands.Network.Models.PSSubnet]::new()
$subFw.Name = 'AzureFirewallSubnet'
$subFw.Id = "$($vnet.Id)/subnets/AzureFirewallSubnet"
$vnet.Subnets = [System.Collections.Generic.List[Microsoft.Azure.Commands.Network.Models.PSSubnet]]::new()
$vnet.Subnets.Add($subFw)

$pip1 = [Microsoft.Azure.Commands.Network.Models.PSPublicIpAddress]::new()
$pip1.Name = 'pip-client-1'
$pip1.Id = "/subscriptions/$subId/resourceGroups/rg-hub/providers/Microsoft.Network/publicIPAddresses/pip-client-1"
$pip2 = [Microsoft.Azure.Commands.Network.Models.PSPublicIpAddress]::new()
$pip2.Name = 'pip-client-2'
$pip2.Id = "/subscriptions/$subId/resourceGroups/rg-hub/providers/Microsoft.Network/publicIPAddresses/pip-client-2"
$pipArr = [Microsoft.Azure.Commands.Network.Models.PSPublicIpAddress[]]@($pip1, $pip2)

$fw1 = [Microsoft.Azure.Commands.Network.Models.PSAzureFirewall]::new()
$fw1.Allocate($vnet, $pipArr, $null)
if ($fw1.IpConfigurations.Count -ne 2) { throw "Expected 2 IpConfigurations with null mgmt PIP, got $($fw1.IpConfigurations.Count)" }
if ($null -ne $fw1.ManagementIpConfiguration) { throw 'Expected null ManagementIpConfiguration when mgmt PIP is null' }

$subMgmt = [Microsoft.Azure.Commands.Network.Models.PSSubnet]::new()
$subMgmt.Name = 'AzureFirewallManagementSubnet'
$subMgmt.Id = "$($vnet.Id)/subnets/AzureFirewallManagementSubnet"
$vnet.Subnets.Add($subMgmt)
$mgmtPip = [Microsoft.Azure.Commands.Network.Models.PSPublicIpAddress]::new()
$mgmtPip.Name = 'pip-mgmt'
$mgmtPip.Id = "/subscriptions/$subId/resourceGroups/rg-hub/providers/Microsoft.Network/publicIPAddresses/pip-mgmt"

$fw2 = [Microsoft.Azure.Commands.Network.Models.PSAzureFirewall]::new()
$fw2.Allocate($vnet, $pipArr, $mgmtPip)
if ($fw2.IpConfigurations.Count -ne 2) { throw "Expected 2 IpConfigurations with mgmt PIP, got $($fw2.IpConfigurations.Count)" }
if ($null -eq $fw2.ManagementIpConfiguration -or $fw2.ManagementIpConfiguration.PublicIpAddress.Id -ne $mgmtPip.Id) {
    throw 'Expected ManagementIpConfiguration to reference pip-mgmt'
}
Write-Output 'AZFW_REAL_SDK_OK'
'@
        try {
            [System.IO.File]::WriteAllText($tmpScript, $childCode, [System.Text.UTF8Encoding]::new($false))
            $rawOut = & pwsh -NoProfile -NonInteractive -File $tmpScript 2>&1
            $childExit = $LASTEXITCODE
            $outText = ($rawOut | ForEach-Object { [string]$_ }) -join "`n"
            $childExit | Should -Be 0 -Because "real Az.Network PSAzureFirewall.Allocate check failed: $outText"
            $outText | Should -Match 'AZFW_REAL_SDK_OK'
        }
        finally {
            Remove-Item -LiteralPath $tmpScript -Force -ErrorAction SilentlyContinue
        }
    }

    It 'binds all non-splatted calls from MissionLzDeploy.psm1 and Invoke-MissionLzDeploy.ps1 to exported FederalAvdDeploy/MissionLzDeploy functions with valid and mandatory parameters' {
        $exportedMap = @{}
        foreach ($modName in @('FederalAvdDeploy', 'MissionLzDeploy')) {
            $mod = Get-Module -Name $modName -ErrorAction Stop
            foreach ($kv in $mod.ExportedFunctions.GetEnumerator()) {
                $exportedMap[$kv.Key] = $kv.Value
            }
        }
        $commonNames = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
        foreach ($cn in [System.Management.Automation.Cmdlet]::CommonParameters) { [void]$commonNames.Add($cn) }
        foreach ($cn in [System.Management.Automation.Cmdlet]::OptionalCommonParameters) { [void]$commonNames.Add($cn) }

        $violations = [System.Collections.Generic.List[string]]::new()
        foreach ($filePath in @($script:ModulePath, $script:EntryScriptPath)) {
            $tokens = $null; $errs = $null
            $ast = [System.Management.Automation.Language.Parser]::ParseFile($filePath, [ref]$tokens, [ref]$errs)
            @($errs).Count | Should -Be 0
            $leaf = Split-Path -Leaf $filePath
            $cmds = $ast.FindAll({
                param($n)
                $n -is [System.Management.Automation.Language.CommandAst]
            }, $true)

            foreach ($cmd in $cmds) {
                $cmdName = $cmd.GetCommandName()
                if ([string]::IsNullOrWhiteSpace($cmdName) -or -not $exportedMap.ContainsKey($cmdName)) { continue }
                $hasSplat = (@($cmd.CommandElements | Where-Object { $_ -is [System.Management.Automation.Language.VariableExpressionAst] -and $_.Splatted }).Count -gt 0)
                if ($hasSplat) { continue }

                $fnInfo = $exportedMap[$cmdName]
                $aliasToReal = @{}
                foreach ($pkv in $fnInfo.Parameters.GetEnumerator()) {
                    $aliasToReal[$pkv.Key] = $pkv.Key
                    foreach ($al in $pkv.Value.Aliases) {
                        $aliasToReal[$al] = $pkv.Key
                    }
                }

                $passedAll = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
                $passedNonCommon = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
                $hasPositional = $false
                $elems = @($cmd.CommandElements)
                for ($i = 1; $i -lt $elems.Count; $i++) {
                    $el = $elems[$i]
                    if ($el -is [System.Management.Automation.Language.CommandParameterAst]) {
                        $pName = $el.ParameterName
                        if (-not $aliasToReal.ContainsKey($pName)) {
                            $violations.Add("${leaf}:$($cmd.Extent.StartLineNumber) $cmdName unknown parameter -$pName")
                            continue
                        }
                        $realName = $aliasToReal[$pName]
                        [void]$passedAll.Add($realName)
                        if (-not $commonNames.Contains($realName)) {
                            [void]$passedNonCommon.Add($realName)
                        }
                        $paramMeta = $fnInfo.Parameters[$realName]
                        $isSwitch = ($null -ne $paramMeta -and $paramMeta.ParameterType -eq [switch])
                        if (-not $isSwitch -and $null -eq $el.Argument -and ($i + 1) -lt $elems.Count -and -not ($elems[$i + 1] -is [System.Management.Automation.Language.CommandParameterAst])) {
                            $i++
                        }
                    }
                    else {
                        $hasPositional = $true
                    }
                }

                if (-not $hasPositional -and $fnInfo.ParameterSets.Count -gt 0) {
                    $matchedSet = $false
                    foreach ($ps in $fnInfo.ParameterSets) {
                        $setParamNames = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
                        $missingMandatory = $false
                        foreach ($p in $ps.Parameters) {
                            [void]$setParamNames.Add($p.Name)
                            if ($p.IsMandatory -and -not $passedNonCommon.Contains($p.Name)) {
                                $missingMandatory = $true
                            }
                        }
                        if ($missingMandatory) { continue }
                        $unknownInSet = $false
                        foreach ($pn in $passedNonCommon) {
                            if (-not $setParamNames.Contains($pn)) {
                                $unknownInSet = $true
                                break
                            }
                        }
                        if (-not $unknownInSet) {
                            $matchedSet = $true
                            break
                        }
                    }
                    if (-not $matchedSet) {
                        $violations.Add("${leaf}:$($cmd.Extent.StartLineNumber) $cmdName failed parameter-set/mandatory check (passed: $($passedNonCommon -join ', '))")
                    }
                }
            }
        }
        $violations | Should -BeNullOrEmpty -Because ($violations -join '; ')
    }
}
