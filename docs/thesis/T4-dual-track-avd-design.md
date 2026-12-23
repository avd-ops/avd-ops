# T4: Near-Zero vs. E5 — a two-axis methodology for AVD estate design

- **Program:** Program 02
- **Status:** `pre-registered` (locked `2026-12-22`; `FOR` calibrated from `15%` to `5%` via [T4-calibration-sweep.md](T4-calibration-sweep.md))
- **Domain:** `design-methodology`
- **Locked date:** `2026-12-22`
- **Companion ADR:** [ADR 0058](../knowledge/decisions/0058-dual-track-avd-design-and-research-framework.md)
- **Registry entry:** [theses.yaml](theses.yaml) (`T4`)
- **Program index:** [README.md](README.md) (keeps Program 01 [thesis.md](thesis.md) and [research-design.md](research-design.md) frozen at `2026-12-10`)

> Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
> This document states claims the project intends to test. A
> claim listed here is not a claim that the project has already proven it; section 7 states what
> exists today and what awaits specification and empirical runs.

## 1. Abstract and thesis statement

Azure Virtual Desktop (AVD) assessment guidance typically grades every estate against a single
implicit checklist. That single-target model penalizes lean, consumption-first estates for
deliberately omitting standing enterprise meters (such as always-on firewalls, Private Link, paid
Defender for Cloud plans, or uncapped SIEM workspaces) while letting license-rich estates pass
without activating the security, compliance, and AI governance capabilities they already pay for.

**Thesis (`T4`).** AVD estate design is governed by a **two-axis methodology**
(`licenseTier` × `infraPosture`) layered over one **Shared Non-Negotiable Floor** covering UX,
identity, host hardening, FinOps hygiene, and human oversight. Separating what an organization
already licenses per user from how much standing Azure infrastructure overhead it accepts turns
"optimal AVD design" into four explicit, testable quadrants—exposing the **"Muddy Middle"**
(**Half-Built Enterprise** cost-risk inversion and **Shelfware Enterprise** unused entitlements) as
the dominant design failure mode.

`T4` preserves full traceability under Program 01's `T2` discipline: the quadrant is an explicit
intake choice, and every check, capability ceiling, licensing trap, and compensating control traces
to pinned `ref:`, `obs:`, or `gap:` records. Quantitative starting thresholds (`FOR <= 5%`, calibrated
from `15%` on `2026-12-22`, and `EAR_E5 >= 80%`) are registered as **`standing: prior`** and
calibrated by the research protocol in section 5 rather than treated as fixed dogma.

## 2. Two-axis conceptual model

### 2.1 Axis 1 — `licenseTier` (per-user entitlement envelope)

- **`floor`** — Minimum AVD-eligible licensing: **Microsoft 365 F3**, **Microsoft 365 Business
  Premium** (`<= 300` users), **Microsoft 365 E3**, **Windows Enterprise E3 / VDA**, or **Windows
  Server + RDS CAL with Software Assurance** (commercial list pricing checked 2026-12-19:
  Business Premium `$22/u/mo`, E3 `$30.45–$39/u/mo`; actual EA/CSP terms vary).
  - **Microsoft 365 F1 trap (verified 2026-12-22):** Microsoft 365 F1 is **not** an AVD-eligible
    license for Windows 10/11 Enterprise multi-session (and grants read-only web/mobile Office
    only). Frontline workers on F1 require a step-up to F3, a separate Windows Enterprise E3 / VDA
    add-on, or Windows Server + RDS CAL/SA.
  - **Microsoft 365 F3 desktop-app trap (verified 2026-12-22):** Microsoft 365 F3 is AVD-eligible
    for Windows 11 Enterprise multi-session, **but excludes Microsoft 365 desktop client apps**
    (Word, Excel, PowerPoint, Outlook desktop); F3 estates are restricted to web/mobile apps.
