---
applyTo: "docs/knowledge/**,docs/blog/**"
---

# Knowledge Base and Blog Rules

- **Edit sources, never generated HTML:** Author Markdown in `docs/knowledge/` and `docs/blog/`. Never hand-edit `site/docs/` or `site/blog/`.
- **Match JSON Schemas:** Topic pages must have YAML front matter conforming to `docs/knowledge/schema/page.schema.json` with `title` matching the `#` H1. Decision records must conform to `docs/knowledge/schema/decision.schema.json` (`additionalProperties: false`: only `status`, `date`, `decision-makers`, `consulted`, `informed`, `review` — never `id`, `title`, `deciders`, or `tags`) with MADR headings (`## Context and Problem Statement`, `## Considered Options`, `## Decision Outcome`).
- **One-screen-at-a-time bottom lines (`tests/site.test.mjs`):** Keep the first sentence/paragraph directly under every `#` and `##` heading `<= 200` characters (`build-docs.mjs` renders it as `<p class="bl">`); verify lengths deterministically on draft ADRs before finishing.
- **Links and graph hygiene:** Use relative Markdown links only—never `[[wikilinks]]`. Ensure every new KB page is linked from or links to another page so `site/docs/graph.json` has zero orphans.
- **No leaks or banned names:** Never include secrets, emails (other than documented placeholders), public IPv4 addresses, tenant/account IDs, disallowed domains, or `repos.json` `banned` names.
- **Regenerate in topological order:** After edits, run `python3 .claude/skills/avd-ops-pr-ship/scripts/pr_preflight.py --fix` (or `py -3` on Windows) so KB indexes, `site/docs/`, `site/blog/`, agent-readiness files, and `llms.txt` stay in sync.
- **Blog front matter escaping:** Escape generated YAML front matter scalars with `JSON.stringify` so backslashes and quotes stay valid.
- **Blog bylines (`docs/knowledge/curation.md`):** Include explicit attribution front matter on story posts (`writtenBy: "Gemini"`, `author: "Nick Prignano"`, and optional `assistedBy: ["Claude"]` when another model/reviewer helped; automated digests use `writtenBy: "avd-ops auto-blog"`). See `docs/knowledge/curation.md` for custom `writtenRole`, `reviewedRole`, `authorUrl`, and `byline` overrides.
- **Deep-dive / landscape blog posts:** Verify sovereign-cloud and negative platform claims against live Microsoft Learn (do not assert Secret/Top Secret unavailability from public US Gov docs), pin third-party GitHub source citations to full 40-character commit SHAs with exact repo-relative blob paths, and run 1 read-only adversarial review before opening the PR.
