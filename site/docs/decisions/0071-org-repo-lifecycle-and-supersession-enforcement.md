---
title: "0071. Enforce repository lifecycle, maintenance scopes, and supersession guardrails"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0071-org-repo-lifecycle-and-supersession-enforcement.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0071-org-repo-lifecycle-and-supersession-enforcement.md
---

# 0071. Enforce repository lifecycle, maintenance scopes, and supersession guardrails

Track all 14 org repositories in `lifecycle.json` and enforce archived, maintenance-scope, and superseded-path gates centrally in `reusable-hygiene.yml`.

## Context and Problem Statement

Without machine-readable lifecycle enforcement, contributors and automated agents can open feature or runner fixes against maintenance or archived repositories.

[Decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) placed `avd-landing-zone` core Bicep in maintenance mode and retired `avd-hcl`, [Decision 0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md) standardized a five-repo active core (`avd-ops`, `avd-current-state`, `avd-assess`, `avd-benchmark`, `avd-swarm`), archived dormant repos, and classified `avd-liquidware` as dormant, and [Decision 0066](0066-avd-benchmark-sandbox-runner-and-fleet-kit.md) consolidated the sandbox runner and fleet kit inside `avd-benchmark`. Yet prose notices in ADRs and `AGENTS.md` did not stop new PRs from touching superseded `avd-landing-zone` runner scripts or using routine `feat:` titles on maintenance branches. Meanwhile, overloading site-facing `repos.json` would trigger unnecessary `reusable-hygiene.yml` SHA-bump cascades across unrelated docs edits. How should `avd-ops` declare and enforce repository lifecycle states and superseded paths across all 14 org repositories?

## Considered Options

Three enforcement options were weighed.

- **Option 1 — Prose notices in `AGENTS.md` and manual PR review only:** Zero CI changes, but relies entirely on human memory and fails when agents miss distant ADRs.
- **Option 2 — Embed lifecycle fields directly inside `repos.json`:** Avoids a second manifest, but couples site roadmap/maturity data to workflow-owned pins so routine site edits create pin-sync drift across every downstream caller.
- **Option 3 — Dedicated `lifecycle.json` registry paired with `--check-lifecycle` in `reusable-hygiene.yml`:** Keeps site-facing `repos.json` decoupled, covers all 14 org repositories, and enforces lifecycle and supersession gates centrally under [Decision 0046](0046-centralized-script-and-report-guardrails.md).

## Decision Outcome

Chosen option: "Option 3 — Dedicated `lifecycle.json` registry paired with `--check-lifecycle` in `reusable-hygiene.yml`".

Why: A dedicated `lifecycle.json` manifest cleanly separates CI governance from `repos.json` site presentation while letting `reusable-hygiene.yml` enforce uniform rules across active, maintenance, dormant, and archived repositories.

1. **Authoritative 14-repo registry (`lifecycle.json`, schema `avd-ops-lifecycle/v1`):**
   - Uses a four-valued `lifecycle` enum matching [Decision 0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md):
     - `active` (5): `avd-ops`, `avd-current-state`, `avd-assess`, `avd-benchmark`, `avd-swarm`.
     - `maintenance` (1): `avd-landing-zone` (ADR `0053`; `superseded_adr: "0066"`, `superseded_by: "avd-ops/avd-benchmark (scripts/runner/ and infra/guard/)"`, with normalized repo-relative `superseded_paths` globs).
     - `dormant` (1): `avd-liquidware` (optional partner tier under maintenance-grade change discipline).
     - `archived` (7): `avd-hcl` (ADR `0053`), `avd-second-brain`, `avd-remediate`, `avd-linecheck`, `avd-aws`, `avd-gcp`, and `avd-servicenow` (ADR `0056`).
   - Leaves `repos.json` `maturity` unchanged so site rendering and roadmap tests stay decoupled.
