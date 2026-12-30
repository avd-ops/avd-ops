# Org Consolidation Blueprint & Execution Runbook (`avd-ops` + `avd-inspect` + `avd-toolkit` + `avd-archive`)

- **Decision record:** [ADR 0084](knowledge/decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)
- **Date:** `2026-12-30`
- **Status:** Approved architecture; Phase 0 preparation active (zero repo deletions or GitHub transfers executed beyond the already-completed public `nickprignano/lw-automation` transfer).
- **Review gate:** Completed 1+1 read-only review (internal 3-lens red-team + cold external review); every accepted finding is folded into the requirements and Phase 0–5 runbook below.

---

## 1. Empirical Baseline (`2026-12-30`)

`github.com/avd-ops` holds 23 public repositories prior to consolidation (private workspace repositories are excluded from this public document):

| Group | Repositories | Approx. Size | Workflows / State |
| :--- | :--- | :--- | :--- |
| **Active core (6)** | `avd-ops` (39.6 MB), `avd-current-state` (5.8 MB), `avd-assess` (4.4 MB), `avd-benchmark` (1.5 MB), `avd-landing-zone` (6.2 MB, `master`), `avd-swarm` (5.4 MB) | ~62.9 MB | 91 Actions workflows total (`avd-ops` 36, `avd-landing-zone` 14, `avd-swarm` 14, `avd-assess` 12, `avd-current-state` 8, `avd-benchmark` 7). All 6 have `pages=True`. 6 open issues across the 5 non-`avd-ops` repos (`avd-assess` 1, `avd-benchmark` 1, `avd-current-state` 1, `avd-landing-zone` 3, `avd-swarm` 0). |
| **Departing dormant (1)** | `avd-liquidware` (0.7 MB) | ~0.7 MB | Transferred out of `avd-ops` to public `nickprignano/lw-automation`. |
| **Already archived (16)** | `avd-aws`, `avd-azure`, `avd-entra`, `avd-gcp`, `avd-hcl`, `avd-intune`, `avd-learn` (`pages=True`), `avd-linecheck` (`pages=True`), `avd-m365`, `avd-migrate` (`pages=True`), `avd-networking`, `avd-power-platform`, `avd-remediate`, `avd-second-brain` (7 open issues), `avd-security` (1 open issue), `avd-servicenow` | ~14.2 MB | All 16 carry `archived=True`; 3 still expose GitHub Pages (`avd-learn`, `avd-linecheck`, `avd-migrate`). |

### Post-ADR 0056 Friction Snapshot (`2026-12-22` to `2026-12-30`)

- **Cross-repo plumbing:** 58 of 237 `avd-ops` commits (24.5%) over 8 days touched BOM refreshes, lifecycle/governance syncs, pin/lockfile bumps, consolidation folds, or Dependabot/release wiring.
- **Release and pin churn:** `avd-assess` (`v5.14.0`) cut 11 releases in 8 days across 3 incompatible `PINS.json` schemas (`avd-benchmark` drifted to `v5.5.0`) and 12 `*.lock.json` files inside `avd-ops`.
- **Naming mismatch:** `avd-assess` performs zero Azure calls; it hosts standards, citations, pricing catalogs, and schemas.
- **Adoption baseline:** Zero external forks across all 23 public repos (un-forked clones and release downloads are not captured by `forks_count`).

### Formal ADR 0056 `§4` Amendment

ADR 0056 `§4` required `>25%` plumbing (or `>4` maintainer hours/week) across two consecutive 30-day windows before accelerating consolidation. ADR 0084 formally waives that wait because zero external forks exist on `2026-12-30` and waiting 60 days increases breaking-change risk without protecting existing adopters. Monthly grouped Dependabot stays in force.

---

## 2. Target Topology

### 2.1 Active Public Repositories (3)

1. **`avd-ops/avd-ops`** — Front door, docs, brand, and edge router:
   - `avd-ops.dev` site (`site/`, `scripts/site/`, `brand/`, `brand-v3/`).
   - Knowledge base (`docs/knowledge/`) and blog (`docs/blog/`).
   - `workers/app-router/` (`avd-ops.app` and `workbench.avd-ops.app` CSP/proxy routing; protected by its own ruleset and deployment environment).
   - `site/linecheck/` (static browser network check, 8.71 MB; stays in `avd-ops` while zero tenant credentials exist).
   - `brain/` KB runtime (any future mutating or credentialed runner/MCP client splits into `avd-toolkit`).
   - `migration-factory/` (verified offline Layer A/B only per `migration-factory/README.md` — *"never changes Azure directly"*; optional future move to `avd-toolkit/migration/` is hygiene, not a security blocker).
   - `lifecycle.json`, `repos.json`, `disclaimer.json`, and centralized hygiene workflows (`reusable-hygiene.yml`, `reusable-security.yml` without signing/release ownership).

