---
title: "From 23 Public Repos to 9 (3 Active): The avd-ops Consolidation Post-Mortem"
date: "2026-12-30"
summary: "How we consolidated 23 public repositories into three active repos, one archived vault, and five read-only stubs before external adopters arrived—and the real-run snags we hit along the way."
category: "Engineering"
repos: ["avd-ops", "avd-inspect", "avd-toolkit"]
tags: ["architecture", "governance", "github-actions", "release-engineering", "post-mortem"]
writtenBy: "Gemini"
author: "Nick Prignano"
assistedBy: ["Grok"]
---

In the eight days after [ADR 0056](../docs/decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.html), ceremony ate nearly a quarter of `avd-ops` commits (58 of 237, or 24.5%).

On December 30, 2026, we moved `github.com/avd-ops` from 23 public repositories down to **9**: **three active repos** (`avd-ops`, `avd-inspect`, `avd-toolkit`), **one archived vault** (`avd-archive`), and **five archived 1-page stubs**, while transferring dormant `avd-liquidware` out to public [`nickprignano/lw-automation`](https://github.com/nickprignano/lw-automation) ([ADR 0084](../docs/decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.html)). Because all seven forks across the org were owner-held personal forks (though GitHub fork counts cannot measure off-site clones or downloads), the owner waived ADR 0056 §4's two consecutive 30-day wait windows—and the monthly soak cycle originally listed in ADR 0084 §1 for deleting the 16 older archives—to finish the repo move before external adopters arrived. Repo moves, Pages cutover, and the first reconciliation wave are done; [`avd-toolkit#17`](https://github.com/avd-ops/avd-toolkit/pull/17), package ACLs, follow-up hardening, and docs refreshes remain open.

## Why we consolidated before adopters arrived

Cross-repo plumbing, pin drift, and a misleading repo name compounded quickly across six active repositories running 91 GitHub Actions workflow files.

Three concrete friction points drove the decision:

- **Cross-repo ceremony overhead:** In ADR 0084's 8-day `avd-ops` snapshot (`2026-12-22` to `2026-12-30`), 58 of 237 commits (24.5%—slightly under ADR 0056 §4's `>25%` threshold, single-repo scope, and including one-time consolidation folds) went to BOM refreshes, lifecycle/governance syncs, pin bumps, and Dependabot/release wiring across `avd-ops` (36), `avd-landing-zone` (14), `avd-swarm` (14), `avd-assess` (12), `avd-current-state` (8), and `avd-benchmark` (7). *(Git note: `793c73d3..d2aad36e` holds 238 commits in `avd-ops`.)*
- **Release churn and pin fan-out:** From `2026-12-22` through `2026-12-30` (9 calendar dates / 8 elapsed days), `avd-assess` published **17 GitHub Releases** (`v4.6.0`, `v4.7.0`, and `v5.0.0`–`v5.14.0`—ADR 0084 cited 11 for the later `v5.4.0`–`v5.14.0` burst), fanning out across three incompatible `PINS.json` schemas (`avd-benchmark` drifted back to `v5.5.0`) alongside 12 `*.lock.json` files in `avd-ops` (5 `avd-assess` copies, 5 self-integrity pricing/contract locks, and 2 `site/linecheck` asset locks).
- **Naming mismatch:** `avd-assess` performed zero Azure calls. It is a standards, citation, and contract library—not an estate scanner—and keeping that name permanently once adopters arrived would mislead every new user.

## Why three active repos, not two (and why five stubs stayed)

No path-level boundary exists for `GITHUB_TOKEN`, Actions cache, OIDC `sub`, or Sigstore attestations inside one repo, and `CODEOWNERS` only gates reviews.

