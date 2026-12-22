---
title: "Digital Twin"
summary: "Contract-driven offline State & Simulation Twin ($0), spend-gated Ephemeral Execution Twin, and private-vault Admin Digital Twin"
topic: "concepts"
status: "unverified"
canonical: https://avd-ops.dev/docs/concepts/digital-twin.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/concepts/digital-twin.md
---

# Digital Twin

An offline, contract-driven State & Simulation Twin models capacity and blast radius at $0 spend before any Azure lab or change runs.

> [!WARNING]
> **Deprecated reference (Decision 0053 §4).** [Decision 0031](../decisions/0031-digital-twin-architecture.md) remains **deprecated** under accepted [decision 0053](../decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md). Active twin loops are not scheduled; offline CLI schema checks remain available for reference only.

The Digital Twin spans the `avd-ops` toolkit without changing [family roles](https://github.com/avd-ops/avd-ops/blob/main/docs/family-roles.md), [never leave the meter running](https://github.com/avd-ops/avd-ops/blob/main/docs/never-leave-the-meter-running.md), or `avd-swarm` boundaries. See deprecated [decision 0031](../decisions/0031-digital-twin-architecture.md) and the full [Digital Twin specification](https://github.com/avd-ops/avd-ops/blob/main/docs/digital-twin-spec.md).

## Three-tier architecture

The model separates $0 static simulation, spend-gated live sandboxes, and private-vault operator memory.

1. **Tier A — State & Simulation Twin ($0 offline):** Built deterministically from redacted `C11` ([avd-current-state](../repos/avd-current-state.md)), `C14` ([avd-migrate](../decisions/0034-consolidate-control-planes-and-park-layers.md)), `C25` ([avd-benchmark](../repos/avd-benchmark.md)), `C27` ([avd-assess](../repos/avd-assess.md)), `C34` ([avd-security](../repos/avd-landing-zone.md)), and `C18` ([avd-second-brain](../repos/avd-second-brain.md)) contracts.
2. **Tier B — Ephemeral Execution Twin (spend-gated):** A short-lived isolated stamp spun up via [sandbox batches](sandbox-batches.md) only after explicit `go batch <id> $<total>` approval when static math cannot prove OS, WDOT, Defender, or FSLogix behavior.
3. **Admin Digital Twin (private `vault/` only):** A read-only recommender anchored to Git-reviewed `C18` lifecycle records and `C10` action outcomes. It ranks and flags anomalies, and never acts as an auto-approval proxy.

## Contract composition

Each repository supplies or consumes versioned, redacted contracts without importing another repository's code.

| Repository | Contract / Input | Role in the Twin |
|---|---|---|
| [avd-current-state](../repos/avd-current-state.md) | `C11` facts + scheduled drift | Sensor and sync layer anchored to live Azure state |
| [avd-benchmark](../repos/avd-benchmark.md) | `C25` empirical curves | Physics engine calibrating density, logon-storm, and IOPS gates |
| [avd-migrate](../decisions/0034-consolidate-control-planes-and-park-layers.md) | `C14` target state + `C27` usage | Design-time what-if replay before `avd-landing-zone` deploys |
| [avd-remediate](../repos/avd-remediate.md) | `C24` remediation plan | Counterfactual triage against calibration envelopes (`logon p95 <= 30s`, `RTT p95 <= 100ms`) |
| [avd-security](../repos/avd-landing-zone.md) | `C34` posture state | Lateral-movement and blast-radius reachability graph |
| [avd-second-brain](../repos/avd-second-brain.md) | `C18` lifecycle + `C15` fact IDs | Durable memory, Admin Twin store, and cited evidence |
| [avd-swarm](../repos/avd-swarm.md) | `C10` outcomes (after spec §9a step 3) | Pre-flight blast-radius diffs and post-action verification |

## Red-team invariants

Every simulation enforces freshness TTLs, fail-closed redaction checks, and explicit proof-boundary tags.

- **Freshness TTLs:** `C11` expires at 7 days (forensic `C12` at 90 days); stale inputs mark simulations `low-confidence` and require live target re-reads before any write.
- **Explicit proof boundary:** Every check is tagged `provable-in-state-twin` (capacity, host-drain headroom, logon-storm IOPS envelope) or `requires-ephemeral-twin` (OS, WDOT, Defender, or FSLogix driver behavior).
- **Fail-closed redaction:** Public twin math rejects GUIDs, IPv4 addresses, emails, and secrets; unredacted topology and Admin Twin data stay strictly inside the adopter's private `vault/`.
- **Git-reviewed Admin Twin anchoring:** Operator preferences anchor strictly to Git-reviewed `C18` decisions and signed `C10` logs, preventing gradual "boiling-the-frog" drift.
- **Advisory only:** Twin outputs are before/after impact diffs, never auto-approval.