- **`e5`** — **Microsoft 365 E5** (primary enterprise anchor; `$51.45–$60/u/mo` commercial list
  without/with Teams): adds **Entra ID P2** (Risk-based Conditional Access, Identity Protection,
  Privileged Identity Management, Access Reviews), **Microsoft Defender XDR** (MDE Plan 2,
  Defender for Cloud Apps, MDI, MDO, local AI agent discovery), **Microsoft Purview Suite**
  (automatic labeling, Endpoint and inline Edge DLP, DSPM for AI, Insider Risk Management,
  Adaptive Protection, 10-year Audit), **Microsoft Security Copilot** (included for eligible
  customers, including Copilot in Intune), and the **5 MB/user/day Microsoft Sentinel M365 E5 data
  grant**.
- **`e7`** *(optional additive Frontier rung on top of `e5`, GA May 1, 2026; `$99/u/mo` list)* —
  Adds **Microsoft 365 Copilot** + **SharePoint Advanced Management** (oversharing remediation),
  **Microsoft Entra Suite** (Entra ID Governance, Verified ID, Global Secure Access), and
  **Microsoft Agent 365** (enterprise AI agent governance). Kept additive so the core methodology
  remains a sharp **Near-Zero vs. E5** contrast while accurately modeling Frontier tenants.
  - **Critical E7 multi-session boundary:** The Windows Global Secure Access (GSA) client **does
    not support AVD multi-session** (already pinned in `avd-assess` as
    `ref:gsa-known-limitations#no-multi-session`). On `e7`, Entra Internet/Private Access applies
    only to managed client devices and single-session personal AVD / Windows 365.
  - **Non-bundled items:** **Intune Suite** (Endpoint Privilege Management, Enterprise App
    Management, Advanced Analytics) is a separate add-on and is **not** bundled in E5 or E7. Azure
    IaaS/PaaS meters (VMs, FSLogix storage, Azure Firewall, Private Link, Defender for Cloud paid
    plans, non-granted Log Analytics/Sentinel ingestion) remain separate in every tier.

### 2.2 Axis 2 — `infraPosture` (standing Azure platform overhead)

- **`near-zero`** — Consumption-first minimalism targeting `$0` idle Azure platform overhead
  (`<= $1/mo` SIEM idle, `<= $2/mo` paging idle, `<= $10/mo` JIT recovery cold floor):
  - Dense pooled multi-session, scaling plans (`MinActive = 0%` off-hours), `Start VM on Connect`,
    personal hibernation, Ephemeral OS Disks, and Automated Host Pools where eligible.
  - Standalone VNet + default-deny NSGs (intra-subnet east-west blocked + service-tag egress
    allowlist per [ADR 0047](../knowledge/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md)),
    free Service Endpoints + Resource Instance Rules (optional OSS NVA or Azure DNS Resolver
    Security Policy for egress filtering), right-sized Azure Files (no idle 4 TiB pool floor).
  - Capped Log Analytics (`dailyQuotaGb = 0.05`, 5 GB/mo free grant, free `_LogOperation`
    `OverQuota` check, cold Blob lake + DuckDB per [near-zero-siem-spec.md](../near-zero-siem-spec.md),
    or strictly grant-bounded Sentinel when paired with `e5`), Defender for Cloud Foundational
    CSPM (free), [ADR 0040](../knowledge/decisions/0040-serverless-avd-alz-alert-paging.md)
    `$0–$2/mo` serverless paging, ADR 0047 `$0` Tier 1/2 canaries + deterministic non-LLM L1
    single-host isolation, and [ADR 0048](../knowledge/decisions/0048-near-zero-jit-cyber-recovery-desktops.md)
    Pattern B JIT-ephemeral cyber recovery (`<= $10/mo` cold).
  - **Deployer alignment:** Lean native / Azure Verified Modules / stripped-down
    `Azure/FederalAVD` (Standalone / Entra-joined) plus `avd-landing-zone/planes/` near-zero
    overlays.
