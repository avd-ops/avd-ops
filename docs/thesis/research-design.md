# Pre-registered research design and experimental protocol

- **Status:** draft 0.1, 2026-12-09. Companion execution protocol to [thesis.md](thesis.md).
- **Scope:** Foundation evaluation (`T1`, `T2`), statistical corpus aggregation (`C25`), `C21` scoring validity, privacy threat modeling, and external replication (`H1.4`) under [decision 0034](../knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md).

> Personal project, not for production, as is, not affiliated with the author's employer,
> Liquidware or Microsoft. Every cloud run uses priced sandbox batches and explicit owner
> approval (`go batch <id> $<total>`).

---

## 1. Pre-registered protocol cards (`T1` and `T2`)

Every run enters the empirical record only when committed before execution with a fixed unit of analysis, primary metric, sample size $N$, and falsifier.

| ID | Unit of analysis | Factor & levels / manipulation | Held constant | Primary outcome & gate | Sample size $N$ & stopping rule | Falsifier |
|---|---|---|---|---|---|---|
| **H1.1** | Complete orchestrator run (`C17` `runRecordRef`) | Clean greenfield deploy + teardown across folded `planes/` | Pinned `avd-landing-zone` commit, SKU (`Standard_E4s_v5` / `D8s_v5`), region | Exit code `0`, `0` orphan resources post-teardown | **Half A:** 3 consecutive runs initially; expand to $N \ge 5$ for replication | Any run fails or leaves a resource behind |
| **H1.2** | Post-deploy capture run (`C11` + `rebuild-map.json`) | Read-only collection over a freshly deployed H1.1 stamp | Same pinned deployment inputs and `-Planes` set | Share of recoverable parameters reconstructed accurately | Paired 1:1 with each H1.1 run ($N \ge 3$–$5$) | Any deployed parameter missing or mismatched |
| **H1.3** | Fresh deployment (`C21` `assessment.json`) | Two or more independent clean deployments from identical inputs | Pinned `avd-assess` `method.json` and `avd-landing-zone` inputs | Exact `C21` pillar scores, plane scores, and check outcomes | $N \ge 2$ clean deployments (test-retest); expand with H1.1 | Two clean runs from identical inputs score differently |
| **H1.4** | Independent external deployment & assessment | Independent colleague on a separate Azure subscription using public docs only | Same pinned release tags (`avd-assess`, `avd-landing-zone`, `avd-current-state`) | Successful deploy + `C11`/`C21` parity with author's baseline | $N \ge 1$ independent external replication | External replicator cannot finish from public docs or gets a different `C21` score |
| **H1.5** | Drift injection trial (`C11` drift diff) | Out-of-band planted configuration changes across control planes (5 known faults) | Deployed baseline from H1.1; read-only `avd-current-state` | Detection rate (recall) and false-alarm count | 5 planted faults across $N \ge 2$–$3$ independent drift cycles | Any planted change missed, or $\ge 1$ unplanted false alarm |
| **H1.6** | Recovery drill (`C17` recovery run) | Declared failure drill (`R0` rebuild / `R1` restore anywhere) | Pinned `avd-landing-zone` recovery spec and profile share | Measured RTO ($\le 60$ min *proposed*) and RPO verification | $N \ge 3$ recovery drills across Half A proof gate | Needs undocumented steps or RTO exceeds target |
| **H2.1** | `dimensions.yaml` / `method.json` check | Automated CI provenance graph check | `avd-assess` `tests/check_method.py` & `check_dimensions.py` | 100% rows trace to `ref:`, `obs:`, or `gap:` | Continuous per commit (deterministic) | Any row asserts a threshold without citation or gap |
| **H2.2** | Upstream corpus item (`WAF AVD` + `CAF AVD` union) | Static mapping audit against pinned upstream checklists | Pinned `avd-assess` release bundle | Share of corpus items mapped to a row or documented out-of-scope | Measured per release | Corpus item lacks both a dimension row and scope note |
| **H2.3** | Pinned upstream reference | Weekly pin-drift check (`scripts/check_pins.py`) | Pinned `references/*.yaml` | Median pin age & time from upstream drift to PR | Weekly schedule | Pin drifts silently without an issue within 7 days |
| **H2.4** | Attested release bundle (`avd-assess-<ver>.zip`) | Offline verification on air-gapped runner | `datapackage.json` + `tools/avd_assess_bundle.py` / `.psm1` | Pass/fail of byte-identity & schema checks offline | Every tagged release | Release fails offline manifest verification |
| **H2.5** | Foundation run with malformed/absent guidance | Fault-injection test: corrupt, stale, or missing upstream JSON | Foundation collector/deployer defaults | Run succeeds on defaults and logs source precedence | Automated offline & Half A fault suite | Run crashes or applies unchecked guidance |
| **H2.6** | Disagreement observation (`verdict: disagrees`) | Empirical finding contradicting a pinned upstream claim | `avd-assess` `observations/*.yaml` (`evidenceKind: operational | measured`) | 100% of contradictions recorded and tracked | Continuous | Contradiction encoded silently in IaC without an observation |