2. **`avd-ops/avd-inspect`** — Standalone read-only collector, validator, and `/interrogate/` portal (replaces `avd-current-state`):
   - Physical repo-level trust boundary: zero shared `GITHUB_TOKEN`, Azure OIDC subject, or Actions cache with write, spend, or AI code.
   - `profiles.readonly` disclaimer embedded inside the release zip; release fails if profile mismatches.
   - Allowlist-based `ReadOnlyGuard.Tests.ps1` (permits approved PowerShell/.NET read-only APIs rather than relying on a denylist that misses `Invoke-Expression`, aliases, call operators, or `Invoke-RestMethod -Method POST`).
   - Zip built strictly from an explicit path allowlist in one isolated release job with `--no-cache`.
   - Documented adopter verification:
     `gh attestation verify avd-inspect-vX.Y.Z.zip --repo avd-ops/avd-inspect --signer-workflow avd-ops/avd-inspect/.github/workflows/release-inspect.yml --source-ref refs/tags/<tag> --deny-self-hosted-runners`
   - Vendors or digest-pins the small `standards/` schema subset it requires; `avd-inspect` carries no runtime coupling to `avd-toolkit`.

3. **`avd-ops/avd-toolkit`** — Unified toolkit monorepo (default branch `main`):
   - `standards/` (formerly `avd-assess`, zero Azure calls): single source of truth for citation graph, JSON schemas, `sizing_engine`, `retail-catalog`, and `workload-plan-core.js`.
   - `deploy/` (formerly `avd-landing-zone`, `master` normalized to `main`): ADR 0078 orchestration front door composing pinned `Azure/missionlz`, `Azure/FederalAVD`, and `planes/` overlays. Retains frozen legacy root `bicep/` and `site/portal/` only until ADR 0078 Wave 1 protected rollback tag is cut; removed at `HEAD` afterwards (preserved in git history and Phase 0 mirror).
   - `benchmark/` (formerly `avd-benchmark`): `AvdBenchmark.RpaWorker` (`net48`), `DriverCapture`, `FixtureApp`, `packaging/federalavd/`, and spend-bearing sandbox runner (`scripts/runner/`, `infra/guard/`, `infra/driver-vm/`, `infra/sidecar-vm/`).
   - `workbench/` (formerly `avd-swarm`): agents, `gate/`, `mcp_server/`, `remediate/`, 3 Dockerfiles, and ACA Bicep. Imports `../standards/` directly; removes duplicated `buddy/app/{deploy,assess,status}/` mirrors.
   - `portals/`: static browser UIs served behind `avd-ops/workers/app-router/`, refusing boot when `location.hostname` ends with `github.io`.

### 2.2 Archive Vault & Superseded Name Stubs

- **`avd-ops/avd-archive` (`archived=true`):** Consolidates the 16 already-archived public repos (~14.2 MB) under `<repo-name>/` using `git-filter-repo --to-subdirectory-filter <repo-name>/`.
  - Every `.github/workflows/` tree is renamed to `_workflows/` pre-push; Actions, Pages, and Dependabot are disabled *before* the first push.
  - Excludes `gh-pages` and unrewritten branches.
  - Stores `ARCHIVE-INDEX.md` (untrusted issue/release text escaped and fenced) and `metadata/<repo-name>.json` (marked untrusted data): original repo URL, description, original-to-rewritten SHA map, tag map (`<repo>/<tag>`), license path, Git LFS inventory, closed and open issue/PR/comment exports, and SHA-256 checksums for downloaded release binary assets.
  - Notes explicitly that legacy `deploy/bicep/` and `deploy/site/portal/` dropped from `avd-toolkit` `HEAD` remain preserved in the Phase 0 mirror bundle.
- **5 Archived 1-Page Stubs (`archived=true`):** `avd-assess`, `avd-benchmark`, `avd-current-state`, `avd-landing-zone`, and `avd-swarm` remain archived with a single README pointing to `avd-inspect` or `avd-toolkit`, preventing OIDC federated-credential reuse, attestation-identity breakage, GitHub namespace-recycling hazards (note GitHub only retires deleted names automatically above its weekly clone/Actions-use or Marketplace-action threshold), and external link rot.

