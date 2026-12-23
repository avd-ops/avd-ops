# Deterministic Design Interrogation Engine Specification

- **Status:** Draft specification (governing ADR: [0062](knowledge/decisions/0062-deterministic-design-interrogation-engine.md); extends [ADR 0061](knowledge/decisions/0061-scoped-design-analysis-methodology-and-constraint-engine.md))
- **Date:** `2026-12-23`
- **Extends:** [design-analysis-methodology-spec.md](design-analysis-methodology-spec.md) (`ADR 0061`) and `ADR 0059` (formal validation math & reproducibility)
- **Applies to:** `avd-assess` (schemas, `interrogation-questions.yaml`, `interrogation-aggregates.yaml`, pack builder, pure-stdlib Python engine, CI gates), `avd-current-state` (Stage 3 `C11` pre-loading & `C19` consumer), `avd-ops.app/assess/` (browser-static ES module UI), `avd-landing-zone` (`C29` execution lane), and `avd-benchmark` (live `C25` runs)

> Personal project, not for production, as is, not affiliated with the author's employer,
> Liquidware, ServiceNow or Microsoft. All schemas, limits, and rules below are implementation
> inputs shipped strictly through versioned pull requests. Quantitative thresholds marked
> `standing: prior` remain provisional until empirically validated.

---

## 1. Scope Boundary, Hard Invariants, and Explicit Cuts

This specification defines the **zero-LLM interactive interrogation engine** that captures unobservable stakeholder intent for [ADR 0061](knowledge/decisions/0061-scoped-design-analysis-methodology-and-constraint-engine.md) Stage 3 (`avd-assess`) and compiles brownfield cohorts into Migration Factory wave inputs (`C28 -> C29`).

### 1.1 Consumes vs. adds (additive, zero breaking churn on `v1`)

| Layer | Consumes (existing / `ADR 0061`) | Adds (this specification) |
|---|---|---|
| **Rule & prior data** | `avd-assess` `constraints.yaml` (`avd-assess-constraints/v1`, `arity <= 3`, `op: eq\|ne\|in\|gt\|gte\|lt\|lte`), `use-cases.yaml` | Additive `interrogation-questions.yaml` (`avd-assess-interrogation-questions/v1`) and `interrogation-aggregates.yaml` (`avd-assess-interrogation-aggregates/v1`: `constraintKind: global-aggregate`, `retailRateSnapshot`) |
| **Packaging** | `avd-assess` release pins (`PINS.json`) | Compiled `interrogation-pack.json` with **external** build-pinned `interrogation-pack.sha256` (verified before parsing) |
| **Runtime state** | `C11` (`est-*`/`sub-*`/`hp-*`, `isolationEdges`, `subscribedSkus`), `C28`, optional `C25` | External bootstrap `preflight` + local-only `avd-interrogation-session/v1` (split `observed`/`declared` slots, exact counts, `>= 128-bit` CSPRNG salt, `R_retired`, `A_soft`) |
| **Solver core** | Deterministic rule evaluation | Fixed-point bounded-arity GAC filter (exact fallback `> 256`), **tri-state existential `Sat()` (`SAT \| UNSAT \| UNKNOWN`)**, Strong Kleene `K3` blocker pass, `QuickXPlain` (MUS), priority `FastDiag` (MCS), joint multi-var replacement verifier, `sigma`-bifurcation + joint estate check |
| **Outputs** | `C19` (`avd-intake/v1` / future `v2`), `C21` `trackFingerprint`, `C29` (`avd-wave-plan/v1`) | Normative JSON Schemas (`interrogation-questions`, `interrogation-pack`, `interrogation-bundle`) + runtime-redacted, RFC 8785 JCS canonicalized bundles |

### 1.2 Hard invariants

