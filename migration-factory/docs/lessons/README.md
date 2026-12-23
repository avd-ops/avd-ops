# Lessons learned (and staging for `avd-second-brain`)

Each lesson records something a build, test, or CI run taught, why it happened, what fixed it, **the guard that now catches it**, and **where it belongs upstream** (`avd-second-brain` or a sibling foundation repo) once `avd-migration-factory` is ready to share or open.

While this repository is private, all lessons discovered here are kept in this folder. On 2026-11-11 (Option A graduation), generalized public-safe versions of lessons `0001..0005` were also graduated to `avd-second-brain/docs/knowledge/assessment/README.md` (`### Measured usage, scale sharding, and wave verification (C27 to C30)`).

| # | Lesson | Area | PR | Guard | Upstream staging target |
|---|---|---|---|---|---|
| 0001 | [`json.dumps()` doubles backslashes in UNC paths, so redaction regexes must match both raw and escaped forms](0001-json-escaped-unc-paths-in-redaction-guard.md) | Redaction guard | #5 | `test_redaction_guard_catches_leaks_and_banned_words` | `avd-second-brain` (`Test-KbLeaks.ps1`) & `avd-current-state` (`Facts.Tests.ps1`) |
| 0002 | [Pinned contract SHA-256 verification fails across Windows and Linux unless normalized to LF](0002-lf-normalized-sha256-for-pinned-contracts.md) | Contract pins / CI | #5 | `check-pins` in CI + `.gitattributes` | `avd-second-brain` / `avd-assess` bundle verifiers |
| 0003 | [`avd-landing-zone`'s `target-state-capabilities.json` lags `bicep/main.bicep` on multi-pool, Personal, RemoteApp, and HubPeered support](0003-landing-zone-c14-capabilities-drift.md) | C14 / Landing zone | #4, #5 | Incubated `target-state-v1.1.schema.json` | `avd-landing-zone` (`contracts/target-state-capabilities.json` & `ConvertFrom-AvdTargetState.ps1`) |
| 0004 | [Stage `avd-assess` sharding standards, migration-readiness rules, and C15 fact additions locally while private](0004-stage-assess-standards-and-facts-locally-while-private.md) | Standards / `avd-assess` | #7, #8 | `test_staged_assess_standards_carry_claims_and_standing` | `avd-assess` (`baselines.yaml`, `contracts/fact-register.json`, `methods/`, `gaps/`) |
| 0005 | [Keep profile transition path IDs aligned across staged `migration-readiness.yaml` and `wave-plan.schema.json`, and refresh `manifestSha256` after dynamic `VERIFY` recalibration](0005-wave-profile-path-enum-alignment-and-verify-recalibration.md) | Wave solver / Verify loop | #10 | `test_profile_migration_path_selection_all_three_paths` & `test_verify_dynamic_recalibration_when_utilization_drifts_over_15_percent` | `avd-assess` (`methods/remediation.md`, `wave-plan.schema.json`) & `avd-second-brain` (`docs/contracts.md`) |
| 0006 | [Keep PowerShell wrapper subcommands and flags tested against `avdmf.cli` without `-WhatIf`](0006-ps1-cli-subcommand-and-flag-parity.md) | CLI / PowerShell entry point | #13 | `test_powershell_ast_syntax_and_whatif_dry_run` (`-Stage All`) | `avd-second-brain` (`docs/knowledge/lessons/`) |
| 0007 | [Gate PowerShell collectors and modules with `PSScriptAnalyzer`, `Pester` 5, and `StrictMode` array guards](0007-powershell-strictmode-and-scriptanalyzer-guards.md) | CI / PowerShell collectors and modules | #14 | `Invoke-ScriptAnalyzer -EnableExit` & `tests/Collectors.Tests.ps1` in `.github/workflows/check.yml` | `avd-second-brain` (`docs/knowledge/lessons/`) |
| 0008 | [Redaction guards catch literal Azure ARM resource-ID templates, and PowerShell 7 `ConvertFrom-Json` breaks ISO-8601 schema validation unless formatted back to strings](0008-multicloud-target-placement-and-avd-migrate-handoff.md) | Redaction guard / Renderers / PowerShell C14 bridge | #16 | `test_renderers_emit_hci_bicepparam_and_win365_intune_json_and_pass_redaction` | `avd-ops/brain/` (`docs/knowledge/lessons/`) |

## Template

Copy [`TEMPLATE.md`](TEMPLATE.md), number it next, and add a row above.