- **`enterprise`** — Full standing enterprise Azure platform:
  - Hub-and-Spoke or Virtual WAN with **Azure Firewall Standard/Premium** (strictly no TLS
    termination on AVD control-plane traffic), **AVD Private Link** (`connection`/`feed`/`global`)
    plus Storage/Key Vault Private Endpoints and Private DNS, and Azure Bastion.
  - Full Microsoft Sentinel (consuming E5 grant + budgeted ingestion/retention) and paid Defender
    for Cloud plans (Servers, Storage, Key Vault).
  - Azure Files Premium ZRS/GRS or Azure NetApp Files (with cross-region replication for sub-hour
    RPO/RTO), vaulted backup, Automated Host Pools with validation rings, and measured commitment
    floors (Reservations / Savings Plans).
  - **Deployer alignment:** `Azure/FederalAVD` enterprise/sovereign reference deployer via
    sanitized `federalavd-handoff/v1` contracts ([ADR 0053](../knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md)),
    including Commercial, US Government, Secret, Top Secret, and CMK-HSM profiles.

### 2.3 The 2×2 design matrix (three valid archetypes + one anti-pattern)

| License tier \ Infra posture | `infraPosture: near-zero` (lean / consumption-first) | `infraPosture: enterprise` (full standing platform) |
|---|---|---|
| `licenseTier: floor` (F3, BP, E3, VDA, RDS; F1 flagged) | **Q1: Pure Near-Zero** (Canonical Pole A). Minimum eligible license + near-`$0` idle Azure overhead; compensates with LASR minimalism, Entra P1 CA, Edge/RDP controls, cold Blob lake, and deterministic L1 automation. | **Q3: Cost-Risk Inversion / Half-Built Enterprise** (Anti-pattern by default). Standing Azure Firewall, Private Link, and paid Defender for Cloud while identity, endpoint, and data stay at floor licensing. Hard `gap` unless explicit regulatory/network-isolation override applies. |
| `licenseTier: e5` (+ optional `e7` Frontier rung) | **Q2: License-Rich, Infra-Lean** (Common Enterprise Sweet Spot). Activates 100% of applicable E5 entitlements (Entra P2 Risk CA + PIM, MDE P2, Purview DLP/DSPM for AI, Security Copilot, grant-bounded Sentinel or Near-Zero SIEM) atop lean Azure compute, network, paging, and JIT recovery. | **Q4: Full Enterprise E5 / Frontier E7** (Canonical Pole B). Maximum depth across both planes: 100% E5 (or E7) activation paired with `Azure/FederalAVD` hub/firewall, Private Link, Sentinel + paid Defender for Cloud, ANF/multi-region DR, and sovereign compliance. |

### 2.4 Shared Non-Negotiable Floor (mandatory across Q1–Q4)

Near-Zero never means insecure, and Full Enterprise never excuses sloppy FinOps. Any violation of
the Shared Floor scores a hard `gap` regardless of quadrant:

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

## 3. Opinionated validation math and claim-backed traps

Every check derived from `T4` avoids soft `warn` grades on explicit contract violations, scoring
hard **`gap`** backed by pinned claims and reproducible arithmetic.

### 3.1 Entitlement Activation Ratio (`EAR_E5`) and shelfware signal

For `licenseTier: e5` (and additive `e7`), let $C_{\text{app}}$ be the set of applicable
AVD-relevant suite controls (excluding controls marked `not-applicable` because the operator
declared a genuine third-party substitute in intake, such as an external SIEM):

$$\text{EAR}_{\text{E5}} = \frac{\sum_{i \in C_{\text{app}}} w_i \cdot \mathbb{1}[\text{control } i \text{ active}]}{\sum_{i \in C_{\text{app}}} w_i}$$

- **Applicable E5 control set:** Entra ID P2 Risk-based CA, PIM for AVD/Azure admins, MDE Plan 2
  onboarding + VDI exclusions, Defender for Cloud Apps MDE integration, Purview Endpoint/inline
  Edge DLP + DSPM for AI, Security Copilot governance, and Sentinel M365 E5 data grant usage (when
  Sentinel is enabled). Additive `e7` controls: SharePoint Advanced Management oversharing checks,
  Entra ID Governance, and Microsoft Agent 365 governance.