---

## 3. Release, Security, Browser Origin, and Spend Contracts

### 3.1 Per-Component SemVer (V2) & `$0/mo` Unsigned SLSA Attestation

- Tag globs: `standards/v*`, `deploy/v*`, `benchmark/v*`, and `workbench/v*` in `avd-toolkit`; `v*` in `avd-inspect`.
- Do *not* rely on `paths:` filters on tag pushes; isolate releases via tag globs, immutable tag rulesets, per-tag concurrency groups, and one signer workflow per tag family.
- Embed the pinned `standards` digest inside each component's CycloneDX SBOM.
- Build and attest each release zip in **one isolated job** with `--no-cache` (never pass build artifacts from a separate untrusted job via `download-artifact`, and never restore caches populated by `main` or PR workflows).
- Release, attestation, and Azure OIDC workflows live in the repository owning the code (`avd-inspect` or `avd-toolkit`), **not** in `avd-ops/reusable-release.yml`, pinned by 40-char Action SHAs. Org default `GITHUB_TOKEN` is `contents: read`.
- **Terminology & cost posture (ADR 0074):** Releases are **unsigned, SLSA/provenance-attested (`$0/mo`)** with `.sha256` checksums — never describe them as "signed". Azure Artifact Signing (`$9.99/mo`) stays paused behind Guardrail 5.
- **Release-note hygiene:** Scan generated release notes (`releases/generate-notes`) for banned strings, bidi/invisible Unicode characters, and prompt-injection payloads before publishing.
- **Per-component disclaimer profiles:** Run disjoint `sync-disclaimer.mjs` / `reusable-hygiene.yml` checks per notice profile so `readonly` and `labOnly` `retiredPhrases` never collide (`avd-inspect` carries `readonly`; `avd-toolkit` components carry `labOnly`).
- **ADR 0029 & ADR 0083 compatibility:** Preserve `avd-swarm`'s W1 guard (no `id-token: write` on `release.yml`), strict 3-part SemVer without `-rc` for `standards/`, and PR-ref allowlists where `dependsOn` references pre-consolidation `#N` PR numbers.

### 3.2 Browser Origin & CSP Hardening

- **Hostname split:** Zone B (`workbench`) moves to `workbench.avd-ops.app`; Zone A (`interrogate`, `benchmark`, `deploy`) stays on `avd-ops.app`.
- **`github.io` boot refusal:** Portals check `location.hostname` and refuse to boot on `*.github.io` (GitHub Pages ignores HTTP CSP response headers and `<meta>` `frame-ancestors`).
- **Worker hardening (`workers/app-router/src/index.mjs`):**
  - Strip `service-worker-allowed` inside `withSecurityHeaders`.
  - Export `INTERROGATE_CSP`.
  - Replace `preserveUpstreamCsp` on `/benchmark/` with strict Worker-enforced CSP.
  - Reconcile `/deploy/*` 301 redirects (`routes.mjs`) with `isZoneAPath` (`index.mjs`) and `site/deploy/` zip ownership (`pages.yml:70` `federalavd-deploy-offline.zip`).
  - Protect `workers/app-router/**` via dedicated ruleset and deployment environment so `site/` regenerations cannot modify CSP routing in the same merge.
- **Zero-storage token invariant (ADR 0064):** Drop `localStorage`/cookie prefixing as a security claim; keep `/deploy/` state strictly in memory.
- **ADR 0080 SWA Free parity limits:** Preserve `SWA_ENABLE_LINECHECK_API=false`, `host.json` App Insights guards, `250 MB/env` (`500 MB` total, `100 GB/mo` egress, Commercial-only 5 regions; single-tenant Entra auth requires ACA Consumption or `$9/mo` SWA Standard).

### 3.3 CI, CodeQL, Dependabot, and Lockfiles

- **`ci-gate.yml` (sole required status check):**
  - Pin `dorny/paths-filter` by 40-char commit SHA.
  - Permissions: `contents: read`, `pull-requests: read`, `id-token: none`. Forbid `pull_request_target` and PR-head-executing `workflow_run`.
  - Fetch full PR diff history; fail closed (run all suites) on filter error, `>=300` changed files (PR files API limit), renames/deletes, or canceled upstream jobs.
  - Protect `.github/workflows/**`, `dependabot.yml`, `standards/**`, and `ci-gate.yml` via rulesets and `CODEOWNERS`.
