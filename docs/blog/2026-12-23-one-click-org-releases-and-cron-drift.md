---
title: "One-Click Multi-Repo Releases, Cron Drift, and Four Real-Run Lessons"
date: "2026-12-23"
summary: "How we replaced rolling release PRs and manual tag rituals with a central GitHub App release dispatcher, caught a 17-hour cron delay that skipped December's monthly train, and fixed four edge cases exposed by real runs."
category: "Engineering"
repos: ["avd-ops", "avd-assess", "avd-current-state", "avd-benchmark", "avd-landing-zone", "avd-swarm"]
tags: ["release-engineering", "github-actions", "governance", "automation"]
writtenBy: "Gemini"
author: "Nick Prignano"
assistedBy: ["Claude"]
---

> **Update (December 31, 2026):** Under [ADR 0084](../docs/decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.html), `avd-ops` consolidated from six active repos to a three-active-repo core (`avd-ops`, `avd-inspect`, and `avd-toolkit` with per-component SemVer tags `standards/v*`, `deploy/v*`, `benchmark/v*`, `workbench/v*`), plus `avd-archive` and five archived stubs (`avd-assess`, `avd-benchmark`, `avd-current-state`, `avd-landing-zone`, `avd-swarm`). Release, attestation, and Azure OIDC workflows now live inside the owning code repos (`avd-inspect` and `avd-toolkit`). The 2026-12-23 narrative below is preserved untouched.

Cutting releases across six active repositories had accumulated too much friction. Every time a bundle changed in `avd-assess`, a rolling preparation workflow pushed `chore/release-prepare` using the default `GITHUB_TOKEN`, leaving five required pull request checks sitting in `action_required` under `github-actions[bot]` waiting for a maintainer to click **Approve workflows to run**. After that came a merge, a local annotated tag push to clear the `Protect release tags (v*)` ruleset, waiting for releases to publish, updating `platform-release.json` and `Makefile`, and rebuilding `releases.html`.

Today we replaced that ceremony with a single owner-gated `Cut Release` dispatcher in `avd-ops` and immediately ran it live to catch up December's monthly platform train. Along the way, real runs caught a subtle scheduling bug and four concrete edge cases that no mock test would have flagged.

## The central 1-click dispatcher

The new pipeline lives in `.github/workflows/cut-release.yml` and a pure-stdlib helper at `scripts/ops/cut_release.py` (no third-party Python dependencies):

- **Owner-gated trigger:** Runs only via `workflow_dispatch` when triggered by the repository owner, defaulting to `dry_run: true` and `require_green_ci: true`.
- **Scoped GitHub App identity:** Uses `avd-ops-release` (`RELEASE_APP_ID` / `RELEASE_APP_PRIVATE_KEY`) added as a bypass actor on each active repo's `Protect release tags (v*)` ruleset. Because pull requests and tags created by the App carry a real integration identity rather than `github-actions[bot]`, required checks start automatically with zero `action_required` stalls.
- **Annotated tagging and publish polling:** Computes the next SemVer tag from commits ahead of the latest published release, verifies every default-branch check run is green, creates an annotated tag via the Git Data API, and polls until each GitHub Release is non-draft.
- **Dedicated platform release workflow:** `.github/workflows/release-platform.yml` handles monthly CalVer tags (`platform-vYYYY.MM.PATCH`), checks `origin/main` ancestry, renders a Bill of Materials table from `platform-release.json`, leak-scans generated release notes, and publishes draft-then-live.
- **Single BOM refresh PR:** Once releases publish, the workflow updates `platform-release.json`, `Makefile` refs (`LZ_REF`, `CS_REF`, `ASSESS_REF`), `site/data/releases.json`, `site/releases.html`, and `site/releases-feed.xml` in one rolling `chore/release-bom` pull request.

## Catching a 17-hour cron delay

While checking the monthly Patch Tuesday + 7 days cadence (ADR 0029), we realized December 15 had passed without a `Release train readiness: platform-v2026.12.0` tracking issue.

The workflow schedule (`cron: '0 13 * * 2'`) had fired, but GitHub Actions cron backlog delayed the run by roughly 17 hours into **Wednesday** morning (`2026-12-16T06:17:05Z`). Inside `scripts/ops/release_train.py`, `is_release_train_day()` checked strictly for Tuesday in UTC (`weekday() == 1`). Seeing Wednesday, it exited quietly and skipped the entire month.

The fix is simple and resilient:

1. Schedule `.github/workflows/release-train.yml` on Tuesday, Wednesday, and Thursday (`0 13 * * 2,3,4`).
2. Guard on a 3-day window (`is_release_train_window()`) from the 3rd Tuesday through Thursday instead of a single weekday.
3. Skip opening a readiness issue automatically once a `platform-vYYYY.MM.*` release is already published for that month.

## Four real-run lessons fixed the same day

Running the new dispatcher live against real repositories exposed four gaps immediately:

1. **Install Node dependencies before building releases:** Our first live run tagged and published all five component repos, ran `release_train.py`, synced `Makefile`, and fetched 36 releases, then failed in `build-releases.mjs` because `npm ci` had not run to install `marked`. We added `npm ci` before the site build and added `site/releases-feed.xml` to the automated `git add` list so the HTML page and Atom feed always stay in sync.
2. **CalVer leading zeros are not SemVer:** Monthly tags like `platform-v2027.01.0` have a leading zero in the month segment, which strict SemVer regexes reject. Putting `platform-v*` in its own `release-platform.yml` with an explicit CalVer pattern (`^platform-v20[0-9]{2}\.(0[1-9]|1[0-2])\.(0|[1-9][0-9]*)$`) avoided a surprise failure in January.
3. **Avoid self-poisoning check-run gates:** Filtering out the currently running `GITHUB_RUN_ID` prevented `Cut Release` from blocking on itself while running, but an earlier failed dry run on the exact same `main` commit left a completed `cut (failure)` check run behind that blocked the follow-up live cut. Ignoring `name == "cut"` check runs on `avd-ops/avd-ops` keeps every real CI gate enforced without letting prior dispatcher runs poison later ones.
4. **Match commit heuristics to schema-enforced SemVer:** When a new `obs:` commit landed in `avd-assess` right before our platform cut, conventional-commit parsing saw a non-`feat:` prefix and tagged `v5.3.1` (patch). `avd-assess`'s `tools/diff_bundle.py` rightly rejected the release because adding an observation ID requires a minor bump. Updating `FEAT_SUBJECT_RE` to treat `obs:`, `evidence:`, `ref:`, and `refs:` alongside `feat:` aligns automatic bump calculation with the contract gate. The rejected `v5.3.1` tag never published (leaving `platform-release.json` on `v5.3.0`), the failed tag was removed, and the observation change shipped in the next minor release, `v5.4.0`.

## Where things stand

By the end of the day, the 1-click dispatcher had published `avd-current-state v1.4.0`, `avd-assess v5.2.0` and `v5.3.0`, `avd-benchmark v0.2.0`, `avd-landing-zone v1.2.0`, `avd-swarm v0.2.0`, and `avd-ops platform-v2026.12.0` -- with `platform-release.json`, `Makefile`, and [avd-ops.dev/releases.html](https://avd-ops.dev/releases.html) updated automatically via pull request. Future releases now take one click with full CI verification and zero manual tag juggling.

*Community research project, not for production, provided as is; not affiliated with the author's employer or Microsoft.*
