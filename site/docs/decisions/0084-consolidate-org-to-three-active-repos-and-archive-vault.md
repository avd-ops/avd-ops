---
title: "0084. Consolidate avd-ops to a three-active-repo core, archive vault, and component tags"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md
---

# 0084. Consolidate avd-ops to a three-active-repo core, archive vault, and component tags

Consolidate the 23 public `avd-ops` repositories into three active repos (`avd-ops`, `avd-inspect`, `avd-toolkit`), one archived vault (`avd-archive`), and five archived name stubs.

## Context and Problem Statement

Even after [Decision 0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md), six active repos run 91 workflows and duplicate schemas, lockfiles, and release plumbing across zero external adopters.

As of `2026-12-30`, `github.com/avd-ops` holds 23 public repositories: 6 active core repos (~62.9 MB, 91 GitHub Actions workflows total: `avd-ops` 36, `avd-landing-zone` 14, `avd-swarm` 14, `avd-assess` 12, `avd-current-state` 8, `avd-benchmark` 7), 1 dormant partner repo (`avd-liquidware`, transferred out to public `nickprignano/lw-automation`), and 16 already-archived repos (~14.2 MB, 3 still carrying `pages=True`: `avd-learn`, `avd-linecheck`, `avd-migrate`). Across the 8-day window `2026-12-22` to `2026-12-30` after [Decision 0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md):

- **Cross-repo plumbing:** 58 of 237 `avd-ops` commits (24.5%) went to cross-repo ceremony (BOM refreshes, lifecycle/governance syncs, pin/lockfile bumps, consolidation folds, and Dependabot/release wiring).
- **Pin and schema fan-out:** `avd-assess` (`v5.14.0`) cut 11 releases in 8 days, fanning out across 3 incompatible `PINS.json` schemas in sibling repos (`avd-benchmark` drifted to `v5.5.0`) alongside 12 `*.lock.json` files in `avd-ops` (5 `avd-assess` copies, 5 self-integrity pricing/contract locks, and 2 `site/linecheck` asset locks).
- **Naming mismatch:** `avd-assess` performs zero Azure calls; it is a standards, citation, and contract library rather than an estate scanner.
- **Zero external forks:** All 7 `forks_count=1` repos are owner-held personal forks (zero external forks; clone/download counts are unverified beyond fork telemetry). This makes `2026-12-30` the lowest-blast-radius moment to fix naming and repo topology before external adopters arrive.

How should `avd-ops` simplify repository count, naming, and CI/release overhead without collapsing real read-only trust boundaries, breaking historical attestations, or deleting the last copy of data?

## Considered Options

Four target topologies were evaluated alongside independent internal 3-lens red-team and cold external reviews.

- **Option 1 — Keep the six-repo active core and wait on ADR 0056 `§4`:** Preserves existing repo identities, but retains 91 workflows, 3 incompatible `PINS.json` schemas, the misnamed `avd-assess` repo, and 16+ cluttered archive repos while increasing breaking-change cost once external adopters arrive.
- **Option 2 — Two-active-repo monorepo (`avd-ops` + `avd-toolkit` + `avd-archive`, delete 21 old names):** Eliminates all code-repo splits, but rejected by the 1+1 review gate because co-locating the read-only PowerShell collector with write/spend/AI subtrees collapses repo-level `GITHUB_TOKEN`, Actions cache, OIDC `sub`, and attestation-zip boundaries (`CODEOWNERS` does not isolate a shared repo), and deleting live trust-anchor names creates OIDC/URL/name-recycling hazards.
- **Option 3 — Three-active-repo core (`avd-ops` + `avd-inspect` + `avd-toolkit`) + `avd-archive` + 5 archived stubs + V2 component tags + Zone B hostname split (chosen):** Keeps `avd-inspect` physically isolated as the read-only collector and release identity, merges the 4 coupled toolkit repos into `avd-toolkit` under `standards/`, `deploy/`, `benchmark/`, `workbench/`, and `portals/`, consolidates the 16 already-archived repos into `avd-archive`, preserves the 5 superseded active names as archived 1-page stubs, uses per-component SemVer tags (`$0/mo` unsigned SLSA-attested), and splits Zone B onto `workbench.avd-ops.app`.
- **Option 4 — Single org monorepo folding `avd-ops` site and KB into code:** Mixes high-churn docs, blog, brand, and edge-router deployments with Windows `net48` builds, Dockerfiles, and release workflows, making `avd-ops` heavy for docs contributors and turning the front-door site into a signing root.