---

## 2. Two-half execution roadmap under Decision 0034

[Decision 0034](../knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) retires `avd-benchmark` read-only and parks `T3` ([decision 0030](../knowledge/decisions/0030-bounded-rsi-loop.md), [decision 0031](../knowledge/decisions/0031-digital-twin-architecture.md)) until the core deploy, drift, and recovery loop passes end-to-end. This design splits empirical execution accordingly:

1. **Half A (inside Decision 0034 — immediate priority):**
   * Instrument the queued core proof-gate runs (`avd-landing-zone` deploy/teardown, `avd-current-state` capture/drift, and BCDR recovery drills) so every run writes a `C17` run record and, where applicable (boot, logon, density on the dev pool), a `C25` telemetry record carrying `experiment.runRecordRef` and `experiment.rawArtifactSha256`.
   * Repeat Half A runs ($2$–$3+$ passes) to establish initial run-level replication for `H1.1`, `H1.2`, `H1.3`, `H1.5`, and `H1.6`.
2. **Half B (Tier 1 A/B trials — deferred until 0034 gate clears):**
   * Single-factor controlled A/B experiments (`multisession-density`, `storage-fslogix-io`, `host-logon-storm`), changing **one factor per comparison** (`wdotProfile`, `encryptionAtHost`, `osDiskType`, `defenderCacheMaintained`, or `vmSku`) while holding all other parameters constant.
   * **Replication count $N$ policy:** Conduct a **3-run variance pilot** per profile to measure between-run dispersion ($\hat{\sigma}_{\text{run}}$) of the primary `p95` metric, then set $N$ by power calculation with a hard floor of **$N \ge 5$ distinct run records per arm**.
   * Harness placement (un-retiring `avd-benchmark` vs. folding `Invoke-AvdBenchmark.ps1` into `avd-landing-zone` / `avd-current-state`) requires an explicit maintainer decision once the 0034 gate opens.

---

## 3. Pre-registered statistical analysis plan

The corpus aggregator (`avd-assess/scripts/build_benchmarks.py`) is pre-registered before data collection and implements run-level inference:

1. **Unit of analysis:** One `C25` JSON file equals one independent run with a unique `experiment.runRecordRef`. Within-run telemetry sample counts (`n`, e.g. PerfMon samples over a window) are serially autocorrelated and are recorded solely as descriptive statistics—never as independent degrees of freedom.
2. **Corpus maturity gates:**
   * `pilot`: Fewer than 5 distinct `runRecordRef`s in a cell.
   * `replicated`: $\ge 5$ distinct `runRecordRef`s in the same configuration cell, each carrying `n` and dispersion (`stddev`, `iqr`, `ci95`, or `p25`+`p75`) plus `rawArtifactSha256`.
   * `field-validated`: $\ge 3$ independent consenting `source: estate` records with `n` and dispersion.
3. **Arm-level A/B comparisons:** For paired `baseline` vs. `treatment` arms sharing a `factor`, compute over per-run `p95` and `p50` summaries:
   * Run-level **Welch's $t$** with Welch-Satterthwaite degrees of freedom (`df`, typically $4$–$8$ for $N=5$),
   * Deterministic **95% percentile bootstrap confidence interval** (`bootstrapDiffCi95`, 2,000 resamples, fixed seed) on the difference of run medians,
   * Standardized effect sizes: **Hedges' $g$** (small-sample bias-corrected) and non-parametric **Cliff's $\delta$**.

---

## 4. Construct validity plan for `C21` scoring

Before formalizing `C21` scoring weights beyond the current hypothesis (`high: 3, medium: 2, low: 1, warn: 0.5`):

