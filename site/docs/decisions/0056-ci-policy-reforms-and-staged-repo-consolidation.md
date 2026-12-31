---
title: "0056. Fix CI policy amplification first and stage repo consolidation to a five-repo core"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.md
---

# 0056. Fix CI policy amplification first and stage repo consolidation to a five-repo core

Decouple GitHub Actions drift from blocking SBOM checks, move Dependabot to monthly grouped updates, archive dormant repos, and stage low-risk folds after the live closed-loop baseline.

## Context and Problem Statement

Even after earlier archival waves, 35% of recent commits across active repos went to cross-repo ceremony rather than product work or upstream `Azure/FederalAVD` contributions.

Following [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) and [Decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md), a 30-day audit on 2026-12-22 found 13 active public repositories, ~99 GitHub Actions workflows, and 212 of 605 commits (35%) spent on cross-repo plumbing. Classifying the 205 matched plumbing commits showed that **85% (175/205)** came from four CI policy sources—weekly Dependabot updates (50), manual pin bumps (44), `reusable-*` SHA cascades (41), and `sbom.py --check` regenerations triggered by GitHub Action SHA updates (40)—rather than repository count alone. Meanwhile, folding `avd-current-state`, `avd-assess`, or `avd-benchmark` prematurely would disturb immutable Sigstore-attested releases (`gh attestation verify -R avd-ops/avd-assess`), standalone `Azure/FederalAVD` downloads, or C#/.NET build isolation. How should `avd-ops` cut recurring maintenance overhead without breaking real trust boundaries or slowing upstream contributions?

## Considered Options

Four options were weighed.

- **Option 1 — Status quo plus CI automation only:** Keep all nine core repos separate forever. Fixes the worst Dependabot/SBOM churn, but leaves the three-way knowledge split brain (`avd-second-brain`, `avd-ops/docs/knowledge/`, `avd-assess`) and thin standalone repos (`avd-linecheck`, `avd-remediate`) carrying 26 workflows.
- **Option 2 — Fix CI policy first, archive dormant repos now, and stage folds to a five-repo core (+ quiet maintenance repo):** Addresses the root cause (85% of tax commits) immediately with zero code movement, keeps `avd-current-state`, `avd-assess`, and `avd-benchmark` separate, and folds `avd-linecheck`, `avd-second-brain`, and `avd-remediate` only after the live closed-loop governance drill establishes a behavioral baseline.
- **Option 3 — Four-repo core (also fold `avd-benchmark` or `avd-assess`):** Premature before post-onboarding benchmark metrics exist; folding `avd-assess` changes the Sigstore attestation publisher identity, and folding `avd-benchmark` mixes C#/.NET (`FlaUI.UIA3`) and its offline `FederalAVD` bundle into the docs/web repo.
- **Option 4 — Aggressive 2–3 repo monorepo:** Concentrates the same CI/SBOM contention into one workflow directory while breaking standalone download and write-security boundaries.

## Decision Outcome

Chosen option: "Option 2 — Fix CI policy first, archive dormant repos now, and stage folds to a five-repo core (+ quiet maintenance repo)".

Why: An external multi-lab review confirmed that CI policy amplification—not repository count—is the dominant source of friction today. Fixing the SBOM/Dependabot policy first yields immediate relief across every repo calling `reusable-security.yml` ([Decision 0046](0046-centralized-script-and-report-guardrails.md)), while preserving the release, attestation, and security boundaries that matter.

### 1. Immediate CI policy reforms (zero repo moves)

- **Decouple GitHub Actions-only drift in `scripts/ops/sbom.py --check`:** Keep full SPDX 2.3 generation (pinned GitHub Actions, Python, npm, and Terraform) and keep 40-char Action SHA pinning. By default, `--check` continues to fail closed on missing `sbom.spdx.json` or any runtime/IaC manifest drift (`npm`, `pypi`, `terraform`), while emitting a non-blocking `::warning` on GitHub Actions-only drift so Dependabot PRs stop colliding sequentially. Pass `--strict-actions` during monthly maintenance refreshes or explicit audits.
- **Monthly grouped Dependabot updates:** Move all active repos from `interval: "weekly"` to `interval: "monthly"`, adding `minor`/`patch` `groups:` blocks wherever missing (`avd-assess`, `avd-second-brain`, and `avd-ops` Terraform).
- **Automate standards releases and pin bumps:** Follow up with a rolling Release PR workflow in `avd-assess` and automated downstream `PINS.json` update PRs rather than folding `avd-assess`.

