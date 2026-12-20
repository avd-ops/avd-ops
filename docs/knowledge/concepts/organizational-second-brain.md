---
title: "Organizational second brain"
summary: "How avd-ops and adopter private vaults apply Meta's four-pillar second brain with routing indexes, recipes, L0/L1/L2 graphs, and offline evaluations"
topic: concepts
status: verified
last_reviewed: 2026-12-20
---

# Organizational second brain

Plain Git files, deterministic routing, composable recipes, and offline checks for both `avd-ops` and adopter `avd-private` estate vaults.

<!-- more -->

`avd-ops` applies Meta's organizational second brain architecture across both scopes without databases or black-box model memory. See [decision 0049](../decisions/0049-organizational-second-brain-architecture.md) and the full [organizational second brain specification](https://github.com/avd-ops/avd-ops/blob/main/docs/organizational-second-brain-spec.md).

## Four pillars at two scopes

Both the public project and each private estate vault separate knowledge, recipes, evaluations, and feedback loops.

| Pillar | Public project (`avd-ops` + `avd-assess`) | Private adopter (`avd-private`) |
|---|---|---|
| Knowledge system | ADRs, `dimensions.yaml`, `fact-register.json` (`C15`), `docs/brain/routing.yaml`, validators | Estate ADRs, `glossary.md`, `routing.yaml`, `check_vault_health.py` |
| Reasoning recipes | `docs/brain/recipes/*.md` with position files and exit criteria | `recipes/*.md` (daily triage, incident diagnosis, blast radius, promotion) |
| Offline evaluations | `validate.py`, `graph_health.py --check-routing`, `pin_graph.py`, `audit_hygiene.py`, golden routing tests | `check_vault_health.py`, inventory/drift tests, promotion privacy gate |
| Self-improvement loop | Weekly pin/hygiene reports (decision 0039), `kb-curator`, `kb-capture` | Daily snapshots -> `drift/` & `health-history/` -> lessons -> redacted promotion PRs |

## L0, L1, and L2 graph layers

Privacy determines where graph data may live: public text at L0, private metadata at L1, and ephemeral topology at L2.

- **L0 (public):** KB link health (`graph_health.py`), `avd-assess` citation hygiene, and cross-repo pin/contract graphs (`pin_graph.py`).
- **L1 (private metadata):** Environments, redacted `C11`/`C21`/`C24` records, snapshots, count-delta `drift/`, `health-history/`, ADRs, lessons, and runbooks inside `avd-private`.
- **L2 (ephemeral topology):** Live resource dependencies and RBAC edges built in memory for blast-radius or root-cause analysis—never weakening `C11`'s count-only boundary.

## Where to go next

Start with the adopter vault walkthrough, then review the governance decisions and contract numbering.

- Stand up your own private vault: [Stand up and use an estate vault](../getting-started/estate-vault.md).
- Understand the standards dictionary: [avd-assess](../repos/avd-assess.md).
- Review why `avd-second-brain` stays frozen until Half A clears: [decision 0034](../decisions/0034-consolidate-control-planes-and-park-layers.md) and [decision 0049](../decisions/0049-organizational-second-brain-architecture.md).
- Note on contract numbering: `C25` remains `avd-benchmark-result/v1`; `C36` is reserved for the future estate RAID log (`avd-raid-log/v1`).
