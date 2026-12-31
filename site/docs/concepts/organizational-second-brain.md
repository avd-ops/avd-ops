---
title: "Organizational second brain"
summary: "How avd-ops, avd-toolkit (standards/), and adopter vaults realize Meta's four-pillar second brain with routing indexes, recipes, L0/L1/L2 graphs, and offline checks"
topic: "concepts"
status: "verified"
canonical: https://avd-ops.dev/docs/concepts/organizational-second-brain.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/concepts/organizational-second-brain.md
---

# Organizational second brain

Plain Git files, deterministic routing, composable recipes, and offline checks across `avd-ops`, `avd-toolkit/standards/`, and adopter `avd-private` vaults.

`avd-ops` applies Meta's organizational second brain architecture across three complementary scopes without databases or black-box model memory. See [decision 0049](../decisions/0049-organizational-second-brain-architecture.md) and the full [organizational second brain specification](https://github.com/avd-ops/avd-ops/blob/main/docs/organizational-second-brain-spec.md).

## Four pillars across three angles

Each angle owns one scope — project governance, community Source-of-Truth (SOT) mapping, or private estate memory.

| Pillar | `avd-ops` (Project Brain) | `avd-toolkit/standards/` (Community SOT Map) | `avd-private` (Adopter Vault) |
|---|---|---|---|
| Knowledge system | ADRs, `repos.json`, `docs/brain/routing.yaml`, guardrails | `methods/*.md`, `dimensions.yaml`, `fact-register.json` (`C15`), `routing.yaml`, `llms.txt` | Estate ADRs, `glossary.md`, `routing.yaml`, `check_vault_health.py` |
| Reasoning recipes | `docs/brain/recipes/*.md` | `recipes/*.md` (mapped to `ref:`, `obs:`, `gap:`) | `recipes/*.md` (triage, diagnosis, blast radius, promotion) |
| Offline evaluations | `validate.py`, `graph_health.py --check-routing`, `pin_graph.py`, `routing-golden.json` | `check_all.py`, `check_routing.py`, `audit_hygiene.py`, `routing-golden.json` | `check_vault_health.py`, inventory/drift tests, promotion privacy gate |
| Self-improvement loop | `kb-curator`, `kb-capture`, `pin_graph.py` | Weekly `pins.yml` + `audit_hygiene.py` (decision 0039), `C25` evidence PRs | Daily snapshots -> `drift/` & `health-history/` -> lessons -> redacted promotion PRs |

## L0, L1, and L2 graph layers

Privacy determines where graph data may live: public text at L0, private metadata at L1, and ephemeral topology at L2.

- **L0 (public):** KB link health (`graph_health.py`), `avd-toolkit/standards/` SOT routing and citation hygiene (`check_routing.py`, `audit_hygiene.py`), and cross-repo pin graphs (`pin_graph.py`).
- **L1 (private metadata):** Environments, redacted `C11`/`C21`/`C24` records, snapshots, count-delta `drift/`, `health-history/`, ADRs, lessons, and runbooks inside `avd-private`.
- **L2 (ephemeral topology):** Live resource dependencies and RBAC edges built in memory for blast-radius or root-cause analysis — never weakening `C11`'s count-only boundary.

## Where to go next

Start with the community SOT map or the adopter vault walkthrough, then review the governance decisions.

- Explore the community SOT map: [avd-toolkit (`standards/`)](../repos/avd-toolkit.md).
- Stand up your own private vault: [Stand up and use an estate vault](../getting-started/estate-vault.md).
- Review how [decision 0053](../decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) and [decision 0056](../decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.md) folded estate memory into `avd-ops/brain/` and [decision 0049](../decisions/0049-organizational-second-brain-architecture.md) reconciliation.
- Note on contract numbering: `C25` remains `avd-benchmark-result/v1`; `C36` is reserved for the future estate RAID log (`avd-raid-log/v1`).
