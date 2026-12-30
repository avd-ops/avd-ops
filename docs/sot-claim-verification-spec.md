# Technical Specification: Offline Citation-Integrity & Pinned-Evidence Rendering (`avd-assess` + `avd-swarm`)

Status: implemented (2026-12-22; Phase 1 shipped in `avd-assess v4.7.0`, Phase 2 merged in `avd-second-brain#236` and `avd-swarm#219`).

> Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.

**Guarantee:** An offline, deterministic citation-integrity and pinned-evidence rendering pipeline with zero incremental verification-model or Azure API spend, conditional on eligible public GitHub infrastructure and independently maintained source metadata. It does **not** establish unrestricted natural-language factual entailment or citation relevance.

This specification hardens [`avd-assess`](knowledge/repos/avd-assess.md) as the pinned axiom set (Part 1; eligible now since [Decision 0053](knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) lifted Half A) and defines a portable, pure-stdlib verifier + verbatim evidence renderer that plugs into [`avd-swarm`](knowledge/repos/avd-swarm.md) §4a (`scripts/claim_check.py`) and local coding-agent checks (Part 2; gated on `avd-swarm/docs/spec.md` §9a Step 4 and the Phase 1 `avd-assess` release).

**How it avoids ongoing verification-model spend:** Instead of letting an agent paraphrase vendor guidance and paying a second LLM to audit the paraphrase, agents emit typed IDs (`ref:`, `obs:`, `gap:`, `c26:`), pure-stdlib code checks those IDs offline against the hash-pinned `avd-assess` bundle, and deterministic code renders the canonical `ref.says`, linked `obs.observed`, `C26` boolean, `sourceUrl`, and `pin` verbatim. Anything drifted, unmapped for `usgov`, unscanned, or lacking a canonical source terminates as `unchecked` for human verification.

---

## 1. Purpose, Scope, Cost Qualification & Invariants

### 1.1 Scope & Boundary
- **Part 1 (`avd-assess`, inside existing repo & GitHub Actions):** Author-time `claims[].kind` check (`v1` unchanged), fail-closed `clouds` inheritance (`obs.clouds ⊆ parent ref.clouds`), optional `anchor`, centralized outbound HTTP/SSRF policy across *all* fetchers, fork-safe two-job Layer A CI + required independent maintainer approval (with out-of-band drafting checklist), per-commit rolling `pin-status.json` with complete per-reference coverage map and `(url, pin)` deduplication, canonical `(cloud, capability) -> ref_ids[]` binding + additive `C26` 3-state fields (`win365Supported`, `win365RequiresAnc`), portable pure-stdlib `tools/verify_sot_claims.py`, and a plain-English validation-math doc.
- **Part 2 (`avd-swarm` + paired `avd-second-brain` contract PR):** Expanding `contracts/PINS.json` (`fact-register.json`, `index.json`, `map.json`, `cloud-environments.json`) with pure-stdlib `verify_pins()`, reconciling `gate/avd_gate/evidence.py` with `C26` (3-state fail-closed), integrating `verify_sot_claims.py` into `scripts/claim_check.py` (`citation_verified` vs. `supported`), verbatim structured merge with immediate deterministic fallback (`0` model retries), per-sink output escaping, and 100%-pass deterministic CI fixtures.
- **Lane & centralization rules:** Upper-layer runtime wiring stays in `avd-swarm`; shared reusable CI workflows (`reusable-hygiene.yml`, `reusable-security.yml`, `reusable-release.yml`) follow [Decision 0046](knowledge/decisions/0046-centralized-script-and-report-guardrails.md) and [family roles](family-roles.md).

### 1.2 Cost & Eligibility Qualification
- **"Zero incremental spend"** means **zero incremental verification-model, Prompt Shields, or Azure API charges** — conditional on **public repositories** using eligible free standard GitHub-hosted runners and available GitHub Pages / artifact-attestation entitlements.
- Explicitly **excluded** from `$0`: human maintainer review labor (including the independent non-author approval requirement in §3.3), existing workstations, connectivity, and existing subscriptions.
- Any private repository running these checks MUST stay within included GitHub Actions allowances with paid overages disabled and MUST confirm artifact-attestation and Pages entitlement before enabling §3.4 (no parity claim without entitlement).