1. **Zero LLM in solver, diagnosis, or scoring.** Every conflict, repair, deduction, cost outcome, and exit state executes deterministically from `interrogation-pack.json`.
2. **External bootstrap pre-flight assertion (before file selection or LLM init).** Operators declare `(cloud, isolationClass, offline)` in a separate CLI flag or bootstrap prompt **before** opening any session/`C28` file or initializing an optional LLM wrapper (fail closed on `unknown`/`null`). In a user-controlled browser, pre-flight is an **operator assertion**, not cryptographic enforcement against a compromised host.
3. **Disclosure-risk reduction (no overstated "zero-PII" claim).** Exact headcounts, `evidenceSaltHex`, quotes, `quoteSpan`, `groupIds`, `sourcePoolId`, `approverRole`, `approvedOn`, and app names stay strictly inside local private `avd-interrogation-session/v1` files. All exported IDs match `^(est|sub|hp|st)-[0-9a-z]{4,12}$`. Regexes and strict schemas reduce disclosure risk—they are **not** a mathematical zero-PII proof.
4. **`observed-c11` immutability.** In Mode A, `C11` facts enter `B_bg` (immutable, never retracted by `FastDiag`). Declared (`C19`) intents occupy a separate slot so observed-vs-declared diffs are always representable.
5. **No silent `unknown` coercion & priors stay in `C_soft`.** Repairs never assign `unknown`/`undecided`. Every `standing: prior` ceiling lives strictly in `class: tension` (`C_soft`), never `infeasible`/`ineligible`.
6. **No automatic upstream KB mutation.** Post-wave `C30` recalibration updates only per-engagement `C29` stamps (`affectedStamps`, `affectedTargetPools`).

### 1.3 Explicit cuts

- **No `#P`-complete exact subspace counting** (`#CSP`) for question selection.
- **No Secret / Top Secret (IL6) or disconnected/air-gapped AVD ingestion** in the public browser portal (`unsupported-environment`).
- **No hardcoded GPU performance-density ratios** prior to `C25` evidence (only the published NVIDIA GRID 25-user entitlement limit is `ineligible`).
- **No bundled LLM credentials** inside `avd-ops.app/assess/`, and no unconfirmed LLM writes into `C_user`.

---

## 2. Declarative Schemas and Contracts

### 2.1 Existing `constraints.yaml` (`v1`) + additive `interrogation-aggregates.yaml`

Local finite-domain rules remain untouched in `avd-assess/constraints.yaml` (`schema: avd-assess-constraints/v1`, `arity 1..3`, operators `eq | ne | in | gt | gte | lt | lte`, field names matching `ADR 0061`, e.g., `poolType: pooled`, `hostAgent: sse-ztna-client`, `licenseSku: m365-f3`, `desktopOfficeDeployed: true`, `identityLane: entra-only`, `legacyAuthRequired: ad-ds-ntlm-ldap`).

Global aggregate rules and retail pricing snapshots live in additive `avd-assess/interrogation-aggregates.yaml` (`schema: avd-assess-interrogation-aggregates/v1`):

- `constraintKind: global-aggregate` omits local `arity` because `jointAggregator` spans an arbitrary number of cohorts.
- Tier-conditional storage account limits use explicit `where` filters matching `st.mediaTier`:
  - `ssd`: `102,400` IOPS / `10,340 MiB/s` max (Provisioned v2 SSD)
  - `hdd`: `50,000` IOPS / `5,120 MiB/s` max (Provisioned v2 HDD)
- Top-level `standing: prior` marks heuristic `tension` ceilings (`pool-host-ceiling <= 150`, `pool-session-ceiling <= 2,500`, `stamp-host-ceiling <= 400`, `stamp-user-ceiling <= 5,000`, `pooled-split-floor-penalty`, `pooled-to-personal-cost-jump`).
- `retailRateSnapshot` stores region, redundancy, `retrievedOn`, `freshnessDays: 30`, `dutyCycle`, rates (explicitly `null` when unpopulated), and `missingOrStaleRatePolicy: return-unknown`.

### 2.2 Canonical `expr` AST & `interrogation-questions.yaml`

Both question activation guards (`guard`) and aggregate filters (`where`) share one canonical `expr` AST with strict YAML/JSON Booleans (`true`/`false`):

- Leaf comparison: `{ field: "<name>", op: eq|ne|in|gt|gte|lt|lte, value: <typed scalar or list> }`
- Distinct epistemic predicates:
  - `{ field: "<name>", op: is_absent }` — variable was never supplied (`null` and no epistemic tag)
  - `{ field: "<name>", op: is_unknown }` — `provenance == unknown` (unobserved empirical/technical fact)
  - `{ field: "<name>", op: is_undecided }` — `provenance == undecided` (deferred governance choice)
  - `{ field: "<name>", op: is_unset }` — convenience alias for `any(is_absent, is_unknown, is_undecided)`