- **CodeQL:** Disable GitHub CodeQL Default Setup in `avd-toolkit` before enabling advanced path-scoped workflows (prevents double scans). Scope `csharp` (Windows) to `benchmark/**` + weekly schedule; `python` to `standards/**` + `workbench/**`; `javascript-typescript` to `standards/**` + `portals/**` + `workbench/**`.
- **`reusable-security.yml` prerequisites:** Add a 40-char SHA-pinned `tools-ref` input (replacing mutable `ref: 'main'`), scan subdirectory `package-lock.json` files (not only repo root), and add a `runs-on` input for Windows C# CodeQL.
- **Dependabot:** Keep `interval: "monthly"` grouped updates (per ADR 0056) by directory/ecosystem (`standards`, `workbench`, `benchmark`, `portals`, `github-actions`, plus `docker` for the 3 `workbench/` Dockerfiles). Do not automerge dependency PRs into release branches.
- **Lockfiles (exact inventory of the 12 `*.lock.json` files in `avd-ops`):**
  - 5 copy from `avd-assess` (repointed to `avd-toolkit/standards/`): `site/data/{security-review,threat-register}.lock.json`, `site/data/standards/standards.lock.json`, `site/deploy/{caf-binding,federalavd-handoff}.lock.json`.
  - 5 self-integrity pricing/contract locks (`avd-pricing-catalog-lock/v1`, retained in `avd-ops` with one canonical Retail Prices refresh path so `/deploy/` and `benchmark/` never drift): `data/pricing/retail-catalog.lock.json`, `site/deploy/{deploy-contract,missionlz-contract,missionlz-retail-prices,retail-prices}.lock.json`.
  - 2 `avd-ops` asset locks (retained): `site/linecheck/assets/{design-system,engine}.lock.json`.
  - Keep one hashed lockfile per ecosystem under `standards/` (do not drop reproducible build hashes).

### 3.4 Spend-Bearing `benchmark/` & Private Caller Controls

- Zero Azure OIDC permissions on PR workflows (`id-token: none`).
- Spend-bearing `benchmark/` runs require a GitHub Environment with required reviewer, `job_workflow_ref` + Environment OIDC subject pinning, and dispatch input matching `go batch <id> $<total>` (with `<estimate-sha256>` on `deploy/` MCP apply per ADR 0078).
- Private companion callers and `DetachedAci` use shallow sparse checkouts (`--depth 1 --filter=blob:none --sparse` for `benchmark/` and `standards/`) to stay within `S = 0.25 h` startup caps and re-baseline `runnerMaxUsd`/NAT egress and GitHub Free quota (`2,000 min/mo`, `500 MB` storage per ADR 0026).

---

## 4. `avd-ops` Consumer Cutover Inventory (Phase 3)

Every file below must be updated in the Phase 3 cutover PR before retiring or redirecting source repos:

- `lifecycle.json`, `repos.json` (plus `docs/knowledge/repos/` pages and README brand lines), `docs/knowledge/family.yaml` (`id: avd` reference).
- `scripts/board/repos.txt` (remove `avd-second-brain` and the 5 superseded active repos; add `avd-inspect` and `avd-toolkit` — leaving a deleted repo causes ~240 failing `board-sync.yml` runs/month at `cron: '17 */3 * * *'`).
- `scripts/site/fetch-releases.mjs:65` & `fetch-metrics.mjs:97` (filter archived/parked repos before any deletion so HTTP 404 never freezes daily `pages.yml` snapshots; add pagination beyond `per_page=30`/`100`).
- `.github/workflows/reusable-pin-sync.yml`, `reusable-docs-check.yml`, `reusable-security.yml`, `cut-release.yml` (and the release GitHub App installation repository list), `pages.yml:70`.
- `platform-release.json`, `Makefile`, `scripts/ops/release_train.py`, `scripts/ops/build-releases.mjs`, `scripts/ops/check_hygiene.py:3163-3176` (remap Rule B `superseded_paths` to `deploy/...` so ADR 0066 does not block `benchmark/scripts/runner/` or `benchmark/infra/guard/`).
- `workers/app-router/src/index.mjs` and `routes.mjs` (Zone B hostname split, CSP fixes, `service-worker-allowed` stripping, `/deploy*` 301s).
- `tests/deploy-snapshot.test.mjs`, `tests/linecheck/packs.test.mjs`, `tests/{releases,roadmap,checklist,metrics,site}.test.mjs` (add archival URL allowlist for historical ADR links so `docs/` and `brain/` references remain immutable without breaking checks).
- Full proving command suite before merge:
  `pr_preflight.py --fix`, `scripts/kb/build.py`, `scripts/kb/validate.py`, `scripts/site/build-docs.mjs`, `scripts/ops/check_hygiene.py`, `python3 -m unittest discover -s scripts/kb`, `python3 -m unittest discover -s scripts/ops`, `node --test "tests/*.test.mjs"`, and `node --test workers/app-router/test/router.test.mjs`.

