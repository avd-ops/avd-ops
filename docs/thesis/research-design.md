# Pre-registered research design and experimental protocol

- **Status:** draft 0.2, 2026-12-10. Companion execution protocol to [thesis.md](thesis.md).
- **Scope:** Foundation evaluation (`T1`, `T2`), statistical corpus aggregation (`C25`), `C21` scoring validity, privacy threat modeling, and external replication (`H1.4`) under [decision 0034](../knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md), [decision 0035](../knowledge/decisions/0035-unretire-avd-benchmark-and-formalize-research-boundaries.md), [decision 0036](../knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md), and [decision 0042](../knowledge/decisions/0042-native-first-iac-park-avd-hcl-opentofu-port.md).

> Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
> Every cloud run uses priced sandbox batches and explicit owner
> approval (`go batch <id> $<total>`).

> **Post-registration amendment (2026-12-21, ADRs 0051-0053):** Following
> [Decision 0051](../knowledge/decisions/0051-federalavd-alignment-chaining-and-universal-documentation.md),
> [Decision 0052](../knowledge/decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.md),
> and
> [Decision 0053](../knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md),
> `Azure/FederalAVD` is adopted as the default reference Azure AVD deployer via sanitized
> contracts, `avd-landing-zone/bicep/main.bicep` enters maintenance mode (non-Azure `planes/`
> overlays remain active), and `avd-hcl` is permanently retired read-only (no `A2` OpenTofu parity
> port). `avd-benchmark` v2 (`ExternalAttach` on `Azure/FederalAVD` lab pools), any-estate
> `avd-current-state`, and one thin live closed-loop drill across `avd-remediate`,
> `avd-second-brain`, and `avd-swarm` are unblocked ahead of `avd-landing-zone` Half A. All spend
> approvals, deadline teardown rules, the `source: estate` quarantine, and the locked 2026-12-10
> protocol cards and statistical analysis plan below remain preserved verbatim.

> **Post-registration amendment (2026-12-22, Decision 0059 — formal validation math):** Following
> proposed [Decision 0059](../knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md)
> and [formal-validation-math-spec.md](../formal-validation-math-spec.md), this amendment discloses
> that **one pre-amendment `C25` pilot record** (`bm-20261222-insights-observational-d2asv6`) already
> existed before these revisions (no confirmatory outcome data seen). For future confirmatory
> comparisons, the unpaired `N >= 5` Welch/bootstrap defaults in §3 below are superseded by strict
> 1-to-1 paired exact `fractions.Fraction` sign-flip permutation for a **constant additive shift**
> $\delta$ with its matched inversion confidence set: default **`N = 7` pairs** (`m <= 3` Holm with
> zero ties; survives one zero tie on unadjusted `m = 1` primary only), **`N = 8` pairs** when a
> 3-endpoint Holm family must survive one zero tie, and **`N = 6` pairs** strictly for
> single-primary zero-tie budget trials. Replication further requires `>= 3` explicit `C17`
> `batchId` values and redacted `lifecycleAttestation` (`tornDownClean`, `residualMetersZero`,
> `goBatchApproved`, `tPlus3Reconciled`). Quantiles standardize on `exact-hf7` with integer
> short-circuit and exact integer right-censoring; formal `k >= 3` / `l >= 2` privacy-guarantee
> claims at `N = 5` estates are dropped in favor of offline quarantine policy; and ordinal
> Krippendorff's $\alpha$ becomes the primary `L0`–`L3` IRR metric (with threshold re-calibration
> note for `0.75`). The locked 2026-12-10 text below remains preserved verbatim.