- Boolean combinators: `{ all: [...] }`, `{ any: [...] }`, `{ not: <expr> }`, `{ implies: [<antecedent>, <consequent>] }`

Each question in `interrogation-questions.yaml` carries `id`, `scope`, `tier` (`triage | core | deep`), `loadBearing` (`bool`), `binds[]`, jargon-free `prompt`, `disambiguationNote`, `guard`, optional `breakProbe` (`predicateId`, `supportsSubsetSplit`, `hardBreak`, `subsetPrompt`), `options[]` (`id`, `label`, `sets`, `epistemicMeta`), and verified `claims[]`.

### 2.3 Local private session state (`avd-interrogation-session/v1`)

Strictly local-only (never exported or committed):

- `recordedBootstrapPreflight`: captured **externally** before opening any session file or initializing an optional LLM wrapper (`cloud`, `isolationClass`, `offline`).
- `evidenceSaltHex`: freshly generated `>= 128-bit` CSPRNG salt per session (stored locally only).
  - Exact `evidenceHash` construction (local non-repudiation & cross-export drift detection only): `evidenceHash = "sha256:" + HEX(SHA-256(evidenceSaltHex + ":" + canonicalLocalNoteUtf8))`. Remote consumers cannot verify note content without the stripped salt.
- `cohortTree[].assignments`: split slots `{ "observed": { "value": ..., "source": "c11" } | null, "declared": { "value": ..., "provenance": "confirmed|prior|gac-deduced|llm-proposed|unknown|undecided", "citedRules": [...] } | null }`.
- `retiredAssignments[]` (`R_retired`), `resolvedConflicts[]` (`mus`, `mcs`, `chosenReplacement`, `ruleIds`), `softAcknowledgments[]` (`A_soft` with conditional `compensatingControlClass`), and `loopCounters` (`repairCount`, `leafCohortCount`, `satElapsedMs`, `status`).

### 2.4 Normative export contracts & residual disclosure model

All exports validate against `additionalProperties: false` Draft 2020-12 JSON Schemas and run runtime redaction before output. Stable pseudonyms (`^(est|sub|hp|st)-[0-9a-z]{4,12}$`) and deterministic `trackFingerprint` hashes (`SHA-256(JCS({"resolvedScopeVectors": sorted, "activeWaivers": sorted}))`) are **potentially correlatable** across repeated exports from the same estate; rotate pseudonym keys when unlinkability is required. **Small cohorts (`< 10` users) are suppressed from detailed emission across all export paths** (emitting only an estate-level suppressed-cohort count).

| Export Artifact | Permitted Fields | Explicitly Stripped (All Exports) |
|---|---|---|
| **Mode A: `C19` (`avd-intake/v1` / future `v2`)** | Pseudonyms, DAM `§3` intent enums, interrogation intent fields, `useCases[]` IDs, closed-enum waivers + `evidenceHash`, `sampleBand` (`10-25`, `26-100`, `100+`; `<10` suppressed) | Exact headcounts, `evidenceSaltHex`, `approverRole`, `approvedOn`, `quoteSpan`, LLM proposals, `sourcePoolId`, `groupIds`, free text, app names, domains, IPs, emails, UUIDs, Azure resource IDs |
| **Mode A: `C21` Rollup Mapping** | Maps `cohortTree` leaves onto `designScopes[]` (`est-*`/`sub-*`/`hp-*`), DAM `§4.1` outcomes (`blocked`/`conditional`/`unresolved`/`allowed`), DAM `§5.1` 4-state N/A, canonical `trackFingerprint` | Same stripped list |
| **Mode B: Provisional `C29` (`avd-wave-plan/v1`)** | Banded cohort sizes (`<10` suppressed), Gate 1-3 classifications, stamp topology, `provisional: true` coarse sizing bands, `wave-00` formula output | Same stripped list |
| **`interrogation-bundle` (`avd-interrogation-bundle/v1`)** | Decision Register, Conflict Log (MUS, MCS, replacement, `reasonCode`), Discovery Blocker Register (`unknown` vs. `undecided`), coarse cost outcome (`positive \| non-positive \| unknown`), `ruleSetSha256`, `trackFingerprint` | Same stripped list |

