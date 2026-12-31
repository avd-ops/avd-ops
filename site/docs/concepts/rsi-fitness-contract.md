---
title: "Estate fitness and outcome contract (C35)"
summary: "Proposed redacted fitness vector and action-outcome schema for bounded recursive self-improvement across avd-ops/brain and avd-toolkit"
topic: "concepts"
status: "plan"
canonical: https://avd-ops.dev/docs/concepts/rsi-fitness-contract.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/concepts/rsi-fitness-contract.md
---

# Estate fitness and outcome contract (C35)

A proposed redacted schema (`avd-fitness-outcome/v1`) that measures whether an AVD environment improved after an approved change.

This specification implements [decision 0030](../decisions/0030-bounded-rsi-loop.md) as part of the [bounded RSI specification](bounded-rsi-spec.md). Per `avd-ops/brain/` decision 0021, `avd-ops` documents the cross-repo contract design while the canonical JSON Schema is pinned in `avd-toolkit/standards/` and `avd-ops/brain/`.

## Why a shared fitness contract

`avd-inspect`, `avd-toolkit/workbench/remediate/`, and `avd-toolkit/benchmark/` each emit point-in-time facts, but none records whether a remediation actually improved the estate.

Without a shared pre/post outcome record, `avd-toolkit/workbench/` cannot distinguish a change that fixed FSLogix logon latency from one that regressed host density or increased idle cost.

## Fitness vector fields

The redacted `fitness` object summarizes user experience, reliability, cost efficiency, and security posture using counts, percentiles, and scores only.

| Field | Source contract | Meaning |
|---|---|---|
| `logonDurationP95Sec` | `C25` / `workbench/remediate/` | 95th-percentile session logon time in seconds |
| `userInputDelayP95Ms` | `C25` / `workbench/remediate/` | 95th-percentile host User Input Delay in milliseconds |
| `linecheckScore` | `avd-ops` `site/linecheck/` | Normalized client-network readiness score |
| `fslogixErrorRate` | `workbench/remediate/` | Redacted FSLogix operational error count per 100 sessions |
| `c21PassRate` | `C21` (`avd-inspect`) | Fraction of applicable assessment checks passing |
| `idleHostHours` | `C11` / scaling telemetry | Unutilized running session-host hours per day |
| `securityPostureScore` | `avd-toolkit/deploy/planes/security/` | Normalized security baseline score |

## Action outcome record

Each executed `C9` or `C24` plan writes an `outcome` record into the adopter's private estate vault linking pre-change and post-change fitness.

| Field | Example value | Meaning |
|---|---|---|
| `schema` | `avd-fitness-outcome/v1` | Versioned contract identifier |
| `planId` | `ring0-fslogix-20261126-01` | Plan or remediation identifier |
| `sourceContract` | `C9` | `C9` (`workbench/`) or `C24` (`workbench/remediate/`) |
| `ring` | `ring-0` | Target blast-radius ring (`ring-0`, `ring-1`, `ring-2`) |
| `changeVariable` | `fslogix.vhdCompactPolicy` | Single changed variable being evaluated |
| `preFitness` | `logonDurationP95Sec: 42` | Baseline fitness vector before the change |
| `postFitness` | `logonDurationP95Sec: 29` | Measured fitness vector after the change |
| `verdict` | `improved` | `improved`, `neutral`, or `regressed` |
| `rollbackTriggered` | `false` | Whether the pre-attached rollback plan ran |

A `regressed` verdict blocks Ring 1 promotion and triggers a human-gated rollback proposal.

## Privacy and lane rules

Raw `outcome` records stay in the adopter's private estate vault; only redacted patterns leave via `Get-VaultHarvest.ps1` and `redact.js`.

- Never include tenant IDs, subscription IDs, host names, user UPNs, or IP addresses in `C35` payloads.
- Follow the [bounded RSI walkthrough](../getting-started/bounded-rsi-loop.md) to run this loop in a lab estate, review the [ITSM and Change-Gate adapter specification](itsm-change-gate-adapter.md) for Change Management integration, or review [first principles](../concepts.md) for contract boundaries.
