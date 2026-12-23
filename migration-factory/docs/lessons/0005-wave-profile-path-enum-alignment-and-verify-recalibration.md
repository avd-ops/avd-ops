# 0005. Keep profile transition path IDs aligned across staged `migration-readiness.yaml` and `wave-plan.schema.json`, and refresh `manifestSha256` after dynamic `VERIFY` recalibration

- **Area:** Wave solver / Profile engine / Verify parity loop
- **Found in / fixed by:** PR #10
- **Upstream staging target:** `avd-assess` (`methods/remediation.md`, `contracts/schemas/wave-plan.schema.json`) and `avd-second-brain` (`docs/contracts.md` C4/C14)

## What happened
1. In Phase 4, the staged `contracts/incubating/assess-staging/migration-readiness.yaml` defined the three profile transition path IDs as `path-1-fresh-kfm`, `path-2-azcopy-sid-guard`, and `path-3-profile-transform`, whereas the initial Phase 1 seed of `contracts/incubating/wave-plan.schema.json` used abbreviated enum values (`path-2-azcopy-delta` and `path-3-transform`).
2. In Phase 5 (`avdmf verify`), when post-cutover utilization drifts by more than 15% and triggers dynamic right-sizing recalibration for subsequent stamps, re-running `design_target_state` updates `manifest.json` and `manifest.approval.json` with a new SHA-256 digest. If `wave-plan.json` kept the pre-recalibration `manifestSha256`, subsequent `avdmf bind` runs would fail the manifest-to-wave-plan SHA-256 integrity check.

## Why
- Staged methodology YAML files and incubating JSON Schemas are authored in separate steps and can drift if enum vocabularies are not cross-checked.
- `avdmf bind` verifies that `wave-plan.json`'s `manifestSha256` matches `manifest.approval.json`'s `manifestSha256` so cutover scripts cannot be rendered from a stale wave plan after a manifest change.

## Fix
1. Updated `contracts/incubating/wave-plan.schema.json` and `src/avdmf/core/waves.py` (`select_profile_migration_path`) so `path-1-fresh-kfm`, `path-2-azcopy-sid-guard`, and `path-3-profile-transform` are the canonical IDs read from `migration-readiness.yaml` while accepting the earlier aliases (`path-2-azcopy-delta`, `path-3-transform`) on override input.
2. Updated `verify_migration_parity` (`src/avdmf/core/verify.py`) so that whenever dynamic stamp recalibration re-runs `design_target_state`, `wave-plan.json`'s `manifestSha256` is updated to the recalibrated manifest's SHA-256 in the same step.

## Guard
- `tests/test_phase4.py` (`test_profile_migration_path_selection_all_three_paths` and `test_wave_solver_across_all_3_estates_and_3_tiers`) validates that all three canonical profile path IDs from `migration-readiness.yaml` are emitted and pass `avd-wave-plan/v1` schema validation.
- `tests/test_phase5.py` (`test_verify_dynamic_recalibration_when_utilization_drifts_over_15_percent`) verifies that dynamic stamp recalibration updates `overrides.json`, `manifest.json`, and `wave-plan.json` cleanly.

## Rule
Keep enum identifiers identical between staged `avd-assess` YAML rules and incubating JSON Schemas, and whenever an automated calibration loop regenerates `manifest.json`, update downstream `manifestSha256` pointers in the same transaction.