### 1.3 Non-Negotiable Invariants
1. **Zero incremental verification-model or runtime network spend.** The offline core executes with zero API keys, zero Azure meters, zero external runtime network calls, and zero coordinator retries on invalid merge output.
2. **Foundation purity (`avd-assess`).** Methodology, schemas, pinned metadata, offline stdlib tools, and offline checks only; zero live Azure calls, zero copied vendor documentation text, and zero secrets or privileged execution on fork PRs.
3. **Claim check never approves writes (`avd-swarm` §4a).** Judges answer citations/evidence only; write approval stays with `governance §2.1`, live pre-apply re-reads (§5 step 7), and a human approver.
4. **Offline-first, fail-closed everywhere.** Missing hashes, unresolved IDs, omitted `clouds` after inheritance on sovereign estates, missing/stale/unattested/incomplete/skewed `pin-status.json`, missing `plan.cloud`, `unknown` capability flags, drifted pins, or unbacked negative claims never silently pass.
5. **Edges carry structured results, not reasoning.** Neither the deterministic kernel nor the coordinator merge sees specialist chains of thought or draft prose.
6. **No silent pin movement.** Pins, `read` dates, and `PINS.json` files move only by human-reviewed PR ([`assess-self-maintenance-spec.md`](assess-self-maintenance-spec.md) §1 invariant 5).
7. **Human authority on merges & verdicts.** A model never merges PRs, decides `avd-assess` verdicts (`avd-assess/CLAUDE.md`), self-attests PR accuracy, or opens autonomous cross-repo PRs (`avd-ops/AGENTS.md`).

---

## 2. Verified Current-State Baseline (2026-12-22; Reconciled 2026-12-26)

| Surface | Verified State at Spec Ship (`v4.7.0`, 2026-12-22) | Gap Closed by This Spec |
|---|---|---|
| **`avd-assess` corpus** | `272` references, `1,121` claims (`792` `published`, `313` `guidance`, `16` `prior`; `0` missing `kind`), `47` observations, `51` gaps, `21` checks in `scripts/check_all.py`. | `claims[].kind` is optional in schema; no `clouds` field on refs/claims/obs; `anchor` is disallowed by `additionalProperties: false`. |

> **2026-12-26 snapshot reconciliation (`avd-assess` `v5.4.0` / `4a4d60d6`, `standards.lock.json`):** Reconciled corpus counts are `324` references, `1,231` claims, `56` observations (`31` `extends`, `15` `not-yet-tested`, `9` `agrees`, `1` `disagrees`; `25` `design`, `16` `operational`, `15` `none`, `0` `measured`; `40` `none`, `16` `single`, `0` `replicated`), `55` gaps, `74` method checks, `34` checks in `scripts/check_all.py`, `13` gold-standards (`9` `candidate`, `4` `baseline`, `0` `gold`), and `3` `C25` pilot records (`2` observational, `1` synthetic, `0` paired comparisons, `0` replicated).
| **`avd-assess` contracts** | `C26` (`contracts/cloud-environments.json`) holds booleans for `commercial` and `usgov` ([`govcloud-support-spec.md`](govcloud-support-spec.md)). `assess-index.schema.json` enforces 40-char GitHub commit or `Learn git_commit_id` pins and restricts `observations[].claim` to `^ref:...`. `distribution-spec.md` §6 allows `NOT-BREAKING:` only for widening schema changes. | Needs author-time `kind` rule (`v1` unchanged), `clouds` with strict subset inheritance, `anchor`, consumer-compatibility checks for strict `additionalProperties: false` readers, canonical `(cloud, capability) -> ref_ids[]` binding, and additive `C26` fields. |
| **`avd-assess` pin drift** | `scripts/check_pins.py --json` emits `avd-assess-pin-drift/v1`, merging `learn_one`/`github_one` errors with Wayback, landing-zone, and checklist errors into one `failures` list. `.github/workflows/pins.yml` uploads `maintain-report` (`retention-days: 7`) and can fetch up to `--limit 200` historical release zips. | Needs split `refFailures` vs. `auxFailures`, bounded release-zip byte/time limits, `(url, pin)` deduplication, and an attested rolling `pin-status.json` feed with complete per-reference coverage. |
| **`avd-swarm` pins & `C26`** | `contracts/PINS.json` vendors flat-key `"fact-register.json"` (`C15`) using `{commit, files}` SHA-256 hashes (`scripts/check_runbooks.py` imports `yaml`). `gate/avd_gate/evidence.py` keeps a hardcoded `CLOUD_ENVIRONMENTS` dict with different keys, defaults missing `plan.cloud` to `'commercial'`, and defaults missing flags to `True`. | Does not vendor `index.json`, `map.json`, or `cloud-environments.json`; needs pure-stdlib `verify_pins()`, canonical `C26` mapping, and 3-state fail-closed defaults in `evidence.py`. |
| **`avd-swarm` claim & merge check** | `scripts/claim_check.py` (stdlib) checks `{claim, value, unit, citations}` against saved turn `tool_outputs` and `C15` only. `check_merged_answer()` checks citations only on sentences matching `FACTUAL_SENTENCE_RE`. | Needs SOT citation types/grammar, `citation_verified` vs. `supported` separation, canonical `C26` polarity checks, observation discovery + rendering, per-proposition standing, and verbatim structured merge with zero model retries. |

