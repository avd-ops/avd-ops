# Technical Specification: Formal Validation Mathematics for `avd-assess` and `avd-ops`

Status: draft (2026-12-22; multi-lab design review panel, Round 1 3-lens red-team, and Round 3 independent external red-team revisions applied; companion to [Decision 0059](knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md)).

> Personal project, not for production, as is, not affiliated with the author's employer or Microsoft. Every cloud run uses priced sandbox batches and explicit owner approval (`go batch <id> $<total>`).

**Guarantee:** An **internally verifiable**, pure-stdlib, offline mathematical validation specification and verifier (`tools/verify_math.py`) ensuring zero arithmetic defects, zero hidden contract narrowing, zero uncalibrated statistical claims, and zero self-declared verdicts that contradict reported metrics. When redacted `sandbox`/`lab` `evidence/*.json` run-summary records are packaged inside `datapackage.json`, outsiders can independently recompute `benchmarks/corpus.json` summaries and test statistics from those summaries — raw guest/KQL telemetry remains hash-referenced outside the public bundle (for privacy and size), so end-to-end reproduction from raw telemetry is **not** claimed.

---

## 1. Purpose, Scope, Cost Qualification & Invariants

### 1.1 Scope & Single-Maintainer Discipline
This specification formalizes validation mathematics across [`avd-assess`](https://github.com/avd-ops/avd-assess) and [`avd-ops`](https://github.com/avd-ops/avd-ops) while keeping maintenance burden proportional to the project's actual data maturity (**1 `C25` pilot record, 0 `measured` observations, 0 `replicated` groups, 0 `gold` standards** at the 2026-12-22 baseline; **3 `C25` pilot records [`2` observational, `1` synthetic, `0` paired comparisons, `0` replicated], `56` observations [`0` `measured`, `0` `replicated`], `55` gaps, `324` references, `1,231` claims, and `13` gold-standards [`0` `gold`]** at the 2026-12-26 reconciled `avd-assess` `v5.4.0` / `4a4d60d6` snapshot):

- **Phase 1 (immediate — bug fixes, doc consolidation, and minimal verifier, zero breaking schema changes):** Fix verified statistical/scoring/constant-drift defects, publish `avd-assess/docs/math-spec.md` with textbook golden vectors, ship minimal pure-stdlib `tools/verify_math.py` (`--self-test` and `--corpus`), package redacted `sandbox`/`lab` `evidence/*.json` run summaries in `datapackage.json` (excluding `estate`), fix `avd-ops/scripts/digital_twin/twin.py` drifted constants, fix `assess-index.schema.json` wording (`>= 5` estates), add proposed [Decision 0059](knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md), and record a dated post-registration amendment to [docs/thesis/research-design.md](thesis/research-design.md).
- **Phase 2 (single coordinated `v2` major release under `distribution-spec.md` §6):** Batch all breaking contract changes into one deliberate `v2` bump across schemas, verifiers, and consumers (`n`, `quantileMethod`, `insufficient` verdict state, nullable `coverage`, exact counts for `sandbox`/`lab` only, `experiment.batchId`, `C17` `batchId`, `experiment.lifecycleAttestation`, `telemetryIntegrity`, `censoredLowerBound`/`stepTimeoutSec`, `primaryEndpoint`/`secondaryEndpoints` on profiles, structured YAML `predicates:` compiled into `predicates.json` with `profile.predicatesSha256`, `groups[].predicateVerdicts`, `avd_assess_bundle.py`/`AvdAssessBundle.psm1` `KNOWN` major bump, `diff_bundle.py` `if`/`then` support, and consumer `PINS.json` sequencing), migrating the single existing pilot record cleanly.
- **Explicitly deferred/cut:** `math.json` registry + `math:` fourth citation primitive, generalized expression grammar, PowerShell parity port of `verify_math.py`, bootstrap CIs at small `N`, exact-Gamma Hedges' `g`, Glass's `Delta`, Cliff's `delta` as a confirmatory gate, TOST until an equivalence claim is pre-registered, and per-estate `k`/`l`-anonymity guarantees at `N = 5` (see §2.2 and §7).

### 1.2 Cost Qualification
- Zero incremental verification-model, cloud, or API spend: `tools/verify_math.py`, `tests/check_scoring.py`, `scripts/check_evidence.py`, and `scripts/build_benchmarks.py` run 100% locally and offline using Python standard library (plus existing `pyyaml`/`jsonschema` test deps in `avd-assess` CI).
- Cloud spend for confirmatory trials separates into two distinct components (never modeled as purely linear in `N`):
  1. **Per-run marginal compute:** Session-host VM hours, driver VM hours, mock sidecar VM hours, and scoped Log Analytics ingestion for each run in the `(3 + 2 * N)` matrix (`3`-run variance pilot excluded from confirmatory inference plus `N` baseline/treatment pairs).
  2. **Per-batch fixed and stepped meters:** Deploying across `>= 3` distinct `C17` batches incurs repeated fixed/stepped minimums (`100 GiB` `Premium_ZRS` minimum share billing, `4 TiB` ANF capacity-pool minimum if tested, NAT Gateway and Private Link hourly fees, Recovery Services Vault instances/storage, and `1.5x` crash-TTL teardown ceilings).
- **Lifecycle billing assumption (`N = 6` vs. `N = 7`/`8`):** Extending runs *before* teardown inside an already-running batch adds only marginal compute (within the pre-approved `go batch` TTL envelope). However, because `avd-ops` enforces immediate post-run teardown ("Never leave the meter running"), discovering *after* teardown that an `N = 6` (`m = 1`) trial requires confirmatory secondary endpoints or a tie-resilient rerun forces spinning up **fresh ephemeral batches**, re-paying all fixed and stepped meters. Defaulting to **`N = 7` pairs** (or **`N = 8`** when a 3-endpoint family must survive one zero tie under Holm; see §3.3.3) avoids post-teardown batch duplication. Exact batch pricing stays gated by `go batch <id> $<total>` with `T+3d` Cost Management reconciliation.

### 1.3 Non-Negotiable Invariants
1. **No hidden contract narrowing.** Any newly mandatory field (`n`, `quantileMethod`, `batchId`), enum addition (`insufficient`), or type change (`coverage` nullable) MUST be expressed in JSON Schema and shipped as a SemVer MAJOR (`v2`) under `docs/distribution-spec.md` §6 — never added silently inside `scripts/check_evidence.py` where `tools/diff_bundle.py` cannot detect it.
2. **One authoritative confirmatory statistical design.** Interleaved 1-to-1 paired run-level comparisons (`experiment.pairedBaselineId`, strict bijection) use exact paired sign-flip permutation for the constant additive shift $\delta$ (exact `fractions.Fraction` arithmetic, unit-invariant) with its matched permutation-inversion confidence set. Unpaired estimators are non-primary / exploratory only and never substitute for available pairing.
3. **Independent experimental unit, ACM v1.1 maturity alignment & clean teardown.** Within-run telemetry samples (`n`) are serially autocorrelated and descriptive only. A run is the unit of analysis; aligned with ACM Artifact Review and Badging v1.1 (2020) (without implying an ACM-awarded badge) and [`avd-benchmark-v2-spec.md`](avd-benchmark-v2-spec.md), maturity separates **`repeatable`** (same team, same experimental setup), **`reproducible`** (different independent team, same experimental setup/artifacts via BYO `ExternalAttach`), and **`replicated`** (different independent team, different/independent experimental setup/implementation). Independent-team and independent-setup determinations are non-computable **maintainer PR-attestation gates** (matching `field-validated`; never inferred from local-salt SHA-256 digests in `verify_math.py`). Machine-verifiable sufficiency checks cover `>= 5` distinct `runRecordRef`s, `>= 5` distinct `rawArtifactSha256`s, **`>= 3` distinct explicit `C17` `batchId` values**, verified redacted lifecycle/spend attestation (`experiment.lifecycleAttestation`: `tornDownClean`, `residualMetersZero`, `goBatchApproved`, `tPlus3Reconciled` all `true`), and `n` plus dispersion on every distribution. Stage 0 keeps `avd-benchmark-result/v2` (`v5.x`) non-breaking and preserves `avd-ops/avd-assess` Sigstore OIDC continuity (Decisions 0008 and 0056).
4. **No self-graded verdicts or forking paths.** Verdicts are either deterministically checked against frozen, hash-pinned `predicates.json` (`agrees`, `disagrees`, `insufficient`) or explicitly tagged non-computable human judgment (`extends`). `agrees`/`disagrees` on a `gap:` claim is prohibited. Every benchmark profile pre-registers exactly one `primaryEndpoint` so `m = 1` cannot be cherry-picked post-hoc.
5. **Privacy floors stay strict.** `source: estate` records never carry exact host/session/user counts (privacy bands only: `sampleHostsBand >= "3-9"`, `sampleSessionsBand >= "10-25"`), are excluded from `datapackage.json` public `evidence/` packaging, remain quarantined offline, and are never represented as formally `k`/`l`-private at `N = 5`.
6. **Foundation purity (`avd-assess`).** Zero live Azure calls, zero network fetches in verifiers, zero model-decided outcomes, and zero third-party runtime dependencies in `tools/verify_math.py`.

---

## 2. Verified Current-State Baseline & External Panel Disposition

### 2.1 Verified Baseline (2026-12-22; Reconciled 2026-12-26)
Verified against `avd-assess` (`2d3c522`) and `avd-ops` (`origin/main` at `84a0630c`) on 2026-12-22, with reconciled snapshot counts from `standards.lock.json` (`4a4d60d6` / `v5.4.0`, 2026-12-26) noted in the reconciliation table below:

| Surface | Verified State | Key Defect Found |
|---|---|---|
| `avd-assess/observations/*.yaml` | 47 total: 24 `design` (`none`), 8 `operational` (`single`), 15 `not-yet-tested` (`none`). **0 `measured`, 0 `replicated`.** *(2026-12-26 `4a4d60d6` / `v5.4.0`: 56 total — 31 `extends`, 15 `not-yet-tested`, 9 `agrees`, 1 `disagrees`; 25 `design`, 16 `operational`, 15 `none`, 0 `measured`; 40 `none`, 16 `single`, 0 `replicated`.)* | No structured numeric validation metadata for future `measured` observations. |
| `avd-assess/gold-standards.yaml` | 13 entries: 9 `candidate`, 4 `baseline`, **0 `gold`**. *(Unchanged at `v5.4.0`.)* | Prose-only thresholds; no structured `predicates:` YAML schema. |
| `avd-assess/baselines.yaml` | Prose `rule` and `target` strings (`window`, `experience`, `utilization`, `host`, `classes`). | No structured `predicates:` YAML schema; `168h` (7-day) window applies to longitudinal observational lookbacks, not ephemeral sandbox runs. |
| `avd-assess/benchmarks/profiles.yaml` | 7 profiles, each listing 3–11 metrics without designating a `primaryEndpoint` or ordered `secondaryEndpoints`. | Allows post-hoc endpoint selection; scenario/metric IDs diverge from `avd-benchmark-v2-spec.md` §5.2. |
| `avd-assess/method.json` | 74 checks across 5 WAF pillars (`cost`: 9, `reliability`: 16, `security`: 27, `operations`: 11, `performance`: 11) and 5 control planes (`azure`: 52, `entra`: 5, `intune`: 11, `m365`: 3, `power-platform`: 3). Weights `3/2/1`, `warnFactor: 0.5`, `overall: false`. | `check_scoring.py` returns `coverage=None` (schema requires non-null `number`), `_spearman_rank()` returns `1.0` when `den == 0`, and `--sensitivity` tests only all-worst-case vector. |
| `avd-assess/benchmarks/corpus.json` | 7 profiles, **1 real `C25` pilot record** (`evidence/bm-20261222-insights-observational-d2asv6.json`). *(2026-12-26 `4a4d60d6` / `v5.4.0`: **3 `C25` pilot records** — 2 observational, 1 synthetic, 0 paired comparisons, 0 replicated.)* | Omits `n` and dispersion (`hasStatisticalDispersion: false`), `rttMs` and `timeToConnectMs` degenerate (`min == max`), `windowHours: 24` vs `168h` observational baseline, `Standard_D2as_v6` (2 vCPU < 4 vCPU multi-session floor), yet self-declares `experienceGate: "pass"` and `agrees` on `gap:baseline-profile`. |

**2026-12-26 Snapshot Reconciliation (`avd-assess` `v5.4.0` / `4a4d60d6`, `standards.lock.json`):** `324` references, `1,231` claims, `56` observations (`31` `extends`, `15` `not-yet-tested`, `9` `agrees`, `1` `disagrees`; `25` `design`, `16` `operational`, `15` `none`, `0` `measured`; `40` `none`, `16` `single`, `0` `replicated`), `55` gaps, `205` dimensions, `23` pillars, `42` endpoints, `74` checks, `25` routes, `22` methods, `1,663` total atlas items, `13` gold-standards (`9` `candidate`, `4` `baseline`, `0` `gold`), and `3` `C25` pilot records (`2` observational, `1` synthetic, `0` paired comparisons, `0` replicated).
| `avd-assess/scripts/build_benchmarks.py` | Groups by `pairedBaselineId` then discards pairing (also allowing many-to-1 reuse); computes unpaired Welch `t` (no `p`), bootstrap CI from `n >= 2` (`random.Random`), Hedges' `g`, Cliff's `delta`, Tukey-hinge `_iqr()`. | Wrong estimator for paired design; bootstrap non-portable and invalid at small `N`; no `>= 3` distinct `C17` batch check; hinge IQR mismatches `p75 - p25`. |
| `avd-assess/scripts/check_evidence.py` | Validates schema, quantile order, `abs(iqr - (p75 - p25)) <= 1e-2`, `ci95.low <= ci95.high`. | No `n` required on `pilot`; no `quantileMethod`; no `min <= mean <= max` or Bessel-corrected Popoviciu check; no verdict-vs-metric check. |
| `avd-assess/contracts/schemas/run-record.schema.json` | `runId` pattern `^run-[0-9]{8}-[0-9]{4}-[a-z0-9]{4}$` (no batch prefix); no top-level `batchId`. | Cannot distinguish `C17` batches deterministically without an explicit `batchId` field. |
| `avd-assess/tools/diff_bundle.py` & `avd_assess_bundle.py` | `diff_bundle.py` checks `required`, `enum`, `type`, `pattern`, `COMBINATORS = ("allOf", "anyOf", "oneOf", "prefixItems")`, `idPaths`. `avd_assess_bundle.py` hardcodes `KNOWN` major `{1}`. | `diff_bundle.py` ignores JSON Schema `if`/`then` and Python rules in `check_evidence.py`; bundle verifiers reject `v2` majors until updated. |
| `avd-ops/scripts/digital_twin/twin.py` | Hardcodes `MAX_RTT_P95_MS = 100.0`, `MAX_LOGON_P95_SECONDS = 30.0`, `MEMORY_HEADROOM_RATIO = 0.85`, and reads `sessionsPerVcpuTested`. | Uses `sessionsPerVcpuTested` (overstates capacity vs `maxPassingSessionsPerVcpu`); turns 100 ms "ideal" into hard fail; invents 30 s logon fail where `gold-standards.yaml` is `baseline`; leaves `0.60` vs `0.85` memory ceiling ambiguous. |
| Spec divergence | `research-design.md` §3 (`N >= 5` unpaired) vs `avd-benchmark-v2-spec.md` §6.1 (`N >= 6` paired + Holm) vs `assess-self-maintenance-spec.md` §3.2 (`>= 3` batches) vs `assess-index.schema.json:238` (`>=3` estates) vs `thesis.md` §5.5 (unspecified Cohen's `kappa >= 0.75`). | Incompatible sample floors, estimators, and wording across repos. |

### 2.2 Multi-Lab Design Review Panel Disposition (2026-12-22)
Two independent non-PAYG panelists (`opencode-go/gpt-6-luna` and `claude` `sonnet`) completed a 2-round `design-review` panel over a public-safe audit bundle. All quantitative claims were verified directly in Python before disposition:

| Panel Catch | Verified? | Disposition in This Spec |
|---|---|---|
| Exact sign-flip `p_min = 2^(1-N)`: `N=5` gives `0.0625` (0 rejections at `alpha=0.05`); `N=6` gives `0.03125` (`m=1` only — Holm `m>=2` needs `p <= 0.025`, unreachable at `N=6`). | **Yes** (Python verified) | **Adopted (§3.3):** Explicit N-vs-Holm attainability table; default **`N = 7`** pairs (`m <= 3` zero ties; unadjusted `m = 1` with 1 zero tie); **`N = 8`** when `m <= 3` must survive 1 zero tie. |
| Exact sign-test CI min–max coverage is `93.75%` (`N=5`), `96.875%` (`N=6`) — nominal 95% is unattainable. | **Yes** (Python verified) | **Adopted (§3.3):** Constant-additive-shift sign-flip inversion CI ($N \ge 6$), separate from descriptive median sign-CI column; exact discrete coverage disclosed. |
| Popoviciu `SD <= (max-min)/2` holds for population SD only; Bessel-corrected sample SD requires `sqrt(n/(n-1))` (even `n`) or `sqrt((n+1)/n)` (odd `n`), conditional on `n >= 2`. | **Yes** (Python verified) | **Adopted (§3.1):** Conditional exact parity-tight bound when `n >= 2`. |
| Hedges' `g` `J = 1 - 3/(4*df - 1)` matches `1 - 3/(4*(nb+nt)-9)` and differs from exact Gamma by only `0.06%` at `df=8` (`0.27%` at `df=4`). | **Yes** (Python verified) | **Cut exact-Gamma correction:** Retain standard `J` only if exploratory unpaired standardized effect is ever reported. |
| Percentile bootstrap at `N <= 10` under-covers, uses ad hoc index `int(0.025*R)`, and `random.Random(seed)` is non-portable across languages. | **Yes** | **Cut bootstrap CIs:** Use deterministic exact sign-flip enumeration (`2^N <= 4096` for `N <= 12`) instead. |
| `verify_math.py` proves **internal consistency**, not raw-telemetry reproduction, unless raw per-run series ship. | **Yes** | **Adopted (Guarantee, §4.3, §5):** Package redacted `sandbox`/`lab` `evidence/*.json` run summaries in `datapackage.json`; keep raw guest/KQL telemetry out of bundle and label guarantee accurately. |
| Requiring `n` and `quantileMethod` inside `check_evidence.py` is a hidden MAJOR change invisible to `diff_bundle.py` (which also ignores `if`/`then`). Nullable `coverage` is a `type` change (MAJOR). | **Yes** (`diff_bundle.py` verified) | **Adopted (§1.3, §4):** Batch all breaking schema updates into one deliberate `v2` release, including `diff_bundle.py` `if`/`then` support and verifier `KNOWN` bump. |
| YAML sources (`baselines.yaml`) are excluded from `datapackage.json`. | **Yes** (`build_bundle.py` verified) | **Adopted (§4.3):** Structured YAML `predicates:` compiled into standalone `predicates.json` included in `datapackage.json`. |
| `k >= 3` / `l >= 2` over 7 QIs with `N = 5` estates is vacuous and non-composable (groups of 5, 3+2, or 4+1). | **Yes** | **Adopted (§3.5):** Remove formal privacy-guarantee language at `N=5`; keep offline quarantine as policy. |
| Require exact host/session counts *instead of bands*. | **Partially rejected** (conflicts with `research-design.md` §6 privacy rule) | **Scoped (§4.1):** Exact `sampleHostsCount`/`sampleSessionsCount` on `source: sandbox \| lab` only; **keep bands** on `source: estate`. |
| Drop `math.json` registry, `math:` primitive, PowerShell port, and public portal for now. | **Yes** (proportional to 1 pilot record) | **Adopted (§1.1, §7):** Deferred until replicated data exists. |
| Within-run tail resolution `n >= 1/(1-q)` as hard validity gate vs heuristic. | **Blended** (Panelist A nuance) | **Adopted (§3.1):** Inferential gate vs descriptive `low-tail-resolution` flag. |

---

## 3. Canonical Mathematical Specification (`M1`–`M5`)

This section is the normative source for `avd-assess/docs/math-spec.md`.

### 3.1 `M1` — Distributions, Quantiles, Algebraic Invariants & Censoring

1. **Quantile estimator (`quantileMethod`):** Closed enum `exact-hf7 | nearest-rank | kql-tdigest`.
   - **Canonical exact definition (`exact-hf7`, Hyndman–Fan Type 7):** Given sorted observations $x_{(0)} \le \dots \le x_{(n-1)}$ ($n \ge 1$) and integer percentile $q_{\text{num}} \in \{0, \dots, 100\}$ ($q = q_{\text{num}}/100$):
     $$h_{\text{num}} = (n - 1)\, q_{\text{num}}, \quad k = \lfloor h_{\text{num}} / 100 \rfloor, \quad r = h_{\text{num}} \bmod 100$$
     - **Exact integer short-circuit (avoids `0 * (+inf) = NaN`):** When $r = 0$, return **$x_{(k)}$ directly without touching $x_{(k+1)}$**.
     - Otherwise ($r > 0$, requiring both $x_{(k)}$ and $x_{(k+1)}$ finite):
       $$\hat{Q}_7(q) = x_{(k)} + \frac{r}{100}\bigl(x_{(k+1)} - x_{(k)}\bigr)$$
   - **`nearest-rank`:** $\hat{Q}_{\text{NR}}(q) = x_{(\max(0,\, \lceil q n \rceil - 1))}$.
   - **`kql-tdigest`:** Approximate Log Analytics `percentile()` (t-digest / KQL backend). Valid for observational ingestion; MUST NOT be golden-verified against `exact-hf7` equality.
   - **Log Analytics telemetry integrity (Phase 2 `v2`):** Any `kql-tdigest` / Log Analytics-backed `C25` record MUST include `telemetryIntegrity: { dailyCapTruncated: false, ingestionFlushComplete: true, allLogsUsed: false }` (matching `avd-benchmark-v2-spec.md` §3.1 `_LogOperation`/`Usage` zero `DailyCap` drop, `allLogs` exclusion, and `ingestionFlushTimeout` check). Truncated or flush-timed-out runs route to `invalidated` / `insufficient` and never enter `replicated` groups.
2. **Interquartile range (IQR):** Under `exact-hf7`, $\text{IQR} = \hat{Q}_7(0.75) - \hat{Q}_7(0.25)$. Exclusive-median Tukey hinges are **removed** from `build_benchmarks.py`.
3. **Algebraic distribution invariants (`check_evidence.py` & `verify_math.py`):**
   - Monotonicity (all methods): $\min \le p_{10} \le p_{25} \le p_{50} \le p_{75} \le p_{90} \le p_{95} \le p_{99} \le \max$.
   - IQR consistency (`exact-hf7` only, when `p25`, `p75`, `iqr` present): $|\text{iqr} - (p_{75} - p_{25})| \le \tau_u$ where $\tau_u$ is the per-unit rounding tolerance (see §3.6).
   - CI ordering: $\text{ci95.low} \le \text{ci95.high}$.
   - Mean containment (when `mean` present): $\min \le \text{mean} \le \max$.
   - **Rounding-safe degeneracy check:** When `min == max` and `stddev` is present:
     - For **unrounded raw inputs**: require `stddev == 0`.
     - For **per-unit rounded published inputs**: require `stddev <= tau_u` (so values like `iops` `99.6` and `100.4` rounding to `min = max = 100` with rounded `stddev = 1` are not falsely rejected).
   - **Bessel-corrected Popoviciu bound** (when $n \ge 2$ and `min`, `max`, `stddev` present; $R = \max - \min$):
     $$0 \le s \le \frac{R}{2} \cdot \begin{cases} \sqrt{\frac{n}{n-1}} & n \text{ even} \\ \sqrt{\frac{n+1}{n}} & n \text{ odd} \end{cases} + \tau_u$$
     *(Never apply population $R/2$ to Bessel-corrected sample SD $s$.)*
4. **Tail-resolution eligibility (descriptive vs inferential):**
   - Define tail resolution heuristic $n_{\min}(q) = \lceil 1 / (1 - q) \rceil$: `p90` $\ge 10$, `p95` $\ge 20$, `p99` $\ge 100$.
   - Samples with $n < n_{\min}(q)$ MAY be stored descriptively with flag `low-tail-resolution`, and MUST NOT trigger `agrees`/`disagrees` inferential verdicts on quantile $q$.
5. **Principled right-censoring rule (exact integer arithmetic, zero survivorship bias):**
   - Quantiles are computed over **all $n$ attempted steps** with right-censored timeout steps ordered at $+\infty$ (where $m_{\text{censored}}$ is the count of timed-out steps out of $n$).
   - When $m_{\text{censored}} > 0$, `mean` and `stddev` are **omitted** (never substitute a timeout constant into moments; if completed-only moments are shown separately for diagnostics, label them `biased-completed-only`).
   - **Exact integer identifiability check (replaces IEEE-754 float `c < 1 - q`):** For integer percentile $q_{\text{num}} \in \{10, 25, 50, 75, 90, 95, 99\}$, quantile $q = q_{\text{num}}/100$ is point-identifiable under `exact-hf7` iff the highest order-statistic index touched by linear interpolation stays strictly below the first censored slot:
     $$\left\lfloor \frac{(n - 1)\, q_{\text{num}} + 99}{100} \right\rfloor < n - m_{\text{censored}}$$
     *(Example: for $n = 20, m_{\text{censored}} = 1, q_{\text{num}} = 95$, $\lfloor (19 \times 95 + 99)/100 \rfloor = 19$ and $n - m = 19$, so $19 < 19$ is `False` — `p95` is censored because $h = 18.05$ interpolates censored index `19`. For $n = 21, m_{\text{censored}} = 1, q_{\text{num}} = 95$, $h_{\text{num}} = 1900$, $r = 0$, short-circuits to finite $x_{(19)}$, and $\lfloor 1999/100 \rfloor = 19 < 20$ is `True` — `p95` is identifiable without touching `x[20] = +inf`.)*
   - When unidentifiable, omit the point estimate for $q$ and emit `censoredLowerBound` (registered in `v2` `distribution` schema alongside `stepTimeoutSec`).
   - Interactive completion gate unifies on existing `C25` fields (`stepSuccessRatePct >= 95%` and `stepTimeoutRatePct == 100 - stepSuccessRatePct` within rounding tolerance $\tau_{\text{percent}}$); no duplicate `taskCompletionRatePct` field is introduced in `C25`.

### 3.2 `M2` — `C21` Assessment Scoring, Coverage & Sensitivity

1. **Two distinct check-level aggregation estimators (never conflated):**
   - **Worst-subject rollup (`C21` `results[].outcome`):** Over applicable subjects of check $c$, strict order `gap > warn > unknown > pass`. Zero subjects $\implies$ `unknown` (`reason: "no-subjects"`).
   - **Host-share rollup (`gaps/sample-check.md`):** Named separately (`sample-check-host-share/v1`). A host exceeds a threshold when $\ge 5\%$ of its sampled hours exceed it; host-pool severity is `low` ($>0\%$), `medium` ($\ge 5\%$ of hosts), `high` ($\ge 20\%$ of hosts).
2. **Pillar / Control-Plane Score & Coverage:**
   For pillar or plane $p$ with check set $C_p$, severity weights $w(\text{high})=3, w(\text{medium})=2, w(\text{low})=1$, and `warnFactor` $\lambda = 0.5$:
   - $A_p = \{c \in C_p : o(c) \ne \text{not-applicable}\}$ (applicable checks)
   - $E_p = \{c \in A_p : o(c) \ne \text{unknown}\}$ (assessed checks)
   - $S_p = \begin{cases} \frac{\sum_{c \in E_p} w(c) \cdot u(o(c))}{\sum_{c \in E_p} w(c)} & \sum_{c \in E_p} w(c) > 0 \\ \text{null} & \text{otherwise} \end{cases}$ where $u(\text{pass})=1,\; u(\text{warn})=\lambda,\; u(\text{gap})=0$.
   - **Coverage (`v2` definition):** $K_p = \begin{cases} |E_p| / |A_p| & |A_p| > 0 \\ \text{null} & |A_p| = 0 \end{cases}$, rounded to 4 decimal places.
   - **Interim `v1` compatibility (before `v2` bump):** Keep **both** `pillars[]` and `planes.<p>` emitted with `coverage: 0.0`, `assessed: 0`, `score: null`, `checks: |C_p|`, and `notApplicable: |C_p|` when $|A_p| = 0$. This preserves full `notApplicable` auditability while remaining valid against `v1` non-nullable `coverage: number`.
   - No composite overall score in `v1`/`v2` (`overall: false`).
3. **Spearman rank correlation & expanded sensitivity:**
   - `_spearman_rank(x, y)` computes Pearson correlation on average-tie ranks. When either vector has zero variance ($\text{den} = 0$), return **`None`** (undefined) — **never `1.0`** — and mark sensitivity comparison `undefined` (failing loudly in tests that require rank variance).
   - `--sensitivity` sweeps **multiple deterministic synthetic outcome vectors** (all-worst-case, alternating `pass/warn/gap`, single-high-gap-per-pillar, seeded mixed vectors) across:
     - Weight schemes: `[1,2,3]` (baseline), `[1,3,9]`, `[1,1,1]`
     - `warnFactor`: `0.0, 0.25, 0.5, 0.75, 1.0`
     - Both the 5 WAF pillars **and** the 5 control planes (`azure`, `entra`, `intune`, `m365`, `power-platform`).

### 3.3 `M3` — `C25` Run-Level Inference & Replication

1. **Unit of analysis, 1-to-1 pairing bijection & `replicated` maturity gate:**
   - Each `C25` JSON record represents one run. Within-run summary (`p50`, `p95`, etc.) collapses autocorrelated telemetry into **one scalar per run**. Never pool raw telemetry samples across runs.
   - **Strict 1-to-1 pairing bijection:** Every `experiment.role == "treatment"` record MUST reference a unique `experiment.pairedBaselineId` whose target record has `experiment.role == "baseline"`, matching `profile.id`, and matching `experiment.factor`. Duplicate `pairedBaselineId` reuse (many-to-1 pooling) is rejected by `check_evidence.py` and `verify_math.py`.
   - **Maturity gates (ACM Artifact Review and Badging v1.1, 2020 alignment; no implied ACM-awarded badge):**
     - **`repeatable`:** same team, same experimental setup (machine-verifiable sufficiency checks plus team/setup consistency; record counts alone cannot prove repeatability).
     - **`reproducible`:** different independent team, **same** experimental setup/artifacts (the BYO `ExternalAttach` path).
     - **`replicated`:** different independent team, **different/independent** experimental setup/implementation.
     - **Maintainer PR-attestation boundary:** Independent-team (`reproducible`) and independent-setup (`replicated`) determinations are explicit, non-computable **maintainer PR-attestation gates** (matching `field-validated` in `check_evidence.py` and `build_benchmarks.py`) — never inferred from local-salt SHA-256 digests inside `tools/verify_math.py`.
     - **Stage 0 non-breaking contract boundary:** Keep `avd-benchmark-result/v2` (`avd-assess` `v5.x`) unchanged in Stage 0; defer schema enum expansion (`repeatable`, `reproducible`, `replicated`) to the coordinated Stage 2.5 MAJOR bump (`avd-benchmark-result/v2 -> /v3`, `avd-assess` `v6.0.0`), preserving `avd-ops/avd-assess` Sigstore OIDC continuity (Decisions 0008 and 0056).
     - **Machine-verifiable sufficiency checks in `tools/verify_math.py` (`v2`):**
       1. $\ge 5$ distinct run pairs/records in the cell (confirmatory paired testing requires $N \ge 7$ by default, $N \ge 8$ for a 3-endpoint family surviving 1 zero tie, or $N = 6$ for `m = 1` zero-tie budget trials; see §3.3.3),
       2. Distinct `experiment.runRecordRef` for every record,
       3. Distinct `experiment.rawArtifactSha256` for every record,
       4. **$\ge 3$ distinct explicit `C17` `batchId` values** (`experiment.batchId` matching `C17` `run-record.schema.json` `batchId`; Phase 1 keeps cells at `pilot` with a warning when `< 3` explicit batch IDs are recorded — never parses fake prefixes out of `runRecordRef`),
       5. **Redacted lifecycle & spend-gate attestation (`experiment.lifecycleAttestation`, Phase 2 `v2`):** Because private `C17` `run.json` files stay off the public bundle, each `sandbox`/`lab` `C25` record carries `{ tornDownClean: bool, residualMetersZero: bool, goBatchApproved: bool, tPlus3Reconciled: bool }` derived from its `C17` record and Cost Management check. All four fields must be `true` (Phase 1 leaves unattested records at `pilot` with a warning; `verify_math.py --corpus` checks all four directly offline),
       6. Every distribution carries `n` and dispersion (`stddev`, `iqr`, or `p25`+`p75`), plus `telemetryIntegrity` passing when `quantileMethod == "kql-tdigest"`.
   - `field-validated` is never computed from public record counts (requires offline maintainer-signed quarantine clearance).
2. **Primary confirmatory test — Exact Paired Sign-Flip Permutation for Constant Additive Shift $\delta$:**
   - For randomized `AB`/`BA` 1-to-1 pairs ($i = 1, \dots, N$), form paired difference $d_i = y_{T,i} - y_{B,i}$ using **exact `fractions.Fraction(str(val))` arithmetic** (pure Python stdlib, 100% unit-invariant between seconds and milliseconds — **no fixed absolute $\epsilon$**). For strictly positive latency metrics, also compute log-ratio $r_i = \ln(y_{T,i} / y_{B,i})$ yielding geometric mean ratio $\exp(\bar{r})$ (scale-invariant relative shift, clearly flagged floating-point).
   - **Estimand & assumption disclosure:** Under the **sharp constant additive shift model** $d_i = \delta + e_i$ with sign-symmetric errors $e_i$ under randomized assignment within pairs, enumerate all $2^N$ sign assignments $s \in \{-1, +1\}^N$ deterministically (exact for $N \le 12$, zero PRNG, cross-language reproducible):
     $$p_{\text{two-sided}}(\delta) = \frac{1}{2^N} \sum_{s \in \{-1,+1\}^N} \mathbf{1}\!\left(\left|\sum_{i=1}^{N} s_i (d_i - \delta)\right| \ge \left|\sum_{i=1}^{N} (d_i - \delta)\right|\right)$$
     *(Tested at $\delta = 0$ for the sharp null $H_0: d_i \stackrel{d}{=} -d_i$ for all $i$. Note explicitly: this test and its inversion CI are exact for a **constant additive shift** $\delta$ across pairs — **not** for the weak null that a heterogeneous population mean difference equals $\delta$ when pair effects vary materially.)*
   - **Matched permutation-inversion confidence set ($N \ge 6$ only):** Invert $p_{\text{two-sided}}(\delta) > \alpha$ ($\alpha = 0.05$) exactly over the sorted finite set of critical shifts where $\sum s_i (d_i - \delta) = \pm \sum (d_i - \delta)$ using exact `Fraction` arithmetic.
     - For **$N = 5$**, $p_{\min} = 0.0625 > 0.05$, so inversion rejects **no** shift (unbounded $\mathbb{R}$): emit `inversionCi95: null` (`reason: "unbounded-insufficient-N"`).
     - For **$N \ge 6$**, if the accepted set is non-contiguous (possible in discrete permutation inversion), report its **conservative convex hull `[min(δ), max(δ)]`** and set `ciContiguous: false`. Report the sample median of $d_i$ strictly as a descriptive statistic alongside $\bar{d}$.
   - **Zero-difference tie rule:** Any pair yielding $d_i = 0$ leaves $|T|$ unchanged under sign flip, doubling the minimum attainable two-sided `p`-value:
     - $N = 6$ with 1 zero tie: $p_{\min} = 4/64 = 0.0625 > 0.05$ (loses unadjusted $\alpha = 0.05$ rejectability).
     - $N = 7$ with 1 zero tie: $p_{\min} = 4/128 = 0.03125 \le 0.05$ (**unadjusted single primary endpoint $m = 1$ only** — fails Holm `0.05 / 3 = 0.0167` for a 3-endpoint family!).
     - $N = 8$ with 1 zero tie: $p_{\min} = 4/256 = 0.015625 \le 0.0167$ (**survives 3-endpoint Holm family with 1 zero tie**).
   - **Deterministic handling for `N > 12`:** Phase 1 and Phase 2 **fail closed** (`exit 1` / `unsupported-sample-size`) for $N > 12$ in exact enumeration until a subsequent minor release activates a single specified fallback (SHA-256-seeded 10,000-draw sign-flip Monte Carlo).
3. **Pre-registered `N` vs. Holm–Bonferroni Attainability Table ($\alpha = 0.05$, two-sided):**
   Because the exact two-sided floor with zero ties is $p_{\min} = 2^{1-N}$ (Wilcoxon signed-rank shares the same floor):

   | Paired runs $N$ | Exact $p_{\min}$ (0 ties) | Exact $p_{\min}$ (1 zero tie) | Max Holm $m$ (0 ties) | Max Holm $m$ (1 zero tie) | Exact median sign-CI coverage *(descriptive only)* | Exact 1-sided 95% pass-rate LB ($k=N$) | Operational Rule |
   |---:|---:|---:|---:|---:|---:|---:|---|
   | 5 | 0.062500 | 0.125000 | 0 | 0 | 93.75% | 0.5493 | **Descriptive only** (inversion CI unbounded $\mathbb{R}$) |
   | 6 | 0.031250 | 0.062500 | 1 | 0 | 96.88% | 0.6070 | **Budget primary only** (`m = 1`, zero ties; secondary descriptive-only) |
   | **7** | **0.015625** | **0.031250** | **3** | **1** | **98.44%** | **0.6518** | **Default confirmatory floor** (`m <= 3` with 0 ties; survives 1 zero tie for `m = 1` primary only) |
   | **8** | **0.007812** | **0.015625** | **6** | **3** | **99.22%** | **0.6877** | **Tie-resilient multi-endpoint floor** (`m <= 3` survives 1 zero tie; `m <= 6` with 0 ties) |
   | 9 | 0.003906 | 0.007812 | 12 | 6 | 99.61% | 0.7169 | Full secondary family eligible |
   | 10 | 0.001953 | 0.003906 | 25 | 12 | 99.80% | 0.7411 | Full secondary family eligible |

   - **Pre-registered primary endpoint mandate (anti-cherry-picking):** Every profile in `benchmarks/profiles.yaml` MUST declare exactly one `primaryEndpoint: { metric, statistic }` and an ordered list `secondaryEndpoints: [{ metric, statistic }, ...]` (reconciling scenario/metric IDs with `avd-benchmark-v2-spec.md` §5.2). `build_benchmarks.py` runs confirmatory testing **only** on `primaryEndpoint` when $N = 6$ (and on `primaryEndpoint` plus at most $m - 1$ pre-registered `secondaryEndpoints` matching the table above when $N \ge 7$); all remaining metrics are emitted as descriptive summaries only.
   - **Holm–Bonferroni adjustment** (for pre-registered family of size $m$ sorted $p_{(1)} \le \dots \le p_{(m)}$):
     $$p^{\text{adj}}_{(j)} = \min\!\left(1,\; \max_{k \le j} (m - k + 1)\, p_{(k)}\right)$$
4. **Threshold claims on per-run tail quantiles (exact one-sided Clopper–Pearson bound):**
   - For a claim like `rttMs.p95 <= 150 ms`, treat each independent run's `p95` as one Bernoulli trial ($X_i = \mathbf{1}[\text{p95}_i \le 150]$), yielding $k$ passes out of $N$ runs.
   - Report `k/N` and exact one-sided 95% lower confidence bound on true pass probability $\pi$:
     - When $k = N$: $\pi_{\text{LB}} = 0.05^{1/N}$.
     - General $0 < k < N$: $\pi_{\text{LB}} = \text{Beta}^{-1}(0.05;\, k,\, N - k + 1)$ (pure-stdlib bisection over regularized incomplete beta $I_x(a, b)$). When $k = 0$: $\pi_{\text{LB}} = 0$.
5. **Exploratory unpaired path (non-primary only):**
   - Retained solely when a study cannot perform 1-to-1 pairing (`pairedBaselineId` absent). Never replaces paired analysis.
   - Reports native-unit mean/median difference plus Welch's $t$, Welch–Satterthwaite `df`, and two-sided $p$ via regularized incomplete beta $I_{\text{df}/(\text{df}+t^2)}(\text{df}/2,\, 1/2)$ — clearly labeled `exploratory-unpaired`. Standardized Hedges' $g$ (standard $J = 1 - 3/(4\,\text{df}-1)$) is optional secondary metadata only, **never** paired with unequal-variance claims as a single estimand.

### 3.4 `M4` — Structured Predicates, Deterministic Verdict Aggregation & Constant Reconciliation

1. **Authoritative YAML source, evaluation scope & closed predicate grammar (`baselines.yaml` / `gold-standards.yaml`):**
   - Every quantitative entry in `baselines.yaml` and `gold-standards.yaml` carries an optional (Phase 2: required for computable claims) `predicates:` block checked by `tests/check_baselines.py` for parity against prose rules:
     - `id` (`^[a-z0-9][a-z0-9.-]{2,63}$`), `claimRef` (`ref:...`), **`scope` (`"run" | "group"`)**, `metric`, `statistic` (`p50 | p90 | p95 | p99 | value`), `op` (`lt | lte | gt | gte | eq | between`), `threshold` (number or `[low, high]`), `unit`, `minN` (per-run sample floor), `requireNonDegenerate` (boolean), `version`, and **`minWindowHoursByTier`**:
       - `observational` / `estate`: e.g., `168` (7 days covering peak working days).
       - `synthetic` / `sandbox` / `lab`: bounded short scenario-defined window (e.g., `0.25`–`4` hours matching `durationSeconds`/`stepDurationMinutes` in `profiles.yaml` — **never** forcing 168h of standing ephemeral VM meters!).
     - **`scope: "run"` predicates** evaluate a single `C25` record (ignoring `minRuns`) and govern `verdict.claims[]` and `verdict.experienceGate`.
     - **`scope: "group"` predicates** declare `minRuns` (e.g., `5`) and evaluate inside `build_benchmarks.py` / `verify_math.py --corpus` over the exact cell grouping key `_group_key` (`profileId, profileMajorVersion, vmSku, osDiskType, wdotProfile, joinType, workloadClass`), recording the computed verdict in `benchmarks/corpus.json` `groups[].predicateVerdicts` (never self-declared inside an individual `C25` run file). Paired A/B inference uses §3.3 over 1-to-1 paired records, not `scope: "group"` threshold checks.
   - `build_index.py` compiles both scopes deterministically into `predicates.json` (`avd-assess-predicates/v1`).
2. **Three-state predicate evaluation, compound claims & `experienceGate`:**
   - Single predicate evaluation:
     1. Check eligibility (`n >= minN`, `windowHours >= minWindowHoursByTier[tier]`, exact integer censoring check `M1.5`, non-degeneracy if required, `telemetryIntegrity` if `kql-tdigest`, and for `scope: "group"` only: `distinctRunCount >= minRuns` + `batchId` + `lifecycleAttestation`). If **any** gate fails $\implies$ **`insufficient`** (never `agrees`, never `disagrees`).
     2. If eligible and comparison holds $\implies$ **`agrees`** (single-run descriptive scope recorded in `corpus.json` / `verify_math.py` output — **not** an extra `scope` field on `C25` `verdict.claims[]`; never promotes `gold-standards.yaml`).
     3. If eligible and comparison fails $\implies$ **`disagrees`**.
   - **Compound-claim aggregation** (when a claim binds multiple predicates, with explicit `combinator: "all" | "any"`):
     - `all`: `disagrees` > `insufficient` > `agrees` (any contradiction fails the claim; any unevaluable predicate blocks `agrees`).
     - `any`: `agrees` > `insufficient` > `disagrees`.
   - **Deterministic `verdict.experienceGate` rule per profile:**
     - Interactive user-session profiles (`multisession-density`, `rpa-ui-responsiveness`, `host-logon-storm`, `insights-observational`): evaluated strictly over the profile's required `scope: "run"` experience-gate predicates (`inputDelayMs.p95 <= 100 ms`, `rttMs.p95 <= 150 ms` where measured, `stepSuccessRatePct >= 95%` where step-based). Precedence: `fail` (any gate `disagrees`) > `warn` (no `fail`, at least one advisory `ideal` band missed or `insufficient` in `v2`) > `pass` (all required gates `agrees`).
     - Non-interactive profiles (`storage-fslogix-io`, `control-plane-autoscale`, `bcdr-profile-recovery`): evaluated against storage/control-plane/RTO gates (`measuredRtoMinutes <= 60`, `backupJobSuccess == true`, zero-error completion).
   - **Special rules:**
     - `gap:` claims describe an *absence* of published evidence: `agrees` and `disagrees` on `gap:` are **rejected** (use `not-yet-tested` or `extends` / linked observation instead).
     - `extends` is human judgment: tagged `computable: false` and never claimed to be verified by numeric predicate checks.
3. **Anti-forking-paths pin (exact byte definition):**
   - Every `C25` `v2` record pins `profile.predicatesSha256` defined normatively as the **raw SHA-256 hex digest of the immutable bundled `predicates.json` file bytes** (identical to `datapackage.json`'s `hash: "sha256:..."` and `SHA256SUMS`, byte-identical to its git blob per `distribution-spec.md` §4.1 — zero canonicalization or whitespace ambiguity). `verify_math.py` rejects records whose hash does not match the bundled `predicates.json`.
4. **Canonical `baselines.yaml` vs `twin.py` constant reconciliation & SKU feasibility:**
   - `rttMs.p95`: `ideal <= 100 ms`, `fail > 150 ms` (`ref:avd-prerequisites#rtt-under-150`, `ref:avd-insights-use-cases#rtt-ideal-100-poor-200`). Fix `twin.py` `MAX_RTT_P95_MS` from `100.0` (hard fail) to `150.0` (fail) with `100.0` advisory/ideal.
   - `logonDurationSeconds.p95`: `standing: baseline` — no published hard fail threshold (`gap:logon-target`). `twin.py` MUST read an operator/baseline parameter instead of hardcoding `30.0 s` as a universal failure.
   - Memory utilization vs headroom: explicitly separate three distinct quantities and **default `twin.py` `mem_bound_per_host` to `0.60`**:
     - `memoryUtilizationP99Max` (`0.60`, **default** in `twin.py` `mem_bound_per_host`, Advisor user-facing rightsize target, `ref:advisor-vm-rightsize#user-facing-targets`),
     - `storagePackingCeiling` (`0.80`, Azure Files 100 TiB / 100k IOPS ceiling, `gap:scale-and-sharding`),
     - `twinHostMemoryHeadroom` (`0.85`, explicit **opt-in override only** — packs `41.7%` more sessions per host than `0.60`, documented as a simulation override parameter rather than attributed to `baselines.yaml`).
   - Capacity sizing: `twin.py` MUST use `maxPassingSessionsPerVcpu` (never `sessionsPerVcpuTested`, which overstates capacity when a run failed at the tested density).
   - **Multi-session SKU feasibility warning:** `verify_math.py` and `twin.py` emit a non-fatal feasibility warning whenever a multi-session record/simulation uses `vcpu < 4` (below `baselines.yaml:106`'s hard floor; e.g., `Standard_D2as_v6` at 2 vCPU in pilot `bm-20261222-insights-observational-d2asv6`).

### 3.5 `M5` — Privacy Floor Policy & Ordinal Inter-Rater Agreement (IRR)

1. **Estate privacy policy (NO vacuous `k`/`l`-anonymity claim at `N = 5`):**
   - With `N = 5` estates and 7 quasi-identifiers, `k >= 3` admits only partitions of size `5`, `4+1`, or `3+2` (suppressing the minority), forcing near-total coarsening and failing composition when a 6th estate arrives.
   - Remove claims that `k >= 3` / `l >= 2` provides a formal privacy guarantee at `N = 5`. Keep `source: estate` records **offline-quarantined as maintainer policy** (`sampleHostsBand >= "3-9"`, `sampleSessionsBand >= "10-25"`, zero exact counts, excluded from `datapackage.json`). Revisit formal disclosure limitation only when distinct consenting estates scale materially beyond `N = 5`.
   - Fix stale text in `avd-assess/contracts/schemas/assess-index.schema.json:238` (`>=3 consenting estates` $\to$ `>=5 consenting unlinkable estates`).
2. **Oversight rubric (`L0`–`L3`) IRR (`thesis.md` §5.5):**
   - **Primary:** **Ordinal Krippendorff's $\alpha$** (handles $\ge 2$ raters, ordinal distance matrix, and missing ratings).
   - **Secondary (when exactly 2 raters):** **Quadratic-weighted Cohen's $\kappa_w$** plus the full $4 \times 4$ confusion matrix.
   - **Threshold caveat:** `0.75` was originally calibrated for nominal $\kappa$; quadratic weights on 4 ordinal levels systematically yield higher values than nominal $\kappa$. Gate on the **lower 95% confidence bound** (or explicitly re-calibrated threshold) before live T3 use — not the point estimate alone. Gwet's AC2 is **excluded** as a gate.

### 3.6 Per-Unit Rounding & Verification Tolerances
Verifiers compare recomputed values against rounded published fields using per-unit tolerances $\tau_u = 10^{-d_u}$ (matching `UNIT_DECIMALS` in `build_benchmarks.py` — **never** a flat `1e-6` across rounded integers):
- `ms`: `d=1`, $\tau = 0.1$
- `iops`, `mib`, `bool`: `d=0`, $\tau = 1$ (exact for `bool`)
- `s`, `percent`, `ratio`, `users-per-vcpu`, `minutes`: `d=2`, $\tau = 0.01$
- Internal test statistics (`p`-values, `welchT`, `df`, `clopperPearsonLB`, `score`, `coverage`): `d=4` (or `d=6` for small `p`), $\tau = 10^{-4}$ (golden vectors verified to `1e-6`).

---

## 4. Contract Compatibility & Bundle Packaging (`distribution-spec.md` §6)

### 4.1 Phase 1 vs. Phase 2 (`v2` Major Bump) Plan

| Change | SemVer Classification | Phase | Why |
|---|---|---|---|
| Fix `_iqr()` HF-7, `_spearman_rank()` zero-var `None`, `twin.py` constants (`0.60` default, `150.0` RTT, baseline logon, `maxPassingSessionsPerVcpu`, `vCPU >= 4` warn), `>= 3` explicit C17 batch gate (keeps cells `pilot` until present), exact `Fraction` paired sign-flip + matched inversion CI | PATCH / code bugfix | **Phase 1** | No schema or required-field change. |
| Fix `assess-index.schema.json:238` description (`>=3` $\to$ `>=5` estates) | PATCH | **Phase 1** | Documentation string only. |
| Add `docs/math-spec.md`, `tools/verify_math.py`, and redacted `sandbox`/`lab` `evidence/*.json` run summaries (excluding `estate`) to `build_bundle.py` `INCLUDE` | MINOR | **Phase 1** | New resources only; existing schemas untouched. |
| Add structured `predicates:` YAML blocks (`scope: "run" \| "group"`) in `baselines.yaml`/`gold-standards.yaml` (`check_baselines.py` parity) + compiled `predicates.json` (`avd-assess-predicates/v1`) + `contracts/schemas/assess-predicates.schema.json` + `DOCUMENTS` entry + `groups[].predicateVerdicts` in `corpus.json` | MINOR | **Phase 2** | New standalone document; keeps `method.json` and `map.json` stable. |
| Add `primaryEndpoint` + ordered `secondaryEndpoints` to `benchmarks/profiles.yaml` (reconciled with `avd-benchmark-v2-spec.md` §5.2) | MINOR | **Phase 2** | New pre-registration fields on profile catalog. |
| Add `batchId` to `C17` (`run-record.schema.json`) and `experiment.batchId` + `experiment.lifecycleAttestation` (`tornDownClean`, `residualMetersZero`, `goBatchApproved`, `tPlus3Reconciled`) to `C25` (`benchmark-result.schema.json`) | **MAJOR (`v2`)** | **Phase 2** | Explicit batch identity and offline-verifiable teardown/spend-gate attestation. |
| Require `n` and `quantileMethod` on `C25` distributions + add `censoredLowerBound` + `stepTimeoutSec` + `telemetryIntegrity` (for `kql-tdigest` / Log Analytics) | **MAJOR (`v2`)** | **Phase 2** | `required` addition and closed `additionalProperties: false` fields — visible to `diff_bundle.py`, never hidden in Python. |
| Add `insufficient` to `verdict.claims[].verdict` & `verdict.experienceGate` (unifying completion gate on existing `stepSuccessRatePct`/`stepTimeoutRatePct`, no `taskCompletionRatePct` or `scope` field on `C25`) | **MAJOR (`v2`)** | **Phase 2** | `enum` expansion affects strict `v1` readers. |
| Make `C21` `coverage` nullable (`["number", "null"]`) | **MAJOR (`v2`)** | **Phase 2** | `type` change on `assessment.schema.json`. |
| Add exact `sampleHostsCount` / `sampleSessionsCount` for `source: sandbox \| lab` only (bands preserved on `estate`) | **MAJOR (`v2`)** | **Phase 2** | `additionalProperties: false` strict consumers reject new fields. |
| Add `profile.predicatesSha256` on `C25` `v2` (raw SHA-256 of bundled `predicates.json` bytes) | **MAJOR (`v2`)** | **Phase 2** | Anti-forking-paths hash pin on strict schema. |
| Update `tools/avd_assess_bundle.py` & `tools/AvdAssessBundle.psm1` (`KNOWN` majors `{1, 2}` + `avd-assess-predicates: {1}`), `tests/check_bundle.py`, `tools/diff_bundle.py` (`if`/`then` combinator inspection), and coordinate consumer `PINS.json` rollout (`avd-current-state`, `avd-benchmark`, `avd-landing-zone`, `avd-second-brain`, `avd-ops`) | **MAJOR (`v2`)** | **Phase 2** | Prevents bundle verification failure and missed conditional schema breaks on `v2`. |

### 4.2 Existing Pilot Record Migration (`bm-20261222-insights-observational-d2asv6.json`)
- Under Phase 1, the file stays valid JSON schema `v1` and is explicitly flagged `insufficient` / `hasStatisticalDispersion: false` plus `vcpu < 4` multi-session SKU feasibility warning in `corpus.json` and `verify_math.py --corpus` output (exit `2` warning, not silent pass).
- Under Phase 2 (`v2` bump — **locked decision**), backfill exact `n`, `quantileMethod: "kql-tdigest"`, `telemetryIntegrity`, `batchId`, `lifecycleAttestation`, and `sampleHostsCount`/`sampleSessionsCount` from its linked `runs@a3c4ddb...` record; downgrade under-window (`24h < 168h` observational), low-`n` (`n < 20` for `p95`), and `gap:` claims away from `agrees` (to `insufficient` / `not-yet-tested`); and retain the `vcpu < 4` multi-session SKU feasibility warning.

### 4.3 Bundle Packaging (`predicates.json` & Redacted Run Summaries)
Because `scripts/bundle/build_bundle.py` ships JSON documents rather than YAML sources (`baselines.yaml`, `gold-standards.yaml`), predicates compile via `build_index.py` into `predicates.json` (`avd-assess-predicates/v1`), registered in `build_bundle.py` `INCLUDE` and `DOCUMENTS` (`idPaths: ["/predicates/*/id"]`), with schema `contracts/schemas/assess-predicates.schema.json`.
- **Locked packaging decision:** `build_bundle.py` `INCLUDE` also ships redacted `source: sandbox | lab` files under `evidence/` (explicitly **excluding** any `source: estate` path) so external readers can independently recompute `benchmarks/corpus.json` from packaged run summaries offline without cloning the repo.

---

## 5. Portable Offline Verifier (`avd-assess/tools/verify_math.py`)

Pure Python 3.9+ standard library (`fractions`, `hashlib`, `json`, `math`, `pathlib`, `sys`). Zero network calls, zero third-party packages, zero `yaml` import. Shipped inside every attested `avd-assess` release bundle (`tools/verify_math.py`). PowerShell parity port is deferred; golden vectors ship as JSON (`tests/fixtures/math/golden-vectors.json`) for any future cross-language port.

### 5.1 Phase 1 CLI Modes
1. **`python3 tools/verify_math.py --self-test`**
   - Runs every implemented formula (`exact-hf7` quantile with integer short-circuit, IQR, Bessel-Popoviciu, rounding-safe degeneracy, exact integer right-censoring check, exact `Fraction` paired sign-flip permutation + constant-shift inversion CI, Holm–Bonferroni, exact Clopper–Pearson 1-sided LB, `C21` pillar/plane score & coverage, zero-variance Spearman `None`, ordinal Krippendorff's $\alpha$ reference check) against analytically verified textbook golden vectors (tolerance `1e-6`, exact for `Fraction` integer checks).
   - Exit `0` pass, `1` fail.
2. **`python3 tools/verify_math.py --corpus benchmarks/corpus.json --evidence evidence/`**
   - Independently recomputes group summaries (`p50Median`, `p50Iqr`, `p95Median`, `p95Iqr`, `p95Min`, `p95Max`), `maturity` (`>= 5` distinct `runRecordRef` + `rawArtifactSha256` + `>= 3` distinct `batchId` + all four `lifecycleAttestation` booleans `true`), strict 1-to-1 paired sign-flip statistics & inversion CIs (`N >= 6`, `null` at `N = 5`, convex hull flag when non-contiguous), `primaryEndpoint`-only enforcement at `N = 6`, Holm-adjusted `p`-values, and `k/N` binomial lower bounds from packaged `evidence/` JSON files.
   - Verifies algebraic invariants (`M1.3`), tail-resolution flags (`M1.4`), exact integer censoring (`M1.5`), `vcpu >= 4` multi-session SKU warnings (`M4.4`), and (in Phase 2) `predicates.json` raw SHA-256 pin, `scope: "run"` compound-claim and `experienceGate` agreement, and `scope: "group"` `groups[].predicateVerdicts` (`M4`).
   - Prints explicit caveat: `"Scope: internal verification and recomputation over packaged run summaries; raw guest/KQL telemetry not bundled."`
   - Exit `0` pass, `2` pass with descriptive-only/pilot/SKU warnings (e.g., missing `n` or `lifecycleAttestation` on pre-`v2` pilot), `1` arithmetic/invariant/maturity/pairing mismatch or `N > 12`.

### 5.2 Resource Bounds (Fail-Closed)
- Max `1,000` evidence JSON files scanned; max `256 KB` per evidence file; max `12` pairs for exact $2^N$ sign-flip enumeration (**`N > 12` fails closed** with explicit `unsupported-sample-size` error until a future minor release specifies a single deterministic SHA-256-seeded 10,000-draw Monte Carlo sign-flip fallback); max JSON nesting depth `8`.

### 5.3 Required Deterministic CI Fixtures (100% Pass, Offline)
- Golden-vector textbook fixtures for `exact-hf7` quantiles (including integer `h` short-circuit with `+inf` at `k+1`) & IQR, Bessel-Popoviciu (even `n`, odd `n`, `n=1` skipped, violation caught), rounding-safe degeneracy (`iops` `min=max=100, stddev=1` passes; `stddev=2` fails), exact `Fraction` paired sign-flip (unit invariance `s` vs `ms`, `N=5` floor `0.0625` & `inversionCi95: null`, `N=6` floor `0.03125`, `N=6` with 1 zero tie `0.0625`, `N=7` with 1 zero tie `0.03125` failing Holm `m=3`, `N=8` with 1 zero tie `0.015625` passing Holm `m=3`), inversion CI (including non-contiguous convex-hull flag), Holm–Bonferroni (`m=1,2,3,6`), Clopper–Pearson (`k=N=5 -> 0.5493`, `k=N=6 -> 0.6070`, `k=N=7 -> 0.6518`, `k=0 -> 0.0`), zero-variance Spearman (`None`, not `1.0`), `C21` all-N/A plane (interim `v1`: `coverage: 0.0, assessed: 0, score: null, notApplicable: checks`; `v2`: `coverage: null`).
- Anti-circularity & pairing fixtures: 5 runs sharing 1 `batchId` stay `pilot`; 5 runs with duplicate `rawArtifactSha256` stay `pilot`; 5 runs with any `lifecycleAttestation` flag `false` (teardown, residual meters, `go batch`, or `T+3d`) stay `pilot`; many-to-1 `pairedBaselineId` rejected; `N = 6` run tests only `primaryEndpoint`; `rttMs.p95=999` with `agrees` rejected (`v2`); `gap:` claim with `agrees` rejected (`v2`); `observational` `windowHours=24` against `168h` predicate produces `insufficient` while `synthetic` `windowHours=1` passes window check (`v2`); `scope: "group"` predicate evaluated into `groups[].predicateVerdicts` (`v2`); mismatched `profile.predicatesSha256` raw-file digest rejected (`v2`); `kql-tdigest` with `dailyCapTruncated: true` routes to `invalidated`/`insufficient` (`v2`).
- Exact integer censoring fixture: `n = 20, m_censored = 1` censors `p95` (IEEE-754 trap test!); `n = 21, m_censored = 1` returns finite `x[19]` without `NaN` for `p95` and censors `p99`; `n = 100, m_censored = 1` censors `p99`.
- `twin.py` regression test confirming `maxPassingSessionsPerVcpu` is used (not `sessionsPerVcpuTested`), `MAX_RTT_P95_MS == 150.0`, no hardcoded `30.0 s` logon fail, `mem_bound_per_host` defaults to `0.60` (`0.85` opt-in override only), and `vcpu < 4` emits a multi-session feasibility warning.

---

## 6. `avd-ops` Governance, Pre-Registration Alignment & Locked Decisions

### 6.1 `avd-ops` Deliverables (Phase 1)
1. **`MADR 0059` ([0059-formal-validation-mathematics-and-reproducibility.md](knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md)):** Short, single-page decision adopting formal validation math (`docs/math-spec.md`, `tools/verify_math.py`, golden vectors, no hidden breaking changes, honest "internally verifiable" wording) as a primary family requirement (`0057` is occupied by `0057-m365-copilot-tier1-integration.md`; `0058` by `0058-dual-track-avd-design-and-research-framework.md`).
2. **Dated post-registration amendment to [docs/thesis/research-design.md](thesis/research-design.md):**
   - Timestamp **2026-12-22**; **explicitly disclose** that 1 pre-amendment `C25` pilot record (`bm-20261222-insights-observational-d2asv6`) already existed before this amendment (no confirmatory outcome data seen).
   - Supersede unpaired `N >= 5` Welch/bootstrap text with paired **`N >= 7` default** (`N = 8` when a 3-endpoint Holm family must survive 1 zero tie; `N = 6` single-primary zero-tie budget floor) exact `Fraction` sign-flip for constant additive shift + matched inversion CI + §3.3 N-vs-Holm table, `>= 3` explicit `C17` `batchId`s + `lifecycleAttestation`, `exact-hf7` quantile definition with integer short-circuit, exact integer right-censoring, and ordinal Krippendorff's $\alpha$ primary IRR (re-calibration note for `0.75`).
3. **`scripts/digital_twin/twin.py` constant reconciliation (follow-up code PR):** Fix the five defects documented in §3.4 item 4 (`150.0` RTT, baseline logon, `0.60` default memory headroom with `0.85` opt-in, `maxPassingSessionsPerVcpu`, `vCPU >= 4` warning).
4. **Mandatory `avd-ops` KB & site rebuild/validation commands:** Every `avd-ops` PR touching `docs/knowledge/` or `docs/` runs `python3 scripts/kb/build.py`, `python3 scripts/kb/validate.py`, `python3 -m unittest discover -s scripts/kb`, `node scripts/site/build-docs.mjs`, and `node --test "tests/*.test.mjs"` (or `py -3 .claude/skills/avd-ops-pr-ship/scripts/pr_preflight.py --fix`).

### 6.2 Locked Design Decisions (2026-12-22)
1. **Redacted run-summary packaging:** **Yes** — ship redacted `source: sandbox | lab` `evidence/*.json` files inside `datapackage.json` (excluding `source: estate`) so external readers independently recompute `corpus.json` from packaged run summaries; raw guest/KQL telemetry stays hash-referenced outside the bundle.
2. **Default confirmatory paired sample size:** **`N = 7` pairs** (supports `m <= 3` Holm with 0 ties, and survives 1 zero tie on unadjusted `m = 1` primary). Use **`N = 8` pairs** when a 3-endpoint Holm family must survive 1 zero tie; **`N = 6` pairs** is allowed strictly for single-primary-endpoint (`m = 1`, zero ties) budget-constrained trials (noting post-teardown reruns re-incur fixed/stepped meters).
3. **Pilot record (`bm-20261222-insights-observational-d2asv6.json`) migration:** In Phase 2 `v2`, backfill `n`, `quantileMethod: "kql-tdigest"`, `telemetryIntegrity`, `batchId`, `lifecycleAttestation`, and `sampleHostsCount`/`sampleSessionsCount` from its linked run record, downgrade under-window (`24h < 168h` observational), low-`n`, and `gap:` claims away from `agrees`, and keep the `vcpu < 4` multi-session SKU feasibility warning.

---

## 7. Explicit Non-Goals & Deferred Items

- **`math.json` machine-readable formula registry & `math:` fourth citation primitive:** Deferred until the corpus holds replicated `C25` cells and real `measured` observations warrant automated graph checking.
- **PowerShell parity port (`Verify-Math.psm1`):** Deferred; Python stdlib is the single implementation for now (golden vectors remain language-neutral JSON).
- **Generalized predicate expression language / Cedar / Z3:** Excluded; predicates use only the 6 closed comparators in §3.4.
- **Bootstrap CIs at $N \le 10$, exact-$\Gamma$ Hedges' `g`, Glass's `Delta`, Cliff's `delta` gate, and Gwet's AC2 gate:** Cut (redundant, unstable at small `N`, or non-portable).
- **TOST equivalence testing:** Deferred until a specific non-inferiority/equivalence claim is pre-registered with explicit margin $\Delta$ and power calculation.
- **Public `avd-ops.dev` interactive verification portal:** Deferred until Phase 2 `v2` ships real replicated data.
- **Formal per-estate `k`/`l`-anonymity privacy guarantees at `N = 5`:** Removed; `source: estate` stays offline-quarantined by policy.
- **`N > 12` Monte Carlo sign-flip fallback:** Deferred; Phase 1/2 fails closed on $N > 12$ until a deterministic SHA-256-seeded implementation is specified.

---

## 8. Review & Red-Team History

1. **Multi-lab design review panel (2026-12-22, 2 rounds, `opencode-go/gpt-6-luna` + `claude` `sonnet`, non-PAYG):** Caught the `p_min = 2^(1-N)` vs. Holm–Bonferroni conflict, sign-test CI discreteness, Bessel-corrected Popoviciu bound, Hedges' `g` negligible difference, non-portable bootstrap, hidden contract narrowing invisible to `diff_bundle.py`, YAML exclusion from `datapackage.json`, vacuous `k`/`l`-anonymity at `N = 5`, and "internally verifiable" scope framing. All quantitative claims verified in Python.
2. **Round 1 3-lens red-team (`flash`, 2026-12-22):** `0 CRITICAL`, `6 HIGH`, `6 MEDIUM`, `2 LOW` — all 14 findings applied (`minWindowHoursByTier` scoping, explicit `C17`/`C25` schema reconciliation, `primaryEndpoint` mandate, exact integer right-censoring, structured YAML `predicates:` + compound/`experienceGate` rules, verifier `KNOWN` + `diff_bundle.py` `if`/`then` + interim `v1` `|A_p| == 0` rules, non-linear fixed/stepped spend separation, `telemetryIntegrity`, `twin.py` `0.60` default + `vCPU >= 4` warn, MADR renumbering, paired test/CI alignment + 1-to-1 bijection, rounding-safe degeneracy, teardown/spend-gate check, and `N > 12` fail-closed).
3. **Round 3 independent external red-team (`opencode-go/gpt-6-luna`, 2026-12-22, non-PAYG):** `0 CRITICAL`, `4 HIGH`, `5 MEDIUM` — all 9 findings applied:
   - Relabeled sign-flip inversion CI as exact for a **constant additive shift** $\delta$ (not weak population mean null under heterogeneous pair effects).
   - Fixed `N = 7` zero-tie Holm claim (`m = 1` unadjusted only; `N = 8` required for `m = 3` surviving 1 zero tie).
   - Added redacted `experiment.lifecycleAttestation` (`tornDownClean`, `residualMetersZero`, `goBatchApproved`, `tPlus3Reconciled`) so `--corpus` verifies teardown & spend-gate linkage offline.
   - Separated `scope: "run"` vs. `scope: "group"` predicate evaluation units (`groups[].predicateVerdicts` in `corpus.json`).
   - Added exact integer `h` short-circuit in `exact-hf7` to prevent `0 * (+inf) = NaN`.
   - Set `N = 5` inversion CI to `null` (`unbounded-insufficient-N`), added `ciContiguous` convex-hull disclosure, and relabeled the table's median sign-CI column.
   - Replaced absolute $\epsilon = 10^{-12}$ with exact `fractions.Fraction` arithmetic (unit-invariant).
   - Defined `profile.predicatesSha256` normatively as raw SHA-256 of the immutable bundled `predicates.json` file bytes.
   - Explicitly documented the post-teardown lifecycle assumption behind duplicate-batch fixed/stepped meter costs.