---

## 5. Phased Execution Runbook & Rollback

### Phase 0 — Backup, Inventory & Freeze (Read-Only)
1. Tag pre-consolidation snapshots on the 5 active source repos.
2. Create encrypted off-GitHub `git clone --mirror` bundles (including Git LFS objects) for all 22 retiring/moving repos plus `avd-liquidware`, verify each with `git bundle verify`, and record a post-soak cleanup date.
3. Export non-git metadata: open and closed issues, PRs and review threads, release binary assets (with SHA-256 checksums), GitHub Environments, secrets names, OIDC federated-credential subjects, GHCR/GitHub Packages, Pages custom domains, webhooks, and pinned `blob/<40-sha>` URLs cited across `avd-ops`.
4. Confirm zero external forks, zero in-flight `DetachedAci` runs, zero open `batchClaim`/`hold-*.json` records, and zero armed `aa-avdbm-runs`/`aa-avdbm-guard` schedules referencing `avd-benchmark`.
5. Audit all owner-held personal forks for unmerged ahead commits before any fork detachment or deletion.
- *Rollback:* N/A (read-only).

### Phase 1 — `avd-ops/avd-archive`
1. Create `avd-ops/avd-archive` with Actions, Pages, and Dependabot **disabled** before pushing.
2. Import the 16 already-archived repos via `git-filter-repo --to-subdirectory-filter <repo-name>/` (default branch only; exclude `gh-pages`), renaming `.github/workflows/` to `_workflows/` and rewriting tags to `<repo>/<tag>`.
3. Add `ARCHIVE-INDEX.md` (escaped/fenced untrusted text) and `metadata/<repo-name>.json` (original-to-rewritten SHA map, tags, assets, issues/PRs, license path).
4. Run mandatory local pre-push gate: `gitleaks` over full rewritten commit history + `validate.py`/banned-string scan (GUIDs, emails, private IPs, banned repo names) + `check_hygiene.py --check-agent-safety` + verify zero `.github/workflows/*.y*ml` files.
5. Push, spot-check commit histories/trees, immediately set `archived=true`, and disable GitHub Pages on `avd-learn`, `avd-linecheck`, and `avd-migrate`.
- *Rollback:* Delete `avd-archive`; originals remain untouched.

### Phase 2 — `avd-ops/avd-inspect` & `avd-ops/avd-toolkit`
1. Disable CI/release workflows on the 5 source repos *before* enabling required checks on the new repos (prevents dual publishing and double Windows minute burn).
2. Create `avd-ops/avd-inspect` from `avd-current-state` history; add allowlist `ReadOnlyGuard.Tests.ps1`, allowlist zip packager, embedded `profiles.readonly` check, isolated `--no-cache` SLSA release workflow, and vendored/digest-pinned `standards/` schema subset.
3. Create `avd-ops/avd-toolkit` (`main` default branch) importing `avd-assess` -> `standards/`, `avd-landing-zone` -> `deploy/` (`master` -> `main`, cut ADR 0078 protected rollback tag before `HEAD` removal of legacy `bicep/` and `site/portal/`), `avd-benchmark` -> `benchmark/`, and `avd-swarm` -> `workbench/` (drop duplicate `buddy/app/` mirrors); wire `portals/`, `ci-gate.yml`, V2 tag workflows, monthly grouped Dependabot (+ Docker), disabled CodeQL Default Setup + path-scoped advanced CodeQL, `CODEOWNERS`, rulesets, and `go batch` Environment protection.
4. Run full-history `gitleaks` + banned-string scan locally before pushing either repo.
5. Migrate the 6 open issues (citing exported original URLs in each new issue body) and verify all unit/AST/build/attestation checks pass.
- *Rollback:* Archive/delete `avd-inspect` or `avd-toolkit`; originals remain untouched.

### Phase 3 — `avd-ops` Cutover PR & Worker Switch
1. Apply the Section 4 consumer cutover inventory in a single `avd-ops` PR (updating `workers/app-router/` under its protected environment).
2. After owner merge, verify `avd-ops.dev`, `avd-ops.app` (`/interrogate/`, `/benchmark/`, `/workbench/deploy/`, `/linecheck/`), and `workbench.avd-ops.app`, and confirm direct `*.github.io` portal boot refusal.
- *Rollback:* Revert cutover PR.