### 2. Archive dormant public repositories immediately

- Archive read-only (zero deletion): `avd-aws`, `avd-gcp`, and `avd-servicenow`.
- Keep `avd-liquidware` classified as a dormant optional partner tier (its sole fork belongs to the maintainer).

### 3. Target five-repo core (+ quiet maintenance repo)

- **Keep separate:**
  - `avd-current-state`: standalone read-only PowerShell collector, validator, drift engine, and flagship external download.
  - `avd-assess`: zero-tools citation graph, schemas, landscape catalog, and immutable Sigstore-attested releases (`gh attestation verify -R avd-ops/avd-assess`).
  - `avd-benchmark`: PowerShell probes, C#/.NET `FlaUI.UIA3` worker, and `packaging/federalavd/` offline bundle.
  - `avd-landing-zone`: quiet maintenance-mode Bicep baseline, non-Azure `planes/` overlays, and lab safety harnesses.
- **Stage incremental folds *after* the live closed-loop governance drill baseline (`current-state` -> `second-brain` -> `remediate` -> `swarm` -> `benchmark`, including a denied-action test):**
  1. `avd-linecheck` -> `avd-ops` (pilot: static browser app already served via `workers/app-router` at `/linecheck/`).
  2. `avd-second-brain` -> `avd-ops` (move `docs-check.yml` and repoint its three pinned callers—`avd-current-state`, `avd-landing-zone`, `avd-swarm`—before merging operational KB content into one canonical home).
  3. `avd-remediate` -> `avd-swarm` (aligned with [Decision 0055](0055-avd-workbench-single-pane-of-glass.md); preserve read-only `C24` diagnosis vs. gated `C9` execution and re-run the denied-action test).

### 4. Reversal conditions (measure after CI reforms)

- **Skip cost-only folds** if recurring plumbing drops below 15% of commits and 2 maintainer hours/week.
- **Accelerate Option 2 and revisit `avd-benchmark`** if plumbing stays above 25% of commits or 4 maintainer hours/week across two consecutive 30-day windows (and, for `avd-benchmark`, there is no independent external consumption or distinct release cadence).
- **Reject any fold** that weakens governance isolation or breaks historical Sigstore release verification.

### Consequences

- Good, because fixing `sbom.py --check` and moving Dependabot to monthly grouped PRs removes the majority of recurring PR/merge-conflict friction immediately across all active repos.
- Good, because `avd-current-state`, `avd-assess`, and `avd-benchmark` retain clean download, attestation, and toolchain boundaries for `Azure/FederalAVD` adopters.
- Good, because running the live closed-loop drill and denied-action test before folding provides a concrete behavioral baseline.
- Bad, because monthly Dependabot schedules slightly increase the time between non-security minor/patch bumps (security alerts remain immediate).
- Bad, because GitHub Actions-only SBOM drift can linger between monthly maintenance refreshes until regenerated.

## More Information

Links to related governance, consolidation, and workbench decisions.

- Extends [Decision 0034: Consolidate control planes, keep Terraform as the enterprise IaC path, and park premature layers](0034-consolidate-control-planes-and-park-layers.md).
- Uses centralized reusable workflows per [Decision 0046: Centralize cross-repo script, encoding, help, and report guardrails in avd-ops](0046-centralized-script-and-report-guardrails.md).
- Aligns with [Decision 0053: Recenter avd-ops on deployment-agnostic measurement, benchmarking, and governed automation](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) and [Decision 0055: Evolve avd-assistant into the AVD Workbench single-pane-of-glass UI](0055-avd-workbench-single-pane-of-glass.md).
- Amended by [Decision 0084](0084-consolidate-org-to-three-active-repos-and-archive-vault.md) (moves from the 6-repo active core to the 3-active-repo core `avd-ops` + `avd-inspect` + `avd-toolkit`, `avd-archive`, and 5 archived stubs, and waives `§4`'s two-30-day window gate while keeping monthly grouped Dependabot).
