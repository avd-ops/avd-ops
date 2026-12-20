# `avd-ops` Reasoning Recipes

Composable, human-auditable reasoning workflows paired with [`../routing.yaml`](../routing.yaml) under [Decision 0049](../../knowledge/decisions/0049-organizational-second-brain-architecture.md).

Each recipe declares:
- **`id`** and **`intent`** (matching a route in `routing.yaml`)
- **`position_files`** (authoritative guidance and decisions to load first)
- **`gateway_checks`** (deterministic verification scripts to run before finishing)
- **`exit_criteria`** (measurable completion checks)

## Index

- [`stand-up-adopter-vault.md`](stand-up-adopter-vault.md) — Bootstrap or upgrade an adopter `avd-private` companion repository
- [`add-decision-and-kb-update.md`](add-decision-and-kb-update.md) — Author a MADR 4 decision record, link it into the KB graph, and validate
- [`audit-cross-repo-pins.md`](audit-cross-repo-pins.md) — Audit cross-repo `PINS.json` / lock-file lag and co-change sets
