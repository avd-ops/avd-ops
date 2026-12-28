---
applyTo: "site/**,scripts/site/**,templates/**,brand/**,workers/**"
---

# Site, Assets, Templates, and Workers Rules

- **Never hand-edit generated or locked files:**
  - `site/docs/` is built from `docs/knowledge/` (`scripts/site/build-docs.mjs`).
  - `site/blog/` is built from `docs/blog/` (`scripts/site/build-blog.mjs`).
  - `site/credits.html` is generated from root `credits.json` (`node scripts/site/build-credits.mjs`, run before `apply-shell.mjs`).
  - Shell chrome (header bar, switcher, side nav, notice, footer) lives in `scripts/site/shell.mjs`; run `node scripts/site/apply-shell.mjs` after changes.
  - `site/data/security-review.json` and `site/data/standards/*` are SHA-256 locked snapshots of `avd-assess`—never edit them by hand.
- **Strict HTML/SVG/CSS safety (`tests/site.test.mjs`):**
  - No inline `<style>`, `style=""`, inline `<script>`, `on*=` event handlers, `<foreignObject>`, or `javascript:` / `data:text/html` URIs.
  - Script tags may only load local `assets/*.js`.
  - Keep all colors in the light and dark token blocks of `site/assets/avd-ops.css` (zero stray hex values in `site.css`, `avd-ops-shell.css`, or `avd-ops-portal.css`).
  - Keep third-party font CDNs (including `fonts.googleapis.com` and `fonts.gstatic.com`) out of all published pages and starters, including `templates/artifact.html` (Decision 0070). Narrow carve-out in `site/privacy.html` only: `privacy@avd-ops.dev` and official Cloudflare/GitHub privacy-policy links.
- **Standalone Cloud Shell command blocks:** Every `<pre>` command block on published site pages must stand alone in Cloud Shell (`git clone https://github.com/(avd-ops|nickprignano)/...`, `Set-Location ~/...; git checkout -q ...; git pull -q --ff-only`, no `...` placeholders, no bash `\` line continuations).
- **Keep `pages.yml` npm-free:** `.github/workflows/pages.yml` deploys `site/` without `npm ci`. Scripts importing npm packages (such as `marked`) run in PR builds and `--check` tests, not in `pages.yml`.
- **Keep notices and trademarks:** Preserve the profile-appropriate notice from `disclaimer.json` (`labOnly` vs `readonly`), credit line, and third-party trademark neutrality (`Decision 0036`). Never add official partner, certified partner, or SLA guarantee wording.
- **Regenerate and verify:** Run `python3 .claude/skills/avd-ops-pr-ship/scripts/pr_preflight.py --fix` and `node --test "tests/*.test.mjs"` after edits.
