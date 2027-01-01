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
| `Invoke-AvdControlPlanes.ps1` | Works only if the plane folders are already there | It runs `git clone` for a missing folder |
| Benchmark detached runner | Blocked on `commercial` and `usgov` | The host must be `github.com`. Mirrors are allowed only on the air-gapped profiles |
| Release verification with `gh attestation verify` | Connected side only, as documented | The documented commands look the attestation up online |
| Workbench approval template | Needs GitHub Actions | [Decision 0032](knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md) already requires a path without Actions |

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

- **Change:** Add a walkthrough under `docs/knowledge/getting-started/`: make a git bundle of FederalAVD at the pinned commit, record its SHA-256, transfer it, clone it, set `origin`, and run deploy. Do the same for Mission Landing Zone. Cover `Save-Module` for the Az modules, and verifying release attestations before transfer.
- **Done when:** Someone follows the page on a machine that can't reach GitHub and gets through an `-EstimateOnly` run and the checkout check.

### Phase 2. One home for the deploy scripts

`avd-toolkit` is the source for the deploy scripts. `avd-ops` is docs and the website.

- **Compared on 2027-01-01:** Five operator files are in both repos: two are identical and three differ (`FederalAvdDeploy.psm1`, `MissionLzDeploy.psm1`, `ConvertFrom-AvdIntakeToDeployConfig.ps1`). By line count nearly all of the difference is extra code in `avd-toolkit`. The few lines found only here need a check before anything is removed.
- **Not duplicates:** The other nine files in `scripts/deploy/` here include the website data builders, the price refresh and the upstream drift watchers. `avd-toolkit` `deploy/` has its own copy of `probe-contract.json` but not of the other eight. The Azure Double test also exists only here.
- **Change:** First move the Azure Double test, and anything else worth keeping, to `avd-toolkit`. Then point the docs, the `/deploy/` page, CI and the scripts that call these files at `avd-toolkit`. Then remove the five operator files and their tests from `avd-ops`. What only builds the website stays.
- **Until then:** No feature changes to the copies here. Fixes go to `avd-toolkit`.
- **Done when:** The five operator files exist only in `avd-toolkit`, the site still builds, CI passes in both repos, and no page tells anyone to run a deploy script from `avd-ops`.

### Phase 3. Offline switch and approved mirrors

- **Change:** Expose `-OfflineOnly` on `Invoke-FederalAvdDeploy.ps1` and `Invoke-MissionLzDeploy.ps1`, and pass it through the normal and resume paths. Add one parameter, `-ApprovedMirrorUrl`, that accepts an exact HTTPS URL and is empty by default. Apply the same offline rule to `Invoke-AvdControlPlanes.ps1`: fail with the missing folder's name and commit, don't clone.
- **Mirror rules:** Exact match on the full URL, no wildcards. Reject anything that isn't HTTPS or that carries a user name, password or token.
- **Tests:** Approved mirror at the pinned commit passes. Unapproved mirror fails. Approved mirror at the wrong commit fails. A changed file at the right commit fails. No parameter behaves exactly as today. `-OfflineOnly` makes no network call.
- **Done when:** Those tests pass for both FederalAVD and Mission Landing Zone.

### Phase 4. Offline bundle builder

- **Change:** A script that runs on the connected side and writes one folder: the `avd-inspect` and `avd-toolkit` releases, git bundles of FederalAVD and Mission Landing Zone at the pinned commits, the Az modules at pinned versions, and a manifest with each file's source, version, size and SHA-256. A matching script checks the manifest after transfer.
- **Start from:** `benchmark/packaging/federalavd/New-AvdBenchmarkOfflineBundle.ps1`, which already builds a hashed bundle for the benchmark guest.
- **Why a builder and not a download:** The FederalAVD repo carries vendor files with their own terms. Building the bundle locally means we never redistribute them.
- **Size:** The FederalAVD git bundle alone was 126 MB with full history.
- **Done when:** A bundle built on one machine passes verification and the phase 1 walkthrough on another with GitHub blocked, and a changed byte makes verification fail.

### Phase 5. Runner without GitHub

- **Change:** Let `commercial` and `usgov` use the approved mirror path the air-gapped profiles already have in `benchmark/scripts/runner/entrypoint.sh`. The commit pin and the signed-off batch hash stay required.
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
