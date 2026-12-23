# 0006. Keep PowerShell wrapper subcommands and flags tested against `avdmf.cli` without `-WhatIf`

- **Date:** 2026-11-09
- **Area:** CLI / PowerShell entry point (`Invoke-AvdMigrationFactory.ps1`, `src/avdmf/cli.py`)
- **Upstream staging target:** `avd-second-brain` (`docs/knowledge/lessons/`)

## What happened
`Invoke-AvdMigrationFactory.ps1` and `README.md` invoked `avdmf.cli generate-synthetic --engagement ... --size ... --telemetry-tier ... --vault ...`, `avdmf.cli approve --engagement ... --reviewer ... --decision ...`, and `avdmf.cli verify --after ...`, whereas `src/avdmf/cli.py` only registered `synthetic --output --archetype --tier`, had no `approve` subcommand, and named the post-cutover flag `--post-usage`.

## Why tests missed it
`tests/test_phase6.py` tested `Invoke-AvdMigrationFactory.ps1 -Stage CheckPins` and AST parsing, while `-WhatIf` short-circuited `Invoke-AvdmfCli` before invoking Python.

## Fix
Updated `src/avdmf/cli.py` to accept `generate-synthetic` (`--engagement`/`--output`, `--size`/`--archetype`, `--telemetry-tier`/`--tier`, `--vault`), added the `approve` subcommand, and aliased `--after` to `--post-usage` on `verify`. Updated `README.md` upstream links to `avd-ops`.

## Guard
`tests/test_phase6.py` (`test_powershell_ast_syntax_and_whatif_dry_run`) now runs `./Invoke-AvdMigrationFactory.ps1 -Stage All` end-to-end without `-WhatIf` on a temporary directory.
