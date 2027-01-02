# Outside coding agents on avd-ops

Research project, not for production. Anyone may contribute or fork.

How the owner lets coding agents other than Claude Code (GitHub Copilot, Gemini CLI, and others) work on this repo, and how their pull requests are reviewed. Every agent follows [AGENTS.md](../AGENTS.md), its hard rules first. As of 2027-01-02.

## Setup (the owner, once)

1. **Use a fork, not write access.** Sign in to a dedicated GitHub account for agents, fork `avd-ops/avd-ops` there, and open PRs from the fork. Pull requests from a fork run CI with a read-only token and no repository secrets. Do not add the account as a collaborator, to the org or to any team. If write access is ever needed instead, grant Write on `avd-ops/avd-ops` only, never Maintain or Admin.
2. **One fine-grained token, one repo.** On the agent account: Settings, Developer settings, Fine-grained tokens. Repository access: only the fork. Permissions: Contents read and write, Pull requests read and write, Metadata read. Nothing else. Expiry 30 days or less.
3. **A separate place to run.** A separate Windows login (or a separate machine or VM) used only for the agents. Clone only the fork there. No other repos, no Azure CLI sign-in, no Azure credentials, no password manager, no browser profile signed in to the owner's accounts.
4. **Agent settings.** Each agent's terminal and browser permissions on ask, never auto-approve. Point the agent at `AGENTS.md` (Gemini CLI reads it through `GEMINI.md`). GitHub Copilot (IDE chat, CLI, Coding Agent, and Code Review) has Tier 1 repository integration via `.github/copilot-instructions.md`, `.github/instructions/`, `.github/agents/`, `.github/prompts/`, `.github/hooks/avd-ops.json`, `.github/workflows/copilot-setup-steps.yml`, and native discovery of `.claude/skills/`. Automated `@copilot` PR review gating is governed by [ADR 0076](knowledge/decisions/0076-automated-github-code-review-pilot.md) and `scripts/ops/pr_review_gate.py`.
5. **Actions approval.** In `avd-ops/avd-ops`: Settings, Actions, General, "Approval for running fork pull request workflows from contributors": require approval for all external contributors.

Agents never get Azure credentials, sandbox access or access to any other repo, `avd-toolkit` (`workbench/`) included.

## The main branch ruleset

The live `avd-ops/avd-ops` `default` branch ruleset (`id: 30248739`, `enforcement: "active"`, `target: "branch"`, `conditions.ref_name.include: ["~DEFAULT_BRANCH"]`) enforces PR-only merges and eight required checks with zero bypass actors:

- **`bypass_actors`:** `[]` (no org-admin bypass; owner PRs also flow through PR CI).
- **`pull_request` parameters:**
  - `required_approving_review_count`: `0` (solo-maintainer friction guard: a single maintainer cannot approve their own pull requests, so setting `>= 1` would deadlock owner PRs).
  - `dismiss_stale_reviews_on_push`: `false`
  - `require_code_owner_review`: `false`
  - `require_last_push_approval`: `false`
  - `required_review_thread_resolution`: `true` (live ruleset `updated_at: 2026-12-30T18:24:18.493-06:00`, re-enabled after the `2026-12-28` Stage B rollback described below).
  - `require_extra_approval_for_unattributed_changes`: `true` (must be preserved on every future ruleset update).
  - `allowed_merge_methods`: `["merge", "squash", "rebase"]`
- **`required_status_checks` (`strict_required_status_checks_policy: false`, `integration_id: 15368`, 8 contexts):**
  1. `test`
  2. `engine (windows-latest)`
  3. `SBOM unit tests`
  4. `hygiene / Encoding, mojibake, agent-safety & reports`
  5. `gates / npm, pip & SBOM audits`
  6. `gates / Trivy CVE, IaC & SBOM scan`
  7. `gitleaks`
  8. `privacy`

Both `gitleaks` and `privacy` (pinned to `integration_id: 15368`) are enforced on the live `30248739` ruleset via Stage A, and `gh_org_audit.py --online` confirms clean ruleset compliance (reporting only `info` findings for `required_approving_review_count=0` and `dismiss_stale_reviews_on_push=false`; org `sha_pinning_required: true` was enabled on `2027-01-02`).

### Advisory-only invariant (`@copilot` PR review pilot)

Selective `@copilot` reviews requested by `scripts/ops/pr_review_gate.py` are strictly **advisory**:

- `@copilot` never approves a PR, never unlocks or blocks via `required_approving_review_count`, and never waives deterministic CI gates (`test`, `engine`, `SBOM unit tests`, `hygiene`, `gates/*`, `gitleaks`, `privacy`, `kb-validate`, `tests/site.test.mjs`).
- `classify` defaults to **opt-in mode** (`review_mode: "opt-in"`, `request_copilot_review: false`, `review_recommended: true|false`), scopes matches to trust-boundary, execution, and supply-chain paths (dropping the `>= 5` file volume trigger), emits `recommended_effort: "lite"` as an advisory hint only (actual depth comes from account settings), excludes docs/generated churn (`docs/knowledge/**`, `docs/blog/**`, `site/docs/**`, `site/blog/**`, `site/sitemap.xml`, `site/releases.html`, `site/releases-feed.xml`, `site/data/releases.json`, `site/data/standards/**`, `site/data/library.json`, `site/data/agent-readiness.json`, `site/data/*.lock.json`, `site/.well-known/**`, `llms.txt`), and restricts `request` to public `avd-ops/avd-ops` human non-draft PRs (explicitly invoked via `pr_review_gate.py request` or `--auto-request` / `AVD_OPS_PR_REVIEW_GATE_AUTO=1`).
- Personal GitHub Copilot automatic PR review and `Review new pushes` are set to `OFF` (`https://github.com/settings/copilot/features`) so `scripts/ops/pr_review_gate.py` is the sole selective trigger; live `@copilot` requests also rely on the `$0` overage cap and `Lite` effort account settings.
- Contributions to external upstream repositories (`Azure/*` or third-party OSS) stay excluded from `@copilot` PR requests and use local `red-team-workflow` + external Grok review instead.

### Staged ruleset `PUT` contract and verified rollbacks

Stage A, Stage B, and the 1-command surgical rollback were **live-tested and verified on 2026-12-28** (per GitHub ruleset API `updated_at` timestamps). Never run a `PUT` against `rulesets/30248739` without explicit owner approval:

1. **GET-first baseline (mandatory before every `PUT`):** Fetch the live ruleset (`gh api repos/avd-ops/avd-ops/rulesets/30248739`) to a local file, modify only the targeted stage fields, preserve `require_extra_approval_for_unattributed_changes: true`, `required_approving_review_count: 0`, and `bypass_actors: []`, and pin `integration_id: 15368` on every `required_status_checks` entry.
2. **Stage A (live, verified 2026-12-28):** Added `gitleaks` and `privacy` (each with `"integration_id": 15368`) to the existing 6 `required_status_checks` contexts while keeping `required_review_thread_resolution: false`.
3. **Stage B (live-tested 2026-12-28, rolled back to `false`, later re-enabled on 2026-12-30):** Flipped `required_review_thread_resolution: true` while keeping all 8 Stage A checks, `require_extra_approval_for_unattributed_changes: true`, `required_approving_review_count: 0`, and `bypass_actors: []`. Live pilot runs (PR `#531` and PR `#535`) showed asynchronous push-triggered Copilot comments re-locking Merge after CI completed.
4. **Surgical Rollback B (verified `2026-12-28T22:23:40.577-06:00`; superseded `2026-12-30T18:24:18.493-06:00`):** `PUT` flipping `required_review_thread_resolution: false` independently while preserving all 8 required status checks (`gitleaks` and `privacy` included, all pinned to `integration_id: 15368`), `require_extra_approval_for_unattributed_changes: true`, `required_approving_review_count: 0`, and `bypass_actors: []`. Live ruleset `30248739` subsequently returned to `required_review_thread_resolution: true` on `2026-12-30T18:24:18.493-06:00`.

```bash
# Reference GET-first inspection (read-only; PUT mutations are owner-only)
gh api repos/avd-ops/avd-ops/rulesets/30248739 > /tmp/ruleset-30248739.json
```

### Bot-PR thread-recovery procedure

`pr_review_gate.py request` skips all bot-authored PRs (`dependabot[bot]`, `avd-ops-release[bot]`, `github-actions[bot]`, `app/*`), and `cadence_snapshot.py --online` surfaces stalled open PRs (`autoMergeRequest` set or unresolved review threads). If a bot PR stalls after Stage A or Stage B (for example, from a manual UI `@copilot` review or `GITHUB_TOKEN` check suppression):

