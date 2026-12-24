# T5: De-paywalling AVD migration delivery — a near-zero, deterministic, composable factory

- **Program:** Program 03
- **Status:** `pre-registered` (`proposed` | `pre-registered` | `active` | `supported` | `partially-supported` | `falsified`)
- **Domain:** `platform-engineering`
- **Locked date:** `2026-12-23`
- **Companion ADR:** [ADR 0063](../knowledge/decisions/0063-open-source-near-zero-avd-migration-factory.md)
- **Registry entry:** [theses.yaml](theses.yaml) (`T5`)
- **Program index:** [README.md](README.md)

> Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
> Neutral references to third-party products below follow
> [ADR 0036](../knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md) and
> describe vendor-published categories without implying endorsement, affiliation, or SLA. This
> document states claims the project intends to test. A claim listed here is not a claim that the
> project has already proven it.

> **Post-registration execution amendment (2026-12-24):** Without modifying locked hypotheses or
> offline simulation records, `T5`'s empirical migration evaluation is **parked** for the 6-month
> execution window ([README.md](README.md#portfolio-consolidation-and-6-month-execution-plan-2026-12-24))
> due to solo-maintainer bandwidth and lack of production migration access. The deterministic
> migration factory and `$0` simulation remain maintained as an open engineering artifact.

## 1. Abstract and thesis statement

Enterprise Azure Virtual Desktop (AVD) migration delivery—wave scheduling, application readiness
gating, dual-run economics, change approvals, user communications, hypercare handoff, and cutover
Methods of Procedure (MOPs)—is not an unsolved category: commercial Digital Platform Conductor
(DPC) and EUC orchestration platforms sell mature workflow suites for it. The barrier is that
**these capabilities are predominantly paywalled** behind commercial software licenses and
system-integrator retainers, while Microsoft's free starting points stop at target infrastructure
as code (`Azure/FederalAVD`, `Azure/avdaccelerator`) and scattered prose across CAF, WAF, Windows
365 guides, and App Assure—with FastTrack explicitly excluding AVD onboarding.

**Thesis (`T5`).** Organizations without commercial migration-orchestration licenses can match or
exceed ad-hoc spreadsheet and checklist delivery by unifying Microsoft's free starting points with
a **near-zero (`$0` marginal license), deterministic, open-source Layer A/B seam** (`C27`/`C28` →
`C29` ↔ `C30` + ADR 0062 Mode B) for the parts that must be machine-checked, paired with **composable
Markdown/HTML templates** for human-led work over tools organizations already own (M365, GitHub/ADO,
and existing ITSM systems). Crucially, this architecture proves **internal consistency and
evidence traceability—not input truth**—so human-asserted readiness, UAT, and BAU acceptance remain
explicitly owned and auditable.

## 2. Paywall & capability landscape matrix and conceptual model

### 2.1 Paywall & capability landscape (public docs checked 2026-12-23)

*Vendor capability statements below reflect publicly documented vendor descriptions, not hands-on
product benchmarks or endorsements.*

| Delivery capability | Microsoft free native starting points | Commercial / paywalled tool categories | `avd-ops` near-zero open stack (`$0` license) |
|---|---|---|---|
| **Source assessment & app readiness** | `Azure Catalyst` (formerly Azure Migrate: server/DB/web focus, partner link for VDI); `App Assure` (remediates valid compatibility bugs; inventory/testing excluded); `VDI Architecture` org readiness | Third-party UX/sizing telemetry products; automated app-testing and packaging suites | `avd-current-state` (`C11`, `C27`), `avd-assess` (`C28`, `use-cases.yaml`, ADR 0061/0062), `avd-linecheck` (zero-sign-in browser network check) + app-disposition/unclassified default gate |
| **Wave planning & blackout scheduling** | `CAF migration roadmap` prose (dependency groups, deadlines, capacity); Azure DevOps Boards (manual tracking) | Digital Platform Conductor (DPC) / migration-orchestration suites (ring/wave scheduling, capacity windows, self-service booking, dependency scoring) | `C29` (`avd-wave-plan/v1`) + ADR 0062 Mode B deterministic wave solver, app-readiness backward schedule, expiring waivers, blackout conflict detection (human reapproval) |
| **Target build & pre-flight** | `Azure/avdaccelerator`, `Azure/FederalAVD`, `WAF Safe Deployment Practices` (rings, bake times) | Commercial AVD operations/scaling managers; commercial synthetic load-testing suites | Contract handoff to `Azure/FederalAVD` (default deployer, ADR 0053) + `avd-benchmark` (`C25` empirical pre-flight) |
| **Capacity, quota & dual-run FinOps** | Azure Retail Prices API; `FinOps Framework` overview; `CAF` fallback/business-case prose (no desktop cost-cliff model) | Commercial TCO/migration planners; target AVD cost-optimization platforms; consulting/SI financial spreadsheets | Three-state capacity tracker (`quota-granted` → `capacity-validated` → `capacity-consumed`) + step-function dual-run cost & wave-stall sensitivity model |
| **Change control / CAB & cutover MOPs** | `CAF migration execution` prose (cutover readiness, 5 validation areas); `Windows 365 ops guide` runbook template | Enterprise ITSM/CAB platforms; DPC approval workflows; SI proprietary Word MOP packs | Canonical Go/No-Go gate + CAB evidence JSON routed via 5+2 ITSM adapter (`github-native`, `mock`, `power-platform`, `jira-jsm`, `servicenow`) + Markdown/HTML MOP template with first-target-write PONR |
| **End-user comms & adoption** | `Windows 365 planning guide` 3-phase comms outline (`kickoff`, `pilot`, `onboarding`) | DPC personalized notice and booking engines; endpoint desktop-messaging agents; migration survey/attestation tools | Localized Markdown/HTML comms templates rendered locally (Layer B) with schedule-derived dates and `$0` `avd-linecheck` link (delivery stays in org's M365/email tool) |
| **Hypercare, verify & BAU handoff** | `CAF` stabilization/handoff prose; `Windows 365` tiered help-desk & daily ownership guide; `AVD Insights` | Third-party profile-migration products; commercial UX validation suites; enterprise ITSM platforms | `C30` (`avd-verify-report/v1`, drift-vs-prediction split) + `C4` sizing evidence + Day-1 Markdown cheat sheet + service-owner BAU acceptance + handoff to `avd-swarm` / `remediate/` |
| **Open pseudonymous contracts & MUS/MCS** | None published (no machine-readable EUC delivery schema found) | Proprietary vendor data models | Layer A/B boundary + `C11`/`C14`/`C17`/`C18`/`C27`–`C30` JSON Schemas + ADR 0062 `QuickXPlain`/`FastDiag` explanations |

*Representative commercial category examples (publicly documented vendor claims, not hands-on
benchmarks):* DPC / EUC orchestration platforms include Juriba DPC (formerly Dashworks),
ReadyWorks / VirtualReady, Access IT Automation / Symphony, and WorkspaceDNA (formerly Rimo3);
enterprise ITSM/CAB workflows are commonly anchored in ServiceNow SPM/Change; adjacent AVD
operations, UX telemetry, profile migration, and synthetic load-testing categories include Nerdio
Manager for Enterprise, Liquidware Stratusphere UX and ProfileUnity, and Login VSI / Login
Enterprise and Hydra.

*Notable boundary verified 2026-12-23:* Microsoft FastTrack explicitly **excludes** Azure Virtual
Desktop onboarding assistance (`fasttrack-win365-app-assure#fasttrack-excludes-avd`), and AVD
classic retired **September 30, 2026**.

### 2.2 Conceptual model & mathematical definitions

Every quantitative cutoff below is registered as **`standing: prior`** until tested by section 4:

1. **Three-state capacity vector per `(stamp, sku, region, wave)`:**
   `state ∈ {quota-requested, quota-granted, capacity-validated, capacity-consumed}` with
   `validatedAtUtc` and near-event recheck window `recheckLeadHours` (`standing: prior: 72h`).
   RI/Savings Plan commitments require `capacity-validated` plus stable utilization evidence.
2. **Step-function dual-run cost and stall cost-of-delay:**
   Total migration-period cost over horizon `T` waves:
   $$C_{\text{dual}}(S) = \sum_{t=1}^{T} \left( C_{\text{target,var}}(t) + C_{\text{source,var}}(t) + \sum_{k} F_k \cdot \mathbf{1}\!\left[\text{active}(k, t; S)\right] + C_{\text{mig}}(t) \right)$$
   where `F_k` represents fixed/stepwise source obligations (leases, license minimums, support
   contracts, hardware depreciation) that remain `1` until **all** cohorts dependent on `k` pass
   source revocation and inactivity watch windows under schedule `S`. Cost-of-delay for a wave stall
   of `Δd` weeks is `C_dual(S_stall) - C_dual(S_base)`.
3. **Expiring waiver invariant (replaces silent `off` in `C29`):**
   A waived gate MUST carry `{gateId, ownerRole, reasonCode, expiresOn, evidenceHash}` where
   `evidenceHash = "sha256:" + HEX(SHA-256(salt + ":" + localNote))`. Unwaived `unknown` inputs stay
   `unresolved` (never coerced to `pass`).
4. **First-target-write PONR & rollback safety:**
   For stateful profile cohorts (FSLogix VHD(X), OneDrive KFM, redirected folders),
   `ponrReached := (targetWriteCount > 0)`. Post-PONR rollback requires `{writeFenced: true,
   authoritativeProfile, reconciliationMode, dataLossApproval}` before switching session routing.
5. **Partial-wave completeness & zombie dual-access:**
   Wave cohorts carry states `{not-scheduled, deferred, attempted, partial, accepted, rolled-back,
   unresolved}` with explicit straggler carry-over (`expectedCompletionBand`, `standing: prior:
   0.60–0.85`). Source decommission is blocked while `zombieDualAccessUsers > 0` during the
   post-revocation watch window.
6. **Layer A re-identification threat model (3-tier evaluation):**
   Even with `k_users >= 10` cohort suppression (`C27`), an adversary joining `C27` + `C28` + `C29`
   across region, rare app fingerprints, wave timing, and cohort size bands may re-identify small
   groups or attributes. We evaluate three explicit export regimes: (a) baseline (`k_users >= 10`
   only), (b) mild coarsening (dropping rare apps `<3`, bi-weekly timing, coarse size band), and
   (c) **shared-export hardening (`avd-wave-plan-shared-export/v1`)** that rotates
   estate/engagement pseudonyms with a per-export salt, strips high-entropy quasi-identifiers
   (`groupIds`, `sourcePoolId`, `targetPoolId`, `stampId`, `warnings`, exact `userCount`, exact
   `estimatedDeltaSyncHours`, and per-cohort app lists), and enforces cohort-level `min_cohort_k = 3`
   (`standing: prior`) via hierarchical generalization plus fail-closed suppression.

## 3. Hypotheses

| ID | Hypothesis | Measure | Falsifier | Target / Prior |
|---|---|---|---|---|
| **H5.1** | A systematic workflow-by-workflow capability matrix confirms that no Microsoft free native tool or open-source project covers the machine-checkable seam (`C27`/`C28` → `C29` ↔ `C30` + stateful PONR + dual-run cliffs). | Cited matrix coverage across official docs, GitHub OSS, and vendor docs (primary URLs + pin dates). | Discovery of an actively maintained, open-licensed (MIT/Apache-2.0) tool covering all seven seam elements without proprietary lock-in. | `0` complete free/OSS equivalents (`standing: prior`) |
| **H5.2** | Under seeded real-world failures (app-UAT slip, `AllocationFailed` post-quota, identity/Kerberos mismatch, post-write rollback, partial wave 60–85%, stale evidence), the closed-loop gated factory catches more infeasible/unsafe wave transitions before cutover than manual CAF-checklist or un-gated bin-packing baselines, without excessive false blocks. | Pre-cutover violation catch rate, false-block rate, and time-to-detect blocking constraint with MUS/MCS explanations across synthetic 1,000–25,000-user estates. | Catch rate `<=` baseline, or false-block rate `> 20%` (`standing: prior`) on valid waves with waivers enabled. | Catch rate `>= +30 pp` vs. un-gated bin-packing; false-block `<= 10%` (`standing: prior`) |
| **H5.3** | Under stalled-wave scenarios with fixed/stepwise source contracts, step-function dual-run modeling produces materially lower cost-forecast error than linear per-user retirement models. | Absolute percentage error (APE) against ground-truth simulated billing schedules containing fixed leases, license minimums, and stall delays. | Median APE improvement `< 10 pp` over linear per-user baseline across stall scenarios. | Median APE `<= 10%` vs. `> 25%` linear (`standing: prior`) |
| **H5.4** | Cross-joining exported Layer A `C27`, `C28`, and `C29` artifacts introduces measurable quasi-identifier re-identification risk on rare app/region/timing combinations that cohort-size banding (`k_users >= 10`) and mild coarsening fail to eliminate; stripping high-entropy quasi-identifiers, rotating per-export salts, and enforcing `min_cohort_k = 3` via hierarchical generalization plus fail-closed suppression (`avd-wave-plan-shared-export/v1`) eliminates unique cohorts while retaining actionable export utility. | Uniqueness rate, minimum equivalence-class size (`k`-anonymity), generalized/suppressed counts, and retained utility across baseline, mild-coarsening, and stripped+`min_cohort_k=3` regimes over synthetic estates. | Either baseline cross-join yields `0%` unique cohorts across realistic rare-app distributions, or stripped+`min_cohort_k=3` fails to achieve `0%` uniqueness / `min k >= 3` or suppresses utility below actionable levels. | `0.0%` unique at `min_cohort_k = 3` (`standing: prior`) with documented suppression floor |
| **H5.5** | Composable Layer B Markdown/HTML templates covering comms, MOPs, CAB evidence packets, and hypercare briefs operate at `$0` marginal software license cost using only M365, GitHub/ADO, or free-tier ITSM primitives, while keeping schema count bounded (no parallel SaaS control plane). | Marginal third-party license spend (`USD/mo`), required external services count, and cross-artifact sync defects in end-to-end offline walkthrough. | Walkthrough requires a paid third-party orchestration license or breaks without maintaining duplicate SaaS state. | `$0` marginal license cost (`standing: prior`) |

## 4. Threshold calibration and validation protocol

1. **Offline failure-injected simulation (`$0`):** Construct a deterministic scenario generator across
   estate sizes (`1,000`, `5,000`, `10,000`, `25,000` users) with seeded failure modes: unclassified
   critical apps, app-packaging delays, `AllocationFailed` after `quota-granted`, hybrid Kerberos/GPO
   drift, mid-wave user writes triggering post-PONR rollback, 60–85% wave completion with stragglers,
   zombie dual-access users, and 4-to-12-week stalls across step-function source contracts.
2. **Baseline comparisons:** Compare the gated Layer A/B factory against (a) a manual
   CAF/spreadsheet checklist baseline, and (b) a greedy bin-packing wave planner with no readiness,
   capacity-state, or `C30` feedback gates.
3. **Adversarial privacy red-team (`H5.4`):** Execute an offline linkage attack joining synthetic
   `C27` + `C28` + `C29` exports on `(region, waveTiming, sizeBand, appFingerprint)` and measure how
   suppression and generalization change both linkage risk and planner utility.
4. **External validity disclosure & promotion rule:** A simulator proves internal consistency and
   comparative mechanics—**not** external realism or vendor equivalence. Before promoting `T5` beyond
   `partially-supported`, seek 1–2 retrospective replays from willing practitioners/partners (strictly
   redacted, with selection bias reported) and publish negative results alongside positive ones.
   Every `standing: prior` cutoff promotes, refines, or retires only via reviewed pull request.

## 5. Protocol card

| ID | Unit of analysis | Factor and levels | Held constant | Primary outcome | Sample size / stopping rule | Falsifier |
|---|---|---|---|---|---|---|
| `H5.1` | Workflow capability row | Platform (`MS-free`, `OSS`, `commercial-DPC`, `avd-ops`) | 7 delivery domains + 8 seam properties | Complete free/OSS coverage count | Full table with live URLs & read dates | Complete MIT/Apache-2.0 equivalent found |
| `H5.2` | Synthetic estate wave run | Planner (`manual-CAF`, `ungated-binpack`, `gated-factory`) × failure seed | Estate topology, app graph, source telemetry | Pre-cutover catch rate, false-block rate, detect time | `4` sizes × `25` seeds = `100` estates per planner | Catch rate `<=` baseline or false-block `> 20%` |
| `H5.3` | Dual-run schedule scenario | Cost model (`linear-per-user`, `step-function`) × stall (`0, 4, 8, 12 wk`) | Source obligations, target retail meters | APE vs. ground-truth billing schedule | `40` scenarios across fixed-cost ratios `20–80%` | `< 10 pp` median APE improvement |
| `H5.4` | Cross-joined Layer A export | Protection (`k_users>=10 only`, `mild coarsening`, `stripped + min_cohort_k=3 + salt rotation`) | Underlying synthetic estate cohort graph | Unique equivalence-class rate, `min k`, & utility loss | `20` synthetic estates (`1k–25k` users) | No measurable linkage risk or mitigation fails `min k >= 3` / breaks usability |
| `H5.5` | End-to-end delivery pack run | Integration profile (`github-native`, `mock`, `M365-templates`) | Approved `C14` + `C29` outputs | Marginal license cost (`USD/mo`) & sync errors | Full walkthrough across all 3 profiles | Paid third-party license required |

## 6. Evidence and repo lane ownership

| Artifact | Owning repo | Current status |
|---|---|---|
| Thesis `T5`, [ADR 0063](../knowledge/decisions/0063-open-source-near-zero-avd-migration-factory.md), Migration Playbook & Wave Runbook Packages | `avd-ops` | `T5` `pre-registered` (`2026-12-23`, `#376`); ADR 0063 accepted; Playbook + `$0` templates shipped (`#384`) |
| Pinned Microsoft starting points (`caf-migration-roadmap`, `caf-migration-execution`, `caf-assess-cloud-risks`, `waf-safe-deployments`, `vdi-get-started-readiness`, `win365-planning-guide`, `win365-operations-guide`, `fasttrack-win365-app-assure`, `azure-catalyst-overview`) and `gaps/migration-delivery.md` | `avd-assess` | Merged (`avd-assess#182`) |
| `C11`/`C27` collectors, `C28` source-inventory adapters, read-only validation | `avd-current-state` | `C11`/`C27` live; `C28` migration integration pending |
| Open-source Layer A/B engine, 7 delivery gaps, failure-injected simulator (`H5.2`–`H5.4`), shared-export hardening, Layer B runbook renderer (`H5.5`) | `avd-ops/migration-factory/` (MIT, ADR 0056 / 0063) | Merged (`#379`, `#380`, `#384`); shared-export `k`-anonymity hardening added at lock |
| Empirical `C25` pre-flight validation benchmarks | `avd-benchmark` | Harness live; live `ExternalAttach` spend gated by `go batch <id> $<total>` |
| Day-2 post-handoff triage & gated remediation | `avd-swarm` (`remediate/`) | Unparked per ADR 0053 |
| Default reference AVD deployer (contract handoff only) | `Azure/FederalAVD` | External upstream dependency (zero repo coupling) |

## Amendments

*(Locked `2026-12-23`. No post-lock amendments yet.)*
