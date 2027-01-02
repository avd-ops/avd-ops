---
title: "0076. Adopt selective, advisory GitHub Copilot PR review pilot for avd-ops"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0076-automated-github-code-review-pilot.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0076-automated-github-code-review-pilot.md
---

# 0076. Adopt selective, advisory GitHub Copilot PR review pilot for avd-ops

Run a public-repo-only, advisory `@copilot` review pilot on `avd-ops/avd-ops` gated by `scripts/ops/pr_review_gate.py`, keeping deterministic CI and solo-maintainer flow non-blocking.

## Context and Problem Statement

`avd-ops/avd-ops` needs automated second-pair-of-eyes review on high-risk PR diffs without burning Pro+ credits on docs churn or deadlocking a solo maintainer and bot PRs.

The live `avd-ops/avd-ops` `default` branch ruleset (`id: 30248739`, `enforcement: "active"`) enforces `required_approving_review_count: 0` (because a solo maintainer cannot approve their own pull requests), `required_review_thread_resolution: false` (Stage B was live-tested on 2026-12-28 and rolled back to `false` at `2026-12-28T22:23:40.577-06:00` so advisory Copilot comments never lock solo-maintainer merges), `require_extra_approval_for_unattributed_changes: true`, `bypass_actors: []`, and `8` required status checks pinned to GitHub Actions (`integration_id: 15368`, including `gitleaks` and `privacy` added in Stage A). See [outside-agents.md](https://github.com/avd-ops/avd-ops/blob/main/docs/outside-agents.md) for the live baseline, verified Stage A/B sequence, and surgical rollback record.

Native GitHub Copilot Code Review (`@copilot` / `copilot-pull-request-reviewer`) can inspect pull request diffs against `.github/copilot-instructions.md` and `.github/instructions/code-review.instructions.md`. However, turning on blanket repository-wide automatic Copilot reviews would waste Copilot Pro+ monthly credits on routine KB pages, generated site diffs, drafts, and bot dependency PRs, while exposing local operator terminals to unsanitized untrusted review text and risking bot-PR merge deadlocks if thread resolution is enforced prematurely.

## Prior Art and Upstream Validation

Checked GitHub Copilot Code Review controls, GitHub Rulesets API, and existing `avd-ops` hygiene tooling on 2026-12-28 before selecting the pilot design.

| Surface / Tool | License / Scope | Checked | Verdict | Impact on Design |
| :--- | :--- | :--- | :--- | :--- |
| GitHub `@copilot` PR reviewer (`gh pr edit --add-reviewer @copilot`) | GitHub Copilot Pro+ | 2026-12-28 | Adopt (Advisory Pilot) | Triggered selectively via CLI only for high-risk or multi-file non-doc diffs |
| GitHub Branch Rulesets API (`id: 30248739`) | GitHub REST | 2026-12-28 | Interop (Live) | Keep `required_approving_review_count: 0` and Stage A (`8` checks including `gitleaks`/`privacy`); Stage B (`required_review_thread_resolution: true`) live-tested and rolled back to `false` to keep advisory comments non-blocking |
| `scripts/ops/check_hygiene.py` | MIT (`avd-ops`) | 2026-12-28 | Extend | Add `scan_and_redact_untrusted_text` for untrusted review metadata and bodies |
| Local `red-team-workflow` + external Grok review | Internal / External CLI | 2026-12-28 | Keep for Upstreams | External upstream contributions (`Azure/*`) stay off `@copilot` PR requests |

- **Why build `pr_review_gate.py`?** GitHub repository-level automatic Copilot review lacks path-sensitive triggers, generated-doc exclusions, bot-author and duplicate-head suppression, kill-switch guards, and untrusted-text sanitization before rendering findings to an operator terminal.
- **Re-check trigger:** GitHub ruleset native path-filtered Copilot triggers or Pro+ credit-model changes.

## Considered Options

Three options were weighed for integrating automated pull request code review across `avd-ops`.

- **Option A — Status quo or blanket ruleset auto-review:** Either rely purely on manual review and deterministic CI, or enable unconditional Copilot auto-review on every PR. Rejected because manual review can miss subtle `.github/` or script changes, while blanket auto-review burns credits on `docs/knowledge/`, `site/`, drafts, and bot PRs.
- **Option B — Selective, advisory `avd-ops/avd-ops` pilot via `scripts/ops/pr_review_gate.py` (chosen):** Classify committed diffs offline (`classify`), request `@copilot` only on public `avd-ops/avd-ops` human non-draft PRs touching review-sensitive paths or `>= 5` non-Markdown non-generated files (`request`), and triage threads with untrusted-input containment (`triage`).
- **Option C — Immediate 5-repo core + external upstream rollout with blocking approvals:** Enable Copilot reviews across all 5 active core repositories and external upstream PRs with `required_approving_review_count: 1`. Rejected because solo maintainers cannot self-approve, unmeasured multi-repo volume risks monthly credit limits, and external upstream repos use local maintainer review instead.

## Decision Outcome

Chosen option: "Option B — Selective, advisory `avd-ops/avd-ops` pilot via `scripts/ops/pr_review_gate.py`", keeping Copilot advisory-only and preserving zero-approval solo-maintainer merges.

### 1. Pilot Scope and External Upstream Exclusion

- **Single-repo public pilot:** `pr_review_gate.py request` enforces an explicit `--allow-repo` allowlist defaulting strictly to `avd-ops/avd-ops` and checks `gh repo view --json visibility == "PUBLIC"`, refusing private or unlisted targets to protect against private-repo Actions minute and credit pitfalls ([Decision 0026](0026-github-free-limits-and-near-zero-azure-hosting.md)).
- **External upstream exclusion:** PRs targeting external upstream repositories (such as `Azure/*` or third-party OSS) are explicitly excluded from `@copilot` review requests. Those contributions continue to rely on pre-PR local `red-team-workflow` and external Grok reviews before posting upstream.
- **Advisory-only invariant:** `@copilot` never approves PRs, never declares a PR safe to merge, and never waives deterministic CI checks (`test`, `engine`, `SBOM unit tests`, `hygiene`, `gates/*`, `gitleaks`, `privacy`, `kb-validate`, and `tests/site.test.mjs`). Check watching and GraphQL review thread triage report `mergeStateStatus`, check rollup state, and unresolved threads independently.

### 2. Guardrails 5–8 Rationale

- **Guardrail 5 (Cost, Entitlements, and Kill Switches):** Based on Copilot Pro+ assumptions as of December 2026 (`7,000` monthly credits), `recommended_effort: "lite"` emitted by `classify` is **advisory only**—actual review depth is controlled by the maintainer's GitHub account setting. `request` supports immediate halt via `AVD_OPS_PR_REVIEW_GATE_DISABLED=1` or `--disable-flag-file`, skips closed, draft, and bot-authored PRs (`dependabot[bot]`, `avd-ops-release[bot]`, `github-actions[bot]`, `app/*`), and performs best-effort duplicate suppression across pending `reviewRequests` and prior Copilot `reviews` (distinguishing current-head vs. stale-head reviews).
- **Guardrail 6 (Stdlib-Only Portability & Parity):** `scripts/ops/pr_review_gate.py`, `.claude/skills/avd-ops-pr-ship/scripts/pr_preflight.py`, and `.claude/skills/avd-ops-org-cadence/scripts/cadence_snapshot.py` use Python 3.11+ standard library only with explicit `encoding="utf-8"` I/O, matching Cloud Shell and local Windows/Linux terminals without installing third-party packages.
- **Guardrail 7 (KB Capture — Family Decision 0011):** Lessons and ruleset alignment live in this ADR and [outside-agents.md](https://github.com/avd-ops/avd-ops/blob/main/docs/outside-agents.md), following the capture loop in [curation.md](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/curation.md) and [the 2ndbrain spec](https://github.com/avd-ops/avd-ops/blob/main/docs/2ndbrain/SPEC.md#3-keeping-a-kb-current).
- **Guardrail 8 (Centralize First — [Decision 0046](0046-centralized-script-and-report-guardrails.md)):** Review path classification, bot/Copilot identity helpers, and `scan_and_redact_untrusted_text` in `scripts/ops/check_hygiene.py` live once in `avd-ops` before any multi-repo adoption across the five-repo core ([Decision 0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md), [Decision 0071](0071-org-repo-lifecycle-and-supersession-enforcement.md)).

### 3. Five-Repo Credit Budget Formula (Pre-Expansion Gate)

Before expanding `request` beyond `avd-ops/avd-ops` to the remaining active core repos (`avd-assess`, `avd-current-state`, `avd-benchmark`, `avd-swarm`), measure actual pilot burn against the portfolio credit formula:

> `Monthly_Credits = sum_{r in 5_core_repos}(Human_Open_PRs_per_Month(r) * Sensitive_Trigger_Rate(r) * Avg_Credits_per_Review) * Safety_Multiplier`

As a December 2026 baseline planning estimate, roughly **42 `Lite` reviews/month** is an **average estimate** across expected pilot volume—not a hard entitlement ceiling or guaranteed flat price. Expansion requires pilot metrics showing comfortable headroom below the monthly allowance (`7,000` Pro+ credits shared across IDE/CLI/review usage).

### 4. Untrusted-Input Containment and Operator Tooling

- `scripts/ops/pr_review_gate.py triage` treats all GitHub PR review fields (`body`, `path`, `author.login`, `url`, `authorAssociation`) as untrusted external input: it parses JSON strictly in Python, scans and redacts bidi/invisible/tag/control sequences and hidden comment directives via `check_hygiene.scan_and_redact_untrusted_text`, neutralizes triple-backtick fences (```` ```suggestion ```` -> `'''`), truncates on valid UTF-8 character boundaries (`<= 500` bytes), and frames excerpts inside a per-run CSPRNG nonce (`<<<UNTRUSTED_PR_REVIEW_DATA_<hex> ... >>>`).
- `scripts/ops/pr_review_gate.py resolve` verifies live `PullRequestReviewThread` repository ownership (`node.pullRequest.repository.nameWithOwner == --repo`) before wrapping optional `addPullRequestReviewThreadReply` and `resolveReviewThread` GraphQL mutations using `-f` string arguments (allowlist- and `PRRT_`-validated, fail-closed on reply errors); `SENSITIVE_PATH_PATTERNS` keeps root guardrail docs (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `docs/guardrails.md`, `docs/outside-agents.md`) sensitive while scoping `.claude/` and `.agents/` to executable scripts and JSON configs (excluding pure Markdown skill edits).
- `pr_preflight.py` calls `classify` on the committed `base...HEAD` diff for `--json` (`reviewGate`) and 1-line text logging without altering `detect_changed_files()` or preflight exit codes.
- `cadence_snapshot.py --online` surfaces stalled open PRs (`autoMergeRequest` set or unresolved threads) via one batched aliased GraphQL query, issuing zero extra calls when `open_prs_human + open_prs_bot == 0`.

### 5. Pilot Exit Criteria and Staged Ruleset Execution

Stage A (`8` required status checks pinned to `integration_id: 15368`) is active, Stage B (`required_review_thread_resolution: true`) was **live-tested on 2026-12-28 and surgically rolled back to `required_review_thread_resolution: false`** (`updated_at: 2026-12-28T22:23:40.577-06:00`), and personal GitHub Copilot automatic PR review / `Review new pushes` are set to `OFF` so `pr_review_gate.py` is the sole selective trigger. `gh_org_audit.py --online` confirmed clean ruleset compliance (reporting only the expected `info` finding on `required_approving_review_count=0`), and `blog-digest.yml` App-token minting and automatic required-check triggering are **live-verified**. Live `@copilot` PR review requests proceed as follows:

1. **Completed & Live-Verified Gates:**
   - PR 1 (`pr_review_gate.py`, hygiene redaction, skill wiring, ADR 0076) and PR 2 (`dependabot-auto-merge.yml` hardening, `blog-digest.yml` App-token wiring, `gh_org_audit.py` deep ruleset & AST `pull_request_target` checks) merged on `main`.
   - **Stage A (live, verified 2026-12-28):** Added `gitleaks` and `privacy` (each pinned to `integration_id: 15368`) to `required_status_checks` (8 checks total) while keeping `required_review_thread_resolution: false`.
   - **Stage B (live-tested 2026-12-28, rolled back to `false`):** Flipped `required_review_thread_resolution: true` while preserving all 8 Stage A checks, `require_extra_approval_for_unattributed_changes: true`, `required_approving_review_count: 0`, `bypass_actors: []`, and `enforcement: "active"`. Live pilot PRs (`#531`, `#535`) showed asynchronous push-triggered Copilot reviews locking Merge after CI completed.
   - **Surgical Rollback B (active steady-state, verified `2026-12-28T22:23:40.577-06:00`):** `PUT` flipping `required_review_thread_resolution: false` independently while preserving all 8 required status checks (`gitleaks` and `privacy` pinned to `integration_id: 15368`), `require_extra_approval_for_unattributed_changes: true`, `required_approving_review_count: 0`, and `bypass_actors: []`; personal GitHub Copilot automatic PR review and `Review new pushes` were also turned `OFF` so `pr_review_gate.py` is the sole selective trigger.
   - **`blog-digest.yml` App-token verification (live, verified 2026-12-29):** After PR `#533` added `node scripts/site/build-agent-readiness.mjs` and staged its outputs, `workflow_dispatch` run `52440276861` (`2026-12-29T03:21:26Z`) succeeded in 41s, minted the `avd-ops-release` App token (`RELEASE_APP_ID` / `RELEASE_APP_PRIVATE_KEY`), and opened PR `#534` (`blog/weekly-2026-12-28`, `app/avd-ops-release`), where all 8 required checks (including `gitleaks` and `privacy`) auto-triggered and passed (`mergeStateStatus: CLEAN`, merged).
   - **Pilot calibration (`2027-01-02`, opt-in default):** High repository PR velocity caused the initial broad path globs (`scripts/**`, `tests/**`, `.github/**`, `site/assets/**`, `site/data/standards/**`) and the `>= 5` file volume trigger to request `@copilot` on routine pin bumps, snapshot syncs, math/sizing updates, and test edits. `pr_review_gate.py classify` now narrows `SENSITIVE_PATH_PATTERNS` to trust-boundary, execution, and supply-chain paths, drops the `>= 5` file volume trigger, expands `GENERATED_EXCLUDED_PATTERNS` (`site/data/standards/**`, `site/data/library.json`, `site/data/agent-readiness.json`, `site/data/*.lock.json`, `site/.well-known/**`), and defaults to opt-in mode (`review_mode: "opt-in"`, `request_copilot_review: false`, `review_recommended: true|false`). Explicit opt-in remains available via `pr_review_gate.py request` or `--auto-request` / `AVD_OPS_PR_REVIEW_GATE_AUTO=1`. `triage` and `resolve` remain active on every PR for deterministic CI check watching and sanitized thread triage (including GHAS code-scanning reviews).
2. **Remaining Gated Items:**
   - **Account UI billing and effort guardrails:** Keep personal automatic Copilot PR review and `Review new pushes = OFF` (confirmed 2026-12-28) alongside `$0` overage cap and `Lite` effort before dispatching high-volume `@copilot` requests.
   - **Pre-expansion metric gate:** Confirm observed review volume and false-positive rate satisfy the 5-repo budget formula before expanding `pr_review_gate.py request` beyond `avd-ops/avd-ops`.

## Consequences

This pilot adds targeted, sanitized AI review signal on high-risk diffs while protecting solo-maintainer velocity, CI determinism, and monthly credit budgets.

- Good, because `classify` excludes docs/generated churn and keeps routine KB/blog PRs fast and zero-credit.
- Good, because `request` fails closed on non-public repos, unknown repos, drafts, bots, duplicate heads, and kill switches.
- Good, because `triage` sanitizes all external review metadata before any operator or coding agent inspects it.
- Bad, because late Copilot reviews arriving after the bounded 135-second poll window may appear after initial CI completion.
- Bad, because best-effort duplicate suppression cannot eliminate concurrent UI + CLI review races, and `recommended_effort` remains advisory.

## More Information

Related decisions, release standards, and operational guidance for outside coding agents.

- Related decisions: [0026](0026-github-free-limits-and-near-zero-azure-hosting.md), [0029](0029-platform-release-standard.md), [0046](0046-centralized-script-and-report-guardrails.md), [0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md), [0071](0071-org-repo-lifecycle-and-supersession-enforcement.md).
- Knowledge capture & curation policy: [curation.md](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/curation.md).
- Live ruleset baseline, staged ruleset commands, and bot-PR recovery runbook: [outside-agents.md](https://github.com/avd-ops/avd-ops/blob/main/docs/outside-agents.md).
