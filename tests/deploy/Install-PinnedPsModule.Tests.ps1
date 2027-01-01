# Personal project, not for production, provided as is; not affiliated with the author's employer or Microsoft.

BeforeAll {
    $script:InstallerPath = Join-Path $PSScriptRoot '../../scripts/ops/Install-PinnedPsModule.ps1'
    Add-Type -AssemblyName System.IO.Compression.FileSystem

    function New-TestNupkg {
        param(
            [Parameter(Mandatory)][string]$Path,
            [Parameter(Mandatory)][hashtable[]]$Entries
        )
        $zip = [System.IO.Compression.ZipFile]::Open($Path, [System.IO.Compression.ZipArchiveMode]::Create)
        try {
            foreach ($item in $Entries) {
                $entry = $zip.CreateEntry([string]$item.Name)
                $writer = [System.IO.StreamWriter]::new($entry.Open())
                try {
                    $writer.Write([string]$item.Content)
                } finally {
                    $writer.Dispose()
                }
            }
        } finally {
            $zip.Dispose()
        }
        return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
    }
}

Describe 'Install-PinnedPsModule.ps1' {
    BeforeEach {
        $script:TempDir = Join-Path ([System.IO.Path]::GetTempPath()) ('psmod-pester-' + [Guid]::NewGuid().ToString('N'))
        [void](New-Item -ItemType Directory -Path $script:TempDir -Force)
        $script:ModulesDir = Join-Path $script:TempDir 'modules'
    }

    AfterEach {
        if (Test-Path -LiteralPath $script:TempDir) {
            Remove-Item -LiteralPath $script:TempDir -Recurse -Force -ErrorAction SilentlyContinue
        }
    }

    It 'extracts a verified package, unescapes percent-encoded paths, and skips NuGet metadata' {
        $nupkg = Join-Path $script:TempDir 'FakeMod.1.0.0.nupkg'
        $sha = New-TestNupkg -Path $nupkg -Entries @(
            @{ Name = 'FakeMod.psd1'; Content = "@{ ModuleVersion = '1.0.0'; RootModule = 'FakeMod.psm1' }" },
            @{ Name = 'FakeMod.psm1'; Content = 'function Get-Fake { "ok" }' },
            @{ Name = 'sub%20dir/note.txt'; Content = 'space' },
            @{ Name = 'FakeMod.nuspec'; Content = '<package/>' },
            @{ Name = '[Content_Types].xml'; Content = '<Types/>' },
            @{ Name = '_rels/.rels'; Content = '<Relationships/>' },
            @{ Name = 'package/services/metadata/core-properties/x.psmdcp'; Content = '<x/>' }
        )

        & $script:InstallerPath -Name 'FakeMod' -RequiredVersion '1.0.0' -ExpectedSha256 $sha -TargetDirectory $script:ModulesDir -PackageFile $nupkg

        $installDir = Join-Path $script:ModulesDir 'FakeMod/1.0.0'
        Test-Path -LiteralPath (Join-Path $installDir 'FakeMod.psd1') | Should -BeTrue
        Test-Path -LiteralPath (Join-Path $installDir 'sub dir/note.txt') | Should -BeTrue
        foreach ($skipped in @('FakeMod.nuspec', '[Content_Types].xml', '_rels', 'package')) {
            Test-Path -LiteralPath (Join-Path $installDir $skipped) | Should -BeFalse
        }
    }

    It 'fails closed on SHA-256 mismatch' {
        $nupkg = Join-Path $script:TempDir 'FakeMod.1.0.0.nupkg'
        [void](New-TestNupkg -Path $nupkg -Entries @(@{ Name = 'FakeMod.psd1'; Content = "@{ ModuleVersion = '1.0.0' }" }))

        {
            & $script:InstallerPath -Name 'FakeMod' -RequiredVersion '1.0.0' -ExpectedSha256 ('0' * 64) -TargetDirectory $script:ModulesDir -PackageFile $nupkg
        } | Should -Throw '*SHA-256 mismatch*'
    }

    It 'rejects dot-only module names' -TestCases @(
        @{ BadName = '.' },
        @{ BadName = '..' },
        @{ BadName = '...' }
    ) {
        param([string]$BadName)
        $nupkg = Join-Path $script:TempDir 'FakeMod.1.0.0.nupkg'
        $sha = New-TestNupkg -Path $nupkg -Entries @(@{ Name = 'FakeMod.psd1'; Content = "@{ ModuleVersion = '1.0.0' }" })

        {
            & $script:InstallerPath -Name $BadName -RequiredVersion '1.0.0' -ExpectedSha256 $sha -TargetDirectory $script:ModulesDir -PackageFile $nupkg
        } | Should -Throw
    }

    It 'rejects raw and percent-encoded zip-slip archive entries' -TestCases @(
        @{ EntryName = '../evil.txt' },
        @{ EntryName = '%2e%2e/evil.txt' },
        @{ EntryName = 'sub/../../evil.txt' }
    ) {
        param([string]$EntryName)
        $nupkg = Join-Path $script:TempDir 'Slip.1.0.0.nupkg'
        $sha = New-TestNupkg -Path $nupkg -Entries @(@{ Name = $EntryName; Content = 'bad' })

        {
            & $script:InstallerPath -Name 'Slip' -RequiredVersion '1.0.0' -ExpectedSha256 $sha -TargetDirectory $script:ModulesDir -PackageFile $nupkg
        } | Should -Throw '*Unsafe archive entry*'
    }
}
