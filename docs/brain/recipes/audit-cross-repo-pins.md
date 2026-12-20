---
id: audit-cross-repo-pins
intent: Inspect L0 contract and pin edges across locally checked-out family repos to detect lag and co-change sets
position_files:
  - docs/organizational-second-brain-spec.md
  - docs/knowledge/decisions/0046-centralized-script-and-report-guardrails.md
  - docs/knowledge/decisions/0049-organizational-second-brain-architecture.md
gateway_checks:
  - scripts/kb/pin_graph.py
exit_criteria:
  - Every discovered pin edge carries an explicit source manifest reference
  - Pin lag report lists exact pinned commit vs upstream HEAD for each available repo
  - No unpinned edits are made directly to vendored files without updating their pin manifest
---

# Recipe: Audit cross-repo pins and co-change sets

## Steps

1. Run `python3 scripts/kb/pin_graph.py --markdown` from the `avd-ops` repo root (pass `--workspace <dir>` if sibling repos live elsewhere).
2. Inspect the `pinLag` table for consumers trailing their source repo's local `HEAD`.
3. Before modifying a shared schema or contract in `avd-assess`, list every downstream consumer from the `coChangeSet` output.
4. Keep pin bumps in separate reviewed PRs per consumer repo so failures stay isolated and attributable.
