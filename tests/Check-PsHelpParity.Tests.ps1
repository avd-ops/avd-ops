#requires -Modules @{ ModuleName = 'Pester'; ModuleVersion = '5.0.0' }
# Personal project, not for production, provided as is; not affiliated with the author's employer, Liquidware, ServiceNow or Microsoft.

BeforeAll {
    $script:checker = Join-Path $PSScriptRoot '..' 'scripts' 'ops' 'Check-PsHelpParity.ps1'
}

Describe 'Check-PsHelpParity.ps1' {
    It 'passes self-check on Check-PsHelpParity.ps1' {
        $out = & pwsh -NoProfile -File $script:checker -Root (Split-Path $PSScriptRoot -Parent) -EntryPoints 'scripts/ops/Check-PsHelpParity.ps1'
        $LASTEXITCODE | Should -Be 0 -Because ($out -join [Environment]::NewLine)
        ($out -join "`n") | Should -Match 'RESULT PASS 1 PowerShell entry-point script'
    }

    It 'exits 0 cleanly when zero top-level scripts exist' {
        $emptyDir = Join-Path $TestDrive 'empty'
        New-Item -ItemType Directory -Path $emptyDir | Out-Null
        $out = & pwsh -NoProfile -File $script:checker -Root $emptyDir
        $LASTEXITCODE | Should -Be 0 -Because ($out -join [Environment]::NewLine)
        ($out -join "`n") | Should -Match '0 PowerShell entry-point scripts found'
    }

    It 'passes on a valid entry-point script with blank line before comment-based help' {
        $dir = Join-Path $TestDrive 'valid'
        New-Item -ItemType Directory -Path $dir | Out-Null
        @'
# Notice line.

<#
.SYNOPSIS
Valid test script.

.PARAMETER Name
Target name.
#>
param(
    [string]$Name = 'demo'
)
Write-Output $Name
'@ | Set-Content -Path (Join-Path $dir 'Good.ps1') -Encoding UTF8

        $out = & pwsh -NoProfile -File $script:checker -Root $dir
        $LASTEXITCODE | Should -Be 0 -Because ($out -join [Environment]::NewLine)
    }

    It 'fails on missing blank line between leading comment and comment-based help' {
        $dir = Join-Path $TestDrive 'noblank'
        New-Item -ItemType Directory -Path $dir | Out-Null
        @'
# Notice line directly above help block.
<#
.SYNOPSIS
Unparsed help block.

.PARAMETER Name
Target name.
#>
param(
    [string]$Name = 'demo'
)
Write-Output $Name
'@ | Set-Content -Path (Join-Path $dir 'NoBlank.ps1') -Encoding UTF8

        $out = & pwsh -NoProfile -File $script:checker -Root $dir
        $LASTEXITCODE | Should -Be 1
        ($out -join "`n") | Should -Match 'missing blank line'
    }

    It 'fails on undocumented parameter and orphaned .PARAMETER entry' {
        $dir = Join-Path $TestDrive 'mismatch'
        New-Item -ItemType Directory -Path $dir | Out-Null
        @'
# Notice line.

<#
.SYNOPSIS
Mismatched parameter help.

.PARAMETER Ghost
Does not exist in param block.
#>
param(
    [string]$Real = 'demo'
)
Write-Output $Real
'@ | Set-Content -Path (Join-Path $dir 'Mismatch.ps1') -Encoding UTF8

        $out = & pwsh -NoProfile -File $script:checker -Root $dir
        $LASTEXITCODE | Should -Be 1
        $text = $out -join "`n"
        $text | Should -Match "missing \.PARAMETER entry for 'Real'"
        $text | Should -Match "orphaned \.PARAMETER entry 'Ghost'"
    }

    It 'supports explicit EntryPoints globs and fails on unmatched patterns' {
        $dir = Join-Path $TestDrive 'glob'
        $sub = Join-Path $dir 'scripts'
        New-Item -ItemType Directory -Path $sub | Out-Null
        @'
# Notice line.

<#
.SYNOPSIS
Nested helper.
#>
param()
'@ | Set-Content -Path (Join-Path $sub 'Nested.ps1') -Encoding UTF8

        $outOk = & pwsh -NoProfile -File $script:checker -Root $dir -EntryPoints 'scripts/*.ps1'
        $LASTEXITCODE | Should -Be 0 -Because ($outOk -join [Environment]::NewLine)

        $outBad = & pwsh -NoProfile -File $script:checker -Root $dir -EntryPoints 'missing/*.ps1'
        $LASTEXITCODE | Should -Be 1
        ($outBad -join "`n") | Should -Match 'matched zero files'
    }
}
