# 0007. Gate PowerShell collectors and modules with `PSScriptAnalyzer`, `Pester` 5, and `StrictMode` array guards

- **Date:** 2026-11-10
- **Area:** CI / PowerShell collectors and modules (`scripts/collectors/`, `Invoke-AvdMigrationFactory.ps1`, `tests/Collectors.Tests.ps1`)
- **Found in / fixed by:** PR #14
- **Upstream staging target:** `avd-second-brain` (`docs/knowledge/lessons/`)

## What happened
1. `tests/test_phase6.py` parsed PowerShell ASTs for syntax errors, which passed even though `Export-AvdInsightsUsage.ps1`, `Export-VdiSourceInventory.ps1`, and `Invoke-AvdMigrationFactory.ps1` had 5 `PSScriptAnalyzer` warnings (`PSUseDeclaredVarsMoreThanAssignments` on `$KqlCheckpoints`, `$KqlPerf`, and `$probe`; `PSReviewUnusedParameter` on `-SyntheticMode`; and `PSShouldProcess` on `Invoke-AvdmfCli`).
2. Running `Invoke-Pester -CI` generated `testResults.xml` in the repository root, which `git add -A` staged until `testResults.xml` was added to `.gitignore`.
3. Across sibling PowerShell modules under `Set-StrictMode -Version Latest`, assigning `$items = if ($cond) { @($oneItem) } else { @() }` unwrapped a 1-element array across the `if` statement pipeline into a scalar `PSCustomObject` without a `.Count` property, and injectable `[scriptblock]` mocks crossing `.psm1` module boundaries required `.GetNewClosure()` to access caller-scoped tracking lists.

## Why
- PowerShell's AST parser validates grammar only; static dataflow and cmdlet attribute rules (`PSShouldProcess`, `PSUseDeclaredVarsMoreThanAssignments`, `PSReviewUnusedParameter`, `PSUseBOMForUnicodeEncodedFile`) require `Invoke-ScriptAnalyzer`.
- PowerShell's `if / else` expression writes to the output stream, which unwraps single-element arrays unless the outer assignment is wrapped in `@(...)`.
- Scriptblocks passed into an imported `.psm1` module execute in the module's session state unless bound to the caller's closure via `.GetNewClosure()`.

## Fix
1. Added `PSScriptAnalyzerSettings.psd1`, `tests/Collectors.Tests.ps1`, and `testResults.xml` in `.gitignore`.
2. Fixed all `PSScriptAnalyzer` warnings in `scripts/collectors/Export-AvdInsightsUsage.ps1`, `scripts/collectors/Export-VdiSourceInventory.ps1`, and `Invoke-AvdMigrationFactory.ps1`.
3. Wired `Invoke-ScriptAnalyzer -EnableExit` and `Invoke-Pester -Path ./tests -CI` into `.github/workflows/check.yml`.

## Guard
`.github/workflows/check.yml` and `tests/Collectors.Tests.ps1` now fail CI on any `PSScriptAnalyzer` warning/error or collector schema regression.

## Rule
Every repository containing `.ps1` or `.psm1` files must run `Invoke-ScriptAnalyzer -EnableExit` and `Invoke-Pester -CI` in CI, ignore `testResults.xml`, use pure ASCII (`--`, `->`) in UTF-8 files without BOM, wrap conditional array assignments in `@(if (...) { ... })` under `Set-StrictMode -Version Latest`, and call `.GetNewClosure()` on mock scriptblocks passed across module boundaries.