---

## 3. Part 1 — `avd-assess` Oracle Hardening

### 3.1 Enforce `claims[].kind` Without Breaking `v1`
- Keep `contracts/schemas/assess-index.schema.json` at `avd-assess-index/v1` (avoiding narrowing conflict with `distribution-spec.md` §6 and consumer churn).
- Enforce in `tests/check_contracts.py` (part of `scripts/check_all.py`) that every claim in `references/*.yaml` declares `kind` in `["published", "prior", "guidance"]`. All `1,121` existing claims already satisfy this rule (`0` backfill).
- Adding `"kind"` to `references[].claims[].required` inside JSON Schema waits for the next natural `avd-assess-index/v2` bump.

### 3.2 Fail-Closed `clouds` Scope with One Normative Resolver
- Add optional `clouds` array (`minItems: 1`, `uniqueItems: true`, items enum `["commercial", "usgov"]`, rejecting `null` and `[]`) to `references[]`, `references[].claims[]`, and `observations[]` in `contracts/schemas/assess-index.schema.json`, propagating `"clouds"` in `scripts/build_index.py` (`REF_KEYS`, `CLAIM_KEYS`, `OBS_KEYS`). Validate in `tests/check_contracts.py`.
- **Single normative resolver (using field presence, never truthiness):**
  1. For a reference claim `ref:<slug>#<id>`: use `claim.clouds` if the key is present; else use `ref.clouds` if the key is present; else default to `["commercial"]`.
  2. For an observation `obs:<slug>` linked to `ref:<slug>#<id>`: use `obs.clouds` if the key is present; else inherit the resolved `clouds` of its parent `ref:<slug>#<id>`.
  3. **Subset rule:** When `obs.clouds` is explicitly present, `tests/check_contracts.py` enforces **`obs.clouds ⊆ resolved parent ref.clouds`** (rejecting silent scope expansion; independent cross-cloud evidence requires a separate reference).
- **Strict-consumer compatibility:** Because existing strict consumers validate `index.json` with `additionalProperties: false`, Phase 1 CI MUST test newly emitted `index.json` (carrying `clouds` and `anchor`) against every supported consumer schema version — coordinating consumer schema upgrades before emitting new optional fields, providing a v1-compatible export projection, or bumping the distribution version.

### 3.3 Centralized Outbound Request Policy, Layer A CI & Enforceable Layer B Approval
- **Schema & build:** Re-enable optional `anchor` (pattern `^#[A-Za-z0-9][A-Za-z0-9._-]{0,127}$`) on `references[].claims[]` in `contracts/schemas/assess-index.schema.json` and add `"anchor"` to `CLAIM_KEYS` in `scripts/build_index.py`.
- **Mandatory outbound HTTP/SSRF policy (applies to ALL network-capable workflows: Layer A PR CI, `pins.yml`, historical release scans, and auxiliary checks):**
  - Centralized helper with explicit destination classes:
    - **GitHub pinned sources:** `github.com` restricted to explicit allowlisted repos (`avd-ops/<public-repo-from-repos.json>`, `Azure/review-checklists`, `Azure/Azure-Proactive-Resiliency-Library-v2`, `Azure/Well-Architected-Reliability-Assessment`, `MicrosoftDocs/azure-docs`, `MicrosoftDocs/windowsserverdocs`, `The-Virtual-Desktop-Team/Windows-Desktop-Optimization-Tool`) and `/blob/<40-hex>/` paths (plus `api.github.com` read-only metadata endpoints for `pins.yml` only).
    - **Microsoft Learn docs:** `^https://learn\.microsoft\.com/(?:[a-z]{2}-[a-z]{2}/)?(?:azure|entra|intune|mem|windows-server|windows-365|power-platform|microsoft-365|troubleshoot|security|compliance)/`.
    - **Archive checks (if enabled in `pins.yml`):** `web.archive.org` read-only availability probes only.
  - Shared hardening: `https://`-only; path normalization rejecting `..`/encoded traversal; DNS/IP blocking of private, loopback, link-local, and IMDS (`169.254.169.254`) addresses; zero auth/cookie headers; zero off-allowlist redirects; explicit byte and timeout limits.