### Prior Art and Upstream Validation

Checked official tooling and GitHub platform semantics on `2026-12-30`; upstream adoption boundaries (`Azure/FederalAVD`, `Azure/missionlz`, `Azure/azqr`) are unchanged.

| Source / Tool | License | Spec / Runtime | Verdict | Impact on Design |
| :--- | :--- | :--- | :--- | :--- |
| `actions/attest-build-provenance` + `gh attestation verify` | MIT | SLSA v1 (`https://slsa.dev/provenance/v1`) | Adopt | Pin `--repo`, `--signer-workflow`, `--source-ref`, `--deny-self-hosted-runners`; isolate build and attest in one job with `--no-cache` |
| `newren/git-filter-repo` | MIT | Active / Python stdlib | Adopt | Preserve commit history under `<subdir>/`; save commit SHA maps and rewrite tags to `<repo>/<tag>` |
| GitHub org repo deletion & fork promotion | Docs | Verified `2026-12-30` | Constraint | Deleting a repo with `forks_count > 0` promotes a fork; remove OIDC/secrets/packages/Pages and stub active trust-anchor names |
| `Azure/FederalAVD`, `Azure/missionlz`, `Azure/azqr` | MIT | Active ([0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md), [0078](0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md)) | Adopt (unchanged) | Contract-only upstream adoption; consolidation adds zero competing IaC or scanners |

## Decision Outcome

Adopt Option 3: standardize on three active public repos (`avd-ops`, `avd-inspect`, `avd-toolkit`), one archived vault (`avd-archive`), five archived name stubs, and per-component SemVer tags.

Why: Isolating `avd-inspect` preserves the physical read-only trust and attestation boundary enterprises expect, while consolidating `avd-assess`, `avd-landing-zone`, `avd-benchmark`, and `avd-swarm` into `avd-toolkit` removes the misnamed `avd-assess` split, 3-schema `PINS.json` drift, duplicate `buddy/app/` mirrors, and most workflow sprawl without breaking zero-spend or upstream-first invariants.

1. **Three-active-repo core, archived vault, five stubs, and `avd-liquidware` departure:**
   - **`avd-ops/avd-ops` (active):** Front door (`avd-ops.dev`), KB, blog, brand, `workers/app-router/`, `site/linecheck/`, `lifecycle.json`, `repos.json`, `disclaimer.json`, and centralized hygiene workflows.
   - **`avd-ops/avd-inspect` (active, replaces `avd-current-state`):** Standalone read-only PowerShell collector, validator, and `/interrogate/` portal. Preserves physical repo isolation, zero shared `GITHUB_TOKEN`/OIDC/Actions cache with write/spend/AI code, `profiles.readonly` disclaimer verified inside the release zip, allowlist-based `ReadOnlyGuard.Tests.ps1`, isolated `gh attestation verify --repo avd-ops/avd-inspect`, and a vendored or digest-pinned `standards/` schema subset.
   - **`avd-ops/avd-toolkit` (active, default branch `main`):** Holds `standards/` (formerly `avd-assess`, zero Azure calls), `deploy/` (formerly `avd-landing-zone`, `master` normalized to `main`, dropping frozen legacy root `bicep/` and `site/portal/` post-tag per [Decision 0078](0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md)), `benchmark/` (formerly `avd-benchmark`), `workbench/` (formerly `avd-swarm`, dropping duplicate `buddy/app/` mirrors), and `portals/`.
   - **`avd-ops/avd-archive` (GitHub-archived read-only vault):** Consolidates the 16 already-archived public repos (~14.2 MB) under `<repo-name>/` via `git-filter-repo --to-subdirectory-filter`, with `.github/workflows/` renamed to `_workflows/`, Actions/Pages/Dependabot disabled before push, non-git exports (metadata, closed/open issues, PRs, release assets, commit SHA maps, `<repo>/<tag>` tag maps), and full-history `gitleaks` + leak-check scan pre-push.
   - **Five archived 1-page stubs:** `avd-assess`, `avd-benchmark`, `avd-current-state`, `avd-landing-zone`, and `avd-swarm` remain GitHub-archived 1-page read-only stubs pointing to `avd-inspect` or `avd-toolkit`, preventing OIDC, attestation, inbound-link, and name-recycling hazards.
   - **Conditional deletion of 16 already-archived repos:** Owner-executed only after verified offline mirror bundles, full asset/issue/PR/SHA-map exports, OIDC/secrets/environments/packages/Pages/webhook inventory and removal, `avd-archive` verification, `avd-ops` consumer updates, at least one monthly soak cycle (ADR 0029 release train + monthly Dependabot + `--strict-actions` SBOM), and a fresh `forks_count == 0` check on deletion day.
   - **`avd-liquidware` transfer:** Moved out of `avd-ops` to public `nickprignano/lw-automation`; removed from `lifecycle.json` and `scripts/board/repos.txt` in this PR.

