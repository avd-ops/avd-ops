---
title: "0073. Rename avd-buddy to AVD Assistant and collapse modes into adaptive stances"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0073-adaptive-avd-assistant-and-rename.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0073-adaptive-avd-assistant-and-rename.md
---

# 0073. Rename avd-buddy to AVD Assistant and collapse modes into adaptive stances

Rename user-facing `avd-buddy` references to **AVD Assistant** (Chief of Staff role), collapse 4 manual modes into 3 deterministic adaptive stances, and lock `light` dry wit as the signature UX flavor.

## Context and Problem Statement

Four manual assistant modes (`chief_of_staff`, `red_team`, `guru`, `buddy`) made operators pick a persona upfront and split tone from safety posture.

In early prototypes across `avd-swarm/buddy/` and `avd-swarm/remediate/`, users chose between `chief_of_staff`, `red_team`, `guru`, and `buddy` via `<details id="mode-pill-wrap">` (`buddy/app/index.html`) or `.mode-chip` (`remediate/site/portal/index.html`). Mixing persona selection with safety posture forced unnecessary decisions, allowed manual downgrades on sensitive turns, and left `avd-buddy` naming across user-facing screens even after [decision 0055](0055-avd-workbench-single-pane-of-glass.md) established **AVD Workbench**.

A Phase 0 prior-art gate (`checked: 2026-12-28`) refreshed stale voice and app records (`2026-10-17` / `2026-10-20`, `> 68` days old) across vendor docs and permissive open-source repositories:

| Source | License / Type | Reusable Pattern | Verdict |
|---|---|---|---|
| Azure Copilot & `microsoft/azure-skills` | MIT / Vendor docs | Single assistant front door routing implicitly to domain skills; no persona picker | Borrow pattern |
| Azure SRE Agent (`run-modes` & response plans) | Vendor docs | Separates governance/safety posture from task/subagent routing | Borrow pattern |
| `microsoft/agent-framework` (`HandoffBuilder`) | MIT | Implicit multi-agent handoff behind one front door | Borrow pattern + interop |
| Microsoft Copilot ISV UX Guidance | Vendor docs | "Implicit by default, explicit on demand" voice, contextual chips, 1-click override | Borrow pattern |
| `openai/openai-agents-python` | MIT | Structured handoffs and tool-less synthesis boundaries | Borrow pattern |
| `ag-ui-protocol/ag-ui`, `CopilotKit/CopilotKit` | MIT | Retroactive stance/state badges and contextual override chips | Borrow pattern |
| `modelcontextprotocol/ext-apps` | Apache-2.0 / MIT (docs CC-BY-4.0) | Sandboxed `ui://` MCP Apps interop | Interop only |
| `HolmesGPT/holmesgpt` | Apache-2.0 | Read-only diagnostic investigation flows | Borrow pattern |
| `microsoft/magentic-ui`, `microsoft/agent-governance-toolkit` | MIT | Human-in-the-loop oversight and action gating | Borrow pattern |

**Stop-gate verdict (`< 80%` overlap): Borrow Pattern + Interop.** None of the surveyed frameworks satisfy [decision 0055](0055-avd-workbench-single-pane-of-glass.md)'s zero-build + SHA-384 SRI + CSP Level 3 (`require-trusted-types-for 'script'`, `<= 80 KB` gz JS) + 0-token Stage 0-2 deterministic router + `F1`/`F4`/`F5` + `$0` offline Tier 0/1 parity.

## Considered Options

Three options were weighed for assistant naming, mode selection, and voice governance.

- **Keep 4 manual modes and `avd-buddy` brand:** Zero migration work, but keeps manual persona friction, persona/safety coupling, and stale brand naming.
- **Let the LLM pick its own mode and tone per turn:** Feels adaptive, but spends tokens before routing, violates deterministic-first governance, and allows prompt injection to downgrade safety posture.
- **Rename to AVD Assistant + 3 deterministic adaptive stances + locked `light` dry wit (chosen):** Deterministic code picks `brief`, `challenge`, or `explain`, displays a retroactive stance pill with 1-click pivot chips, keeps `light` dry wit quarantined on routine turns, and freezes internal infra paths.

## Decision Outcome

