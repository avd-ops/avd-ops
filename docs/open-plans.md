# Open plans across the public AVD repos

Research project, not for production. Anyone may contribute or fork.

The one list of plans that are designed or being built in the public avd-ops repos, with where each plan's detail lives. Each repo stays the source of truth for its own plan; this page only points. As of 2027-01-02.

> **ADR 0084 consolidation (`avd-ops`, `avd-inspect`, `avd-toolkit`):** Under [ADR 0084](knowledge/decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md), standalone `avd-current-state`, `avd-assess`, `avd-benchmark`, `avd-landing-zone`, `avd-swarm`, `avd-remediate`, `avd-linecheck`, `avd-second-brain`, and `avd-hcl` are frozen as read-only archived references. Active engineering lives in `avd-ops`, `avd-inspect`, and `avd-toolkit` (`standards/`, `deploy/`, `benchmark/`, `workbench/`, `portals/`). Historical pre-consolidation plan rows below are retained for traceability; track new work on the [public roadmap](https://avd-ops.dev/roadmap.html).

> **ADR 0053 realignment (merged 2026-12-21):** Moves 1–4 consolidated on `Azure/FederalAVD` as the default upstream deployer with deployment-agnostic measurement, benchmarking, remediation, and governed automation now housed in `avd-inspect` and `avd-toolkit`.

- **Rule:** a plan, spec or cost estimate for a public repo lives in that repo, never only in a chat or a private note. A PR that opens, finishes or parks a plan updates its row here in the same PR, or in a follow-up the same day.
- **Who:** `owner` means only the repo owner can do the next step (a decision, a merge, a release tag, a costed run); `anyone` means a contributor or a Claude session can pick it up.
- **Costed runs:** every run in a real Azure subscription needs a written estimate and the owner's go first ([sandbox runs](https://github.com/avd-ops/avd-landing-zone/blob/master/docs/sandbox-runs.md)).
- Settled outcomes and items that are on the [public roadmap](roadmap-spec.md) stay there; this page is for work still open.

## Designed or being built

| Plan | State | Next step | Who | Detail |
|---|---|---|---|---|
| avd-benchmark Sandbox Runner and Fleet Kit (Wave 1/2) | Spec and ADR 0066 accepted in avd-ops (2026-12-25) | Build Wave 1 ($0 offline control-plane runner kit, `infra/guard/`, Pester suite) in `avd-benchmark`, run Wave 1 live probes G1–G6 (`go batch`), then Wave 2 in-VNet fleet kit | anyone (offline), owner (live runs) | [`docs/sandbox-runner-kit-spec.md`](sandbox-runner-kit-spec.md), [ADR 0066](knowledge/decisions/0066-avd-benchmark-sandbox-runner-and-fleet-kit.md) |
| avd-benchmark v2 dual-ended harness and Windows User Digital Twin | ADRs 0041, 0052, 0059, and 0060 accepted; fail-closed v0.2.0 runners merged (`avd-benchmark#28`) | Complete Phase 2 offline contracts and User Digital Twin Phase 1 ($0), then Phase 3 8-item pre-flight and Twin Phase 2a/2b (`go batch`) | anyone (offline), owner (live runs) | [`docs/avd-benchmark-v2-spec.md`](avd-benchmark-v2-spec.md), [`docs/user-digital-twin-spec.md`](user-digital-twin-spec.md), [ADR 0060](knowledge/decisions/0060-windows-user-digital-twin-workload-track.md) |
| avd-swarm core and adapters (WP0 to WP8) | Decision 0009 accepted; check runner, alert path and runbook endpoint merged | First runbook sandbox run, then one estimate for the check runner and alert path, red team before build step 3 | owner | [avd-swarm `docs/core-and-adapters.md`](https://github.com/avd-ops/avd-swarm/blob/main/docs/core-and-adapters.md) |
| Sandbox skill for coding agents (batch runner first) | Plan in [avd-swarm #48](https://github.com/avd-ops/avd-swarm/pull/48), tracking issue #47 | Owner merges the plan and decides on roadmap labels; then write the skill offline | owner, then anyone | [avd-swarm `docs/sandbox-skill.md`](https://github.com/avd-ops/avd-swarm/blob/main/docs/sandbox-skill.md) |
| Tripwire kit | Spec merged | Build the landing zone and current-state plumbing first, on the owner's go | owner | [avd-swarm `docs/tripwires.md`](https://github.com/avd-ops/avd-swarm/blob/main/docs/tripwires.md) |
| Drift detection | Phase 1 built | First read-only run; plan phases 2 and 3 | owner | [avd-current-state `docs/drift-spec.md`](https://github.com/avd-ops/avd-current-state/blob/main/docs/drift-spec.md) |
| Shared read-only identity | Built | First real run | owner | [avd-current-state `docs/reader-identity.md`](https://github.com/avd-ops/avd-current-state/blob/main/docs/reader-identity.md) |
| Local collector (hosts, then devices) | Spec merged; the owner's answers are in [avd-current-state #42](https://github.com/avd-ops/avd-current-state/pull/42) | Merge #42, then build host mode with preflight | owner, then anyone | [avd-current-state `docs/local-collector-spec.md`](https://github.com/avd-ops/avd-current-state/blob/main/docs/local-collector-spec.md) |
| Assessment portal | Phases 1 to 4 merged; wizard layout in [avd-current-state #54](https://github.com/avd-ops/avd-current-state/pull/54) ([items below](#assessment-portal-on-the-wizard-layout)) | Merge avd-ops #65 and tag `ds-v2.7.0`, then avd-current-state #53, then #54; later phase 5, one costed sandbox walk-through | owner | [avd-current-state `docs/assessment-portal-spec.md`](https://github.com/avd-ops/avd-current-state/blob/main/docs/assessment-portal-spec.md) |
| Estate diagram | Spec merged | Phase 1 build offline | anyone | [avd-current-state `docs/diagram-spec.md`](https://github.com/avd-ops/avd-current-state/blob/main/docs/diagram-spec.md) |
| avd-current-state documentation and brownfield readiness | Plan opened in [avd-current-state #148](https://github.com/avd-ops/avd-current-state/pull/148); Phase 1.1/1.2 in [#149](https://github.com/avd-ops/avd-current-state/pull/149) | Retire duplicate guard tests in `#149` once `reusable-hygiene.yml` rolls out; Phase 1.3–1.5 offline polish (`$0`); Phase 2 after Decision 0034 Half A; Phase 3 live cross-runtime proof | anyone (Phase 1–2), owner (Phase 3 live run) | [avd-current-state `docs/documentation-readiness-plan.md`](https://github.com/avd-ops/avd-current-state/blob/main/docs/documentation-readiness-plan.md) |
| Centralized script and report hygiene rollout | ADR 0046 accepted and rolled out (`reusable-hygiene.yml` live in `avd-ops`, `avd-inspect`, and `avd-toolkit`) | Keep SHA pins fresh via Dependabot; bump `avd-toolkit` `hygiene.yml` after `avd-ops` Slice 7 merges | anyone | [items below](#centralized-script-and-report-hygiene-rollout), [`docs/script-and-report-standards.md`](script-and-report-standards.md) |
| AOF defensible architecture and pre-authorized L1 containment | ADR 0047 accepted; 4 cross-repo PR branches open (`avd-ops`, `avd-assess`, `avd-landing-zone`, `avd-current-state`) | Owner reviews/merges `avd-ops` and `avd-assess`, optionally tags `avd-assess` release to bump `avd-current-state` `contracts/PINS.json`, then merges `avd-landing-zone` and `avd-current-state` | owner | [items below](#aof-defensible-architecture-rollout), [`docs/aof-defensible-architecture-spec.md`](aof-defensible-architecture-spec.md) |
| Shared portal engine | 1.0 released; 1.1.0 (`redact.js`) merged in avd-ops #59, current-state portal on it | Owner tags pe-v1.1.0 on `b96622a`; then the landing zone vendors it (PR 3), delegates (4), probe (5), then avd-linecheck v0 | owner, then anyone | [`docs/portal-engine-spec.md`](portal-engine-spec.md) |
| FederalAVD paste-back deployment stepper (`site/deploy/`) | Live (`2026-12-23`): ADR 0064 accepted; `avd-assess#186`, `avd-ops#399`, `avd-ops#400`, `avd-ops#401` (6-tab switcher), Cloudflare edge CSP rule, and `avd-ops#404` (leak guard + offline zip) merged | Run optional live PoC lab proof (`avd-sandbox-handoff` Mode 0 + `go batch`); folds into AVD Workbench `deploy-blueprint/v1` at Phase 3 | owner | [`docs/federalavd-deploy-stepper-spec.md`](federalavd-deploy-stepper-spec.md), [ADR 0064](knowledge/decisions/0064-federalavd-paste-back-deploy-stepper.md) |
| FederalAVD PowerShell CLI harness (`Invoke-FederalAvdDeploy.ps1`) | Merged offline (`2026-12-24`, PRs `#406`–`#407`; operator scripts moved to `avd-toolkit` `deploy/` in Phase 2): `deploy-contract.json`, Draft 2020-12 schemas, `/deploy/` Export CLI config bridge + `written-cost-estimate/v2` alignment, two-job upstream drift watcher (`.github/workflows/federalavd-upstream-watch.yml`), and `avd-toolkit/deploy/` `Invoke-FederalAvdDeploy.ps1` + `FederalAvdDeploy.psm1` + Tier 1/Tier 2 Pester v5 suites | Run Tier 3 cold-start smoke test (ephemeral Cloud Shell + local `pwsh`, `-LivePricing`, `hostpoolPoc` `-WhatIf`), then optional Tier 4 live `poc` lab proof (`avd-sandbox-handoff` Mode 0 + `go batch`) | owner | [`docs/federalavd-cli-harness-spec.md`](federalavd-cli-harness-spec.md), [ADR 0064](knowledge/decisions/0064-federalavd-paste-back-deploy-stepper.md) |
| Upstream `Azure/FederalAVD` `automatedHostPool.bicep` `keyManagementDisks` enum alignment | Mitigated fail-closed (`2026-12-24`): upstream `automatedHostPool.bicep` omits pure `PlatformManaged`; `deploy-config/v1`, `/deploy/` UI, `deploy-core.js`, and `avd-toolkit/deploy/` `FederalAvdDeploy.psm1` enforce `CustomerManagedHSM` for `automated` (disposable labs use `poc`/`standard`) | Optional upstream issue/tracking if `Azure/FederalAVD` adds pure `PlatformManaged` | owner | [`avd-toolkit/deploy/tests/deploy/Invoke-FederalAvdDeploy.Combinatorial.Tests.ps1`](https://github.com/avd-ops/avd-toolkit/blob/main/deploy/tests/deploy/Invoke-FederalAvdDeploy.Combinatorial.Tests.ps1), [`docs/federalavd-cli-harness-spec.md`](federalavd-cli-harness-spec.md) |
| avd-assess map | All 22 pillars mapped; release v4.6.0 published (323 facts, 74 method checks, 47 security-review claims) | Evidence runs for the map (costed), wiring the standards library to `map.json` | owner | [avd-assess `docs/assess-spec.md`](https://github.com/avd-ops/avd-assess/blob/main/docs/assess-spec.md), [`docs/distribution-spec.md`](https://github.com/avd-ops/avd-assess/blob/main/docs/distribution-spec.md) |
| Upstream map: graph or RAG, status against the goal, repeatability math | [ADR 0087](knowledge/decisions/0087-upstream-map-graph-search-and-blog-sot.md) accepted (2027-01-01); Phase 1 in flight (PR A `avd-ops` + PR B `avd-toolkit`) | Merge Phase 1 (ADR 0087, blog SOT wiring, honest Tier 1 pins, restored weekly `pins.yml`, `audit_intake_health.py`, 2 refreshed Learn pins), then run Phase 2 (Fixes 4–8, 14 unbound intake fields + `avd-inspect` pack-sync/golden scenarios, `§5.2`/`§5.5` gates) | anyone (offline), owner (merge) | [`docs/assess-map-graph-vs-rag.md`](assess-map-graph-vs-rag.md), [ADR 0087](knowledge/decisions/0087-upstream-map-graph-search-and-blog-sot.md) |
| How-to videos from a runbook | Spec merged as proposed (2026-12-31); no-Azure prototype tested, portal not tested. Bake-off set (2027-01-01): Grok and Gemini compete, with and without Blender; Claude judges | Run the bake-off on one empty host pool (`$0.00` Azure estimate, unverified; credit ceiling per entrant; exact `go batch`) | owner | [`docs/howto-video-spec.md`](howto-video-spec.md), [`docs/howto-video-bakeoff-brief.md`](howto-video-bakeoff-brief.md) |
| Research posts on the thesis (24 topics) | Plan and tracker written; every topic at `idea` | The owner reads and drafts the first post himself; AI edits only after his own draft, as a recorded stage | owner | [`docs/research/README.md`](research/README.md), [`docs/research/tracker.md`](research/tracker.md) |
| Standards library | Phase 1 merged | Phase 2: read the map's `map.json` | anyone | `site/standards/`, `scripts/site/build-standards.mjs` |
| Public roadmap page | Built and live (`site/roadmap.html`, `scripts/site/build-roadmap.mjs`, `roadmap.json`) | Add `roadmap` + `accepted` issues in `avd-inspect` / `avd-toolkit` as work is prioritized | owner | [`docs/roadmap-spec.md`](roadmap-spec.md) |
| Security review gaps | Issues open | Work the issues | anyone | avd-ops #45 to #49, avd-landing-zone #115 and #116, avd-current-state #45 |
| Code signing and releases | Decision 0008 accepted | First landing zone release tag; signing account issue | owner | [`docs/code-signing.md`](code-signing.md), avd-current-state #41 |
| Disaster recovery (same tenant) | Built offline | First recovery test (costed); check profile backup with shared key access off | owner | [avd-landing-zone `build/specs/recovery-spec.md`](https://github.com/avd-ops/avd-landing-zone/blob/master/build/specs/recovery-spec.md) |
| Blue/green host rotation | Rotation and pause merged | First rotation test (costed); decide whether a second-region ring joins the image pipeline spec | owner | [avd-landing-zone `build/specs/image-pipeline-spec.md`](https://github.com/avd-ops/avd-landing-zone/blob/master/build/specs/image-pipeline-spec.md) |
| Image pipeline | Built, never run | First image build | owner | same spec |
| Run recorder | Phases built | `-TeardownLogs` on cleanup; portal classification log | anyone | [avd-landing-zone `build/specs/run-recorder-spec.md`](https://github.com/avd-ops/avd-landing-zone/blob/master/build/specs/run-recorder-spec.md) |
| Never delete the last copy, never leave the meter running | Rules merged | Costed test run of the checks | owner | [`docs/never-delete-the-last-copy.md`](never-delete-the-last-copy.md), [`docs/never-leave-the-meter-running.md`](never-leave-the-meter-running.md) |
| Estate RAID log (C25) | Spec merged | Build after the open questions R2 to R6 (defaults in the spec) | owner | [avd-second-brain `docs/raid-spec.md`](https://github.com/avd-ops/avd-second-brain/blob/main/docs/raid-spec.md) |
| Brain and swarm v1 decisions D1 to D18 | Defaults stand until answered | Owner answers or keeps the defaults | owner | [avd-second-brain `docs/v1-review.md`](https://github.com/avd-ops/avd-second-brain/blob/main/docs/v1-review.md) |
| Outside coding agents | Hard rules in AGENTS.md; setup and review steps written | Owner sets up the agent account and fork, and tightens the main ruleset | owner | [`docs/outside-agents.md`](outside-agents.md) |
| Add pick-up items without Claude | To do, not started (owner, 2026-10-22: log it, no build yet) | Build later: a "Pick-up item" issue form (title, repo, goal, acceptance check) with a `pick-up` label, here for public items and in the owner's private repo for private ones; `checklist.html` lists open `pick-up` issues through the anonymous GitHub API it already uses, so no workflow, secret or paid service is needed. Check the existing issue forms and the org board sync first so nothing is duplicated; private items never land in a public repo | anyone | this row |
| Square favicon and installable app icon | Logged, nothing built | Items 1 to 5 below in avd-ops, then 6 and 7 in the portals | anyone, owner tags | [items below](#favicon-and-app-icon-pick-up-list) |
| CI/CD and repo opsec hardening | Mostly shipped (2027-01-02): R1, R3, R5 (`avd-toolkit#51`), R6 (`avd-toolkit#51`), R8 (`27748181`/`30940238`), and org `sha_pinning_required: true` live; R7 dropped | First `avd-toolkit` V2 component releases, then R4 (docs off mutable `main` clones); optional `gitleaks` required check on `avd-toolkit` `main-protection` | owner | [`docs/cicd-opsec-hardening-spec.md`](cicd-opsec-hardening-spec.md) |
| Offline delivery (use avd-ops without GitHub access) | Spec and owner decisions D1 to D4 recorded (2027-01-01); Phase 1 walkthrough ([offline delivery](knowledge/getting-started/offline-delivery.md)), [ADR 0088](knowledge/decisions/0088-keep-origin-check-and-add-approved-mirrors.md), and Phase 3 (`-OfflineOnly` / `-ApprovedMirrorUrl`) merged; Phase 2 deploy consolidation and Phase 4 bundle builder/verifier built on feature branches | Owner reviews/merges Phase 2 (`avd-toolkit` + `avd-ops`) and Phase 4 (`avd-toolkit`), then Phase 5 runner and Phase 6 CI gate | anyone (review, build), owner (merge) | [`docs/offline-delivery-spec.md`](offline-delivery-spec.md) |

## Assessment portal on the wizard layout

The assessment portal (avd-current-state `site/portal/`) still uses the old layout: a step strip on top, long intros and every discovery question on one screen. The deployment portal already uses the wizard (design system 2.5.0 and later, ["Wizard"](design-system.md)): steps listed down the left, one screen at a time, the bottom line first and detail behind "+ more". These items move the assessment portal onto it. Items 2 to 9 are built in [avd-current-state #54](https://github.com/avd-ops/avd-current-state/pull/54) (stacked on #53), waiting for review; they stay here so anyone can check the result against them. Each one is small and can be done and checked on its own, in this order, in avd-current-state unless it says otherwise. Check: `node --test "tests/portal/*.test.mjs"` in avd-current-state, then look at the page at 1440px and 390px wide, light and dark.

- [ ] **1. Design system 2.7.0 first** (owner). Merge avd-ops #65 and tag `ds-v2.7.0` in avd-ops on #65's merge commit; if that commit differs from the one avd-current-state #53's `design-system.lock.json` pins, re-pin #53 to it; then merge #53. Everything below builds on 2.7.0.
- [ ] **1a. Look and merge** (owner). Walk the portal from #54's branch (the PR lists what was checked in a browser). Merge #54 after #53.
- [x] **2. Page frame** (anyone). `main.wz-layout` with a `header.top.wz-rail` holding the portal's name, one `.purpose` line, `ol.wz-list`, `ol.wz-progress` and `.wz-tools` (Settings, Report a problem); `nav.wz-nav.wide` for Back and Next. Remove the old `ol.steps`, `.top-intro` and `.stepnav`. Copy the structure from the deployment portal, avd-landing-zone `site/portal/index.html`.
- [x] **3. Steps** (anyone). Keep the five stages as the list's groups (Collect, Discover, Analyze, Review, Plan) and split Discover into four screens: Regions, Network and identity, Working hours, Users and use cases (which builds `intake.json`). A saved `discover` step opens the first Discover screen. `portal.js`: one `STEPS` list with each step's stage, used by the list, the progress bar, Back and Next and the report's stage name.
- [x] **4. One idea per screen** (anyone). Each step: a large `h2`, one `.purpose` line that says what to do, the one action, then the rest (the long intro, the optional reader check, what a file holds) behind `details.more`.
- [x] **5. Run in as one line** (anyone). Replace the segmented Run in bar with the `.runline` over the command ("For Cloud Shell, PowerShell. Change"); Change opens Settings, which now holds the Run in choice.
- [x] **6. Settings and Report a problem as sheets** (anyone). `.sheet` with a `button.sheet-backdrop`; the backdrop and Escape close them and focus returns to the tool that opened them.
- [x] **7. Results as a reply** (anyone). A pasted output's answer is a `.reply`: the verdict first (`.bl` with `good`, `ok` or `poor`), the headline, then the table behind "+ more".
- [x] **8. Guards** (anyone). Update `tests/portal/site.test.mjs` (the notice test now splits on `wz-list`) and add a test that every step has a section, a title and a purpose line.
- [x] **9. Spec** (anyone). Update the layout section of avd-current-state `docs/assessment-portal-spec.md`, and the row above when #54 merges.

## Favicon and app icon pick-up list

The owner's ask (2026-10-22): the square logo becomes the favicon in the design system, and the app icon when a page is installed as a web app. Nothing is built yet. The square logo is `site/assets/brand/mark.svg` (teal field, ink shield, square corners), the vector of the owner's `brand/png/avd-ops-avatar-1024.png`; make every icon from the SVG and never scale, crop or redraw the PNG. Today `favicon.svg` is the same mark with rounded corners (`rx="14"`), and no page has a web app manifest, a touch icon link or a theme color. Each item is small and checked on its own, in this order. Items 1 to 5 are one avd-ops PR; 6 and 7 are one PR each in their repo. Every page keeps the notice first; American English; no inline style.

- [ ] **1. Square favicon** (anyone). In `site/assets/brand/favicon.svg`, remove `rx="14"` from the first `<rect>`. Keep the file name, so every existing `<link rel="icon">` keeps working (`scripts/site/shell.mjs` `shellHead()`, `templates/page.html`, `scripts/site/build-kit.mjs`, and the vendored copies in the portals). Change its line in `brand/profile.json` ("The square mark, for the browser tab"), in the brand table in `docs/design-system.md` and in `brand/README.md`. Add to `tests/brand.test.mjs` that `favicon.svg` and `mark.svg` draw the same shapes. Check: `diff site/assets/brand/mark.svg site/assets/brand/favicon.svg` prints nothing, and `node --test "tests/*.test.mjs"` passes.
- [ ] **2. Icon pictures** (anyone). Render from `mark.svg` with `scripts/site/brand-png.mjs` (give each row an output folder; these four go to `site/assets/brand/`, not `brand/png/`, so the portals' pinned copy carries them):
  - `icon-192.png`, 192x192, the mark filling the canvas;
  - `icon-512.png`, 512x512, the same;
  - `icon-maskable-512.png`, 512x512, background `--brand` (#1ca998) with the mark at 75% of the canvas, so the shield stays inside the 80% circle a launcher may crop to;
  - `apple-touch-icon.png`, 180x180, opaque, the mark filling the canvas (iOS paints transparent corners black).

  Then retire `brand/png/favicon-180.png`, which is the rounded favicon on a transparent canvas: take its row out of the script, `brand/profile.json` and `brand/README.md`. List the four new files in `brand/profile.json` (`kind` `favicon`, `size`, `background` `brand` for the maskable one, `generated` naming the script) and in the brand README. The script needs Playwright with a Chromium (its header says how); a Claude cloud session already has one. Check: `file site/assets/brand/*.png` shows each size; `node --test tests/brand.test.mjs` passes (it fails on a brand file the profile doesn't list); look at `icon-maskable-512.png` through a circle mask in Chrome DevTools (Application, Manifest, "Show only the minimum safe area for maskable icons").
- [ ] **3. Manifest for avd-ops.dev** (anyone). `site/manifest.webmanifest`:
  ```json
  {
    "name": "avd-ops",
    "short_name": "avd-ops",
    "description": "Docs for the AVD repos. Community research project. Use at your own risk. No warranty.",
    "start_url": "./",
    "scope": "./",
    "display": "standalone",
    "background_color": "#f4f6f9",
    "theme_color": "#0d1015",
    "icons": [
      { "src": "assets/brand/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any" },
      { "src": "assets/brand/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any" },
      { "src": "assets/brand/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable" }
    ]
  }
  ```
  `background_color` is `--bg` light and `theme_color` is `--shell` light, the ink of the brand bar in both themes; take both from `brand/profile.json`, never new hex values. Paths inside a manifest resolve from the manifest's own URL. No service worker: Chrome and Edge offer to install without one, and one would cache pages that must stay current. Check: a test in `tests/site.test.mjs` that parses the file, finds every icon on disk at its stated size (PNG width and height are bytes 16 to 23) and compares the two colors with the profile.
- [ ] **4. Head links** (anyone). In `shellHead()` in `scripts/site/shell.mjs`, after the icon link:
  ```html
  <link rel="apple-touch-icon" href="${up}assets/brand/apple-touch-icon.png">
  <link rel="manifest" href="${up}manifest.webmanifest">
  <meta name="theme-color" content="#0d1015">
  ```
  Then run `node scripts/site/apply-shell.mjs`, `node scripts/site/build-docs.mjs` and `node scripts/site/build-standards.mjs` so every page picks them up. Add the touch icon and theme color (not the manifest, which is per site) to the starter `templates/page.html` and the starter page in `scripts/site/build-kit.mjs`, then `node scripts/site/build-kit.mjs`. Check: extend the favicon assertion in `tests/site.test.mjs` to the touch icon and the manifest link; after Pages publishes, Chrome on https://avd-ops.dev/ shows the install button and DevTools, Application, Manifest lists no errors; on the iPad, Share, Add to Home Screen shows the square mark.
- [ ] **5. Design system release** (anyone, then owner). Raise the version line at the top of `avd-ops.css`, `avd-ops-shell.css`, `avd-ops-portal.css` and `theme.js` to the next minor after the newest one (2.7.0 on main as of 2026-10-22, so 2.8.0 unless another release lands first), add an "Installable pages" paragraph to `docs/design-system.md` (the files above, the head lines, a manifest per site with its own name and `start_url`, `manifest-src 'self'` in a page's CSP), and run `node scripts/site/design-manifest.mjs`: the new pictures land in `site/assets/MANIFEST.json` on their own because `brand/` is vendored whole. Check: `node scripts/site/design-manifest.mjs --check` and `node --test "tests/*.test.mjs"`. Then the owner merges and tags `ds-v<version>` on the merge commit.
- [ ] **6. Deployment portal** (anyone, in avd-landing-zone, after the tag). Re-vendor with the Cloud Shell block in [Take a pinned copy](design-system.md#take-a-pinned-copy) at the new tag (it copies `brand/` with the new pictures and rewrites `site/assets/design-system.lock.json`). Add `site/portal/manifest.webmanifest` like item 3 with `"name": "AVD Deployment Portal"`, `"short_name": "Deploy"`, `start_url` and `scope` `"./"`, and icon paths `../assets/brand/...`. In `site/portal/index.html` add the three head lines from item 4 with `../` paths, and add `manifest-src 'self'` to its Content-Security-Policy meta tag, because `default-src 'none'` blocks the manifest otherwise (a copy published with the policy as a response header, as the page's comment describes, needs it there too). Pages that are not installable (`site/region-latency/`, the redirect pages) take only the touch icon line. Check: add the new links to `build/tests/portal/design-system.test.mjs`; `node --test "build/tests/portal/*.test.mjs"`; after Pages publishes, DevTools on https://avd-ops.app/deploy/ shows the manifest with no errors and no CSP error in the console.
- [ ] **7. Assessment portal** (anyone, in avd-current-state, after the tag). The same as item 6 in `site/portal/`, with `"name": "AVD Assessment Portal"` and `"short_name": "Assess"`; if the page has or gains a CSP, it carries `manifest-src 'self'`. Check: `node --test "tests/portal/*.test.mjs"` (its `site.test.mjs` checks the lock file) and the same DevTools look where the portal is published.


## Centralized script and report hygiene rollout

Implements [Decision 0046](knowledge/decisions/0046-centralized-script-and-report-guardrails.md) and [`docs/script-and-report-standards.md`](script-and-report-standards.md) across every active repository in [`repos.json`](../repos.json) (`maturity != "parked"`). Parked repositories (`avd-hcl`, `avd-swarm`, `avd-second-brain`, `avd-remediate`) stay exempt until unparked.

After the `avd-ops` PR merges to `main`, each active sibling repository gets one small PR adding `.github/workflows/hygiene.yml` pinned to the merged 40-character commit SHA (Dependabot `github-actions` keeps the pin fresh alongside `sbom.spdx.json`) and syncing the **Centralize first** bullet in `AGENTS.md` `## Family rules`:

```yaml
name: hygiene

# Cross-repo encoding, PowerShell help parity, and report checks via avd-ops (ADR 0046).
on:
  pull_request:
  push:
    branches: [main]
  workflow_dispatch:

permissions: {}

jobs:
  hygiene:
    uses: avd-ops/avd-ops/.github/workflows/reusable-hygiene.yml@<40-char-sha> # main
    permissions:
      contents: read
```

Use `branches: [master]` for `avd-landing-zone`.

### Per-repo rollout checklist

- [ ] **`avd-ops`** *(this PR)*: lands ADR 0046, `docs/script-and-report-standards.md`, `scripts/ops/check_hygiene.py`, `scripts/ops/Check-PsHelpParity.ps1`, `.github/workflows/reusable-hygiene.yml`, `.github/workflows/hygiene.yml`, `scripts/family-check.mjs` drift check, `AGENTS.md`, and `docs/guardrails.md`.
- [ ] **`avd-current-state`**: add `.github/workflows/hygiene.yml` (defaults auto-discover its 5 top-level `*.ps1` entry points; add `report-files: 'examples/sample-*.html'` once Phase 1.4 merges), **retire `tests/EncodingGuard.Tests.ps1` and `tests/HelpParityGuard.Tests.ps1` from `avd-current-state#149`**, refresh `sbom.spdx.json` if required, and sync `AGENTS.md` `## Family rules`.
- [ ] **`avd-landing-zone`**: add `.github/workflows/hygiene.yml` (`branches: [master]`) with explicit `ps-entry-points` targeting its user-facing `scripts/**/*.ps1` entry points (after completing any missing `.PARAMETER` docs), refresh `sbom.spdx.json` if required, and sync `AGENTS.md`.
- [ ] **`avd-benchmark`**: add `.github/workflows/hygiene.yml` (defaults auto-discover `Invoke-AvdBenchmark.ps1`), refresh `sbom.spdx.json` if required, and sync `AGENTS.md`.
- [ ] **`avd-assess`**: add `.github/workflows/hygiene.yml` (UTF-8/mojibake active; PS help auto-skips with 0 root `*.ps1` entry points), refresh `sbom.spdx.json` if required, and sync `AGENTS.md`.
- [ ] **`avd-linecheck`**: add `.github/workflows/hygiene.yml` (UTF-8/mojibake active; PS help auto-skips with 0 root `*.ps1` entry points), refresh `sbom.spdx.json` if required, and sync `AGENTS.md`.

## AOF defensible architecture rollout

Implements [Decision 0047](knowledge/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md) and [`docs/aof-defensible-architecture-spec.md`](aof-defensible-architecture-spec.md) across the four active core repositories:

- [ ] **`avd-ops`** (`feat/aof-defensible-architecture`): ADR 0047, full spec, Gap E centralized agent-safety check in `scripts/ops/check_hygiene.py` and `reusable-hygiene.yml`, and cross-doc updates.
- [ ] **`avd-assess`** (`feat/aof-defensible-architecture-contracts`): `gaps/aof-defensible-architecture.md`, four new `dimensions.yaml` rows, and additive `C11`/`C33`/`C34` schema extensions (pin bump in `avd-current-state` follows next owner-tagged `avd-assess` release).
- [ ] **`avd-landing-zone`** (`feat/aof-defensible-architecture-and-l1-containment`): Gap C east-west NSG isolation and opt-in `restrictSessionHostEgress`, Gap D Honey Key Vault canary module, and Gap A deterministic L1 single-host containment module + `Invoke-AvdHostContainment.ps1` + offline Pester tests.
- [ ] **`avd-current-state`** (`feat/aof-defensible-architecture-posture`): Gap D `avd-security-canary=true` data-plane exclusion guard and six new `C34` posture checks in `Export-AvdSecurityPosture.ps1` (validated against pinned `contracts/security-posture.schema.json`).

## Parked

| Plan | Resume when | Detail |
|---|---|---|
| Intelligent AVD Insights diagnostics UI | Next priority after ADR 0053 unfreeze (`avd-current-state`, `avd-benchmark`, `avd-remediate`, `avd-swarm`, and `avd-second-brain` are active); additive `C26` `logAnalyticsApiHost` PR in `avd-assess` for Phase 2; six owner questions in spec §8.3 | [`docs/avd-insights-diagnostics-spec.md`](avd-insights-diagnostics-spec.md) |

> **Note:** `avd-linecheck` is now built (`pre-beta`) and listed on `repos.json` (`https://avd-ops.app/linecheck/`). The historical pick-up list below is retained for spike follow-up reference.

## avd-linecheck pick-up list

avd-linecheck ([spec](https://github.com/avd-ops/avd-linecheck/blob/main/docs/spec.md)) is parked. These items let the owner or any agent move it forward in small steps, each done and checked on its own. Part A is free and needs only a browser. Part B waits for the owner's go. Every change in avd-linecheck follows its [AGENTS.md](https://github.com/avd-ops/avd-linecheck/blob/main/AGENTS.md) and [CLAUDE.md](https://github.com/avd-ops/avd-linecheck/blob/main/CLAUDE.md), and its check is `node --test "tests/*.test.mjs"`.

### A. Device runs of the spikes (owner, free, no tenant)

Each page has one button and a "Copy the result" button. A result holds the browser name and timings only. Record it by editing [`spikes/README.md`](https://github.com/avd-ops/avd-linecheck/edit/main/spikes/README.md) on GitHub: paste it under that spike's heading as a fenced block with the date and the network type (home Wi-Fi, cellular, office), then "Commit changes" on a new branch, which opens a pull request. Never paste an IP address, a network or device name, or a location finer than a country.

- [ ] **A1. S1, browser sample against ping.** Open https://avd-ops.app/linecheck/s1/ and press the button. On the same device and network, run `ping login.microsoftonline.com` (Windows Command Prompt or macOS Terminal). Record the page's result and the ping round-trip times only (delete the address ping prints); if ping gets no reply, write "ping blocked". Do it on three networks: home Wi-Fi, cellular (phone hotspot), and one more if you can. Checks spec section 4.1's "upper bound on the round trip" wording on real networks.
- [ ] **A2. S3, browser capabilities.** Open https://avd-ops.app/linecheck/s3/ and press the button on each of: Safari on a Mac, Safari on the iPad, Firefox (any desktop), Chrome on Android if one is at hand. It makes no network request and asks for no permission. Record one block per browser.
- [ ] **A3. S4, the 8 MiB file.** Open https://avd-ops.app/linecheck/s4/ and press the button right away (cold), then again a minute later (warm). Do it on a desktop browser and on a phone, on Wi-Fi and on cellular (it downloads 40 MiB a run, so mind a metered plan). Record both runs. This decides whether the 8 MiB blob is a steady reading (spec section 4.4).
- [ ] **A4. Optional: S2 from home.** On a laptop on a home network (not Cloud Shell, which runs in Azure), run `curl -sI https://rdweb.wvd.microsoft.com/`. Record only the status line and the `x-ms-wvd-service-region` header, under S2.
- [ ] **A5. Fold the readings in** (anyone, after A1 to A3). Update the status table at the top of `spikes/README.md` and, where a reading changes a number or a wording, the spec section it names (4.1, 4.4, 13). If S1's ping comparison shows the browser sample is far from a real round trip, say so in 4.1 rather than tuning the bands.

### B. v0 build (waits for the owner's go)

The v0 scope is spec section 12.5: the run of section 5 with the generic pack, a verdict, an export with no personal data, and the paste-a-result view. Rules for every item: client-side only, no build step, plain HTML, CSS and JavaScript; nothing leaves the browser unless the user copies or downloads it; strict CSP (spec 8.2) with no inline script or style; the avd-ops design system and its wizard rules (one screen at a time, bottom line first, detail behind "+ more"); the probe from the shared portal engine, never a copy; build the download check, do not adopt `@cloudflare/speedtest` (spike S1 found its defaults call Cloudflare); the notice first on every page; American English, ASCII scripts. Do them in this order.

- [ ] **B0. The owner's go for v0** (owner). Read A1 to A5 first. Until the go, nothing below is built.
- [ ] **B1. Page frame** (anyone). `site/index.html` with the shell (bar, notice first, footer) from the design system vendored at the newest `ds-v` tag (2.5.0 or later, for the wizard) with its lock file; a `<meta>` CSP starting `default-src 'none'` before every script; a linked stylesheet only; `pages.yml` publishes `site/`. Check: tests for the notice, the CSP, no inline script or style (including `style=` attributes) and no absolute URL to the page's own origin; the `served` workflow stays green.
- [ ] **B2. Vendor the engine** (anyone). `core.js`, `bands.js` and `probe.js` from avd-ops `site/assets/engine/` at the newest `pe-v` tag, with a lock file and a hash test, as the portal engine spec section 4 describes. Check: the hash test fails when a vendored file changes.
- [ ] **B3. Packs** (anyone). `site/packs/schema.json`, `generic.json` (the page's own origin only, "reached or not") and a validator that refuses IP literals, private ranges, localhost and `http:`, and requires a claim on every threshold row and a final `otherwise` (spec 7). A test rebuilds `connect-src` from the pack and fails on a mismatch (spec 8.2).
- [ ] **B4. Download sufficiency** (anyone). Our own small function in `site/engine.js`: fetch `blobs/8m.bin` (random bytes made by a script, checked in with a hash) with `cache: 'default'`, catch a browser cache hit with `transferSize`, measure first byte to last, loaded latency only when the download ran 3 seconds, informational only (spec 4.4). Use A3's readings for the size. Check: Node tests on a scripted network.
- [ ] **B5. The run** (anyone). Nothing on page load; the page lists what it will contact (spec 8.1) before "Check my connection"; steps and deadlines as spec section 5, run through `probe.run` phases (jitter and the target region alone); `?region=` and `?lite` the only parameters. Check: a scripted test where every host times out ends in a verdict inside the run deadline, never a spinner.
- [ ] **B6. Verdict** (anyone). `site/verdict.js`, pure: the four states (`pass`, `warn`, `blocked`, `unknown`, `fail` only for a measured value over the line), worst first, one sentence per finding and the "not tested" list (spec 6.2). Check: fixtures, including a blocked network.
- [ ] **B7. Export** (anyone). `site/export.js`, pure: the JSON and summary of spec 8.3, top three regions by default. Check: a fixture holding an IP, a host name, a user name and a full user agent in the raw measurements, and a test that none reaches the output.
- [ ] **B8. Paste a result** (anyone). Schema check, render only enumerated states and numbers, sentences looked up from the shipped pack (spec 8.4). Check: a crafted paste with its own sentences renders none of them.
- [ ] **B9. Screens and access** (anyone). The wizard layout at 390px and 1440px, light and dark; a live-region progress bar; every state with a word and an icon; 44px touch targets; a word-list reading-level test on the sentences (spec 12.4).
- [ ] **B10. Close out** (anyone). Take the spike pages off Pages, update the README status and spec status, and move this plan's row from Parked to the table above.

### C. Also waiting for the owner

- [ ] **C1. Listing on avd-ops.dev** (owner). avd-linecheck stays off `repos.json`, `docs/knowledge/repos/`, the switcher and the site checklist until the owner says.
- [ ] **C2. v1 and later** (owner). The AVD pack (v1) reads avd-assess's endpoint map at a pin (Q6) with avd-current-state #28 aligned; device-only guided steps need the owner's captures (spec 18); every v2 server piece needs its own cost estimate and the exact go, and only free pieces are built (Q9).
