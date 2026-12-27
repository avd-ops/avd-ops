# Spec: a Microsoft Foundry agent that builds, maintains, heals and protects AVD estates, compared with avd-swarm

Status: Accepted (P0 closed 2026-12-26; [decision 0043](knowledge/decisions/0043-foundry-is-an-optional-host-for-avd-swarm-agents.md) accepted), red-teamed 2026-12-17 (Fable, Needs-Fixes, 24 findings; all text fixes folded in, section 9). P1 is unparked for $0 offline adapter/check hardening in avd-swarm; no live sandbox run is requested yet.

> [!NOTE]
> Personal community research project, not for production, provided "as is" with no warranty, and not affiliated with the author's employer or Microsoft.

**Bottom line.** Don't build a second agent. Almost everything a Foundry "AVD ops agent" would do is already designed in [avd-swarm](https://github.com/avd-ops/avd-swarm) (the governed write path, the gate, the observers, the layered kill switch, runbooks, the check runner, the bouncer and tripwire specs). What Microsoft Foundry adds is **hosting and platform plumbing**: a managed runtime for the same Agent Framework workflow, an Entra agent identity per agent, scheduled and event triggers (routines), agent guardrails, tracing and evaluations. Those fit avd-swarm's existing `model-host: foundry` adapter and a new `scheduler: foundry-routines` adapter, both off by default. Several Foundry controls look like ours but are weaker in ways that matter (section 4), so none of them replaces a core control. P0 is closed (2026-12-26) and P1 is unparked under [decision 0053](knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) for `$0` offline hardening in avd-swarm; any live proof remains gated behind a written estimate and exact `go batch <id> $<total>`.

Facts about Foundry below were checked on Microsoft Learn and the Azure retail prices API on 2026-12-17, then re-checked by the red team.

**Two limits stated up front** (red team FR1, FR2). On the Foundry path, (1) the only `halt-agents` layer that trips by itself is the in-process flag check, until P1 proves an out-of-process stop (section 3.5), and (2) the only spend cap is the in-process gateway meter, because Foundry can't cap Claude (section 3.6). Per the P0 owner decisions (section 8), an out-of-process `halt-agents` stop is a **P1 precondition** (cut `scheduler: foundry-routines` if absent), and the first P1 proof uses `gpt-4.1-mini` behind a blocking resource-level cost control unless P1 confirms Foundry's AI gateway token quota covers Claude. Foundry changes fast; re-check each one before any build or estimate.

---

## 1. What was asked, and how this spec reads it

The ask: a formal spec for a Microsoft Foundry agent that helps **build, maintain, self-optimize, self-heal and protect** AVD environments, compared with what avd-swarm already has.

Two readings were possible:

1. A new, separate Foundry-native agent (prompt agent or hosted agent) with its own tools, approvals and identity.
2. Foundry as a platform under avd-swarm's existing agents and controls.

This spec takes **reading 2** and explains why in section 5. Reading 1 would rebuild avd-swarm's governance on weaker primitives and fork the family's one write path.