- **Starting prior:** `EAR_E5 >= 80%` (`standing: prior`). Each inactive applicable control scores
  a hard `gap`, and `EAR_E5 < 80%` flags the estate as **Shelfware E5**.
- **Transparent upper-bound dollar signal:** Report the published commercial annual list-price
  delta beside `EAR_E5` (labeled strictly as an upper bound; actual EA/CSP discounts vary):
  `~$21/user/mo` (`$252/user/yr`) for `E5 vs. E3`, and `~$39/user/mo` (`$468/user/yr`) for
  `E7 vs. E5`.

### 3.2 Fixed Overhead Ratio (`FOR`) and dual Near-Zero bounds

For `infraPosture: near-zero`, measure standing platform overhead against total monthly AVD Azure
spend using live Azure Retail Prices API rates and settled `C17` `standing-cost-ledger.json` data:

$$\text{FOR} = \frac{\text{Monthly Standing Overhead (FW + NAT + PE + SIEM + DfC + Idle Disks + 3P Control Plane)}}{\text{Total Monthly AVD Azure Spend (Active Compute + Active Storage + Standing Overhead)}}$$

- **Dual bound (both enforced in `near-zero`):**
  1. **Idle absolute-dollar floors (when hosts are off):** `<= $1/mo` SIEM idle, `<= $2/mo` paging
     idle, and `<= $10/mo` JIT recovery cold floor.
  2. **Active steady-state ratio prior:** `FOR <= 5%` (`standing: prior`, tightened from `15%` on
     `2026-12-22` via [T4-calibration-sweep.md](T4-calibration-sweep.md), and paired with mandatory
     component-level standing-meter prohibition checks above `~200` users where fixed leaks dilute
     below `5%`).
- **Hard `gap` triggers in `near-zero`:** Uncapped Log Analytics workspace (`dailyQuotaGb == -1`),
  missing `_LogOperation` `OverQuota` check, Sentinel attached outside an E5 data-grant or explicit
  cap envelope, unjustified always-on Azure Firewall / NAT Gateway / Private Endpoints / paid
  Defender for Cloud plans / idle 4 TiB ANF pool, or personal VMs without auto-deallocation or
  hibernation.

### 3.3 Deterministic claim-validated traps (hard `gap`)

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
   and `complianceProfile: standard` (no regulatory network-isolation override), quantified by
   comparing monthly standing Azure platform spend against the per-user E5 step-up delta.

## 4. Hypotheses (`H4.1`–`H4.5`)

| ID | Hypothesis | Measure | Falsifier | Target / Prior |
|---|---|---|---|---|
| **H4.1** | Matrix discrimination | Offline `avd-assess` fixture suite spanning Q1–Q4 plus planted contradictions | Any false penalty on compliant Q1/Q2 estates, or any missed E5 shelfware, Near-Zero leak, or Q3 inversion | `100%` classification accuracy, `0` false penalties on Q1/Q2 |
| **H4.2** | Near-Zero overhead bound | Modeled `FOR` via live Azure Retail Prices API + `T+3d` settled `C17` `standing-cost-ledger.json` | Q1/Q2 exceeds idle dollar floors or calibrated `FOR` bound without an exception | Idle `<= $1/$2/$10` floors; active `FOR <= 5%` (`standing: prior`, calibrated from `15%`) + component checks |
| **H4.3** | E5 activation & shelfware discrimination | `EAR_E5` on activated vs. shelfware fixtures + convergent alignment vs. Maester / LASR / Secure Score | `EAR_E5` fails to separate activated from shelfware estates or diverges from independent posture scores | `EAR_E5 >= 80%` (`standing: prior`) separates activated (`>= 80%`) vs. shelfware (`< 50%`) |
| **H4.4** | Empirical E5 agent UX and density tax | Paired `avd-benchmark` (`C25`) A/B runs (Near-Zero host vs. E5 full-stack host on identical VM SKUs) | Statistically significant penalty omitted from sizing guidance, or zero-overhead assumption holds | Quantify exact P95 logon, input delay, RAM/CPU, and density deltas (Hedges' $g$, Cliff's $\delta$) |
| **H4.5** | License and boundary claim soundness | `avd-assess` `tests/check_method.py` & pin provenance audit over all `T4` rules | Any license, E5/E7 entitlement, or multi-session rule lacks a pinned `ref:` claim | `100%` pinned `ref:` coverage, `0` ungrounded assertions |

