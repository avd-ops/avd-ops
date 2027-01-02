---
title: "0091. Add human-invoked learning-capture skills for avd-assess, avd-benchmark, and avd-swarm"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0091-evidence-and-swarm-learn-skills.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0091-evidence-and-swarm-learn-skills.md
---

# 0091. Add human-invoked learning-capture skills for avd-assess, avd-benchmark, and avd-swarm

Define human-invoked learning-capture skills for `avd-assess`, `avd-benchmark`, and `avd-swarm` plus a 9th read-only `learn` MCP Prompt.

## Context and Problem Statement

Completed benchmark runs and resolved triage incidents lack a governed, human-invoked capture path that preserves ADR 0039, ADR 0059, and protected-path boundaries.

*Renumbered from duplicate `0079` to `0091` on 2027-01-02; `0079` remains AVD threat register and secure defaults.*

Across the active AVD repositories, operators already have automated weekly pin/hygiene reporting in `avd-assess` ([Decision 0039](0039-avd-assess-self-maintenance-loop.md)), `C25` dual-ended benchmark output in `avd-benchmark` ([Decision 0041](0041-platform-agnostic-dual-ended-benchmark.md)), formal validation math in [Decision 0059](0059-formal-validation-mathematics-and-reproducibility.md), and `governance/protected-paths.yml` plus `scripts/check_timelock.py` controls in `avd-swarm`. However, there is no standardized, human-invoked `/learn`-style workflow to distill completed benchmark artifacts, lab findings, resolved triage sessions, or operator corrections into leak-checked, schema-valid PRs — while keeping `gold-standards.yaml`/`baselines.yaml` report-only, keeping `evals/` append-only, preventing cross-repo drift, and routing estate-specific notes strictly to a pinned, verified private companion repository.

## Considered Options

Four options were weighed for capturing benchmark evidence and operational learnings across the active AVD repositories.

- **Option 1 — Co-located human-invoked skills + stdlib preflights + 9th read-only `learn` MCP Prompt (chosen):** Ship `evidence-learn` + stdlib preflight in `avd-assess`, a thin `benchmark-learn` export pointer in `avd-benchmark`, and `swarm-learn` + stdlib preflight + the 9th read-only `learn` MCP Prompt in `avd-swarm` (keeping the 12-tool allowlist frozen).
- **Option 2 — One monolithic cross-repo `learn` skill in `avd-ops`:** Centralizes prose, but duplicates sibling schemas (`C25`, `protected-paths.yml`, `catalog/kql/`) and risks stale cross-repo rules or accidental multi-repo writes.
- **Option 3 — Autonomous LLM self-modification / scheduled optimization loop:** Violates [Decision 0039](0039-avd-assess-self-maintenance-loop.md) and [Decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) (no automated `gold-standards.yaml` promotions or unattended LLM writes before post-Half-B MADR and human sign-off).
- **Option 4 — Expose a mutating `avd_learn_record` MCP tool on `avd-swarm-mcp`:** Breaks the frozen 12-tool positive allowlist and introduces repo/state writes directly inside an external MCP harness boundary ([Decision 0057](0057-m365-copilot-tier1-integration.md)).

### Prior Art and Upstream Validation

Checked `2026-12-29` across `agentskills`, `anthropics`, `modelcontextprotocol`, `microsoft`, `github`, and `avd-ops` KB (`scripts/kb/prior_art.py`). Full record in [learn-skills-prior-art.md](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/sources/learn-skills-prior-art.md).

| Source / Repo | License | Freshness / Spec | Verdict | Impact on Design |
| :--- | :--- | :--- | :--- | :--- |
| `agentskills/agentskills` (`agentskills.io`) | Apache-2.0 | `2026-11-04` | Adopt | Standard `SKILL.md` layout and frontmatter across coding agents |
| `modelcontextprotocol/modelcontextprotocol` | Standard spec reference | `2026-07-28` (`2025-11-25`/`2025-06-18` legacy) | Interop | Wire contract for the 9th read-only `learn` MCP Prompt |
| `nickprignano/2ndbrain` | Apache-2.0 | Adopted in `credits.json` | Adopt | Existing KB format, validators, and `kb-capture` hooks |
| `microsoft/skills` & `microsoft/azure-skills` | MIT | `2026-12-28` / `2026-12-29` | Reference / Interop | Lack `C25` quarantine and `protected-paths.yml` governance |
| `microsoft/SkillOpt` | MIT | `2026-12-29` | Watch / Borrow Pattern | Automated optimization excluded under ADR 0039/0053 |
| `github/awesome-copilot` & `anthropics/claude-plugins-official` | MIT / Apache-2.0 | `2026-12-29` / `2026-12-25` | Borrow Pattern | Repo-hosted `.claude/skills/` packaging conventions |
| `rohitg00/pro-workflow` | No `LICENSE` | `2026-12-27` | Exclude (License) | Excluded; zero code or text copied |