---

## 3. Deterministic Engine Algorithms and State Machine

### 3.1 Pure Strong Kleene `K3` evaluator & rule-class semantics

- Standard domains `D_std(v)` never hold meta-states.
- Both `unknown` and `undecided` map to Kleene `U` during blocker enumeration while preserving their original tag (`unknown` vs. `undecided`) in diagnostics.
- Relational operators (`eq`, `ne`, `in`, `gt`, `gte`, `lt`, `lte`) are **strict** (return `U` on any `U` operand). Only `is_absent`, `is_unknown`, `is_undecided`, and `is_unset` return `T`/`F` on meta-states.
- Boolean connectives follow pure **Strong Kleene `K3`**: `NOT(U)=U`, `AND(F,U)=F`, `AND(T,U)=U`, `OR(T,U)=T`, `OR(F,U)=U`, `IMPLIES(F,U)=T`, `IMPLIES(T,U)=U`, `IMPLIES(U,T)=T`.
- Distinct `T/F/U` handling by rule class:
  - *Hard rules (`infeasible`/`ineligible`):* conflict detection uses **tri-state existential `Sat()`**. After `Sat() == SAT`, any hard rule evaluating locally to `U` emits a Discovery Blocker (`unresolved`) when referenced by a load-bearing variable.
  - *Soft rules (`tension`):* `T -> conditional` (requires `A_soft` sign-off); `U -> unresolved` (Discovery Blocker if load-bearing); `F -> allowed`.
- **Formal `load-bearing` definition:** Variable `v` is load-bearing iff (a) `interrogation-questions.yaml` sets `loadBearing: true`, OR (b) `v` appears in an active `infeasible`/`ineligible` rule, OR (c) `v` drives a `breakProbe` or Gate 1-3 routing decision.

### 3.2 Fixed-point GAC filter, tri-state existential `Sat()` oracle, and joint estate pass

