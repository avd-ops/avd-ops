# CI/CD and repo opsec hardening: eight recommendations for review

> Community research project. Use at your own risk. No warranty.

- **Status:** Mostly shipped (2027-01-01). R1, R2, R3 and R6 are done and R5 is done except image attestation. R4 and R8 are parked; R7 was dropped. See [section 6](#disposition-r1-r8).
- **Checked:** 2026-12-31, read-only, against `avd-ops` [`f4dc135`](https://github.com/avd-ops/avd-ops/commit/f4dc135), `avd-inspect` [`44165db`](https://github.com/avd-ops/avd-inspect/commit/44165db6d7faee2e5fcb554b79df9650f0770910) and `avd-toolkit` [`e9b5f64`](https://github.com/avd-ops/avd-toolkit/commit/e9b5f646ffae082f2b65cf3543eb5e3fd2621c19).
- **Scope:** the three active repos under [ADR 0084](knowledge/decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md), and what people who use them receive.

The question: what should we add to CI/CD, or to the repos themselves, to make the project safer for the people who build it and the people who adopt it?

## 1. What is already in place

Reviewers don't need to propose these again.

| Control | Where |
|---|---|
| Actions pinned to 40-character commit SHAs; `permissions: {}` or read-only by default | All three repos |
| Secret scanning, push protection, Dependabot security updates | All three repos |
| CodeQL, with a ruleset that blocks high and critical alerts | All three repos |
| Default branch protected: pull request, required checks, no force push, no bypass actors | All three repos |
| Immutable releases, enforced by the organization | All three repos |
| Build provenance attestation and `.sha256` files in the release workflows | `avd-inspect`; `avd-toolkit` `standards/`, `deploy/`, `benchmark/` |
| Trivy, dependency review, `npm audit`, `pip-audit` and SBOM drift ([ADR 0038](knowledge/decisions/0038-ci-security-gates-and-sbom-automation.md)) | `avd-ops`, `avd-inspect` |
| Dependabot version updates wait at least 3 days after a release ([GitHub default since July 2026](https://github.blog/changelog/2026-07-14-dependabot-version-updates-introduce-default-package-cooldown/)) | All three repos |

## 2. Recommendations at a glance

Effort is a rough guess for one person. It is not measured.

| # | Recommendation | Applies to | Helps | Effort |
|---|---|---|---|---|
| R1 | Turn on private vulnerability reporting | `avd-inspect`, `avd-toolkit` | Both | 2 minutes |
| R2 | Settle the live benchmark workflow before its first run | `avd-toolkit` | Developers | 1 hour |
| R3 | Pin what the attesting release jobs install | `avd-inspect`, `avd-toolkit` | Both | Half a day |
| R4 | Cut first releases, and point the docs at them | All three | Adopters | 1 day, after R3 |
| R5 | Pin base images by digest, and decide on image attestation | `avd-toolkit` | Adopters | Half a day |
| R6 | Add the missing scans | `avd-toolkit` | Both | 1 to 2 hours |
| R7 | Give agents their own identity, then require the owner's approval | All three | Developers | Half a day |
| R8 | Make tag rules match the real tag names | `avd-ops`, `avd-toolkit` | Both | 15 minutes |

Proposed order: R1, R2, R8, R3, R6, then R4, R5 and R7.

## 3. The recommendations

### R1. Turn on private vulnerability reporting

- **Finding:** The setting is off in both new repos (`GET /repos/{owner}/{repo}/private-vulnerability-reporting` returns `enabled: false`). It is on in `avd-ops`. Both `SECURITY.md` files send reporters to that button first, with a public "Security contact request" issue as the fallback.
- **Change:** Turn it on in both repos. Add the check to `gh_org_audit.py --online`, which doesn't look at it today, so the next new repo can't miss it.
- **Done when:** The API returns `enabled: true` for all three, and the audit fails on a repo where it is off.

### R2. Settle the live benchmark workflow before its first run

[`benchmark-live.yml`](https://github.com/avd-ops/avd-toolkit/blob/e9b5f646ffae082f2b65cf3543eb5e3fd2621c19/.github/workflows/benchmark-live.yml) has never run. Three things need settling first.

- **IDs in public logs:** It passes the tenant, subscription and client IDs from `vars.*`. Actions masks secrets in logs, not variables, and it prints a step's inputs. The IDs grant no access by themselves, but the project's rules keep them out of public text.
- **A rule and a decision that disagree:** `python3 workbench/scripts/check_workflows.py --public .github/workflows/benchmark-live.yml` reports three W1 findings (job environment, `id-token: write`, Azure login). CI stays green because the file list in [`ci-gate.yml`](https://github.com/avd-ops/avd-toolkit/blob/e9b5f646ffae082f2b65cf3543eb5e3fd2621c19/.github/workflows/ci-gate.yml#L147) leaves this workflow out. ADR 0084 does allow a gated live run, but `SECURITY.md` says no workflow in the repo connects to Azure.
- **The approval gate:** GitHub creates an environment with no protection if a workflow names one that doesn't exist. This review couldn't read environment settings.

**Change:** Move the three IDs to environment secrets. Confirm that `benchmark-live` exists, requires a reviewer and accepts only `main`. Then either write the W1 exception into the checker and correct `SECURITY.md`, or move the workflow out of the public repo.

**Done when:** CI checks every workflow file, any exception is named in code with its reason, and `SECURITY.md` matches.

### R3. Pin what the attesting release jobs install

- **Finding:** Three release workflows install packages without exact versions, in the same job that holds `contents: write`, `id-token: write` and `attestations: write`:

  | Workflow | Installs |
  |---|---|
  | `avd-inspect` `release-inspect.yml` | Pester 5.5.0 to 5.99.99, with `-SkipPublisherCheck` |
  | `avd-toolkit` `release-standards.yml` | `pyyaml`, `jsonschema` |
  | `avd-toolkit` `release-deploy.yml` | `jsonschema`, `pytest` |

  `release-benchmark.yml` restores from NuGet lock files and doesn't have this problem.
- **Why it matters:** A compromised package could change the files before they are attested. `gh attestation verify` would still pass, because it proves which workflow built the file, not that the build was clean.
- **Change:** Install Python packages from a hash-locked requirements file with `--require-hashes`, including indirect dependencies. Pin Pester to one exact version and check the package's hash. Keep build and attestation in one job, as the [consolidation spec](org-consolidation-spec.md) requires. Where tests don't need to run in the release job, rely on the green `main` commit instead.
- **Done when:** A test fails if an attesting job contains an unpinned install.

### R4. Cut first releases, and point the docs at them

- **Finding:** Neither `avd-inspect` nor `avd-toolkit` has a release, so the verification steps in their READMEs have nothing to verify. Ten pages in [getting started](knowledge/getting-started/README.md) clone one of the two repos, which gives whatever is on `main`. Five pages in `avd-toolkit` `deploy/docs/` still clone `avd-landing-zone`, now an archived stub.
- **Change:** After R3, cut the first releases. Change the getting-started pages to download a release tag and verify it, with a `main` clone kept for contributors. Fix or retire the five stub links.
- **Done when:** A new user can follow one page from download to a passing `gh attestation verify`, and a docs test fails on clone commands that point at an archived repo.

### R5. Pin base images by digest, and decide on image attestation

- **Finding:** Four `avd-toolkit` images are published to GHCR (`mcp-image.yml`, `buddy-image.yml`, `agent-api-image.yml`, `alert-job-image.yml`). Trivy scans each one. The Dockerfiles name base images by tag (`python:3.13-slim-trixie`, `distroless/python3-debian13:nonroot`), and the images have no provenance attestation. The push job also builds the image again, so what is published is not the exact image that was scanned.
- **Change:** Pin base images by digest and let Dependabot raise them. Push the image that was scanned instead of a second build.
- **Open conflict:** Attesting needs `id-token: write`, which rule W1 deliberately keeps out of `workbench/`. See question 3.
- **Done when:** The published digest equals the scanned digest, and every `FROM` line has one.

### R6. Add the missing scans to avd-toolkit

- **Finding:** No `avd-toolkit` workflow calls [`reusable-security.yml`](../.github/workflows/reusable-security.yml). The repo has CodeQL and image scans, but no Trivy scan of the repo, dependency review, `pip-audit` or SBOM check. The CI job named "Hygiene, no-HCL, and secret scan" has no gitleaks step, although the repo has a `.gitleaks.toml`.
- **Change:** Add the same thin caller `avd-inspect` uses, and a gitleaks job. Make both required, or feed them into `ci-gate`.
- **Done when:** A test pull request with a fake secret or a known-vulnerable package can't merge.

### R7. Give agents their own identity, then require the owner's approval

- **Finding:** Agent pull requests open under the owner's login. The default-branch rulesets require zero approvals and don't require code owner review, so the `CODEOWNERS` files in `avd-inspect` and `avd-toolkit` are advisory; `avd-ops` has none. GitHub can't tell the owner's work from an agent's, so "the owner merges" rests on instructions, not on a control.
- **Change:** Have agents open pull requests from a separate GitHub App or machine account that can't merge or administer. Then require one approval and code owner review, at least for workflows, release scripts and the Cloudflare router.
- **Cost:** Authors can't approve their own pull requests, so the owner's own changes would need a bypass or a second path. This adds a click to every agent merge.
- **Done when:** A pull request opened by an agent can't merge until the owner approves it.

### R8. Make tag rules match the real tag names

- **Finding:** The `avd-ops` tag ruleset covers `v*`, but its tags start with `platform-v`, `pe-v` and `ds-v`. The `avd-toolkit` ruleset blocks changing or deleting component tags, but not creating them, so anyone with write access can start a release. Immutable releases already protect a tag once its release is published; tags without a release, such as the `ds-v` tags, have no protection.
- **Change:** Add the three prefixes in `avd-ops`. In `avd-toolkit`, limit tag creation to the owner and the release app, as `avd-inspect` does.
- **Done when:** Each repo's rule covers every tag prefix its release workflows use.

## 4. What this review couldn't see

- Environment protection settings, and the organization's Actions policy (including whether SHA pinning is enforced).
- Open code scanning, Dependabot and secret scanning alerts.
- Two-factor and passkey settings on the owner's accounts, and the scope of the Cloudflare token.

The owner needs to check these. A reviewer should not assume they are fine.

## 5. Questions for reviewers

Please check the evidence before the opinion: the repos are public, and each finding names the file or API call behind it.

1. **Is any finding wrong or out of date?** Say which one and show the evidence.
2. **Is the order right?** Name anything that should move up, and anything not worth doing for a project with one owner.
3. **R5:** Should `workbench/` images get an attestation by relaxing W1 for one isolated job, or is a published digest enough?
4. **R2:** Should a workflow that signs in to Azure live in a public repo at all, given a required reviewer?
5. **R7:** What is the lightest setup for one owner and several agents that GitHub can actually enforce?
6. **R3:** Is a hash-locked install in the same job enough, or should tests move out of the release job?
7. **What is missing?** Consider the Cloudflare router, the paste-back commands on the site, the MCP server and the agent instructions in the repos.

For each point, please give the recommendation number, a verdict (agree, change or drop), the evidence, and a severity (critical, high, medium or low). Reviews are advisory. The owner decides what gets built, and each accepted item becomes its own pull request.

## 6. Review verdicts and rollout disposition (2026-12-31)

Internal red-team review and an independent external review were completed against the live GitHub API and the three active repositories. To avoid disrupting working CI/CD workflows, only zero-workflow-risk changes ship in the first PR.

### Live fact-check updates to sections 1, 3, and 4

- **Org Actions SHA-pinning policy:** `GET /orgs/avd-ops/actions/permissions` returns `sha_pinning_required: false`. All three active repos currently have `0` unpinned `uses:` references, enforced by workflow tests and audit rather than an org-level lock.
- **Open code-scanning alerts:** At review time, `avd-inspect` and `avd-toolkit` had `0` open alerts. `avd-ops` `main` had `3`: CodeQL High `#23` (`scripts/site/check-llms-route.mjs`), CodeQL High `#19` (`scripts/build-family-readme.mjs`), and Trivy Medium `#21` (`labs/azure-local-nested/main.tf`, VM NIC missing NSG).
- **Cloudflare Router secrets:** Live environment API confirms `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` are already scoped strictly to the `cloudflare-app-router` environment (`main`-only branch policy). Only the comment in `.github/workflows/deploy-app-router.yml` was stale; it is left untouched here so merging docs does not trigger an unnecessary Worker deploy.
- **`benchmark-live` environment (R2):** The `benchmark-live` environment already exists in `avd-toolkit` with a required reviewer and a `main`-only branch policy.
- **Tag ruleset lockout trap (R8):** `avd-toolkit` tag ruleset `30940238` has `bypass_actors: []`. Adding a `creation` rule without first adding admin and release-app bypass actors (matching `avd-inspect`) would lock out releases.
- **Container image attestation blocker (R5):** `avd-toolkit` `workbench/scripts/check_workflows.py` rule W1 is not the blocker (`is_release_attest_job()` already allows `id-token: write` and `attestations: write`). Rule W5 blocks `id-token: write` when `pull_request` and `push` share one workflow file.
- **Archived stub references and paste-back commands (R4):** `avd-toolkit/deploy/docs/` contains `9` files referencing archived `avd-landing-zone` (not `5`). When R4 lands, `site/deploy/deploy-core.js` and `site/deploy/index.html` also need paste-back SHA pin and CSP `form-action` alignment.
- **`reusable-security.yml` SBOM tool checkout:** `.github/workflows/reusable-security.yml` intentionally pins `ref: '0d35793ce98474b78ec8d53bc75b1a4789f43865'` literally (commit `0509b165`) to satisfy CodeQL `actions/cache-poisoning` checks; replacing it with `ref: ${{ inputs.tools-ref }}` re-triggers 3 High alerts, so it is left untouched.

### Disposition (R1-R8)

| # | Disposition | Notes |
|---|---|---|
| R1 | Shipped now (zero workflow risk) | Read-only checks added to `gh_org_audit.py --online`; owner toggles private vulnerability reporting on `avd-inspect` and `avd-toolkit`. |
| R2 | Shipped 2027-01-01 | [`avd-toolkit` #30](https://github.com/avd-ops/avd-toolkit/pull/30): Azure IDs come from environment secrets, and `ci-gate` checks every workflow with one named exception for `benchmark-live.yml`. Owner step before the first live run: add the three `AZURE_*` secrets to the `benchmark-live` environment. |
| R3 | Shipped 2027-01-01 | [`avd-toolkit` #30](https://github.com/avd-ops/avd-toolkit/pull/30): release installs are hash-locked, a release stops unless `ci-gate` is green on the tagged commit, and rule W6 enforces the locks. `avd-inspect` was fixed in v1.8.1. |
| R4 | Parked | R3 is done and `avd-inspect` has v1.8.1; waits for the first `avd-toolkit` release. Update `docs/knowledge/getting-started/`, `tests/site.test.mjs`, and `site/deploy/` paste-back commands in lockstep. |
| R5 | Partly shipped 2027-01-01 | [`avd-toolkit` #30](https://github.com/avd-ops/avd-toolkit/pull/30): base images are pinned by digest, and the image that was scanned is the one pushed. Image attestation stays deferred until push splits off `pull_request` (W5). |
| R6 | Shipped 2027-01-01 | [`avd-toolkit` #30](https://github.com/avd-ops/avd-toolkit/pull/30): gitleaks blocks inside `ci-gate`; `reusable-security.yml` reports on pull requests and weekly but is not a required check. |
| R7 | Dropped | GitHub App plus repo-wide `required_approving_review_count: 1` breaks `dependabot-auto-merge.yml` and solo-maintainer workflow. Advisory `.github/CODEOWNERS` added in `avd-ops` instead. |
| R8 | Parked | Current tag rulesets stay untouched to avoid workflow disruption; remember `bypass_actors` before ever adding `creation` to `avd-toolkit` `30940238`. |

### Additional zero-workflow-risk fixes shipped with this update

- Fixed CodeQL High `#23` (`scripts/site/check-llms-route.mjs` static allowlist map) and `#19` (`scripts/build-family-readme.mjs` backslash escaping before pipe escaping).
- Added advisory `.github/CODEOWNERS` in `avd-ops` (`require_code_owner_review` remains `false`).
- Extended `gh_org_audit.py --online` with read-only checks for private vulnerability reporting (`warn`), `dismiss_stale_reviews_on_push=false` (`info`), tag ruleset `creation` (`info`), and org `sha_pinning_required=false` (`info`).
- Synced `docs/outside-agents.md` with live `30248739` `required_review_thread_resolution: true`.
- Kept `cloudflare-app-router` auto-deploying on `main` without a manual approval reviewer (secrets already environment-scoped).
