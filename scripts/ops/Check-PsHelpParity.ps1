# Personal project, not for production, provided as is; not affiliated with the author's employer, Liquidware, ServiceNow or Microsoft.

<#
.SYNOPSIS
Checks PowerShell entry-point scripts for AST validity, comment-based help header separation, and Get-Help parameter parity.

.DESCRIPTION
Centralized hygiene checker for active avd-ops repositories (ADR 0046).
Uses PowerShell's built-in AST parser and Get-Help -Full with zero external module dependencies.

When -EntryPoints is omitted, auto-discovers top-level *.ps1 files in -Root (excluding *.Tests.ps1).
If no entry-point scripts are discovered, exits 0 cleanly.

.PARAMETER Root
Repository root directory used for script discovery and relative path resolution. Defaults to the current directory.

.PARAMETER EntryPoints
Optional list (or comma-/newline-delimited string) of relative script paths or wildcard patterns to check.
When omitted, top-level *.ps1 files in -Root (excluding *.Tests.ps1) are auto-discovered.

.PARAMETER Exclude
Optional list (or comma-/newline-delimited string) of script filenames or relative paths to skip.
#>
[CmdletBinding()]
param(
    [Parameter()]
    [string]$Root = '.',

    [Parameter()]
    [string[]]$EntryPoints = @(),

    [Parameter()]
    [string[]]$Exclude = @()
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Expand-ListArgument {
    param([string[]]$Values)
    $result = [System.Collections.Generic.List[string]]::new()
    foreach ($val in @($Values)) {
        if ([string]::IsNullOrWhiteSpace($val)) { continue }
        foreach ($part in ($val -split '[,\r\n]+')) {
            $trimmed = $part.Trim()
            if (-not [string]::IsNullOrWhiteSpace($trimmed)) {
                $result.Add($trimmed)
            }
        }
    }
    return @($result)
}

function Get-RelativePosixPath {
    param(
        [string]$BasePath,
        [string]$TargetPath
    )
    $baseFull = [System.IO.Path]::GetFullPath($BasePath).TrimEnd('\', '/')
    $targetFull = [System.IO.Path]::GetFullPath($TargetPath)
    if ($targetFull.StartsWith($baseFull, [System.StringComparison]::OrdinalIgnoreCase)) {
        return $targetFull.Substring($baseFull.Length).TrimStart('\', '/').Replace('\', '/')
    }
    return $targetFull.Replace('\', '/')
}

$resolvedRoot = (Resolve-Path -LiteralPath $Root).Path
$entryPatterns = @(Expand-ListArgument -Values $EntryPoints)
$excludeItems = @(
    Expand-ListArgument -Values $Exclude | ForEach-Object {
        $_.Replace('\', '/').TrimStart('./')
    }
)

$findings = [System.Collections.Generic.List[string]]::new()
$targets = [System.Collections.Generic.List[string]]::new()
$seen = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)

function Test-IsExcluded {
    param([string]$RelPath, [string]$LeafName)
    if ($LeafName -like '*.Tests.ps1') { return $true }
    foreach ($ex in $excludeItems) {
        if ($RelPath -eq $ex -or $LeafName -eq $ex) { return $true }
    }
    return $false
}

if ($entryPatterns.Count -eq 0) {
    $discovered = @(
        Get-ChildItem -LiteralPath $resolvedRoot -Filter '*.ps1' -File -ErrorAction SilentlyContinue |
            Sort-Object Name
    )
    foreach ($file in $discovered) {
        $rel = Get-RelativePosixPath -BasePath $resolvedRoot -TargetPath $file.FullName
        if (Test-IsExcluded -RelPath $rel -LeafName $file.Name) { continue }
        if ($seen.Add($file.FullName)) {
            $targets.Add($file.FullName)
        }
    }
    if ($targets.Count -eq 0) {
        Write-Output 'RESULT PASS 0 PowerShell entry-point scripts found (skipped)'
        exit 0
    }
}
else {
    foreach ($pattern in $entryPatterns) {
        $normalizedPattern = $pattern.Replace('\', '/').TrimStart('./')
        $joined = Join-Path $resolvedRoot $normalizedPattern
        $matches = @()
        if ([System.Management.Automation.WildcardPattern]::ContainsWildcardCharacters($normalizedPattern)) {
            $matches = @(Get-ChildItem -Path $joined -File -ErrorAction SilentlyContinue | Sort-Object FullName)
        }
        elseif (Test-Path -LiteralPath $joined -PathType Leaf) {
            $matches = @(Get-Item -LiteralPath $joined)
        }

        if ($matches.Count -eq 0) {
            $findings.Add("ps-entry-points pattern matched zero files: $normalizedPattern")
            continue
        }

        foreach ($file in $matches) {
            $rel = Get-RelativePosixPath -BasePath $resolvedRoot -TargetPath $file.FullName
            if (Test-IsExcluded -RelPath $rel -LeafName $file.Name) { continue }
            if ($seen.Add($file.FullName)) {
                $targets.Add($file.FullName)
            }
        }
    }
}

foreach ($scriptPath in $targets) {
    $rel = Get-RelativePosixPath -BasePath $resolvedRoot -TargetPath $scriptPath
    $leaf = Split-Path -Leaf $scriptPath

    $tokens = $null
    $errors = $null
    $ast = [System.Management.Automation.Language.Parser]::ParseFile($scriptPath, [ref]$tokens, [ref]$errors)
    if (@($errors).Count -gt 0) {
        foreach ($err in $errors) {
            $findings.Add("${rel}:$($err.Extent.StartLineNumber): parse error: $($err.Message)")
        }
        continue
    }

    $headerEnd = if ($ast.ParamBlock) { $ast.ParamBlock.Extent.StartOffset } else { $ast.Extent.Text.Length }
    $headerText = $ast.Extent.Text.Substring(0, $headerEnd)

    if ($headerText -match '(?m)^[ \t]*#[^\r\n]*\r?\n[ \t]*<#') {
        $findings.Add("${rel}: missing blank line between leading '#' comment and '<#' comment-based help block")
    }

    $declared = @()
    if ($ast.ParamBlock -and $ast.ParamBlock.Parameters) {
        $declared = @(
            $ast.ParamBlock.Parameters | ForEach-Object { $_.Name.VariablePath.UserPath }
        )
    }

    $help = Get-Help -Name $scriptPath -Full
    $synopsis = if ($help.PSObject.Properties['Synopsis'] -and $null -ne $help.Synopsis) {
        "$($help.Synopsis)".Trim()
    } else {
        ''
    }

    $escapedPath = [regex]::Escape($scriptPath)
    $escapedLeaf = [regex]::Escape($leaf)
    $isSyntaxFallback = (
        $synopsis -match "^$escapedPath(\s|$)" -or
        $synopsis -match "^$escapedLeaf(\s|$)" -or
        $synopsis -match '^\S+\.ps1\s+\['
    )

    if ([string]::IsNullOrWhiteSpace($synopsis) -or $isSyntaxFallback) {
        $findings.Add("${rel}: missing or unparsed .SYNOPSIS (ensure a blank line precedes '<#')")
    }

    $helpParams = @()
    if ($help.PSObject.Properties['parameters'] -and $help.parameters -and $help.parameters.PSObject.Properties['parameter']) {
        $helpParams = @($help.parameters.parameter)
    }

    $helpByName = @{}
    foreach ($hp in $helpParams) {
        $helpByName["$($hp.name)"] = $hp
    }

    $rawDocParams = @(
        [regex]::Matches($headerText, '(?im)^\s*\.PARAMETER\s+([A-Za-z0-9_]+)') |
            ForEach-Object { $_.Groups[1].Value }
    )
    $docParamSet = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
    foreach ($dp in $rawDocParams) { [void]$docParamSet.Add($dp) }

    foreach ($name in $declared) {
        if (-not $docParamSet.Contains($name) -or -not $helpByName.ContainsKey($name)) {
            $findings.Add("${rel}: missing .PARAMETER entry for '$name'")
            continue
        }
        $descProp = $helpByName[$name].PSObject.Properties['description']
        $descText = if ($descProp -and $descProp.Value) {
            (@($descProp.Value) | ForEach-Object { $_.Text }) -join ' '
        } else {
            ''
        }
        if ([string]::IsNullOrWhiteSpace($descText)) {
            $findings.Add("${rel}: empty .PARAMETER description for '$name'")
        }
    }

    $declaredSet = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
    foreach ($d in $declared) { [void]$declaredSet.Add($d) }
    foreach ($docParam in $rawDocParams) {
        if (-not $declaredSet.Contains($docParam)) {
            $findings.Add("${rel}: orphaned .PARAMETER entry '$docParam' (not declared in param block)")
        }
    }
}

if ($findings.Count -gt 0) {
    foreach ($f in $findings) {
        Write-Output "::error::$f"
    }
    Write-Output "RESULT FAIL $($findings.Count) PowerShell help parity finding(s) across $($targets.Count) script(s)"
    exit 1
}

Write-Output "RESULT PASS $($targets.Count) PowerShell entry-point script(s) verified"
exit 0
