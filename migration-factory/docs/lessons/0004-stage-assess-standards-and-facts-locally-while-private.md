# 0004. Stage `avd-assess` sharding standards, migration-readiness rules, and C15 fact additions locally while private

- **Area:** Standards / `avd-assess` boundary
- **Found in / fixed by:** PR #7, PR #8
- **Upstream staging target:** `avd-assess` (`baselines.yaml`, `contracts/fact-register.json`, `methods/entra.md`, `methods/remediation.md`, `gaps/scale-and-sharding.md`, `gaps/migration-readiness.md`)

## What happened
`CLAUDE.md` requires that `avd-migration-factory` remain an engine, not a standard: every threshold, ceiling, outcome, or prior must come from `avd-assess`, `avd-second-brain`'s public rules, or a published source rather than sitting as hardcoded constants in Python. At the same time, Decision 0003 requires keeping zero mentions or factory-specific churn in the public repositories (`avd-assess`, `avd-ops`, `avd-second-brain`) while `avd-migration-factory` is being built privately across Phases 1–5.

## Why
Pushing multi-stamp sharding ceilings, AD-to-Entra migration-readiness gates, brownfield `in-place-upgrade` vs. `side-by-side-migrate` rules, and wave/churn facts directly into public `avd-assess` mid-build would both telegraph the private migration factory's architecture publicly and require bumping `dependencies.json` pins on every phase. Leaving those numbers as raw Python constants in `analyze.py` and `design.py`, however, would blur the boundary between engine code and methodology standards.

## Fix
We created `contracts/incubating/assess-staging/` containing:
- `scale-and-sharding.yaml` (`avd-assess-scale-sharding/v1`): host pool ceilings, Azure Files Premium capacity/IOPS ceilings and 80% bin-pack targets, subscription stamp blast-radius ceilings, sizing/clustering thresholds, and retail meter baselines—each carrying `ref:`, `obs:`, or `gap:` claims and standing (`published`, `prior`, `guidance`).
- `migration-readiness.yaml` (`avd-assess-migration-readiness/v1`): the 3 AD-to-Entra gate outcomes, brownfield disposition rules, and 3 profile transition paths with upstream claims.
- `fact-register-additions.json` (`avd-fact-register-additions/v1`): candidate C15 fact register entries for steady-state IOPS, profile churn, GPU/admin flags, and backend affinity.

`analyze.py` and `design.py` load these staged YAML/JSON standards via `contracts.py` (`load_scale_and_sharding_standards`, `load_migration_readiness_standards`, `load_fact_register_additions`).

## Guard
`tests/test_phase2.py` verifies that every section in `scale-and-sharding.yaml` and `migration-readiness.yaml` carries non-empty `claims` and a valid `standing` (`published | prior | guidance | baseline`), and that `analyze.py` and `design.py` read their ceilings and thresholds from the staged standards.

## Rule
When a private engine needs new methodology thresholds or C15 facts before it is ready to open, stage them in `contracts/incubating/assess-staging/` in the target repo's exact schema and citation format, and wire the engine to read the staged files rather than hardcoding constants in code.
