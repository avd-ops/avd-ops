---
title: "0005. One app shell for every avd-ops page, vendored as a pinned copy"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0005-one-app-shell-for-every-page.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0005-one-app-shell-for-every-page.md
---

# 0005. One app shell for every avd-ops page, vendored as a pinned copy

Every avd-ops page and portal opens in one shared shell, and other repos take a pinned copy of it.

## Context and Problem Statement

The site and the two portals each looked and moved differently, worst on a phone.

The avd-ops pages shared colors and fonts (design system 1.x), but avd-ops.dev, the docs, the
deployment portal and the assessment portal each had their own header and navigation. On a phone the
site's nav wrapped to three lines with 24px links, and the research notice was the largest thing on every
page. Moving from the site to a portal looked like changing products. How should every family UI share
one frame, without making avd-landing-zone and avd-current-state depend on avd-ops?

## Considered Options

Three options were weighed.

- Tune-up: keep the 1.x layout, fix the nav, widths and touch sizes
- Control plane: one app shell (brand bar with a Docs, Deploy and Assess switcher, a side list that
  becomes a drawer, a one-line notice) for the site and every portal
- Cloud Shell: a dark-first, terminal-styled look across every page

## Decision Outcome

Chosen option: "Control plane".

Why: only a shared shell makes the site and the portals one
product with one way to move between them, and it keeps the colors, fonts and logo already chosen.
The owner picked it from a rendered proposal with all three options on 2026-10-21.

- **One shell, written once.** `site/assets/avd-ops-shell.css` and `theme.js` in avd-ops; on
  avd-ops.dev, `scripts/site/shell.mjs` writes it into the docs and the hand-written pages, so the side
  list is the same everywhere (a test checks it).
- **Pinned copies, never a dependency.** Other repos vendor the files listed in
  `site/assets/MANIFEST.json` at a tag and record their hashes in their own lock file. Nothing loads
  from avd-ops.dev at run time or in CI, so the self-contained pair keeps working without avd-ops.
- **Touch first.** Controls in the shell are at least 44px on touch screens; the side list is a drawer
  below 64rem (iPad portrait and phones).
- **The notice stays whole.** It is one line under the bar that opens to the full text, and the full
  text stays in every page.

### Consequences

- Good, because the portals get the same frame by re-vendoring, one pull request per repo.
- Good, because a fork that hosts a portal itself can set its own switcher links.
- Bad, because the portals' headers change markup when they move onto the shell; their logic
  (`portal-core.js`, the state line, report redaction) must not change in the same pull request.

## More Information

Links, open questions and what changed later.

