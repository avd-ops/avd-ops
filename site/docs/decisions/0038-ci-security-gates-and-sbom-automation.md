---
title: "0038. Automated CVE, SAST, and SBOM verification gates across avd-ops"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0038-ci-security-gates-and-sbom-automation.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0038-ci-security-gates-and-sbom-automation.md
---

# 0038. Automated CVE, SAST, and SBOM verification gates across avd-ops

Adopt a reusable security workflow with Trivy, CodeQL, Dependency Review, ecosystem audits, and automated SPDX 2.3 SBOM drift checks blocking High and Critical findings.

## Context and Problem Statement

Weekly Dependabot updates and secret scans alone do not stop a pull request from introducing vulnerable dependencies, insecure code patterns, or a stale SBOM.

An audit of `avd-ops` workflows found four security gaps: no CVE gate in pull request CI, no static application security testing (SAST) on JavaScript, Python, or GitHub Actions workflows, static `sbom.spdx.json` manifests that drift from lockfiles and pinned action SHAs (plus missing `dependabot.yml` configs in newer repositories), and no filesystem or container vulnerability and misconfiguration scan. How should `avd-ops` enforce continuous CVE, SAST, and SBOM verification without violating [guardrails](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md) or [Decision 0026](0026-github-free-limits-and-near-zero-azure-hosting.md) GitHub Free limits?

## Considered Options

Three options were weighed:

- **Shared reusable workflow in `avd-ops` plus deterministic stdlib SBOM automation:** Host `.github/workflows/reusable-security.yml` and `scripts/ops/sbom.py` in `avd-ops`, block pull requests on `HIGH` and `CRITICAL` CVEs and IaC misconfigurations, upload full SARIF (including `LOW` and `MEDIUM` advisories) to Code Scanning on public repositories, and roll out thin caller workflows to active sibling repositories after `avd-ops` merges.
- **Commercial SAST and SCA SaaS integration:** Adds vendor onboarding, tokens, and paid tiers outside the free-and-open guardrail.
- **Keep Dependabot alerts and manual periodic audits only:** Leaves pull requests un-gated against newly introduced CVEs, SAST flaws, and stale SBOMs.

## Decision Outcome

Chosen option: **"Shared reusable workflow in `avd-ops` plus deterministic stdlib SBOM automation"**.

Why: Combining GitHub-native public scanning (CodeQL, Dependency Review) with Apache-2.0 Trivy, `npm audit`, `pip-audit`, and a stdlib Python SBOM generator closes all four gaps at zero cost, stays compatible with private GitHub Free repositories by gating GitHub-Security-tab uploads to public repos, and keeps sibling repositories minimal via a reusable caller contract matching [Decision 0029](0029-platform-release-standard.md).

### 1. Severity gate and reporting policy

- **Blocking gate (`HIGH` and `CRITICAL`):** Pull requests and default-branch pushes fail when Trivy (`fs`, `sbom`, or `image`), `actions/dependency-review-action`, `npm audit --audit-level=high`, or `pip-audit` detects a `HIGH` or `CRITICAL` vulnerability or IaC misconfiguration.
- **Advisory visibility (`LOW` and `MEDIUM`):** On public repositories (excluding fork pull requests with read-only tokens), Trivy uploads full SARIF (`UNKNOWN` through `CRITICAL`) and CodeQL uploads SAST results to GitHub Code Scanning so lower-severity findings stay visible without blocking unrelated pull requests. Repositories with GitHub CodeQL default setup enabled (such as `avd-ops` for `actions`, `javascript-typescript`, and `python`) leave `codeql-languages` empty in `.github/workflows/security.yml` to avoid Code Scanning default-vs-advanced setup conflicts, while repositories without default setup pass `codeql-languages` to `reusable-security.yml`.
- **Scheduled drift and CVE sweep:** `.github/workflows/security.yml` runs on every pull request, push to `main`, and every Monday morning (`cron`) so newly disclosed CVEs and IaC advisories surface even when no code PR is open.

### 2. Automated SPDX 2.3 SBOM and ecosystem coverage

- **Generator and CI drift check (`scripts/ops/sbom.py`):** Stdlib-only Python tooling scans 40-character SHA-pinned `.github/workflows/*.yml` actions, `package-lock.json`, `*requirements*.txt`, and `.terraform.lock.hcl` to produce deterministic SPDX 2.3 JSON (`sbom.spdx.json`), failing CI via `--check` whenever a dependency or pinned action changes without refreshing the SBOM.
- **Dependabot coverage:** `.github/dependabot.yml` tracks `github-actions`, `npm`, `pip`, and `terraform` (`/labs/azure-local-nested`) weekly; minor and patch updates auto-merge only after CI and security gates pass.

### 3. Rollout sequence

1. Establish `.github/workflows/reusable-security.yml`, `.github/workflows/security.yml`, `scripts/ops/sbom.py`, and refreshed `sbom.spdx.json` in `avd-ops` first.
2. Roll out caller workflows, `.github/dependabot.yml`, and SBOM sync checks to active repositories from [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) and [Decision 0035](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md).

### Consequences

- Good, because pull requests cannot silently introduce `HIGH` or `CRITICAL` CVEs, CodeQL-detectable injection flaws, IaC misconfigurations, or an out-of-date `sbom.spdx.json`.
- Good, because sibling repositories adopt the full stack with one caller workflow and zero copied scanner logic.
- Bad, because Dependabot action or package bumps must also refresh `sbom.spdx.json` (or run `sbom.py`) before `check-sbom-sync` passes.

## More Information

Related release, privacy, and tier-limit standards.

- GitHub Free private-repo limits: [Decision 0026](0026-github-free-limits-and-near-zero-azure-hosting.md).
- Reusable release standard and SHA-pinned workflow precedent: [Decision 0029](0029-platform-release-standard.md).
- Active repository scope: [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) and [Decision 0035](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md).