2. **Per-component SemVer (V2) and unsigned SLSA-attested releases (`$0/mo`):**
   - Use tag globs `standards/v*`, `deploy/v*`, `benchmark/v*`, and `workbench/v*` in `avd-toolkit`, and `v*` in `avd-inspect`, backed by immutable tag rulesets, per-tag concurrency groups, single-job build+attest with `--no-cache`, allowlist zip packaging, and the `standards` digest embedded in each component's CycloneDX SBOM.
   - Keep release, attestation, and Azure OIDC workflows inside the repo owning the code (not `avd-ops/reusable-release.yml`), pinned by 40-char Action SHAs. Preserve [Decision 0074 — Unsigned Attested Release](0074-unsigned-attested-release-posture-for-avd-current-state.md) (`$0/mo` unsigned provenance attestation; Azure Artifact Signing stays paused behind Guardrail 5). Do not call releases "signed".

3. **Browser origin and CSP hardening:**
   - Split Zone B onto its own hostname (`workbench.avd-ops.app`) and keep Zone A on `avd-ops.app`. Require portals to refuse boot when `location.hostname` ends with `github.io`.
   - Keep [Decision 0064](0064-federalavd-paste-back-deploy-stepper.md) in-memory-only state (drop `localStorage`/cookie prefixing as a security claim), strip `service-worker-allowed` in `withSecurityHeaders`, export `INTERROGATE_CSP`, enforce strict CSP on `/benchmark/`, reconcile `/deploy*` 301s and `site/deploy/` zip ownership (`pages.yml:70`), and protect `workers/app-router/**` via dedicated ruleset and deployment environment.

4. **CI, security, and spend controls:**
   - Enforce one always-run fail-closed `ci-gate.yml` (`dorny/paths-filter` pinned by 40-char SHA, fail closed on `>=300` changed files or filter errors, zero `pull_request_target`, `id-token: none` on PRs). Disable CodeQL Default Setup in `avd-toolkit` when advanced path-scoped CodeQL is enabled. Path-filter Windows `net48` builds and C# CodeQL to `benchmark/**`.
   - Keep **monthly** grouped Dependabot (per [Decision 0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md)), including the Docker ecosystem for `workbench/` Dockerfiles. Update `reusable-security.yml` to accept a 40-char SHA-pinned `tools-ref` (replacing mutable `ref: 'main'`), scan subdirectory `package-lock.json` files, and expose a `runs-on` input.
   - Gate spend-bearing `benchmark/` live runs behind a GitHub Environment with required reviewer, `job_workflow_ref` + Environment OIDC pinning, and `go batch <id> $<total>` approval ([Decision 0083](0083-sequential-sandbox-queue-batch-runner.md)); keep `deploy/` MCP spend approval bound to `<estimate-sha256>` ([Decision 0078](0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md)).

5. **Pre-retirement spend, quota, and consumer-cutover gates:**
   - Before retiring `avd-benchmark`, confirm zero in-flight `DetachedAci` runs, zero open `batchClaim` or `hold-*.json` records, and zero armed `aa-avdbm-runs`/`aa-avdbm-guard` schedules. Account for `BasicRegionalAutomationAccounts = 2` quota and explicit `go batch` approval for any Phase 4 live `P6` canary re-run.
   - Update all `avd-ops` consumers in Phase 3: `scripts/board/repos.txt`, `scripts/site/fetch-releases.mjs` and `fetch-metrics.mjs` (filter archived/parked repos + add pagination), `reusable-pin-sync.yml`, `reusable-docs-check.yml`, `platform-release.json`, `scripts/ops/release_train.py`, `scripts/ops/check_hygiene.py` (`superseded_paths` remapping to `deploy/`), `cut-release.yml` + release GitHub App repo scope, `docs/knowledge/family.yaml`, `site/linecheck/`, and accurate lockfile classification (retaining 5 self-integrity pricing locks, 2 `site/linecheck` locks, and repointing the 5 `avd-assess` locks to `avd-toolkit`).