## 5. Threshold calibration and validation protocol

Both starting numbers (`FOR <= 5%`, calibrated from `15%` on `2026-12-22`, and `EAR_E5 >= 80%`)
are explicitly **pre-registered priors** (`standing: prior`), never permanent dogma. Changes happen
only through a reviewed pull request citing logged `obs:` evidence or sensitivity outputs:

1. **`FOR` scale-curve parametric sweep (`$0` offline, live Azure Retail Prices API):**
   Because fixed dollar floors behave nonlinearly across user counts (for example, a `$10/mo` cold
   recovery floor is `16.7%` of a `$50/mo` 5-user estate, while a `$900/mo` firewall is `5.7%` of
   a `$15,000/mo` 500-user estate), sweep Q1–Q4 across **6 user bands** (`5`, `25`, `100`, `250`,
   `500`, `2,500` users) against `10%`, `15%`, and `25%` cutoffs to determine whether `FOR` stays
   flat or becomes a banded function of user count.
2. **`FOR` empirical bill calibration (`H4.2`):**
   Compare modeled `FOR` against `T+3d` Cost Management settled `C17`
   `standing-cost-ledger.json` bills from real sandbox runs under explicit `go batch <id> $<total>`
   approval.
3. **`EAR_E5` sensitivity and convergent validity (`H4.3`):**
   Evaluate unweighted vs. severity-weighted `EAR_E5` across `60%`, `70%`, `80%`, and `90%`
   cutoffs over synthetic and reference estate fixtures, checking correlation with Maester pass
   rates, LASR review coverage, and Defender Secure Score. Confirm `not-applicable` exclusions
   prevent false shelfware flags when a third-party substitute is declared.
4. **Empirical UX/density tax trial (`H4.4`):**
   Follow Program 01's statistical protocol ([research-design.md §3](research-design.md#3-pre-registered-statistical-analysis-plan)):
   3-run variance pilot per arm, then paired fixed-density A/B runs on identical VM SKUs measuring
   **Arm A (Near-Zero host: MDE P1/AV + WDAC + reviewed WDOT)** vs. **Arm B (E5 host: MDE P2 +
   Purview Endpoint DLP + hub egress inspection)**, reporting run-level Welch's $t$, 95% bootstrap
   CI, Hedges' $g$, and Cliff's $\delta$.

## 6. Protocol card

| ID | Unit of analysis | Factor and levels | Held constant | Primary outcome | Sample size / stopping rule | Falsifier |
|---|---|---|---|---|---|---|
| **H4.1** | Offline `avd-assess` fixture estate | Quadrant `Q1`–`Q4` × compliant vs. planted defect | Pinned `avd-assess` `method.json` and `tracks.yaml` | Check classification accuracy and false-penalty count | Deterministic CI matrix (`>= 8` fixtures) | Any Q1/Q2 false penalty or missed defect |
| **H4.2** | Priced model band / `C17` run ledger | User band (`5`–`2,500`) × `FOR` cutoff (`10%`, `15%`, `25%`) | Regional retail SKU/meter prices, active hours assumption | Modeled vs. settled `FOR` and idle dollar floors | 6-band offline sweep + sandbox `T+3d` bills | Unexplained breach of idle floor or settled-vs-modeled mismatch |
| **H4.3** | Synthetic / reference E5 estate fixture | `EAR_E5` cutoff (`60%`–`90%`) × weighting (unweighted vs. severity) | Declared `not-applicable` substitute mask | Separation accuracy & correlation with Maester/LASR/Secure Score | Fixture matrix across all 7 E5 control groups | Cutoff cannot separate activated vs. shelfware or diverges from posture |
| **H4.4** | Paired `avd-benchmark` `C25` run record | Arm A (`near-zero` host) vs. Arm B (`e5` full-stack host) | Identical VM SKU, region, OS image, workload script, concurrency | P95 logon time, P95 input delay, CPU/RAM/user, max density | 3-run variance pilot, then $N \ge 5$ runs/arm (power-sized) | Significant penalty missing from sizing guidance or test fails |
| **H4.5** | `T4` check rule in `avd-assess` | Static provenance audit | Pinned `references/*.yaml` | Share of rules with pinned `ref:` claim | Every commit touching `tracks.yaml` / `method.json` | Any rule asserts a license/boundary without pinned `ref:` |

