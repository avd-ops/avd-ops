# avd-ops design system

One look and one frame for every public AVD page: `avd-ops.dev`, `/deploy/` and `/linecheck/` in `avd-ops`, `/interrogate/`, `/assess/`, and `/status/` in `avd-inspect`, and AVD Workbench (`workbench.avd-ops.app`) plus `/benchmark/` in `avd-toolkit`. It is a token stylesheet, the app shell every page opens in, a stylesheet for guided portal pages, theme and adopter-palette scripts (`theme.js`, `portal-theme.js`, `adopter-palettes.css`), the fonts, and the brand files (`brand/avd-buddy-icon.svg` included) in [`site/assets/`](../site/assets/), plus two starters in [`templates/`](../templates/): one for a new page in any repo, one for a Claude artifact. Version 3.1.3. Why it is a shell, and why other repos take a copy instead of a dependency: [decision 0005](knowledge/decisions/0005-one-app-shell-for-every-page.md). Every token and component, live in both themes: [avd-ops.dev/design/](https://avd-ops.dev/design/).

## Identity (3.1.0)

**See, then act.** avd-ops reads as quietly authoritative, precision-engineered infrastructure: the interface stays out of the way of the work, and every page still opens bottom line first, in plain words. Four choices carry it:

- **A cool neutral hierarchy, drawn in hairlines.** Four planes (`--bg` the page, `--surface` the working plane, `--raised` one step up, `--sunken` a well), all tinted faintly toward the logo's teal, and structure drawn with three weights of 1px line (`--hairline` inside a surface, `--line` around it, `--line-strong` for controls) instead of shadows. `--shadow-2` is left for things that float: the drawer and the open notice.
- **One accent.** The logo's teal, darkened for text on light (`--accent`, 5.2:1 on white) and lifted on dark (8.7:1), with `--accent-line` as its hairline. Every text pair in both themes passes WCAG AA; body text and muted text pass AAA on the page (16.2:1 and 6.3:1 light, 16.4:1 and 7.8:1 dark).
- **One type scale, five faces with one job each.** Schibsted Grotesk for headings, tracked tight (`--track-display`); Inter for running text and UI controls at `1rem`, filling `--measure` (`76rem`) so text ends where its cards and dividers end; IBM Plex Mono for code, commands, IDs and tabular figures; Source Serif 4 for long reading only (the standards library); JetBrains Mono for the tagline only. Sizes come from `--fs-xs` to `--fs-3xl`, a major third from the `1rem` body; figures are tabular wherever they line up (tables, pills, counts).
- **State in a word and a shape.** Maturity is a ring that fills (design, pre-beta, proven), results are pills with their word; color only repeats what the shape and word already say. No all-caps labels anywhere but the tagline in the logo.

The bold element on a page is one figure, never decoration everywhere: on the home page it is the system figure, the layers drawn on a drafting grid in the [diagram language](#diagrams).

## Where the UI is

| Repo | Pages | Uses |
|---|---|---|
| `avd-ops` | every page of `avd-ops.dev`, plus `/deploy/` and `/linecheck/` on `avd-ops.app` | live `site/assets/` (`avd-ops.css`, `avd-ops-shell.css`, `avd-ops-portal.css`, `theme.js`, `portal-theme.js`, `adopter-palettes.css`); `site/linecheck/assets/` holds a pinned copy |
| `avd-inspect` | `/interrogate/`, `/assess/`, `/status/` (`portals/`) | a vendored copy of `site/assets/` pinned by `design-system.lock.json` |
| `avd-toolkit` | `workbench/` (`AVD Workbench` on `workbench.avd-ops.app`) and `portals/benchmark/` | a vendored copy of `site/assets/` pinned by `design-system.lock.json` |

Private repos stay out of it: the starters brand a page as avd-ops and say every repo is open source.

## Rules

- **Sentence case.** No all-caps labels or tracked capitals; the tagline in the logo is the one exception (3.0.0 drops the last ones from status, maturity, standing and verdict pills).
- **Colors only through tokens.** No hex values outside the token blocks in `avd-ops.css`. A page that needs a new color adds a token here first, with its light and dark values (a test checks both dark blocks define every color token).
- **Fonts come from `assets/fonts/`, never a font CDN.** The portal promises it contacts no other site except its latency test and reachability probe, and the site keeps the same promise.
- **No inline styles.** Page layout goes in the page's own stylesheet (`site.css` here, the portal's `<style>` block there), built on the tokens.
- **Dark mode follows the system** (`prefers-color-scheme`), and `<html data-theme="light|dark">` forces one. The shell's theme button sets it and remembers the choice in that browser only (`theme.js`).
- **Touch first.** Every control in the shell is at least `--tap` (44px) on a touch screen, and no page scrolls sideways at 390px.
- **One screen at a time** (owner, 2026-10-21). A guided page shows one step that fills the screen, with Back and Next along the bottom, never a page of stacked panels. A docs page or a long section follows the same idea: one idea per screen, and the rest behind a `details.more` disclosure. If a screen needs scrolling to find its action, split it. On avd-ops.dev the docs do this from their Markdown: `build-docs.mjs` makes the title and each `##` section a screen (`article.screens` > `section.screen`, the step bars `nav.sc-steps`, the bar `nav.sc-nav`), the text after a `<!-- more -->` line goes behind `details.more`, and `assets/docs.js` shows one screen at a time; without JavaScript every screen shows in order (`site.css`).
- **Bottom line first, in plain words, like a chat reply** (owner, 2026-10-21). Each screen opens with what to do or what happened, in one plain sentence, then the one action. Detail, reasons and caveats go behind "more". No walls of text: a paragraph over three lines is a sign it belongs behind "more" or on its own screen. A portal's answer to a paste starts with the verdict (`.reply .bl`), then one or two sentences, then the next button.
- **The notice stays first.** Every page shows the research-only notice before its first section: the shell's notice in the brand bar (`details.notice`, a pill that opens to the full text, which stays in the page), or the `.warn` box on a page without the shell. Both portals put theirs in the bar in 2.4.1 (`p.disclaimer` is gone); a portal's footer keeps `footer.disclaimer`.
- **Friendly contract and decision names in public UI.** Portals never lead with raw contract or decision codes (`C11`, `C14`, `C15`, `C19`, `C21`, `C23`, `C24`, `C25`, `Decision 0009`) in headings, buttons or dropzones. Lead with the canonical human name and wrap the internal code in `<span class="dev-id"> (C11)</span>` (or `data-pub-text` and `data-dev-text`) so it stays hidden until the operator toggles Developer Mode (`.iconbtn.dev`, persisted in `localStorage` under `avd-ops-devmode`).

| Code | Public UI name | Dev Mode suffix |
|---|---|---|
| `C11` | Estate Facts | `(C11)` |
| `C14` | Target Topology | `(C14)` |
| `C15` | Fact Register | `(C15)` |
| `C19` | Discovery Intake | `(C19)` |
| `C21` | Assessment Report | `(C21)` |
| `C23` | Finding Decisions | `(C23)` |
| `C24` | Remediation Plan | `(C24)` |
| `C25` | Benchmark Evidence | `(C25)` |
| `Decision 0009` | Five-Plane Architecture | `(Decision 0009)` |

## Tokens

| Group | Tokens | Use |
|---|---|---|
| Neutrals | `--bg` `--surface` `--raised` `--sunken` `--fg` `--muted` `--hairline` `--line` `--line-strong` `--grid` | page, working plane, a plane one step up, wells, text, the three hairline weights, the drafting grid behind figures (3.0.0 adds `--raised`, `--hairline`, `--grid`) |
| Accent | `--accent` `--accent-hover` `--on-accent` `--accent-soft` `--accent-line` `--focus` | teal: links, primary actions, selected rows, focus rings |
| Shell | `--shell` `--shell-fg` `--shell-muted` `--shell-line` `--shell-hover` `--shell-warn` `--shell-tag` | the brand bar: follows light and dark themes (`--shell` is white in light mode, dark ink in dark mode; `--shell-tag` keeps the logo tagline WCAG AA in both) |
| Brand | `--brand` (#1ca998) `--brand-ink` (#0d1015) | the logo's teal and shield; brand surfaces only, not text on light backgrounds (the accent is the readable teal) |
| Tier | `--tier` `--tier-soft` | the optional Liquidware tier only |
| Results | `--good` `--caution` `--bad` `--info` and their `-soft` backgrounds | latency, preflight and verify results, and info for work in progress; never decoration |
| Notice | `--warn-bg` `--warn-line` `--warn-fg` | the research-only notice |
| Terminal | `--term-bg` `--term-head` `--term-text` `--term-muted` `--term-border` `--prompt` | Cloud Shell blocks |
| Status | `--s-built-*` `--s-design-*` `--s-slice-*` | repo status pills (design uses the info hue; there is no purple) |
| Type | `--display` (Schibsted Grotesk, the logo's face), `--body` (Inter, self-hosted sans for reading and UI), `--mono` (IBM Plex Mono, for code, IDs and tabular figures); `--wordmark` (Schibsted Grotesk) and `--tagline` (JetBrains Mono) for the logo; `--prose` (Source Serif 4) for long reading text only, such as the standards library's articles and claims | headings in the logo's face over clean sans reading text (3.1.0), mono reserved for code and data, serif where a page is read like a paper (2.6.0) |
| Type scale | `--fs-xs` .75rem, `--fs-sm` .8125rem, `--fs-md` 1.0625rem, `--fs-lg` 1.25rem, `--fs-xl` 1.5625rem, `--fs-2xl` 1.953rem, `--fs-3xl` fluid to 3.4rem; `--lh-tight`, `--lh-snug`, `--track-display`, `--track-label` | one scale from pills to the page title (3.0.0) |
| Shape | `--radius-xs` 4px, `--radius-sm` 6px, `--radius` 8px, `--radius-lg` 14px, `--pill`, `--shadow`, `--shadow-2` | a radius grows with the object: pills, controls, cards, panels; `--shadow` is a hairline, `--shadow-2` only for what floats |
| Space | `--space-1` to `--space-7` (0.25 to 4rem; `--space-7` between page sections, 3.0.0), `--measure` 76rem (the shell width since 2.7.0), `--reading` 44rem (optional narrow prose cap token, 3.1.0), `--page` 76rem, `--side` 15rem, `--gutter` 16px, `--tap` 44px | rhythm, reading column, the shell's width and side list, phone gutter, touch targets |
| Motion | `--ease`, `--fast` 120ms, `--slow` 220ms | short state changes; off under reduced motion |

## Components

| Class | What it is |
|---|---|
| `header.top` | The top bar. `.brand` holds the mark (`img.mark`, `brand/mark.svg`) and the word avd-ops; a page may follow it with `.sep` and its own title (the portal: avd-ops / AVD deployment portal), then `nav` or its own links. |
| `.warn` | The research-only notice box. |
| `.eyebrow` | Small label for a group of cards or a layer (sentence case, no capitals; 2.3.0). Pages no longer put one above their title. |
| `.chip`, `.chips` | Contract and tag chips. |
| `.status.s-built` / `.s-design` / `.s-slice` | Repo status pills. |
| `.mark-badge.m-proven` / `.m-pre-beta` / `.m-design` | Maturity: a pill whose ring fills as a repo matures (full, half, empty), with its word (3.0.0). |
| `.dot.m-proven` / `.m-pre-beta` / `.m-design` | The same ring alone, for a dense list or a figure that carries a legend. |
| `.card` | Surface with a border. |
| `.cta`, `.cta.ghost` | Primary and secondary link buttons. |
| `.tbl` + `table` | Scrollable table. |
| `pre`, `code` | Code; command blocks still follow the standalone Cloud Shell rule. |
| `footer.site` | Footer with the license and trademark lines. |
| `.segmented` | A radio group drawn as joined buttons (`role="radiogroup"` and an `aria-label`, `label > input[type=radio] + span`): Fix, Accept, Defer, or where commands run. Arrow keys move, as radios do; 44px on touch screens. |
| `.runin` | The Run in row: `.runin-title`, then two `.segmented` choices, the place (Cloud Shell, Windows, macOS) and the shell (PowerShell, Bash). See [Run in](#run-in). |
| `.untested` | "Not tested yet": a command variant no real run has proved. The word always shows. |
| `.requires` | What a variant needs on the machine it runs on, after "Needs:". |

## Shell

`avd-ops-shell.css` is the frame every page opens in. Load it after `avd-ops.css`, load `theme.js` in `<head>` without `defer`, and put `class="shell"` on `<body>`; every rule is scoped to `.shell`, so a page without it never changes (a test checks the scoping, the tokens and that the shell, `theme.js` and the tokens carry one version).

| Piece | What it is |
|---|---|
| `header.bar` | The brand bar, sticky, `--bar` tall (72px; two rows, 116px, below 60rem), following light and dark themes via `--shell` and `--shell-tag`: the brand as in the horizontal lockup (the mark at 44px, the word avd-ops and the tagline "See, then act"), then `nav.switcher` (`Docs`, `Workbench`, `Interrogate`, `Benchmark`, `Blog`; the current one carries `aria-current`), then the notice, the optional Developer Mode button (`.iconbtn.dev`), the theme button (`.iconbtn.theme`) and the menu button (`.iconbtn.menu`, shown whenever JavaScript is enabled). The tagline hides below 64rem. Below 60rem the switcher takes its own row under the brand, its tabs sharing the width at `--tap` each, and the bar grows to two rows (`--bar` 116px); the word hides only below 20rem, so the bar fits a 360px phone with every tab a full touch target (3.0.0). |
| `.iconbtn.dev`, `.dev-id`, `.dev-off` | The Developer Mode toggle (`devButton()` in `scripts/site/shell.mjs`). Off by default (`avd-ops-devmode` in `localStorage`). When active (`<html data-devmode="on">` and `.shell.dev-on`), `.dev-id` spans become visible, `.dev-off` spans hide, elements with `data-pub-text` and `data-dev-text` switch to their dev text, and `window.AvdOpsDev` (`{ isOn, set }`) dispatches `CustomEvent('avd-ops-devmode')`. |
| `details.notice` | The research notice, inside the bar: a pill with the full line on wide screens, "Not for production" below 72rem and a round button with the warning dot (`--shell-warn`) below 44rem; a page from a 2.2.0 starter that keeps the notice under the bar still gets the row. It opens to the full text under the bar; a tap or click outside or Escape closes it (`theme.js`), and it scrolls on a short screen. The full text stays in the page (2.3.0; until 2.2.0 it was a row of its own under the bar). |
| `nav.side` tiers | The pages drawer in four tiers (3.0.0): `summary.tier` (Overview, Ecosystem, Governance and standards, System) in the display face over a hairline; inside Ecosystem, `summary.group` labels one per architectural layer. Layers come from `layer` in [`repos.json`](../repos.json) through `LAYERS` in `scripts/site/shell.mjs`; a repo with an unknown layer fails the build. The current page is the accent on its soft field with an accent rule on the left. |
| `.layout` > `nav.side` + `main` | A single full-width column (`--page`, aligned with `header.bar` and `footer.foot`). With JavaScript enabled, `nav.side` opens as a right-side slide-over drawer from `.iconbtn.menu` at every viewport width (`.shell.drawer-open`, with `.side-head` / `.side-close`, Escape, or the backdrop closing it over a `--brand-ink` scrim); without JavaScript it sits below `main`. `main > .col` and page prose fill `--measure` (`76rem`) so paragraphs align with cards, grids, figures, and dividers. |
| `footer.foot` | The license and trademark lines, the page's own line, and the credit line (`.credit`). |
| `.skip` | Skip to content, visible on focus. |
| `.layout.solo` | The page column with no side list, for a single page in a sibling repo or an artifact (2.2.0). |

A portal uses the bar and the footer (and may put the notice in its bar) and leaves out the side list and the menu button (it has its own stage rail); `theme.js` then wires only the theme button. The bar is matched as `header.bar`, so a portal's own `.bar` (the latency chart's bars) keeps its look (2.0.1). A portal page loads `avd-ops-shell.css` and `theme.js` after `avd-ops-portal.css`, so the portal's button styles don't reach the bar's buttons (2.1.0).

On avd-ops.dev, `scripts/site/shell.mjs` writes the shell: `build-docs.mjs` wraps the docs in it, and `apply-shell.mjs` writes it into the hand-written pages between their `<!-- shell:head -->`, `<!-- shell:top -->` and `<!-- shell:foot -->` markers (`--check` in the tests). The switcher's Deploy, Assess and Migrate links come from `portal` in [`repos.json`](../repos.json), Status from `status`. The home page's system figure and layer matrix come from the same file: `apply-shell.mjs` writes them between `<!-- family:figure -->` and `<!-- family:matrix -->` markers, so a new repo appears in the side list, the figure and the matrix at once. A copy hosted somewhere else sets its own links, or leaves the switcher out.

## Portal components

`avd-ops-portal.css` holds what a guided, step-by-step page needs: the deployment portal drew these first, and they live here so every active portal (`avd-inspect`, `avd-toolkit`, `site/deploy/`, `site/linecheck/`) vendors one copy instead of drifting copies. Load it after `avd-ops.css` and put `class="portal"` on `<body>`; every rule is scoped to `.portal`, so the avd-ops.dev pages never change (a test checks the scoping, the tokens and that both files carry one version).

| Class | What it is |
|---|---|
| `ol.steps` | The progress rail: one numbered stop per stage, `li.done`, `li.current`, `li.locked`, an optional `data-phase` label; circles only on phones, plus the current label. |
| `.panel`, `.stage` | A surface for a stage or a collapsible block (`details.panel`); `.panel.accent` for Settings. One `.stage` shows at a time. |
| `.slot` > `.stop` | The "Run in Cloud Shell, then paste the output" timeline; a stop takes `.good`, `.ok` or `.poor` once its result is known. `.stop > .label` is the stop's name. |
| `.term` | A command block with its own Copy button (`.term-head`, `.term-label`, `pre`). The label shows `PS>`, or `$` with `data-shell="bash"` on the block. |
| `textarea.paste` | The paste box. |
| `.row`, `.field`, `fieldset`, `label.switch` | Form layout, a labeled field with an optional hint (`small`), a group, a toggle. `textarea.prose` for notes. |
| `button`, `.secondary`, `.linkbtn`, `a.btnlink` | Primary, secondary and link-style actions. |
| `.stepnav` | Back and Next, sticky at the bottom; `.where` names the stage. |
| `.wz-head`, `.wz-tools` > `.wz-tool` | The wizard's head (2.5.0): the portal's name (`h1`), one `.purpose` line, and quiet tools such as Settings and Resume. |
| `main.wz-layout` > `.wz-rail` | The wizard's full-width single-column layout (3.1.0): `.wz-rail` sits over the step with the portal's name and `.wz-tools` on one row and `ol.wz-progress` spanning the full `--page` width underneath at every viewport width (matching the full-width shell; `ol.wz-list` stays in the DOM for state/tests). `.wz-nav.wide` aligns flush with `--page`. |
| `ol.wz-progress` > `li.phase[data-steps]` | The wizard's progress: one bar per step (`button.seg`, `.done`, `.current`, disabled until reached), grouped by phase, each phase as wide as its steps so its `.phase-name` sits over them. |
| `.wz-stage` | One step that fills the screen: a large `h2`, one `.purpose` line, the `.act` row, `.quiet` notes. |
| `details.more` | The "+ more" disclosure that holds a step's detail, so the screen keeps one idea. |
| `.runline` | Run in as one quiet line over a command block ("For Cloud Shell, PowerShell. Change"); the full choice lives in Settings. |
| `.reply` > `.bl` | The answer to a paste, bottom line first: the verdict (`.good`, `.ok`, `.poor`, always with its word), then the next action. |
| `.wz-nav` > `.in` | Back and Next along the bottom on every screen size; `.where` names the step on wide screens. |
| `.sheet`, `.sheet-backdrop` | A panel that slides over the step (Settings, Where did I leave off), full width on a phone. |
| `.result.good` / `.ok` / `.poor` | A run's overall result. |
| `.outcome.o-pass` / `.o-warn` / `.o-gap` / `.o-unknown` | A check's outcome. Each pill carries its word, never color alone. |
| `.filedrop` | A file input with a drop zone; the page fills `.file` and `.error`. The hint says the file is read in the browser and never uploaded. |
| `.table-wrap`, `table.kv`, `td.num` | A table in its own border, a key and value table, numbers. |

## Run in

Every portal command block follows one choice: where it runs (Cloud Shell, Windows or macOS) and in which shell (PowerShell or Bash). Cloud Shell with PowerShell is the default, and its blocks stay one paste after a clean prompt (avd-landing-zone lesson 0015).

- The page offers only the variants a script supports. Each repo lists them in `scripts/platforms.json` (`tested`, `untested` or `no` per place and shell, with optional `requires`, `twin` and `evidence`). `no` hides a choice for that block and says why; `untested` shows `.untested` next to the block.
- Bash runs a PowerShell script through `pwsh` unless the list names a bash twin. Windows means PowerShell 7 unless an entry says otherwise.
- A Windows or macOS block starts with the sign-in that Cloud Shell does for you and shows `.requires`.
- The choice is stored in this browser only, under `avd-ops-runin`, so both portals open with the same one. If storage is blocked, the page uses the default.

## Start a new page

Two starters in [`templates/`](../templates/), written by `scripts/site/build-kit.mjs` from the same stylesheets and shell pieces as avd-ops.dev (a test fails if they fall behind a release). Both open on sample content between `<!-- page:start -->` and `<!-- page:end -->`: replace it, rename the title, and leave the rest alone.

| Starter | For | What it holds |
|---|---|---|
| [`page.html`](../templates/page.html) | a new page in any repo (avd-linecheck, a sibling's first page) | the bar (mark, word and tagline, the notice, theme button), one column (`.layout.solo`), the footer with the credit line. It links the pinned copy in `assets/` next to it and has no inline script or style, so it runs under a strict CSP. Take the copy first ([Take a pinned copy](#take-a-pinned-copy)), then put the starter beside `assets/`. |
| [`artifact.html`](../templates/artifact.html) | a Claude artifact (a proposal, a review, a dashboard) | one file: `avd-ops.css` and `avd-ops-shell.css` inlined without their font faces, `theme.js` inlined, the mark as a data URI, and local system font stacks with zero external font CDN requests (amending decision 0007 per decision 0070). The shell sits on a `div.shell`, because the artifact host writes `<body>`. |

From Azure Cloud Shell, in a clone of the repo that adds the page (after taking the pinned copy; it never overwrites a page that is there):

```bash
TAG=ds-v3.1.3; PAGE=site/new-page.html; rm -rf /tmp/avd-ops && git clone -q --depth 1 --branch "$TAG" https://github.com/avd-ops/avd-ops.git /tmp/avd-ops && if [ -e "$PAGE" ]; then echo "$PAGE exists; pick another name"; else cp /tmp/avd-ops/templates/page.html "$PAGE" && echo "wrote $PAGE"; fi
```

A page keeps the notice and the credit line. A repo whose own notice says more keeps its wording (avd-liquidware also names Liquidware in the notice's first item). It keeps colors in tokens, and puts its own layout in its own stylesheet. An artifact follows the same rules except where the artifact host forbids them: its styles are inline and its fonts fall back to local system stacks (zero external font CDNs). Claude sessions use the `brand-profile` skill ([`.claude/skills/brand-profile/`](../.claude/skills/brand-profile/SKILL.md)), which reads `brand/profile.json` and starts every page or artifact from these files.

## Diagrams

One language for every drawing: the architecture page's inline SVGs, the docs graph, the home page's system figure and the exported files in `site/assets/diagrams/`.

| Shape | Means | Class |
|---|---|---|
| Solid box on `--surface`, `--line-strong` hairline | a built piece | `.d-box`, `.blk` |
| Accent-soft box, accent edge | the optional layer on top | `.d-top`, `.b-top` (dashed) |
| Dashed box | optional, or outside the family and pinned | `.d-ext`, `.d-opt` |
| Accent rule or outline | the core path, the self-contained pair | `.d-pair`, `.b-core` |
| Heavy ground line | the platform everything stands on | `.d-ground`, `.sys-ground` |
| Arrow in `--muted` | a contract, versioned, pointing the way data flows | `.d-edge` |

Figures sit on `--raised` with the faint drafting grid (`--grid`, 24px) and a `--radius-lg` frame. Names and notes are in the display face (it fits the boxes where the mono would overflow), short labels and bands in the mono. On a page the classes take the live tokens (`site.css`); the exported SVG and Draw.io files can't read a stylesheet, so `scripts/site/build-diagrams.mjs` writes them with the light values of the same tokens from `brand/profile.json`, and Draw.io's stock palette is mapped onto them. A diagram never brings a color of its own.

## Logo and brand kit

The mark is a shield holding a desktop with a cloud, and the >< of a remote session (Nick's logo, 2026-10-20, rebuilt as vector; tagline "See, then act"). Artwork in `brand/`, `brand-v3/`, and `site/assets/brand/` is All Rights Reserved going forward from 2026-12-27 ([`brand/LICENSE`](../brand/LICENSE), [`TRADEMARKS.md`](../TRADEMARKS.md)); CSS/JS design tokens remain MIT and fonts remain SIL OFL-1.1. Vector files in `site/assets/brand/`, so every pinned copy has them:

| File | Use |
|---|---|
| `mark.svg` | Full-color square mark: teal field, ink shield. The bar shows it at 44px beside the word "avd-ops" and the tagline. |
| `avd-buddy-icon.svg` | Assistant mark for AVD Workbench headers and cards. |
| `favicon.svg` | Browser tab icon. |
| `mark-white.svg` | One-color white shield, for dark backgrounds (stickers, slides, social images). |
| `lockup.svg`, `lockup-dark.svg`, `lockup-white.svg` | Mark, word and tagline for light, dark and one-color use, with the text outlined (`scripts/site/brand_lockups.py`), 2.2.0. |

On a page, the bar sets "avd-ops" in `--display` and the tagline in `--mono` beside the mark rather than using an image of the lockup, so the text stays real text; the lockups are for places outside the shell (READMEs, slides, documents). The pictures (avatars, name tiles, lockups as PNG, link preview and GitHub social images) and the original concept are in [`brand/`](../brand/README.md), outside the pinned copy so the portals don't carry them. After changing a brand file here, copy `brand/` to the repos that vendor `assets/`.

[`brand/profile.json`](../brand/profile.json) sums the whole brand up in one file (colors in both themes, the role each plays, type, every brand file and its use, the starters, the lines every page carries, the rules) in a format any project can use ([`brand/profile.schema.json`](../brand/profile.schema.json)). `tests/brand.test.mjs` keeps it equal to the tokens and fails on a brand file it doesn't list. This document and the stylesheets stay the source of truth: change them first, then the profile.

## Take a pinned copy

Pages that can't load avd-ops.dev at run time (the portals make no requests to other sites) vendor a copy, and `avd-inspect` and `avd-toolkit` must keep working offline with no runtime dependency on `avd-ops.dev`: no runtime request, no fetch in CI, no package. [`site/assets/MANIFEST.json`](../site/assets/MANIFEST.json) lists every file to vendor with its SHA-256 (`scripts/site/design-manifest.mjs`; the tests fail if it is stale), and each release is tagged `ds-v<version>` on its merge commit in avd-ops (the owner tags it after the merge).

A repo that takes a copy keeps it in `site/assets/` (or `site/linecheck/assets/`) and records the tag and the manifest's hashes in `design-system.lock.json`; its own design-system test checks the files still match, so local changes go in that repo's own stylesheet. Sibling repos vendor `site/assets/disclaimer.json` separately and pin it with `site/assets/disclaimer.lock.json` (independent of `ds-vX.Y.Z` CSS releases, matching `site/data/security-review.lock.json`). From Azure Cloud Shell, in a clone of the repo that adopts it (set the tag first):

```bash
TAG=ds-v3.1.3; rm -rf /tmp/avd-ops && git clone -q --depth 1 --branch "$TAG" https://github.com/avd-ops/avd-ops.git /tmp/avd-ops && mkdir -p site/assets && (cd /tmp/avd-ops/site/assets && cp -r avd-ops.css avd-ops-shell.css avd-ops-portal.css adopter-palettes.css theme.js portal-theme.js fonts brand "$OLDPWD/site/assets/") && jq --arg tag "$TAG" --arg commit "$(git -C /tmp/avd-ops rev-parse HEAD)" '{tag:$tag,commit:$commit,files:.files}' /tmp/avd-ops/site/assets/MANIFEST.json > site/assets/design-system.lock.json
```

Then link `assets/avd-ops.css`, `assets/avd-ops-shell.css` and `assets/theme.js` (relative to the page), drop the page's own `:root` palette and font faces, and keep only its own components. A portal page also links `assets/avd-ops-portal.css` and sets `class="portal shell"` on `<body>`. Bump in each repo with its own pull request, with before and after screenshots at 390, 820 and 1440 in both themes.

Active re-vendor checklist for `ds-v3.1.3`:
- `avd-ops` (`site/linecheck/assets/`): re-vendor from `site/assets/` and update `design-system.lock.json`.
- `avd-inspect`: re-vendor `assets/` and update `design-system.lock.json`.
- `avd-toolkit`: re-vendor `portals/` / `workbench/` `assets/` and update `design-system.lock.json`.

## Adopter Theme Customizer (v4.0.0)

Forks and adopters of `avd-ops`, `avd-inspect`, and `avd-toolkit` can customize color palettes, typography pairings, and the `header.bar` brand slot without editing `avd-ops.css`, `avd-ops-shell.css`, or `avd-ops-portal.css`.

- **Token-only override contract:** Generate `adopter-theme.css` at [avd-ops.app/customizer/](https://avd-ops.app/customizer/) and save it beside `avd-ops.css` in `assets/`. The file overrides only CSS custom properties in `:root`, `@media (prefers-color-scheme: dark)` (`:root:not([data-theme="light"])`), and `:root[data-theme="dark"]`, so core stylesheets remain untouched and upgradable against `design-system.lock.json`.
- **Load order:** Link `assets/adopter-theme.css` immediately after `assets/avd-ops.css` and before `assets/avd-ops-portal.css` / `assets/avd-ops-shell.css`:

```html
<link rel="stylesheet" href="assets/avd-ops.css">
<link rel="stylesheet" href="assets/adopter-theme.css">
<link rel="stylesheet" href="assets/avd-ops-shell.css">
```

- **Zero external requests:** Font pairings use only the self-hosted `.woff2` files in `assets/fonts/` or system UI/mono/serif stacks; never load Google Fonts or external CDNs in pages or portals.
- **WCAG AA guardrails:** Every built-in preset passes WCAG AA (4.5:1+ for `--accent` on `--bg` and `--surface`, `--on-accent` on `--accent`, and `--shell-fg` on `--shell`) in both Light and Dark themes, and custom color inputs report live contrast warnings.
- **Required notices:** Keep `details.notice`, the MIT license notice, and `footer.foot` attribution intact. Forks and independent deployments must replace the `avd-ops` brand slot and logo with their own identity per [`TRADEMARKS.md`](../TRADEMARKS.md).

