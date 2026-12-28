# T7 (Proposed): Empirical AVD performance, right-sizing, and UX-bounded FinOps

- **Program:** Program 05
- **Status:** `proposed` (`proposed` | `pre-registered` | `active` | `supported` | `partially-supported` | `falsified`)
- **Domain:** `benchmarking`
- **Locked date:** `null` (working pre-registration draft; open for refinement, offline calibration sweeps, and red-teaming before locking)
- **Companion ADRs:** [ADR 0035](../knowledge/decisions/0035-unretire-avd-benchmark-and-formalize-research-boundaries.md), [ADR 0041](../knowledge/decisions/0041-platform-agnostic-dual-ended-benchmark.md), [ADR 0052](../knowledge/decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.md), [ADR 0059](../knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md), and [ADR 0060](../knowledge/decisions/0060-windows-user-digital-twin-workload-track.md)
- **Registry entry:** [theses.yaml](theses.yaml) (`T7`)
- **Program index:** [README.md](README.md)

> Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
> This document states claims the project intends to test once locked. Because `T7` is `proposed`,
> all quantitative targets below are starting priors (`standing: prior`) subject to refinement
> before pre-registration lock.

> **Execution sequencing note (2026-12-24):** Under the 6-month execution plan
> ([README.md](README.md#portfolio-consolidation-and-6-month-execution-plan-2026-12-24)), `T7` is
> `gated-active`: the offline parametric sweep proceeds immediately, while live `C25` benchmark
> runs piggyback onto `FederalAVD` lab pools only **after** `T1` clears its 3-run
> `Invoke-FederalAvdDeploy.ps1` gate.

## 1. Abstract and thesis statement

Static per-vCPU sizing heuristics (such as generic `6 / 4 / 2 users/vCPU` rules of thumb) and
utilization-only FinOps recommendations misprice modern Azure Virtual Desktop (AVD) estates.
End-user experience (`P95` logon time, `P95` input delay, RTT, and session stability) degrades
non-linearly at workload-specific **"knees of the curve"** driven by CPU/memory contention, OS and
security-agent overhead, logon storms, and FSLogix metadata IOPS. Meanwhile, published load-test
reports are frequently paywalled or non-reproducible, leaving practitioners without pinned scripts,
OS configurations, or run-level statistics they can inspect or re-run.

**Thesis (`T7`, proposed).** Pairing **open, reproducible `C25` performance curves** (measuring
actual capacity strictly beneath hard UX pass gates) with a **unified UX-bounded economic frontier**
over `$/good-user-hour` outperforms static vendor sizing rules and utilization-only cost cutting on
both user experience and total monthly spend. By keeping the economic frontier decoupled from
pluggable comparison modules — covering `PAYG + autoscale` vs. `1-yr/3-yr RI or Savings Plan +
always-on`, `Pooled Multi-Session AVD` vs. `Personal AVD` vs. `Windows 365 Enterprise / Frontline`,
and compute/OS-disk/profile-storage/GPU tiers — one unified framework replaces ad-hoc calculators
while feeding an open empirical corpus capable of promoting or demoting `avd-assess` gold standards.

### Clean boundary with `T4`

- **`T4` (Design Philosophies):** Governs *which* declared operating philosophy an estate chooses
  and flags standing-meter leaks (`FOR`) and unused entitlements (`EAR`).
- **`T7` (Performance & Right-Sizing):** Governs *how hard* hosts can safely be packed empirically
  (`C25` knees) and minimizes *active* `$/good-user-hour` across scheduling, commitment, and
  delivery alternatives without regressing UX.

## 2. Three-layer conceptual model and mathematical definitions

### 2.1 Layer 1 — Empirical Performance Envelope (`C25`)

Capacity is valid **only beneath hard UX pass gates** — never raw session count alone. Define
`maxPassingSessionsPerVcpu` for a pinned configuration cell `(osImage, vmSku, osDiskType,
wdotProfile, securityStack, profileStorageSku, workloadProfile)` as the highest tested density
where independent `C25` runs pass every locked UX bound (`P95` logon, `P95` input delay, RTT, and
error/crash limits) with `experiment.runRecordRef` and `experiment.rawArtifactSha256` recorded.

Steady-state concurrency (`multisession-density`) is evaluated separately from burst and storage
saturation profiles (`host-logon-storm`, `storage-fslogix-io`) because metadata IOPS, handle
limits, and CPU scheduling bursts often trip UX failure before steady-state CPU/RAM alerts fire.

**Pinned open workload generator contract.** Under
[ADR 0060](../knowledge/decisions/0060-windows-user-digital-twin-workload-track.md),
[user-digital-twin-spec.md](../user-digital-twin-spec.md),
[rpa-workload-spec.md](../rpa-workload-spec.md), and
[avd-benchmark-v2-spec.md](../avd-benchmark-v2-spec.md):

- **Deterministic, offline execution (never LLM-per-step for load):** Multi-session load and
  FSLogix soak run standalone, offline, MIT-only `cmu-sei/GHOSTS` (`Ghosts.Client.Universal`,
  pinned `v9.9.2` / `5f630d87`, emitting `extensions.generator.kind: "user-twin"` with
  `profile.manifestCommit`), complemented by the minimal `FlaUI` `net48` micro-UI timing baseline
  and the isolated driver-VM `host-logon-storm` transport bookend (`msrdc` + `Devolutions/MsRdpEx`
  or Playwright Web Client).
- **Reference-workload framing (external validity boundary):** The four persona profiles (`light`,
  `medium`, `heavy`, `power`) are **standardized, open, reproducible reference workloads** (fixed
  stress curves enabling apples-to-apples comparisons across SKUs, WDOT, and security stacks) —
  **not** empirically calibrated models of enterprise user behavior. Behavioral telemetry calibration
  remains out of scope for the 6-month zero-human-study window.
- **Right-censoring & telemetry integrity (`ADR 0059` `C25` `v2`):** Watchdog-enforced step timeouts
  (`AvdUserTwin.psm1`) must emit `censoredLowerBound` / `stepTimeoutSec` and `telemetryIntegrity`
  rather than silently dropping timed-out steps from `P95` summaries.

### 2.2 Layer 2 — Unified UX-Bounded Economic Frontier (`$/good-user-hour`)

Given estate utilization inputs `(N_users, concurrency_ratio, active_hours_per_month, pool_type)`,
Layer 2 solves one constrained economic objective:

$$\min_{c \in \mathcal{C}} \;\; \text{CostPerGoodUserHour}(c) = \frac{\text{MonthlyCompute}(c) + \text{MonthlyStorage}(c) + \text{MonthlyLicenseOrService}(c) + \text{IncludedOverhead}(c)}{N_{\text{users}} \cdot \text{active\_hours\_per\_month}}$$

subject to `c` satisfying measured `C25` UX pass gates from Layer 1.

Pluggable comparator families $\mathcal{C}$ evaluate inside this exact same objective without
rewriting `T7`:

1. **Commitment & scheduling comparators:** `PAYG + Autoscale` (`MinActive`, `Start VM on Connect`,
   scaling plans) vs. `1-yr / 3-yr Reserved Instances (RI)` or `Savings Plans + Always-On`,
   reporting exact break-even `active_hours_per_month`.
2. **Delivery-model comparators:** `Pooled Multi-Session AVD` vs. `Personal Single-Session AVD` vs.
   `Windows 365 Enterprise / Frontline (Dedicated & Shared)`, mapping exact crossover regions over
   `(N_users, active_hours_per_month, measured density)`.
3. **Compute, OS disk, profile storage, and GPU tiers:** VM SKU generations (v5/v6, AMD/Intel),
   Ephemeral vs. Managed OS disks, Azure Files Provisioned v1 vs. v2, and dedicated/fractional GPU
   profiles.

**Apples-to-apples disclosure invariant:** Every comparison (especially `AVD vs. Windows 365` and
`PAYG vs. RI/SP`) must explicitly declare which shared AVD standing overhead (`FOR` from `T4`),
management labor/platform overhead, and Microsoft licensing entitlements are included or excluded,
pinned to a dated Azure Retail Prices API snapshot (`azure-mcp`).

### 2.3 Layer 3 — Open Empirical Corpus and Gold Standing

Redacted `sandbox`/`lab` `C25` run summaries (`source: estate` remains offline-quarantined per
`research-design.md` §6) aggregate in `avd-assess/benchmarks/corpus.json` (`N >= 5` distinct
`runRecordRef`s for `replicated` standing). Thresholds in `avd-assess/gaps/gold-standards.md`
promote or demote strictly from reproducible corpus records — never vendor estimates or memory.

## 3. Proposed hypotheses (`H7.1`–`H7.5`)

All thresholds below are initial priors (`standing: prior`) open for calibration before locking.

| ID | Hypothesis | Measure | Falsifier | Target / Prior |
|---|---|---|---|---|
| **H7.1** | Static heuristic gap (knee of the curve) | Difference between measured `maxPassingSessionsPerVcpu` under locked `P95` UX gates and static `6/4/2 u/vCPU` rules on modern Win11 + security-agent workloads | Measured safe density matches static rules within `+/- 10%` across tested workload profiles | Material divergence detected (`> 10%`, `standing: prior`) with pinned knee curve |
| **H7.2** | Single-factor performance sensitivity | `ADR 0059` exact paired sign-flip (`N >= 7` pairs default) over single factors: `vmSku`, `osDiskType`, `wdotProfile`, `encryptionAtHost`, security stack, `profileStorageSku` | Reproducible `C25` runs cannot separate factor effects from run-to-run noise | Exact paired deltas + matched inversion CIs reported per factor |
| **H7.3** | Burst & storage saturation cliff | First-breached limit under `host-logon-storm` and `storage-fslogix-io` sweeps vs. steady-state CPU/RAM utilization alerts | Steady-state CPU/RAM utilization consistently alerts before UX/IOPS/handle saturation | Identify & reproduce burst/metadata cliff thresholds (`standing: prior`) |
| **H7.4** | Unified UX-bounded FinOps frontier | Modeled + `C25`-constrained `$/good-user-hour` across pluggable comparators (`PAYG vs. RI/SP`, `autoscale vs. always-on`, `AVD vs. Windows 365`, SKU/storage right-sizing) | Static default sizing matches or beats UX-bounded frontier on both cost and `P95` UX, or crossover lacks apples-to-apples disclosure | Exact crossover maps + lower `$/good-user-hour` with zero `P95` UX regression (`standing: prior`) |
| **H7.5** | Open corpus & gold-standing reproducibility | Provenance-pinned `C25` runs aggregated in `avd-assess/benchmarks/corpus.json` evaluated via `tools/verify_math.py` | Independent re-runs fail to reproduce corpus standing or fail offline math verification | `100%` internally verifiable bundles (`N >= 5` distinct runs for `replicated`) |

## 4. Threshold calibration and validation protocol

Before moving `T7` from `proposed` to `pre-registered`:

1. **`$0` offline parametric crossover sweep:** Build a pure-stdlib, SHA-256-pinned simulator
   backed by live `centralus` Azure Retail Prices API snapshots (`azure-mcp` `pricing_get`) covering:
   - `PAYG + Autoscale` vs. `1-yr / 3-yr RI / Savings Plan + Always-On` break-even hours/month.
   - `Pooled AVD` vs. `Personal AVD` vs. `Windows 365 Enterprise / Frontline` crossover surfaces
     (with explicit `FOR` inclusion toggle from `T4`).
   - SKU generation (`v5` vs. `v6`) and storage tier (`Provisioned v1` vs. `v2`) sensitivity.
2. **Spend-gated `C25` variance pilots:** Run 3-run variance pilots per workload profile in
   `avd-benchmark` (explicit owner approval `go batch <id> $<total>`) to size between-run
   dispersion before setting confirmatory sample floors.
3. **Confirmatory paired trials (`ADR 0059`):** Execute `N >= 7` paired runs per arm (default for
   `m <= 3` Holm family; `N = 8` when surviving 1 zero tie) verified offline by
   `avd-assess/tools/verify_math.py`.

## 5. Protocol card (`H7.1`–`H7.5`)

| ID | Unit of analysis | Factor and levels | Held constant | Primary outcome | Sample size / stopping rule | Falsifier |
|---|---|---|---|---|---|---|
| **H7.1** | Workload density sweep (`C25`) | Session concurrency step-up vs. static `6/4/2 u/vCPU` rule | Pinned OS image, SKU, region, workload script, security stack | `maxPassingSessionsPerVcpu` under locked `P95` UX gates | Sweep to first UX gate breach + replicate knee (`N >= 3` initially) | Safe density within `+/- 10%` of static rule across all tested profiles |
| **H7.2** | Paired `C25` A/B run record | One factor varied (`vmSku`, `osDiskType`, `wdotProfile`, `encryptionAtHost`, security stack, `profileStorageSku`) | All other inputs & workload script | `P95` logon, `P95` input delay, CPU/RAM/user, density | 3-run pilot, then `ADR 0059` paired sign-flip (`N >= 7` pairs default) | Paired test fails to separate effect from run noise or invalidates telemetry |
| **H7.3** | Burst / I/O `C25` trial | Ramp profile (`host-logon-storm`, `storage-fslogix-io`) | Pinned host pool, storage SKU/tier, SMB caching | First limit breached (metadata IOPS, handles, CPU burst, UX) | Ramp matrix until UX/limit breach across `>= 2` storage tiers | Steady-state CPU/RAM alerts reliably precede UX/storage cliffs |
| **H7.4** | Estate utilization cell × comparator | `(N_users, concurrency, active_hrs/mo)` × (`PAYG`/`RI`/`SP`, `autoscale`/`always-on`, `AVD`/`Win365`) | Live Retail Prices snapshot + explicit `FOR`/license mask | `$/good-user-hour` + break-even crossover coordinates | Full offline parametric grid + spot-check against settled `C17` bills | Static heuristic beats frontier on cost & UX, or hidden cost subsidy found |
| **H7.5** | `corpus.json` cell / `gold-standards` entry | Provenance-pinned `C25` bundles | `verify_math.py` + `check_evidence.py` | Offline verification pass & `replicated` standing (`N >= 5`) | Continuous per release | Bundle fails offline verification or fails replication parity |

## 6. Evidence status and repo lane ownership

- **`avd-ops`:** `T7` manuscript, future offline crossover simulator record, and ADRs (`0035`,
  `0041`, `0052`, `0059`, `0060`).
- **`avd-assess`:** `C25` contract schema, `benchmarks/corpus.json`, `gaps/gold-standards.md`, and
  `tools/verify_math.py`.
- **`avd-benchmark`:** Tier 1 synthetic & control-plane probes (`ExternalAttach` on
  `Azure/FederalAVD` lab pools) plus the `user-twin` MIT-only standalone offline workload track
  (Phase 1 offline schemas, persona templates, ACL delta, and watchdog tests landed at `$0`;
  Phase 2a non-browser Commercial validation passed in `b20261228-0905` with redacted `C25 v2`
  pilot record `bm-20261228-multisession-density-d2asv6` in
  [`avd-assess#216`](https://github.com/avd-ops/avd-assess/pull/216); `usgov`/`ussec`/`usnat`
  remain `[verify in cloud]` and Phase 2b interactive/browser handlers remain pending). Every live
  run is spend-gated with mandatory teardown verification.
- **`avd-current-state`:** Read-only estate utilization, sizing, and cost-ledger collection feeding
  Layer 2 comparisons.
- **Current status:** **`proposed` (not yet locked).** Eleven live `C25 v2` pilot records from `ExternalAttach` runs on `Azure/FederalAVD` (`Standard_D2as_v6`) are merged in `avd-assess` across 6 corpus groups ([`#200`](https://github.com/avd-ops/avd-assess/pull/200), [`#202`](https://github.com/avd-ops/avd-assess/pull/202), [`#203`](https://github.com/avd-ops/avd-assess/pull/203), [`#206`](https://github.com/avd-ops/avd-assess/pull/206), plus the `profileStorageSku` corpus grouping fix and `obs:azure-files-provisioned-v2-smb-tier-cliff` in [`avd-assess#210`](https://github.com/avd-ops/avd-assess/pull/210)):

| Pilot Cell / Profile (`Standard_D2as_v6`) | `N` | Standing | Measured `C25 v2` Summary | Source |
|---|---:|---|---|---|
| `storage-fslogix-io` (`profileStorageSku: none`, local P10 OS disk) | 2 | `pilot` | Read `4040.25-6805.55` p50 IOPS (`0.147-0.273 ms` p50); write `471.0-678.25` p50 IOPS (`1.573-2.123 ms` p50) | [`#200`](https://github.com/avd-ops/avd-assess/pull/200), [`#202`](https://github.com/avd-ops/avd-assess/pull/202) |
| `control-plane-autoscale` | 2 | `pilot` | `coldBootToAvailableSec` `107-139 s`; `drainToDeallocateSec` `33-34 s` | [`#200`](https://github.com/avd-ops/avd-assess/pull/200), [`#202`](https://github.com/avd-ops/avd-assess/pull/202) |
| `insights-observational` (sandbox runs) | 4 | `pilot` | `inputDelayMs p95 = 0.0 ms`; `cpuPct p95 = 53.95-80.18%` | [`#200`](https://github.com/avd-ops/avd-assess/pull/200), [`#202`](https://github.com/avd-ops/avd-assess/pull/202) |
| `storage-fslogix-io` (`PremiumV2_LRS`, `100 GiB` SSD SMB, `3100 IOPS / 110 MiB/s`) | 1 | `pilot` | QD=1 4 KiB (`n=6`): `538.75` R / `445.55` W p50 IOPS (`1.859 / 2.244 ms` p50; `2.021 / 3.240 ms` p95) | [`#203`](https://github.com/avd-ops/avd-assess/pull/203), [`#210`](https://github.com/avd-ops/avd-assess/pull/210) |
| `storage-fslogix-io` (`StandardV2_LRS`, `100 GiB` HDD SMB, `1020 IOPS / 62 MiB/s`) | 1 | `pilot` | QD=1 (`n=6`): `563.1` R / `321.75` W p50 IOPS (`1.777 / 3.108 ms` p50; `2.565 / 5.031 ms` p95); multi-stream ramp (`QD=1 -> 16 -> 32`, `n=3`): `411.5 R / 307.3 W` (`2.43 / 3.26 ms`) -> `986.7 R / 685.1 W` (`16.22 / 23.35 ms`, `6.7x-7.2x`) -> `1143.9 R / 805.9 W` (`27.98 / 39.71 ms`, `11.5x-12.2x`) | [`#206`](https://github.com/avd-ops/avd-assess/pull/206), [`#210`](https://github.com/avd-ops/avd-assess/pull/210) |

  Zero replicated `C25` groups exist yet (`N=1` per SMB tier, `N=2` autoscale, `N=2` local P10, `N=4` observational — all remain `pilot`; `replicated` standing requires `N >= 5` independent runs across `>= 3` batches). The `$0` offline parametric crossover simulator ([T7-crossover-sweep.md](T7-crossover-sweep.md), `scripts/finops/t7_crossover_sim.py`) is complete over a SHA-256-pinned `2026-12-26` `centralus` pricing snapshot. Next prerequisites before locking `T7` as `pre-registered`: the two-tier `H7.3` SMB pilot ([`#203`](https://github.com/avd-ops/avd-assess/pull/203)/[`#206`](https://github.com/avd-ops/avd-assess/pull/206), [`avd-assess#210`](https://github.com/avd-ops/avd-assess/pull/210)) is completed, and only spend-gated variance / replicated (`N >= 5`) pilots remain before locking `T7`.

## 7. Amendments

Append dated amendment notes here after `lockedDate` is set without rewriting locked text above.
