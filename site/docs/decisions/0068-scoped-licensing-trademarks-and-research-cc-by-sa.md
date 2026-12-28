---
title: "0068. Scoped licensing, trademark policy, and CC BY-SA 4.0 for research"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0068-scoped-licensing-trademarks-and-research-cc-by-sa.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0068-scoped-licensing-trademarks-and-research-cc-by-sa.md
---

# 0068. Scoped licensing, trademark policy, and CC BY-SA 4.0 for research

Keep `avd-ops` code, workflows, site, and blog under MIT; reserve brand artwork via `TRADEMARKS.md` and `brand/LICENSE`; license off-site research prose (`docs/thesis/`, `docs/research/`) under CC BY-SA 4.0.

## Context and Problem Statement

Root MIT licensing covers brand artwork and research manuscripts alongside code, creating ambiguity around brand identity and commercial white-labeling of prose.

`avd-ops` is the public front door ([decision 0002](0002-avd-ops-is-the-front-door.md)) for ten public repositories following [decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md). Nine sibling MIT repositories call `.github/workflows/reusable-*.yml` and vendor CSS/JS/brand assets from `site/assets/`.

Because root `LICENSE` is MIT, it contains no trademark exclusion and places logo artwork and off-site thesis manuscripts under the same terms as code. Previously published MIT commits cannot be revoked, and copyright never protects underlying ideas or architecture.

## Considered Options

Four licensing postures were weighed after a multi-lab trade-off review.

- **Option 1: Keep everything MIT.** Zero friction, but leaves logo artwork under MIT copyright, omits an explicit trademark boundary, and allows closed white-labeling of thesis prose.
- **Option 2: Scoped licensing (keep root MIT).** Keep code, workflows, docs, and `docs/blog/` MIT (`scripts/kb/` Apache-2.0, fonts OFL-1.1); carve out brand artwork (`TRADEMARKS.md` + `brand/LICENSE`); apply `CC BY-SA 4.0` to `docs/thesis/` and `docs/research/` prose while keeping code and YAML MIT.
- **Option 3: Switch root code to Apache-2.0.** Adds Section 6 trademark exclusion and a defensive patent clause, but creates a larger cross-repo licensing change than needed when a dedicated `TRADEMARKS.md` closes the immediate brand gap.
- **Option 4: Copyleft (AGPL-3.0) or source-available (FSL-1.1 / BUSL-1.1) on apparatus.** Stops closed SaaS wrapping of new code going forward, but conflicts with the "open toolkit" posture, complicates nine MIT sibling repos, and deters enterprise AVD adoption without an active commercial product plan.

## Decision Outcome

Chosen option: "Option 2: Scoped licensing (keep root MIT)".

Why:

- **Irrevocable MIT history and sibling coupling:** Past MIT commits cannot be clawed back, and nine sibling MIT repos depend on `.github/workflows/reusable-*.yml` and `site/assets/`. Keeping root code, design tokens, and workflows MIT avoids compliance breakage.
- **Brand protection without breaking vendoring:** `TRADEMARKS.md` states that MIT grants no trademark rights and sets nominative-use rules (preserving [decision 0036](0036-relax-vendor-and-greenfield-stance-for-research.md) third-party trademark neutrality). `brand/LICENSE` reserves copyright on artwork in `brand/`, `brand-v3/`, and `site/assets/brand/` going forward from `2026-12-27`, without adding an extra file inside `site/assets/brand/` that would break `tests/brand.test.mjs` or `site/assets/MANIFEST.json`.
- **CC BY-SA 4.0 for off-site research prose:** `docs/thesis/` and `docs/research/` use `CC BY-SA 4.0` (ShareAlike, no NonCommercial clause), preventing closed vendor white-labeling while avoiding `NC` ambiguity for enterprise reading and open-access citation. Embedded code snippets, shell commands, and `docs/thesis/theses.yaml` stay MIT.
- **Keep `docs/blog/` under MIT:** Most posts in `docs/blog/` are automated weekly/daily digests and ADR summaries. Leaving `docs/blog/` MIT keeps the entire published `avd-ops.dev` site uniformly MIT and aligned with `site/robots.txt` (`Content-Signal: ai-train=yes, search=yes, ai-input=yes`). Individual authored research essays can still carry a per-post CC notice if needed later.
- **Prior-art license boundaries (`credits.json`):** The Phase 0 Workbench and MCP upstream validation audit (`2026-12-28`) verified MIT licenses on `microsoft/mcp`, `microsoft/mcp-azure-security-guide`, `microsoft/mcp-gateway`, `microsoft/RAMPART`, `microsoft/agent-governance-toolkit`, and `microsoft/azure-skills`, placed `modelcontextprotocol/ext-apps` (`MIT-to-Apache-2.0 / CC-BY-4.0` transition) strictly under `credits.json` `prior_art` (keeping `adopted` and `tooling` limited to settled OSI/OFL-1.1 licenses), and excluded no-license (`MarcelMeurer/WVD-Hydra`) and all-rights-reserved (`raandree/AvdFlightDeck`) repositories from `credits.json` and code reuse (reference/name only). See [Decision 0055](0055-avd-workbench-single-pane-of-glass.md) and [Decision 0057](0057-m365-copilot-tier1-integration.md) for the companion upstream alignment and live ACA `AllowAnonymous` smoke-test gate.

### Consequences

- Good, because all nine sibling MIT repositories keep calling `reusable-*.yml` and vendoring `site/assets/` with zero license change.
- Good, because the `avd-ops` name, tagline, and shield mark carry an explicit policy and future-only copyright reservation, and forks are directed to the Adopter Theme Customizer.
- Good, because off-site research manuscripts and writing plans require attribution and share-alike for prose adaptations without restricting embedded code or YAML.
- Good, because `docs/blog/` and the entire published site remain aligned with MIT and `site/robots.txt`.
- Bad, because `TRADEMARKS.md` clarifies policy intent rather than creating formal trademark registration; real enforcement against passing off still relies on common-law rights or future registration.
- Bad, because folder-level notices mean contributors must read `site/legal.html` or folder `LICENSE` files to distinguish MIT code, Apache-2.0 KB tooling, OFL-1.1 fonts, CC BY-SA 4.0 research prose, and reserved brand artwork.

## More Information

Revisit triggers:

- **Commercial product plan:** If `brain/` or `migration-factory/` develops a concrete plan to be sold or hosted commercially, isolate *new* commercializable components in a separate repository with an intentional license rather than relicensing `avd-ops`.
- **Passing-off incident:** A real brand-cloning or passing-off incident justifies formal trademark registration and legal counsel review, not a code relicense.
- **Employment/IP boundary:** Confirm personal employment/IP agreement terms before registering marks or pursuing commercial licensing.
- **External contributions:** If accepting outside PRs with an intent to relicense later, require contributor consent or a CLA (a DCO certifies inbound rights under the current license only).

Related files: `LICENSE`, `TRADEMARKS.md`, `brand/LICENSE`, `docs/thesis/LICENSE`, `docs/research/LICENSE`, `scripts/kb/NOTICE`, `site/assets/fonts/LICENSE`, `site/legal.html`, `CITATION.cff`, `credits.json`. Related decisions: [0055](0055-avd-workbench-single-pane-of-glass.md), [0057](0057-m365-copilot-tier1-integration.md).
