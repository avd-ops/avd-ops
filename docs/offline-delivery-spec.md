# Offline delivery: use avd-ops without GitHub access

> Community research project. Use at your own risk. No warranty.

- **Status:** Direction set by the owner (2027-01-01), open for outside review. Nothing here is built.
- **Checked:** 2027-01-01, against `avd-inspect` [`09ac30a`](https://github.com/avd-ops/avd-inspect/commit/09ac30ae6c385a4bae89e985e2fa1d0528fbee4c), `avd-toolkit` [`fb8e558`](https://github.com/avd-ops/avd-toolkit/commit/fb8e5583ebd8b271a4efe1adeef437dcf9ccc2a8) and `Azure/FederalAVD` [`a4e32ef`](https://github.com/Azure/FederalAVD/commit/a4e32ef43069f145842da462806e9f8548745846).
- **Scope:** `avd-inspect` and `avd-toolkit` `deploy/` first, then the benchmark runner. All offline work; no Azure spend.

The question: does avd-ops need GitHub, and if so, how does someone who uses FederalAVD on a network that blocks GitHub still use it?

## 1. The short answer

avd-ops needs GitHub to deliver files, not to inspect or deploy. A manual path works today but isn't documented, and the friendlier paths are blocked by checks in our own code.

This plan makes "works without GitHub" a documented, tested promise on Azure Commercial, and on Azure Government as a preview. It does **not** claim Azure Government Secret or Top Secret support (section 6).

## 2. What needs GitHub today

| Piece | Without GitHub | Why |
|---|---|---|
| `avd-inspect` collector, validator and facts | Works once copied in | Standards are vendored. A missing Az module stops the run and prints `Save-Module` steps; nothing installs unless `-AutoInstallModules` is passed |
| `avd-inspect` reports and diagrams | Works | They read local files only |
| `deploy/` with a FederalAVD checkout at the pinned commit | Works, if `origin` is the GitHub URL | `Test-FederalAvdCheckout` only fetches when the commit differs |
| `deploy/` with a checkout cloned from a mirror | Blocked | `origin` must match `github.com/Azure/FederalAVD`. Mission Landing Zone has the same rule |
| `deploy/` with a ZIP of FederalAVD | Blocked | It needs a real `.git` directory |
| `Invoke-AvdControlPlanes.ps1` | Works inside `avd-toolkit` if plane folders exist | `deploy/contracts/control-planes.json` resolves `localPath` (`planes/*`) first; only a missing folder falls back to `git clone` (whose fallback URLs still point to archived repos) |
| Benchmark detached runner | Blocked on `commercial` and `usgov` | Both `benchmark/scripts/runner/Start-AvdDetachedRun.ps1` and `entrypoint.sh` restrict `commercial` and `usgov` to `github.com`. Mirrors are allowed only on air-gapped profiles, and `entrypoint.sh`'s `ORIGIN_REGEX` allows only two path segments (`host/owner/repo`), rejecting nested subgroups (GitLab) and Azure DevOps `/_git/` paths |
| Browser portals and offline deploy ZIP | Emit GitHub URLs | `site/deploy/` (`deploy-core.js`, `index.html`, and the generated `site/deploy/federalavd-deploy-offline.zip`) emit `github.com` clone/fetch commands and `origin` checks. In `avd-inspect`, `site/portal/assess-core.js` pins `github.com/avd-ops/avd-inspect` and `lib/AvdPortalPublish.psm1` rejects non-`github.com` `-RepoUrl`. Updating portal-generated commands is a follow-up alongside phases 2 and 3 |
| Release verification with `gh attestation verify` | Works offline with pre-fetched files | [`docs/code-signing.md`](code-signing.md) (§5.3) already documents offline verification via `gh attestation download`, `gh attestation trusted-root > trusted_root.jsonl`, and `gh attestation verify ... --bundle <bundle> --custom-trusted-root trusted_root.jsonl` (`gh >= 2.50`) |
| Workbench approval template | Needs GitHub Actions | [Decision 0032](knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md) already requires a path without Actions |

Core `FederalAvdDeploy.psm1` and `MissionLzDeploy.psm1` deploy compiled `.json` ARM templates via `Az.Resources` with no `az` or `bicep` CLI requirement. Opt-in or ancillary external calls to note for transfer reviews: `-LivePricing` calls `prices.azure.com`, `avd-inspect/avd_ops_reader.ps1` calls `api.github.com` (GitHub Actions OIDC setup only), and optional FederalAVD add-ons (`avdAlerts`, `updateRouteTableWithM365Routes`) default to `raw.githubusercontent.com` when enabled.

### What was tested

`Test-FederalAvdCheckout` ran on Linux with PowerShell 7.4.6 and outbound HTTPS blocked, against the pinned commit `83fd7b2`. Nothing was deployed.

| Case | Result |
|---|---|
| Clone from GitHub, at the pinned commit | Pass |
| Git bundle clone, `origin` left as the bundle path | Fail: unexpected origin |
| Git bundle clone, `origin` set to the GitHub URL | **Pass**, with and without `-OfflineOnly` |
| `origin` set to a mirror URL | Fail: unexpected origin |
| Wrong commit, without `-OfflineOnly` | Fail: tries GitHub, then reports that the fetch failed |
| Wrong commit, with `-OfflineOnly` | Fail: clear "does not match pinned SHA" message, no network call |

Two things follow:

- **The `origin` check doesn't prove where the code came from.** Anyone can set that value. The pinned SHA and the file hash checks are what prove the content, and this plan doesn't loosen them.
- **`-OfflineOnly` exists but operators can't reach it.** The module function has it; `Invoke-FederalAvdDeploy.ps1` doesn't.

### The version gap

The pinned commit was 185 commits behind FederalAVD `main` on the day of this check. Someone who already brought in a newer FederalAVD release still needs our pinned commit as well, so the docs and the bundle have to name it.

## 3. Ground rules

- **Keep the SHA pin and file hash checks strict.** A mirror changes where files come from, never what is accepted.
- **Reuse FederalAVD's transfer process.** Its [air-gapped guide](https://github.com/Azure/FederalAVD/blob/a4e32ef43069f145842da462806e9f8548745846/docs/plan/air-gapped-clouds.md) already covers packaging on the connected side, hash checks, and staging. We add our files to that process and don't invent a second one.
- **Support any Git host.** Forgejo, Gitea and GitLab are examples, not requirements. This fits [decision 0032](knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md), and [decision 0080](knowledge/decisions/0080-adopter-azure-github-only-boundary.md) still holds because no extra account is ever required.
- **Defaults don't change.** People with GitHub access see no difference.

## 4. The plan

Each phase is its own PR and is useful without the next one. Code changes land in the repo that owns the code.

| Phase | Change | Repo | Needs |
|---|---|---|---|
| 1 | Document the git bundle path that works today | `avd-ops` | This plan approved |
| 2 | One home for the deploy scripts | `avd-toolkit`, then `avd-ops` | This plan approved |
| 3 | Offline switch and approved mirrors | `avd-toolkit` `deploy/` | Nothing else |
| 4 | Offline bundle builder | `avd-toolkit` | Phase 3 |
| 5 | Runner without GitHub | `avd-toolkit` `benchmark/` | Phase 3 |
| 6 | Test with GitHub blocked in CI | `avd-toolkit`, `avd-inspect` | Phases 3 and 4 |

Phase 1 ships by itself. Phase 3 is built only in `avd-toolkit`, so it doesn't have to wait for phase 2 to finish.

### Phase 1. Document what works today

- **Change:** Add a walkthrough under `docs/knowledge/getting-started/`: make a git bundle of FederalAVD at the pinned commit, record its SHA-256, transfer it, clone it, set `origin`, and run deploy. Do the same for Mission Landing Zone. Cover `Save-Module` for the Az modules, and offline release attestation verification per [`docs/code-signing.md`](code-signing.md) (§5.3).
- **Transfer-review caveats:**
  - Label setting `origin` to `https://github.com/Azure/FederalAVD.git` explicitly as a **temporary pre-phase-3 workaround**: it draws scrutiny in transfer reviews, and an accidental `git fetch` tries `github.com`.
  - Binary `.bundle` packfiles can be rejected by cross-domain, DLP, or AV transfer gates that cannot inspect opaque packfiles like plain file trees or ZIPs. Prefer shallow or single-commit bundles over full history (126 MB for FederalAVD) to keep review scope small.
  - Echo FederalAVD's `air-gapped-clouds.md` integrity-vs-provenance rule: a SHA-256 manifest transferred beside the files proves integrity only, not provenance. Record the manifest SHA-256 out-of-band (or transfer Sigstore attestation bundles plus `trusted_root.jsonl` per [`docs/code-signing.md`](code-signing.md) §5.3), and note enterprise `AllSigned` / Authenticode re-signing for release ZIPs and `Save-Module` outputs.
- **Done when:** Someone follows the page on a machine that can't reach GitHub and gets through an `-EstimateOnly` run and the checkout check.

### Phase 2. One home for the deploy scripts

`avd-toolkit` is the source for the deploy scripts. `avd-ops` is docs and the website. This supersedes [`docs/avd-landing-zone-reframe-spec.md`](avd-landing-zone-reframe-spec.md) §5.1, which mapped the same 5-vs-9 split before ADR 0084.

- **Compared on 2027-01-01:** Five operator files are in both repos: two are identical and three differ (`FederalAvdDeploy.psm1`, `MissionLzDeploy.psm1`, `ConvertFrom-AvdIntakeToDeployConfig.ps1`). The `avd-ops`-only lines (5, 2, and 3 lines respectively) are legacy `site/deploy` and `tests/deploy/fixtures/threat-register.json` path lookups already superseded by `avd-toolkit`'s dual-layout (`site/deploy` + `contracts/deploy`) loader, so nothing functional is lost.
- **Not duplicates:** The other nine files in `scripts/deploy/` here include the website data builders, the price refresh and the upstream drift watchers. `avd-toolkit` `deploy/` has its own copy of `probe-contract.json` but not of the other eight. The Azure Double test also exists only here.
- **Callers in `avd-ops` to update before deleting the five operator files:**
  - `tests/test_compiler_parity.py`
  - `.github/workflows/ci.yml` (retain or relocate the 4 `tests/deploy/fixtures/*.valid.json` fixtures used by `site/deploy/*.schema.json` validation when removing `tests/deploy/*.Tests.ps1`, plus `deploy-pester` and `Check-PsHelpParity.ps1`)
  - `.github/workflows/hygiene.yml` and `.github/workflows/azure-double-spike.yml`
  - `site/deploy/index.html`, `site/deploy/deploy-core.js`, and `tests/deploy-ui.test.mjs`
  - `scripts/site/build-agent-readiness.mjs` (`.well-known/agent-skills/avd-deploy-federalavd/SKILL.md` and `.well-known/ai-catalog.json`)
  - `.github/instructions/workflows-and-scripts.instructions.md`, `.claude/skills/avd-ops-pr-ship/SKILL.md`, `docs/knowledge/getting-started/ai-ready-toolkit.md`, `docs/knowledge/getting-started/lab-walkthrough.md`, `docs/knowledge/operations/README.md`, `docs/knowledge/landing-zone/avd-hybrid-arc.md`, and `docs/federalavd-cli-harness-spec.md`
- **Change:** First move the Azure Double test, and anything else worth keeping, to `avd-toolkit`. Then update the callers above to point at `avd-toolkit`. Then remove the five operator files and their tests from `avd-ops`. What only builds the website stays.
- **Until then:** No feature changes to the copies here. Fixes go to `avd-toolkit`.
- **Done when:** The five operator files exist only in `avd-toolkit`, the site still builds, CI passes in both repos, and no page tells anyone to run a deploy script from `avd-ops`.

### Phase 3. Offline switch and approved mirrors

- **Change:** Expose `-OfflineOnly` and `-ApprovedMirrorUrl` on `Invoke-FederalAvdDeploy.ps1` and `Invoke-MissionLzDeploy.ps1`, wired across every parameter set that reaches `Test-FederalAvdCheckout` or `Test-MissionLzCheckout` (`Interactive`, `Config`, `Resume`, `-PreflightOnly`, `-WhatIfOnly`). `-ApprovedMirrorUrl` accepts an exact HTTPS URL and is empty by default. Apply the same offline rule to `Invoke-AvdControlPlanes.ps1`: fail with the missing folder's name and commit, don't clone.
- **Mirror rules:** Exact match on the full URL, no wildcards. Support multi-segment HTTPS mirror paths (such as GitLab nested subgroups and Azure DevOps `/_git/` URLs). Reject anything that isn't HTTPS or that carries a user name, password or token.
- **Internal PKI:** `Test-FederalAvdCheckout` and `Test-MissionLzCheckout` enforce `http.sslVerify=true` under `GIT_CONFIG_GLOBAL=/dev/null` and `GIT_CONFIG_NOSYSTEM=1`. Mirrors behind an enterprise CA need explicit CA trust passthrough (such as `GIT_SSL_CAINFO` or Windows SChannel) rather than disabling TLS verification.
- **Tests:** Approved mirror at the pinned commit passes. Unapproved mirror fails. Approved mirror at the wrong commit fails. A changed file at the right commit fails. No parameter behaves exactly as today. `-OfflineOnly` makes no network call.
- **Done when:** Those tests pass for both FederalAVD and Mission Landing Zone.

### Phase 4. Offline bundle builder

- **Change:** A script that runs on the connected side and writes one folder: the `avd-inspect` and `avd-toolkit` releases, shallow or single-commit git bundles of FederalAVD and Mission Landing Zone at the pinned commits, the Az modules at pinned versions (read from a single JSON list instead of duplicating `avd-inspect` and `deploy/` bounds), optionally `federalavd-deploy-offline.zip` and offline Sigstore verification files (`--bundle` and `trusted_root.jsonl` per [`docs/code-signing.md`](code-signing.md) §5.3), and a manifest with each file's source, version, size and SHA-256. A matching script checks the manifest after transfer; operators verify the manifest SHA-256 out-of-band.
- **Start from:** `benchmark/packaging/federalavd/New-AvdBenchmarkOfflineBundle.ps1`, which already builds a hashed `manifest.sha256.json` bundle for the benchmark guest.
- **Why a builder and not a download:** The FederalAVD repo carries vendor files with their own terms. Building the bundle locally means we never redistribute them.
- **Size:** The FederalAVD git bundle alone was 126 MB with full history; shallow or single-commit bundles reduce that transfer footprint.
- **Done when:** A bundle built on one machine passes verification and the phase 1 walkthrough on another with GitHub blocked, and a changed byte makes verification fail.

### Phase 5. Runner without GitHub

- **Change:** Update both `benchmark/scripts/runner/Start-AvdDetachedRun.ps1` (remove the hardcoded `https://github.com/$sourceRepo.git` URL builder and non-`github.com` host rejections on `AVDBM_AVDOPS_REPO_URL` and `AVDBM_FEDERALAVD_REPO_URL`) and `benchmark/scripts/runner/entrypoint.sh` (let `commercial` and `usgov` use the approved mirror path the air-gapped profiles already have, relax `ORIGIN_REGEX` to support multi-segment mirror paths, and align `AVDBM_AVDOPS_REPO_URL` with phase 2 moving deploy scripts to `avd-toolkit`). The commit pin and the signed-off batch hash stay required.
- **Not included:** Baking the code into the container image. It removes the clone step completely, but adds an image to build and patch for every release. Revisit it if mirrors aren't enough.
- **Done when:** Offline tests cover an approved mirror, an unapproved one and a wrong commit. A live run is separate and needs its own estimate and the owner's go.

### Phase 6. Keep it working

- **Change:** A CI job that builds the bundle, blocks outbound network, then runs the verify step, the checkout check, `-EstimateOnly`, and the `avd-inspect` report scripts against the sample data.
- **Done when:** The job fails if someone adds a new GitHub call to one of those paths.

## 5. Decisions

The owner settled these on 2027-01-01. Reviewers can still challenge them.

| # | Question | Decision |
|---|---|---|
| D1 | Keep the `origin` check, or drop it because the SHA already proves the content? | Keep it and add approved mirrors. It catches honest mistakes early |
| D2 | Publish a ready-made bundle, or only the script that builds one? | Script only |
| D3 | Which copy of the deploy scripts is the source? | `avd-toolkit`. `avd-ops` is docs and the website, in line with [ADR 0084](knowledge/decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md) |
| D4 | Ship phase 1 by itself? | Yes |

Phase 3 records D1 as a decision record when it is built.

## 6. What this plan doesn't claim

- **No Secret or Top Secret support.** `avd-inspect` and `deploy/` accept only `commercial` and `usgov`. Supporting those clouds means new cloud profiles, the removal of hardcoded `management.azure.com` addresses, and live proof from someone with authorized access.
- **Not fully disconnected.** Azure sign-in, Azure Resource Manager and the AVD service must still be reachable. This plan removes GitHub, not Azure.
- **Not tested beyond section 2.** The test covered the checkout check only, not a full deployment, and not Windows.

## 7. How to review this

Useful feedback: a step that wouldn't pass a real transfer review, a GitHub dependency missing from section 2, something else in `avd-ops` that calls the deploy scripts, or a simpler way to do phases 2 to 4. Comment on the pull request or open an issue, and leave out any organization, network or tenant details.