- **Layer A — Fork-safe two-job PR CI:**
  - **Job 1 (network fetch):** `permissions: {}`, SHA-pinned actions, no `pull_request_target` on fork heads, never executes PR-submitted code in a privileged context. Checks live `HEAD` `<meta name="git_commit_id">` only for newly added/updated Learn pins (historical non-`HEAD`/offline marked `unverified`), checks declared `anchor` when at the pinned commit, persists zero raw vendor HTML, and uploads a strictly schema-validated metadata JSON artifact.
  - **Job 2 (trusted reporting):** Runs only trusted base-branch workflow code with minimal scoped permissions (`pull-requests: write` only on trusted contexts, or read-only summary otherwise), shares **no** writable state with Job 1, validates Job 1's JSON artifact against a strict schema before reading, and passes values via env vars (never shell/Markdown interpolation).
- **Layer B — Enforceable maintainer approval & isolated optional drafting aid:**
  - **Enforceable merge gate:** Require an authenticated, independent non-author maintainer PR approval via GitHub branch rulesets tied to the exact final PR head SHA and canonical claim manifest (`refs_tree_sha256`, `claim_id`, `url`, `anchor`, `pin`, `clouds`, `says_sha256`, `git_commit_id`), invalidated automatically on any new push or change to reviewed inputs.
  - **Drafting checklist (advisory only):** Kept out-of-band (in PR body or review comment, never committed inside the PR branch) so it cannot self-reference `pr_head_sha`. If a local assistant helps draft it, it runs in a **read-only isolated workspace containing only the review bundle**, with zero credentials/env secrets, zero external network, zero repo writes, and zero approval authority.

### 3.4 Attested Per-Commit Rolling `pin-status.json` & Bounded Weekly Sweep
- **Complete per-reference status map (`contracts/schemas/pin-status.schema.json`, `avd-assess-pin-status/v1`):**
  - `schema`, `checkedAtUtc` (ISO-8601 UTC), `sourceCommit` (40-char SHA), `eligibleRefCount` (integer matching total scanned refs, including usable deprecated refs), and `references`: complete map `{ "<slug>": { "status": "ok" | "drifted" | "unavailable", "failureCategory"?: "timeout" | "rate_limit" | "unavailable_source" | "invalid_response" } }`.
  - **Coverage & consistency check:** The offline verifier asserts exact key equality between `references` and every eligible pinned ref in `index.json` (including usable deprecated refs — deprecation is a warning, **never** a freshness exemption), mutually exclusive statuses, and `len(references) == eligibleRefCount`.
- **Error separation in `scripts/check_pins.py`:** Separate `learn_one`/`github_one` fetch failures (`refFailures`, populating `unavailable` with exact `failureCategory`) from Wayback, landing-zone, and checklist errors (`auxFailures`). Emit `--write-pin-status <path>` alongside `--json`.
- **Deduplicated, bounded weekly workload & Pages pruning:**
  - Refresh `pin-status/<commit>.json` on a dedicated non-semver rolling channel / GitHub Pages feed (never mutating immutable `v<semver>` releases).
  - **Deduplicate identical `(url, pin)` pairs** across `main` and the latest `2` active tagged release commits inside a single sweep (so ~272 unique checks run per week rather than `3 × 272 = 816`, bounding a 5-sweep month to ~`1,360` ref checks plus separately bounded aux checks).
  - **Bounded storage & release scans:** Keep at most the `3` active commit files (`<= 512 KB` each), prune retired commits after `30` days, and bound historical release-zip scans in `pins.yml` by max release count, per-archive byte cap, aggregate byte cap, and elapsed-time cap (reporting incomplete auxiliary coverage explicitly).
- **Eligibility, attestation pinning & trusted ingestion store:**
  - Requires confirmed GitHub artifact-attestation & Pages entitlement on `avd-ops/avd-assess` and `gh >= 2.50` for connected acquisition (explicitly separate from offline consumption).
  - A connected ingestion step runs `gh attestation verify` pinned to repo `avd-ops/avd-assess`, workflow `.github/workflows/pins.yml`, ref `refs/heads/main`, GitHub build-provenance predicate, `checkedAtUtc <= 14 days`, monotonic `checkedAtUtc >=` last stored timestamp, and `sourceCommit == PINS.json` commit — then **atomically writes** `{ pin_status_bytes, sha256, verified_at_utc, source_commit, provenance_metadata }` into a **trusted local ingestion store**.
  - Pure-stdlib offline verification reads **exclusively** from that trusted ingestion store (never accepting arbitrary caller-passed digest strings). Absent, unverified, incomplete, expired, retired-commit, or skewed status fails closed to `unchecked: pin-status-unavailable`.

---

## 4. Part 2 — Portable Offline Verifier, `C26` Semantics & Verbatim Renderer

