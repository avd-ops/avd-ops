---
id: add-decision-and-kb-update
intent: Record a platform decision (MADR 4), connect it into the KB link graph, and pass all offline checks
position_files:
  - docs/knowledge/decisions/README.md
  - docs/knowledge/decisions/template.md
  - docs/guardrails.md
gateway_checks:
  - scripts/kb/build.py
  - scripts/kb/validate.py
  - scripts/kb/graph_health.py
exit_criteria:
  - Decision uses next sequential number and valid MADR 4 sections
  - Related concept or getting-started pages link to the decision (no orphans)
  - build.py, validate.py, graph_health.py --check-routing, and build-docs.mjs all exit 0
---

# Recipe: Add a decision and update the KB graph

## Steps

1. Check the latest number in [decisions/README.md](../../knowledge/decisions/README.md) and copy [template.md](../../knowledge/decisions/template.md).
2. Write the decision in American English with zero secrets, real IDs, emails (except `user@contoso.com`), or private repo references.
3. Update or add the corresponding concept/topic page and link both ways so no page becomes an orphan or dead end in `graph_health.py`.
4. Run `python3 scripts/kb/build.py`, `python3 scripts/kb/validate.py`, `python3 scripts/kb/graph_health.py --check-routing`, and `node scripts/site/build-docs.mjs`.
5. Run `npm test` to confirm `tests/graph-health.test.mjs` and `tests/site.test.mjs` pass cleanly.