## 7. Evidence status and repo lane ownership

- **`avd-ops` (this step):** Multi-thesis framework ([README.md](README.md), [theses.yaml](theses.yaml),
  [template.md](template.md)), `T4` pre-registration draft (this file), and
  [ADR 0058](../knowledge/decisions/0058-dual-track-avd-design-and-research-framework.md).
- **`avd-assess` (planned Step 2 — not yet specced):** Refresh `references/avd-licensing.yaml`,
  add pinned refs for F1/F3, M365 E5/E7 comparison, Security Copilot inclusion, and Agent 365
  governance; add `methods/design-tracks.md`, `gaps/design-tracks.md`, `tracks.yaml`, and optional
  backwards-compatible `C19`/`C20`/`C21` fields (`licenseTier`, `infraPosture`, `EAR_E5`, `FOR`).
- **`avd-current-state` (downstream):** Collects facts needed to compute `EAR_E5` and `FOR`
  read-only using pinned `avd-assess` artifacts.
- **`avd-benchmark` (downstream):** Runs spend-gated (`go batch <id> $<total>`) `C25` A/B trials
  for `H4.4`.
- **Current empirical status:** **Pre-registered (`2026-12-22`).** Microsoft Learn facts for F1,
  F3, E5, E7, Security Copilot, Intune Suite separation, and GSA multi-session exclusion were
  checked live on `2026-12-22`, and the `$0` offline calibration sweeps (`H4.2` 6-band `centralus`
  Retail Prices sweep + `H4.3` `EAR_E5` sensitivity matrix) are recorded in
  [T4-calibration-sweep.md](T4-calibration-sweep.md). Automated `avd-current-state` evaluation
  (`H4.1`), settled `C17` bills (`H4.2` empirical), and `avd-benchmark` `C25` A/B trials (`H4.4`)
  remain pending.

## Amendments

- `2026-12-22`: Locked `T4` as `pre-registered`; calibrated `FOR` active starting prior from `15%`
  to `5%` (paired with mandatory component-level standing-meter checks above `~200` users) based on
  the `$0` offline `centralus` sweep in [T4-calibration-sweep.md](T4-calibration-sweep.md).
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
  candidate/pending-merge `T6`
  ([ADR 0062](../knowledge/decisions/0062-deterministic-design-interrogation-engine.md)): `T4`
  defines the two-axis quadrants (`licenseTier` × `infraPosture`), `FOR`, and `EAR_E5`; `T6` /
  `ADR 0062` enforces those axes and licensing traps deterministically at intake; `T5` / `ADR 0063`
  consumes them in the Migration Factory. Active `H4.2` evaluation uses the `2026-12-22` calibrated
  `FOR <= 5%` prior paired with mandatory component-level standing-meter checks above ~200 users
  (superseding the initial `10%`/`15%`/`25%` sweep grid in section 6). To match `T5`/`T6`
  reproducibility parity, [T4-calibration-sweep.md](T4-calibration-sweep.md) should gain a pinned
  pure-stdlib simulator script and SHA-256 hash. Section 7's earlier *"planned Step 2 — not yet
  specced"* wording for `avd-assess` is superseded by ADRs `0061` and `0062`.
