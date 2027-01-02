---
title: "0031. Contract-driven Digital Twin architecture"
summary: ""
topic: "decisions"
status: "deprecated"
canonical: https://avd-ops.dev/docs/decisions/0031-digital-twin-architecture.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0031-digital-twin-architecture.md
---

# 0031. Contract-driven Digital Twin architecture

Split the AVD Digital Twin into an offline $0 State & Simulation Twin, a spend-gated Ephemeral Execution Twin, and a private-vault Admin Digital Twin.

> **Parked (2026-12-05, [decision 0034](0034-consolidate-control-planes-and-park-layers.md)) & deprecated ([decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) §4):** On ice until the core deploy, drift, and recovery runs pass end-to-end; active twin loops are not scheduled.

## Context and Problem Statement

Capacity planning, host-drain triage, and blast-radius analysis need a simulation layer across `avd-ops` without incurring idle Azure spend or leaking tenant data.

Running live Azure sandboxes for every what-if question violates [never leave the meter running](https://github.com/avd-ops/avd-ops/blob/main/docs/never-leave-the-meter-running.md) and `avd-swarm` spec §9a's build order. At the same time, static simulation alone cannot prove OS, Defender, or FSLogix driver behavior, and an unanchored Admin Twin could be poisoned by gradual drift or abused as an auto-approval proxy. How should the Digital Twin compose existing contracts safely?

## Considered Options

We weighed two architectures for adding simulation across the toolkit.

- Single live-Azure digital twin environment kept warm for simulations
- Two-tier infrastructure twin (offline $0 contract model + spend-gated ephemeral sandbox) plus a private-vault, read-only Admin Twin

## Decision Outcome

Chosen option: "Two-tier infrastructure twin (offline $0 contract model + spend-gated ephemeral sandbox) plus a private-vault, read-only Admin Twin".

Keeping Tier A 100% offline and deterministic over redacted `C11`, `C25`, and `C27` contracts delivers host-drain and `tp-01` logon-storm envelope checks at $0 Azure spend while respecting `avd-swarm` spec §9a. Checks that static math cannot prove are explicitly tagged `requires-ephemeral-twin` and routed to [sandbox batches](../concepts/sandbox-batches.md) under `go batch <id> $<total>` approval.

### Consequences

- Good, because capacity, host-drain, and logon-storm envelope checks run deterministically offline at $0 cost.
- Good, because fail-closed redaction, 7-day `C11` TTL enforcement, and Git-reviewed `C18`/`C10` anchoring prevent stale or poisoned simulations from authorizing changes.
- Bad, because OS, WDOT, Defender, and FSLogix driver regressions still require a spend-gated Ephemeral Execution Twin run.

## More Information

See [Digital Twin](../concepts/digital-twin.md) and the [Digital Twin specification](https://github.com/avd-ops/avd-ops/blob/main/docs/digital-twin-spec.md).

- Companion formal math note: [`M04` — Digital Twin Capacity Headroom and Small-Cohort Privacy Bounds](https://github.com/avd-ops/avd-ops/blob/main/math/004-digital-twin-headroom-and-privacy-bounds/paper.md).