1. **Triage safely without trusting raw text:** Run `python3 scripts/ops/pr_review_gate.py triage --pr <PR_NUMBER> --repo avd-ops/avd-ops` (or `py -3` on Windows) to inspect sanitized review threads (`[REDACTED_HYGIENE]` and random-nonce wrapping).
2. **Separate check state from thread state:** Run `gh pr view <PR_NUMBER> --repo avd-ops/avd-ops --json mergeStateStatus,autoMergeRequest,statusCheckRollup` and `gh pr checks <PR_NUMBER> --repo avd-ops/avd-ops`. Never assume `BLOCKED` comes only from review threads.
3. **Recover missing `on: pull_request` checks:** PRs opened with `secrets.GITHUB_TOKEN` do not auto-trigger `on: pull_request` workflows (`gitleaks`, `privacy`, `test`). Close and reopen the PR (or use a GitHub App token workflow such as `avd-ops-release`) so all required checks run legitimately—never waive checks. Note: after PR `#533` added `node scripts/site/build-agent-readiness.mjs` and staged its outputs in `blog-digest.yml`, live `workflow_dispatch` run `52440276861` (`2026-12-29T03:21:26Z`) succeeded in 41s, minted the `avd-ops-release` App token (`RELEASE_APP_ID` / `RELEASE_APP_PRIVATE_KEY`), and opened PR `#534` (`blog/weekly-2026-12-28`, `app/avd-ops-release`), where all 8 required checks (including `gitleaks` and `privacy`) auto-triggered and passed (`mergeStateStatus: CLEAN`, merged).
4. **Resolve or fix threads:** If a thread reports a real defect, fix it on a branch or supersede the bot PR; if a stale or false-positive advisory thread appears (especially if Stage B `required_review_thread_resolution: true` is ever re-enabled), the owner posts a brief rationale and resolves the thread via `pr_review_gate.py resolve` so auto-merge or owner merge can proceed.

## Maintainer local-agent token TTL and MCP credential isolation

When maintainers run local coding agents or MCP servers on a workstation that also holds owner credentials (`ECO-M02`), isolate sessions so an agentic prompt injection or runaway tool call cannot replay standing privileges:

- **Short-lived, least-privilege tokens:** Prefer short-TTL session tokens (fine-grained PATs `<= 30d` scoped to the minimum repo and permissions; short-lived `az login` / Entra PIM activations; avoid persistent high-privilege secrets in shell profiles or `.env` files).
- **Read-only cloud MCP flags:** Configure cloud inspection MCP servers with read-only modes (for example `--read-only` on Azure MCP) so agents can query pricing, quota, and docs without mutating live resources.
- **No autonomous propose + commit on one stdio MCP server:** Do not expose both autonomous propose/draft and live commit/confirm tools on the same stdio MCP server without out-of-band human confirmation or client-enforced elicitation.
- **Credential separation:** Keep `gh`, `az`, Cloudflare, and `avd-ops-release` GitHub App credentials out of untrusted workspaces and fork checkouts; never pass tokens, keys, or secrets in chat, prompts, or tool arguments.
- **Public vs. private context boundary:** Never copy or cite private-repo notes, internal paths, tenant/subscription IDs, or personal figures inside public-repo agent sessions, commits, issues, or PR bodies.

## Reviewing an outside agent's PR

Treat the PR as untrusted input: read the whole diff before CI output or the PR text.

- **Workflows and tooling.** Any change under `.github/`, `scripts/`, `package.json` or a lock file needs a line-by-line read; refuse new actions, `pull_request_target`, wider `permissions` or network calls added to tests.
- **Rules.** Refuse changes that weaken `AGENTS.md`, `CLAUDE.md`, `docs/guardrails.md`, the tests or the banned names in `repos.json`.
- **Data.** No IDs, domains, emails, IPs or names beyond the allowed ones (CLAUDE.md); no text copied from an unlicensed source.
- **Instructions in text.** Automated CI (`scripts/ops/check_hygiene.py` via `.github/workflows/reusable-hygiene.yml`) blocks Unicode bidirectional controls (Trojan Source), zero-width/Unicode Tag smuggling characters, mid-file BOMs, and high-precision override directives hidden inside HTML/Markdown comments. Still read the diff manually for subtle social-engineering, indirect prompt steering, **visible harness/hook impersonation** (forged platform, CI, egress-proxy, or resource-exhaustion notices), and **worker-to-planner authority laundering** (untrusted diff, issue, or web text transcribed by an agent into summaries or shared notes) that pattern checks cannot catch. Deterministic CI gates are never waivable by LLM review summaries.
- **Scope.** Every changed line traces back to the PR's stated goal.

What a review teaches goes to the owner's notes; a rule it shows is missing comes back here or to AGENTS.md by PR.