No active permissive upstream combines ADR 0039/0059 `C25`/`source: estate` quarantine and report-only `gold-standards.yaml` gates with `protected-paths.yml` escalation, merge-base append-only `evals/`, pinned `$AVD_PRIVATE_REPO` visibility checks, and kill-switch-enforced MCP Prompts.

## Decision Outcome

Adopt Option 1: co-located human-invoked capture skills with stdlib preflight helpers and a 9th read-only `learn` MCP Prompt.

Why: Placing each skill beside the schemas and CI checks it must satisfy keeps rules single-sourced, preserves hash-bound human-confirmed PR boundaries, prevents cross-repo auto-edits, and lets MCP harnesses return a static capture checklist without adding a single write tool.

1. **Co-located topology:** Place canonical `evidence-learn` + stdlib `scripts/preflight_evidence_learn.py` in `avd-assess`, thin `benchmark-learn` export-handoff pointer in `avd-benchmark` (mirroring only the thin-pointer pattern, verifying `Test-AvdBenchmarkResult`, blocking non-AVD `C25` exports, printing passive `lifecycleAttestation` status), and canonical `swarm-learn` + stdlib `scripts/preflight_swarm_learn.py` in `avd-swarm`. Step 3 adds `mcp_server/**` and `spikes/**` to `governance/protected-paths.yml` (omitted in live `baeb3d68`) before shipping the `learn` prompt.
2. **ADR 0039/0059-aligned `evidence-learn` write boundary:** May draft `evidence/**/*.json` (`C25`, `platform == "avd"`, `source != "estate"`/`"fixture"`, ordered `sampleSessionsBand` enum rank `>= "10-25"` for estate / ADR 0059 stats for lab, recomputed `rawArtifactSha256`, recursive + canonical-hash dedup, Win365 `ExternalAttach` blocked across **all** targets), `observations/*.yaml` (two-PR default-branch SHA pin for `evidenceKind: measured`; no `agrees`/`disagrees` on `gap:`), `gaps/*.md` (retirement needs non-deprecated published `ref:`), own-words `references/*.yaml` (human re-read attestation required for `pin`/`read`/`archive`), and regenerated index/corpus files. `gold-standards.yaml`, `baselines.yaml`, `method.json`, `contracts/fact-register.json`, `endpoints.yaml` (`readAt`), `scripts/**`, `tests/**`, and `.github/**` hard-fail as report-only/read-only until a post-Half-B Optimize MADR.
3. **`protected-paths.yml` & `runbook.py`-aligned `swarm-learn` write boundary:** Uses a CI-generated JSON sidecar of `protected-paths.yml` (no partial YAML parser). Direct safe targets are strictly append-only `evals/` vs. default-branch merge-base (`evals/baselines/**` and `evals/voice/stance_cases.yml` excluded; red-to-green delta required) and **new** `realpath`-confined `runbooks/<known-agent>/<single-segment>.md` (`trigger: {manual: true, runMode: read-only}`, `expect[].onFail: report` default, `tablePlan: analytics` + `maxScanGb` ceiling, `budget.tokensUsd` ceiling, no `proposes:`; existing runbook bodies frozen). Protected paths emit separate flagged local proposals.
4. **Public/private firewall & sole KB sink:** Public operational KB lessons emit allowlisted local `handoff/` stubs targeting **`avd-ops/docs/knowledge/`** only ([Decision 0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md); archived `avd-second-brain` and `avd-ops/brain/knowledge/` are forbidden sinks). Estate-specific notes route strictly to `$AVD_PRIVATE_REPO` only after strict JSON object verification (`nameWithOwner`, `id`, `visibility == "PRIVATE"`, `isFork is False`, `viewerPermission in {"ADMIN","MAINTAIN"}`, `GH_HOST`, `git remote` binding, pre-push re-check). Secrets remain forbidden in both public and private repos.
5. **Frozen 12-tool MCP allowlist + 9th read-only `learn` Prompt:** Add `learn` to `avd-swarm-mcp`'s prompt catalog (`assess`, `deploy`, `triage`, `benchmark`, `optimize`, `redteam`, `cost`, `why`, `learn`; `/halt` excluded), keeping the frozen 12-tool allowlist unchanged (expanded from 11 by `avd_workload_model` per `mcp-server-spec.md` §4). Strict enum/ID args (`lane`, `source_kind`, dot-free `target_id` matching `^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$` rejecting Windows reserved names), static checklist only (`maxBytes` cap, zero unallowlisted repo context), HTTP `403`/`503` kill-switch enforcement on `prompts/get`, `2026-07-28` header/metadata parity, rate limits, Unicode smuggling stripping, and nonce delimiter escaping.
6. **Shared scanner, hash-bound preview & anti-slop gate:** Reuses `avd-ops/scripts/ops/scan_issue_leaks.py` baseline (extended for canonical IPs, FQDNs, resource IDs, tokens, Unicode smuggling/comments/ANSI, and CRLF-normalized `BREAKING:`/`NOT-BREAKING:` token rejection anywhere in PR text). Deterministic preflights are `$0`/offline; skill runs consume host-LLM tokens. `pure-kb-lesson` (`no-eval`) applies strictly to `avd-ops/docs/knowledge/` handoff-only captures with a closed justification enum. All writes require hash-bound preview confirmation (`--confirm-sha256`).