2. **Centralized CI enforcement (`check_hygiene.py --check-lifecycle`):**
   - **Fail-closed inputs and path matching:** Fails closed on missing or invalid `lifecycle.json`, unknown `--repo`, or missing `--changed-files-file` on `pull_request` events; compiles normalized POSIX globs with full-string anchors (`^...$`, rejecting `..`, `\`, and leading `/` or `./`).
   - **Sanitized PR header parsing:** Rejects Unicode bidi, invisible, and tag characters before statefully stripping fenced code blocks, HTML comments, and `>` blockquotes so quoted or commented headers never satisfy overrides.
   - **Rule A (`archived`):** Fails closed unconditionally on PRs or checks targeting an `archived` repository.
   - **Rule B (`superseded_paths`):** Fails closed when any changed path matches `superseded_paths` unless the PR body carries a valid `Superseded-Path-Override: <reason>` with at least 10 non-whitespace characters (no bot exemption).
   - **Rule C (`maintenance` and `dormant`):** Rejects `feat:`, `obs:`, `evidence:`, `ref:`, `refs:`, and breaking `!:` PR titles unless the PR body carries a valid `Maintenance-Scope:` (`planes-overlay`, `docs`, `ci-hygiene`, `bugfix`, `security`) whose path allowlist covers every changed file. Exempts `dependabot[bot]` from `Maintenance-Scope:` only when `HYGIENE_PR_AUTHOR`, `GITHUB_ACTOR`, and every commit author/committer in the PR range verify as `dependabot[bot]`, and restricts Dependabot edits to lockfiles/manifests (plus `.github/workflows/*.y*ml` only when `check-workflows: true`).
   - **Event & job gating:** Caller workflows enabling `check-lifecycle: true` must include `edited` in `pull_request.types` so PR title/body edits re-run `--check-lifecycle`, while `ps-help-parity` skips `github.event.action == 'edited'` to avoid wasted PowerShell runs.
3. **Trust boundaries, `tools-ref` lag, and churn isolation:**
   - External repositories fetch `check_hygiene.py` and `lifecycle.json` from a 40-character commit-pinned `tools-ref` in `avd-ops` and fail closed via a `--help` probe if an older pin lacks `--check-lifecycle`; only non-fork PRs inside `avd-ops/avd-ops` run with `use-local-tools: true`.
   - `WORKFLOW_OWNED_PATHS["reusable-hygiene.yml"]` in the family pin audit includes `lifecycle.json` alongside `check_hygiene.py`, isolating `repos.json` site edits from downstream workflow pin-bump churn.
   - **Honest stop-sign framing:** CI checks and pre-edit agent guardrails act as deterministic stop signs for contributors and automation, while GitHub repository archival, branch protection, and owner-only PR merge remain the hard security boundary.

### Consequences

- Good, because maintenance and supersession boundaries are enforced automatically on every PR rather than relying on manual review of past ADRs.
- Good, because decoupling `lifecycle.json` from `repos.json` prevents site/roadmap edits from forcing `reusable-hygiene.yml` SHA bumps across active repositories.
- Good, because verified `dependabot[bot]` gating and `edited`-action filtering prevent spoofing bypasses without triggering redundant PowerShell parity jobs.
- Bad, because downstream repositories only gain `--check-lifecycle` after bumping their pinned `reusable-hygiene.yml` SHA and `tools-ref` and adding `edited` to `pull_request.types`.

## More Information

Related governance decisions, repository guides, and operational specifications.

- Implements lifecycle boundaries from [Decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md), [Decision 0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md), and [Decision 0066](0066-avd-benchmark-sandbox-runner-and-fleet-kit.md).
- Extends centralized hygiene guardrails under [Decision 0046](0046-centralized-script-and-report-guardrails.md).
- Related pages: [avd-landing-zone](../repos/avd-landing-zone.md), [avd-benchmark](../repos/avd-benchmark.md), and [Sandbox batches](../concepts/sandbox-batches.md).
- Amended by [Decision 0084](0084-consolidate-org-to-three-active-repos-and-archive-vault.md) (updates `lifecycle.json` for `avd-ops`, `avd-inspect`, `avd-toolkit`, `avd-archive`, and five archived stubs, and remaps Rule B `superseded_paths` to `avd-toolkit` `deploy/`).
