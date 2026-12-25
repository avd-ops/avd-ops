#Requires -Version 7.2
# Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.

BeforeAll {
    Set-StrictMode -Version Latest
    $ErrorActionPreference = 'Stop'

    $script:RepoRoot            = Split-Path -Parent $PSScriptRoot
    $script:MulticloudCollector = Join-Path $script:RepoRoot 'scripts/collectors/Export-MulticloudSourceInventory.ps1'
    $script:RdsCollector        = Join-Path $script:RepoRoot 'scripts/collectors/Export-RdsSourceInventory.ps1'
    $script:VdiCollector        = Join-Path $script:RepoRoot 'scripts/collectors/Export-VdiSourceInventory.ps1'
    $script:FactoryCli          = Join-Path $script:RepoRoot 'Invoke-AvdMigrationFactory.ps1'
    $script:InventorySchema     = Join-Path $script:RepoRoot 'contracts/pinned/avd-assess/contracts/schemas/source-inventory.schema.json'
}

Describe 'avd-migration-factory PowerShell Collectors and Entry Points' {
    Context 'Personal-project disclaimer and read-only safety' {
        It 'carries the personal-project disclaimer on all PowerShell entry points and collectors' {
            foreach ($path in @($script:MulticloudCollector, $script:RdsCollector, $script:VdiCollector, $script:FactoryCli)) {
                $head = (Get-Content -LiteralPath $path -TotalCount 5) -join "`n"
                $head | Should -Match "Personal project, not for production, as is, not affiliated with the author's employer"
            }
        }

        It 'never invokes write/mutate Azure cmdlets in any collector script' {
            foreach ($path in @($script:MulticloudCollector, $script:RdsCollector, $script:VdiCollector)) {
                $content = Get-Content -LiteralPath $path -Raw
                $content | Should -Not -Match '\b(Remove-Az|Set-Az|New-Az|Update-Az|Stop-Az|Restart-Az)'
            }
        }
    }

    Context 'Export-MulticloudSourceInventory.ps1, Export-RdsSourceInventory.ps1 and Export-VdiSourceInventory.ps1 (avd-source-inventory/v1)' {
        It 'exports a schema-valid multicloud avd-source-inventory/v1 document' {
            $outFile = Join-Path $TestDrive 'mc/source-inventory.json'
            $outputLines = & $script:MulticloudCollector -OutputPath $outFile -EstateId 'est-11223344' -SyntheticMode 6>&1
            Test-Path -LiteralPath $outFile | Should -BeTrue

            $jsonRaw = Get-Content -LiteralPath $outFile -Raw
            $jsonRaw | Test-Json -SchemaFile $script:InventorySchema | Should -BeTrue
            $joinedOut = ($outputLines | ForEach-Object { "$_" }) -join "`n"
            $joinedOut | Should -Match '<<<AVDMF-STATE .*collect-multicloud.* AVDMF-STATE>>>'
        }

        It 'exports a schema-valid RDS avd-source-inventory/v1 document' {
            $outFile = Join-Path $TestDrive 'rds/source-inventory.json'
            $outputLines = & $script:RdsCollector -OutputPath $outFile -EstateId 'est-aabbccdd' -SyntheticMode 6>&1
            Test-Path -LiteralPath $outFile | Should -BeTrue

            $jsonRaw = Get-Content -LiteralPath $outFile -Raw
            $jsonRaw | Test-Json -SchemaFile $script:InventorySchema | Should -BeTrue
            $joinedOut = ($outputLines | ForEach-Object { "$_" }) -join "`n"
            $joinedOut | Should -Match '<<<AVDMF-STATE .*collect-rds.* AVDMF-STATE>>>'
        }

        It 'exports a schema-valid third-party VDI avd-source-inventory/v1 document' {
            $outFile = Join-Path $TestDrive 'vdi/source-inventory.json'
            $outputLines = & $script:VdiCollector -OutputPath $outFile -EstateId 'est-eeff0011' -SyntheticMode 6>&1
            Test-Path -LiteralPath $outFile | Should -BeTrue

            $jsonRaw = Get-Content -LiteralPath $outFile -Raw
            $jsonRaw | Test-Json -SchemaFile $script:InventorySchema | Should -BeTrue
            $joinedOut = ($outputLines | ForEach-Object { "$_" }) -join "`n"
            $joinedOut | Should -Match '<<<AVDMF-STATE .*collect-vdi.* AVDMF-STATE>>>'
        }
    }

    Context 'Invoke-AvdMigrationFactory.ps1' {
        It 'runs -Stage CheckPins and honors -WhatIf on -Stage All' {
            $checkOut = & $script:FactoryCli -Stage CheckPins
            ($checkOut -join "`n") | Should -Match 'RESULT PASS all pinned dependencies match SHA-256 hashes'

            $whatIfOut = & $script:FactoryCli -Stage All -EngagementPath (Join-Path $TestDrive 'eng') -WhatIf
            ($whatIfOut -join "`n") | Should -Match 'whatif-skipped'
        }
    }
}