### 4.1 Portable Pure-Stdlib Verifier & 3-State `C26` Contract
- Ship **`tools/verify_sot_claims.py`** in `avd-assess` (pure Python stdlib, zero third-party deps, zero `yaml` import, zero network calls) reusable offline by `avd-assess` CI, `avd-swarm/scripts/claim_check.py`, and local pre-PR checks.
- Expand `avd-swarm/contracts/PINS.json` flat-key SHA-256 layout (`"fact-register.json"`, `"index.json"`, `"map.json"`, `"cloud-environments.json"`), verified by pure-stdlib `verify_pins()`.
- **Canonical `(cloud, capability) -> authoritative ref_ids[]` binding:** Add a reviewed mapping in `avd-assess` linking each `C26` capability per cloud to its authoritative `ref:<slug>#<claim-id>` IDs. Mandatory `obs:` joins derive from this canonical binding — **never** from caller-chosen `ref_id`.
- **3-state capability semantics (`true | false | unknown`) separating availability, requirement, and prohibition:**

| `C26` Field (`cloud-environments.json`) | `commercial` | `usgov` | Semantic Class | `evidence.py` Key / Rule |
|---|---|---|---|---|
| `capabilities.win365Supported` *(new additive)* | `true` | `true` | Availability | `win365Supported`; `unknown` blocks dependent writes. |
| `capabilities.win365RequiresAnc` *(new additive)* | `false` | `false` | Requirement | `win365RequiresAnc`; `unknown` **never** defaults to `false` (blocks writes needing ANC-free assumption). |
| `capabilities.win365Frontline` | `true` | `true` | Availability | `win365Frontline` (Dedicated mode); `unknown` blocks dependent writes. |
| `capabilities.win365FrontlineShared` *(optional)* | `true` | `false` | Availability | `win365FrontlineShared` (Shared mode, Global Cloud only); `false`, `unknown`, or missing fails closed. |
| `capabilities.entraKerberosAzureFiles` | `true` | `true` | Availability | New gate check; `unknown` blocks dependent writes. |
| `armEndpoint` | `https://management.azure.com` | `https://management.usgovcloudapi.net` | Endpoint | `resourceManager` (exact string). |
| `entraEnvironment` | `Global` | `USGov` | Environment | `mgGraphEnvironment` (exact string). |
| `logAnalyticsApiHost` | `api.loganalytics.io` | `api.loganalytics.us` | Host | `logAnalyticsEndpoint` (`https://` + host). |
| `storageEndpointSuffix` | `core.windows.net` | `core.usgovcloudapi.net` | Suffix *(not URL)* | Preserved as `storageEndpointSuffix`; service URLs constructed from validated `(account, service, suffix)`. |
| Missing `plan.cloud` | — | — | Required | **Fail closed:** reject plans missing `cloud`. |

### 4.2 Claim Envelope, Shared Grammar & Resource Bounds
- **Resource bounds (deterministic rejection on excess):** max `25` atomic claims per turn, max `10` `sot_citations` per claim, max `64 KB` input JSON payload, max JSON nesting depth `8`, max `32 KB` rendered output.
- **One versioned shared `sot_citations` regex grammar** (full-string match; verified by a corpus round-trip CI test proving every existing `avd-assess` ID passes; invalid tokens replaced with `<invalid-id>` before logging):
  - Reference claim: `^ref:[a-z0-9][a-z0-9-]{0,63}#[A-Za-z0-9][A-Za-z0-9.:-]{0,63}$` *(supports 1+ char slugs)*
  - Observation: `^obs:[a-z0-9][a-z0-9-]{0,63}$`
  - Gap: `^gap:[a-z0-9][a-z0-9-]{0,63}$`
  - C26 capability: `^c26:(commercial|usgov)\.[A-Za-z0-9]{1,64}$`
