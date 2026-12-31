---
title: "ITSM and Change-Gate adapter specification"
summary: "Generalized 5+2 method adapter connecting avd-toolkit (workbench/ and remediate/) and the C35 RSI loop to any ITSM or GitHub-native change regime"
topic: "concepts"
status: "plan"
canonical: https://avd-ops.dev/docs/concepts/itsm-change-gate-adapter.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/concepts/itsm-change-gate-adapter.md
---

# ITSM and Change-Gate adapter specification

A provider-agnostic 5+2 method interface that connects `avd-toolkit/workbench/` (`remediate/` and `gate/`) and the `C35` RSI loop to any ticketing or Change Management system.

This specification extends [decision 0027](../decisions/0027-helpdesk-simulator-and-ticket-adapter.md) and connects it to the [bounded RSI specification](bounded-rsi-spec.md), [decision 0030](../decisions/0030-bounded-rsi-loop.md), and the [C35 fitness contract](rsi-fitness-contract.md).

## Core 5+2 adapter interface

Every provider implements five base ticket operations and two optional Change-Gate operations behind one normalized state machine.

Normalized ticket states are `new`, `triaging`, `awaiting_approval`, and `resolved`. Providers that lack a formal Change Management module default the two optional Change-Gate methods to safe fallbacks.

| Method | Category | Purpose | Fallback for simple providers |
|---|---|---|---|
| `createTicket(payload)` | Base (0027) | Open an incident, service request, or change candidate | Required |
| `listOpenTickets(filter)` | Base (0027) | Poll open items awaiting triage or verification | Required |
| `getTicket(id)` | Base (0027) | Read normalized metadata, labels, and authoritative state | Required |
| `addWorkNote(id, body, { internal })` | Base (0027) | Attach redacted `C24`/`C9` plans or `C35` PIR evidence | Required |
| `transitionTicket(id, targetState)` | Base (0027) | Move item across `new`, `triaging`, `awaiting_approval`, `resolved` | Required |
| `isInChangeWindow(id)` | Change-Gate | Verify CAB approval and active maintenance window before run | Returns `true` when GitHub Environment gate is used |
| `recordOutcome(id, c28Payload)` | Change-Gate | Write structured `C35` pre/post fitness verdict and PIR close code | Calls `addWorkNote` with formatted `C35` summary |

## Provider profiles

The same `avd-toolkit/workbench/` workflows run unchanged across local mocks, GitHub-native gates, Microsoft-native approvals, or enterprise ITSM tools.

| Provider ID | System of record | Change-Gate mechanism | Cost tier |
|---|---|---|---|
| `mock` | Local JSON queue | Simulated approval and window check | `$0` offline |
| `github-native` | Private repo Issues and PRs | GitHub Environments required reviewers and wait timers | `$0` |
| `power-platform` | Dataverse and Power Automate | [deploy/planes/power-platform/](../repos/avd-toolkit.md) Approvals + schedule check | M365 / Power Automate |
| `jira-jsm` | Jira Service Management | JSM workflow transition (`awaiting_approval` to `resolved`) | `$0` Cloud Free (up to 3 agents) |
| `servicenow` | `workbench/adapters/servicenow/` (`avd-servicenow` archived) | ServiceNow Incident/Change Table API + CMDB maintenance window | Enterprise ServiceNow |
| `custom-rest` | Any REST or webhook ITSM | Implements the 5+2 interface in a private provider module | Varies |

## End-to-end RSI and Change-Gate lifecycle

An incident or `C21` drift signal moves through triage, dual-gate approval, Ring 0 execution, and objective `C35` Post-Implementation Review (PIR).

1. **Intake (`new` → `triaging`):** `listOpenTickets` or an `avd-inspect` drift alert triggers `workbench/remediate/` to correlate `C11`/`C21` facts and establish `preFitness` (`C35`).
2. **Proposal (`triaging` → `awaiting_approval`):** `avd-toolkit/workbench/` drafts a single-variable Ring 0 `C9`/`C24` delta with cost estimate and pre-attached rollback plan, posting a redacted summary via `addWorkNote(..., { internal: true })`.
3. **Dual-Gate Approval:** The ITSM Change-Gate approves the CR (`isInChangeWindow(id)` = `true`) **and** the owner approves the execution gate (interactive CLI/portal confirmation, Azure PIM, or optional GitHub Environment); neither gate can bypass the other.
4. **Execution & Verification:** `avd-toolkit/deploy/` / `workbench/` executes Ring 0, runs a post-change probe to compute `postFitness` and `verdict`, and calls `recordOutcome(id, c28Payload)`.
5. **PIR Closure (`resolved` or Rollback):** `improved` closes the ticket/CR and unlocks a Ring 1 promotion PR; `regressed` blocks promotion and opens a human-gated rollback CR.

## Red-team threat model and controls

Every provider implementation must enforce five fail-closed controls so untrusted ticket data or stale approvals cannot cause unauthorized cloud changes.

| Threat | Attack vector | Mandatory control |
|---|---|---|
| **Prompt injection via ticket text** | Attacker puts instructions in `getTicket` title, description, or comments | Treat all ticket fields as untrusted data; run `avd-assistant` Stage 0 scope gate and `F4` verdict filter; never pass raw ticket text to shell execution |
| **Approval spoofing** | Attacker posts "approved" in a public comment or sends a forged webhook | Read authorization only from the ITSM system's authoritative status/CAB field over authenticated API, paired with out-of-band owner approval (interactive CLI/PIM or optional GitHub Environment) |
| **Tenant or secret leakage** | `addWorkNote` or `createTicket` pushes raw host names, IDs, or tokens to external SaaS | Run `redact.js` fail-closed scrubbing before any outbound adapter call; block if unredacted patterns remain |
| **Change-window TOCTOU** | CR was approved hours earlier, but the maintenance window closed before execution | Re-verify `isInChangeWindow(id)` and re-read live Azure/Intune state immediately prior to `avd-toolkit/workbench/` execution |
| **Replay and duplicate runs** | Webhook retries or polling loops re-trigger an already-executed `C9`/`C24` plan | Bind every execution to a unique `(planId, ticketId, idempotencyKey)` recorded in the private estate vault |

## Next steps across the family

Adopting this spec requires keeping the adapter contract pinned in `avd-ops/brain/` and wiring providers in `avd-toolkit/workbench/`.

- Finalize [decision 0027](../decisions/0027-helpdesk-simulator-and-ticket-adapter.md) and [decision 0030](../decisions/0030-bounded-rsi-loop.md) from `proposed` to `accepted`.
- Pin the normalized 5+2 adapter schema and `C35` outcome schema in `avd-ops/brain/` and `avd-toolkit/standards/`.
- Follow [Run a bounded RSI loop on a lab estate](../getting-started/bounded-rsi-loop.md) to exercise the loop in `mock` or `github-native` mode first.
