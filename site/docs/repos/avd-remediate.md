---
title: "avd-remediate"
summary: "Troubleshooting, host-level telemetry collection, and human-approved remediation workbench (folded into avd-swarm/remediate/, ADR 0056)"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/avd-remediate.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/avd-remediate.md
---

# avd-remediate

Folded into `avd-ops/avd-swarm` (`remediate/`, `avd-swarm#228`) under [decision 0056](../decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.md) (Fold 3): AVD troubleshooting, telemetry, and gated remediation.

It combines a 5-step guided portal (`site/portal/`) in the `avd-ops` design system with a deterministic + redacted BYO-LLM troubleshooting assistant, read-only diagnostic probes (`rebuild/scope.json`), and human-gated remediation plans across all five control planes.

The active source now lives in [avd-ops/avd-swarm/tree/main/remediate](https://github.com/avd-ops/avd-swarm/tree/main/remediate), with `remediate/**` protected in `governance/protected-paths.yml` and read-only `C24` diagnosis kept strictly separated from gated `C9` execution. The standalone [avd-ops/avd-remediate](https://github.com/avd-ops/avd-remediate) repo is slated for read-only archival.

## What it does

It diagnoses session, FSLogix, host health, identity and control-plane issues, collects host-level event and performance telemetry, and never executes blind writes.

- Correlates `C11` facts, `C21` assessment checks, `C25` benchmark results and pasted or probed Windows Event Logs (`FSLogix-Apps/Operational`, `TerminalServices`) and host performance counters (`% Processor Time`, `Available MBytes`, `Current Disk Queue Length`, `User Input Delay`).
- Runs allowlisted read-only probes (`scripts/Invoke-AvdDiagnosticProbe.ps1`) and scrubs all tenant identifiers via `redact.js` before any optional BYO-LLM call or upstream KB draft.
- Produces three human-approved remediation outputs: Day-2 PowerShell/Bash fix blocks with preflight and rollback snapshots (Path A), plane-routed `C24` (`avd-remediation-plan/v1`) plans (Path B), and [avd-swarm](avd-swarm.md) plan handoff packages (Path C).

## How it fits

It keeps [avd-current-state](avd-current-state.md) strictly control-plane and `Reader`-only while handling host-level incident triage, native performance collection and human-approved remediation.

- Consumes pinned schemas and claims from [avd-assess](avd-assess.md), [avd-current-state](avd-current-state.md) and [avd-second-brain](avd-second-brain.md), and feeds native host-level telemetry into [avd-benchmark](../decisions/0034-consolidate-control-planes-and-park-layers.md).
- Under [decision 0053](../decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md), `avd-remediate` is unparked to decouple its `C24` bridge from `../avd-landing-zone` toward deployment-agnostic actions and `avd-swarm` `C9` plans for one thin closed-loop drill.
- Bridges `C24` remediation plans directly to [avd-landing-zone](avd-landing-zone.md) overlays (`avd-entra`, `avd-intune`, `avd-m365`, `avd-azure`, `avd-power-platform`) and [avd-swarm](avd-swarm.md), while writing unredacted incident bundles only to an adopter's private companion vault (`--vault`).
- Unifies its docked assistant protocol, modes, and verdict guardrails with `avd-swarm`'s `avd-assistant` while staying `$0` offline-first locally ([decision 0025](../decisions/0025-unify-remediate-and-swarm-assistants.md)).

## Read more in the repo

The repo has the full detail. Start here:

- [README and quick start](https://github.com/avd-ops/avd-swarm/blob/main/remediate/README.md)
- [Design specification](https://github.com/avd-ops/avd-swarm/blob/main/remediate/docs/spec.md)
- [Guardrails](https://github.com/avd-ops/avd-swarm/blob/main/remediate/docs/guardrails.md)
