---
name: kb-entry
description: "Draft or update a verified docs/knowledge page or MADR decision record and rebuild site docs."
agent: avd-ops-kb-curator
argument-hint: "[topic or ADR title]"
---

Create or update the requested knowledge base entry: $input

1. Follow `.claude/skills/2ndbrain-kb/SKILL.md` and `.github/instructions/docs-kb.instructions.md`.
2. Run `python3 scripts/kb/prior_art.py "<topic>"` (or `py -3` on Windows) to check existing docs and avoid duplicating sibling KB pages.
3. Update the existing topic page when one fits, or add a new MADR decision record under `docs/knowledge/decisions/` matching `schema/decision.schema.json`.
4. Keep the opening line directly under every `#` and `##` heading `<= 200` characters, use relative links only, link the page to avoid orphans, and keep content public-safe.
5. Run `python3 .claude/skills/avd-ops-pr-ship/scripts/pr_preflight.py --fix` and report exact verification results.