### Phase 4 — Private Caller SHA Cutover (`$0` Offline vs. Approval-Gated Live Canary)
1. **Offline (`$0`):** Repoint private companion callers to 40-char SHAs in `avd-ops/avd-toolkit` (with `--depth 1 --filter=blob:none --sparse`) and `avd-ops/avd-inspect`; run offline contract/unit checks.
2. **Live canary (requires explicit `go batch <id> $<total>`):** Because changing `source@sha` invalidates prior `P6` attended canary records, price fresh `P6` canaries, `G1/G2/G4/G5/G7` re-qualification if runner/guard paths moved, same-UTC-day `0.05 GB/day` Log Analytics cap impact, and `BasicRegionalAutomationAccounts = 2` coexistence (`automationLocation` override, quota request, or separate subscription) before running. Tear down duplicate soak resources on completion.
- *Rollback:* Revert caller SHA pin to prior repo.

### Phase 5 — Archive Stubs, Monthly Soak & Conditional Deletion of 16 Older Archives
1. Archive the 5 superseded active repos as 1-page read-only stubs pointing to `avd-inspect` / `avd-toolkit` after disabling their Pages and removing obsolete Azure OIDC federated credentials, secrets, environments, packages, and webhooks.
2. Soak across **at least one monthly cycle** (ADR 0029 Patch Tuesday + 7d release train, monthly Dependabot, and `sbom.py --strict-actions`) with zero broken links, routes, or scheduled workflows.
3. For the **16 already-archived individual repos** only: confirm OIDC/secrets/packages/Pages/webhooks are empty, verify fresh `forks_count == 0` on deletion day, confirm offline mirrors + `avd-archive` exports are complete (noting mirror bundles do not restore closed GitHub threads, Actions logs, repo-ID-bound Sigstore attestations, rulesets, or `#N` PR refs — require explicit owner `-DiscardLastCopy` confirmation), and let the owner execute deletion.
- *Rollback:* Restore git history from Phase 0 offline mirror bundles (non-git GitHub metadata remains in `avd-archive/metadata/`).

---

## 6. Review Ledger (1+1 Read-Only Gate — `2026-12-30`)

Summary of decisions folded in from the internal 3-lens red-team (`0 CRITICAL, 12 HIGH, 5 MEDIUM, 5 LOW`) and cold external review (`3 CRITICAL, 7 HIGH, 5 MEDIUM, 4 LOW`):

- **Accepted:** Standalone `avd-inspect` (`C1`/internal `H1`); Zone B `workbench.avd-ops.app` split, `*.github.io` boot refusal, `service-worker-allowed` stripping, `INTERROGATE_CSP` export, strict `/benchmark/` CSP, `/deploy*` reconciliation (`C2`/internal `H2`); 5 archived stubs + non-git exports + OIDC/secret removal pre-delete (`C3`/internal `H8`); V2 component tags + single-job `--no-cache` attestation + `$0/mo` unsigned wording (`H1`/internal `H5`, `M3`); keep release/OIDC workflows out of `avd-ops` (`H2`/internal `H4`); allowlist `ReadOnlyGuard.Tests.ps1` + embedded zip disclaimer (`H4`); Environment + reviewer + `job_workflow_ref` OIDC + `go batch` (`H5`/internal `H7`); single hashed lockfile per ecosystem + monthly grouped Dependabot + Docker (`H6`/internal `L2`); disable source CI pre-cutover (`H7`); fail-closed `ci-gate.yml` + `>=300` files (`M1`/internal `M2`); `avd-archive` pre-push disable + full-history `gitleaks` + untrusted text escaping + disable Pages on 3 archives (`M2`/internal `H3`, `M1`); exact 12-lockfile inventory (`H9`); complete `avd-ops` consumer list & `site/linecheck/` (`H10`); ADR 0078 rollback tag & Rule B remapping (`H11`); formal ADR 0056 `§4` waiver (`H12`); `DetachedAci`/`batchClaim`/`BasicRegionalAutomationAccounts` gates (`H6`, `H7`); sparse checkout for private callers (`M4`); SWA Free limits (`M5`).
- **Fact-checked & refuted:** External review `H3` asserted `migration-factory/` can mutate tenants; verified via `migration-factory/README.md` that it is offline Layer A/B only (*"never changes Azure directly"*). Optional future move to `avd-toolkit/migration/` is noted without treating it as a security blocker.