> **Post-registration amendment (2027-01-01, ADR 0087):** Superseding the `WAF AVD + CAF AVD`
> corpus wording in §1 (`H2.2`) without modifying the locked 2026-12-10 protocol cards below,
> [Decision 0087](../knowledge/decisions/0087-upstream-map-graph-search-and-blog-sot.md) amends
> `H2.2` to track the pinned **AVD Review Checklist** (`130` items) and active **Microsoft APRL
> AVD advisories** (`4 + 23 = 27` active, frozen by manifest hash in Phase 2 so later upstream
> disables cannot silently shrink the denominator) separately—never pooled—because all 10
> `caf-avd-*` references are `deprecated: true` and redirect upstream (while 9 `waf-*` references
> remain `deprecated: false`). For map second-reader checks (`§5.2`), any 30-row cold cross-family
> AI run is labeled strictly as a pilot packet sanity check (zero PAYG / prepaid quota only), not
> a confirmatory IRR pass; confirmatory human IRR uses Krippendorff's alpha (ordinal for `L0`–`L3`
> per Decision 0059; set-distance or nominal/binary per-pair for closed multi-label map links)
> with 95% CIs. Phase 2 search abstention (`§5.5`) sets a separate negative-only floor of `>= 59`
> independent in-domain AVD unanswerable queries requiring **0 false answers** for the exact
> one-sided 95% Clopper-Pearson upper bound (`4.95% < 5%`; `300` with 0 false answers targets `< 1%`).

---

## 1. Pre-registered protocol cards (`T1` and `T2`)

Every run enters the empirical record only when committed before execution with a fixed unit of analysis, primary metric, sample size $N$, and falsifier.

