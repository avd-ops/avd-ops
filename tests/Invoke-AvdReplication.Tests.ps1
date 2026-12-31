# Personal project, not for production, provided as is; not affiliated with the author's employer or Microsoft.

BeforeAll {
    . (Join-Path $PSScriptRoot '..' 'scripts' 'ops' 'Invoke-AvdReplication.ps1')
}

Describe 'Invoke-AvdReplication (H1.4 make replicate)' {
    It 'enforces explicit -SubscriptionName, explicit -Planes (no all), and -TeardownLogs Keep' {
        { Test-AvdReplicationConfig -SubscriptionName '' -Planes @('azure') } | Should -Throw '*SubscriptionName*'
        { Test-AvdReplicationConfig -SubscriptionName 'sub-1' -Planes @('all') } | Should -Throw '*Explicit -Planes required*'
        { Test-AvdReplicationConfig -SubscriptionName 'sub-1' -Planes @() } | Should -Throw '*at least one explicit plane*'
        { Test-AvdReplicationConfig -SubscriptionName 'sub-1' -Planes @('azure') -TeardownLogs 'Delete' } | Should -Throw '*TeardownLogs Keep*'
        { Test-AvdReplicationConfig -SubscriptionName '<target-subscription>' -Planes @('azure') -PrivateRepo 'owner/avd-private' -RequireConcrete } | Should -Throw '*concrete -SubscriptionName*'

        { Test-AvdReplicationConfig -SubscriptionName 'sub-1' -Planes @('azure') -PrivateRepo 'owner/avd-repl' -RawArchiveRepo 'owner/avd-repl' } | Should -Throw '*separate forever-private repo*'

        $cfg = Test-AvdReplicationConfig -SubscriptionName 'sub-1' -Planes @('azure', 'entra') -PrivateRepo 'owner/avd-private' -RequireConcrete
        $cfg.RequiresGraph | Should -BeTrue
        $cfg.Planes | Should -Be @('azure', 'entra')
    }

    It 'builds explicit preflight checks for 2x vCPU headroom, AVD groups, Key Vault -Fix, and Graph vs -Planes azure' {
        $items = Get-AvdReplicationPreflightChecklist -SubscriptionName 'sub-1' -Location 'centralus' -Planes @('azure') -SessionHostCount 2 -SessionHostVmSize 'Standard_E4as_v5'
        ($items | Where-Object Id -eq 'preflight-quota-2x').Check | Should -Match '4 x Standard_E4as_v5'
        ($items | Where-Object Id -eq 'preflight-entra-groups').Check | Should -Match 'AVD Users.*AVD Admins'
        ($items | Where-Object Id -eq 'preflight-keyvault-recover').Check | Should -Match 'Key Vault.*-Fix'
        ($items | Where-Object Id -eq 'preflight-graph-scope').Detail | Should -Match '-Planes azure'
    }

    It 'generates public-safe-from-commit-1 replication commands keeping raw logs out of the replication repo' {
        $stages = Get-AvdReplicationPlan -SubscriptionName 'sub-clean' -Location 'centralus' -Planes @('azure') -PrivateRepo 'contoso/avd-replication'
        $allCmds = ($stages | ForEach-Object { $_.Commands }) -join "`n"

        $allCmds | Should -Match "git -C '.*avd-toolkit' checkout -q main"
        $allCmds | Should -Match "git -C '.*avd-inspect' checkout -q main"
        $allCmds | Should -Match 'Initialize-AvdPrivateRepo\.ps1.*-PublicSafe'
        $allCmds | Should -Match 'Start-AvdRunRecorder\.ps1 -Local'
        $allCmds | Should -Match '-SessionHostCount 2'
        $allCmds | Should -Match "avd_current_state_collector\.ps1 -SubscriptionNames 'sub-clean' -Planes azure"
        $allCmds | Should -Match 'avd_current_state_facts\.ps1.*-Assess'
        $allCmds | Should -Match 'avd_current_state_drift\.ps1 -ProposeBaseline'
        $allCmds | Should -Match 'Stop-AvdRunRecorder\.ps1 -Local -BeforeCleanup'
        $allCmds | Should -Match 'Remove-AvdDemo\.ps1.*-IncludeLandingZone -DiscardLastCopy -Force'
        $allCmds | Should -Match 'Stop-AvdRunRecorder\.ps1 -Local -Status torn-down'
        $allCmds | Should -Not -Match 'Stop-AvdRunRecorder\.ps1.*-CopyTo github'
        $allCmds | Should -Match 'git -C .* add runs/redacted/'
        $allCmds | Should -Match 'avd-toolkit/standards/scripts/check_evidence\.py'
        $allCmds | Should -Match 'gitleaks detect'

        # Must not depend on standing run store, GitHub Actions OIDC, or banned private repo names
        $allCmds | Should -Not -Match 'Initialize-AvdRunStore'
        $allCmds | Should -Not -Match 'azure/login'

        $overridden = Get-AvdReplicationPlan -SubscriptionName 'sub-clean' -Location 'centralus' -Planes @('azure') -PrivateRepo 'contoso/avd-replication' -RawArchiveRepo 'contoso/avd-private-raw' -LandingZoneRef 'deploy/v1.2.1-legacy-bicep'
        ($overridden[0].Commands -join "`n") | Should -Match "git -C '.*avd-toolkit-deploy' fetch --tags.*checkout -q deploy/v1\.2\.1-legacy-bicep"
        ($overridden[0].Commands -join "`n") | Should -Match "git -C '.*avd-toolkit-standards' checkout -q main"
        ($overridden[5].Commands -join "`n") | Should -Match 'avd-toolkit-standards/standards/scripts/check_evidence\.py'
        ($overridden[4].Commands -join "`n") | Should -Match "Stop-AvdRunRecorder\.ps1 -Local -Status torn-down -CopyTo github -PrivateRepo 'contoso/avd-private-raw'"

        $aligned = Get-AvdReplicationPlan -SubscriptionName 'sub-clean' -Location 'centralus' -Planes @('azure') -PrivateRepo 'contoso/avd-replication' -LandingZoneRef 'v2.0.0' -AssessRef 'v2.0.0'
        ($aligned[0].Commands -join "`n") | Should -Match "git -C '.*avd-toolkit' fetch --tags.*checkout -q v2\.0\.0"
        ($aligned[0].Commands -join "`n") | Should -Not -Match 'avd-toolkit-deploy|avd-toolkit-standards'
    }
}
