---
title: "avd-swarm"
summary: "Archived read-only stub: governed Desktop DevOps agents, AVD Workbench, and remediate/ moved to avd-toolkit (workbench/, ADR 0084)"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/avd-swarm.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/avd-swarm.md
---

# avd-swarm

Archived read-only stub ([ADR 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)): governed Desktop DevOps agents, AVD Workbench, and `remediate/` now live in [avd-toolkit](avd-toolkit.md) (`workbench/`).

The historical [avd-ops/avd-swarm](https://github.com/avd-ops/avd-swarm) repository stays archived read-only to preserve historical references. Active `workbench/` development and `workbench/v*` releases continue in [avd-ops/avd-toolkit](https://github.com/avd-ops/avd-toolkit) alongside the Zone B portal at [workbench.avd-ops.app](https://workbench.avd-ops.app/).

## What it did

Historically, specialist Desktop DevOps agents read and proposed changes while every write required an approved plan behind one kill switch.

- Coordinated specialist agents (`readiness`, `deploy`, `hosts-and-cloudpcs`, `intune-policy`, `images-and-apps`, `users-and-access`, `cost-and-licensing`) and `C9` Environment-gated plans.
- Added L0–L3 oversight (`gate/avd_gate/`), offline SOT citation-integrity gates (`scripts/claim_check.py`), offline `Azure/agentops` CI evals (`scripts/agentops_eval.py`), and folded `remediate/` under ADR 0056.

## How it maps to avd-toolkit

All active Workbench, `avd-swarm-mcp`, `gate/`, and `remediate/` code moved to `avd-toolkit/workbench/`, with Zone B split onto `https://workbench.avd-ops.app/`.

- Consumes redacted `C11`/`C12` facts from `avd-ops/brain/` and [avd-inspect](avd-inspect.md) and checks live state before any proposed write.
- Serves Zone B (`https://workbench.avd-ops.app/`) on its own origin while Zone A static portals (`/interrogate/`, `/assess/`, `/status/`, `/deploy/`, `/benchmark/`) stay on `https://avd-ops.app/`.

## Read more in the repo

Active Workbench code lives in `avd-toolkit/workbench/`; the archived stub preserves historical links.

- [Active repo: avd-ops/avd-toolkit (`workbench/`)](avd-toolkit.md)
- [AVD Workbench (Zone B)](https://workbench.avd-ops.app/)
- [Archived stub README](https://github.com/avd-ops/avd-swarm/blob/main/README.md)
