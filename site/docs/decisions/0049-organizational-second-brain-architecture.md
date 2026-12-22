---
title: "0049. Organizational second brain architecture across avd-ops and adopter vaults"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0049-organizational-second-brain-architecture.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0049-organizational-second-brain-architecture.md
---

# 0049. Organizational second brain architecture across avd-ops and adopter vaults

Adopt Meta's four-pillar second brain across `avd-ops`, `avd-assess`, and `avd-private`, keep `avd-second-brain` frozen under 0034, and reserve `C36` for `avd-raid-log/v1`.

## Context and Problem Statement

`avd-ops` has three partially connected knowledge shapes without shared routing, recipes, centralized KB graph health, or cross-repo pin-lag checks.

In parallel, adopter vaults needed clearer operational hygiene (`inbox/` separated from automated daily health archives, `drift/` directories that stay valid and preserve findings/validation state, and provenance-backed estate graph edges instead of regex heuristics). Meanwhile, [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) keeps `avd-second-brain` runtime tooling frozen until Half A clears, and planning docs contained a contract-number collision where `C25` was used for both `avd-benchmark-result/v1` (authoritative in `avd-assess/contracts/`) and the proposed `avd-raid-log/v1`.

## Considered Options

Three options were weighed.

- **Keep the three fragmented knowledge/vault shapes as-is:** Avoids short-term work, but leaves routing implicit, KB graph checks confined to `avd-ops`'s site builder, pin drift opaque, and adopter vaults without hygiene checks or recipes.
- **Unfreeze `avd-second-brain` immediately to refactor vault, KB, and graph tooling together:** Keeps `avd_second_brain.ps1` and `Initialize-AvdPrivateRepo.ps1` in immediate lockstep, but breaks the proof gate established by [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) before Half A clears.
- **Adopt Meta's four-pillar architecture across all three angles while keeping `avd-second-brain` frozen (Phase 1):** Ships the unified spec, `avd-ops` `docs/brain/` routing/recipes/evals + L0 `graph_health.py`/`pin_graph.py`, `avd-assess` community SOT `routing.yaml`/recipes/evals/`llms.txt`/`check_routing.py`, and upgraded `Initialize-AvdPrivateRepo.ps1` scaffolding now; proves the vault layout live; and defers `avd-second-brain` porting and `C36` RAID implementation until post-Half-A.

## Decision Outcome

Chosen option: "Adopt Meta's four-pillar architecture across all three angles while keeping `avd-second-brain` frozen (Phase 1)".

Why: It delivers immediate compounding value across all three active angles (`avd-ops`, `avd-assess`, and adopter `avd-private` vaults) without reopening parked `avd-second-brain` or `avd-swarm` runtime work, and it aligns with [Decision 0046](0046-centralized-script-and-report-guardrails.md) by centralizing reusable graph and pin health checks in `avd-ops`.

- **Three angles, four pillars:** `avd-ops` (public project brain), `avd-assess` (public community SOT map via `routing.yaml`, `recipes/`, `evals/routing-golden.json`, `llms.txt`, and `check_routing.py`), and `avd-private` (private adopter estate brain) each separate structured knowledge files, composable recipes, deterministic offline evaluations, and compounding feedback loops.
- **L0/L1/L2 graph boundary:** Public L0 graphs (`graph_health.py`, `pin_graph.py`, `audit_hygiene.py`) contain zero tenant data; private L1 metadata lives solely in `avd-private`; live L2 topology stays ephemeral and never weakens `C11`'s count-only contract.
- **Vault hygiene & routing:** `inbox/` is strictly human-only (`/capture`); automated health archives move to `environments/<env>/health-history/`; `drift/` always exists and snapshot jobs preserve validation/findings state; `routing.yaml`, `recipes/`, and stdlib-only `scripts/check_vault_health.py` ship via `Initialize-AvdPrivateRepo.ps1`.
- **Resolve `C25` collision:** `C25` stays `avd-benchmark-result/v1`. `C36` is reserved for `avd-raid-log/v1` (Phase 2, after `avd-second-brain` unfreezes).

### Consequences

- Good, because humans and coding agents get deterministic routing, auditable recipes, golden regression tests, and visible pin lag at $0 cost with no database or vector store.
- Good, because [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) and [Decision 0039](0039-avd-assess-self-maintenance-loop.md) remain intact—no parked execution layers reopen prematurely.
- Bad, because Phase 1 temporarily keeps `Initialize-AvdPrivateRepo.ps1` ahead of `avd-second-brain/vault/avd_second_brain.ps1` until Phase 2 ports the layout back.

## More Information

Unified specification, concept overview, and related governance decisions.

- Full specification: [organizational-second-brain-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/organizational-second-brain-spec.md)
- Concept page: [organizational-second-brain.md](../concepts/organizational-second-brain.md)
- Related decisions: [0001](0001-adopt-the-2ndbrain-format.md), [0032](0032-decouple-adopter-operations-from-github-actions.md), [0034](0034-consolidate-control-planes-and-park-layers.md), [0039](0039-avd-assess-self-maintenance-loop.md), [0046](0046-centralized-script-and-report-guardrails.md)
- Adopter repo guide: [private-companion-repo.md](https://github.com/avd-ops/avd-ops/blob/main/docs/private-companion-repo.md)