Adopt **AVD Assistant** (Chief of Staff role) with 3 code-selected adaptive stances (`brief`, `challenge`, `explain`), locked `light` dry wit, canonical `F4` span redaction, and Group B Stage 3 unfreeze gates.

### 1. Naming, Scope, and Frozen Infrastructure Paths

1. **User-facing brand (locked):** Product = **AVD Workbench**; Assistant = **AVD Assistant** (inside the Workbench UI: **Assistant**); stated default operational role = **Chief of Staff** (*"AVD Assistant — your AVD Workbench Chief of Staff"*).
2. **Frozen internal paths ([decision 0055](0055-avd-workbench-single-pane-of-glass.md) §1.1):** Keep `avd-swarm/buddy/`, `templates/buddy/main.bicep`, `ghcr.io/avd-ops/avd-buddy`, `.github/workflows/buddy-image.yml`, `governance/buddy-voice.yml`, and `BUDDY_*` env vars unchanged until post-cutover.
3. **Canonical icon path:** Replace dead `docs/assistant-spec.md` reference `assets/assistant/avd-assistant-icon.svg` with existing `assets/assistant/svg/icon-mark-transparent.svg` (chat avatar: `assets/assistant/svg/avatar-chat.svg`; folded `remediate/` copy: `remediate/site/assets/brand/avd-assistant-icon.svg`).
4. **Cleanup scope:** Update `docs/assistant-spec.md` (including dead `governance/assistant-voice.yml` references), `docs/workbench-spec.md`, `docs/buddy-app.md`, `docs/buddy-voice.md`, `adapters/m365-copilot/declarativeAgent.json`, `buddy/app/app.js`, `remediate/`, and `avd-ops` `brain/sources/terms.json` (moving `"avd-buddy"` to `avoid` with frozen-infra exceptions; no blocking CI gate on `terms.json`).

### 2. Adaptive Stances, Signature UX Flavor, and `F4` Remediation

#### Axis A — Deterministic Task Stances (Zero Upfront Dropdown)

Replace manual mode pickers (`<details id="mode-pill-wrap">` in `buddy/app/index.html` and `.mode-chip` in `remediate/site/portal/index.html`) with a subtle retroactive stance pill (**Brief** · **Review** · **Deep dive**) and 1-click pivot chips (*"Challenge this"*, *"Explain why"*, *"Back to priorities"*). Migrate `localStorage["avd-buddy-settings"].assistantMode` gracefully on load.

Deterministic precedence order (code-selected before any model call):

1. **Step 1 — Server-locked `challenge` (`stanceSource: "server-lock"`):** Lock `challenge` on **any** persisted server-derived `hard_steady_events` entry (`plan-shown`, `destructive-step`, `data-loss-risk`, `gate-refused`, `security-finding`, `kill-switch`), regardless of whether the client sends `planId`. Populate `pending_plans_count` from the Plan Store, and make `/halt` mutate server `switch_position` (not only local event labels).
2. **Step 2 — Exact standalone slash command, pivot chip, or allowlisted deprecated `mode` alias:** Parse exact standalone slash-command grammar (`/redteam`, `/why`, `/triage`, `/assess`, `/deploy`, `/benchmark`, `/optimize`, `/cost`, `/halt`), 1-click chip override, or strictly allowlisted deprecated `"mode"` aliases (`chief_of_staff`/`buddy` -> `brief`, `red_team` -> `challenge`, `guru` -> `explain`). Default omitted `"mode"` on `POST /api/turns` to `"brief"` (never `"buddy"`). **Priority 2 and legacy aliases may never downgrade a Step 1 server-locked `challenge` turn.**
3. **Step 3 — Untrusted client `activeArtifact` hint (`stanceSource: "artifact-hint"`):** Treat `activeArtifact` tab focus strictly as a client hint (never "server context"). It may hint `challenge` on `plan-gate` or `explain` on `evidence` when unlocked, and never escalates compute tier.
4. **Step 4 — Whole-word regex keywords (`stanceSource: "keyword"`):** Match whole-word regex patterns with deterministic tie-breaking (`challenge` > `explain` > `brief`), gated by runtime flag `AVD_ADAPTIVE_STANCES` (default `'1'`). Provide an FTS5 fallback when `challenge` has no open server-side plan (avoiding `audit_plan_static(None)` with `checksRun: 0`), a `brief` triage-vs-FTS5 discriminator, canonical `modeBlock.kind` (`brief` | `challenge` | `explain`), and `[stance]` tags in `build_stage3_window()`.