### Consequences

- Good, because each skill validates against its owning repository's live schemas, wording rules, and allowlists without duplicating policy in `avd-ops`.
- Good, because ADR 0039/0059 rigor, `protected-paths.yml` escalation (closing the `mcp_server/**`/`spikes/**` gap), pinned `$AVD_PRIVATE_REPO` verification, and the frozen 12-tool `avd-swarm-mcp` boundary remain intact.
- Good, because cross-lane findings stay visible through allowlisted local `handoff/` stubs without cross-repo auto-edits, remote `gh` writes, or private-data leaks.
- Bad, because rolling out across three sibling repositories requires staged PRs (Step 1 `avd-ops` spec/ADR -> Step 2 `avd-assess` + `avd-benchmark` -> Step 3 `avd-swarm` prereq + skill + prompt).
- Bad, because `swarm-learn` requires a human-reviewed protected-path PR whenever the skill itself, `protected-paths.yml`, or `avd-swarm-mcp`'s prompt catalog changes.

## More Information

Companion technical specification, prior-art record, red-team history, and unchanged family invariants.

- Companion specification (including §8 Red-Team Review History): [docs/learn-skills-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/learn-skills-spec.md).
- Prior-art record: [learn-skills-prior-art.md](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/sources/learn-skills-prior-art.md).
- Knowledge base hub: [AI agents in the AVD repos](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/agents/README.md).
- **Related / unchanged decisions:** [0039](0039-avd-assess-self-maintenance-loop.md) (`avd-assess` bounded maintenance & Optimize deferral), [0041](0041-platform-agnostic-dual-ended-benchmark.md) (dual-ended benchmark `C25`), [0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) (measurement/governance recenter), [0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md) (archived `avd-second-brain`, active KB in `avd-ops`), [0057](0057-m365-copilot-tier1-integration.md) (`avd-swarm-mcp` boundaries), and [0059](0059-formal-validation-mathematics-and-reproducibility.md) (formal validation math & `N = 7` default paired floor).
- **Amended by:** [Decision 0084](0084-consolidate-org-to-three-active-repos-and-archive-vault.md) (relocates `avd-assess`, `avd-benchmark`, and `avd-swarm` into `avd-toolkit` under `standards/`, `benchmark/`, and `workbench/`).
- **Status:** `accepted` (`2026-12-29`; 1 internal 3-lens red-team + 1 cold external Grok review folded in; approved for staged Step 1–3 implementation).
