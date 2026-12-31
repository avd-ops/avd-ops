---
title: "avd-remediate"
summary: "Archived read-only: troubleshooting, host telemetry, and remediation moved to avd-toolkit (workbench/remediate/, ADR 0056, ADR 0084)"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/avd-remediate.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/avd-remediate.md
---

# avd-remediate

Archived read-only ([ADR 0056](../decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.md), [ADR 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)): troubleshooting, host telemetry, and gated remediation now live in [avd-toolkit](avd-toolkit.md) (`workbench/remediate/`).

The active source lives in [avd-ops/avd-toolkit/tree/main/workbench/remediate](https://github.com/avd-ops/avd-toolkit/tree/main/workbench/remediate) (with the consolidated UI under `portals/remediate/`), keeping read-only `C24` diagnosis strictly separated from gated `C9` execution. The standalone `avd-remediate` repo is archived in `avd-archive`.

## What it does

It diagnoses session, FSLogix, host health, identity, and control-plane issues, collects host-level telemetry, and never executes blind writes.

- Correlates `C11` facts, `C21` assessment checks, `C25` benchmark results, Windows Event Logs (`FSLogix-Apps/Operational`, `TerminalServices`), and host performance counters.
- Runs allowlisted read-only probes (`workbench/remediate/scripts/Invoke-AvdDiagnosticProbe.ps1`) and scrubs tenant identifiers via `redact.js` before any optional BYO-LLM call.
- Produces human-approved remediation outputs: Day-2 fix blocks with preflight and rollback snapshots, plane-routed `C24` (`avd-remediation-plan/v1`) plans, and `workbench/` plan handoff packages.

## How it fits

It keeps [avd-inspect](avd-inspect.md) strictly control-plane and `Reader`-only while handling host-level incident triage and human-approved remediation inside `avd-toolkit`.

- Consumes pinned schemas and claims from `avd-toolkit/standards/`, `C11` facts from [avd-inspect](avd-inspect.md), and `avd-ops/brain/` estate memory.
- Bridges `C24` remediation plans to `avd-toolkit/deploy/` overlays and `avd-toolkit/workbench/`, writing unredacted incident bundles only to an adopter's private companion vault (`--vault`).

## Read more in the repo

Active code and documentation live in `avd-toolkit/workbench/remediate/`.

- [README and quick start](https://github.com/avd-ops/avd-toolkit/blob/main/workbench/remediate/README.md)
- [Design specification](https://github.com/avd-ops/avd-toolkit/blob/main/workbench/remediate/docs/spec.md)
- [Guardrails](https://github.com/avd-ops/avd-toolkit/blob/main/workbench/remediate/docs/guardrails.md)
