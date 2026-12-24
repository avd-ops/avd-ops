# T4 (v2): Composable design philosophies for Azure Virtual Desktop — an extensible profile schema over one shared non-negotiable floor

- **Program:** Program 02
- **Status:** `pre-registered` (v1 locked `2026-12-22`; pre-data-collection v2 generalization `2026-12-23` with `0` live empirical runs executed; `FOR` calibrated from `15%` to `5%` via [T4-calibration-sweep.md](T4-calibration-sweep.md))
- **Domain:** `design-methodology`
- **Locked date:** `2026-12-22` (v2 pre-data-collection revision `2026-12-23`)
- **Companion ADRs:** [ADR 0058](../knowledge/decisions/0058-dual-track-avd-design-and-research-framework.md), [ADR 0059](../knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md), [ADR 0061](../knowledge/decisions/0061-scoped-design-analysis-methodology-and-constraint-engine.md), [ADR 0062](../knowledge/decisions/0062-deterministic-design-interrogation-engine.md)
- **Registry entry:** [theses.yaml](theses.yaml) (`T4`)
- **Program index:** [README.md](README.md) (keeps Program 01 [thesis.md](thesis.md) and [research-design.md](research-design.md) frozen at `2026-12-10`)

> Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
> This document states claims the project intends to test. A claim listed here is not a claim that
> the project has already proven it; section 7 states what exists today and what awaits
> specification and empirical runs.