Keeping [`avd-inspect`](https://github.com/avd-ops/avd-inspect) physically separate from [`avd-toolkit`](https://github.com/avd-ops/avd-toolkit) preserves a distinct trust boundary for the read-only PowerShell collector: separate `GITHUB_TOKEN` scope, separate Actions cache namespace, distinct repo-level OIDC `sub` (assuming cloud trust policies do not wildcard `repo:avd-ops/*`), and clean `gh attestation verify --repo avd-ops/avd-inspect` verification over Sigstore JSON bundles. Meanwhile, [`avd-ops`](https://github.com/avd-ops/avd-ops) stays the front-door site, KB, blog, brand, and edge router rather than turning a docs site into a release root.

We also split retired repositories into two buckets instead of deleting all 21 old names:

- **16 older already-archived repos → [`avd-archive`](https://github.com/avd-ops/avd-archive):** Consolidated with `git-filter-repo --to-subdirectory-filter` into one read-only public vault (751 commits, 14 namespaced `<repo>/<tag>` tags, `.github/workflows/` renamed to `_workflows/`, and Actions/Pages/Dependabot disabled before first push). After full-history `gitleaks`/leak scans, verified offline mirror bundles, and explicit owner `-DiscardLastCopy` confirmation (waiving ADR 0084 §1's monthly soak), the 16 source repos were deleted. Non-git metadata—closed issue/PR threads, Actions logs, rulesets, and `#N` PR references—does not transfer into git mirrors.
- **5 recently active names → archived 1-page stubs:** `avd-current-state` points to `avd-inspect`; `avd-assess`, `avd-landing-zone`, `avd-benchmark`, and `avd-swarm` point to `avd-toolkit`. Keeping the archived stubs reserves the repo names, disables pushes/workflows, prevents inbound 404s, and preserves attestation URLs; keeping each stub's `Protect release tags (v*)` ruleset adds defense-in-depth so tags cannot be republished if a stub is ever unarchived (obsolete cloud-side OIDC credentials must always be removed separately).

Browser portal origins are split into **Zone A** (`https://avd-ops.app/`) and **Zone B** (`https://workbench.avd-ops.app/`).

| Metric | Before (Dec 30 AM) | After (landed on `main`) | After [`avd-toolkit#17`](https://github.com/avd-ops/avd-toolkit/pull/17) |
| --- | --- | --- | --- |
| Public repos in `avd-ops` | 23 (6 active, 1 dormant, 16 archived) | 9 (3 active, 1 vault, 5 archived stubs) | 9 (unchanged) |
| Active code repos (excl. `avd-ops`) | 5 | 2 (`avd-inspect`, `avd-toolkit`) | 2 (unchanged) |
| Workflow files across active repos | 91 (`avd-ops` 36, 5 code repos 55) | 53 (`avd-ops` 36, `avd-inspect` 8, `avd-toolkit` 9) | 57 (`avd-toolkit` 13) |
| Workflow files across merged toolkit repos | 47 (across 4 repos) | 9 in `avd-toolkit` | 13 in `avd-toolkit` |
| `PINS.json` files / schemas | 3 incompatible schemas across sibling repos | 4 intra-repo files in `avd-toolkit` (distinct schemas; `benchmark/PINS.json` still at `v5.5.0`) + 1 cross-repo boundary target | Same (unification pending) |
| Portal origins | Shared `avd-ops.app` origin | Split: Zone A on `avd-ops.app`, Zone B on `workbench.avd-ops.app` | Same |
| Partner tier (`avd-liquidware`) | Dormant inside `avd-ops` | Public [`nickprignano/lw-automation`](https://github.com/nickprignano/lw-automation) | Same |

*(Workflow counts measure YAML files, not billed Actions minutes. On private forks/clones, GitHub Free caps include 2,000 min/mo, 500 MB combined Actions/GHCR storage, and a 2× Windows minute multiplier.)*

## CI, releases, and browser origin hardening

Merging four repositories into `avd-toolkit` paid off only with strict top-level permissions, path filtering, and explicit origin isolation.

- **Single fail-closed PR gate vs. current CodeQL matrix:** `avd-toolkit`'s always-run `ci-gate.yml` uses `dorny/paths-filter` pinned by 40-char commit SHA, sets `run_all="true"` on root/`.github/**` edits, renames/deletes, or `>=300`-file diffs, has zero `pull_request_target`, and uses top-level `permissions: {}` (no `id-token`) with read-only job permissions. Today, however, `codeql.yml` has **no job-level path filter**: edits to `.github/workflows/**` or any code directory (plus its Monday cron) run all four matrix languages, including `csharp` on `windows-latest` building the three `net48` projects. Scoping C# CodeQL to `benchmark/**` is queued as a follow-up optimization.
- **Per-component SemVer tags and Sigstore attestations:** `avd-toolkit` releases under `standards/v*`, `deploy/v*`, `benchmark/v*`, and `workbench/v*` with immutable tag rulesets. Per [ADR 0074](../docs/decisions/0074-unsigned-attested-release-posture-for-avd-current-state.html), public GitHub Sigstore build-provenance attestations cost `$0/mo` (verified via `gh attestation verify`), while maintainer release-asset signing (e.g., Azure Artifact Signing at `$9.99/mo`) stays paused—so we do not label releases "signed." *(Other hosting meters—Cloudflare Workers serving both `avd-ops.app` and `workbench.avd-ops.app`, adopter SWA Free/Standard tiers, ACA Consumption grants, and Log Analytics `DailyCap`—are tracked separately in ADRs 0026, 0055, and 0080.)*
- **`avd-ops-release` App scope:** Live inspection confirmed the `avd-ops-release` GitHub App uses `repository_selection: "all"`, which is why `avd-inspect` and `avd-toolkit` needed no install change. Because `"all"` also covers archived stubs, `avd-archive`, and future org repos (even though `cut-release.yml` requests tokens scoped to `avd-inspect,avd-toolkit,avd-ops`), narrowing the org install to `"selected"` is on our hardening list.
- **Origin isolation and live cutover:** After enabling workflow-based GitHub Pages on `avd-inspect` and `avd-toolkit` and cutting over Cloudflare routing (Zone B on `workbench.avd-ops.app`, portals refusing boot on `*.github.io`), live `curl` checks on `2026-12-30` (UTC) returned `200` on all 9 direct endpoints (`https://avd-ops.dev/`, `https://avd-ops.app/`, `https://avd-ops.app/deploy/`, `https://avd-ops.app/linecheck/`, `https://avd-ops.app/interrogate/`, `https://avd-ops.app/assess/`, `https://avd-ops.app/status/`, `https://avd-ops.app/benchmark/`, and `https://workbench.avd-ops.app/`) and `301` on `https://avd-ops.app/workbench/` → `https://workbench.avd-ops.app/`. *(Direct `*.github.io` boot-refusal browser verification remains a follow-up check.)*
- **Legacy cleanup:** Normalizing `avd-landing-zone`'s `master` branch to `main` preserved rollback tag `deploy/v1.2.1-legacy-bicep` and dropped frozen root `bicep/`, `site/portal/`, and duplicate `buddy/app/` mirrors from `workbench/`.

## Six real-run snags and how we fixed them

Every migration spec misses platform quirks until you push commits, detach org configs, and archive repositories against the live GitHub API.

1. **Solo-maintainer ruleset deadlock:** Branch rulesets with `require_code_owner_review: true` and `bypass_actors: []` block a solo maintainer from merging their own PRs even when every check is green. Setting `require_code_owner_review: false` keeps required checks, linear history, thread resolution, and CodeQL enforced without locking out the owner.
2. **Workflow-only PR CodeQL deadlock:** When a ruleset requires CodeQL, a PR editing only `.github/workflows/**` stalls if no `actions` analysis reports. Adding `.github/codeql/codeql-config-actions.yml` and the `actions` matrix entry to `avd-toolkit`'s custom `codeql.yml` in [`avd-ops/avd-toolkit#15`](https://github.com/avd-ops/avd-toolkit/pull/15) unblocked Dependabot PR [`#10`](https://github.com/avd-ops/avd-toolkit/pull/10) (`azure/login` `3.1.0 -> 3.1.1`) across all four CodeQL matrix languages (`actions`, `csharp`, `javascript-typescript`, and `python`).
3. **Org-level CodeQL Default Setup `HTTP 422` lock:** Disabling Default Setup on `avd-toolkit` returned `HTTP 422` ("controlled by organization administrators") because it inherited an org code-security configuration. Detaching `avd-toolkit` let us set Default Setup to `not-configured` for custom SARIF uploads—and because detaching also drops org-managed enforcement of bundled controls, we explicitly verified `secret_scanning`, `secret_scanning_push_protection`, and `dependabot_security_updates` remain `enabled` on `avd-toolkit`. (An org config with CodeQL Default Setup disabled is cleaner long-term.)
4. **Preserving four public GHCR container images:** Pre-deletion checks caught four live public packages (`avd-buddy`, `avd-swarm-mcp`, `avd-swarm-agents`, `avd-swarm-alert-job`) linked to `avd-ops/avd-swarm`. Keeping `avd-swarm` as an archived stub keeps all four digest-pinned images anonymously pullable. [`avd-ops/avd-toolkit#17`](https://github.com/avd-ops/avd-toolkit/pull/17) migrates all four build workflows under `workbench/...` (preserving frozen image names per ADR 0055 §1.1, top-level `permissions: {}`, and `packages: write` only on publish jobs from protected refs—never PRs). After merge, the owner still needs to grant `avd-ops/avd-toolkit` Actions **Write** on each package and remove stale `avd-swarm` linkage after the first push. *(Follow-up: deduplicate uncached double Docker builds and add a retention cap for `sha-<12>` tags.)*
5. **Disabling GitHub Pages on archived repos:** Three older archived repos (`avd-learn`, `avd-linecheck`, `avd-migrate`) still had `has_pages=True`. GitHub rejects Pages mutations on archived repos, so after ensuring Actions were disabled, the script ran `unarchive` → `DELETE /repos/.../pages` → `re-archive` in a `try`/`finally` block and re-read each repo via GET to confirm `archived == true` and `has_pages == false` before later deletion. *(Note: `try`/`finally` is best-effort against process kills or API `5xx` errors; always verify post-state via GET.)*
6. **Fork-network `HTTP 422` during repo transfer:** Transferring `avd-ops/avd-liquidware` to `nickprignano/lw-automation` initially failed with `HTTP 422` because the target account already held a fork in the same network. Preserving the fork's unique branch upstream first, deleting the stale fork, and calling `/transfer` with `new_name=lw-automation` moved the repo cleanly without losing a commit.

## What comes next

The repo topology and first reconciliation PRs are landed; workflow migration, package ACLs, follow-up hardening, and docs refreshes remain.

- **Merged reconciliation wave:** [`avd-ops/avd-ops#585`](https://github.com/avd-ops/avd-ops/pull/585) updated `AGENTS.md`, `repos.json`, `lifecycle.json`, and generated site/KB metadata; [`avd-ops/avd-inspect#4`](https://github.com/avd-ops/avd-inspect/pull/4) restored the canonical brand line and family table; [`avd-ops/avd-toolkit#16`](https://github.com/avd-ops/avd-toolkit/pull/16) added root `AGENTS.md`, `README.md` interlinks, and SHA-pinned `reusable-hygiene.yml` (ADR 0046).
- **Ready to merge:** [`avd-ops/avd-toolkit#17`](https://github.com/avd-ops/avd-toolkit/pull/17) (GHCR image-build workflows) is now `CLEAN` with all four Docker build, Trivy, and container smoke tests green.
- **Open follow-ups and gates:** Grant `avd-toolkit` Actions **Write** on the four GHCR packages; narrow `avd-ops-release` App scope from `"all"` to `"selected"`; unify the four intra-repo `PINS.json` files inside `avd-toolkit`; job-path-filter C# CodeQL to `benchmark/**`; bind `benchmark-live.yml`'s `go_batch` validation stub to single-use approval state before live deploys (noting private GitHub Free repos lack Environment required reviewers); verify ADR 0084's pending Azure residual-meter, `BasicRegionalAutomationAccounts = 2` quota, and Phase 4 live canary checks; triage `avd-toolkit`'s 8 initial monthly Dependabot PRs (`#6`–`#13`); and complete the full README/docs/website refresh pass.

Read the full decision record in [ADR 0084](../docs/decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.html), or browse the consolidated historical vault at [`avd-ops/avd-archive`](https://github.com/avd-ops/avd-archive).

*Community research project, not for production, provided as is; not affiliated with the author's employer or Microsoft.*
