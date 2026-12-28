---
title: "0046. Centralize cross-repo script, encoding, help, and report guardrails in avd-ops"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0046-centralized-script-and-report-guardrails.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0046-centralized-script-and-report-guardrails.md
---

# 0046. Centralize cross-repo script, encoding, help, and report guardrails in avd-ops

Define and enforce hygiene, encoding, help, and report rules that span two or more repos once in avd-ops, and consume them via SHA-pinned reusable workflows.

## Context and Problem Statement

Copying encoding and PowerShell help guard tests into every repo creates drift, redundant maintenance, and wasted agent tokens across the family.

In `avd-current-state` pull request 149, fixing UTF-8 mojibake and completing `Get-Help -Full` documentation required adding two repo-local Pester guard files (`tests/EncodingGuard.Tests.ps1` and `tests/HelpParityGuard.Tests.ps1`). The exact same risks apply across every active repo in `repos.json` that ships Markdown, scripts, or generated reports. How should `avd-ops` enforce cross-repo script, encoding, help, and report standards once without duplicating guard code in every repo or violating [guardrails](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md)?

## Considered Options

Three options were weighed.

- **Centralize spec, stdlib/PowerShell checkers, and a standalone reusable workflow in `avd-ops`:** Publish one standard (`docs/script-and-report-standards.md`), shared scripts under `scripts/ops/`, a standalone least-privilege `.github/workflows/reusable-hygiene.yml` caller contract, and weekly drift checks in `scripts/family-check.mjs`.
- **Add toggleable hygiene jobs inside `reusable-security.yml`:** Avoids adding a caller workflow file in sibling repos, but mixes deterministic `contents: read` per-commit hygiene checks with `security-events: write` permissions and Monday CVE cron sweeps, blurring status check semantics.
- **Duplicate Pester and Node guard tests per repo:** Keeps each repo self-contained, but multiplies drift, review load, and coding-agent token burn whenever a shared standard evolves.

## Decision Outcome

Chosen option: "Centralize spec, stdlib/PowerShell checkers, and a standalone reusable workflow in `avd-ops`".

Why: A standalone reusable workflow mirrors the separation of `reusable-security.yml` ([decision 0038](0038-ci-security-gates-and-sbom-automation.md)) and `reusable-release.yml` ([decision 0029](0029-platform-release-standard.md)), keeps permissions strictly `contents: read`, runs free open-source tooling only (pre-installed Python 3 stdlib and `pwsh`), and gives every active repo one crisp status check for encoding, help parity, and report hygiene.

### 1. Centralize-First Rule

If a hygiene rule, encoding check, comment-based help or AST guard, report convention, or CI check applies to two or more repositories in `repos.json`, it MUST be defined once in `avd-ops` (`docs/script-and-report-standards.md`, `scripts/ops/`, and `.github/workflows/reusable-hygiene.yml`) and consumed via a 40-character SHA-pinned `workflow_call`. Coding agents and maintainers MUST check `avd-ops` before adding a repo-local guard test and MUST route cross-repo rules to `avd-ops` first.

### 2. Boundary between org-wide checks and repo-local tests

- **Centralized in `avd-ops`:** Strict UTF-8 decoding and Windows-1252 mojibake scans; PowerShell entry-point AST parse, header blank-line separation, and `Get-Help -Full` `.PARAMETER` parity checks; report provenance footer, `Report Complete` trailer, and profile-aware notice checks (`--notice-profile lab-only|readonly` with retired-phrase bans backed by `disclaimer.json` v2 and vendored `site/assets/disclaimer.json` pinned via `disclaimer.lock.json`); knowledge-capture PR enforcement (`reusable-kb-capture.yml`); CVE, SAST, dependency review, and SBOM verification (`reusable-security.yml`); release attestation (`reusable-release.yml`); and weekly family drift checks (`scripts/family-check.mjs`).
- **Workflow hygiene (`reusable-hygiene.yml` `--check-workflows` / `check_hygiene.py`):** Per-job GitHub Actions enforcement under Supported Workflow YAML Profile v1—linear AST `macos-*` gating, prohibited larger-runner labels, 40-char SHA `uses:`, least-privilege `permissions:`, and `actions/checkout` `persist-credentials: false`.
- **Repo-local behavioral tests:** Domain-specific logic and contracts that belong to one repository alone, such as `avd-current-state` Azure Resource Graph pagination, `C11` facts schema, and `ReadOnlyGuard.Tests.ps1`; `avd-landing-zone` Bicep and deployment invariants; portal DOM and CSP tests; and `avd-ops` site, brand, and knowledge base checks.

### 3. Rollout scope and deduplication

- **Active repos enforced:** Every repository in `repos.json` with `maturity` other than `parked` (`avd-current-state`, `avd-landing-zone`, `avd-benchmark`, `avd-assess`, `avd-linecheck`, and `avd-ops`) calls `reusable-hygiene.yml` pinned to a full 40-character commit SHA kept fresh by Dependabot (`github-actions`). Parked repos under [decision 0034](0034-consolidate-control-planes-and-park-layers.md) remain exempt until unparked.
- **Deduplicate existing repo-local guards:** Once `avd-current-state` enables the centralized `hygiene.yml` caller, its duplicate `tests/EncodingGuard.Tests.ps1` and `tests/HelpParityGuard.Tests.ps1` files from `avd-current-state` pull request 149 retire in favor of the shared workflow.
- **Drift detection:** `scripts/family-check.mjs` runs weekly via `.github/workflows/family.yml` to verify UTF-8 and mojibake cleanliness across every repo in `repos.json` and confirm every active repo calls a SHA-pinned `reusable-hygiene.yml`.

### Consequences

- Good, because cross-repo hygiene rules evolve in one pull request and propagate via Dependabot SHA bumps instead of copy-pasting test files across repositories.
- Good, because coding agents spend fewer tokens re-inventing guards and get a clear rule in `AGENTS.md` and `docs/guardrails.md`.
- Good, because `hygiene` failures stay separate from `security` status checks and require only `contents: read`.
- Bad, because `family.yml` flags active sibling repos until their thin `hygiene.yml` rollout pull requests merge.
- Neutral, because sibling repos still own their behavioral Pester, Node, and Python tests.

## More Information

Related standards, workflows, and precedent decisions.

- Single source of truth for script, encoding, help, and report conventions: [docs/script-and-report-standards.md](https://github.com/avd-ops/avd-ops/blob/main/docs/script-and-report-standards.md).
- Org-wide guardrails (including Rule 8): [docs/guardrails.md](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md).
- Rollout checklist and thin caller template: [docs/open-plans.md](https://github.com/avd-ops/avd-ops/blob/main/docs/open-plans.md).
- Precedent decisions: [decision 0029](0029-platform-release-standard.md) (SHA-pinned reusable workflow standard), [decision 0034](0034-consolidate-control-planes-and-park-layers.md) (active vs. parked repository scope), and [decision 0038](0038-ci-security-gates-and-sbom-automation.md) (`reusable-security.yml`).