| ID | Unit of analysis | Factor & levels / manipulation | Held constant | Primary outcome & gate | Sample size $N$ & stopping rule | Falsifier |
|---|---|---|---|---|---|---|
| **H1.1** | Complete orchestrator run (`C17` `runRecordRef`) | **A0:** standalone pinned plane runs (`0034`); **A1:** folded `avd-landing-zone/planes/` (**Half A** completes at `A0`–`A1`, with **A2** `avd-hcl` OpenTofu parity evaluated post-unpark per [decision 0042](../knowledge/decisions/0042-native-first-iac-park-avd-hcl-opentofu-port.md)) | Pinned repo commit, preflight-verified SKU (`Standard_D2as_v6` baseline; fallback documented per regional quota), region (`centralus`) | Exit code `0`, `0` run-scoped orphan resources post-teardown (outside standing run store) | **Half A:** 3 consecutive runs initially; expand to $N \ge 5$ for replication | Any run fails, triggers deadline/TTL sweeper without cleanup, or leaves run-scoped resources behind |
| **H1.2** | Post-deploy capture run (`C11` + `rebuild-map.json`) | Read-only collection (`Reader`-scoped identity) over a freshly deployed H1.1 stamp | Same pinned deployment inputs, `-Planes` set, and frozen 55-parameter manifest ([`avd-current-state/rebuild/lz-parameters.json`](https://github.com/avd-ops/avd-current-state/blob/main/rebuild/lz-parameters.json) at `2c441569`) | Share of the 55 recoverable parameters reconstructed accurately | Paired 1:1 with each H1.1 run ($N \ge 3$–$5$) | Any non-secret/non-deployTime manifest parameter missing or mismatched |
| **H1.3** | Fresh deployment (`C21` `assessment.json`) | Two or more independent clean deployments from identical inputs (`avd-landing-zone` in `T1`/`A1`; `avd-hcl` post-unpark at `A2`) | Pinned `avd-assess` `method.json` and `avd-landing-zone` inputs (`avd-hcl` inputs post-unpark) | Exact `C21` pillar scores, plane scores, and check outcomes | $N \ge 2$ clean deployments (test-retest); expand with H1.1 | Two clean runs from identical inputs score differently |
| **H1.4** | Clean-room (`H1.4a`) & external (`H1.4b`) replication | **Stage 1 (`H1.4a`):** clean-room secondary subscription/tenant using public docs only; **Stage 2 (`H1.4b`):** independent external colleague | Same pinned release tags (`avd-assess`, `avd-landing-zone`, `avd-current-state`; `avd-hcl` post-unpark at `A2`) | Successful deploy + `C11`/`C21` parity with author's baseline | Passing `H1.4a` clean-room pass, then $N \ge 1$ `H1.4b` external replication | Replicator cannot finish from public docs or gets a different `C21` score |
| **H1.5** | Drift injection trial (`C11` drift diff) | Out-of-band planted configuration changes across control planes (5 known faults) with inter-cycle reset | Deployed baseline from H1.1; read-only `avd-current-state` | Detection rate (recall) and false-alarm count | 5 planted faults across $N \ge 2$–$3$ independent reset cycles | Any planted change missed, or $\ge 1$ unplanted false alarm |
| **H1.6** | Recovery drill (`C17` recovery run) | Distinguish fast snapshot/host checks (`Start-AvdRecoveryTest.ps1 -Test T-config` self-snapshot diff and `T-image` existing-host check) from real timed RTO/RPO drills: `T-profile` (`enableProfileBackup = true` + scheduled `02:00 UTC` recovery point) and blue/green host rotation (`Invoke-AvdHostRotation.ps1`) | Pinned `avd-landing-zone` recovery spec, 2× vCPU quota check, and profile share (`-DiscardLastCopy` rule for teardown) | Measured RTO ($\le 60$ min) and RPO verification | $N \ge 3$ timed recovery drills across Half A proof gate | Needs undocumented steps, leaks resources on abort, or timed RTO/RPO exceeds target |
| **H2.1** | `dimensions.yaml` / `method.json` check | Automated CI provenance graph check | `avd-assess` `tests/check_method.py` & `check_dimensions.py` | 100% rows trace to `ref:`, `obs:`, or `gap:` | Continuous per commit (deterministic) | Any row asserts a threshold without citation or gap |
| **H2.2** | Upstream corpus item (`WAF AVD` + `CAF AVD` union) | Static mapping audit against pinned upstream checklists | Pinned `avd-assess` release bundle | Share of corpus items mapped to a row or documented out-of-scope | Measured per release | Corpus item lacks both a dimension row and scope note |
| **H2.3** | Pinned upstream reference | Weekly pin-drift check (`scripts/check_pins.py`) | Pinned `references/*.yaml` | Median pin age & time from upstream drift to PR | Weekly schedule | Pin drifts silently without an issue within 7 days |
| **H2.4** | Attested release bundle (`avd-assess-<ver>.zip`) | Offline verification in network-disabled CI (`network: none`) or Cloud Shell offline check | `datapackage.json` + `tools/avd_assess_bundle.py` / `.psm1` | Pass/fail of byte-identity & schema checks offline ($0 cost) | Every tagged release | Release fails offline manifest verification |
| **H2.5** | Foundation run with malformed/absent guidance | Fault-injection test: corrupt, stale, or missing upstream JSON | Foundation collector/deployer defaults | Run succeeds on defaults and logs source precedence | Automated offline & Half A fault suite | Run crashes or applies unchecked guidance |
| **H2.6** | Disagreement observation (`verdict: disagrees`) | Empirical finding contradicting a pinned upstream claim | `avd-assess` `observations/*.yaml` (`evidenceKind: operational | measured`) | 100% of contradictions recorded and tracked | Continuous | Contradiction encoded silently in IaC without an observation |

---

## 2. Two-half execution roadmap under Decisions 0034 and 0035

[Decision 0034](../knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) parks `T3` ([decision 0030](../knowledge/decisions/0030-bounded-rsi-loop.md), [decision 0031](../knowledge/decisions/0031-digital-twin-architecture.md)) until the core deploy, drift, and recovery loop passes end-to-end, while [Decision 0035](../knowledge/decisions/0035-unretire-avd-benchmark-and-formalize-research-boundaries.md) reinstates `avd-benchmark` as the active Tier 1 `C25` harness. This design splits empirical execution accordingly:

1. **Half A (inside Decisions 0034, 0035 & 0042 — immediate priority):**
   * **Prove first, then fold (HCL parity post-unpark):** Execute standalone pinned plane runs (`A0`) before testing the folded `avd-landing-zone/planes/` orchestrator (`A1`); per [Decision 0042](../knowledge/decisions/0042-native-first-iac-park-avd-hcl-opentofu-port.md), `avd-hcl` OpenTofu parity (`A2`) moves behind the Half A `A0`–`A1` unpark gate.
   * **Spend & teardown safety:** Every run (including provisioned labs and `-Mode ExistingHostPool`) requires a pre-approved `go batch` estimate covering deadline hours (`1.5x` + fixed/stepped meters: Log Analytics ingestion/daily cap, NAT Gateway hourly/GB, Private Link hourly/GB, 100 GiB Premium Files minimum, Backup storage, and OS disks), a mandatory TTL/orphan-sweeper fallback (pre-authorized `-DiscardLastCopy` rule in synthetic sandbox batches plus Recovery Services Vault purge/Entra device cleanup), a standing-run-store lifecycle retention cap, and a `T+3d` Cost Management settlement audit.
   * Instrument proof-gate runs (`avd-landing-zone` deploy/teardown, `avd-current-state` capture/drift, BCDR recovery drills, and `avd-benchmark` Tier 1 `C25` smoke runs; plus `avd-hcl` post-unpark) so every run writes a `C17` run record and `C25` telemetry carrying `experiment.runRecordRef` and `experiment.rawArtifactSha256`. If `avd-benchmark` stalls the Decision `0034` core proof-gate loop, it reverts to archived read-only status per Decision `0035`.
   * Repeat Half A runs ($2$–$3+$ passes) to establish initial run-level replication for `H1.1`, `H1.2`, `H1.3`, `H1.5`, and `H1.6`.
2. **Half B (Tier 1 A/B trials — deferred until 0034 gate clears):**
   * Single-factor controlled A/B experiments (`multisession-density`, `storage-fslogix-io`, `host-logon-storm`) executed via `avd-benchmark` under explicit per-batch spend and host/session ceilings, changing **one factor per comparison** (`wdotProfile`, `encryptionAtHost`, `osDiskType`, `defenderCacheMaintained`, or `vmSku`) while holding all other parameters constant.
   * **Replication count $N$ policy:** Conduct a **3-run variance pilot** per profile to measure between-run dispersion ($\hat{\sigma}_{\text{run}}$) of the primary `p95` metric, then set $N$ by power calculation with a hard floor of **$N \ge 5$ distinct run records per arm**.
3. **Staged replication (`H1.4` — deferred until platform build-out completes):**
   * Execute `H1.4` (`H1.4a` clean-room pass and `H1.4b` external colleague replication) **only after the full platform build-out—including Half A and `avd-benchmark` (`Half B` / `C25` completion)—is finished**, so replication validates a settled platform release rather than a moving target.

---

## 3. Pre-registered statistical analysis plan

The corpus aggregator (`avd-assess/scripts/build_benchmarks.py`) is pre-registered before data collection and implements run-level inference:

1. **Unit of analysis:** One `C25` JSON file equals one independent run with a unique `experiment.runRecordRef`. Within-run telemetry sample counts (`n`, e.g. PerfMon samples over a window) are serially autocorrelated and are recorded solely as descriptive statistics—never as independent degrees of freedom.
2. **Corpus maturity gates:**
   * `pilot`: Fewer than 5 distinct `runRecordRef`s in a cell.
   * `replicated`: $\ge 5$ distinct `runRecordRef`s in the same configuration cell, each carrying `n` and dispersion (`stddev`, `iqr`, `ci95`, or `p25`+`p75`) plus `rawArtifactSha256`.
   * `field-validated`: $\ge 5$ distinct `source: estate` records that have cleared the §6 quarantine ($k$-anonymity / $l$-diversity verified across all 7 quasi-identifiers and maintainer-verified consent). *(Pre-registration note, 2026-12-13: `build_benchmarks.py` initially shipped with `estate_count >= 3` and `check_evidence.py` initially accepted `replications >= 3` / `sampleSessionsBand: "3-9"` while `corpus.json` held `0` records; corrected to `>= 5` distinct quarantine-cleared estates and `"10-25"` session floor before data collection per [Decision 0039](../knowledge/decisions/0039-avd-assess-self-maintenance-loop.md).)*
3. **Arm-level A/B comparisons:** For paired `baseline` vs. `treatment` arms sharing a `factor`, compute over per-run `p95` and `p50` summaries:
   * Run-level **Welch's $t$** with Welch-Satterthwaite degrees of freedom (`df`, typically $4$–$8$ for $N=5$),
   * Deterministic **95% percentile bootstrap confidence interval** (`bootstrapDiffCi95`, 2,000 resamples, fixed seed) on the difference of run medians,
   * Standardized effect sizes: **Hedges' $g$** (small-sample bias-corrected) and non-parametric **Cliff's $\delta$**.

---

## 4. Construct validity plan for `C21` scoring

Before formalizing `C21` scoring weights beyond the current hypothesis (`high: 3, medium: 2, low: 1, warn: 0.5`):

1. **Outcome discrimination:** Completed offline in `avd-assess` (`7fdba39`, PR #110): moved 22 structural checks in `method.json` from `warn` to `gap` (`46` `gap`, `24` `warn`) and added `tests/check_scoring.py` proving every pillar can score below `0.50` (`pass`, `warn`, `gap`, `unknown`, `not-applicable`). `avd-current-state` now pins `7fdba393` (`v4.1.0` in `assess/PINS.json`); remaining work is exercising the end-to-end live Half A fixture/sandbox suites.
2. **Test-retest reliability (`H1.3`):** Score two independent clean deployments from identical inputs and verify identical `C21` scores.
3. **Convergent validity:** Because sandbox environments lack production incident tickets, validate `C21` discrimination against two external criteria rather than author-authored gates alone: (a) detection/degradation under planted out-of-band faults (`H1.5`), and (b) conformance with an independent Well-Architected Assessment criterion (`H2.2`), plus independent `C25` latency/throughput metrics once Half B benchmarks clear `0034`.
4. **Sensitivity analysis:** Report score stability across alternative severity weightings (e.g., `[1, 2, 3]` vs. `[1, 3, 9]` vs. unweighted) rather than treating weights as ground truth.

---

## 5. Staged replication (`H1.4`) & `make replicate` checklist

> **Execution gate:** Do **not** run `H1.4` (`H1.4a` or `H1.4b`) until the platform build-out—including `avd-benchmark` (`Half B` / `C25` completion)—is finished, so replication tests the completed platform rather than a moving target.

To test `T1` without author state leakage, replication runs in two stages using **only public documentation and pinned releases** via `make replicate` ([`scripts/ops/Invoke-AvdReplication.ps1`](../../scripts/ops/Invoke-AvdReplication.ps1) and the [Lab walkthrough](../knowledge/getting-started/lab-walkthrough.md)): first an internal clean-room pass on a secondary subscription and tenant (`H1.4a`), followed by an independent external colleague on their own subscription (`H1.4b`). Consistent with [Decision 0026](../knowledge/decisions/0026-github-free-limits-and-near-zero-azure-hosting.md) and [Decision 0032](../knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md), `make replicate` runs directly in Azure Cloud Shell or local `pwsh` with **no dependency on a standing Azure run store or GitHub Actions OIDC**, using a private replication repository initialized with **`-PublicSafe` (`Initialize-AvdPrivateRepo.ps1 -PublicSafe`) so it stays open-source-safe from commit 1** and can be moved to **public under `avd-ops`** once replication completes and passes a full-history leak check:

1. **Pinned inputs:** Record exact release tags / commits of `avd-ops` docs, `avd-assess` (`datapackage.json` verified via `avd_assess_bundle.py`), `avd-landing-zone`, `avd-benchmark`, and `avd-current-state` (plus `avd-hcl` when unparked for `A2`).
2. **Environment & identity isolation:** Separate Azure subscription and Entra tenant (no shared author state, no private notes or private vault access), enforcing least-privilege separation between a read-only `Reader` identity for `avd-current-state` (`H1.2`/`H1.3`/`H1.5`) and scoped deploy/teardown identities for `avd-landing-zone` (`H1.1`/`H1.6`; plus `avd-hcl` post-unpark). Keep the replication repo **open-source-safe from commit 1**: `-PublicSafe` gitignores `runs/raw/`, `runs/logs/`, `config/`, `vault/`, `.brain/`, `*.key`, `*.log`, `*.zip`, and `*.tar.gz` so raw logs, tenant/subscription/object IDs, emails, and IPs never enter git history, branches, or release assets (optional `-RawArchiveRepo` directs `Stop-AvdRunRecorder.ps1 -CopyTo github` to a separate forever-private `avd-private` repo rather than the replication repo).
3. **Explicit preflight before deploy (`$0`):**
   * Verify regional vCPU quota in `centralus` at **2x peak headroom** (`SessionHostCount * 2`, covering blue/green rotation and recovery drills) alongside public IP and Premium Files SKU availability (`Test-AvdLandingZoneReadiness.ps1 -PreDeployment` and `avd_deployment_validator.ps1 -Mode PreDeployment`).
   * Look up or create `"AVD Users"` and `"AVD Admins"` Entra groups (`-UsersGroup 'AVD Users' -AdminsGroup 'AVD Admins' -Fix -AddMeToGroups`).
   * Recover any 90-day soft-deleted Key Vault blocking the name prefix (`-Fix`).
   * Choose explicit Graph consent (`Connect-AvdLandingZone.ps1` + `-Planes azure,entra,...`) vs Azure-only collection (`-Planes azure`), refusing implicit `-Planes all` so unconsented planes do not skew `C21` coverage.
4. **Deploy, scoped collect, assess, and baseline (`make replicate`):**
   * Deploy the baseline landing zone (`deploy.sh`) under a local `-Local` `C17` run recorder (`Start-AvdRunRecorder.ps1 -Local`).
   * Run `avd_current_state_collector.ps1 -SubscriptionNames <target> -Planes <explicit>` and `avd_deployment_validator.ps1 -Mode PostDeployment -SubscriptionName <target> -Planes <explicit>` so sibling subscriptions or unrelated tenant policies do not bleed into `C21` scores.
   * Run `avd_current_state_facts.ps1 -Assess` (`C11` + `C21`, comparing parity via `Compare-AvdAssessment.ps1`) and `avd_current_state_drift.ps1 -ProposeBaseline` (keeping raw baselines local/gitignored or in the separate forever-private archive repo).
   * Execute teardown preserving raw logs locally (`Stop-AvdRunRecorder.ps1 -Local -BeforeCleanup`, `Remove-AvdDemo.ps1 -IncludeLandingZone -DiscardLastCopy -Force`, and `Stop-AvdRunRecorder.ps1 -Local -Status torn-down` keeping `-TeardownLogs Keep` on local/Cloud Shell storage or forwarding only to a separate `-RawArchiveRepo`), verify zero residual run-scoped billable resources, and commit only redacted `runs/redacted/` outputs plus pinned manifest/doc-gap notes into the replication repo.
5. **Leak check & open-source publish (`avd-ops`):** Validate redacted `C11` and `C25` summaries locally through `avd-assess/scripts/check_evidence.py`, run a full-history secret and ID leak check across working tree and `git log -p --all` (zero GUIDs, emails, IPs, domains, or raw `-TeardownLogs Keep` outputs), confirm no raw `runs` branch or release assets exist in the replication repo, add a `LICENSE` + `REPRODUCE.md`, and transfer / flip visibility to **public on `avd-ops`** (plus submit documentation gaps via a public `kb-feedback` / `H1.4` PR or issue).

---

## 6. Privacy threat model & minimum estate band policy

Public `C11` and `C25` records contain no tenant IDs, GUIDs, domains, IPs, or hostnames, enforced by fail-closed regexes and closed enums (`avd-assess/scripts/check_evidence.py`). However, quasi-identifiers (`vmSku`, `osImage`, `profileStorageSku`, `profileAuth`, `networkEgress`, `sampleHostsBand`, `sampleSessionsBand`) create linkage risk for very small real estates:

* **Sandbox / lab (`source: sandbox | lab`):** Contain no real users or organization data; require `experiment.runRecordRef` and `experiment.rawArtifactSha256` for provenance, with no minimum host/session band restriction.
* **Real estates (`source: estate`):** Require out-of-band maintainer-verified consent (`consent: true` plus documented verification) and enforce a **small-cell privacy floor** refusing `sampleHostsBand: "1-2"` and `sampleSessionsBand: "1-2"` (minimum accepted bands: `3-9` hosts and `10-25` sessions). Per [Decision 0035](../knowledge/decisions/0035-unretire-avd-benchmark-and-formalize-research-boundaries.md), all `source: estate` records remain in maintainer-only offline quarantine—blocked from `avd-ops`, `avd-assess`, and `field-validated`—until $\ge 5$ unlinkable distinct estate submissions exist (with consent-withdrawal purge / `-DiscardLastCopy` TTL handling) and formal $k$-anonymity ($k \ge 3$) / $l$-diversity ($l \ge 2$) passes across all 7 quasi-identifiers plus primary outcome metrics.

---

## 7. Related work search protocol & scoped wording boundary

1. **Structured literature search:** Extend [thesis.md §6](thesis.md#6-related-work-and-gap) across **ACM Digital Library**, **IEEE Xplore**, **USENIX**, and **Google Scholar** alongside Microsoft Learn for: (a) VDI/cloud-desktop workload modeling and QoE, (b) remote display protocol performance under NAT/WAN constraints, (c) multi-session VM interference and bin-packing, (d) declarative IaC drift detection, and (e) bounded MAPE-K / human-in-the-loop operations. Record search queries, dates, inclusion/exclusion counts, and DOIs.
2. **Scoped wording policy ([Decision 0035](../knowledge/decisions/0035-unretire-avd-benchmark-and-formalize-research-boundaries.md), amended by [Decision 0036](../knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md)):** Private repo names in `repos.json` (`banned`) stay forbidden everywhere—including `docs/thesis/`—and `docs/thesis/` stays unpublished outside `site/`. Neutral, factual naming of released third-party VDI/AVD vendors and products (Citrix, Nerdio, Omnissa, Login VSI / Login Enterprise, Parallels, Goliath, and released Liquidware tools) is permitted across `avd-ops.dev` and research specs with no implied endorsement or affiliation, while `docs/thesis/` Related Work keeps prose-only scholarly framing without marketing feature-comparison tables. (`avd-assess/tests/wording.json` alignment follows in a separate gated PR.)

---

## 8. Threats to validity & AI-assisted authorship audit trail

This design directly operationalizes the threats in [thesis.md §9](thesis.md#9-threats-to-validity):

* **Circularity (`internal`):** Design-alignment observations are tagged `evidenceKind: design, replication: none` and never count toward `validated` or `gold` standing; `H2.2` measures coverage against an external upstream corpus; `H1.4` tests independent replication.
* **No unproven corpus leakage:** The 10 historical `bm-20261110-*` files lacking run-record provenance are quarantined as `source: fixture` under `avd-assess/tests/fixtures/evidence/legacy-c25/`, leaving `benchmarks/corpus.json` at `0` records until traced runs run.
* **AI-drafted, person-approved audit trail:** All model-proposed observation classifications (`evidenceKind`, `replication`), registry standing changes (preserving `demoted` history), and protocol parameters require explicit line-by-line review and approval by the maintainer in pull requests before merge.
