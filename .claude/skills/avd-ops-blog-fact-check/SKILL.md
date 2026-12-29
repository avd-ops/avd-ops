---
name: avd-ops-blog-fact-check
description: "Pre-publish verification and post-publication corrections workflow for avd-ops technical deep-dive and landscape blog posts. Use when drafting, fact-checking, reviewing external reviewer reports, or applying post-publish corrections to docs/blog/*.md."
---

# avd-ops Blog Fact-Check & Corrections

Run this checklist before opening a PR for any deep-dive or landscape post in `docs/blog/`, and when processing external fact-check reports (Claude, Grok, or reader feedback).

## Pre-Publish Verification Checklist

1. **Newest GA API vs. provider pin (never conflate):**
   - Check `Azure/azure-rest-api-specs` (`stable/` and `preview/`) for the newest GA API version -- do not assume an IaC provider's pinned API version (e.g., `azurerm`) is the newest GA API.
   - Check the latest major release of every named Terraform provider against AVM module constraints (`terraform.tf` / `versions.tf`), and check Bicep/AVM module registry versions (`br/public:...`) and `resource ...@<apiVersion>` pins for Bicep posts.
2. **Microsoft Learn contradiction pair check:**
   - Before writing any flat "No", "n/a", or "X only" claim, check **both** the service-description / prerequisites page **and** the feature / overview page via `microsoft-learn` MCP (`microsoft_docs_search` -> `microsoft_docs_fetch`) when available, or by opening both live Microsoft Learn pages directly.
   - When two Learn pages disagree, state the conflict explicitly, link both pages, and do not pick a side.
3. **Sovereign-cloud & Graph boundary check:**
   - Verify `learn.microsoft.com/graph/deployments`: **GCC** uses worldwide `graph.microsoft.com` and is **not** a Graph national cloud (GCC High, DoD, China are). When docs say "not in national clouds", mark GCC as *"not documented for GCC; verify in tenant"*, not "no".
   - Check the exact columns on `azure-government/documentation-government-product-roadmap`. Do not extrapolate IL6 (Secret) evidence to Top Secret; state *"confirm with your Microsoft account team"*.
4. **Full upstream inventory & 40-char SHA pinning:**
   - When counting resources in a third-party GitHub repo (e.g., `Microsoft365DSC`, `deploymenttheory`), enumerate the full directory tree (`get_file_contents` on directory paths or the Git Trees API `/git/trees/<sha>?recursive=1`) -- never count from content search, memory, or a partial README list -- and note any source-only vs. registry-published split.
   - Pin every third-party GitHub blob citation to a full 40-character commit SHA with exact repo-relative path.
5. **Publish-day repo status & self-consistency:**
   - Re-read `lifecycle.json` on publish day so repo statuses (`active` / `maintenance` / `dormant` / `archived`) match the repo registry.
   - Cross-check every summary table row against its matching prose section in the same post so tables and body never contradict each other.
   - Give every price, licensing inclusion date, EOL tier, FedRAMP status (`Ready` vs. `In Process` vs. `Authorized`), and negative claim its own primary citation.
6. **External fact-check triage (zero unverified punts):**
   - Treat every external reviewer finding (and every *"could not confirm"* / *"ask the owner"* note) as an unverified hypothesis.
   - Check git log, PRs, GitHub Actions runs, `lifecycle.json`, and live MCP docs yourself before asking the owner anything -- escalate to the owner only for genuinely unrecorded decisions or blocked paywalled/bot-walled vendor pages.

## Post-Publication Corrections (3-Tier Policy)

Never delete/reissue a published post and never leave inline `~~strikeouts~~` in reference tables or prose.

- **Tier 1 (Silent in-place):** Typos, missing citations, minor wording polish, company rebrands.
- **Tier 2 (Clean in-place + dated footer):** Material factual fixes, licensing/API updates, or omitted caveats. Fix the table/prose cleanly and append at the bottom (keeping the first paragraph under `##` at `<= 200` chars for `tests/site.test.mjs`):

  ```markdown
  ## Corrections and updates

  Material factual fixes applied after initial publication are logged below.

  - **YYYY-MM-DD:** <1-line summary of what changed and why>.
  ```

- **Tier 3 (Top dated banner, preserve history):** Post-publish status changes on dated essays (e.g., a later ADR changing repo lifecycle). Leave the original narrative intact and insert near the top:

  ```markdown
  > **Update (Month DD, YYYY):** <concise status change with ADR/PR link>.
  ```

## Verification Before Opening PR

1. Add `assistedBy: [...]` in front matter when another model/reviewer materially contributed (`docs/knowledge/curation.md`).
2. Run `py -3 .claude/skills/avd-ops-pr-ship/scripts/pr_preflight.py --fix` and confirm `tests/site.test.mjs` and `scripts/ops/test_workflow_skills.py` pass.