- **Atomic proposition envelope** (backward compatible with `claim_check.py`'s tool-measurement format; **free-form `claim` prose is excluded from trusted SOT output**):
  - `claim_type`: `estate_measurement | sot_citation | negative_claim | assumption`
  - `consequence`: `advisory | write_precondition | blocking`
  - `cloud`: `commercial | usgov` (**injected by runtime estate context**, never from prompt text)
  - `sot_citations`: `string[]` (at most **one** `c26:` token per atomic claim, matching `c26_assertion` 1-to-1)
  - `c26_assertion`: `{cloud, capability, asserted_bool}` | `null` *(required iff `sot_citations` contains a `c26:` token; no caller-supplied `ref_id`)*

### 4.3 Deterministic Verification Kernel (`zero external calls; zero incremental model spend`)
- **Four distinct terminal statuses:**
  - `supported`: reserved strictly for verified estate tool measurements (`claim_check.py`) or canonically matched `C26` predicates.
  - `citation_verified`: verbatim-rendered pinned SOT evidence (`ref.says`, `obs.observed`, `url`/`pin`) — explicitly **not** asserting unrestricted semantic equivalence or relevance to free-form questions.
  - `unsupported`: hard rule failure or polarity/standing mismatch.
  - `unchecked`: unverified, drifted, stale, unmapped cloud, or unbacked negative claim.
- **Deterministic verdict precedence (independent of citation order):** **`unsupported > unchecked > citation_verified / supported`**. All applicable reason codes (from a closed enum) are collected in canonical sorted order.
- **Checks evaluated on every atomic proposition:**
  1. **Bundle integrity:** SHA-256 check of `fact-register.json`, `index.json`, `map.json`, and `cloud-environments.json` via `verify_pins()` (mismatch -> `unsupported: sot-bundle-hash-mismatch`).
  2. **Syntax, resolution & deprecation:** Full-string regex + lookup in vendored files (failure -> `unsupported: unknown-sot-ref`). Empty `sot_citations` on `sot_citation` / `negative_claim` -> `unsupported: uncited-sot-claim`. Deprecated IDs emit `deprecated-sot-ref` (`replacedBy` pointer) and remain subject to Gate 6 freshness scanning (deprecation is never a freshness exemption).
  3. **Unconditional `C26` polarity & canonical binding:** Whenever `c26_assertion` is present, **unconditionally** assert `estate.cloud == c26_assertion.cloud == cited_c26_cloud`, capability exists, canonical state is not `unknown` (`unknown` -> `unchecked: c26-unknown`), and `canonical_bool == asserted_bool` (either mismatch direction -> `unsupported: c26-polarity-mismatch`). Resolve authoritative `ref_ids[]` from the canonical §4.1 binding map.
  4. **Observation discovery & attachment (cloud-scoped):** From every resolved parent `ref:` (direct and via canonical `C26` bindings), discover all non-deprecated `obs:` records whose resolved `clouds` (§3.2) includes estate `cloud` and whose `verdict` is in `("disagrees", "extends")`. **Deterministically auto-attach and render the complete discovered set** (explicit `obs:` citation by the caller is required for `disagrees` claims attempting an unqualified assertion -> `unsupported: overridden-by-disagrees-obs`; `extends` always renders `ref.says` AND `obs.observed` verbatim side-by-side).
  5. **Per-proposition standing:** Evaluated against the **authoritative evidence of that atomic proposition only** — unrelated higher-standing citations cannot elevate a `prior`, `gap:`, or `assumption` into `write_precondition`/`blocking` (`unsupported: standing-violation`).
  6. **Fail-closed cloud scope:** Using §3.2's single normative resolver, if estate `cloud` is not in resolved `clouds` -> `unchecked: cloud-unverified`.
  7. **Offline freshness, drift & negative-claim rules:** Missing/stale/unattested/incomplete/retired-commit/skewed `pin-status.json` -> `unchecked: pin-status-unavailable`; status `drifted` -> `unchecked: drifted-pin-unverified`; status `unavailable` -> `unchecked: pin-check-unavailable` (carrying enumerated `failureCategory`); `negative_claim` without a canonically bound `C26` `false` value -> `unchecked: negative-claim-unverified`.
  8. **Canonical verbatim rendering:** Unmapped prose citations render strictly as *retrieved pinned evidence* (`citation_verified`) from `index.json` (`ref.says`, linked `obs.observed`, optional validated `sourceUrl` + `sourceType`, `pin`, standing caveats) — free-form `claim` prose is **dropped** from trusted SOT output.

### 4.4 Verbatim Structured Merge, Zero Retries & Per-Sink Output Contracts
- Step 4 assigns **server-generated unique `claimId`s**.
- Coordinator returns typed blocks referencing Step 4 IDs:
  - **`claim_summary`:** Rendered **verbatim** by code from canonical records (`citation_verified` / `supported` only; standing caveats attached).
  - **`transition`:** Max `2` blocks, reviewed **semantically neutral structural headings only** (no causal/recommendation connectors, no free-form parameters).
  - **`unsupported`** and **`unchecked`:** Disjoint, explicitly separated blocks carrying optional validated `sourceUrl` + `sourceType` (explicit `"No approved source URL available"` message when absent).
- **Exact disjoint coverage & zero model retries (`$0` path):** Code verifies every Step 4 verdict ID appears **exactly once** under its original classification. On any omission, duplicate, reclassification, disallowed transition, or malformed JSON, **immediately invoke total deterministic fallback** directly from Step 4 `ClaimVerdict[]` (**zero coordinator retry model calls**).
- **Per-sink output contracts (final rendering boundary):**
  - **Chat / UI blocks (`avd-buddy`):** Plain text only, auto-rich-text disabled, max lengths enforced, control/ANSI/BiDi chars stripped, links restricted to validated `https://` allowlisted URLs.
  - **Approval cards:** Fixed layout, plain-text escaped warnings for `unsupported`, `unchecked`, `c26-unknown`, or `deprecated-sot-ref` (`write_precondition`/`blocking`), max lengths enforced.
  - **Logs & CLI/terminal:** Single-line escaped strings, ANSI/control/BiDi stripped, closed reason-code enum only.

### 4.5 Write Path (§5), `C9` & Public Export Contract
- §4a claim checks never approve, refuse, or edit a plan; `governance §2.1` enforces 3-state `C26` capability checks directly (blocking dependent writes on `false` or `unknown`).
- **Closed public export contract for drift/gap signals:** Only identifiers confirmed present in the public `avd-assess` corpus + enumerated closed public reason codes may be exported to `avd-second-brain` `C8`/`C7` or human-redacted `avd-assess` issues. Exporting estate `cloud` IDs, arbitrary diagnostic text, runtime context, customer-activity timestamps, or raw tool outputs is prohibited. Zero autonomous cross-repo PRs.

---

## 5. Epistemic Model & Deterministic Verification Gates

| Layer | Formal Mechanism | What It Guarantees | What It Cannot Prove |
|---|---|---|---|
| **Deductive & cryptographic (`verify_sot_claims.py` + `avd-assess` CI)** | SHA-256 hash equality (`PINS.json`); versioned regex grammar; 3-state `C26` equality; complete per-ref `pin-status.json` coverage; cloud-scoped `obs.clouds ⊆ parent ref.clouds`; canonical verbatim rendering. | **Deterministic and reproducible for explicitly implemented predicates, conditional on trusted inputs, correct implementation, and pinned contract semantics.** | No semantic-entailment guarantee, citation-relevance guarantee, or real-world validity if upstream changed between sweeps. |
| **Empirical validation (`avd-assess` `C25` corpus)** | Independent run-level analysis (distinct `runRecordRef` + `rawArtifactSha256`, `n >= 5` for `replicated`); Welch's `t` + Welch-Satterthwaite `df`, 2,000-resample bootstrap 95% CI on median difference, Hedges' `g`, Cliff's `delta`; Popperian falsification (`gaps/gold-standards.md`). | Bounded sampling error across replicated runs; falsifiable by one evidenced `disagrees` obs. | Unmeasured workloads or future platform changes. |

### Required Deterministic CI Fixtures (100% Pass, Zero External Calls)
- `PINS.json` hash mismatch; trusted ingestion store rejecting unverified caller-supplied digests.
- `claims[].kind` enforced in `tests/check_contracts.py` (`v1` unchanged); strict-consumer compatibility test against emitted `index.json` with `clouds`/`anchor`.
- Corpus round-trip test proving every existing `avd-assess` ID passes the shared `sot_citations` regex grammar; boundary tests for resource limits (§4.2).
- `clouds` resolver & schema tests: claim override, ref inheritance, presence-based (not truthiness) fallback, `[]`/`null` rejected, `obs.clouds ⊆ parent ref.clouds`.
- Unconditional `C26` polarity mismatch (both directions, matching & mismatched cloud), canonical `(cloud, capability) -> ref_ids[]` binding, 1-to-1 `c26:` cardinality, and 3-state `unknown` blocking dependent writes (`win365RequiresAnc`).
- Observation discovery/attachment (`disagrees` blocks unqualified assertion; `extends` emits both verbatim); per-proposition standing (unrelated `published` citation cannot elevate `prior`/`gap`).
- Complete per-ref `pin-status.json` coverage (missing key, mismatched `eligibleRefCount`, unscanned deprecated ref -> `unchecked`, `pin-check-unavailable` with `failureCategory`, deduplicated `(url, pin)` sweep).
- Outbound HTTP/SSRF rejections (non-allowlisted repo, `/answers/`, `..`, IMDS `169.254.169.254`, off-allowlist redirect); Layer A Job 2 rejecting malformed Job 1 JSON.
- Verdict precedence (`unsupported > unchecked > citation_verified/supported`) order-independence; disjoint merge coverage catching omitted `unsupported` AND `unchecked`, duplicates, reclassification, and immediate fallback (`0` retries).
- Per-sink escaping fixtures (ANSI/BiDi/control chars, unvalidated links, truncation).

---

## 6. Phased Delivery & Release Cost-Verification Checklist

| Phase | Repo(s) | Deliverable | Gate / Dependency |
|---|---|---|---|
| **Phase 1 — Oracle Hardening & Portable Verifier** | `avd-assess` | §3.1 `kind` check, §3.2 `clouds` + subset rule + strict-consumer compatibility check, §3.3 `anchor` + centralized outbound HTTP policy + two-job Layer A CI + required maintainer approval, §3.4 `pin-status.schema.json` + complete per-ref map + split `check_pins.py` failures + `(url, pin)` dedup + bounded release-zip scan + Pages pruning + trusted ingestion wrapper, §4.1 additive `C26` `win365Supported`/`win365RequiresAnc` + canonical binding map + pure-stdlib `tools/verify_sot_claims.py`, plain-English validation-math note, §5 fixtures. | **Shipped** in [`avd-assess v4.7.0`](https://github.com/avd-ops/avd-assess/releases/tag/v4.7.0) (PRs `#150`, `#151`, `#153`, `#156`, `#159`). |
| **Phase 2 — `avd-swarm` Offline Integration** | `avd-swarm` + paired `avd-second-brain` PR | §4.1 `PINS.json` + pure-stdlib `verify_pins()` + `evidence.py` 3-state `C26` fixes, §4.2 envelope/grammar/bounds, §4.3 kernel (`citation_verified` vs. `supported`), §4.4 verbatim merge + zero-retry fallback + per-sink escaping, §4.5 `C26` write-gate + closed public export contract, §5 fixtures. | **Merged** in [`avd-second-brain#236`](https://github.com/avd-ops/avd-second-brain/pull/236) and [`avd-swarm#219`](https://github.com/avd-ops/avd-swarm/pull/219). |

**Release cost-verification checklist (reconfirm on pricing or visibility changes):**
- [x] Confirm repo visibility and eligible free standard GitHub-hosted runner allowance — `avd-ops/avd-assess` verified `PUBLIC` (2026-12-22).
- [x] Confirm GitHub artifact-attestation & Pages entitlement and `gh >= 2.50` for connected acquisition — GitHub Pages active (`build_type: workflow`, `https_enforced: true`), local `gh 2.94.0`, and `gh attestation verify` passed (`exit 0`, SLSA provenance `v1`) on `pins.yml` run [`51213279435`](https://github.com/avd-ops/avd-assess/actions/runs/51213279435).
- [x] Record measured weekly `pins.yml` duration, unique `(url, pin)` count, release-zip bytes transferred, and Pages rolling size (`<= 3 × 512 KB`) — run [`51213279435`](https://github.com/avd-ops/avd-assess/actions/runs/51213279435) (2026-12-23 UTC): total `30m 26s` (`analyze` `29m 55s` due to `--archive` Wayback lookups across `264` unarchived refs yielding `75` `auxFailures`, `attest-pin-status` `10s`, `report-and-propose` `13s`); `eligibleRefCount: 294`, `sweepStats: { uniqueChecked: 289, totalSlots: 294 }`; status breakdown `ok: 283`, `drifted: 6` (Learn), `unavailable: 5` (`refFailures: 5`, `unavailable_source`); `pin-status/<commit>.json` size `17,382` bytes (`17.0 KB`, `~3.3%` of `512 KB` single-file cap; `~51 KB` est. for 3 rolling files); release-zip bytes transferred `0` (`unpinnedIds == 0`, expansion skipped). *(Follow-up optimization candidate: separate or bound Wayback `--archive` checks from `pins.yml`'s `analyze` job so weekly pin-drift runtime stays near ~4 minutes.)*

---

## 7. Explicit Non-Goals & Deferred Opt-In Future

- **Paid runtime Tier 3 LLM entailment & live Learn fallback:** Excluded from this spec. Any future opt-in requires a separate spec, explicit `go batch <id> $<total>` approval, ref-keyed `live_sot` map, conservative serialized-request token bounds, transactional integer-currency `Ledger` with timeout reconciliation, exact `shield.py` stride (`advance = 900`, `overlap = 100` separate) covering *all* shielded inputs under subscription-wide `5,000`/mo F0 limits, location-aware purge polling, split `azure-openai` adapter, exact `<= 72/80` Clopper–Pearson threshold (with joint family-wise α across all 5 tests), Fréchet lower bound `max(0, e_1 + e_2 - 1)`, full-question smoke review, blinded natural-holdout sampling, and `5`-run calendar-month budgeting.
- **Cedar/Z3 formal solvers, `goldStandards` typed predicates across `1,121` claims, and local ONNX NLI models:** Deferred.
- **Autonomous pin bumps, Actions LLM PR checks, or cross-repo `avd-swarm-improve` PRs:** Explicitly excluded.
- **DoD (IL5), classified, China, and cross-cloud hybrid profiles:** Out of scope until `C26` expands beyond `commercial` and `usgov`.