#### Axis B — Signature UX Flavor (`light` Dry Wit + `F16` Quarantine)

- **Signature `avd-ops` UX flavor:** Lock `light` calm-register dry wit (`scripts/voice_check.py`) on routine `brief` and `explain` turns free of stress signals. Every `challenge` turn and every hard-steady event (`plan-shown`, `destructive-step`, `data-loss-risk`, `gate-refused`, `security-finding`, `kill-switch`) forces `hard-steady` and suppresses `aside` unconditionally. Reconciling earlier drafts: `soft-steady` turns and `challenge` turns emit **no** `aside` (`light` routine turns only).
- **Quarantine invariants (`F16`):** `<= 140` chars, max 1 sentence, English-only, max 1-in-3 replies (`replies_since_aside >= 2`), `humor_setting == "light"` opt-out, zero emoji (including BMP `0x2190-0x25FF` and keycaps `0x20E3`), zero digits/links/bare domains/backticks/GUIDs (hyphenated or 32-hex)/case-insensitive `/subscriptions/` paths/estate names, and excluded from Stage 3 window and Web Speech API read-aloud (`buildSpokenText`/`speakTurn`). Expand `stress_words` with `error`, `fail`, `incident`, `breach`, `alert`, `quarantine`, `denied`, `0x0000052e`, and `0xc0000022`. Replace the hardcoded 5-item Contoso `estate_names` list with names from the loaded estate snapshot.
- **Server vs. `?sim=1` `canShowAside()` split:** The server (`scripts/voice_check.py`) enforces the full `governance/buddy-voice.yml` policy (banned topics, `replies_since_aside`, language, estate names). Client `canShowAside()` checks stance, humor setting, hard-steady, length, 1-sentence, and no digits/links/backticks/GUIDs/resource-IDs without shipping estate names into public JS. Add `stance`/`stanceSource` to `PRESET_TURNS` and update `repliesSinceAside` on preset clicks.
- **Append-only eval compatibility:** Preserve `evals/voice/cases.yml` `v01`-`v24` unmodified via an explicit compatibility rule: when legacy `assistant_mode in ("chief_of_staff", "red_team", "guru")` is passed explicitly without canonical `stance`, `aside_allowed()` returns `False` so `v22` and `v24` remain green. Append `v25+` canonical `stance` cases to `evals/voice/cases.yml`.

#### Canonical `F4` Verdict-Phrase Remediation (Span Redaction)

- **Action:** Replace matched verdict spans with `[verdict-withheld]` and append the non-approval reminder once per affected reply (matching `mcp_server/avd_swarm_mcp/egress.py`).
- **Narrowed `"safe"` phrases:** Narrow standalone `"safe"` to approval-verdict phrases (`"safe to approve"`, `"is safe"`, `"looks safe"`, `"safe to proceed"`, `"safe to run"`, `"safe to deploy"`), alongside `"approved"`, `"approve it"`, `"ok to approve"`, `"no issues"`, `"looks good"`, `"go ahead"`, and `"no significant risks"`, so `"Safe first step"` / `"Safe next step"` never collide.
- **Normalization:** Apply NFKC -> strip Unicode `Cf`/`Mn` (zero-width/format and combining marks) -> fold Cyrillic/Greek confusables -> collapse Unicode whitespace/hyphens/punctuation -> case-fold before matching.
- **Live-path wiring:** Update `poll_turn()` in `buddy/server.py` to pass stored `stance` and `server_events=self._server_events()` to `_apply_voice_check()`, run `get_verdict_findings()` + span redaction, and emit `'spend-alert'` (not `'spend-cap'`). Sync `remediate/site/portal/remediate-core.js` phrases and normalization with `governance/buddy-voice.yml`.

### 3. Group A Phase 1 Controls & Group B Stage 3 Unfreeze Gates

#### 3.1 Zero-RBAC UI Isolation & Compute-Tier Guardrails (Group A)