- **Fixed-point GAC (`prune_domains`):** Iterates local rules (`arity <= 3`, Cartesian product `<= 256`) in sorted `rule.id` order, **repeating full passes until a fixed point is reached (zero domain changes across an entire pass)**. Singleton reductions set `provenance: gac-deduced` with deterministic `citedRules[]`.
- **Meta-state semantics in `Sat()`:** Variables holding `unknown`, `undecided`, or `absent` are **unconstrained over their full standard domain `D_std(v)`** (existentially quantified). `observed-c11` facts are pinned into immutable `B_bg` (initial pre-check verifies `Sat(B_bg + C11)`).
- **Exact fallback & tri-state oracle return (`SAT | UNSAT | UNKNOWN`):** `exists_completion` **always** evaluates every local rule in `B_bg` (including numeric bounds and rules skipped by GAC's `> 256` cap). It tracks both **`maxSatTimePerCallMs` (`2000`)** and global **`totalSatBudgetMs` (`15000`)**:
  - **`SAT`** (with concrete witness completion)
  - **`UNSAT`** (proven no completion exists — **only `UNSAT` invokes `QuickXPlain`/`FastDiag`**)
  - **`UNKNOWN`** (per-call or global budget exhausted — **immediately propagates up and exits as `incomplete`**, never coerced to `false`/`UNSAT`)
- **Joint estate pass (`check_joint_estate`):** Runs after every leaf solve and `sigma` split over all `constraintKind: global-aggregate` rules (pool/stamp caps, tier-conditional SSD/HDD storage account IOPS & throughput caps, external subscription isolation, `C11` `isolationEdges`).

### 3.3 `QuickXPlain` (MUS), priority `FastDiag` (MCS), and joint replacement verification

- **Exact priority ordering:** Pass flat list `c_ordered = C_prior + C_confirmed` (`observed-c11` excluded — pinned in `B_bg`). In `FastDiag`, **head elements (`C_prior`) are preferred for retraction; tail elements (`C_confirmed`) are protected whenever possible.**
  - *Example:* `c_ordered = [desktopOfficeDeployed=true (prior), licenseSku=m365-f3 (confirmed)]` violates `f3-desktop-apps` -> `FastDiag` returns `MCS = [desktopOfficeDeployed=true]`, preserving `licenseSku=m365-f3`.
- **`quick_xplain(B_bg, c_ordered)` -> MUS**; **`fast_diag(c_ordered, B_bg)` -> MCS** (invoked **only** when `Sat()` returns `UNSAT`; internal `UNKNOWN` aborts immediately to `incomplete`).
- **Joint multi-variable replacement (`propose_replacement_repairs`):** Single retracted variable tests `val in D_std(v)` excluding `R_retired`; multiple retracted variables test **joint tuples** across the Cartesian product (`<= 256` tuples, deterministic lexicographic tie-break). If all candidates return `UNSAT`, transition deterministically to **`blocked`**.
- **`R_retired` inheritance on `sigma`-split:** Inherit **all** parent retirements onto `cohort_base`; inherit **only `est-*`/`sub-*` split-invariant retirements** onto `cohort_exc` (clearing `hp-*` pool-specific retirements).

### 3.4 Active question ordering

Skip variables already `observed-c11`, `confirmed`, or `gac-deduced`. Keep only eligible questions where `guard != F`. Score deterministically:
- Default **`active-info-gain`**: `(-active_constraint_degree, -len(D[v]), q.id)`
- Optional **`active-mrv`**: `(-active_constraint_degree, +len(D[v]), q.id)`

### 3.5 Persona bifurcation (`sigma`), explicit cost formulas, and three-valued cost guard

Break-probe rules for proper subset `U_sub`:
- `1 <= |U_sub| < 10` with **hard break**: isolate into Personal exception pool (evaluates `pooled-to-personal-cost-jump`) **or** log mandatory pre-migration remediation.
- `1 <= |U_sub| < 10` with **non-hard preference**: fold into nearest neighbor (`gap:use-cases`).
- `|U_sub| >= 10`: fork `(cohort_base, cohort_exc)`, mark `predicateId` consumed, propagate `R_retired`, re-run `Sat()` + `check_joint_estate()`.

**Explicit cost-guard formulas & three-valued outcome (`positive | non-positive | unknown`):**
- `deltaCompMo = (splitPooledHosts - singlePooledHosts) * d8adsV5HourlyUsd * activeHoursPerMonth + personalUsersAdded * d4adsV5ProxyHourlyUsd * activeHoursPerMonth` (full `730 hr/mo` delta if ODCR enabled).
- `deltaStorMo`:
  - *Provisioned v1 (`Premium LRS`):* `(sum(max(100, u_i * profileGib * 1.25)) - max(100, U_total * profileGib * 1.25)) * premiumFilesV1PerGibMonthlyUsd`. At `37.5 GiB/user`, `u_sub <= 2` hits the `100 GiB` floor; `u_sub >= 3` exceeds `100 GiB`. (`avd-assess/gaps/scale-and-sharding.md` amended from `1.20x` to exact `1.25x`.)
  - *Provisioned v2 (SSD/HDD):* bills all three dimensions independently using `ssdV2Per*` / `hddV2Per*` rates over `max(minGib, u*profileGib*1.25)`, `max(minIops, reqIops)`, and `max(minMibps, reqMibps)` (SSD mins `32 GiB / 3,000 IOPS / 100 MiB/s`; HDD mins `32 GiB / 500 IOPS / 60 MiB/s`).
  - *Share-placement adders:* `same-share` (`+$0`, flags `isolationEdge` if cleanroom); `new-share-in-shared-account` (share floor delta); `new-isolated-account` (share floor delta + `privateEndpointMonthlyUsd + privateDnsZoneMonthlyUsd + egress`).
  - *Personal / Hibernation / Cloud Cache:* adds `p10OsDiskMonthlyUsd` (24/7) or `p15HibernationOsDiskMonthlyUsd` (Hibernation; flags Ephemeral/ODCR incompatibility) + Cloud Cache local SSD / `2x` remote storage / egress.
- **Missing or stale rate rule:** If *any* required rate in `retailRateSnapshot` is `null` or older than `freshnessDays`, **`costGuardOutcome = unknown`** (never defaults to `0`). Both `pooled-split-floor-penalty` and `pooled-to-personal-cost-jump` fire `conditional` `tension` on **`positive` OR `unknown`**.

### 3.6 Bounded budgets & exit states

Caps: `maxLeafCohorts = 16`, `maxRepairIterations = 25`, `maxSatTimePerCallMs = 2000`, `totalSatBudgetMs = 15000`.
Exit states: `unsupported-environment` (bootstrap pre-flight Secret/IL6 or air-gapped), `blocked`, `incomplete` (budget/SAT `UNKNOWN`/cancel), `aligned-with-blockers` (load-bearing `unknown`/`undecided` `>= 1`), `aligned` (relative to pinned `ruleSetSha256`).

### 3.7 Cross-runtime architecture

```mermaid
flowchart LR
    subgraph Authoring["avd-assess (Single Source of Truth)"]
        YAML["constraints.yaml v1 + interrogation-questions.yaml + interrogation-aggregates.yaml + use-cases.yaml"]
        BUILD["CI Compiler + 13-Gate Meta-Verifier"]
        PACK["interrogation-pack.json + External Build-Pinned SHA-256"]
    end

    subgraph Runtimes["Zero-Dependency Runtimes (RFC 8785 JCS Parity)"]
        PY["Python 3 stdlib CLI (avd-assess/tools/interrogate.py)"]
        JS["Static ES Module (avd-ops.app/assess/, SRI + WebCrypto)"]
    end

    subgraph Consumers["Dual Modes & Execution Lanes"]
        MA["Mode A: avd-current-state Stage 3 -> C19 + C21"]
        MB["Mode B: Migration Factory (C28) -> Provisional C29"]
        LZ["avd-landing-zone (C29 Apply — Owner Gated)"]
    end

    YAML --> BUILD --> PACK
    PACK --> PY
    PACK --> JS
    PY --> MA
    JS --> MA
    PY --> MB
    MB -. "Approved Release" .-> LZ
```

---

## 4. Mode A and Mode B Integration Contracts

### 4.1 Mode A — `avd-assess` Stage 3 alignment

External bootstrap `preflight` executes first -> loads `C11` facts into immutable `observed` slots (`Sat(B_bg + C11)` check; `UNKNOWN` -> `incomplete`) -> interrogates only unobservable `C19` intent + break probes -> computes observed-vs-declared diff -> emits runtime-redacted `C19` + `C21` rollup vector (`trackFingerprint`).

### 4.2 Mode B — Migration Factory (`C28 -> C29 <- C30`)

Consumes `C28` (requiring `networkBandwidthMbps` and `dailyProfileChurnGib` alongside `sourcePoolId`, `groupIds`, and local profile sizes) plus optional `C25`:
- **Gate 1 (AD-to-Entra):** `Ready (EntraOnly)` (KFM cannot replace FSLogix on non-persistent pooled multi-session hosts), `Remediate First` (includes cross-SID `path-3-profile-transform`), or `Blocked (Requires AD DS)`.
- **Gate 2 (Disposition):** `in-place-upgrade` vs. `side-by-side-migrate` (requires dual-running overlap cost estimate + source teardown TTL).
- **Gate 3 (Profile Path):** `path-1-fresh-kfm` (`< 1 GiB`, fresh FSLogix on pooled hosts), `path-2-azcopy-sid-guard`, `path-3-profile-transform` (FSLogix+ODFC vs. non-FSLogix handle multipliers).
- **Gate 4 (Sharding invariants vs. provisional sizing):**
  - **Exact `wave-00` pilot formula:** `wave00Size = min(N, min(250, max(5, ceil(0.03 * N))))` (e.g., `N=3 -> 3`, `N=20 -> 5`, `N=80 -> 5`, `N=10,000 -> 250`).
  - Bulk waves `<= 250` users (`<= 1,000` only when automated rollback + multi-admin change window attested); delta-sync `<= 70%` of maintenance window (from `C28` bandwidth/churn); `metadataCachingEnabled` per region/sub (**default `false` -> conservative baseline**; `true` -> up to `35,000` SSD SMB metadata IOPS + increased handles preview); App Attach `hosts * attachedApps` handle term; 24h Azure Files scale-down lock-in & snapshot overflow disclosures.
- **Post-wave `C30` feedback:** Drift `> 15%` recalibrates only per-engagement `affectedStamps` / `affectedTargetPools` in `C29`.

---

## 5. Optional Subordinated LLM Pre-Filler Boundary (Out-of-Core)

1. **Scope & endpoint control:** Available **strictly** in the local CLI or an explicit user-configured local/ZDR endpoint (**zero** bundled API keys in `avd-ops.app/assess/`). Blocked whenever bootstrap `preflight` indicates `sovereign-usgov`, `cleanroom`, `sovereign-enclave`, `offline: true`, or `unknown`. Requires an explicit per-session token/spend cap.
2. **Pre-LLM scrubbing & operator preview:** Scrubbed text (disclosure-risk reduction, **not** a leak-free guarantee) is shown to the operator for approval before any network egress, wrapped in strict untrusted-input delimiters.
3. **Strict proposal validation:** Reject any proposal unless (a) `var` is mutable (non-`observed-c11`), (b) `proposedValue` is in `D_std(var)` (never `null`/`unknown`), and (c) `quoteSpan` is an **exact substring** of the scrubbed input.
4. **Opt-in UI (no pre-selection):** Proposals render **unselected by default** (`provenance: llm-proposed`) and enter `C_user` (`confirmed`) only upon explicit human selection. Conflict explanations use deterministic rule templates only.

---

## 6. Cross-Runtime Portability, RFC 8785 (JCS) Parity, and Browser Security (`Decision 0006`)

- **Compiler (`scripts/build_interrogation_pack.py`):** Compiles YAML sources into canonical `interrogation-pack.json` and emits an **external** `interrogation-pack.sha256` lock digest pinned inside the JS runtime at build time. (A same-origin build-pinned hash protects against transit/CDN corruption, not a compromised origin itself.)
- **Browser integrity & XSS/CSP hardening (`avd-ops.app/assess/`):**
  - Verifies fetched raw pack bytes via WebCrypto `crypto.subtle.digest('SHA-256', ...)` against the **external** build-pinned hash **before** `JSON.parse()` (fail closed).
  - Applies `<script integrity="sha384-...">` SRI on all ES module scripts.
  - Strict DOM policy: `textContent` / programmatic nodes only (**ban `innerHTML`/`insertAdjacentHTML`**); allowlist URLs (`https://learn.microsoft.com/` or relative repo paths); strict CSP (`default-src 'none'; script-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; connect-src 'self'`).
  - Volatile storage only: in-memory or user-downloaded file (**ban `localStorage`/`sessionStorage`**).
- **True RFC 8785 (JCS) canonical JSON parity:**
  - **Do NOT Unicode-normalize (NFC/NFD) strings prior to canonicalization** (RFC 8785 section 3.2.2 forbids normalization).
  - Use independently tested JCS serializers on both Python and Node.js (ECMAScript IEEE-754 number formatting, `-0 -> 0`, UTF-16 code-unit key sorting).
  - **Safe-integer guard:** Reject raw JSON integers outside `[-(2^53 - 1), +(2^53 - 1)]` (encode larger values as decimal strings).

---

## 7. Thirteen-Gate CI Meta-Verification and Runtime Matrix

Declared CI runtimes: **Python 3.12+ (stdlib)** and **Node.js LTS** (where available) with pinned UTC clock (`--now 2026-12-23T00:00:00Z`) and fixed CI test salt.

1. **Pack freshness & integrity:** Compiled `interrogation-pack.json` matches YAML sources; external `interrogation-pack.sha256` matches raw bytes.
2. **Base satisfiability & persona reachability:** `Sat(B_bg, empty) == SAT`, and every base persona in `use-cases.yaml` has a valid completion.
3. **Acyclicity, bijection & rule hygiene:** Directed `guard -> bind` graph acyclic (separate from undirected `B_bg` edges); zero unreachable/shadowed predicates or same-scope contradictions; verified `claims[]` references; rejects unknown fields/operators.
4. **Claim ledger & fixtures (static vs. clock):** Static check validates `claims[]` + executed `positiveFixture`/`negativeFixture` for every rule; separate wall-clock check warns on stale `ref:` or `retailRateSnapshot` rows.
5. **No priors in `B_bg`:** Rejects any top-level `standing: prior` rule with `class: infeasible` or `ineligible`.
6. **Adversarial, tri-state & diagnosis suite (`>= 20` cases):** Hidden `unknown`-mediated contradictions, **tri-state `UNKNOWN` timeout propagation (`-> incomplete`, never `UNSAT`)**, multi-pass GAC fixed-point chain, flat `c_ordered = C_prior + C_confirmed` priority `FastDiag`, MUS/MCS minimality, joint multi-var replacement verification (`<= 256` tuples), and `R_retired` split inheritance.
7. **Joint cross-cohort & storage tier fixtures:** Pool-compliant **`150 + 150 + 150 = 450 > 400`** asserting `conditional` `tension` on `stamp-host-ceiling`; **HDD v2 `50,000` IOPS / `5,120 MiB/s` boundary tests** (rejecting `50,001` HDD IOPS); cleanroom `isolationEdges` block test.
8. **True RFC 8785 (JCS) Python <-> Node.js parity:** Official RFC 8785 vectors (exponents, `-0`, UTF-16 key order, composed/decomposed Unicode strings, safe-integer boundary `2^53 - 1`) plus bit-identical SHA-256 parity across golden fixtures.
9. **Runtime + CI redaction & strict schema linter:** Runs `additionalProperties: false` JSON Schema validation + expanded regex redaction (all IPv4, IPv6, internal FQDNs, `DOMAIN\user`, Azure resource IDs, emails, UUIDs) on **both** CI fixtures and runtime exports across all paths incl. `<10` suppression.
10. **Immutable `observed-c11` & diff check:** Verifies `FastDiag` never retracts `observed-c11` and observed-vs-declared mismatches surface explicitly.
11. **Budget fail-closed & missing-rate cost guard:** Verifies `maxLeafCohorts`/`maxRepairIterations`/`totalSatBudgetMs` exit `incomplete`, unknown enums fail to `unresolved`, and **missing/stale `retailRateSnapshot` rates yield `costGuardOutcome = unknown` (firing `conditional` `tension`, never `0`)**.
12. **Mode B & LLM boundary tests:** Verifies Gate 1-4 transitions, **`wave-00` boundaries (`N = 3, 20, 80, 10000`)**, `C30` per-engagement drift isolation, bootstrap pre-flight sovereign/offline LLM block, exact-substring `quoteSpan` rejection, and unselected-by-default proposals.
13. **Browser security gate (`avd-ops.app/assess/`):** Verifies deployed CSP response headers, `<script integrity=...>` SRI attributes, tampered-pack rejection via WebCrypto **before** `JSON.parse()`, and static scan banning `innerHTML`, `insertAdjacentHTML`, `localStorage`, and `sessionStorage`.

---

## 8. Phased Delivery Roadmap and Repo Lane Ownership

| Phase | Repo Lane | Deliverable | Spend & Approval Gate |
|---|---|---|---|
| **Phase 1 — Spec & ADR** | `avd-ops` | `docs/deterministic-design-interrogation-spec.md` + [ADR 0062](knowledge/decisions/0062-deterministic-design-interrogation-engine.md) | `$0.00` (PR review) |
| **Phase 2 — Schemas, Pack & Python Core** | `avd-assess` | Additive JSON Schemas (`interrogation-questions`, `interrogation-pack`, `interrogation-bundle`), `interrogation-questions.yaml`, `interrogation-aggregates.yaml`, `scripts/build_interrogation_pack.py`, `tools/interrogate.py`, `tests/check_interrogation.py`, amend `gaps/scale-and-sharding.md` (`1.25x`) | `$0.00` (offline CI) |
| **Phase 3 — Mode A & Browser UI** | `avd-current-state` + `avd-ops.app/assess/` | Pre-load `C11` immutable slots, wire `C19` / `C21`, ship SRI/WebCrypto ES module UI + Gate 13 | `$0.00` (static hosting; optional CLI LLM requires explicit user token cap) |
| **Phase 4A — Offline Mode B Compiler** | `avd-assess` | `C28 -> C29 <- C30` CLI compiler (zero live cloud calls) | `$0.00` |
| **Phase 4B — Live `C25` Calibration** | `avd-benchmark` | Empirical trials replacing `standing: prior` sizing estimates | Full sandbox gate: Mode 0 quota/pricing + `1.5x` worst-case + `72h T+3d` cap + human-typed `go batch <id> $<total>` + human-signed `approval.json` (batch SHA-256) + `maxRetries <= 2` + post-run teardown check |
| **Phase 4C — Target Deployment** | `avd-landing-zone` | Executes approved `C29` wave deployments | Same owner spend & teardown gate |
