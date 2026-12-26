# Technical Specification: `avd-assess` RSI Signal Hardening (Phase 1B & 1C)

Status: ready for implementation (2026-12-26; revised after 3-lens internal `pro` + external `claude/sonnet` cross-family red-team reviews; scoped under [Decision 0039](knowledge/decisions/0039-avd-assess-self-maintenance-loop.md); prior art adapted from CC0-1.0 [`maximally0/open-source-vc`](https://github.com/maximally0/open-source-vc)).

> Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.

This specification extends the deterministic Phase 1 bounded self-maintenance loop for [`avd-assess`](knowledge/repos/avd-assess.md) ([`assess-self-maintenance-spec.md`](assess-self-maintenance-spec.md), [Decision 0039](knowledge/decisions/0039-avd-assess-self-maintenance-loop.md)) with signal-to-noise, upstream repository-health, and workflow-resilience patterns adapted from the public-domain (CC0-1.0) directory `maximally0/open-source-vc` (`scripts/update.py`, `scripts/verify.py`, `scripts/discover.py`, `scripts/shortlist.py`, `GAPS.md`, and `.github/workflows/weekly-update.yml`).

No third-party source code is copied verbatim; all mechanisms below are re-specified in Python stdlib to satisfy `avd-assess`'s existing privilege separation, SSRF policy, and contract-stability invariants.

---

## 1. Purpose, Scope, Cost Eligibility, and Non-Negotiable Invariants

### 1.1 Phased Scope

This spec splits borrowed patterns into **Phase 1B** (immediate, self-contained `avd-assess` PR scope inside Decision 0039) and **Phase 1C** (deferred / optional follow-ups):

| Phase | Item | Summary | Status |
|---|---|---|---|
| **Phase 1B.1** | Attested drift-state artifact, transition separation, and aligned watchdog | Emit a separate SLSA-attested `avd-assess-pin-drift-state/v1` artifact alongside unchanged `pin-status/v1`; verify prior baseline in a dedicated zero-write job (`fetch-baseline`); emit transitions/watchdog into a separate Job 3 file (`transitions.json`) so standing drift stays quiet and `driftedAgain`, repo `id` changes, and `> 14`-day gaps alert cleanly. | In scope |
| **Phase 1B.2** | GitHub repo-health, hijack/rename, archival, `disabled`, and license-drift checks | Add single-flight cached per-`(owner, repo)` API metadata checks in `scripts/check_pins.py` for numeric `id`, `archived`, non-allowlistable `disabled`, non-following `301`/`308` or `full_name` rename, `404`/`410`/`451`, compound SPDX license drift, and 18-month dormancy, plus a strict JSON allowlist (`scripts/pin-health-allowlist.json`). | In scope |
| **Phase 1B.3** | Policy-scoped `gh pr create` fallback, comment dedup, and branch lifecycle | Match only the repo-policy `403` error (fail closed on all other errors), sanitize stderr via `::stop-commands::`, cap issue body at `65,536` chars, deduplicate persistent alert comments, and clean up stale bot-only `maintain/expand-rollup` branches. | In scope |
| **Phase 1C.1** | Candidate discovery + mechanical spam-filter shortlist | Deterministic, zero-LLM, report-only discovery (`sort=stars` + `sort=updated`) with endpoint-class Search API pacing (`>= 6.0s` unauth / `>= 2.0s` auth) and mechanical filtering. Multi-vendor queries stay gated behind [Decision 0036](knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md) sign-off. | Deferred |
| **Phase 1C.2** | Re-runnable negative-search metadata in `gaps/*.md` | Strict single-line `\Z`-anchored HTML comments (`<!-- gap-search: ... -->`) parsed by `scripts/audit_hygiene.py` without changing `avd-assess-index/v1`. | Deferred |

### 1.2 What We Explicitly Do NOT Borrow

| Pattern in `maximally0/open-source-vc` | Why Excluded in `avd-assess` |
|---|---|
| Direct-to-`main` bot commits (`weekly-update.yml`) | Violates `avd-ops` PR-only / owner-merges rule and `avd-assess` branch rulesets. |
| Single-job workflow with write permissions | Regresses `avd-assess`'s privilege-separated job split (`analyze` with `permissions: {}`, `fetch-baseline` zero-write, `report-and-propose` network-free). |
| Floating action tags (`@v4`, `@v5`) | Violates [Decision 0046](knowledge/decisions/0046-centralized-script-and-report-guardrails.md) full 40-char commit SHA pinning. |
| Filesystem `mtime` freshness checks (`verify.py`) | Fragile across `git checkout`; content-based `scripts/build_index.py --check` is strictly stronger. |
| Unguarded `urllib.request` calls bypassing allowlists | Regresses `scripts/http_policy.py` SSRF, header, redirect, and byte/timeout protections. |
| Mutable issue-body JSON state | Unattested, user-editable, and vulnerable to silent alert suppression; replaced by attested `avd-assess-pin-drift-state/v1`. |

### 1.3 Cost & Runtime Eligibility

- **Public-repo `$0` qualification:** Zero incremental model, Azure API, or compute spend applies strictly to **`PUBLIC` visibility repositories** running on **standard GitHub-hosted `ubuntu-latest` runners** (consistent with [`sot-claim-verification-spec.md`](sot-claim-verification-spec.md) §1.2). Private forks consume shared Free-tier allowances (approx. 2,000 Linux min / 500 MB storage; paid overages apply if enabled) and must disable paid overages before enabling scheduled runs.
- **Measured runtime baseline:** `pins.yml` runs have measured `30m 26s` when Wayback `--archive` sweeps run unthrottled (now bounded by `--archive-limit 25 --archive-budget-seconds 90`). Phase 1B adds at most `42 × 0.5s` (`+21s` minimum burst pacing) in `analyze` plus bounded artifact fetch/verification in `fetch-baseline`. Every job MUST declare explicit `timeout-minutes` (`analyze: 20`, `attest-pin-status: 10`, `fetch-baseline: 5`, `report-and-propose: 10`).

### 1.4 Non-Negotiable Invariants

All invariants from [`assess-self-maintenance-spec.md`](assess-self-maintenance-spec.md) §1 and [`sot-claim-verification-spec.md`](sot-claim-verification-spec.md) §1.3 remain binding:

1. **Zero LLM calls, zero LLM secrets, stdlib-first Python:** Phase 1B runs 100% deterministically with zero LLM secrets in GitHub Actions. New Phase 1B runtime helpers — including `scripts/pin-health-allowlist.json` parsing — use **pure Python standard library** only (`pyyaml` and `jsonschema` remain limited to existing `check_pins.py` / CI validation steps).
2. **Strict four-job privilege separation in `.github/workflows/pins.yml` (Decision 0039 §2 variance documented):**
   - `analyze`: `permissions: {}`, `timeout-minutes: 20`, zero tokens/secrets, read-only upstream checks.
   - `attest-pin-status` (`if: github.ref == 'refs/heads/main'`): `permissions: { contents: read, id-token: write, attestations: write }`, `timeout-minutes: 10`, attests `pin-status` and `pin-drift-state` (`retention-days: 30`).
   - `fetch-baseline` (`if: github.ref == 'refs/heads/main'`): `permissions: { actions: read, attestations: read, contents: read }`, `timeout-minutes: 5`, zero write permissions, selects/extracts/verifies prior attested artifacts and outputs validated `prior-baseline.json` to the current run only.
   - `report-and-propose` (`if: github.ref == 'refs/heads/main'`): `permissions: { contents: write, issues: write, pull-requests: write }`, `timeout-minutes: 10`, zero `actions: read` and zero upstream Learn/GitHub/Wayback fetches.
   - *(Variance note vs. Decision 0039 §2: baseline artifact fetch and `gh attestation verify` are isolated in the dedicated zero-write `fetch-baseline` job so `report-and-propose` stays free of both upstream HTTP fetches and `actions: read`, preserving minimal blast radius.)*
3. **Preserve `scripts/http_policy.py` hardening:** Destination-class allowlists (`ALLOWLISTED_GH_REPOS`, currently **42** repos), HTTPS-only port 443, manual hop-by-hop redirect validation, DNS/IP non-global blocking, explicit timeout/byte caps, and `FORBIDDEN_HEADERS` (`authorization`, `cookie`, `proxy-authorization`, `x-api-key`, `x-auth-token` refused) remain unchanged.
4. **Zero breaking schema changes:** `avd-assess-pin-status/v1` (`contracts/schemas/pin-status.schema.json`, `additionalProperties: false`) and `avd-assess-index/v1` (`contracts/schemas/assess-index.schema.json`, `additionalProperties: false`) remain byte-compatible at `v1`.
5. **Strict bot write-set & release-declaration firewall:** Automated PRs touch only `references/*.yaml`, `dimensions.yaml`, `gaps/*.md`, and regenerated `index.json`/`map.json`; never edit `pin`, `read`, `archive`, `readAt`, `standing`, `version`, `scripts/`, `tests/`, `tools/`, `contracts/`, or `.github/`; never emit lines starting with `BREAKING:` or `NOT-BREAKING:` in bot PR bodies.
6. **Governance boundaries unchanged:** [Decision 0030](knowledge/decisions/0030-bounded-rsi-loop.md) and [Decision 0031](knowledge/decisions/0031-digital-twin-architecture.md) remain `deprecated`; Optimize automation stays deferred; Phase 1C.1 multi-vendor queries stay gated behind [Decision 0036](knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md) maintainer sign-off (noting [Decision 0053](knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) already lifted the core-track Decision 0034 Half A gate on 2026-12-21). Decision 0039 §3 prerequisites (`C1`/`C2` hardening) must remain verified before Phase 1B enables.

---

## 2. Verified Baseline (`avd-assess`, 2026-12-26)

Verified against `avd-assess` `main` (`v5.4.0`+ series):

| File / Surface | Verified Current Behavior | Gap Addressed by Phase 1B |
|---|---|---|
| `scripts/check_pins.py` (`github_one_detailed`) | Checks `default_branch(owner, repo)` then probes path existence via `HEAD` (`200` vs. `404`). | Ignores numeric `id`, `archived`, `disabled`, repo rename (`full_name` mismatch or `301`/`308`), `404`/`410`/`451`, `license.spdx_id` drift, and `pushed_at` dormancy. |
| `scripts/check_pins.py` (`default_branch`) | Calls `api.github.com/repos/{owner}/{repo}` uncached per reference inside `ThreadPoolExecutor(max_workers=2)`. | Duplicates API requests for multi-ref repos; lacks single-flight lock, negative caching, and circuit breaker. |
| `scripts/check_pins.py` (`main`) | Compares live state only against committed YAML pins; writes `items=`/`unchecked=` to `$GITHUB_OUTPUT`. | Standing unreviewed drift re-triggers `items > 0` and posts a "Report refreshed" comment every Monday even when nothing changed. |
| `scripts/http_policy.py` | `ALLOWLISTED_GH_REPOS` lists **42** repos; `GH_API_REPO_RE` matches `^/repos/([^/]+)/([^/]+)$`; `FORBIDDEN_HEADERS` blocks `authorization`; `safe_fetch` manually validates redirects. | On a renamed GitHub repo, `api.github.com/repos/{old}/{repo}` returns `301` pointing to `api.github.com/repositories/<id>`, which raises `PolicyError` instead of surfacing a rename signal. |
| `.github/workflows/pins.yml` | `analyze` (`permissions: {}`, `maintain-report` `retention-days: 7`); `attest-pin-status` (`if: github.ref == 'refs/heads/main'`, `pin-status` `retention-days: 30`); `report-and-propose` lacks `if: github.ref == 'refs/heads/main'`. | Missing attested drift-state artifact and zero-write `fetch-baseline` job; `report-and-propose` can run on non-`main` `workflow_dispatch`; `gh pr create` failure aborts job without posting rollup status. |
| `contracts/schemas/pin-status.schema.json` | `avd-assess-pin-status/v1`, `additionalProperties: false`, per-ref `{status: ok|drifted|unavailable, failureCategory?}`. | Intentionally kept strict and unchanged so `tools/ingest_pin_status.py` and `tools/verify_sot_claims.py` stay unaffected. |
| `contracts/schemas/assess-index.schema.json` | `avd-assess-index/v1`, `additionalProperties: false`; `license` is required on every reference. | No `archivedOk` field exists in `v1`; allowlist stored out-of-index in `scripts/pin-health-allowlist.json`. |
| `scripts/propose_expand.py` & `scripts/audit_hygiene.py` | `propose_expand.py` validates `avd-assess-pin-drift/v1`, enforces `<= 10` checklist stubs, write-set allowlist, `has_human_activity`, and `BREAKING:`/`NOT-BREAKING:` firewall. | `propose_expand.py` must ignore `githubRepoHealth` completely when building PR bodies; `avd-assess-pin-drift/v1` needs a strict JSON Schema; `audit_hygiene.py` does not yet parse `<!-- gap-search: ... -->` (Phase 1C.2). |

---

## 3. Phase 1B.1: Attested State Artifact, Zero-Write Baseline Job, Transitions, and Watchdog

### 3.1 Immutable `pin-status/v1` + New Attested `avd-assess-pin-drift-state/v1`

- **`avd-assess-pin-status/v1` stays completely unchanged.** No fields are added to `contracts/schemas/pin-status.schema.json` or `build_pin_status()` output.
- **Add `contracts/schemas/pin-drift-state.schema.json` (`avd-assess-pin-drift-state/v1`, `additionalProperties: false`, `<= 512 KB`):** emitted by `analyze` as `out/pin-drift-state/<commit>.json` and attested alongside `pin-status/<commit>.json` inside `attest-pin-status` (`retention-days: 30`):
  - `schema`: `"avd-assess-pin-drift-state/v1"`
  - `checkedAtUtc`: ISO-8601 UTC (`YYYY-MM-DDTHH:MM:SSZ`, timezone-aware UTC)
  - `sourceCommit`: 40-char lowercase hex SHA
  - `references`: map `<ref-slug> -> { status: "ok"|"drifted"|"unavailable", failureCategory?: ..., lastKnownStatus: "ok"|"drifted", liveDigest?: "<sha256>", firstDriftedUtc?: "<iso-utc>" }`
    - `liveDigest`: SHA-256 of the live Learn `git_commit_id` or GitHub path status, enabling detection of a **second move (`driftedAgain`)** while already `drifted` without changing `pin-status/v1`.
    - `lastKnownStatus`: preserves the last non-`unavailable` status across transient blips (`drifted -> unavailable -> drifted` flap suppression).
    - `firstDriftedUtc`: tracks `"open for N weeks"` age and triggers a periodic standing re-surface every **4 weeks** (`28` days).
  - `repositories`: map `<owner/repo lowercase> -> { id: int|null, fullName: str, status: "ok"|"gone"|"blocked"|"renamed"|"unavailable", archived: bool|null, disabled: bool|null, spdx: str|null }`
    - Stores numeric GitHub repository `id` to detect **name-squat / hijack** (`repoIdChanged`) when a renamed/deleted repo's old slug is re-registered.
  - `unpinnedChecklistIds`: sorted array of validated checklist short IDs (never UUIDs; `maxItems: 500`)
  - `landingZoneParamsDigest`: SHA-256 over canonical sorted `{ newParams, removedParams }`
  - `repoHealthCoverageRatio`: float `[0.0, 1.0]`
  - `consecutiveLowCoverageRuns`: integer `>= 0` (increments when `repoHealthCoverageRatio < 0.80`)
  - `lastPostedFindingsSha256`: 64-char hex SHA-256 (or `null`) of the last substantive/watchdog comment posted, preventing weekly duplicate comment spam.
- **Zero state is ever read from GitHub issue bodies or comments.**

### 3.2 Dedicated Zero-Write `fetch-baseline` Job

Runs under `concurrency: { group: maintain-expand-rollup, cancel-in-progress: false }` with `if: github.ref == 'refs/heads/main'`, `timeout-minutes: 5`, and `permissions: { actions: read, attestations: read, contents: read }` (zero write permissions):

1. **Workflow run & artifact selection (do NOT filter by overall run `conclusion == "success"`):**
   - Query `GET /repos/avd-ops/avd-assess/actions/workflows/pins.yml/runs?branch=main&per_page=20` (bounded single-page cap; no unbounded pagination).
   - Filter to `path == ".github/workflows/pins.yml"`, `head_repository.full_name == "avd-ops/avd-assess"`, `head_branch == "main"`, `event` in `{"schedule", "workflow_dispatch"}`, and `id != GITHUB_RUN_ID`.
   - Select the **most recent non-expired** (`artifact.expired == false`) `pin-status` artifact and matching `pin-drift-state` artifact from the same run — even if that run's downstream `report-and-propose` job failed after `attest-pin-status` succeeded.
   - Distinguish `api_error` (HTTP/network failure querying Actions API) from `no_prior_run` (zero qualifying runs) and `missing_artifact` (run exists, artifact absent or expired).
2. **Pre-download & safe extraction bounds:**
   - Check `artifact.size_in_bytes <= 512 * 1024` via the API **before** downloading (exceeding → `artifact_too_large`).
   - Extract safely in Python stdlib: reject archives containing more than 1 entry, any non-regular file (symlinks, dirs, FIFOs), path traversal (`..` or leading `/`), compressed or uncompressed size `> 512 KB`, or filenames not matching `^[0-9a-f]{40}\.json\Z`.
   - Verify `<filename-stem> == doc["sourceCommit"] == run["head_sha"]`.
3. **SLSA attestation verification (per-command timeout `30s`):**
   - Record `gh --version` in job logs (`ubuntu-latest` CLI flags can evolve).
   - Run `gh attestation verify` against the exact extracted `<sha40>.json` file, pinned to:
     - `--repo avd-ops/avd-assess`
     - `--signer-workflow avd-ops/avd-assess/.github/workflows/pins.yml` (repo-qualified URI, never bare path)
     - `--source-ref refs/heads/main`
     - `--predicate-type https://slsa.dev/provenance/v1`
     - Subject digest match against the exact SHA-256 of the extracted file, plus run-binding / monotonic `checkedAtUtc` check (`prev.checkedAtUtc >=` any replay floor; `prev.checkedAtUtc > curr.checkedAtUtc` → `clock_skew`).
     - *(Implementation check: verify exact optional `--cert-identity`, `--cert-oidc-issuer https://token.actions.githubusercontent.com`, and `--deny-self-hosted-runners` flag support against `gh attestation verify --help` on the runner's `gh` version before pinning them in `pins.yml`.)*
   - Distinguish **`attestation_unavailable`** (GitHub/network/5xx infra error) from **`attestation_failed`** (signature, signer identity, predicate, or digest mismatch — elevated as a prominent security alert).
4. **Schema & corpus integrity checks:**
   - Validate `pin-status` against `contracts/schemas/pin-status.schema.json` and `pin-drift-state` against `contracts/schemas/pin-drift-state.schema.json`.
   - Verify **exact key equality** between `pin-status.references` and every eligible pinned reference in `index.json` loaded at `prev.sourceCommit` (not merely `eligibleRefCount == len(references)`).
5. **Output:** Write schema-validated `out/prior-baseline.json` (plus `baselineStatus` and `baselineReason`) and upload as a same-run artifact consumed by `report-and-propose` (which sets `if: github.ref == 'refs/heads/main'` and carries zero `actions: read`).

### 3.3 Job Boundary Split & Canonical Transition Schema (`transitions.json`)

- **Job 1 (`analyze`) output `out/drift.json` (`contracts/schemas/pin-drift.schema.json`, `avd-assess-pin-drift/v1`, `additionalProperties: false`, `<= 1 MB`):** Immutable, live-fetch-only data including the additive `githubRepoHealth` object. Contains **zero** transition or watchdog fields.
- **Job 4 (`report-and-propose`) output `out/transitions.json` (`contracts/schemas/pin-transitions.schema.json`, `avd-assess-pin-transitions/v1`, `additionalProperties: false`):** Produced by pure-stdlib `scripts/diff_pin_transitions.py` comparing Job 1's `drift.json` + `pin-status.json` + `pin-drift-state.json` against `fetch-baseline`'s `prior-baseline.json`.
- **Canonical key table (used identically across this spec, JSON Schemas, scripts, and tests):**

| Key | Bucket | Trigger Condition | Issue / Comment Behavior |
|---|---|---|---|
| `newlyDrifted` | Substantive | Ref moved from `lastKnownStatus == "ok"` (or absent/new ref) to `drifted`. | Issue body + comment. *(Note: newly added refs count as `newlyDrifted` if already drifted at first check.)* |
| `driftedAgain` | Substantive | Ref remained `drifted` but `liveDigest` changed from prior attested `pin-drift-state`. | Issue body + comment (flags a second upstream move). |
| `newlyGone` | Substantive | GitHub pinned path returned `404` when previously `ok` (or absent). | Issue body + comment. |
| `newlyUnavailable` | Substantive | Persistent `unavailable` (`unavailable_source`/`invalid_response`), OR transient (`timeout`/`rate_limit`) persisting 2+ runs, OR `failureCategory` shifting from transient to persistent. | Issue body + comment with `failureCategory`. |
| `newlyArchived` | Substantive | Repo `archived: true` (was not previously `archived`), not all refs `deprecated`, and not active-allowlisted in `pin-health-allowlist.json`. | Issue body + comment. |
| `repoDisabled` | Substantive | Repo `disabled: true` (platform/DMCA/ToS takedown). **Never allowlistable.** | Issue body + comment. |
| `repoGone` / `repoBlocked` | Substantive | Repo API returned `404`/`410` (`repoGone`) or `451` (`repoBlocked`), not previously recorded as such. | Issue body + comment. |
| `repoRenamed` | Substantive | Non-following `301`/`308` to `/repositories/<id>` OR HTTP `200` `full_name` mismatch (when not previously recorded as same rename). | Issue body + comment. |
| `repoIdChanged` | Substantive | HTTP `200` numeric `id` differs from attested prior `id` for the same `owner/repo` (**name-squat / hijack alert**). | Prominent security alert in issue body + comment. |
| `licenseChanged` | Substantive | Normalized SPDX expression changed to a different concrete SPDX set or `None`, OR non-SPDX prose repo newly exposes a copyleft/NC SPDX (and not matched by active `licenseAcknowledged`). | Issue body + comment. |
| `newlyUnpinnedChecklistIds` | Substantive | Unpinned `Azure/review-checklists` IDs not in prior attested `unpinnedChecklistIds`. | Issue body + `propose_expand.py` rollup PR. |
| `landingZoneDriftChanged` | Substantive | Non-empty `landingZoneDrift` whose `landingZoneParamsDigest` differs from prior attested state. | Issue body + comment. |
| `standingResurface` | Substantive | Standing drifted item whose `firstDriftedUtc` crosses a 4-week (`28`-day) multiple. | Issue body + periodic reminder comment. |
| `standingDrifted` | Standing | Ref remained `drifted` with unchanged `liveDigest` (and `lastKnownStatus == "drifted"` across any transient blip). | Issue body ("Standing / open N weeks"); no comment. |
| `standingUnavailable` | Standing | Same `unavailable` category persisting (no transient→persistent shift). | Issue body ("Could not check — standing"); no comment. |
| `resolved` | Informational | Ref or repo health flag returned to `ok`. | Issue body ("Resolved since last run"). |
| `transientUnavailable` | Informational | First-occurrence `timeout` or `rate_limit` `unavailable`. | Issue body only; no comment unless persisting 2+ runs. |
| `dormant` | Informational | Repo `pushed_at` > 18 months (`not archived`, `not disabled`). | Issue body only; **never** substantive. |
| `archivedAllowlisted` | Informational | Repo `archived: true` matched by active (unexpired) entry in `scripts/pin-health-allowlist.json`. | Issue body only; **never** substantive. |
| `licenseNoAssertion` | Informational | Concrete SPDX → `"NOASSERTION"`, or unparseable license expression. | Issue body warning only; **never** substantive. |
| `licenseAcknowledged` | Informational | Live `spdx` matches active (unexpired) structured `licenseAcknowledged` entry. | Issue body only; auto-invalidates on live change. |

Summary counters in `transitions.json`: `substantiveCount`, `standingCount`, `resolvedCount`, plus separate `watchdog` object (`watchdog.alert` is **not** double-counted in `substantiveCount`; comment gating is explicitly `substantiveCount > 0 || watchdog.alert == true || securityAlert == true`).

### 3.4 Aligned Watchdog, Continuous Age Domain, and Fail-Open Rules

- **Threshold:** **`WATCHDOG_MAX_AGE_DAYS = 14`** — aligned directly with downstream expiry in [`sot-claim-verification-spec.md`](sot-claim-verification-spec.md) §3.4 (`checkedAtUtc <= 14 days`).
- **Exact duration comparison:** Parse `checkedAtUtc` as timezone-aware UTC (`%Y-%m-%dT%H:%M:%SZ`) and compare `(curr - prev).total_seconds() > 14 * 86400` (avoiding `.days` truncation on `14d 23h 59m`). Record `ageSeconds` (int or `null`) and `ageDays` (documented as floored integer `int(ageSeconds // 86400)` or `null`).
- **Artifact retention:** Keep `maintain-report` at **`7` days** (consumed within the same run; reverting the earlier 7→14 bump avoids doubling retained bytes without adding baseline durability), while attested `pin-status` and `pin-drift-state` remain at **`30` days**.
- **Continuous `baselineStatus` & `baselineReason` enums (zero gaps across the full age domain):**
  - `baselineStatus`: `"ok" | "stale" | "missing" | "invalid"`
  - `baselineReason`: `"none" | "no_prior_run" | "missing_artifact" | "api_error" | "artifact_too_large" | "attestation_unavailable" | "attestation_failed" | "schema_invalid" | "clock_skew" | "gap_over_14d" | "stale_over_30d"`
  - Age `<= 14 * 86400s`: `baselineStatus: "ok"`, `baselineReason: "none"`, `watchdog.alert: false`.
  - Age `> 14 * 86400s` and `<= 30 * 86400s`: `baselineStatus: "stale"`, `baselineReason: "gap_over_14d"`, `watchdog.alert: true` (prior baseline still usable for transition diffing, with stale banner).
  - Age `> 30 * 86400s`, missing, or invalid: `baselineStatus: "stale" | "missing" | "invalid"`, `watchdog.alert: true`, **fail open** — classify all **non-informational, non-allowlisted** current drift, unavailability, and repo-health findings as substantive (explicitly excluding `dormant`, `archivedAllowlisted`, `licenseNoAssertion`, `licenseAcknowledged`, and `transientUnavailable`).
  - `attestation_failed` additionally sets `securityAlert: true` (distinct from infra `attestation_unavailable`).
- **Self-hosted watchdog limitation (explicit):** Because `pins.yml` executes the watchdog itself, it detects cron stalls or 60-day inactivity disables **retroactively** on the next run — not while stalled. Live out-of-band stall detection relies on downstream 14-day expiry enforcement (`sot-claim-verification-spec.md` §3.4) or an external scheduled check.
- **Exit code:** Watchdog and drift findings remain to-dos (exit code `0`).

---

## 4. Phase 1B.2: GitHub Repo-Health, Quota Protection, Hijack/Rename, and Allowlist

### 4.1 Single-Flight Metadata Cache, Circuit Breaker, and Rate-Limit Honesty

- **Scale & quota reality:** `ALLOWLISTED_GH_REPOS` currently lists **42** unique repos — **70%** of GitHub's unauthenticated **60 req/hr** core API quota per shared runner NAT IP before accounting for concurrent Monday 06:17 UTC traffic.
- **One helper signature in `scripts/http_policy.py`:**
  ```python
  def safe_fetch_metadata(
      url: str,
      allowed_classes: tuple[str, ...] = ("github_pins_aux",),
      headers: dict[str, str] | None = None,
      timeout: int = DEFAULT_TIMEOUT,
      max_bytes: int = 256 * 1024,
  ) -> tuple[int, dict[str, list[str]], bytes]:
  ```
  Reuses `validate_url`, `_resolve_host`, `_check_headers`, `_open_once`, and `max_bytes`, returning `(status_code, headers_multimap, capped_body_bytes)` **without following redirects**. On `301`/`308`, drains at most `max_bytes` (or skips body read immediately) and discards body bytes.
- **Single-flight caching & pacing in `scripts/check_pins.py` (`WORKERS = 2`):**
  - Guard `fetch_github_repo_meta(owner, repo)` with a module-level cache dictionary plus **per-key single-flight lock** (keyed by `(owner.lower(), repo.lower())`) so concurrent worker threads never double-fetch the same repo.
  - **Negative-cache every outcome** (`200`, `301`/`308`, `403`, `429`, `404`, `410`, `451`, timeout, invalid response) under the same key for the duration of the run.
  - Pace `api.github.com` at `0.5s` in `HOST_DELAYS` (**burst smoothing only** — `+21s` minimum across 42 repos; does *not* increase the 60 req/hr quota).
- **Run-scoped circuit breaker & zero retries:**
  - Distinguish **rate-limit `403`** (`X-RateLimit-Remaining == "0"` or `Retry-After` present) and **`429`** from **access/policy `403`** (`unavailable_source`).
  - On the first rate-limit `429` or rate-limit `403`: trip a run-scoped circuit breaker halting **all** remaining `api.github.com` metadata calls for the rest of the run, with **zero retries** and **zero sleeping** on `Retry-After`/`X-RateLimit-Reset`.
- **Honest fallback (never poison `pin-status.json`):**
  - Cache fallback `main`/`master` branch probing per repo.
  - If metadata fails (rate limit, circuit breaker, or network error) and neither `main` nor `master` responds `200`, emit `status: "unavailable"`, `failureCategory: "rate_limit"` (or `"timeout"` / `"unavailable_source"` / `"invalid_response"`) — **never** report `404`/`drifted` solely from a missing branch guess, and **never** probe the old pinned commit SHA as a substitute for checking `default_branch` (that only proves the old commit exists).
- **Coverage alert:** Record `repoHealthCoverageRatio` (checked repos / total unique repos referenced). Increment `consecutiveLowCoverageRuns` in `pin-drift-state` when coverage `< 0.80`; surface a watchdog-level warning when `consecutiveLowCoverageRuns >= 2`.
- **Minimized captured metadata subset:** `{ id, full_name, default_branch, archived, disabled, pushed_at, license.spdx_id }` (**unused `license.name` is dropped**). Map `404`/`410` → `repoGone`, `451` → `repoBlocked`. Add `invalid_response` to `auxFailures` categories.

### 4.2 Safe Non-Following Rename & Hijack Detection

- **Do NOT** widen `GH_API_REPO_RE` in `scripts/http_policy.py` to follow `/repositories/<id>`.
- **On HTTP `301` or `308`:**
  - Extract all `Location` headers (case-insensitive). Require `len(locations) == 1`.
  - Match strictly with `re.fullmatch(r"https://api\.github\.com/repositories/[0-9]{1,20}", loc)` (no trailing newline, no relative URLs, no `http://`, no userinfo, no query/fragment).
  - Any mismatch (including `302`, `303`, `307`, missing/duplicate `Location`, or non-matching target) raises `PolicyError` and records `auxFailures` (`invalid_response`).
  - On valid match: classify as `repoRenamed` (`redirectDetected: true`), do **not** fetch the redirect target, and return a cached **`RENAMED_SENTINEL`** to `exists()` so path probing skips uncached `main`/`master` retries until a human reviews the redirect.
- **On HTTP `200`:**
  - Compare `full_name.lower() != f"{owner}/{repo}".lower()` → classify as `repoRenamed`.
  - Compare numeric `id` against attested prior `repositories[key].id` → mismatch classifies as **`repoIdChanged`** (name-squat / hijack alert).

### 4.3 `disabled`, `archived`, Strict JSON Allowlist, and SPDX Normalization

1. **`disabled: true` vs. `archived: true`:**
   - **`disabled: true`** (GitHub takedown/DMCA/ToS): always substantive **`repoDisabled`**. **Cannot be suppressed** by `archivedOk`.
   - **`archived: true`**: substantive `newlyArchived` unless allowlisted by an **active, unexpired** entry in **`scripts/pin-health-allowlist.json`** (pure stdlib JSON, validated against `contracts/schemas/pin-health-allowlist.schema.json` in `scripts/check_all.py`):
     ```json
     {
       "schema": "avd-assess-pin-health-allowlist/v1",
       "repositories": [
         {
           "repo": "owner/repo-name",
           "archivedOk": true,
           "reason": "Static specification artifact remains canonical after archival.",
           "reviewed": "2026-12-26",
           "licenseAcknowledged": {
             "spdx": "NOASSERTION",
             "reviewed": "2026-12-26"
           }
         }
       ]
     }
     ```
     Allowlist validation rules: `additionalProperties: false`, no wildcards, unique lowercase `repo` verified to exist in `ALLOWLISTED_GH_REPOS` (warn on orphans), valid `YYYY-MM-DD` `reviewed` date with **365-day TTL** (expired entries are ignored with an informational warning), and plain-text `reason` (`<= 200` chars, no control/CR/BiDi/`<!--`/`::`).
2. **Mixed active + `deprecated` multi-ref repos:**
   - Skip repo-level alerts (`archived`, `disabled`, `repoRenamed`, `repoIdChanged`, `licenseChanged`) **only when every** reference pointing to that repo is marked `deprecated: true`. If at least one active reference exists, the repo-level alert still fires.
3. **License normalization & `licenseAcknowledged` (per-repo cardinality):**
   - Parse `ref.license` and `live_spdx` into normalized uppercase SPDX token sets using an explicit `AND`/`OR`/parentheses splitter and canonical alias map (e.g., `GPL-3.0` ↔ `GPL-3.0-only`, `Apache-2` ↔ `Apache-2.0`, `CC-BY` ↔ `CC-BY-4.0`). Unparseable expressions fall back to informational `licenseNoAssertion`.
   - Concrete SPDX set changed to a different concrete SPDX set or `None` → substantive **`licenseChanged`**, unless matched by an active (unexpired) `licenseAcknowledged.spdx` (which auto-invalidates the moment `live_spdx` changes).
   - Concrete SPDX → `"NOASSERTION"` → informational **`licenseNoAssertion`** (never free-text suppression).
   - Non-SPDX prose (e.g., `"reference only"` or `"unknown"`) → substantive `licenseChanged` if `live_spdx` exposes copyleft/restricted tokens (`GPL-*`, `AGPL-*`, `LGPL-*`, `SSPL-*`, `BSL-*`, `*-NC*`) or `None`; informational otherwise.
4. **Dormancy (`pushed_at`):** Age `> 18` months (`not archived`, `not disabled`) → informational `dormant` only.
5. **Output sanitization & isolation:**
   - Validate all external API strings before writing `drift.json` or rendering Markdown: `full_name` (`^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+\Z`, max 140), `default_branch` (max 100), `spdx` (`^[A-Za-z0-9.+-]{1,64}\Z`), `pushed_at` (ISO-8601 UTC).
   - Escape Markdown/HTML, strip `\r`/ANSI/control/BiDi characters, neutralize `@`, `#`, `<!--`, and `::`, and render untrusted values strictly inside code spans.
   - `scripts/propose_expand.py` MUST validate only required checklist keys and **never** include `githubRepoHealth` in generated PR bodies.
   - Archival, rename, ID change, license drift, and dormancy **never** flip a ref's `avd-assess-pin-status/v1` status to `"drifted"` or `"unavailable"`.

---

## 5. Phase 1B.3: Policy-Scoped `gh pr create` Fallback, Comment Dedup, and Branch Lifecycle

In `report-and-propose` (`if: github.ref == 'refs/heads/main'`, `timeout-minutes: 10`), retaining all existing `propose_expand.py` gates (`has_human_activity`, `--verify-write-set`, `check_all.py`, `build_bundle.py --check`, `diff_bundle.py --history`, and `BREAKING:`/`NOT-BREAKING:` firewall):

1. **Exact policy-block match (fail closed on all other errors):**
   - Only trigger fallback when `gh pr create` exits non-zero **and** stderr matches the specific repository-policy `403` string (`GitHub Actions is not permitted to create or approve pull requests`).
   - All other `gh pr create` failures (push conflict, bad base, `5xx`, auth error, malformed body) MUST **fail the job** (`exit != 0`).
   - Fallback stderr logging wraps output in `::stop-commands::<random-token>` … `::<token>::`, strips `\r`/ANSI/control/BiDi chars, truncates to `1,000` chars, and passes all dynamic values via `env:` / `--body-file` (zero `${{ ... }}` interpolation).
   - Write `pr_url=` through a validated single-line output helper (rejecting newlines).
   - **Never** embed raw stderr inside the issue comment — post only a fixed-text message naming `maintain/expand-rollup`, the commit SHA, and the workflow run URL. If the fallback `gh issue comment` fails, **fail the job** (`exit != 0`).
2. **Comment deduplication & issue-body size cap:**
   - Gate routine comments on `substantiveCount > 0 || watchdog.alert == true || securityAlert == true` **and** `findingsSha256 != prior.lastPostedFindingsSha256` (so persistent fail-open or policy-blocked states do not spam comments every week).
   - Update fallback policy-block notice in place via a fixed HTML marker comment.
   - Cap rendered `Pin drift report` issue body at **`65,536` characters** with deterministic section truncation (linking to the workflow run summary for overflow).
3. **Orphan branch lifecycle:**
   - When `unpinnedIds` drops to `0` and remote `maintain/expand-rollup` exists with **no human commits or reviews** (`has_human_activity == false`), delete the stale bot branch cleanly. Never delete a branch with human activity.

---

## 6. Phase 1C: Deferred / Optional Follow-Ups (Not in Phase 1B PR)

### 6.1 Phase 1C.1 — Candidate Discovery + Mechanical Spam-Filter Shortlist

- Adapted from `open-source-vc`'s `scripts/discover.py` + `scripts/shortlist.py`. Two-stage report-only design (`sort=stars` + `sort=updated`, mechanical spam/archive/star/age filtering, `--stats` summary).
- **Mandatory prerequisites before building:**
  - Separate `http_policy.py` review for `api.github.com/search/repositories` with **endpoint-class pacing** separate from host-level `api.github.com` (`>= 6.0s` unauthenticated for 10 req/min limit; `>= 2.0s` authenticated for 30 req/min limit), hard `per_page`, `max_pages`, and query-group caps, zero auth in `analyze`, byte caps, and untrusted output sanitization (same rules as §4.3 #5).
  - Zero LLM calls; never edits `references/*.yaml`, `benchmarks/deployment-landscape.md`, or `dimensions.yaml`.
  - Multi-vendor query groups wait for maintainer sign-off on `tests/wording.json` and [Decision 0036](knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md) specs *(note: [Decision 0053](knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) already lifted the core-track Decision 0034 Half A gate on 2026-12-21)*.

### 6.2 Phase 1C.2 — Re-Runnable Negative-Search Metadata in `gaps/*.md`

- Store structured metadata inside an HTML comment matching `<!-- deprecated: ... -->`, leaving `avd-assess-index/v1` unchanged:
  ```markdown
  <!-- gap-search: last=2026-12-26 scope=learn queries="fslogix cloud cache quorum"|"azure files kerberos latency" -->
  ```
- **Mandatory parser security criteria:** single-line `\Z`-anchored regex, max `5` queries / max `80` chars each, reject newlines / `-->` / control / BiDi characters, reject duplicate `gap-search` tags in a file, and treat parsed `queries` strictly as inert escaped display data in `scripts/audit_hygiene.py`.

---

## 7. Verification and Falsifier Test Plan

Add offline deterministic tests (zero network calls; all HTTP and `gh` CLI hooks stubbed) to `tests/check_pin_check.py`, `tests/check_phase1_maintain.py`, and CI workflow lint:

| Test Area | Falsifier / Assertion |
|---|---|
| **Transition classes & flap suppression** | `ok -> drifted` = `newlyDrifted`; `drifted` + new `liveDigest` = `driftedAgain`; `drifted` + same digest = `standingDrifted`; `drifted -> unavailable(timeout) -> drifted` suppresses flapping; `ok -> unavailable(timeout)` is `transientUnavailable` on Run 1 and escalates on Run 2 or transient→persistent shift; `404` path = `newlyGone`; `drifted -> ok` = `resolved`; 28-day multiple triggers `standingResurface`. |
| **Non-`pin-status` week-2 idempotence** | Unchanged `archived`, `repoRenamed`, `licenseChanged`, `unpinnedChecklistIds`, and `landingZoneParamsDigest` do **not** re-fire as substantive on Week 2 when backed by `pin-drift-state.json`. |
| **Attested baseline selection & replay** | Run with failed `report-and-propose` but valid non-expired `pin-status` artifact **is selected**; stubbed `gh attestation verify` asserts exact pinned args (`--repo`, repo-qualified `--signer-workflow`, `--source-ref`, `--predicate-type`); artifact filename != `sourceCommit` != `head_sha` rejected; older `checkedAtUtc` replay rejected; `index.json` key mismatch rejected; oversized `> 512 KB` zip, multi-file zip, or symlink entry rejected; `attestation_failed` sets `securityAlert == True` distinct from `attestation_unavailable`. |
| **Watchdog & continuous age boundaries** | `14d 00h 00m` → `ok` (`alert: false`); `14d 23h 59m` → `gap_over_14d` (`alert: true`); `30d 00h 01m` → `stale_over_30d` (fail-open); `prev > curr` → `clock_skew`; fail-open excludes `dormant`, `archivedAllowlisted`, `licenseNoAssertion`, `licenseAcknowledged`, and `transientUnavailable`. |
| **Concurrent single-flight cache & circuit breaker** | Three multi-ref entries (mixed casing) under `ThreadPoolExecutor(max_workers=2)` call `api.github.com/repos/...` **exactly once**; first `429` or rate-limit `403` trips circuit breaker with **zero** retries/sleeps and negative-caches remaining refs; access `403` (`X-RateLimit-Remaining > 0`) stays `unavailable_source`; unknown default branch returns `unavailable(rate_limit)` (never `404`/`drifted`); `< 80%` coverage for 2 runs triggers warning. |
| **Hijack (`id`), rename (`301`/`308`), and `404`/`410`/`451`** | Changed numeric `id` with matching `full_name` raises `repoIdChanged`; `301`/`308` with single `re.fullmatch` `/repositories/<id>` returns `RENAMED_SENTINEL` with zero redirect requests and zero fallback probes; `302`/`303`/`307`, duplicate `Location`, trailing `\n`, relative/`http://`/userinfo `Location` raise `PolicyError`; `404`/`410` → `repoGone`, `451` → `repoBlocked`. |
| **`disabled`, allowlist schema/TTL, and mixed `deprecated`** | `disabled: true` raises `repoDisabled` even if repo is in `pin-health-allowlist.json`; expired (> 365d) allowlist entry is ignored with warning; invalid/duplicate/wildcard/non-allowlisted `repo` fails `check_all.py`; mixed active + `deprecated` multi-ref repo still alerts. |
| **Compound SPDX & `licenseAcknowledged`** | `MIT AND CC-BY-4.0` normalizes deterministically; `GPL-3.0` matches `GPL-3.0-only`; `MIT -> Apache-2.0` / `None` → `licenseChanged`; `MIT -> NOASSERTION` → `licenseNoAssertion`; non-SPDX → `LGPL-2.1` / `SSPL-1.0` / `CC-BY-NC-4.0` → `licenseChanged`; `licenseAcknowledged` suppresses matching live `spdx` until expired or changed. |
| **Sanitization, schemas, and `propose_expand.py` firewall** | Hostile `full_name`/`spdx`/`reason` with `@`/`#`/`<!--`/`::`/CR/ANSI/BiDi are escaped/neutralized; `drift.json`, `pin-drift-state.json`, `transitions.json`, `pin-status.json`, and `index.json` validate against strict schemas (`additionalProperties: false`); `propose_expand.py` excludes `githubRepoHealth` from PR bodies; `BREAKING:`/`NOT-BREAKING:` firewall holds. |
| **Phase 1B.3 fallback, dedup, truncation, and branch cleanup** | Policy `403` triggers warning + fixed-text comment (zero raw stderr) + exit `0`; non-policy `gh pr create` error fails job; fallback comment failure fails job; `::stop-commands::` and newline `pr_url=` injection blocked; identical `findingsSha256` suppresses repeat comment; > 65,536-char body truncates cleanly; bot-only `maintain/expand-rollup` deleted when `unpinnedIds == 0` (retained if human commits exist). |
| **Workflow static security checks** | `actionlint` and `zizmor` pass on `.github/workflows/pins.yml`, confirming 40-char SHA pins, `if: github.ref == 'refs/heads/main'` on `attest-pin-status`/`fetch-baseline`/`report-and-propose`, and minimal per-job permissions. |

---

## 8. Red-Team Review History & Settled Decisions

### 8.1 Dual-Pass Review (2026-12-26)

Reviewed independently via:
- **Internal 3-lens pass (`red-team-workflow`, `model="pro"`):** Security & Privacy, Cost & Meter, Contracts & Rigor (`0 C / 7 H / 8 M / 6 L`, 21 deduplicated findings).
- **External cross-family pass (`external-ai-router`, `claude/sonnet`):** Single-pass defensive review (`1 C / 7 H / 9 M / 5 L`, 22 findings; prior findings omitted).

All fact-checked findings from both passes are folded into §§1–7 above. Notable resolved design calls:

1. **Q1 — Unauthenticated `api.github.com` quota:** Phase 1B stays strictly **unauthenticated** in `analyze` (preserving `permissions: {}` and `FORBIDDEN_HEADERS`), adding single-flight caching, circuit breaker, `404`/`410`/`451` handling, `unavailable(rate_limit)` fallback, and coverage alerts. Inspect recent Monday run logs for actual `403` rates; any future authenticated metadata fetch requires a separate ADR isolating the token in a dedicated read-only job. *(Rejected unsafe sub-option of probing the old pinned commit SHA as a fallback for `default_branch`.)*
2. **Q2 — Second drift move & non-`pin-status` prior state:** Solved cleanly via the separate SLSA-attested **`avd-assess-pin-drift-state/v1`** artifact (per-ref `liveDigest` for `driftedAgain`, `lastKnownStatus` for flap suppression, `firstDriftedUtc` for 4-week re-surface, per-repo numeric `id` for hijack detection) — zero mutable issue-body JSON state and zero edits to `pin-status/v1`.
3. **Q3 — `actions: read` privilege boundary:** Isolated prior-artifact lookup, safe extraction, and `gh attestation verify` into a dedicated zero-write **`fetch-baseline`** job (`actions: read, attestations: read, contents: read`), keeping `report-and-propose` free of `actions: read` and avoiding any rolling write branch/release channel.
4. **Q4 — `NOASSERTION` handling:** Downgraded to informational `licenseNoAssertion`, paired with optional structured, 365-day expiring **`licenseAcknowledged`** entries in `scripts/pin-health-allowlist.json` that auto-invalidate when live `spdx` changes (no free-text `licenseNote`).
