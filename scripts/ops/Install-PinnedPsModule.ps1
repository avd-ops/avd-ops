# Personal project, not for production, provided as is; not affiliated with the author's employer or Microsoft.

<#
.SYNOPSIS
Downloads or reads a PowerShell Gallery .nupkg package, verifies its SHA-256 digest, and installs it for CurrentUser.

.DESCRIPTION
Replaces unpinned Install-Module calls and -SkipPublisherCheck in CI workflows with deterministic
SHA-256 archive verification before extraction (ADR 0046).

Uses PowerShell's built-in System.IO.Compression.FileSystem assembly with zero external module dependencies.
Rejects SHA-256 mismatches and zip-slip entry paths before writing to the target module directory.

.PARAMETER Name
Exact PowerShell Gallery module name (letters, digits, dot, underscore, or hyphen).

.PARAMETER RequiredVersion
Exact module version string to download and install (for example, 5.7.1 or 1.24.0).

.PARAMETER ExpectedSha256
Expected 64-character hexadecimal SHA-256 digest of the .nupkg archive.

.PARAMETER TargetDirectory
Optional root Modules directory. Defaults to the CurrentUser PowerShell 7 Modules path for the current OS.

.PARAMETER PackageFile
Optional local .nupkg archive path for offline verification and testing. When omitted, downloads from PowerShell Gallery.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidatePattern('^(?![.]+$)[A-Za-z0-9._-]+$')]
    [string]$Name,

    [Parameter(Mandatory)]
    [ValidatePattern('^[0-9]+(\.[0-9]+){1,3}$')]
    [string]$RequiredVersion,

    [Parameter(Mandatory)]
    [ValidatePattern('^[0-9a-fA-F]{64}$')]
    [string]$ExpectedSha256,

    [Parameter()]
    [string]$TargetDirectory = '',

    [Parameter()]
    [string]$PackageFile = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

if ([string]::IsNullOrWhiteSpace($TargetDirectory)) {
    if ($IsWindows -or $env:OS -eq 'Windows_NT') {
        $TargetDirectory = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'PowerShell\Modules'
    } else {
        $TargetDirectory = Join-Path $HOME '.local/share/powershell/Modules'
    }
}

$expectedLower = $ExpectedSha256.ToLowerInvariant()
$tempRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("avd-ops-psmod-" + [Guid]::NewGuid().ToString('N'))
$extractDir = Join-Path $tempRoot 'extract'
$downloadedPath = Join-Path $tempRoot "$Name.$RequiredVersion.nupkg"

try {
    [void](New-Item -ItemType Directory -Path $extractDir -Force)

    if (-not [string]::IsNullOrWhiteSpace($PackageFile)) {
        if (-not (Test-Path -LiteralPath $PackageFile -PathType Leaf)) {
            throw "PackageFile not found: $PackageFile"
        }
        $nupkgPath = (Resolve-Path -LiteralPath $PackageFile).Path
    } else {
        $url = "https://www.powershellgallery.com/api/v2/package/$Name/$RequiredVersion"
        $prevProgress = $ProgressPreference
        $ProgressPreference = 'SilentlyContinue'
        try {
            $downloaded = $false
            $lastErr = $null
            for ($attempt = 1; $attempt -le 3; $attempt++) {
                try {
                    Invoke-WebRequest -Uri $url -OutFile $downloadedPath -UseBasicParsing -TimeoutSec 60
                    $downloaded = $true
                    break
                } catch {
                    $lastErr = $_
                    if ($attempt -lt 3) {
                        Start-Sleep -Seconds (2 * $attempt)
                    }
                }
            }
            if (-not $downloaded) {
                throw "Failed to download $url after 3 attempts: $lastErr"
            }
        } finally {
            $ProgressPreference = $prevProgress
        }
        $nupkgPath = $downloadedPath
    }

    $actualLower = (Get-FileHash -LiteralPath $nupkgPath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actualLower -ne $expectedLower) {
        throw "SHA-256 mismatch for $Name $RequiredVersion`: expected $expectedLower, got $actualLower"
    }

    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $extractRootFull = [System.IO.Path]::GetFullPath($extractDir)
    if (-not $extractRootFull.EndsWith([System.IO.Path]::DirectorySeparatorChar)) {
        $extractRootFull += [System.IO.Path]::DirectorySeparatorChar
    }

    $archive = [System.IO.Compression.ZipFile]::OpenRead($nupkgPath)
    try {
        foreach ($entry in $archive.Entries) {
            if ([string]::IsNullOrEmpty($entry.Name)) {
                continue
            }

            $normalized = $entry.FullName -replace '\\', '/'
            if (
                $normalized -eq '[Content_Types].xml' -or
                $normalized.StartsWith('_rels/', [System.StringComparison]::OrdinalIgnoreCase) -or
                $normalized.StartsWith('package/', [System.StringComparison]::OrdinalIgnoreCase) -or
                ($normalized -notlike '*/*' -and $normalized.EndsWith('.nuspec', [System.StringComparison]::OrdinalIgnoreCase))
            ) {
                continue
            }

            $decodedSegments = foreach ($seg in ($normalized -split '/')) {
                if ($seg -eq '') { continue }
                [Uri]::UnescapeDataString($seg)
            }
            if (@($decodedSegments).Count -eq 0) {
                continue
            }
            foreach ($seg in $decodedSegments) {
                if ($seg -eq '..' -or $seg -eq '.' -or $seg.Contains('/') -or $seg.Contains('\')) {
                    throw "Unsafe archive entry path in $Name $RequiredVersion`: $($entry.FullName)"
                }
            }

            $destPath = $extractDir
            foreach ($seg in $decodedSegments) {
                $destPath = Join-Path $destPath $seg
            }
            $destFull = [System.IO.Path]::GetFullPath($destPath)
            if (-not $destFull.StartsWith($extractRootFull, [System.StringComparison]::Ordinal)) {
                throw "Zip-slip path detected in $Name $RequiredVersion`: $($entry.FullName)"
            }

            $parentDir = Split-Path -Path $destFull -Parent
            if (-not (Test-Path -LiteralPath $parentDir)) {
                [void](New-Item -ItemType Directory -Path $parentDir -Force)
            }

            [System.IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $destFull, $true)
        }
    } finally {
        $archive.Dispose()
    }

    $targetRootFull = [System.IO.Path]::GetFullPath($TargetDirectory)
    if (-not $targetRootFull.EndsWith([System.IO.Path]::DirectorySeparatorChar)) {
        $targetRootFull += [System.IO.Path]::DirectorySeparatorChar
    }
    $moduleBase = Join-Path $TargetDirectory $Name
    $installDir = Join-Path $moduleBase $RequiredVersion
    $installDirFull = [System.IO.Path]::GetFullPath($installDir)
    if (-not $installDirFull.StartsWith($targetRootFull, [System.StringComparison]::Ordinal)) {
        throw "Resolved install path escapes TargetDirectory: $installDirFull"
    }
    if (-not (Test-Path -LiteralPath $moduleBase)) {
        [void](New-Item -ItemType Directory -Path $moduleBase -Force)
    }
    if (Test-Path -LiteralPath $installDir) {
        Remove-Item -LiteralPath $installDir -Recurse -Force
    }
    Move-Item -LiteralPath $extractDir -Destination $installDir

    Write-Host "Installed $Name $RequiredVersion (SHA-256 verified) to $installDir"
} finally {
    if (Test-Path -LiteralPath $tempRoot) {
        Remove-Item -LiteralPath $tempRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}