6. **Formal amendment of Decision 0056 `§4` acceleration gate:**
   - Waive [Decision 0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md) `§4`'s requirement of `>25%` plumbing across two consecutive 30-day windows. Observed post-reform `avd-ops` plumbing stood at 24.5% (58/237 commits) across 8 days alongside 11 `avd-assess` releases; with zero external forks on `2026-12-30`, deferring 60 days adds unnecessary breaking-change risk without protecting existing adopters.

7. **Explicit placement of `avd-ops` subtrees:**
   - Retain `site/linecheck/` (static browser check, 8.71 MB) and `brain/` KB runtime (splitting any future mutating or credentialed runner into `avd-toolkit`) inside `avd-ops`. Note that `migration-factory/` is offline Layer A/B only (*never changes Azure directly*); moving it to `avd-toolkit/migration/` is optional hygiene, not a security blocker.

### Consequences

- Good, because `avd-inspect` preserves a clean physical repo, `GITHUB_TOKEN`, cache, OIDC, and `gh attestation verify` boundary for read-only estate inspection.
- Good, because `avd-toolkit` removes the misnamed `avd-assess` split, 3-schema `PINS.json` drift, duplicate `buddy/app/` mirrors, and redundant per-repo workflow overhead.
- Good, because keeping the 5 superseded active names as archived 1-page stubs eliminates OIDC subject reuse, broken attestation references, and stale link 404s while consolidating the 16 older archives into `avd-archive`.
- Good, because splitting `workbench.avd-ops.app` and refusing `*.github.io` boot closes cross-zone same-origin browser exposure.
- Bad, because one light cross-repo schema pin remains between `avd-inspect` and `avd-toolkit/standards/`, and Phase 4 requires `$0` offline plus `go batch`-approved live canary re-qualification where `source@sha` changes.
- Bad, because `git-filter-repo` rewrites historical commit SHAs and invalidates commit signatures, requiring saved SHA maps and offline signed mirrors.

## More Information

Companion technical blueprint, amended decisions, and preserved platform invariants.

- Companion specification and Phase 0–5 runbook: [docs/org-consolidation-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/org-consolidation-spec.md).
- **Amends:** [0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) (repo count/names; upstream adoption unchanged), [0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md) (6-repo core -> 3-active-repo core + `avd-archive` + 5 stubs; waives `§4` two-30-day window gate; keeps monthly grouped Dependabot), [0066](0066-avd-benchmark-sandbox-runner-and-fleet-kit.md) (`avd-benchmark` -> `avd-toolkit/benchmark/`), [0071](0071-org-repo-lifecycle-and-supersession-enforcement.md) (updates `lifecycle.json` registry and remaps Rule B `superseded_paths` to `deploy/`), and [0078](0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md) (`avd-landing-zone` -> `avd-toolkit/deploy/`, preserving Wave 1 protected rollback tag and Wave 2 live-proof gates).
- **Unchanged invariants:** [0003](0003-the-family-ends-at-its-contracts.md), [0029](0029-platform-release-standard.md), [0046](0046-centralized-script-and-report-guardrails.md), [0055](0055-avd-workbench-single-pane-of-glass.md), [0064](0064-federalavd-paste-back-deploy-stepper.md), [0068](0068-scoped-licensing-trademarks-and-research-cc-by-sa.md), [0074 — Unsigned Attested Release](0074-unsigned-attested-release-posture-for-avd-current-state.md), [0080](0080-adopter-azure-github-only-boundary.md), and [0083](0083-sequential-sandbox-queue-batch-runner.md).
- **Status:** `accepted` (`2026-12-30`; 1+1 read-only internal 3-lens red-team and cold external review folded in; Phase 0 prep active, `avd-liquidware` transferred to public `nickprignano/lw-automation`).
