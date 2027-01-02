@AGENTS.md

# CLAUDE.md

avd-ops: the front door for the three active `avd-ops` repositories (`avd-ops`, `avd-inspect`, `avd-toolkit`, decision 0002, ADR 0084). It holds the website, published from `site/` to https://avd-ops.dev/ by `.github/workflows/pages.yml`, the onboarding and user docs, and platform/cross-repo governance decisions (decision 0017) as a knowledge base in `docs/knowledge/` (2ndbrain format, an Obsidian vault) that `scripts/site/build-docs.mjs` renders to `site/docs/`. Each active repo stays the source of truth for its own code and implementation lessons; pages here explain and link. The zero-credential `Azure/FederalAVD` paste-back deployment stepper lives in `site/deploy/` (ADR 0064); `avd-toolkit` (`deploy/`) hosts the active CLI, agent, and MCP landing-zone front door (ADR 0078, ADR 0084).

## Validate before pushing
```bash
npm ci
node scripts/site/build-docs.mjs     # after any change in docs/knowledge/
node scripts/site/build-credits.mjs  # after any change in credits.json (before apply-shell)
node scripts/site/sync-disclaimer.mjs && node scripts/site/design-manifest.mjs && node scripts/site/build-kit.mjs  # after any change in disclaimer.json or site/assets/ (mirror, manifest, templates/)
python3 scripts/site/brand_lockups.py  # after changing the mark or the fonts (pip install fonttools brotli); then keep brand/profile.json equal (tests/brand.test.mjs)
python3 scripts/kb/build.py && python3 scripts/kb/validate.py && python3 -m unittest discover -s scripts/kb
python3 scripts/math/build_math.py --check && python3 -m unittest discover -s scripts/math  # requires scripts/kb/requirements.txt (verify.py scripts are pure stdlib)
node --test "tests/*.test.mjs"
```

## Workflow skills
Shared agent skills live in `.claude/skills/` and are shared directly across Claude Code, Antigravity (via `.agents/skills.json`), and GitHub Copilot (native discovery). GitHub Copilot also uses `.github/copilot-instructions.md`, `.github/instructions/`, `.github/agents/`, `.github/prompts/`, `.github/hooks/avd-ops.json`, and `.github/workflows/copilot-setup-steps.yml`:
- `avd-ops-pr-ship`: ordered site/KB regeneration, offline CI checks, PR-text hygiene and `kb-capture` preflight, and batched CI watching.
- `avd-ops-release-train`: ADR 0029 single-repo SemVer cuts, Patch Tuesday + 7d release trains, owner-only tag handoff, BOM, and `releases.html` refresh.
- `avd-ops-family-sync`: reusable workflow 40-char SHA + `tools-ref` audits, L0 `PINS.json`/`*.lock.json` lag, `Makefile` drift, and `family-check.mjs`.
- `avd-ops-org-cadence`: local/online org sweep, batched multi-PR checks, weekly blog digest drafting, tracking issue triage, and safe post-merge sync.
- `avd-ops-wsl-runner`: private-repo-only WSL2 self-hosted GitHub Actions runner setup, Admin Protection/`systemd` diagnostics, recovery, and `AVD_RUNNER` switching.
- `avd-ops-gh-governance`: static/online GitHub governance audits (rulesets, push protection, labels, Dependabot/SBOM sync, Actions hardening, rate limits, PS 5.1 safe `gh` patterns).
- `avd-ops-blog-fact-check`: pre-publish verification, multi-model review triage, series-wide sweeps, 3-tier post-publication corrections, and `avd-toolkit` (`standards/`) catalog parity for `docs/blog/` deep-dive and landscape posts.
- `2ndbrain-kb` / `brand-profile`: KB curation conventions and `brand/profile.json` design guidance.

## Rules
- Every page keeps the research-only notice and the invitation to contribute and fork before its first section; every relative link resolves; every command block stands alone in Cloud Shell (avd-landing-zone lesson 0015). `tests/site.test.mjs` checks all of it.
- Platform and cross-repo governance decisions live in `docs/knowledge/decisions/`; internal-only builder notes that should not publish to `avd-ops.dev` go in `docs/platform/` (outside `docs/knowledge/`).
- `site/docs/` is generated: edit the Markdown in `docs/knowledge/`, never the HTML. The shell around every page (brand bar, side list, notice, footer) comes from `scripts/site/shell.mjs`: edit it there and run `node scripts/site/apply-shell.mjs`, never by hand in a page. Links between pages are relative Markdown links, not `[[wikilinks]]`, so the same files work in the validator, on GitHub, on the site and in Obsidian. Every page links or is linked (the test fails on an orphan).
- `repos.json` is the one list of public AVD repos. A new public repo gets an entry, a page in `docs/knowledge/repos/` and the avd-ops line under its README title. Private repos stay unbranded and off the site.
- The AVD repos never name the projects listed in `repos.json` `banned`; the tests check this repo and `family.yml` checks the others weekly.
- Neutral, factual naming of third-party VDI/AVD vendors and products (e.g., Citrix, Nerdio, Omnissa, Login VSI / Login Enterprise, Parallels, Goliath, and released Liquidware tools) is permitted across `avd-ops.dev`, `docs/knowledge/`, `docs/research/`, and `docs/thesis/` ([Decision 0036](docs/knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md), amending [Decision 0035](docs/knowledge/decisions/0035-unretire-avd-benchmark-and-formalize-research-boundaries.md)), with no implied endorsement, SLA, or affiliation, and zero bundled proprietary binaries or unlicensed code. Private repo names in `repos.json` (`banned`) stay forbidden everywhere, and `docs/thesis/` stays off `site/`.
- No tenant, subscription or object IDs; private, tenant, employer, or customer domains; external font CDNs (zero Google Fonts everywhere, including `templates/artifact.html`, amending decision 0007 per decision 0070); third-party trackers or external assets; emails; secrets; or employer or customer names. The shell allowlist stays `avd-ops.dev`, `avd-ops.app`, `github.com`, and `prignano.ai` (the owner's credit line in the shell footer, Nick 2026-10-21), with a narrow carve-out in `site/privacy.html` only for the dedicated role mailbox `privacy@avd-ops.dev` and official Cloudflare (`www.cloudflare.com/privacypolicy/`) and GitHub (`docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement`) privacy-policy links. Primary public vendor, standards, and license documentation URLs (for example `learn.microsoft.com`, `creativecommons.org`, RFCs, and official vendor product docs) are allowed as citations in `docs/knowledge/`, `docs/blog/`, `math/`, and `docs/research/`.
- Notices come from `disclaimer.json` profiles (`labOnly` for lab/deployment repos; `readonly` for read-only inspection repos). The README warning and LICENSE stay.
- American English.