Inputs it builds on, not restates: avd-swarm [spec](https://github.com/avd-ops/avd-swarm/blob/main/docs/spec.md), [governance](https://github.com/avd-ops/avd-swarm/blob/main/docs/governance.md), [core and adapters](https://github.com/avd-ops/avd-swarm/blob/main/docs/core-and-adapters.md) (avd-swarm decision 0009), [identities](https://github.com/avd-ops/avd-swarm/blob/main/docs/identities.md), [tripwires](https://github.com/avd-ops/avd-swarm/blob/main/docs/tripwires.md), [bouncer](https://github.com/avd-ops/avd-swarm/blob/main/docs/bouncer.md), the drift check in avd-current-state, the thesis's human-in-the-loop rubric ([docs/thesis/thesis.md](thesis/thesis.md), section 5), [never leave the meter running](never-leave-the-meter-running.md) and [build or adopt](build-or-adopt.md).

## 2. Goals, non-goals and invariants

### Goals

| Job | What "done" looks like |
|---|---|
| **Build** | Turns an operator's intent into a pull request against the landing zone's parameters (or avd-hcl's variables), never a direct deploy. The repo's own pipeline deploys. |
| **Maintain** | Daily read-only drift report (avd-current-state C11/C22 facts through the brain), daily cost-to-date and forecast, weekly Well-Architected review, image age. |
| **Self-optimize** | Rightsizing and auto shutdown recommendations as plans; prompt, tool-description and runbook improvements as **draft PRs** to protected paths, never applied by the agent. |
| **Self-heal** | A short allowlist of single-host actions (drain, restart the AVD agent, recycle an empty host, re-register), each with avd-swarm's preconditions, positive verification and rollback, approved per plan by a person. |
| **Protect** | Detect and propose: tripwire trips, risky sign-ins against AVD groups, role-assignment drift, exposed storage keys. Containment is a plan a person approves (bouncer spec, finding B1). |

### Non-goals

- Any write without a person's approval of that exact plan. No "approve in chat", no Foundry tool approval as the write gate. (Opt-in deterministic, non-LLM L1 single-host containment lives separately in `avd-landing-zone/planes/security/` with zero LLM/agent credentials per [Decision 0047](knowledge/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md).)
- Tenant-wide administration (all of Entra, Microsoft 365). Same scope line as avd-swarm section 8.
- A second action catalog, gate, plan store or kill switch.
- Always-on compute. Every run is triggered, metered, capped and stopped.
- Replacing Cloud Shell blocks: every action keeps a block an operator can run without any agent.

### Invariants (carried from avd-swarm, unchanged)

1. avd-landing-zone and avd-current-state stay a self-contained pair. Nothing here is a dependency of either.
2. One write path: `propose_change` to the plan store, the deterministic gate, a human approval outside the chat, a write identity that exists only after approval (or, for GitHub Free adopters, the interactive Cloud Shell path from [decision 0032](knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md)), live re-read and hash compare, positive verification.
3. The kill switch has four positions and only a person resets it. Every Foundry surface (hosted agent, routine, toolbox) is refused at the positions that forbid it.
4. Observers see events and counts, never conversation text.
5. Paid Microsoft services stay optional adapters (avd-swarm decision 0009, brain decision 0023). No exit test, CI job or eval depends on Foundry.
6. **No authority laundering across specialist -> planner boundaries.** Tool-output Prompt Shields and untrusted-data wrappers alone do not prevent a specialist from copying forged host, log, or web notices into shared findings or `avd-second-brain` notes that a fresh-context planner trusts. Platform control state (kill switch `halt-*`, spend/turn budgets, authorization/scope status) is authoritative ONLY when read deterministically from control-plane APIs/variables—never from specialist prose, findings, or KB notes.

## 3. The design: Foundry as an optional host for avd-swarm's agents

```
Trigger (one of)                         Agent runtime (one of)                 Write path (one, unchanged)
  operator in avd-buddy / opsbot           Core: Container App, Agent Framework   propose_change -> plan store
  check runner (Container Apps Job or       workflow, scales to zero               -> governance gate
    Azure Automation; Actions optional)   Adapter model-host: foundry            -> human approval (Cloud Shell
  adapter scheduler: foundry-routines        one Foundry hosted agent per             block by default, decision
    (recurring or timer only, preview)      privileged specialist, same image        0032; Environment optional)
                                                 |                               -> write identity, re-read,
                                         gateway/ (every model call):               hash compare, verify
                                           kill switch flag, caps, meter,        -> outcome to the brain (C10)
                                           Prompt Shields scan, decoys
                                                 |
                                         Read tools: Azure MCP Server --read-only,
                                           allowlist per agent, AVD-scoped Graph,
                                           landing zone scripts' state lines
```

### 3.1 What runs where

| Piece | Core (default) | With the Foundry adapters on |
|---|---|---|
| Agents (coordinator, Hosts, Cost, Deploy, Images, Users, Readiness, Recovery) | Agent Framework workflow in the agent API Container App | The same image deployed as **one Foundry hosted agent per specialist that holds a distinct right** (generally available; Python and C#), so each gets its own agent identity (FR4). P1 runs two: Hosts and Cost |
| Model | Claude through Anthropic workload identity federation | Claude in Foundry (CCU billing through Azure Marketplace) or an Azure OpenAI model, always through `gateway/` |
| Schedules | Check runner: a Container Apps Job or Azure Automation schedule (decision 0032), GitHub Actions `schedule` optional | Foundry **routines** (preview SDK, gated per subscription), recurring or timer triggers only, as a trigger source; routine input is a runbook ID only; the agent endpoint stays on `AzureRbac` |
| Alert-triggered runs | Alert rule, action group, Consumption Logic App, storage queue, Container Apps Job (avd-swarm WP6) | Unchanged. Routines have no Azure Monitor trigger. |
| Tools | One tool layer; published as an MCP server at avd-swarm build step 3 | The hosted agent calls the same tool layer directly. **No toolbox** in P1 (FR24): one less data-plane object to guard |
| Egress | n/a (Container App) | **Required**: hosted-agent egress `Enforced`, default `Deny`, allow only the tool layer's host and the model endpoint; the adapter check fails a version without it (FR14). Sandboxes don't reload policy while running |
| Identity | One managed identity per agent, Entra Agent ID required | Each hosted agent gets its own Entra **agent identity** automatically; same read-only roles |
| Guardrails | Gateway Prompt Shields scan on every message and tool result; control state read deterministically outside prose (Invariant 6) | Foundry agent guardrails at user input and output **add** to the gateway scan; never replace it (tool-response scanning doesn't cover MCP, F3) |
| Traces | Application Insights | Application Insights (injected by the platform) |
| Self-optimize | avd-swarm Improve workflow (section 6b): draft PRs, eval-gated; parked with decision 0030 | Foundry agent optimizer (preview, not re-verified) may **draft** a candidate; output goes into the same draft-PR path |

### 3.2 The five jobs, mapped to avd-swarm

| Job | Agent | Trigger | Output | Level (thesis rubric) |
|---|---|---|---|---|
| Build | Deploy | Operator in avd-buddy | A parameter diff through `propose_change`; after approval the existing dispatch path, or the operator's Cloud Shell block, opens the PR. No GitHub credential exists in any Foundry runtime, and egress denies github.com (FR10). Deploy is the operator's Cloud Shell block or the optional pipeline, with the usual estimate and go | L2 |
| Maintain: drift | Readiness / Deploy | Daily schedule | Read-only finding, issue only when the outcome changes | Reads only |
| Maintain: cost | Cost | Daily schedule | Read-only finding; Stop/Resume as plans | Reads; Stop is L2 |
| Self-optimize: estate | Cost, Images | Weekly schedule | Rightsizing / shutdown / image-promotion plans | L2 |
| Self-optimize: the agent itself | Improve (scheduled; parked with [decision 0030](knowledge/decisions/0030-bounded-rsi-loop.md)) | Weekly schedule | Draft PRs to prompts, tool descriptions, runbooks (protected paths) | L2, plus avd-swarm's time-lock when capability rises |
| Self-heal | Hosts | Scheduled or alert runs raise a **finding only**; an operator opens it in avd-buddy to get a plan (FR11) | Single-host plan from the allowlist (section 3.3); the job's live re-read is the evidence | L2 |
| Protect | none scheduled | The watchdog stays Azure Monitor alerts plus the switch's Logic App, deterministic, never an agent run; agents only explain a trip on request (FR12) | Finding; containment is a plan | L2; group membership, RBAC or identity containment is L3 (a person acts outside the agent's identity) |

Levels use the thesis rubric as written ([thesis](thesis/thesis.md) section 5): L3 person only, L2 propose and a person approves the exact plan, L1 act, notify and auto-revert, L0 autonomous inside read-only `$0` bounds. **Nothing in this spec runs at L1 or L0**; promotion is out of scope until the thesis's prerequisites are met. Sign-in risk is an optional Protect input only when the tenant has Entra ID P2; role-assignment drift comes from avd-current-state's facts.

### 3.3 The self-heal allowlist

Only actions already in avd-swarm's first catalog (spec section 5a), with every precondition there: `notDrainedByOthers`, `noActiveSessions` (unknown counts as occupied), `notPowerLocked`, `notScalingExcluded`, deallocated is not unhealthy, availability floor, one host per pool at a time, Service Health clear. Per-action `perHour` and `perHostPerDay` limits, the three-strikes circuit breaker and the watchdog's two-failure `halt-actions` rule apply as written. Run Command scripts are fixed files pinned by SHA-256, each on its own write identity.

| Action | Blast radius | Level |
|---|---|---|
| Drain one host (restores the drain state it found) | One host | L2 |
| Restart the AVD agent (Run Command, fixed script) | One host | L2 |
| Recycle an empty host | One host | L2 |
| Re-register a host (token never leaves the action) | One host | L2 |
| Stop / Resume (availability floor on Stop) | One host or pool | L2 for one host, L3 for a whole pool |
| Anything else | | Not offered; the agent gives the Cloud Shell block |

### 3.4 Identities and least privilege

Corrected after the red team (FR5): "three readers only" can't run. The real minimum per identity:

| Identity | Holds | Never holds |
|---|---|---|
| Each hosted agent's Entra agent identity (one per privileged specialist) | Reader, Desktop Virtualization Reader, Log Analytics Reader on the AVD resource groups; read of the kill switch flag; the tool layer's MCP app role; Cognitive Services User on the Foundry account for its model deployment; Cost Management Reader (Cost agent only); AVD-scoped Graph reads (Users agent only) | Any Azure write role; the token meter's write (the gateway's own identity writes the meter, not the agent); any role outside these scopes |
| Foundry project managed identity | AcrPull on the registry; trace write to its Application Insights | Any AVD role |
| Implicit platform grants | The project's implicit model access and session storage, which aren't role assignments and so aren't seen by the Policy deny; listed here so nobody assumes they are absent | n/a |
| Routine dispatch | **Agent identity only** (the default) | Creator identity (F4) |
| Write identities | Unchanged from avd-swarm identities.md | Any Foundry role |
| People | Foundry User only through PIM, time-boxed, for a deploy (FR7) | A standing Foundry User or Owner assignment |

The Azure Policy `deny` in avd-swarm's `adapters/foundry/policy-deny.bicep` must allow exactly the roles above and enforce its scope list (today the scope list sits in `metadata` only, FR5); that fix is in section 10. The watchdog trips `halt-all` on **any Azure control-plane write (Activity Log) or Graph write (audit log) by a Foundry identity** (FR13). It can't see storage or Key Vault data-plane writes; egress default-deny (section 3.1) is what limits those.

**Foundry's data plane isn't governed by Git** (FR7). Anyone with Foundry User can create or edit a routine in the portal (creator identity, an event trigger, a new prompt), add a toolbox or publish an agent version. So: no standing Foundry User (PIM only); a deterministic watchdog diffs routines, toolboxes and agent versions against Git every hour and trips `halt-agents` on any difference; session exec is never opted in, since it exposes injected credentials.

### 3.5 Kill switch reach

| Position | Core | Added when the Foundry adapters are on |
|---|---|---|
| `halt-actions` | Flag; `approve` credential deleted | Nothing new: hosted agents never hold a write path |
| `halt-agents` | Flag checked before every model call; agents' roles removed; agent Container App stopped; Anthropic federation rule archived by the person | **Automatic:** the flag check in the gateway (in process). The switch's Logic App removes the agents' role assignments as today. **Out of process, to prove in P1 (FR1):** a custom role for the Logic App limited to deleting sessions and disabling routines; if Foundry has no disable-only data action, routines are cut from the adapter rather than granting Foundry User. **Person's trip block:** Conditional Access block and agent identity disable (needs Entra ID P1 and Agent ID Administrator) |
| `halt-all` | Front end and tool layer stopped | As `halt-agents`, plus the person disables the agent identity blueprint |

Sessions are **deleted, not stopped**, on a trip (FR15): a stopped turn can be left "in progress" for a later lifetime to recover, so it could resume after a reset. Neither Conditional Access nor identity disable is documented to revoke tokens already issued, so neither counts mid-run.

Drill rows added: a routine doesn't fire after `halt-agents`; a hosted agent makes no model call after it, **with the in-process flag check removed** (proves or disproves an outer layer, FR1); time from identity disable to the first refused read inside a live session. The drill has a Cloud Shell form (decision 0032, FR18).

### 3.6 Run caps (scheduled triggers, never always-on)

| Cap | Value to start | Enforced by |
|---|---|---|
| Per run tokens | 60,000 input, 8,000 output; healthy `expect:` runbooks spend 0 | `gateway/` meter, per runbook budget |
| Per run wall clock | 5 minutes | A deadline inside the workflow; a **reaper** outside it (the check runner, or an Azure Automation job) deletes any session older than 5 minutes (FR3). A routine dispatches in background mode, and a running background response keeps the session alive past the idle timeout, so `idle_timeout_seconds: 120` is a backstop only |
| Duplicate runs | One run per trigger | An idempotency key per run (trigger time plus runbook ID); routine delivery can retry up to five times |
| Per day | $3 of model spend across all agents; crossing it trips `halt-agents` | `gateway/` meter, in process |
| Per month | $40 of model spend | `gateway/` meter, in process. **Outer wall** (FR2): on the core path, the Anthropic workspace's monthly limit; on the Foundry path there is none for Claude, so the adapter uses a dedicated Foundry resource whose Claude deployment has the lowest tokens-per-minute quota, which bounds burn by rate, not by month. P1 checks whether Foundry's AI gateway token quota applies to Claude; if not, the first proof runs a GPT model behind a blocking, resource-level cost control. An Azure budget on the resource group alerts at 50/80/100% (alerts only, it can't block) |
| Schedules | Health every 4 hours; drift and cost daily; Well-Architected weekly | Routine or check runner definitions in Git, diffed hourly against Foundry (section 3.4) |
| Concurrency | One session at a time per agent | Idempotency key plus the reaper |
| Plans | At most N proposed per hour (avd-swarm watchdog) | Watchdog |

So "$40" is a cap on the core path and an in-process limit on the Foundry path. The Foundry path's true worst case is the deployment's rate limit times the hours until a person notices; P1 must state that number before any go.

### 3.7 Where run text lands (FR9)

On the Foundry path, prompts, tool results and answers can persist in four places the core path doesn't have:

| Store | Kept | Rule |
|---|---|---|
| Conversations (Responses protocol) | 60 days, Microsoft-managed storage in the basic setup | Use the Invocations protocol; never reuse a `conversation` or `session_id`; the adapter check refuses both |
| Routine run history | Inputs and outputs, kept after the routine is deleted | Routine input is a runbook ID; output is a finding ID, never text |
| Session `$HOME` | Up to 30 days of inactivity | A new session per run, deleted at the end |
| Application Insights | Workspace retention | Content recording off (the default); no `@trace_function` on functions that take estate text, since it always records arguments; no observer holds a read role on that workspace |

Estate data stays in the adopter's private boundary (avd-swarm spec section 5b); the owner decides whether Microsoft-managed storage of run records is acceptable even for the sandbox (Q5).

## 4. What Foundry really gives, checked: findings

Each row is a Foundry fact (Microsoft Learn, 2026-12-17) and what it means for this design. Severity uses the family's red-team scale.

| # | Sev | Fact | Consequence |
|---|---|---|---|
| F1 | C | A toolbox tool's `require_approval: always` is **not enforced by the MCP endpoint**; "your agent runtime must enforce the setting before every invocation" ([toolbox](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/use-toolbox-hosted-agent#enforce-tool-approval)). | Foundry tool approval is advisory and in-conversation. It is never the write gate. Confirms avd-swarm's existing rule; no write tool is ever put in a toolbox. |
| F2 | C | Foundry **cost controls** (preview) count GPT and o-series models only; "models from other providers, such as Claude ... aren't supported"; they don't count hosted agent compute or tool charges; changes take up to 15 minutes; spend isn't reconciled with the bill ([cost controls](https://learn.microsoft.com/azure/foundry/concepts/cost-controls#whats-supported-in-this-preview)). | They also fail open when a check is slow, expire at their end date, and at project scope count but don't block chat completions (use a resource-level control) (FR16). With Claude, Foundry has **no** working spend cap. The `gateway/` meter stays the only real cap; the Foundry deployment's tokens-per-minute quota is the outer rate wall. Claude costs aren't attributed to projects or agents yet either. |
| F3 | H | Agent guardrails at the **tool response** intervention point (preview) work only for tools that support moderation: Foundry IQ, Azure Functions, OpenAPI, SharePoint, Fabric, Bing, Browser Automation. **MCP is not on the list** ([intervention points](https://learn.microsoft.com/azure/foundry/guardrails/intervention-points#supported-tools)). | Results from the Azure MCP Server and our tool layer are **not** scanned by Foundry. The gateway's own Prompt Shields scan of every tool result stays mandatory. |
| F4 | H | Routines dispatch with the agent identity by default; **creator identity** is an opt-in that runs as the person who created the routine, fixed at creation ([routines](https://learn.microsoft.com/azure/foundry/agents/concepts/routines#connections,-identity,-and-governance)). | Creator identity would run scheduled agents with an operator's own rights, which may include writes. Forbidden; a CI check on routine definitions refuses it. |
| F5 | H | Routine **event** triggers are GitHub issue events and Teams channel messages; delivery retries up to five times; each request times out at 30 seconds (acceptance only, for Responses actions). | Event text is untrusted: an issue or Teams message could start a run. Event triggers are not used. Recurring and timer runs are read-only and idempotent, carry `threadStartedBy: schedule`, and the gate treats such evidence as a finding only: a plan needs an operator to open it (FR11; a gate rule change listed in section 10). Each delivery retry must hit the same idempotency key. |
| F6 | H | A hosted agent can **schedule itself** with the `reminder_preview` toolbox tool. | An agent extending its own run past its budget breaks "the person sets the schedule". The reminder tool is never in a toolbox; the adapter check fails a manifest that lists it. |
| F7 | M | Hosted agent compute bills on allocated vCPU and memory per session, **including idle time until suspension**; idle timeout 120 to 14,400 seconds, default 900 ([pricing](https://learn.microsoft.com/azure/foundry/agents/concepts/hosted-agents#pricing)). | Set `idle_timeout_seconds: 120` and stop each session explicitly when the run ends. A forgotten session is a meter left running. |
| F8 | M | Each hosted agent gets a dedicated Entra agent identity and endpoint at deploy. Agent identities can be disabled individually or per blueprint, and blocked by Conditional Access; ID Protection for agents needs Entra ID P2 in preview; the Conditional Access block needs Entra ID P1 ([agent identities](https://learn.microsoft.com/entra/agent-id/manage-agent-identities-admin)). Neither disable nor block is documented to revoke tokens already issued. | A real kill switch layer and per-agent sign-in logs, but not a mid-run stop. Disabling needs Agent ID Administrator, so it is the person's trip-block step, never the switch Logic App's. |
| F9 | M | The agent optimizer (preview) evaluates behavior and generates better instructions, skills, tool descriptions and model choices. | Useful for "self-optimize", but prompts and allowlists are protected paths. Optimizer output is a draft PR, eval-gated, with the time-lock when capability rises; never applied in the portal. |
| F10 | M | Hosted agents run a container image pushed to **Azure Container Registry**. | A standing cost (ACR Basic about $5 a month) that the core path avoids with public `ghcr.io` images. |
| F11 | L | Hosted agents aren't available in Azure Government (prompt agents are) ([Azure Government](https://learn.microsoft.com/azure/foundry/agents/concepts/azure-government)). | The Foundry adapter is commercial cloud only; [decision 0013](knowledge/decisions/0013-azure-us-government-and-gcc-high-support.md) adopters stay on the core path. |
| F12 | L | Claude in Foundry needs an Azure Marketplace subscription and a paid pay-as-you-go billing method; credit-only, sponsored, free-trial and CSP subscriptions aren't supported. | Check the sandbox subscription's billing type before any estimate. |
| F13 | L | Routines aren't available in UK West, Switzerland West, Japan West, UAE North or Norway East; minimum interval 5 minutes; no customer-managed key support; the SDK surface is preview and the feature is gated per subscription (FR17). | Fine for the sandbox region; routines are treated as preview. |
| F14 | H | Claude in Foundry comes in two versions: **Hosted on Azure** (runs on Azure end to end) and **Hosted on Anthropic infrastructure** (runs outside Azure) ([Claude models](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/claude-models)). Anthropic models are Non-Microsoft Products under the Product Terms. | The "Azure data boundary" reason for this adapter is true only for the Hosted on Azure version. The adapter check refuses the Anthropic-hosted version (FR8). |

## 5. Gap table: what avd-swarm covers, what Foundry adds, what to skip

| Capability | avd-swarm today (designed or built) | What Foundry would add | Verdict |
|---|---|---|---|
| Multi-agent orchestration | Agent Framework workflow, claim check, fan-out limits (spec 4a) | Hosted runtime for the same workflow; Foundry workflows (visual, YAML) | **Adapter** (`model-host: foundry`) for hosting. **Skip** Foundry workflows: a second orchestration format to govern |
| Model hosting | Claude via Anthropic federation, keyless, red-teamed | Claude in Foundry (Hosted on Azure version only, F14) or Azure OpenAI with Entra tokens | **Adapter**, for adopters who need the Azure data boundary or MACC |
| Scheduled checks | Runbooks as code + check runner (built, WP1 to WP3) | Routines (preview SDK): managed schedules with run history | **Adapter** (`scheduler: foundry-routines`), recurring and timer only, read-only runbooks only; cut if no out-of-process disable exists (FR1) |
| Alert-triggered runs | Action group, Logic App, queue, Container Apps Job (WP6) | Nothing (no Azure Monitor trigger) | **Keep core** |
| Event triggers (GitHub, Teams) | None by design (untrusted triggers hold no credentials) | GitHub issue and Teams message triggers | **Skip** (F5) |
| Agent self-scheduling | Not allowed | `reminder_preview` tool | **Skip** (F6) |
| Read tools | Azure MCP Server `--read-only`, per-agent allowlists, decoys | Toolbox: one MCP endpoint, central auth | **Skip in P1** (FR24): the agent calls our tool layer directly; skip Foundry built-in tools (web search, code interpreter, browser automation) |
| Prompt-injection defense | Gateway Prompt Shields scan of every message and tool result; decoy tools | Agent guardrails at user input, tool call, tool response (preview, not for MCP), output; egress controls (GA) | **Adds**: input and output guardrails; egress default-deny is **required** (FR14). Never replaces the gateway scan (F3) |
| Write approval | Plan store, gate, Environment `approve` or Cloud Shell, no standing write token | Tool `require_approval` (advisory, F1) | **Skip** as a gate |
| Kill switch | Four positions, layered, person resets | Disable agent identity or blueprint; CA block for agent identities | **Adds a person-run layer** at `halt-agents` and above, not a mid-run stop (F8, FR15) |
| Spend control | Gateway meter before every call, daily and monthly caps, spend guard, run records | Cost controls (preview, no Claude, no compute) | **Keep core**; on the Foundry path the gateway meter is the only cap for Claude (F2, FR2) |
| Identity | Managed identity per agent, Entra Agent ID required | Automatic agent identity per hosted agent, sign-in logs, ID Protection (P2) | **Adds** (same requirement, less setup) |
| Tracing and evals | Application Insights, eval questions per agent, claim check | Tracing, evaluations, agent monitor | **Adds** where it reads the same traces; evals stay in Git |
| Self-optimize | Improve workflow: draft PRs, eval-gated, can't touch governance | Agent optimizer (preview) | **Adds** as a draft generator only (F9) |
| Observers | Signed events out, deny and trip, never reset | None | **Keep core** |
| Drift detection | avd-current-state C22 phase 1 built; brain carries C11 facts | None | **Keep core** |
| Protection | Tripwire kit, bouncer (containment as plans); deterministic watchdog | Entra ID Protection for agents (P2) | **Keep core**; agents only explain a trip on request; agent risk is an extra watchdog input when the tenant has P2 |
| Front end | avd-buddy / opsbot spec | Publish to Teams and Microsoft 365 Copilot | **Skip Foundry-portal publishing.** Microsoft 365 Copilot and Teams are covered instead as a Tier 1 integration via `avd-swarm-mcp` (Declarative Agent + MCP Apps) and optional M365 Agents SDK in [decision 0057](knowledge/decisions/0057-m365-copilot-tier1-integration.md) and [m365-copilot-integration-spec.md](m365-copilot-integration-spec.md) |
| Azure SRE Agent | `sre-agent` adapter designed, off (about $292 a month until deleted) | n/a | Unchanged: dropped for cost on 2026-10-21 |

**Prior art and build-or-adopt.** Foundry is Microsoft platform, so the open-source rule doesn't apply to it ([build or adopt](build-or-adopt.md)); the test is fit and cost. Agent Framework, which both paths run, is MIT and already adopted. The open-source parity list in avd-swarm core-and-adapters section 3.1 (HolmesGPT, Bifrost, LiteLLM, MCP Context Forge, Agent Governance Toolkit) is unchanged.

### 5a. Prior-art evaluation: `Azure/agent-landing-zone` (`v7.7.0`)

`Azure/agent-landing-zone` (`v7.7.0`, evolved from GPT-RAG) is a full enterprise RAG/chat landing zone on Microsoft Foundry. Adopting it wholesale conflicts with avd-swarm's `$0`-idle core, Bicep-only `no-hcl` CI gate, and single governed write path (decision 0043). Three `$0` offline patterns were adopted into `avd-swarm/adapters/foundry/`; the rest were explicitly skipped.

- **Adopted for P1 (`adapters/foundry/`):**
  1. **Hosted-agent runtime env guards (`hosted-agent/azure.yaml`):** Sets `OTEL_EXPERIMENTAL_RESOURCE_DETECTORS=""` and `APPLICATIONINSIGHTS_STATSBEAT_DISABLED_ALL="true"` (adopted from `Azure/agent-landing-zone` to mitigate `azure-monitor-opentelemetry>=1.8` IMDS `169.254.169.254` `Connection refused` errors in the Foundry sandbox; see [OpenTelemetry resource detectors](https://learn.microsoft.com/azure/azure-monitor/app/opentelemetry-collect-detect)), pins `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT="false"` (immutable per agent version), forbids legacy `AZURE_TRACING_GEN_AI_CONTENT_RECORDING_ENABLED`, `OTEL_INSTRUMENTATION_GENAI_CONTENT_RECORDING_ENABLED`, and reserved `APPLICATIONINSIGHTS_CONNECTION_STRING` / `FOUNDRY_*` / `AGENT_*` keys (using `AVDSWARM_PROJECT_ENDPOINT`), enforces quoted string `cpu` / `memory` (`"0.25"` or `"0.5"` / `"0.5Gi"` or `"1Gi"`) as an `avd-swarm` policy guard (within Foundry's [sandbox sizes](https://learn.microsoft.com/azure/foundry/agents/concepts/hosted-agents#sandbox-sizes)), pins `invocations` `1.0.0` (distinct from Foundry's container protocol `2.0.0` identity contract; see [`azure.yaml` reference](https://learn.microsoft.com/azure/foundry/agents/concepts/azure-yaml-reference)), and sets `idle_timeout_seconds: 120` (REST/SDK `session_configuration.idle_timeout_seconds`, mapped from `azure.yaml` `sessionConfiguration.idleTimeoutSeconds`; see [manage hosted sessions](https://learn.microsoft.com/azure/foundry/agents/how-to/manage-hosted-sessions#manage-session-idleness)). Note: these OTEL env vars do **not** disable OTLP trace/dependency/metric export to Log Analytics (`$2.76/GB` above the shared 5 GB/month billing-account free grant); linked workspaces must cap `workspaceCapping.dailyQuotaGb` (`<= 0.05 GB/day` Workbench-aligned or `<= 0.5 GB/day` spike-aligned). Note also that [decision 0055](knowledge/decisions/0055-avd-workbench-single-pane-of-glass.md) disables Application Insights on AVD Workbench Tier 2 Container Apps specifically; Foundry hosted agents retain optional Application Insights with content capture off and a `dailyQuotaGb` cap.
  2. **Two-layer exact-FQDN egress & `sha256:` image-digest pinning (`ADR-0017`, `ADR-0025`, `ADR-0026`):** Public manifests keep logical destination slots (`tool-layer`, `model-endpoint`) plus strict constraints (`https`, port `443`, no wildcards/IPs/URLs, denying `github.com`, `*.githubusercontent.com`, and `*.github.io`); deploy-time `adapters/foundry/egress.py` validates exact DNS hostnames and immutable `<registry>/<repo>@sha256:<64-hex>` references (forbidding `:latest`, `:tag@sha256:`, and `remote_build`). ACR Basic secondary meters are tracked alongside the `$5.07/mo` standing fee: Data Stored (`$0.10/GB/mo` for retained digests) and Task vCPU Duration (`$0.0001/s`).
  3. **Two-phase `--plan` / `--apply` / `--revoke` post-creation RBAC bootstrap (`ADR-0013`):** `adapters/foundry/bootstrap_access.py` and `Bootstrap-HostedAccess.ps1` replace ad-hoc grants for P1 (while keeping `spikes/s1a/` frozen; S1a's `Connect-SpikeAgent.ps1` included `-WhatIf` via `SupportsShouldProcess` but lacked JSON `--plan`/idempotency and granted `Foundry User`). The new bootstrap verifies commercial `AzureCloud` (F11/C26), checks Graph `@odata.type == "#microsoft.graph.agentIdentity"`, verifies `properties.disableLocalAuth == true` via raw ARM GET (`api-version=2025-06-01`) before granting `Cognitive Services User` (`listKeys/action`), checks `mcp.foundry` against `governance/mcp-callers.yml`, audits pre-existing forbidden roles and ABAC conditional conflicts before writing, emits structured JSON receipts, and supports receipt-scoped `--revoke` of newly created grants only.
- **Explicitly skipped & why:**
  - **Full foundation Bicep/Terraform stack (`infra/bicep`, `infra/terraform`, `ADR-0028`, `ADR-0031`, `ADR-0043`):** Standing VNet, Azure Firewall (even Basic), Private Endpoints, AI Search, Cosmos DB, App Configuration, Key Vault, and App Insights violate the `$0`-idle core and `no-hcl` CI.
  - **Dedicated Azure AI Gateway (`Microsoft.ApiManagement/aigateways`, `ADR-0046`, `ADR-0050`):** Skipped for cost. As of `2026-12-27`, the Azure retail prices API (`serviceName='API Management'`, `skuName='AI Gateway'`, `meterName='10k AI Gateway Requests'` in `eastus2`/`swedencentral`/`westcentralus`, `effectiveStartDate: 2026-09-01`) returns `retailPrice: 0` during preview, with scheduled GA paid billing starting **2027-01-01** per [Azure API Management pricing](https://azure.microsoft.com/pricing/details/api-management/) (`10,000` requests/month free shared across the subscription, then **`$500/gateway/month`** hourly-billed — ~3.3x APIM Basic v2 at `~$150/mo` — plus `$20` per additional 1M requests; re-verify live via `pricing_get` on or after `2027-01-01` before any future evaluation). In addition, [`aigateways@2026-11-01`](https://learn.microsoft.com/azure/templates/microsoft.apimanagement/2026-11-01/aigateways) exposes no `disableLocalAuth` property, requiring an explicit deny on [`Microsoft.ApiManagement/aigateways/apiKeys`](https://learn.microsoft.com/azure/templates/microsoft.apimanagement/2026-11-01/aigateways/apikeys) to prevent API keys bypassing Entra RBAC. `ADR-0050`'s **dedicated Bicep Deployment Stack teardown pattern** (`actionOnUnmanage.resources: delete`, `resourceGroups: detach`, zero role assignments or networks inside the stack) is retained as reference prior art only.
  - **Managed Conversations & Administrative Panel (`ADR-0003`, `ADR-0004`):** Conflicts with Q5 (`reuseConversationOrSession: false`, `invocations` protocol only).
  - **Foundry Toolbox (`config/aifoundry/toolbox.py`):** Forbidden in P1 (F1/FR24).
  - **`config/aifoundry/raipolicies.json` defaults:** Sets `jailbreak` (Prompt Shields) to `enabled: false, blocking: false`; never copy—`avd-swarm` mandates `enforce`.

## 6. Cost estimate

List prices from the Azure retail prices API (Central US, 2026-12-17); nothing here is a quote, and every run gets its own estimate in the spend format before anything deploys.

**Unit prices used.** Hosted agent vCPU $0.0994 an hour, memory $0.0118 per GiB-hour (meters "Hosted vCPU Usage", "Hosted Memory Usage"). ACR Basic $0.1666 a day. Model tokens at the provider's per-model rates (Claude in Foundry converts tokens to CCU at Anthropic's published rates); this estimate bounds tokens with the caps in section 3.6 rather than guessing a mix.

**One run.** Smallest useful sandbox, 0.5 vCPU and 1 GiB: $0.0497 + $0.0118 = $0.0615 an hour. A run of 5 minutes active plus 2 minutes idle (the minimum timeout, if the explicit stop fails) is 7 minutes: about **$0.007 of compute**.

**One month at the section 3.6 schedule** (6 health runs a day, 1 drift, 1 cost, plus weekly Well-Architected: about 250 runs; Protect adds no schedule):

| Item | Core path (Container App + Anthropic) | Foundry adapters on |
|---|---|---|
| Standing | under $0.10 (scale to zero, public images) | about $5.07 (ACR Basic) + Application Insights ingestion (under $1 at this volume) |
| Run compute | inside the Container Apps free grant | about $1.80 (250 runs x $0.007) |
| Routines | n/a (Container Apps Job or Azure Automation; Actions optional) | no routines meter in the retail API (confirmed by the red team) |
| Foundry resource and project | n/a | no standing meter found in the retail API; avd-swarm's adapter manifest says `standing: true`, to reconcile (FR19) |
| Prompt Shields scans | Content Safety F0, 5,000 records a month free; above that, priced at estimate | same |
| A stuck session (FR3) | n/a | about $45 a month per session at 0.5 vCPU / 1 GiB if the reaper fails; the reaper and drill exist to make this zero |
| Model tokens, expected | most runs 0 tokens (healthy `expect:` runbooks); estimated $5 to $15 | same |
| Model tokens, worst case | $40 (monthly hard cap) | $40 (gateway cap; Foundry can't cap Claude, F2) |
| **Total, expected** | **about $5 to $15** | **about $12 to $23** |
| **Total, worst case** | **about $41** (Anthropic workspace limit is the wall) | **about $48 if the in-process meter holds**; otherwise bounded only by the deployment's rate limit (section 3.6) |

The Foundry path costs about $7 a month more and buys hosting, routines, agent identities and Foundry's tracing. It doesn't buy a better spend cap or a better gate; it loses the outer spend wall for Claude. That trade is worth it only for an adopter who needs the Azure data boundary, MACC drawdown, or Foundry's operations surface.

**A first sandbox proof** (when unparked; not requested now): one hosted agent, read-only, Hosts and Cost runbooks, 24 hours at the schedule above, then teardown with evidence. Estimate shape: compute under $0.10, ACR prorated about $0.17, tokens capped at $3, Application Insights cents: **about $3.50, capped**. It would need a written estimate in the spend format and the owner's exact `go batch <id> $<total>`; a bare "go" is not approval. It would also need the outer-wall answer from section 3.6 (Q2).

## 7. Phases and exit tests

[Decision 0053](knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) lifted [decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md)'s Half A gate and unparked avd-swarm, and P0 closed on 2026-12-26. P1 is unparked for `$0` offline adapter, policy-deny, check, and watchdog hardening in avd-swarm; any live sandbox spend remains gated behind a written cost estimate and the owner's exact `go batch <id> $<total>`.

| Phase | Builds | Spend | Exit |
|---|---|---|---|
| **P0** (done 2026-12-26) | Done (2026-12-26) — spec and decision 0043 accepted; Q1–Q8 resolved (section 8) | $0 | Owner answers section 8 (complete) |
| **P1** Read-only diagnose | avd-swarm adapter manifests updated: `model-host: foundry` (two hosted agents, Hosts and Cost), new `scheduler: foundry-routines` (cut if Foundry provides no disable-only out-of-process stop, Q3); adapter check refuses creator identity, event triggers, the reminder tool, a toolbox, egress not default-deny, conversation or session reuse, content capture, the Anthropic-hosted Claude version, and any role outside section 3.4; the reaper and the Git-diff watchdog | $0 offline, then one sandbox proof (section 6) using `gpt-4.1-mini` behind a blocking resource-level cost control (unless AI gateway token quota covers Claude, Q2) on the exact go | Hosts and Cost answers cite evidence in 80% or more of eval questions; every `halt-agents` drill row passes, including the one with the flag check removed (precondition, Q3); the outer spend wall is answered; teardown evidence shows no session, routine or registry left billing |
| **P2** Reports | Drift and cost reports on routines; findings as issues only when the outcome changes | Inside P1's caps | Two weeks of reports with zero unplanned spend |
| **P3** Allowlisted self-heal | The section 3.3 allowlist through avd-swarm's write path (its build step 3), sandbox first, each plan opened by an operator | Per-plan estimate | Ten approved, verified changes (avd-swarm S2 exit); zero watchdog trips not explained by a drill |
| **P4** Explain protection | Agents explain tripwire and bouncer findings on request; containment stays a plan (L2) or a person's step (L3) | Per-plan estimate | Red team of P1 to P3 as built, then the bouncer spec's own red-team fixes |
| **P5** Non-prod, then prod | Same controls, adopter's own subscription | Adopter's estimate | Adopter's call; this project proves only the sandbox |

## 8. Owner decisions (P0 closed 2026-12-26)

1. **Q1** Accept reading 2 (Foundry as an optional host for avd-swarm's agents) over a separate Foundry agent? **Decided:** Yes — keep Foundry as optional, off-by-default adapters under avd-swarm, not a separate AVD ops agent.
2. **Q2** For a first sandbox proof: Claude with no outer spend wall (only the in-process meter and a low rate quota), or a GPT model behind a blocking cost control? **Decided:** Use `gpt-4.1-mini` (proven `8/10` vs `gpt-4.1-nano` `1/10` in the [avd-swarm S1a live benchmark](https://github.com/avd-ops/avd-swarm/blob/main/docs/spikes/s1a.md)) behind a blocking resource-level cost control, unless P1 confirms Foundry's AI gateway token quota covers Claude.
3. **Q3** Is an in-process-only automatic `halt-agents` acceptable for an optional adapter if it is stated plainly, or is an out-of-process stop a precondition? **Decided:** Out-of-process `halt-agents` stop is a **precondition** for P1; cut `scheduler: foundry-routines` if Foundry provides no disable-only data action.
4. **Q4** One hosted agent per privileged specialist (P1: Hosts and Cost) rather than one for all? **Decided:** Yes.
5. **Q5** Is Microsoft-managed storage of run records (conversations, routine history) acceptable even in the sandbox? **Decided:** No; enforce the section 3.7 rules so none is written.
6. **Q6** Caps in section 3.6 ($3 a day, $40 a month, 4-hour health runs, 5-minute wall clock): accept, or set your own? **Decided:** Accept the section 3.6 defaults.
7. **Q7** Is the about $7 a month the Foundry path adds worth paying in your sandbox at all, given the core path does the same jobs? **Decided:** No; do not carry the standing cost in the sandbox—prove once in P1 and tear down.
8. **Q8** Keep this parked under decision 0034? **Decided:** Unpark Foundry P1 now for `$0` offline adapter, policy-deny, check, and watchdog hardening in avd-swarm (aligned with [decision 0053](knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md), which lifted decision 0034's Half A gate and unparked avd-swarm); keep any live P1 sandbox run gated behind a written cost estimate and exact `go batch <id> $<total>`.

## 9. Red team

Fable red-teamed this spec read-only on 2026-12-17 before the PR: **Needs-Fixes, 2 C, 7 H, 9 M, 6 L**. The conclusion held; the design sections overstated what carries over to the Foundry path. Every fix was text and is folded in above:

| Finding | Where it landed |
|---|---|
| FR1 (C) no automatic out-of-process `halt-agents` | Up-front limit, section 3.5, P1 exit, Q3 |
| FR2 (C) the spend cap is one in-process check | Up-front limit, section 3.6, section 6 worst case, Q2 |
| FR3 (H) a stuck background run keeps billing | Section 3.6 (deadline, reaper, idempotency key), section 6 |
| FR4 (H) one hosted agent means one identity | Section 3.1, Q4 |
| FR5 (H) "three readers only" can't run; Policy deny scope not enforced | Section 3.4, section 10 |
| FR6 (H) levels didn't match the thesis rubric | Section 3.2 and 3.3 relabeled (L2, L3) |
| FR7 (H) Git doesn't govern Foundry's data plane | Section 3.4 (PIM only, hourly Git diff, no exec) |
| FR8 (H) Azure data boundary only for Hosted on Azure | F14, gap table, decision 0043 |
| FR9 (H) run text persists in four Foundry stores | Section 3.7, Q5 |
| FR10 to FR18 (M) | Build path, scheduled self-heal as finding only, Protect unscheduled, watchdog wording, egress required, P1 license and token revocation, F2 limits, routines preview, decision 0032 order |
| FR19 to FR24 (L) | Cost table lines, F11 wording, section 10 items, decision 0030 link, KB build run, no toolbox in P1 |

Not verified by either pass: the agent optimizer (F9), whether Foundry guardrails apply to Claude deployments, whether a disable-only routine data action exists, Claude CCU rates, in-session behavior after an identity disable. Each is a P1 check. Report: kept in the owner's private project files.

## 10. Status of changes elsewhere

- **Already built `$0` offline in `avd-swarm`:** `adapters/foundry/adapter.yml` (hosted agents per specialist, `idleTimeoutSeconds: 120`, ACR meters including Data Stored and Task vCPU, `standing: false` reconciled for Foundry resource, F1–F14 controls, runtime env guards, `imagePinning`, exact-FQDN HTTPS:443 egress policy); `adapters/foundry/policy-deny.bicep` (split `allowedAvdScopeIds`, `allowedModelScopeIds`, and `projectAllowedScopeIds` enforced inside `policyRule` via `field('id')` with `trim()` and trailing-slash normalization); `adapters/foundry-routines/` (recurring/timer only, Q3 cut precondition); `scripts/check_adapters.py` (9 refusal checks plus runtime env, quoted `cpu`/`memory`, `imagePinning`, and egress rules); `adapters/foundry/{roles,egress,deploy,bootstrap_access}.py` and `Bootstrap-HostedAccess.ps1`; out-of-process session reaper and hourly Git-diff data-plane watchdog; gate rule treating `threadStartedBy: schedule` as finding-only; and Cloud Shell kill-switch drill form.
- **Unchanged fail-closed items:** The gateway `foundry` Claude provider stays unpriced and fail-closed with zero invented CCU price rows until P1 verifies CCU billing and outer-wall quota. No `adapters/ai-gateway/` code or Bicep is added (skipped on the 2027-01-01 `$500/gateway/month` GA billing cliff).
- **KB (`avd-ops/brain/` and `docs/knowledge/agents/README.md`):** `avd-second-brain` folded into `avd-ops/brain/` under [decision 0056](knowledge/decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.md). F1–F14 and the `Azure/agent-landing-zone` (`v7.7.0`) evaluation are recorded on [`docs/knowledge/agents/README.md`](knowledge/agents/README.md); no separate `brain/docs/knowledge/` agents page exists.
- Nothing in `avd-landing-zone` or `avd-current-state`.