> **Pre-registration revision notice (`2026-12-23`, v2):** `T4` v1 (`2026-12-22`, *"Near-Zero vs.
> E5"*) had `0` live empirical runs executed (`corpus = 0`, offline modeling sweep only) when it
> was generalized pre-data-collection into v2. Anchoring a research thesis on one commercial SKU
> contrast risked turning an enduring architecture claim into a licensing guide and left valid
> operating philosophies outside a closed 2×2 matrix. All v1 definitions, licensing traps, and
> [T4-calibration-sweep.md](T4-calibration-sweep.md) outputs remain preserved intact in Section 4
> as **Empirical Instantiation #1**.

> **Post-registration execution amendment (2026-12-24):** Without modifying locked hypotheses or
> calibration priors, `T4` is bundled under a shared Design Methodology umbrella with `T6` for the
> 6-month execution window ([README.md](README.md#portfolio-consolidation-and-6-month-execution-plan-2026-12-24))
> as `T6`'s fixture and profile layer (`avd-design-philosophy/v1`). Paired live `C25` UX/density
> tax runs (`H4.4`) are parked for this 6-month window.

## 1. Abstract and thesis statement

Azure Virtual Desktop (AVD) assessment guidance typically commits the **Single-Checklist Fallacy**:
grading every estate against one implicit, often legacy or perimeter-heavy reference checklist.
That single-target model produces three systematic, measurable failures:

1. **False posture penalties:** Lean, consumption-first estates are penalized for deliberately
   omitting standing enterprise appliances (always-on firewalls, Private Link, paid Defender for
   Cloud plans, or uncapped SIEM workspaces) that contradict their operating model.
2. **Cost-risk inversion:** Estates inherit expensive standing infrastructure meters while failing
   baseline identity, endpoint, data, or FinOps hygiene invariants.
3. **Entitlement shelfware:** Organizations pay for per-user native suites or third-party tools
   without activating them, or pay twice across overlapping controls.

**Thesis (`T4`, v2).** Optimal AVD design is not conformance to one universal checklist; it is
explicit alignment to a declared, **composable Design Philosophy Profile**
(`avd-design-philosophy/v1`) layered over one **Shared Non-Negotiable Floor** covering UX,
identity hygiene, host hardening, FinOps/teardown hygiene, and human oversight. Separating the
*invariant floor* from an *open, extensible set of orthogonal stance dimensions* allows any
operating philosophy (including future paradigms not enumerated at lock time) to be declared,
checked for internal coherence, and scored fairly without rewriting the thesis or tying it to one
vendor SKU bundle.

`T4` preserves full traceability under Program 01's `T2` discipline: every stance constraint,
capability ceiling, licensing trap, and compensating control traces to pinned `ref:`, `obs:`, or
`gap:` records. Quantitative starting thresholds (`FOR <= 5%` for `consumption-first` profiles,
calibrated from `15%` on `2026-12-22`, and generalized `EAR >= 80%`) remain registered as
**`standing: prior`** until empirical runs warrant updating them via reviewed pull requests.

## 2. Two-layer extensible design philosophy model

Instead of enumerating a closed list of archetypes, `T4` adopts a quality-attribute trade-off
structure modeled after architecture evaluation frameworks (such as SEI ATAM): a fixed floor of
non-negotiable invariants plus an open-ended, schema-versioned profile of design stances.

### 2.1 Layer 1 — Shared Non-Negotiable Floor (mandatory across every philosophy)

No philosophy declaration waives baseline safety, usability, or cost hygiene. Any violation of
the Shared Floor scores a hard `gap` regardless of declared profile:

- **UX Experience Gate:** P95 RTT `< 150 ms`, P95 session input delay `< 150 ms` good, UDP
  Shortpath prioritized, Teams media optimization enabled, and density validated by measurement
  rather than estimates.
- **Identity and Host Floor:** MFA + Conditional Access on AVD sign-in, Entra-joined cloud-native
  default unless legacy AD is required, at least two cloud-only FIDO2 break-glass accounts, Tier 0
  separation from session-host resource groups, Trusted Launch (Secure Boot + vTPM), Encryption at
  Host, zero public RDP (`3389`), `allowSharedKeyAccess: false` on storage, Entra Kerberos + SMB
  encryption, explicit RDP redirection posture (drives/USB off by default), reviewed OS security
  baseline and WDOT profile, and per-user FSLogix ACLs.
- **FinOps and Oversight Floor:** Scaling plans on pooled pools, deallocation/hibernation on
  personal pools, cost-allocation tags, active budgets wired to action groups, read-only `C11`
  collection, and L0–L3 human oversight (zero LLM in the write path).

### 2.2 Layer 2 — Extensible Philosophy Profile schema (`avd-design-philosophy/v1`)

Any AVD estate declares a composable profile spanning orthogonal stance dimensions, explicit
third-party substitutions (4-state N/A taxonomy per
[ADR 0061](../knowledge/decisions/0061-scoped-design-analysis-methodology-and-constraint-engine.md)),
and an open `extensions` map so new paradigms add schema keys and pinned constraint rules without
breaking `T4` or earlier profiles:

| Dimension | Purpose | Example stances (open enum — extensible via schema version) |
|---|---|---|
| `infraPosture` | Standing Azure platform overhead tolerance | `consumption-first`, `perimeter-enterprise`, `sovereign-isolated` |
| `hostLifecycle` | Session-host persistence and rebuild posture | `ephemeral-cattle`, `managed-rebuild`, `persistent-pet` |
| `trustBoundary` | Primary enforcement layer for access and egress | `identity-and-endpoint`, `network-perimeter`, `hybrid-layered` |
| `identityModel` | Directory and Kerberos dependency stance | `cloud-native-entra`, `hybrid-synced`, `legacy-ad-ds` |
| `toolingStrategy` | Native vs. overlay control-plane composition | `floor-minimal`, `platform-native-maximize`, `best-of-breed-overlay` |
| `resiliencyStance` | Outage recovery posture | `rebuild-on-demand`, `warm-standby`, `active-active` |
| `declaredSubstitutes[]` | Genuine external tools replacing native checks | Scoped control ID + evidence note (drives 4-state N/A without false penalties) |
| `extensions{}` | Open-ended hook for future dimensions | Custom versioned keys backed by pinned `ref:`/`obs:`/`gap:` rules in `avd-assess` |

Illustrative profile (YAML sketch; canonical JSON Schema lands in `avd-assess` contracts):

```yaml
schema: avd-design-philosophy/v1
profileId: example-consumption-first
preset: near-zero-cloud-native   # optional starter label
stances:
  infraPosture: consumption-first
  hostLifecycle: ephemeral-cattle
  trustBoundary: identity-and-endpoint
  identityModel: cloud-native-entra
  toolingStrategy: floor-minimal
  resiliencyStance: rebuild-on-demand
declaredSubstitutes: []
complianceOverrides: []
extensions: {}
```

### 2.3 Curated starter presets (instances, not a closed list)

Starter presets are convenience templates written in `avd-design-philosophy/v1` — never a closed
taxonomy restricting future philosophies:

| Preset label | Primary optimization goal | Typical stance combination | How standing meters are judged |
|---|---|---|---|
| **Consumption-First (Near-Zero)** | Minimize idle burn; rely on identity + endpoint controls | `consumption-first`, `ephemeral-cattle`, `identity-and-endpoint`, `floor-minimal` | Strict idle floors + `FOR <= 5%` (`standing: prior`) + component checks |
| **Entitlement-First (Platform-Native)** | Activate already-purchased per-user suites before adding meters | `consumption-first` or `perimeter-enterprise` + `platform-native-maximize` | Generalized `EAR >= 80%` across declared paid suite controls |
| **Perimeter & Sovereignty-First** | Explicit network isolation and sovereign/regulatory boundaries | `perimeter-enterprise` or `sovereign-isolated`, `network-perimeter` | Standing meters treated as justified compliance investments when declared |
| **Overlay / Best-of-Breed** | Preserve existing investments alongside native AVD control plane | `hybrid-layered`, `best-of-breed-overlay` + `declaredSubstitutes[]` | Substituted native checks evaluate `not-applicable`; checks shift to integration hygiene |

## 3. Generalized philosophy-fit metrics and coherence gate

Every check derived from `T4` avoids soft `warn` grades on explicit contract violations, scoring
hard **`gap`** backed by pinned claims and reproducible arithmetic.

### 3.1 Floor compliance and Cost-Risk Inversion (`CRI`)

Regardless of profile, failing any Shared Floor invariant scores a hard `gap`. **Cost-Risk
Inversion** flags estates that carry high standing infrastructure overhead (`perimeter-enterprise`
or unmanaged network/SIEM/storage meters) while *either* failing Shared Floor controls *or*
declaring no regulatory/network-isolation justification for those meters.

### 3.2 Generalized Entitlement Activation Ratio (`EAR`)

Generalizing v1's `EAR_E5`, let $S$ be any declared paid suite or overlay tooling tier (for
example, an M365 license tier or declared third-party security/management suite), and let
$C_{\text{app}}(S)$ be the applicable AVD-relevant controls excluding items marked `not-applicable`
via `declaredSubstitutes[]` (coverage-bounded per `ADR 0061`):

$$\text{EAR}(S) = \frac{\sum_{i \in C_{\text{app}}(S)} w_i \cdot \mathbb{1}[\text{control } i \text{ active}]}{\sum_{i \in C_{\text{app}}(S)} w_i}$$

- **Starting prior:** `EAR(S) >= 80%` (`standing: prior`). Each inactive applicable control scores
  a hard `gap`, and `EAR(S) < 80%` flags the estate as **Entitlement Shelfware** alongside an
  upper-bound published annual list-price delta (disclosed strictly as an upper bound because
  actual EA/CSP discounts vary).

### 3.3 Philosophy-matched Fixed Overhead Ratio (`FOR`)

Measure standing platform overhead against total monthly AVD Azure spend using live Azure Retail
Prices API rates and settled `C17` `standing-cost-ledger.json` data:

$$\text{FOR} = \frac{\text{Monthly Standing Overhead (FW + NAT + PE + SIEM + DfC + Idle Disks + 3P Control Plane)}}{\text{Total Monthly AVD Azure Spend (Active Compute + Active Storage + Standing Overhead)}}$$

- **For `infraPosture: consumption-first` (`near-zero`), enforce dual bounds:**
  1. **Idle absolute-dollar floors (when hosts are off):** `<= $1/mo` SIEM idle, `<= $2/mo` paging
     idle, and `<= $10/mo` JIT recovery cold floor.
  2. **Active steady-state ratio prior:** `FOR <= 5%` (`standing: prior`, tightened from `15%` on
     `2026-12-22` via [T4-calibration-sweep.md](T4-calibration-sweep.md), paired with mandatory
     component-level standing-meter prohibition checks above `~200` users where fixed leaks dilute
     below `5%`).
- **For `perimeter-enterprise` / `sovereign-isolated`:** `FOR` is reported transparently for FinOps
  visibility rather than capped at `5%`; standing meters must instead tie back to declared
  compliance or isolation requirements.

### 3.4 Internal coherence gate (handoff to `T6` / `ADR 0062`)

Because an open schema permits arbitrary combinations of stances, every declared Philosophy Profile
must pass deterministic satisfiability checking (`Sat()`) in the `T6` interrogation engine
([ADR 0062](../knowledge/decisions/0062-deterministic-design-interrogation-engine.md)) before
estate scoring — catching self-contradictions such as `consumption-first` + `active-active` +
always-on Hub Firewall, or `cloud-native-entra` + legacy AD/NTLM app dependencies, with
`QuickXPlain` conflict sets and `FastDiag` repair explanations.

## 4. Empirical Instantiation #1: Microsoft commercial Near-Zero vs. E5 (v1 baseline preserved)

The locked `2026-12-22` v1 model serves as **Instantiation #1** — testing two concrete
`avd-design-philosophy/v1` presets (`near-zero` vs. `enterprise`) across commercial Microsoft
licensing tiers (`floor`, `e5`, additive `e7`):

### 4.1 v1 Axis 1 — `licenseTier` (`floor` / `e5` / `e7`)

- **`floor`** — Minimum AVD-eligible licensing: **Microsoft 365 F3**, **Microsoft 365 Business
  Premium** (`<= 300` users), **Microsoft 365 E3**, **Windows Enterprise E3 / VDA**, or **Windows
  Server + RDS CAL with Software Assurance** (commercial list pricing checked 2026-12-19:
  Business Premium `$22/u/mo`, E3 `$30.45–$39/u/mo`; actual EA/CSP terms vary).
- **`e5`** — **Microsoft 365 E5** (`$51.45–$60/u/mo` commercial list without/with Teams): adds
  **Entra ID P2**, **Microsoft Defender XDR** (MDE Plan 2, Defender for Cloud Apps, MDI, MDO, local
  AI agent discovery), **Microsoft Purview Suite**, **Microsoft Security Copilot** (included for
  eligible customers), and the **5 MB/user/day Microsoft Sentinel M365 E5 data grant**.
- **`e7`** *(optional additive Frontier rung on top of `e5`, GA May 1, 2026; `$99/u/mo` list)* —
  Adds **Microsoft 365 Copilot**, **SharePoint Advanced Management**, **Microsoft Entra Suite**
  (Entra ID Governance, Verified ID, Global Secure Access), and **Microsoft Agent 365**.
  - **Non-bundled items:** **Intune Suite** and Azure IaaS/PaaS meters remain separate in every
    tier.

### 4.2 v1 2×2 matrix (preserved verbatim as Instantiation #1)

| License tier \ Infra posture | `infraPosture: near-zero` (lean / consumption-first) | `infraPosture: enterprise` (full standing platform) |
|---|---|---|
| `licenseTier: floor` (F3, BP, E3, VDA, RDS; F1 flagged) | **Q1: Pure Near-Zero** (Canonical Pole A). Minimum eligible license + near-`$0` idle Azure overhead; compensates with LASR minimalism, Entra P1 CA, Edge/RDP controls, cold Blob lake, and deterministic L1 automation. | **Q3: Cost-Risk Inversion / Half-Built Enterprise** (Anti-pattern by default). Standing Azure Firewall, Private Link, and paid Defender for Cloud while identity, endpoint, and data stay at floor licensing. Hard `gap` unless explicit regulatory/network-isolation override applies. |
| `licenseTier: e5` (+ optional `e7` Frontier rung) | **Q2: License-Rich, Infra-Lean** (Common Enterprise Sweet Spot). Activates 100% of applicable E5 entitlements atop lean Azure compute, network, paging, and JIT recovery. | **Q4: Full Enterprise E5 / Frontier E7** (Canonical Pole B). Maximum depth across both planes paired with `Azure/FederalAVD` hub/firewall, Private Link, Sentinel + paid Defender for Cloud, ANF/multi-region DR, and sovereign compliance. |

Deployer alignment maps `near-zero` to lean native / AVM / stripped-down `Azure/FederalAVD` plus
`avd-landing-zone/planes/` overlays, and `enterprise` to full `Azure/FederalAVD` reference profiles
via sanitized `federalavd-handoff/v1` contracts
([ADR 0053](../knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md)).

### 4.3 Deterministic claim-validated traps (Instantiation #1, hard `gap`)

1. **`F1` ineligibility trap:** Microsoft 365 F1 declared on Windows 10/11 Enterprise
   multi-session without Windows Enterprise E3 / VDA or RDS CAL/SA.
2. **`F3` desktop-app trap:** Microsoft 365 F3 declared while the golden image or Intune deploys
   Microsoft 365 desktop client apps.
3. **`E5` Sentinel grant trap:** `OfficeActivity`, `SigninLogs`, or `AuditLogs` ingested into Log
   Analytics without Sentinel enabled (burning PAYG ingestion instead of the E5 data grant), or
   accidental Defender portal / Sentinel Data Lake attachment.
4. **`E7` GSA multi-session trap:** Windows Global Secure Access client assigned to pooled
   multi-session hosts (`ref:gsa-known-limitations#no-multi-session`).
5. **`Q3` cost-risk inversion trap:** `infraPosture: enterprise` paired with `licenseTier: floor`
   and no regulatory network-isolation override, quantified by comparing monthly standing Azure
   platform spend against the per-user E5 step-up delta (`~$21/u/mo` list, `$252/u/yr` upper bound;
   `E7 vs. E5` `~$39/u/mo`, `$468/u/yr` upper bound).

The `$0` offline calibration sweep over Instantiation #1 is preserved in
[T4-calibration-sweep.md](T4-calibration-sweep.md) (6-band `centralus` `FOR` curve, `~59`-user
Q3 crossover, and `EAR_E5` weighting sensitivity matrix).

## 5. Hypotheses (`H4.1`–`H4.5`)

| ID | Hypothesis | Measure | Falsifier | Target / Prior |
|---|---|---|---|---|
| **H4.1** | Cross-philosophy discrimination | Offline `avd-assess` fixture suite spanning `avd-design-philosophy/v1` presets (starting with Q1–Q4 + planted contradictions & `declaredSubstitutes[]`) | Any false posture penalty on a compliant declared philosophy, or any missed floor defect, shelfware, or cost-risk inversion | `100%` classification accuracy, `0` false posture penalties |
| **H4.2** | `consumption-first` overhead bound | Modeled `FOR` via live Azure Retail Prices API + `T+3d` settled `C17` `standing-cost-ledger.json` | `consumption-first` estate exceeds idle dollar floors or `FOR <= 5%` + component checks without a declared override | Idle `<= $1/$2/$10` floors; active `FOR <= 5%` (`standing: prior`, calibrated from `15%`) + component checks |
| **H4.3** | Entitlement activation & shelfware discrimination | Generalized `EAR(S)` on activated vs. shelfware fixtures (Instantiation #1: E5/E7) + convergent alignment vs. Maester / LASR / Secure Score | `EAR(S)` fails to separate activated from shelfware estates or diverges from independent posture scores | `EAR >= 80%` (`standing: prior`) separates activated (`>= 80%`) vs. shelfware (`< 50%`) |
| **H4.4** | Empirical agent/control-stack UX and density tax | Paired `avd-benchmark` (`C25`) A/B runs comparing contrasting declared profiles on identical VM SKUs (Instantiation #1: Near-Zero vs. E5 full-stack) | Statistically significant penalty omitted from sizing guidance, or zero-overhead assumption holds | Quantify exact P95 logon, input delay, RAM/CPU, and density deltas via `ADR 0059` exact paired sign-flip (`N >= 7` pairs default) |
| **H4.5** | Schema & claim soundness (extensibility proof) | `avd-assess` `tests/check_method.py` & pin provenance audit across base dimensions and at least one `extensions{}` fixture | Any philosophy rule lacks a pinned `ref:`/`obs:`/`gap:` anchor, or adding a new dimension breaks prior profile validation | `100%` pinned claim coverage, `0` breaking changes to existing profiles |

## 6. Protocol card

| ID | Unit of analysis | Factor and levels | Held constant | Primary outcome | Sample size / stopping rule | Falsifier |
|---|---|---|---|---|---|---|
| **H4.1** | Offline `avd-assess` fixture estate | Declared philosophy profile (starter presets + `declaredSubstitutes[]`) × compliant vs. planted defect | Pinned `avd-assess` `method.json` and philosophy rules | Check classification accuracy and false-penalty count | Deterministic CI matrix (`>= 8` fixtures; Instantiation #1 Q1–Q4 baseline) | Any false posture penalty or missed defect |
| **H4.2** | Priced model band / `C17` run ledger | User band (`5`–`2,500`) × `FOR <= 5%` prior + component checks | Regional retail SKU/meter prices, active hours assumption | Modeled vs. settled `FOR` and idle dollar floors | 6-band offline sweep + sandbox `T+3d` bills | Unexplained breach of idle floor or settled-vs-modeled mismatch |
| **H4.3** | Synthetic / reference estate fixture | `EAR` cutoff (`60%`–`90%`) × weighting (unweighted vs. severity vs. risk) | Declared `not-applicable` substitute mask | Separation accuracy & correlation with Maester/LASR/Secure Score | Fixture matrix across applicable suite controls (Instantiation #1: 7 E5 / 10 E7 controls) | Cutoff cannot separate activated vs. shelfware or diverges from posture |
| **H4.4** | Paired `avd-benchmark` `C25` run record | Profile Arm A vs. Profile Arm B (Instantiation #1: `near-zero` vs. `e5` full-stack) | Identical VM SKU, region, OS image, workload script, concurrency | P95 logon time, P95 input delay, CPU/RAM/user, max density | 3-run variance pilot, then `ADR 0059` exact paired sign-flip (`N >= 7` pairs default) | Significant penalty missing from sizing guidance or test fails |
| **H4.5** | Philosophy dimension / `extensions{}` rule | Base `avd-design-philosophy/v1` vs. extended dimension fixture | Pinned `references/*.yaml` | Share of rules with pinned `ref:` claim + backward-compatibility pass | Every commit touching philosophy schema / `method.json` | Missing pinned `ref:` or broken existing profile |

## 7. Evidence status, cross-program boundaries, and repo lane ownership

- **Cross-program separation:**
  - **`T4` (this program):** Defines the extensible `avd-design-philosophy/v1` schema, Shared Floor, and philosophy-fit metrics (`CRI`, `EAR`, `FOR`).
  - **`T6` ([T6-deterministic-avd-design-interrogation.md](T6-deterministic-avd-design-interrogation.md), [ADR 0062](../knowledge/decisions/0062-deterministic-design-interrogation-engine.md)):** Enforces declared stances and platform-physics rules deterministically at intake (`Sat()`, `QuickXPlain`, `FastDiag`).
  - **`T5` ([T5-near-zero-avd-migration-factory.md](T5-near-zero-avd-migration-factory.md), [ADR 0063](../knowledge/decisions/0063-open-source-near-zero-avd-migration-factory.md)):** Consumes validated philosophy outputs downstream inside the Migration Factory.
- **Repository lanes:**
  - **`avd-ops`:** Thesis manuscript, calibration record, ADRs (`0058`, `0059`, `0061`, `0062`).
  - **`avd-assess`:** Scoped design rules (`constraints.yaml`, 4-state N/A taxonomy), pinned licensing/boundary references, and canonical `avd-design-philosophy/v1` schema.
  - **`avd-current-state`:** Read-only collector and posture evaluator computing `EAR` and `FOR` using pinned `avd-assess` artifacts (initial `H4.1` evaluator landed in `avd-current-state#191`).
  - **`avd-benchmark`:** Spend-gated (`go batch <id> $<total>`) `C25` A/B trials for `H4.4`.
- **Current empirical status:** **Pre-registered (`2026-12-22`, v2 generalized pre-data-collection `2026-12-23`).** Live Microsoft Learn checks (`2026-12-22`) and `$0` offline calibration sweeps for Instantiation #1 (`H4.2`/`H4.3`) are recorded in [T4-calibration-sweep.md](T4-calibration-sweep.md). To match `T5`/`T6` reproducibility parity, `T4-calibration-sweep.md` still needs a pinned pure-stdlib simulator script and SHA-256 hash. Multi-philosophy `H4.1` fixtures, settled `C17` bills (`H4.2` empirical), and `avd-benchmark` `C25` A/B trials (`H4.4`) remain pending.

## 8. Amendments

- `2026-12-22`: Locked `T4` v1 as `pre-registered`; calibrated `FOR` active starting prior from
  `15%` to `5%` (paired with mandatory component-level standing-meter checks above `~200` users)
  based on the `$0` offline `centralus` sweep in [T4-calibration-sweep.md](T4-calibration-sweep.md).
- `2026-12-22`: Landed initial `H4.1` evaluator in `avd-current-state#191`. Following a 2-round
  cross-family adversarial design review and live Microsoft Learn verification (NVIDIA GRID 25-user
  cap, disconnected Azure Local AVD, Azure Government Secret portal boundary, Entra Kerberos vs.
  legacy AD/NTLM), codified the scoped expansion in
  [design-analysis-methodology-spec.md](../design-analysis-methodology-spec.md) and
  [ADR 0061](../knowledge/decisions/0061-scoped-design-analysis-methodology-and-constraint-engine.md)
  (three observable scopes `est-`/`sub-`/`hp-`, flat constraint rule table, 4-state N/A taxonomy,
  coverage-bounded `EAR_E5`, `Q3` demoted to attestable `tension`, and portal UI gated until
  updated `avd-assess` contracts land).
- `2026-12-23`: Clarified cross-program boundaries with locked `T5`
  ([T5-near-zero-avd-migration-factory.md](T5-near-zero-avd-migration-factory.md),
  [ADR 0063](../knowledge/decisions/0063-open-source-near-zero-avd-migration-factory.md)) and
  locked `T6`
  ([T6-deterministic-avd-design-interrogation.md](T6-deterministic-avd-design-interrogation.md),
  [ADR 0062](../knowledge/decisions/0062-deterministic-design-interrogation-engine.md)), noted that
  active `H4.2` evaluation uses `FOR <= 5%` plus component-level checks above `~200` users, and
  flagged adding a pinned pure-stdlib simulator SHA-256 to `T4-calibration-sweep.md`.
- `2026-12-23 (v2)`: Pre-data-collection generalization (`0` live runs executed, `corpus = 0`) from
  a closed *Near-Zero vs. E5* SKU contrast to an open, extensible **Composable Design Philosophies**
  schema (`avd-design-philosophy/v1`) layered over the Shared Non-Negotiable Floor. Generalizes
  `EAR_E5` to `EAR(S)`, keeps `FOR <= 5%` scoped to `consumption-first` profiles, adds the
  `extensions{}` extensibility proof to `H4.5`, and preserves the complete v1 *Near-Zero vs. E5*
  matrix, traps, and `T4-calibration-sweep.md` outputs verbatim as **Empirical Instantiation #1**.