1. **Outcome discrimination:** Completed offline in `avd-assess` (`7fdba39`, PR #110): moved 22 structural checks in `method.json` from `warn` to `gap` (`46` `gap`, `24` `warn`) and added `tests/check_scoring.py` proving every pillar can score below `0.50` (`pass`, `warn`, `gap`, `unknown`, `not-applicable`). Remaining: bump `avd-current-state` to `7fdba39` (updating the three affected Pester assertions in `Assess.Tests.ps1` / `Facts.Tests.ps1`) and exercise end-to-end fixture suites.
2. **Test-retest reliability (`H1.3`):** Score two independent clean deployments from identical inputs and verify identical `C21` scores.
3. **Convergent validity:** Because sandbox environments lack production incident tickets, validate `C21` discrimination against two independent criteria: (a) detection/degradation under planted out-of-band faults (`H1.5`), and (b) conformance with `C25` `p95` experience gates and an independent Well-Architected Assessment criterion (`H2.2`).
4. **Sensitivity analysis:** Report score stability across alternative severity weightings (e.g., `[1, 2, 3]` vs. `[1, 3, 9]` vs. unweighted) rather than treating weights as ground truth.

---

## 5. Independent external replication (`H1.4`) & `make replicate` checklist

To test `T1` without author bias, an independent peer colleague executes the foundation loop on a separate Azure subscription using **only public documentation and pinned releases**:

1. **Pinned inputs:** Record exact release tags / commits of `avd-ops` docs, `avd-assess` (`datapackage.json` verified via `avd_assess_bundle.py`), `avd-landing-zone`, and `avd-current-state`.
2. **Environment isolation:** Separate Azure subscription and Entra tenant (no shared author state, no private notes or private vault access).
3. **Execution steps (`make replicate`):**
   * Run preflight validation (`avd_deployment_validator.ps1 -Mode PreDeployment`).
   * Deploy the baseline landing zone with a priced batch (`go batch ...`) and capture the `C17` run record.
   * Run `avd_current_state_collector.ps1` (`C11`) and `-Assess` (`C21`), plus `avd_deployment_validator.ps1 -Mode PostDeployment`.
   * Run teardown with evidence (`-TeardownLogs Keep`) and verify zero residual billable resources.
4. **Submission artifacts:** Submit redacted `C11`, `C21`, `C17`, and (where run) `C25` summaries plus any documentation gaps encountered as a public `kb-feedback` / `H1.4` replication issue.

---

## 6. Privacy threat model & minimum estate band policy

Public `C11` and `C25` records contain no tenant IDs, GUIDs, domains, IPs, or hostnames, enforced by fail-closed regexes and closed enums (`avd-assess/scripts/check_evidence.py`). However, quasi-identifiers (`vmSku`, `osImage`, `profileStorageSku`, `profileAuth`, `networkEgress`, `sampleHostsBand`, `sampleSessionsBand`) create linkage risk for very small real estates:

* **Sandbox / lab (`source: sandbox | lab`):** Contain no real users or organization data; require `experiment.runRecordRef` and `experiment.rawArtifactSha256` for provenance, with no minimum host/session band restriction.
* **Real estates (`source: estate`):** Require explicit owner consent (`consent: true`) and enforce a **small-cell privacy floor** refusing `sampleHostsBand: "1-2"` and `sampleSessionsBand: "1-2"` (minimum accepted bands: `3-9` hosts and `10-25` sessions, unless aggregated across $\ge 3$ estates). Formal $k$-anonymity / $l$-diversity verification over quasi-identifier cells will run once $\ge 5$ distinct estate submissions exist in the corpus.

---

## 7. Related work search protocol & scoped wording boundary

1. **Structured literature search:** Extend [thesis.md §6](thesis.md#6-related-work-and-gap) across **ACM Digital Library**, **IEEE Xplore**, **USENIX**, and **Google Scholar** alongside Microsoft Learn for: (a) VDI/cloud-desktop workload modeling and QoE, (b) remote display protocol performance under NAT/WAN constraints, (c) multi-session VM interference and bin-packing, (d) declarative IaC drift detection, and (e) bounded MAPE-K / human-in-the-loop operations. Record search queries, dates, inclusion/exclusion counts, and DOIs.
2. **Scoped wording exception:** `avd-assess` (`tests/wording.json`) and the published `avd-ops.dev` site (`tests/site.test.mjs`) keep third-party commercial product names strictly prohibited to preserve tool vendor neutrality. Inside `docs/thesis/` only, academic Related Work may name established VDI benchmarking and assessment systems neutrally as scholarly prior art, with **no** feature comparison tables or vendor endorsements.

---

## 8. Threats to validity & AI-assisted authorship audit trail

This design directly operationalizes the threats in [thesis.md §9](thesis.md#9-threats-to-validity):

* **Circularity (`internal`):** Design-alignment observations are tagged `evidenceKind: design, replication: none` and never count toward `validated` or `gold` standing; `H2.2` measures coverage against an external upstream corpus; `H1.4` tests independent replication.
* **No unproven corpus leakage:** The 10 historical `bm-20261110-*` files lacking run-record provenance are quarantined as `source: fixture` under `avd-assess/tests/fixtures/evidence/legacy-c25/`, leaving `benchmarks/corpus.json` at `0` records until traced runs run.
* **AI-drafted, person-approved audit trail:** All model-proposed observation classifications (`evidenceKind`, `replication`), registry standing changes (preserving `demoted` history), and protocol parameters require explicit line-by-line review and approval by the maintainer in pull requests before merge.
