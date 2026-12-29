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
   - Label unofficial shorthand explicitly at first use (e.g., `"v2"` when upstream says `"a new major generation"`), check `whats-new` / vendor announcements for recent rebrands or GA renames, and omit bot-walled or unreachable vendor deep links instead of guessing them.
6. **Sibling-repo catalog & reference parity (`avd-assess`):**
   - When a post cites `avd-assess` landscape counts, dev statuses, vendor names, or pinned Microsoft Learn references (`benchmarks/deployment-landscape.yaml`, `references/*.yaml`), verify parity against `avd-assess` before publishing. Never change blog-quoted catalog totals out of sync with `avd-assess` (either sync `avd-assess` in its own PR or note a post-ADR delta in a Tier 3 banner).
   - When syncing `avd-assess` after a blog fact-check, preserve existing machine `id` keys (solution and claim IDs) so `tools/diff_bundle.py` does not trigger a major breaking-change deprecation gate, verify live Learn `git_commit_id` pins (`scripts/verify_pins_pr.py`), and run `scripts/check_all.py` plus `scripts/bundle/build_bundle.py --check` after committing.
7. **External fact-check triage (zero unverified punts):**
   - Treat every external reviewer finding (and every *"could not confirm"* / *"ask the owner"* note) as an unverified hypothesis.
   - Check git log, PRs, GitHub Actions runs, `lifecycle.json`, and live MCP docs yourself before asking the owner anything -- escalate to the owner only for genuinely unrecorded decisions or blocked paywalled/bot-walled vendor pages.

## Multi-Model Review & PR Splitting

- **Pre-publish review gate:** Run **1** read-only internal adversarial review and **1** cold cross-family external review (prior findings omitted) before opening a PR for deep-dive or landscape posts.
- **Triage ledger before editing:** Consolidate findings from all reviewers into one numbered ledger (`Verified -- fix`, `Verified -- keep as-is`, `Refuted`, `Deferred to separate PR`) before modifying any post.
- **Series-wide sweep:** Whenever a verified fix touches a shared fact (licensing, sovereign-cloud boundary, repo lifecycle status, vendor name, or shorthand), search all sibling posts in `docs/blog/` for repeated occurrences before editing so the series stays consistent.
- **Split PRs by blast radius:** Keep (a) story-post content fixes (`docs/blog/*.md`), (b) digest generator or workflow changes (`scripts/site/draft-blog.mjs`, `.github/workflows/blog-digest.yml`), and (c) sibling-repo catalog sync (`avd-assess`) in separate PRs.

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

## Verification & PR Review Gate

1. Add `assistedBy: [...]` in front matter when another model/reviewer materially contributed (`docs/knowledge/curation.md`).
2. Confirm the first paragraph directly under every `#` and `##` heading (including new `## Corrections and updates` footers) is `<= 200` characters (`tests/site.test.mjs` `<p class="bl">` rule), and preserve contiguous non-overlapping UTC windows (`tests/blog.test.mjs`) when touching weekly digests.
3. Run `py -3 .claude/skills/avd-ops-pr-ship/scripts/pr_preflight.py --fix` and confirm `tests/site.test.mjs`, `tests/blog.test.mjs`, and `scripts/ops/test_workflow_skills.py` pass.
4. Before opening the PR, run 1 read-only pre-PR audit.
5. After opening the PR, triage and resolve any Copilot advisory review threads via `scripts/ops/pr_review_gate.py` (`triage` / `resolve`).