- **Zero-RBAC `buddy/server.py`:** Keep `buddy/server.py` strictly free of `Ledger` and `TableStore` imports (`templates/buddy/main.bicep` holds zero Azure RBAC roles). Execute `Ledger.reserve_simultaneous()` / `settle_reservation()` exclusively inside `agent_api`'s gateway and return balances for UI display. Include the UTC day in any cached spend key.
- **Mandatory `idempotencyKey` & `F5` gate:** Require a non-empty `idempotencyKey` on **all** `POST /api/turns` calls regardless of whether `"mode"` is supplied. Gate Stage 3 unconditionally on `if self.sim_mode or not self.agent_api_url or not synthesize:` plus non-empty Stage 2 retrieval (`F5`).
- **No silent `deep` escalation:** Default untrusted Level 4 keywords, client chips/artifact hints, and deprecated `"mode"` aliases to **`fast`** (`$1.40/day`, `max_tokens=400`, `effort=low`). Use **`deep`** (`$1.00/day`, `max_tokens=1000`, `effort=medium`) only on server-verified context (existing server-side `planId` for `challenge` or non-empty Stage 2 FTS5 hit for `explain`) or explicit operator opt-in displaying tier + estimated cost. Recursively, case-insensitively reject HTTP `400` on `model`, `effort`, `compute_tier`, `computeTier`, `maxTokens`, `identity`, `tools`, and unknown keys.
- **Cross-repo `remediate/` & CI guards:** Add `Origin` and `X-AVD-CSRF` headers on `remediate/scripts/server.mjs` `callAvdAssistant` forwards, harden `assertRedactedForExternal()` (`/subscriptions/`, SAS, API keys, tenant domains), validate `stance`/`stanceSource`, enforce C24 plan `challenge` lock, and validate optional redacted `context` in `buddy/server.py`. Add `buddy/**` and `scripts/voice_check.py` to `governance/protected-paths.yml`, and add `governance/model-prices.yml` and `governance/answers.yml` to `.github/workflows/buddy-image.yml` `paths` triggers.

#### 3.2 Falsifiable Rollback Criteria & Runtime Flag

- **Golden stance dataset:** Maintain `evals/voice/stance_cases.yml` (`N >= 30` labeled cases covering `brief`, `challenge`, `explain`, server-lock non-downgrade, slash commands, and rollback mode).
- **Acceptance & rollback triggers:** Require per-stance precision and recall `>= 0.90`, with **`0%` tolerance** for `challenge` false negatives on active-plan, destructive, or hard-steady turns.
- **Runtime fallback:** Setting `AVD_ADAPTIVE_STANCES=0` falls back to slash-only routing without code revert or image rebuild while keeping **Step 1 server-locked `challenge` active**.

#### 3.3 Tier 2 Hosted Stage 3 / `agent_api` Unfreeze Prerequisites (Group B)

Do **not** enable hosted Stage 3 synthesis (`AGENT_API_URL` live LLM calls) until all Group B items below close in a dedicated Tier 2 PR:

1. **`agent_api` `/ask` hardening (or `/synthesize`):** Enforce `PROMPT_SHIELDS_MODE == 'enforce'` + `CONTENT_SAFETY_ENDPOINT`, honor `tools="none"`, `max_tokens` (`400`/`1000`), `effort` (`low`/`medium`), and `window`, omit `HANDOFF_TOOLS`, ignore caller `model`/`maxTokens`/`identity`, omit `cache_control` (`prompt_caching: false`), wire `F0MonthlyBudget` (`secops_triage_reserved_f0=1500`) + `Ledger.reserve_simultaneous()`, and flip `spikes/s1a/infra/main.bicep` defaults to `promptShields=true`, `promptShieldsMode='enforce'`, `external=false`.
2. **Externalized state across replicas:** Persist `turns`, `idempotency_turns`, spend totals, reservations, `switch_position`, `_trip_timestamps`, `replies_since_aside`, and `F0MonthlyBudget` in Azure Table Storage inside `agent_api`; until then pin `buddy` `maxReplicas: 1` and disclose cold-restart resets.
3. **`Ledger` RowKey, isolation & cutover:** Hash verified Entra `oid` into `optier-{sha256(oid)[:16]}-{tier}-{day}`, filter pending reservations by `(operator_id, tier, day)`, include `operator_total_usd` in `bindingRemainingUsd` (and `/cost`), rename `SimultaneousCaps` fields explicitly, define `workbench_fanout` (`$0.50/day`) accounting, and add atomic same-day `opmode-` -> `optier-` UTC rollover.
4. **Provider-keyed `compute_tiers` & fallback safety:** Replace single `model_id` with provider-keyed maps (`providers.anthropic`, `providers.azure-openai`), disable upward cost fallback on `fast`, retain worst-case holds on ambiguous timeouts/5xx, and populate/gate `foundry` rows in `governance/model-prices.yml`.
5. **Price freshness TTL enforcement:** Refresh expired `governance/model-prices.yml` `read:` dates (`anthropic: 2026-10-06`, `azure-openai: 2026-11-08` vs. `30`-day TTL) and fail closed in `gateway/avd_gateway/prices.py` when expired.
6. **`AVD_LEARN_SEARCH`, `href` allowlisting & 64-hex `planHash`:** Default `AVD_LEARN_SEARCH='0'`, strengthen `redact_query_for_learn()` with `transcript_store.redact_text()` + domain/UNC/SAS/secret stripping, enforce `https://learn.microsoft.com/` and `app.js` anchor `href` allowlisting, and store/display full 64-hex SHA-256 `planHash` across hosted flows.
7. **Window scanning & `F0` chunk counting:** Scan every `window` entry via `scan_result()` in enforce mode with a total char cap across `window + question`, change `[mode]` -> `[stance]` in `build_stage3_window()`, and count `F0MonthlyBudget` using `Shield.chunk()` record counts (fixing the 10-14% undercount).
8. **Multi-operator ownership checks:** Store `operatorOid` on every turn, enforce `principal['oid']` ownership on `/api/turns/{id}`, `/api/transcripts/export`, and `/api/feedback`, and propagate signed operator identity to `agent_api`.
9. **Budget & standing-cost alignment:** Align `TOKEN_SPEND_CAP_USD=5.00` across Bicep, `server.py`, `fixtures.js`, and `gateway.yml`, add `contactGroups` + forecasted alert to `assistantBudget`, and expand `docs/standing-cost-ledger.json` for companion ACA apps, `maxReplicas: 2`, and Table Storage.
10. **`/cost` binding ceiling:** Display the binding remaining balance across all simultaneous ceilings returned by `agent_api`.

### 4. Verification Commands

- **`avd-ops`:** `node scripts/site/build-credits.mjs`, `py -3 scripts/kb/build.py`, `node scripts/site/build-docs.mjs`, `py -3 scripts/kb/validate.py`, `py -3 -m unittest discover -s scripts/kb`, `node --test "tests/*.test.mjs"`.
- **`avd-swarm` (Phase 1 offline):** `py -3 -m unittest discover -s scripts/tests`, `py -3 scripts/agentops_eval.py eval run --baseline evals/baselines/latest.json`, `py -3 scripts/agentops_eval.py doctor --evidence-pack`, `py -3 buddy/build_artifacts.py --verify`, `node --test` in `remediate/`, SHA-384 SRI verification, and `<= 80 KB` gz JS budget check (`test_workbench_phase1.py`).

### Consequences

- Good, because operators stop picking manual personas while server-locked `challenge` posture prevents prompt or client downgrades on sensitive turns.
- Good, because `light` dry wit becomes the signature `avd-ops` UX flavor while staying quarantined away from plans, approvals, security findings, and `challenge` turns.
- Good, because `buddy/` stays zero-RBAC and Stage 3 hosted unfreeze prerequisites are recorded explicitly in §3.3 without blocking `$0` offline Phase 1 delivery.
- Bad, because `avd-swarm` must maintain legacy `"mode"` alias compatibility and `evals/voice/cases.yml` `v21`-`v24` compatibility rules until the deprecation window closes.

## More Information

Companion ADRs and specifications governing AVD Workbench and AVD Assistant.

- Amends user-facing naming and mode selection in [decision 0025](0025-unify-remediate-and-swarm-assistants.md) and [decision 0055](0055-avd-workbench-single-pane-of-glass.md).
- Related decisions: [decision 0047](0047-defensible-avd-architecture-and-preauthorized-l1-containment.md), [decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md), [decision 0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md), [decision 0057](0057-m365-copilot-tier1-integration.md), and [decision 0064](0064-federalavd-paste-back-deploy-stepper.md).
- Repo specs in `avd-ops/avd-swarm`: `docs/assistant-spec.md`, `docs/workbench-spec.md`, `docs/buddy-app.md`, `docs/buddy-voice.md`.
