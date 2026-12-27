---
title: "0043. Microsoft Foundry is an optional host for avd-swarm's agents, not a second AVD ops agent"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0043-foundry-is-an-optional-host-for-avd-swarm-agents.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0043-foundry-is-an-optional-host-for-avd-swarm-agents.md
---

# 0043. Microsoft Foundry is an optional host for avd-swarm's agents, not a second AVD ops agent

Run avd-swarm's existing agents on Foundry only as optional, off-by-default adapters; never build a separate Foundry agent, and start P1 with $0 offline hardening first.

## Context and Problem Statement

Should the family build a Microsoft Foundry agent that builds, maintains, self-optimizes, self-heals and protects AVD estates?

Foundry Agent Service now offers hosted agents (generally available), routines for scheduled runs, an Entra agent identity per agent, agent guardrails and an agent optimizer. avd-swarm already designs the family's one governed write path: a deterministic gate, approval outside the chat, no standing write credential, external observers and a layered kill switch that only a person resets, plus runbooks and a check runner. Paid Microsoft agent services are optional adapters there (avd-swarm decision 0009). How should Foundry fit without forking that write path or adding standing spend?

## Considered Options

Three options were weighed.

- **A separate Foundry-native AVD ops agent** with its own tools, tool approvals, identity and schedules.
- **Foundry as an optional host for avd-swarm's agents**: the same Agent Framework workflow as a hosted agent, routines as a trigger source, Foundry guardrails and agent identities added on top of the core controls.
- **Ignore Foundry** and keep the Container App and Anthropic path only.

## Decision Outcome

Chosen option: "Foundry as an optional host for avd-swarm's agents".

Why: Foundry's own controls are weaker than the core's where it matters. Toolbox tool approval isn't enforced by the endpoint, Foundry cost controls don't count Claude or hosted agent compute, and tool-response guardrails don't scan MCP tools. So Foundry can add hosting, identity and tracing, but never replace the gate, the meter or the gateway's scan.

- **Adapters, off by default.** `model-host: foundry` runs the same workflow image as a hosted agent; a new `scheduler: foundry-routines` uses recurring and timer routines only. No exit test, CI job or eval depends on either.
- **Refused by the adapter check:** routine creator identity, routine event triggers (GitHub issues, Teams messages), the agent self-scheduling reminder tool, toolboxes, egress that isn't default-deny, conversation or session reuse, content capture in traces, the Anthropic-hosted Claude version, and any role beyond the spec's per-identity list.
- **One write path.** Every change is a plan through `propose_change`, the gate and a person's approval outside the chat, as in avd-swarm today.
- **Caps.** Scheduled triggers only, a per-run deadline and an outside reaper that deletes old sessions, per-run token budgets, and the gateway's daily and monthly caps (`$3/day`, `$40/month`, 4-hour health runs, 5-minute wall clock, accepted 2026-12-26). On the Foundry path that meter is the only cap for Claude, so the first P1 sandbox proof uses `gpt-4.1-mini` behind a blocking resource-level cost control unless P1 confirms Foundry's AI gateway token quota covers Claude. The Foundry path adds about $7 a month over the core path (ACR Basic and run compute); the sandbox will not carry that standing cost—prove once in P1 and tear down.
- **Stated limits.** An out-of-process `halt-agents` stop is a **precondition** for P1; cut `scheduler: foundry-routines` if Foundry provides no disable-only data action. Until a proof shows otherwise, the only automatic `halt-agents` layer on the Foundry path is the in-process flag check; identity disable and Conditional Access are a person's steps and aren't documented to revoke issued tokens.
- **Unparked for `$0` offline P1 hardening.** Under [decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) (which lifted [decision 0034](0034-consolidate-control-planes-and-park-layers.md)'s Half A gate and unparked avd-swarm), P1 is unparked for `$0` offline adapter, policy-deny, check, and watchdog hardening in avd-swarm. Any live P1 sandbox run remains gated behind a written cost estimate and the owner's exact `go batch <id> $<total>`.

### Consequences

- Good, because adopters who need the Azure data boundary (Claude's Hosted on Azure version only) or Foundry's operations surface get them without a second gate, catalog or kill switch.
- Good, because each hosted agent's Entra agent identity adds a person-run kill switch layer (disable, or block with Conditional Access).
- Bad, because the Foundry path costs more than the core path for the same jobs and adds a preview-heavy surface to keep re-checking.
- Bad, because the adapter manifests and the drill must track Foundry changes over time, and Foundry's data plane (routines, agent versions) needs a watchdog that diffs it against Git.

## More Information

The full specification, findings and cost estimate.

- Specification: [Foundry AVD ops agent spec](https://github.com/avd-ops/avd-ops/blob/main/docs/foundry-ops-agent-spec.md).
- Related: [decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) (lifts Half A gate and unparks avd-swarm), [decision 0034](0034-consolidate-control-planes-and-park-layers.md) (previously parked avd-swarm), [decision 0032](0032-decouple-adopter-operations-from-github-actions.md) (non-Actions approvals), [decision 0013](0013-azure-us-government-and-gcc-high-support.md) (hosted agents aren't in Azure Government).
- avd-swarm: [core and adapters](https://github.com/avd-ops/avd-swarm/blob/main/docs/core-and-adapters.md), [governance](https://github.com/avd-ops/avd-swarm/blob/main/docs/governance.md).
- Revisit when P1 proves out-of-process halt-agents and the outer spend wall, or when Foundry cost controls count Claude and compute.