- [Design system](https://github.com/avd-ops/avd-ops/blob/main/docs/design-system.md) has the tokens, components, files and the copy steps.
- The switcher leaves out avd-buddy (renamed to `avd-assistant` on 2026-11-17) until the app is published (owner, 2026-10-21).
- The footer carries the owner's credit line, "A prignano.ai production" (owner, 2026-10-21).
- Design system 2.3.0 (owner, 2026-10-21): the notice moved into the brand bar as a pill that opens
  to the full text under the bar, because a row of its own took too much space. The full text still
  stays in every page (a test checks it sits inside `header.bar`). The bar grew to 72px with the
  brand as in the horizontal lockup (mark, word, "Deploy quietly"); on phones it is 60px and the
  notice is a round button, so the switcher, notice and both buttons fit 360px. The page column now
  starts on the same line as the side list, and the menu button no longer shows on wide screens
  (`.shell .menu` lost to the more specific bar button rule; it is now `.shell header.bar .menu`).
- Also in 2.3.0 (owner, 2026-10-21): the theme moved to a mechanical, typewriter type: Space Mono
  for headings and IBM Plex Mono for text, controls and code. The logo keeps its own faces
  (Schibsted Grotesk for the word, JetBrains Mono for the tagline, as `--wordmark` and `--tagline`).
  Labels lost their tracked capitals, and pages no longer put a label above their title, after a
  frontend design pass.
- Design system 2.4.0 (owner, 2026-10-21): headings use the logo's face, Schibsted Grotesk, in place
  of Space Mono, which the owner did not like for headers; text, controls and code stay IBM Plex Mono.
- Design system 2.4.1 (2026-10-21, applying 2.4.0 to the portals): the portal components and
  the Run in title lose the last tracked mono capitals (stage phase labels, step labels, terminal labels,
  table headers), as 2.3.0 did for the site's labels. Status pills keep theirs. Both portals put the
  notice in the bar, so `.portal p.disclaimer` is removed, and the notice also closes when focus leaves it.
- Design system 2.5.0 (owner, 2026-10-21): "one screen at a time" and "bottom line first, in plain
  words, like a chat reply" become rules. The portal components gain the wizard: a slim head, a progress
  bar grouped by phase, one step that fills the screen, a "+ more" disclosure, the reply to a paste,
  Back and Next along the bottom on every screen size, and sheets for Settings and Resume. The deployment
  portal uses it first; the docs follow in a later change.
- Design system 2.6.0 (owner, 2026-10-22): a serif reading face, Source Serif 4, as `--prose` and the
  `.prose` class, for long reading text only: the standards library's articles, claims and reference
  lists, which are read like a paper. Headings, controls, labels and code keep their faces.
- Design system 2.7.0 (owner, 2026-10-22): text fills the box it sits in on desktop. `--measure`
  becomes the shell width (76rem), and the narrow caps on portal ledes, intros, step text and
  "+ more" and on the home hero are gone, so a paragraph ends where its card and divider end.
- Design system 3.0.0 (owner's brand v3 brief, 2026-11-15): "Deploy quietly" as an identity. A
  cool, teal-tinted neutral hierarchy with `--raised`, `--hairline`, `--grid` and `--accent-line`;
  structure in hairlines, not shadows; one type scale (`--fs-*`) with tight display tracking and
  tabular figures; the last all-caps pill labels go; maturity becomes a ring that fills. The switcher
  gains Migrate and takes its own row of 44px tabs below 60rem; the side list is four tiers, with the
  ecosystem grouped by architectural layer from `layer` in repos.json; the home page gets a system
  figure and a layer matrix written from the same list. Major, because the side list markup and the
  bar's height on narrow screens change for every page that vendors the shell.
- Design system 3.1.0 (2026-12-21): body and UI copy move from IBM Plex Mono to self-hosted Inter
  (weights 400–700, OFL-1.1) at `1rem` filling `--measure` (`76rem`) per the 2.7.0 rule (removing
  `max-width: var(--reading)` caps from `site.css` intros, notes, `.col` prose, release notes, and
  blog articles while keeping the `--reading` token available in `avd-ops.css`), keeping IBM Plex Mono
  for code, IDs, and tabular metrics; `header.bar` follows light and dark themes via `--shell` and
  `--shell-tag` (meeting WCAG AA in both themes); the brand lockups and profile align on the
  tagline "See, then act"; the switcher updates to Docs, Assess, Benchmark, Blog, and Status
  per [Decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md); and
  `.blog-post` fixes its mobile grid overflow. The persistent left sidebar is removed so body content
  uses the full `--page` (`76rem`) width matching the header and footer; the four-tier Pages list opens
  as a right-side slide-over drawer from the menu button at every viewport width (with a close button,
  `--brand-ink` backdrop scrim, and no-JS fallback below `<main>`). `avd-ops-portal.css` likewise drops
  the `14rem` left `.wz-rail` sidebar on desktop so portals render full-width (`--page`) with the portal
  header, tools, and horizontal `ol.wz-progress` bar over the step. Re-vendor checklist for sibling repos
  (`avd-landing-zone`, `avd-current-state`, `avd-benchmark`, `avd-linecheck`) is tracked in `docs/design-system.md`.
