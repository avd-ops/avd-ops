# T6: Deterministic design interrogation for Azure Virtual Desktop — a constraint-satisfaction framework for zero-LLM architecture alignment and migration factory intake

- **Program:** Program 04
- **Status:** `pre-registered` (`proposed` | `pre-registered` | `active` | `supported` | `partially-supported` | `falsified`)
- **Domain:** `design-methodology`
- **Locked date:** `2026-12-23`
- **Companion ADRs:** [ADR 0062](../knowledge/decisions/0062-deterministic-design-interrogation-engine.md) (primary); aligns with [ADR 0058](../knowledge/decisions/0058-dual-track-avd-design-and-research-framework.md), [ADR 0059](../knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md), and [ADR 0061](../knowledge/decisions/0061-scoped-design-analysis-methodology-and-constraint-engine.md)
- **Registry entry:** [theses.yaml](theses.yaml) (`T6`)
- **Program index:** [README.md](README.md)
- **Calibration record:** [T6-calibration-sweep.md](T6-calibration-sweep.md) (simulator SHA-256 `e9b57357b03d46120442a1af58bdfdfbdca9af69fc7fd5830dd86dc2986816fa`; Revision 3 incorporates Round 1 3-lens red-team and cold Round 3 cross-family red-team triage prior to lock)

> **Notice:** Personal project, not for production, as is, not affiliated with the author's employer or Microsoft. This document states claims the project intends to test. A claim listed here is not a claim that the project has already proven it; every uncalibrated quantitative threshold is marked `standing: prior`.

> **Post-registration execution amendment (2026-12-24):** Without modifying locked hypotheses or calibration records, only the **offline deterministic runtime slice** of `T6` (`interrogate.py`, `H6.1`/`H6.4` solver checks, `T4` profile fixtures under the shared Design Methodology umbrella, and a thin `C19` → `deploy-config/v1` compiler) is active for the 6-month window ([README.md](README.md#portfolio-consolidation-and-6-month-execution-plan-2026-12-24)). Human and external-expert studies (`H6.2`, `H6.3`, `H6.5`) are parked for this 6-month window.

---

## 1. Abstract and Thesis Statement

Translating stakeholder requirements into an internally consistent Azure Virtual Desktop (AVD) architecture remains error-prone. Static intake forms present flat checklists that induce respondent fatigue and jargon misclassification, whereas unconstrained large language model (LLM) interviews introduce non-reproducibility, silent coercion of unknown facts into implicit defaults, citation drift, and incompatibility with air-gapped or sovereign-cloud workflows.

**Thesis (Candidate `T6`).** AVD architecture alignment and Migration Factory intake can be formulated as a **zero-LLM, Dynamic Constraint Satisfaction Problem (DCSP)** partitioned across the three observable scopes established in `ADR 0061` (`est-*`, `sub-*`, `hp-*`), pairing a **classical existential satisfiability oracle** (for `QuickXPlain` Minimal Unsatisfiable Subsets and priority-ordered `FastDiag` Minimal Correction Subsets over confirmed facts vs. defeasible priors), **Strong Kleene three-valued logic ($K_3$)** (to surface `unknown` and `undecided` epistemic states strictly as Discovery Blockers), a **joint estate-level cross-cohort check**, and a **bounded Persona Bifurcation Operator ($\sigma$)** guarded by explicit fixed-floor cost checks. Any optional LLM layer is strictly subordinated as a redacted, human-confirmed front-end translator—never an architectural authority.

---

## 2. Conceptual Model and Mathematical Definitions

### 2.1 Theoretical foundations and motivating precedents

Six foundational lines of computer science research underpin this framework. These citations establish the underlying algorithms and logic—they do **not** empirically validate this engine's AVD rules, cost assumptions, or completeness:

1. **Knowledge-based configuration:** Mittal & Frayman (1989) model configuration as assembling valid artifacts from predefined typed components subject to structural and functional constraints; Felfernig et al. (2014) survey industrial interactive configurators and debugging workflows.
2. **Feature models & automated SAT/CSP analysis:** Kang et al. (1990) introduced Feature-Oriented Domain Analysis (FODA) with cross-tree `requires`/`excludes` invariants. Batory (2005) mapped feature models onto propositional formulas for SAT analysis, and Benavides et al. (2010) surveyed two decades of CSP/SAT analysis operations.
3. **Dynamic / Conditional CSPs:** Mittal & Falkenhainer (1990) formalized activation conditions so variables and constraints activate conditionally only when trigger facts hold—directly modeling behavioral question guards (`requires`).
4. **Model-based diagnosis & interactive conflict repair:** Rooted in Reiter (1987), Junker's (2004) **`QuickXPlain`** extracts a **Minimal Unsatisfiable Subset (MUS)** (minimal conflict set) via divide-and-conquer, and Felfernig et al.'s (2012) **`FastDiag`** computes a preferred **Minimal Correction Subset (MCS)** (minimal diagnosis) directly over a priority-ordered assertion list.
5. **Variable-ordering heuristics & cloud-verification precedents:** Haralick & Elliott (1980) established Minimum Remaining Values (MRV, *smallest* remaining domain) fail-first ordering for backtracking search, while Sabin & Weigel (1998) surveyed configuration solver architectures. As *motivating industrial precedents* (not proofs of this engine's coverage), Backes et al. (2018) (*Zelkova*) and Jayaraman et al. (2019) (*SecGuru*) illustrate SMT-based verification over cloud access and network configurations.
6. **Strong Kleene three-valued logic & goal-oriented elicitation:** Kleene (1952) introduced strong three-valued logic ($K_3$), while van Lamsweerde (2001) formalized goal-oriented requirements elaboration and conflict resolution.

### 2.2 Formal engine state tuple

We define the deterministic interrogation engine state as:

$$\mathcal{M} = \bigl(V,\, D_{\text{std}},\, P,\, B_{\text{bg}},\, C_{\text{soft}},\, B,\, Q,\, \mathcal{T},\, A_{\text{soft}},\, R_{\text{retired}},\, V_{\text{LB}},\, \tau,\, \Phi\bigr)$$

- **Scoped fact variables ($V = V_{\text{est}} \cup V_{\text{sub}} \cup V_{\text{hp}}$):** Partitioned strictly along `ADR 0061`'s three observable scopes—tenant/identity (`est-*`), landing-zone/subscription/network (`sub-*`), and host-pool/workload (`hp-*`). Cross-scope links are modeled as explicit `C11` `isolationEdges` facts.
- **Standard domains vs. epistemic meta-states ($D_{\text{std}}$):** Standard finite domains $D_{\text{std}}(v)$ hold **only** real platform/policy enum values. Epistemic meta-states are stored separately on each variable record so diagnostics preserve their exact distinction:
  - `unknown`: an unobserved technical or empirical fact requiring discovery or measurement.
  - `undecided`: a stakeholder choice deliberately deferred for later governance sign-off.
- **Strong Kleene three-valued logic ($K_3$) semantics (no Bochvar mixing):** For blocker enumeration after `Sat()` succeeds, both `unknown` and `undecided` map to Kleene $\mathbf{U}$ while preserving their original tag in blocker metadata. Atomic relational predicates (`=`, `!=`, `in`, `>=`) are **strict** (returning $\mathbf{U}$ whenever any operand is $\mathbf{U}$). Compound Boolean formulas use pure **Strong Kleene ($K_3$)** connectives (Kleene, 1952):

| $x$ | $y$ | $\neg x$ | $x \land y$ | $x \lor y$ | $x \rightarrow y$ |
|:---:|:---:|:---:|:---:|:---:|:---:|
| $\mathbf{T}$ | $\mathbf{T}$ | $\mathbf{F}$ | $\mathbf{T}$ | $\mathbf{T}$ | $\mathbf{T}$ |
| $\mathbf{T}$ | $\mathbf{U}$ | $\mathbf{F}$ | $\mathbf{U}$ | $\mathbf{T}$ | $\mathbf{U}$ |
| $\mathbf{T}$ | $\mathbf{F}$ | $\mathbf{F}$ | $\mathbf{F}$ | $\mathbf{T}$ | $\mathbf{F}$ |
| $\mathbf{U}$ | $\mathbf{U}$ | $\mathbf{U}$ | $\mathbf{U}$ | $\mathbf{U}$ | $\mathbf{U}$ |
| $\mathbf{F}$ | $\mathbf{U}$ | $\mathbf{T}$ | $\mathbf{F}$ | $\mathbf{U}$ | $\mathbf{T}$ |
| $\mathbf{F}$ | $\mathbf{F}$ | $\mathbf{T}$ | $\mathbf{F}$ | $\mathbf{F}$ | $\mathbf{T}$ |

  *(Because $\mathbf{F} \land \mathbf{U} = \mathbf{F}$, compound rules whose known branch already determines falsehood short-circuit cleanly under $K_3$—unlike Bochvar $B_3$.)*
- **Persona & overlay priors ($P$):** Composable starting templates mirroring `avd-assess` `use-cases.yaml`. Overlays **seed defeasible default proposals only**—they carry no implicit constraint precedence and evaluate identically through the flat arity 1–3 rule table (`constraints.yaml`).
- **Immutable background ($B_{\text{bg}} = C_{\text{hard}}$) vs. priority-ordered relaxable assertions ($C_{\text{user}}$):**
  - $B_{\text{bg}}$ encodes verified product, licensing, sovereignty, and physical-boundary rules (`class: infeasible | ineligible`).
  - $C_{\text{user}} = [C_{\text{prior}},\, C_{\text{confirmed}}]$ is ordered **least-preferred first, most-preferred last** to match Felfernig et al. (2012): **`FastDiag` relaxes defeasible priors ($C_{\text{prior}}$) before stakeholder-confirmed commitments ($C_{\text{confirmed}}$)**.
- **Soft tensions ($C_{\text{soft}}$), acknowledgment state ($A_{\text{soft}}$), and retired assignments ($R_{\text{retired}}$):** Soft tensions never cause unsatisfiability and require explicit sign-off in $A_{\text{soft}}$. $R_{\text{retired}}$ tracks `(var, rejected_value)` pairs eliminated during conflict repair to enforce loop progress (Section 2.6).
- **Break predicates ($B$), multi-variable guarded questions ($Q$), cohort tree ($\mathcal{T}$), load-bearing variables ($V_{\text{LB}}$), decision tiers ($\tau$), and compiler ($\Phi$):** Each probe $q = \langle V_q, \text{text}, g_q, \text{options}, \text{citations} \rangle$ binds $V_q \subseteq V$; under $K_3$ Dynamic CSP firing, $g_q = \text{false}$ suppresses $q$, whereas $g_q \in \{\mathbf{T}, \mathbf{U}\}$ keeps $q$ eligible. $\Phi$ compiles the full cohort tree $\mathcal{T}^*$ and emits `trackFingerprint` (SHA-256).

### 2.3 Existential satisfiability oracle, `MUS` vs. `MCS`, and repair separation

Local $K_3$ evaluation alone is **incomplete** for conflict detection: mutually unsatisfiable rules sharing an `unknown` variable evaluate locally to $\mathbf{U}$ rather than $\mathbf{F}$ (for example, `est.externalB2B = true`, `hp.joinType = unknown`, and `hp.profileAuth = ad-ds-smb` leaves both rules at $\mathbf{U}$ even though **no valid completion exists**).

Conflict detection therefore runs a **classical existential CSP satisfiability oracle** over $D_{\text{std}}$:

$$\text{Sat}(B_{\text{bg}}, C_{\text{user}}) \iff \exists \beta \in \prod_{v \in V} D_{\text{std}}(v) \;\text{ extending }\; C_{\text{user}}^{\text{known}} \;\text{ such that }\; \forall c \in B_{\text{bg}},\; c(\beta) = \text{true}$$

- **`QuickXPlain(B_bg, C_user)` → Minimal Unsatisfiable Subset (`MUS`):** Pinpoints the exact smallest conflicting subset of `C_user` given immutable `B_bg`.
- **`FastDiag([C_prior, C_confirmed], B_bg)` → Minimal Correction Subset (`MCS` / diagnosis):** Returns the smallest preferred subset $\Delta \subseteq C_{\text{user}}$ to **retract** (preferring `C_prior` over `C_confirmed`) so `C_user \ Delta` is consistent with `B_bg`.
- **Retraction vs. concrete replacement:** Retracting an assertion $\Delta$ does **not** automatically select a replacement value. A separate step (`propose_replacement_repairs`) tests candidate values from $D_{\text{std}}$ via `Sat()` and presents only verified consistent replacements.
- **No-`unknown`-coercion invariant:** Coercing a conflicting variable to `unknown` or `undecided` is strictly **prohibited** as a repair.

### 2.4 GAC filter, variable ordering, and honest complexity bounds

- **GAC domain filter (polynomial under bounded arity & domain size):** For rules of bounded arity $a \le 4$ and finite domain size $d = \max_v |D_{\text{std}}(v)|$, iterative generalized arc-consistency (GAC) filtering runs in polynomial time per pass (explicit Cartesian table skipped if $\prod |D| > 256$). **Important boundary:** GAC is *necessary* but **not sufficient** for global satisfiability (globally inconsistent CSPs can remain arc-consistent), which is why `Sat()` still runs. Singleton deductions are reported strictly as *"entailed by GAC propagation over active `B_bg`"* and verified `788 / 788` against exact backtracking in offline unit tests (Section 6.1).
- **Information-gain vs. MRV tie-breaking:** Among eligible questions ($g_q \neq \text{false}$), the engine ranks by `(-active_constraint_degree, dom_key, q_id)`:
  - **Information-gain mode** (`dom_key = -len(domain)`) favors *larger* remaining domains after maximizing degree to eliminate more candidate states per question (median **`21.0`** questions at `0%` `unknown`, Section 6.1).
  - **MRV fail-first mode** (`dom_key = +len(domain)`, Haralick & Elliott, 1980) favors *smaller* remaining domains for search-tree pruning (median **`21.5`** questions at `0%` `unknown`).
- **Separate complexity bounds (no over-broad claim):**
  - *User interaction questions:* $O(k \cdot |Q|)$ across $k$ cohorts (assuming each question is asked at most once per cohort before explicit repair re-entry).
  - *GAC filtering:* polynomial in $|B_{\text{bg}}|$, $a$, and $d$ for bounded arity $a \le 4$.
  - *Exact `Sat()`, `QuickXPlain`, `FastDiag`:* **worst-case exponential in $|V|$** (NP-complete in general; tractable in practice on small AVD scopes, bounded by explicit runtime cutoffs).

### 2.5 Persona Bifurcation Operator ($\sigma$) & Joint Cross-Cohort Coupling

When break predicate $b \in B$ triggers for a proper subset $U_{\text{sub}} \subset U$ of cohort $s$:

$$\sigma(s, U_{\text{sub}}) \rightarrow \bigl(s_{\text{base}} \text{ on } U \setminus U_{\text{sub}},\; s_{\text{exc}} \text{ on } U_{\text{sub}}\bigr)$$

1. **Small-cohort rule ($1 \le |U_{\text{sub}}| < 10$):** Hard `infeasible`/`ineligible` breaks isolate $U_{\text{sub}}$ into a Personal exception pool (or log mandatory pre-migration remediation). Only non-hard stylistic differences under `10` users fold into a neighbor (`gap:use-cases`).
2. **Joint estate-level CSP verification (cross-cohort coupling):** Re-solving child cohorts independently against shared `V_est`/`V_sub` is **insufficient** when cohorts share bounded resources (for example, two cohorts of `250` hosts each pass `<= 400 hosts/stamp` individually yet **fail jointly** at `500 > 400`). After every split, $\mathcal{M}$ runs a **joint estate-level constraint pass** over the sum/union of all leaf cohorts sharing any `est-*`/`sub-*` resource (subscription dedication, shared stamp host/user caps, shared storage limits, and `C11` `isolationEdges`).
3. **Fixed-floor cost guard:** Before committing a **pooled-to-pooled** split, $\mathcal{M}$ prices incremental compute (`min 2 hosts/pool`) and storage (`100 GiB` v1 / `32 GiB` v2 min floor) separately and logs any non-mandatory split penalty in $A_{\text{soft}}$.
4. **Disclosure-risk reduction (not a formal privacy guarantee):** Exact subtraction ($U \setminus U_{\text{sub}}$) occurs strictly in local private state. Exported contracts emit banded counts only (`sampleHostsBand`, `sampleSessionsBand`) as **disclosure-risk reduction**—not a formal mathematical privacy guarantee—subject to small-cell suppression and differencing awareness (`ADR 0059`).

### 2.6 Interactive loop and bounded termination invariant

```mermaid
flowchart TD
    A["Start: Triage & Scope Seeding (V_est, V_sub, V_hp)"] --> B["Seed Defeasible Persona Priors (P)"]
    B --> C["GAC Filter + Existential Sat(B_bg, C_user) + Joint Estate Pass"]
    C --> D{"Existential or Joint Sat() = false?"}
    D -- Yes --> E["QuickXPlain (MUS) + Priority FastDiag (MCS: Priors First)"]
    E --> F["Adversarial Gate: Retire & Replace (No unknown!) or Split (sigma)"]
    F --> C
    D -- No --> G{"Active Break Probe Triggered? (B)"}
    G -- "Proper subset (U_sub)" --> H["Fixed-Floor Guard -> Invoke sigma -> Joint Estate Re-Solve"]
    H --> C
    G -- "Whole cohort" --> I["Reclassify Pool / Persona Scope"]
    I --> C
    G -- "Unknown" --> J["Log Unknown Break Predicate as Discovery Blocker"]
    J --> K{"Eligible Questions Left? (g_q != false)"}
    G -- No --> K
    K -- Yes --> L["Ask Next Behavioral Probe (Active Degree + Info-Gain)"]
    L --> C
    K -- No --> M{"Soft Tensions Unacknowledged? (C_soft \\ A_soft)"}
    M -- Yes --> N["Require Explicit Sign-Off or Waiver (A_soft)"]
    N --> O["Compile Cohort Tree Bundle (Phi) + trackFingerprint"]
    M -- No --> O
```

**Bounded loop termination (replacing depth-only claim):** Branch depth after $\sigma$ splits is bounded by $\min(|B|, |U| - 1)$, **not** total nodes or interactive repair iterations. Total run termination requires enforcing three explicit transition invariants:
1. **No-cycling on repairs:** Retracted `(var, value)` pairs enter $R_{\text{retired}}$ and cannot be re-proposed unless the user explicitly resets the session.
2. **Hard node & iteration budget:** Enforce configurable caps (`maxLeafCohorts`, `maxRepairIterations`).
3. **Explicit `incomplete` exit:** If a stakeholder exhausts budget or cancels repair, the engine exits with status **`incomplete`** (never silently `aligned`).

A cohort tree $\mathcal{T}^*$ exits **`aligned` (relative to encoded rules)** iff: (1) per-leaf **and** joint estate `Sat()` hold, (2) every applicable $b \in B$ is evaluated, (3) every eligible $q \in Q$ is answered, GAC-deduced, or marked `unknown`/`undecided`, (4) every active $C_{\text{soft}}$ tension is recorded in $A_{\text{soft}}$, and (5) no load-bearing variable **or** break predicate evaluates to $\mathbf{U}$ (otherwise exit is **`aligned-with-blockers`**, enumerating every blocker verbatim).

---

## 3. AVD Domain Constraint Matrix and Adversarial Probes

### 3.1 Ten coupled domains mapped to `ADR 0061` scopes

| Scope | Domains |
|---|---|
| **`est-*`** (Tenant / Identity) | (1) Cloud & Compliance Boundary; (2) Licensing & Entitlements (`T4` Axis 1); (3) User Identity & External B2B |
| **`sub-*`** (Landing Zone / Network) | (4) Networking & Remote Transport; (5) Security, Data Controls & Isolation Edges; (6) Posture (`T4` Axis 2) & IaC Target |
| **`hp-*`** (Host Pool / Workload) | (7) Persona & Workload Overlays; (8) Host Pool, OS & Session Lifecycle; (9) Profile & App Delivery; (10) Compute, GPU & BCDR |

### 3.2 Grounded constraint summary (checked `2026-12-22`)

> **Schema note:** Each row below summarizes *multiple atomic predicates* for readability. Formal `T6` pre-registration inside `avd-assess/constraints.yaml` decomposes these into 1-claim-per-row predicates (e.g., separate atomic variables for AVD access entitlement, OS licensing, M365 Apps rights, external billing subscription separation, and GSA client support), each carrying an exact URL fragment, snapshot date, and cloud/OS/SKU scope.

| Domain | Behavioral Probe (Non-Jargon) | Key Invariants (`B_bg`) / Patterns | Deterministic Action / Repair | Pinned Anchor / Source |
|---|---|---|---|---|
| **Identity & Kerberos (`est-*` / `hp-*`)** | *"Do user accounts exist only in the cloud or sync from on-prem AD? Does any app require on-prem AD computer objects (NTLM/LDAP/legacy GPOs)?"* | Legacy AD/NTLM/LDAP apps block `entra-joined`. Cloud-only Entra Kerberos (`AADKERB`) for Azure Files is Preview and Azure Public-only (unsupported in US Gov / China 21Vianet; requires Win11 24H2/25H2 March 2026 KBs or 26H1+/Server 2025, `kdc_enable_cloud_group_sids`, `<= 1,010` group SIDs, `CloudKerberosTicketRetrievalEnabled` via Settings Catalog on multi-session, `LoadCredKeyFromProfile = 1`, CA MFA exclusion on storage Entra app). April 2026 Windows Server update shifts default Kerberos encryption RC4→AES-SHA1. | Locks `aadkerb` only when cloud + OS prerequisites pass; marks `usgov + cloud-only + aadkerb` as `ineligible`; blocks `entra-joined` on legacy AD computer-object dependencies. | `ref:files-entra-kerberos#cloud-only-and-hybrid`, `ref:files-entra-kerberos#clients-entra-joined`, Learn Entra Kerberos limitations |
| **Licensing (`est-*` / `sub-*`)** | *"Are users internal staff or external commercial customers? Do they need desktop Word/Excel/Outlook? Is Global Secure Access (GSA) enabled?"* | Modeled as **5 atomic predicates:** (a) M365 F1 ineligible for all Win10/11 Enterprise AVD pools (single + multi-session); (b) M365 F3 permits multi-session *without* M365 desktop apps; (c) external per-user access pricing excludes Windows Server session hosts; (d) external per-user access pricing requires a dedicated Azure subscription; (e) Windows GSA client (M365 E7, Entra Suite, or standalone Entra Internet/Private Access) unsupported on AVD multi-session. | Enforces separate subscription flag for external commercial cohorts; blocks F1 on Win10/11, F3 + desktop Office, and GSA client on any `pooled-multi` pool regardless of SKU bundle. | `ref:avd-licensing`, `ref:avd-internal-external#tenant-per-customer`, `ref:gsa-known-limitations#no-multi-session`, `ADR 0061` |
| **Data Protection (`sub-*` / `hp-*`)** | *"Must users connect from unmanaged BYOD devices? Full desktops or RemoteApps? Do policies forbid screenshots, require watermarks, or block clipboard/printing/USB?"* | **Three distinct controls:** (1) **Screen Capture Protection (SCP)** lacks DRM-level guarantees and carries client/OS caveats (mobile/web BYOD requires Intune MAM + CA; Web Edge for Business caveats). (2) **Watermarking** is desktop-only (unsupported for RemoteApp). (3) **Display Protection** (`enableWindowsCloudIODisplayProtection`, GA Nov 2026) requires physical managed Win11 + Windows App on Windows (unsupported on VMs, macOS, mobile, web). Regulated data + BYOD conflicts with unrestricted USB/clipboard redirection. | Independent rules for SCP, Watermarking, and Display Protection; gates BYOD repairs on client platform + Intune MAM/CA **plus** disabling USB/clipboard redirection (printer disabling offered as defense-in-depth hardening). | Learn SCP, Watermarking, Display Protection, Windows App compare |
| **Networking & Transport (`sub-*` / `hp-*`)** | *"Do VPNs, proxies, or firewalls inspect outbound traffic on clients or session hosts? Which clients connect, and is real-time voice/Teams required?"* | **TLS inspection** (TCP/443) is prohibited on AVD service, IMDS, and WireServer endpoints. **UDP blocking / Symmetric NAT** falls back: `STUN direct UDP → TURN relayed UDP (51.5.0.0/16 commercial; 20.140.236.0/22 US Gov, UDP 3478) → TCP reverse-connect`. TCP VPNs tunneling UDP risk TCP-over-TCP congestion. HTML5 web clients never support RDP Shortpath. Teams/WebRTC media redirection bypasses RDP transport. | Sets `agentRdpBypass = both-sides`; blocks `web-html5` for Shortpath-dependent voice targets; flags VPN tunneling separately from TLS inspection. | `ref:rdp-traffic-optimization#bypass-tunnels`, `ref:avd-proxy#proxy-forces-tcp`, Learn RDP Shortpath |
| **BCDR & Resiliency (`hp-*`)** | *"What is your regional-outage RTO/RPO target—and is this pool pooled multi-session or personal single-session?"* | **Recommended Microsoft Learn patterns (not exhaustive exclusives):** Pooled pools typically use **FSLogix Cloud Cache** (ZRS primary + secondary storage: `2×` storage accounts, cross-region flush egress, separate local cache disk—do **not** conflate local cache disk with OS disk; Ephemeral OS disks depend on VM local cache/temp space for the OS image itself) or ANF CRR (cannot combine cross-zone + cross-region replication; no transparent failover), with 24/7 ODCR compute where active-active capacity is reserved. Personal pools use **Azure Site Recovery (ASR)**. Premium Azure Files lacks GRS/GZRS. | Branches patterns on `poolType`; surfaces storage, local-cache-disk, egress, and ODCR meters explicitly without implying other backup/rebuild designs are impossible. | Learn Multiregion BCDR for AVD, Learn Ephemeral OS disks troubleshoot |
| **Cloud & Sovereignty (`est-*`)** | *"Commercial, US Government (GCC High / DoD IL5), Secret (IL6), or disconnected/air-gapped?"* | Disconnected / air-gapped AVD is unsupported (even AVD on Azure Local requires Azure brokering; absent from disconnected ops `azloc-2611`). US Gov Secret (IL6) cannot run the public browser portal (`unsupported-environment`). US Gov lacks cloud-only AADKERB, external-identity Azure Files SMB, and Session Host Update. | Blocks `air-gapped` outright; switches endpoint allowlists to US Gov FQDNs; disables unsupported US Gov features automatically. | `ADR 0061`, Learn Required FQDNs & endpoints (US Gov) |
| **GPU & Homogeneity (`hp-*`)** | *"Does any subset need local admin, per-machine licensing, dedicated GPU, or non-multisession apps?"* | Non-multisession apps and local-admin mandates violate shared-host trust boundaries. NVIDIA GPU VM sizes include a GRID license capped at **25 concurrent users** (no published universal density target for fractional GPUs). | Triggers break predicate $b \in B$ and $\sigma$-bifurcation + joint estate check (Section 2.5); flags GRID 25-user entitlement cap (`ADR 0061`). | `gap:use-case-library`, `gap:discovery`, `ADR 0061` |

### 3.3 Worked interrogation walkthrough (abbreviated 5-step trace)

Input: *"One AVD desktop for 215 regulated knowledge workers."* (Exact counts stay local; exported contracts emit banded counts.)

1. **Triage & Priors:** Selects `public`, `internal`, `e3`, `regulatedData = true`, `clientType = mobile-app`, `appMultiSessionCompat = unknown`. Seeds defeasible priors (`pooled-multi`, `entra-joined`, `aadkerb`).
2. **Jargon Trap Intercepted:** Probe asks whether apps require on-prem AD computer objects. Stakeholder replies *"we only sync AD users to Entra"* → records `identitySource = hybrid-synced`, `legacyAdAppDep = false`, retaining `entra-joined` + `aadkerb`.
3. **Break Probe & $\sigma$-Bifurcation:** `15` analysts require a legacy local-admin app; `200` do not. Engine invokes $\sigma$: `cohort-a` (`200` pooled multi-session) and `cohort-b` (`15` personal single-session). Runs **joint estate-level check** across shared `est-*`/`sub-*` scopes (`cohort-b` unlocks ASR BCDR pattern).
4. **Conflict Gate (`MUS` + priority `MCS` + replacement verification):** On `cohort-a`, stakeholder chooses `byod`, `usbRedirection = enabled`, `clipboardRedirection = enabled`, `scpEnabled = enabled`, `intuneMamByod = disabled`. `Sat()` returns `false`. `QuickXPlain` extracts two MUSes: `{regulatedData=true, endpointPosture=byod, usbRedirection=enabled, clipboardRedirection=enabled}` and `{scpEnabled=enabled, endpointPosture=byod, clientType=mobile-app, intuneMamByod=disabled}`. `FastDiag` retires the offending assertions (never `unknown`), and `propose_replacement_repairs` verifies concrete consistent replacements: **mandatory rule fixes** = disable USB & clipboard redirection + enable Intune MAM/CA compliance; **optional defense-in-depth hardening** = disable printer redirection + enable desktop-only Watermarking (since `delivery = desktop`). Re-running `Sat()` confirms `true`.
5. **Exit (`aligned-with-blockers` relative to encoded rules):** `0` unacknowledged `C_soft` tensions. Because `cohort-b` SQL backend latency region is `unknown`, it exits as **`aligned-with-blockers` (relative to encoded rules)** with 1 Discovery Blocker. Capacity figures carry `standing: prior`.

---

## 4. Dual-Mode Architecture: `avd-assess` and the Migration Factory

```mermaid
flowchart LR
    subgraph Core["Shared Deterministic Core (M)"]
        KB["avd-assess constraints.yaml + use-cases.yaml"]
        SOLVER["Zero-LLM Oracle: Existential Sat() + Joint Check + K3 + QuickXPlain/FastDiag + sigma"]
    end

    subgraph ModeA["Mode A: avd-assess Scoped Alignment (ADR 0061)"]
        C11["C11 Facts + isolationEdges + subscribedSkus"]
        C19["C19 Intake (v1 / proposed v2)"]
        C21["C21 Design Scopes (est-/sub-/hp-) + trackFingerprint"]
    end

    subgraph ModeB["Mode B: Migration Factory Intake & Waves"]
        C28["C28 Source Inventory (RDS / VDI / Legacy AVD)"]
        GATE["Gates 1-3: AD-to-Entra + Disposition + Profile Path"]
        G4["Gate 4: Invariants vs. Provisional Sizing Priors"]
        C29["C29 Wave Plan (wave-00 Pilot -> Bulk Waves)"]
        C30["C30 Post-Wave Parity & Per-Engagement Recalibration"]
    end

    KB --> SOLVER
    SOLVER --> C19
    C11 --> C21
    C19 --> C21
    SOLVER --> GATE
    C28 --> GATE
    GATE --> G4
    G4 --> C29
    C29 --> C30
    C30 -. "Recalibrate affectedStamps / affectedTargetPools only" .-> C29
```

### 4.1 Mode A — `avd-assess` scoped alignment (`ADR 0061`)

- Emits existing `C19` (`avd-intake/v1`, `additionalProperties: false`) fields today; new design fields (`useCases`, `licenseTier`, `infraPosture`, `thirdPartySubstitutes`, `waivers`) are explicitly gated on **proposed `C19 avd-intake/v2`**.
- Evaluates across `est-*` / `sub-*` / `hp-*` scopes using `C11` `isolationEdges`, flat `constraints.yaml` (`class × outcome`), 4-state N/A taxonomy, and emits `trackFingerprint` SHA-256 in `C21` (`avd-assessment/v3`).

### 4.2 Mode B — Migration Factory intake and wave compilation

Consumes **`C28` (`avd-source-inventory/v1`)** (`sourcePoolId`, `groupIds`, local profile sizes) plus empirical **`C25`** benchmarks where available:

1. **Gate 1 — AD-to-Entra Readiness (`gap:migration-readiness`):** `Ready (EntraOnly)` (note: OneDrive KFM cannot replace FSLogix on non-persistent pooled multi-session hosts); `Remediate First` (includes cross-SID `path-3-profile-transform`); `Blocked (Requires AD DS)`.
2. **Gate 2 — Brownfield Disposition:** `in-place-upgrade` vs. `side-by-side-migrate`.
3. **Gate 3 — Profile Transition Path:** `path-1-fresh-kfm` (`< 1 GiB` per `C28`, paired with fresh FSLogix on pooled hosts), `path-2-azcopy-sid-guard` (matching `onPremisesSecurityIdentifier`), `path-3-profile-transform` (UPD, roaming, 3P containers, cross-SID).
4. **Gate 4 — Blast-Radius Invariants vs. Provisional Sizing Priors (`gap:scale-and-sharding`, `standing: prior`):**
   - Topological defaults (`C_soft`): `<= 150` hosts or `<= 2,500` concurrent sessions/pool (`>= 2` hosts + `10%` headroom); `<= 5,000` users or `<= 400` hosts/stamp (enforced jointly across cohorts); `wave-00` pilot `1–5%` (target `3%`, `5–250` users); bulk waves `<= 250` (`1,000` enterprise); delta-sync `<= 70%` of maintenance window.
   - **Azure Files limits (parameterized v1 vs. v2 + logon-storm ceilings):** v1 (`Premium LRS`): `100 GiB` min, `100 TiB` max, `100,000` peak data IOPS. v2: `32 GiB` min, `256 TiB` max, `102,400` data IOPS, independent `3,000` IOPS / `100 MiB/s` floors (`< 200`-user Standard guidance for light loads). Logon-storm bottlenecks (v1 & v2): `35,000` metadata IOPS (`12,000` without SMB metadata caching), `10,000` root-directory handles (`2,000`/file-dir). Packing to `80%` uses an exact **`1.25×` quota buffer** ($1/0.80$).
   - **Decision-readiness gate:** Capacity numbers stay `standing: prior` until `wave-00` telemetry or `C25` benchmarks validate them before bulk `C29` wave release.
5. **Post-wave recalibration (`C30`):** Checks `afterRttP95Ms <= 150 ms` and `afterLogonP95Seconds <= 1.15 × beforeLogonP95Seconds`. Density drift `> 15%` recalibrates **only subsequent per-engagement stamps/pools** (`affectedStamps`, `affectedTargetPools` in `C29`).

---

## 5. Determinism Boundary and Subordinated Neuro-Symbolic Layering

Mechanistic interrogation cannot formalize unmodeled legacy app quirks ("unknown unknowns"), resolve stakeholder politics, invent bespoke economic compromises outside its rulebook, or ingest unstructured RFP decks. We **do not** assert an unmeasured percentage split for this frontier; quantifying it is an empirical goal of `H6.2`.

### 5.1 Comparison of design-intake paradigms

| Property | Static Questionnaire | Pure LLM Interview | Pure Mechanistic Solver ($\mathcal{M}$) | $\mathcal{M}$ + Optional Redacted LLM Shell |
|---|---|---|---|---|
| **Downstream solver determinism** | High | Low | **Exact (`100%` given confirmed $V$)** | **Exact (`100%` given confirmed $V$)** |
| **End-to-end extraction reproducibility** | High | Low | **Exact (`100%`)** | **Stochastic** (human-confirmed upstream) |
| **Hard-constraint soundness** | Partial | Fragile | **Sound relative to encoded $B_{\text{bg}}$** | **Sound relative to encoded $B_{\text{bg}}$** |
| **First-class `unknown` accounting** | Weak | Poor | **Explicit ($K_3$ blockers)** | **Explicit ($K_3$ blockers)** |
| **Air-gap / sovereign ready** | Yes | Local weights only | **Yes (zero-dep JS / Python stdlib / PS)** | Yes (LLM strictly optional) |
| **Unstructured narrative ingestion** | None | Strong | None | **Strong (redacted, untrusted parser)** |
| **Citation traceability** | Static links | Weak / fabricated | **Exact per-rule `ref:`/`obs:`/`gap:`** | **Exact (template-verified only)** |

### 5.2 Pre-LLM redaction and subordination invariants

1. **Pre-LLM risk-reduction & sovereign gate:** Raw prose passes local PII/ID/domain scrubbing **before** reaching any optional LLM endpoint (framed as *risk reduction*, not a leak-free guarantee, backed by retention/logging/endpoint controls). Sovereign/air-gapped estates block external endpoints outright.
2. **Sole-authority invariant:** LLM-extracted values are untrusted proposals requiring explicit human confirmation before entering $C_{\text{user}}$.
3. **Verified conflict explanations:** Human-readable summaries of `QuickXPlain`/`FastDiag` outputs use deterministic rule templates or pass automated rule-ID/citation checks.

---

## 6. Threshold Calibration and Validation Protocol (Revision 3 Offline Results)

Offline calibration (`$0.00` spend; simulator SHA-256 `e9b57357b03d46120442a1af58bdfdfbdca9af69fc7fd5830dd86dc2986816fa`) lives in full in [T6-calibration-sweep.md](T6-calibration-sweep.md) (`32` scoped variables, `21` hard rules, `32` guarded questions, `8/8` reachable base personas, acyclic guard graph):

1. **`H6.1` pruning & heuristic comparison (`24` archetypes × `3` `unknown` rates):**
   - `active-info-gain` (`-len(domain)`): median **`21.0`** (`0%` `unknown`: `-34.4%` vs. flat `32.0`, `-25.0%` vs. static `28.0`), **`23.5`** (`20%`: `-26.6%` / `-21.7%`), **`26.0`** (`40%`: `-18.8%` / `-13.3%`).
   - `active-mrv` (`+len(domain)`): median `21.5` (`0%`), `24.0` (`20%`), `26.0` (`40%`).
   - All **`788 / 788`** GAC singleton deductions matched exact existential backtracking.
   - Calibrated `standing: prior`: **`>= 25%` vs. flat (`0%` `unknown`)** and **`>= 15%` vs. static-guarded (`<= 20%` `unknown`)**.
2. **Implementation consistency unit tests (NOT external validity):** `20/20` adversarial contradictions caught (incl. `2` hidden `unknown`-mediated cases), `0/20` `unknown`-coerced repairs, priority `FastDiag([C_prior, C_confirmed])` relaxed `C_prior` first, concrete replacement value verified, and joint cross-cohort stamp test caught `250 + 250 = 500 > 400`.
3. **`H6.4` fixed-floor cost sweep (`centralus` retail rates, all `42` Sweep 4A cells + Sweep 4B):**
   - **Sweep 4A (strictly vs. *all-personal fallback*, NOT all-pooled):** `30.8%–42.6%` savings at `f = 0.50` and `75.6%–83.7%` at `f <= 0.10`.
   - **Sweep 4B (pooled-to-pooled off `200` users, exact attribution):** for `u_sub >= 5` (`>= 187.5 GiB > 100 GiB`), **`100%` of the `+$205.04/mo` (`u_sub <= 25`, `+9.9%`) and `+$102.52/mo` (`u_sub >= 40`, `+4.9%`) penalty is the minimum `2`-host compute floor (`Storage Δ = +$0.00`)**. The `100 GiB` Provisioned v1 floor only bites at `u_sub <= 2` (`+$4.52/mo` storage $\Delta$, `+$209.56/mo` total).

---

## 7. Proposed Hypotheses and Protocol Card (`ADR 0059` Aligned)

### 7.1 Hypotheses (`H6.1`–`H6.5`)

| ID | Hypothesis | Primary Measure | Falsifier | Target / Prior |
|---|---|---|---|---|
| **H6.1** | Dynamic active pruning lowers question count relative to **both** `flat-exhaustive` and `static-guarded` baselines on blinded scenarios **without** losing decision accuracy. | Median questions + per-archetype decision-accuracy parity & external blocker recall at `0%`, `20%`, `40%` `unknown` rates. | `< 20%` vs. flat (`0%`), `< 10%` vs. static (`<= 20%`), **OR** any decision-accuracy / blocker-recall loss vs. flat. | `>= 25%` vs. flat (`0%`); `>= 15%` vs. static (`<= 20%`) (`standing: prior`) |
| **H6.2** | Against an **external ground-truth oracle** (live Learn / blinded expert panel, never $C_{\text{hard}}$ itself), $\mathcal{M}$ emits fewer invalid architectures while transparently reporting false-negative trap misses vs. matched frontier LLMs. | **Separate** FP invalid-architecture rate, FN missed-real-world-trap rate, and exact citation precision (temp-`0` repeats treated as determinism checks, not independent `N`). | Solver FP rate `>=` LLM baseline **OR** solver FN trap-miss rate exceeds LLM baseline by `> 10 pp` without remediation. | `0` encoded-rule leaks; separate FP & FN reported (`standing: prior`) |
| **H6.3** | Behavioral probes reduce stakeholder enum misclassification vs. AVD-terminology prompts in a difficulty-matched counterbalanced crossover study. | Paired per-participant misclassification rate across $V$ (paired exact sign-flip permutation, `ADR 0059`, `N >= 8` pairs; AVD-familiarity pretest). | $p \ge 0.05$ **OR** median reduction `< 10 pp`. | `>= 20 pp` median error reduction (`standing: prior`) |
| **H6.4** | Pricing all fixed host/storage floors across realistic estate distributions, $\sigma$-bifurcation beats the **all-personal fallback** and discloses exact compute vs. storage penalties against feasible no-split comparators. | Monthly spend delta vs. all-personal fallback **and** feasible no-split alternative (incl. app-remediation/RemoteApp notes), separating `Compute Δ` and `Storage Δ`. | Net savings `< 20%` vs. all-personal (`f <= 0.30`) **OR** any pooled-to-pooled split omits fixed-floor penalty disclosure. | `>= 30%` vs. all-personal at `f <= 0.50` (`standing: prior`) |
| **H6.5** | A subordinated, redacted LLM pre-filler accelerates unstructured narrative intake with **non-inferior** human-confirmed semantic accuracy (non-inferiority margin $\delta = 5\text{ pp}$). | Paired completion time, human-confirmed semantic error rate (exact sign-flip CI upper bound `<= +5 pp`), and `unknown`-coercion count. | Any unconfirmed proposal enters $C_{\text{user}}$, coercion `> 0`, **OR** CI upper bound `> +5 pp` worse than pure UI solver. | `>= 25%` faster; $\delta \le 5\text{ pp}$ non-inferior (`standing: prior`) |

### 7.2 Protocol summary card

| ID | Unit of analysis | Factor and levels | Held constant | Primary outcome | Sample size / Stopping rule | Falsifier |
|---|---|---|---|---|---|---|
| **H6.1** | Blinded archetype × `unknown` rate | `flat-exhaustive` vs. `static-guarded` vs. `active-info-gain` vs. `active-mrv` | Identical rule base & `Q` | Questions, per-case accuracy, blocker recall | `N >= 24` blinded cases × `3` rates (`standing: prior`) | `< 20%` vs. flat, `< 10%` vs. static, or accuracy drop |
| **H6.2** | External-oracle adversarial case | $\mathcal{M}$ vs. pinned LLM(s) (exact model ID, temp `0`, matched RAG/schema & multi-turn cap; `k=5` determinism check) | Requirements & pinned Learn snapshot | Separate FP invalid, FN missed-trap, citation precision | `N >= 40` independently authored cases (`standing: prior`) | FP `>=` LLM or FN `> +10 pp` vs. LLM |
| **H6.3** | Paired participant-vignette session | AVD-jargon vs. behavioral probes (difficulty-matched counterbalanced pairs) | Vignette complexity & rubric | Misclassification rate across $V$ (`fractions.Fraction` exact sign-flip, `ADR 0059`) | Default `N >= 8` pairs (Holm `m <= 3`, 1 zero tie; power pre-lock) | $p \ge 0.05$ OR `< 10 pp` median gain |
| **H6.4** | Estate topology × `f` | All-personal fallback & feasible no-split vs. $\sigma$-bifurcated | `centralus` retail snapshot | Monthly spend $\Delta$ (`Compute Δ` + `Storage Δ`) | `6` sizes (`20–1,000`) × `7` `f` values (`42` cells) + 4B | `< 20%` vs. all-personal or missing penalty flag |
| **H6.5** | Narrative transcript × participant | Pure UI solver vs. UI solver + redacted LLM pre-filler | Solver core & confirmation gate | Time & confirmed semantic error rate ($\delta = 5\text{ pp}$ CI) | `N >= 8` paired / `N >= 20` transcripts (`standing: prior`) | Bypass, coercion `> 0`, or CI upper bound `> +5 pp` |

### 7.3 Threats to validity

- **Internal:** Hidden rule contradictions break soundness (mitigated by CI `Sat()` + external oracle in `H6.2`); `D4ads_v5` rate in Sweep 4A is a disclosed proportional proxy.
- **Construct:** Automation bias in `H6.5`; vignette difficulty variance in `H6.3`; synthetic scenarios under-representing enterprise ambiguity.
- **External:** Continuous cloud platform drift (Kerberos encryption defaults, preview-to-GA shifts, pricing). All claims hold strictly relative to snapshot-pinned verification dates.

---

## 8. Evidence, Repo Lane Ownership, and Governance

### 8.1 Proposed repository lane ownership

- **`avd-ops`:** Thesis manuscript, calibration records, ADRs (`0058`, `0059`, `0061`, `0062`).
- **`avd-assess`:** Atomic `constraints.yaml` (1-claim-per-row with snapshot-pinned URL fragments), `use-cases.yaml`, `C19` `avd-intake/v2`, pure-stdlib CI verifier (`Sat()`, persona reachability, cycle checks on `Q ∪ C_hard`, `C29` hash determinism).
- **`avd-current-state`:** Read-only `C11` collector (`isolationEdges`, `subscribedSkus`) and generic constraint evaluator.
- **`avd-benchmark`:** Empirical `C25` load/sizing trials gated by owner approval `-SandboxBatchApproval "go batch <id> $<total>"`.

### 8.2 Rule-base CI governance & disclosure-risk controls

1. **Citation & freshness ledger:** Every `ref:` entry carries a pinned upstream URL fragment, snapshot/retrieval date, cloud scope, and 30-day freshness check; `obs:`/`gap:` reference versioned `avd-assess` anchors. Uncalibrated `standing: prior` ceilings live strictly in `C_soft`, never `B_bg`.
2. **CI meta-verification:** Validates `Sat(B_bg, ∅) = true`, reachable base personas, acyclic `Q ∪ C_hard` guard graph, `C29` SHA-256 hash determinism, priority `FastDiag` ordering, joint cross-cohort capacity checks, and positive/negative fixtures per rule (`ADR 0061`).
3. **Disclosure-risk reduction:** Redacted closed enums and banded counts in shared contracts (acknowledging differencing/composition limits); raw narrative, identifiers, IDs, domains, IPs, and app names remain strictly in local private evidence.

---

## 9. References and Grounded Provenance

### Academic prior art (verified venues, pages, and DOIs)

- Backes, J., Bolignano, P., Cook, B., Dodge, C., Gacek, A., Luckow, K., Rungta, N., Tkachuk, O., & Varming, C. (2018). Semantic-based automated reasoning for AWS access policies using SMT. In *Proc. FMCAD 2018* (pp. 1–9). DOI: `10.23919/FMCAD.2018.8602994`.
- Batory, D. (2005). Feature models, grammars, and propositional formulas. In *SPLC 2005*, LNCS vol. 3714 (pp. 7–20). Springer. DOI: `10.1007/11554844_2`.
- Benavides, D., Segura, S., & Ruiz-Cortés, A. (2010). Automated analysis of feature models 20 years later: A literature review. *Information Systems*, 35(6), 615–636. DOI: `10.1016/j.is.2010.01.001`.
- Felfernig, A., Schubert, M., & Zehentner, C. (2012). An efficient diagnosis algorithm for inconsistent constraint sets. *AI EDAM*, 26(1), 53–62. DOI: `10.1017/S0890060411000011`.
- Felfernig, A., Hotz, L., Bagley, C., & Tiihonen, J. (Eds.). (2014). *Knowledge-Based Configuration: From Research to Business Cases*. Morgan Kaufmann. ISBN `978-0-12-415817-7`. DOI: `10.1016/B978-0-12-415817-7.00029-3`.
- Haralick, R. M., & Elliott, G. L. (1980). Increasing tree search efficiency for constraint satisfaction problems. *Artificial Intelligence*, 14(3), 263–313. DOI: `10.1016/0004-3702(80)90051-X`.
- Jayaraman, K., Bjørner, N., Padhye, J., Agrawal, A., Bhargava, A., Bissonnette, P.-A., Foster, S., Helwer, A., Karcher, M., & Kaufman, I. (2019). Validating datacenters at scale. In *Proc. ACM SIGCOMM 2019* (pp. 200–213). DOI: `10.1145/3341302.3342344`.
- Junker, U. (2004). QuickXPlain: Preferred explanations and relaxations for over-constrained problems. In *Proc. AAAI-04* (pp. 167–172).
- Kang, K. C., Cohen, S. G., Hess, J. A., Novak, W. E., & Peterson, A. S. (1990). *Feature-Oriented Domain Analysis (FODA) Feasibility Study* (CMU/SEI-90-TR-021). SEI, Carnegie Mellon University.
- Kleene, S. C. (1952). *Introduction to Metamathematics*. D. Van Nostrand.
- Mittal, S., & Falkenhainer, B. (1990). Dynamic constraint satisfaction problems. In *Proc. AAAI-90* (pp. 25–32).
- Mittal, S., & Frayman, F. (1989). Towards a generic model of configuration tasks. In *Proc. IJCAI-89* (pp. 1395–1401).
- Reiter, R. (1987). A theory of diagnosis from first principles. *Artificial Intelligence*, 32(1), 57–95. DOI: `10.1016/0004-3702(87)90062-2`.
- Sabin, D., & Weigel, R. (1998). Product configuration frameworks—a survey. *IEEE Intelligent Systems and their Applications*, 13(4), 42–49. DOI: `10.1109/5254.708432`.
- van Lamsweerde, A. (2001). Goal-oriented requirements engineering: A guided tour. In *Proc. RE 2001* (pp. 249–262). DOI: `10.1109/ISRE.2001.948567`.

### Official Microsoft Learn documentation (checked `2026-12-22`; formal `T6` spec requires snapshot-pinned claim ledger)

- Enable Microsoft Entra Kerberos for Azure Files: <https://learn.microsoft.com/azure/storage/files/storage-files-identity-auth-hybrid-identities-enable#prerequisites>
- Store FSLogix profile containers on Azure Files (Entra ID): <https://learn.microsoft.com/fslogix/how-to-configure-profile-container-entra-id-hybrid>
- Introduction to Microsoft Entra Kerberos (limitations): <https://learn.microsoft.com/entra/identity/authentication/kerberos#limitations-and-other-considerations>
- Licensing AVD (internal & external commercial): <https://learn.microsoft.com/azure/virtual-desktop/licensing#internal-and-external-commercial-purposes>
- Screen capture protection: <https://learn.microsoft.com/azure/virtual-desktop/screen-capture-protection>
- Watermarking in AVD: <https://learn.microsoft.com/azure/virtual-desktop/watermarking>
- Display Protection limitations: <https://learn.microsoft.com/windows-365/enterprise/display-protection#limitations-and-considerations>
- Compare Windows App features across platforms: <https://learn.microsoft.com/windows-app/compare-platforms-features#security>
- RDP Shortpath for AVD: <https://learn.microsoft.com/azure/virtual-desktop/rdp-shortpath#how-ds-shortpath-works>
- Troubleshoot Ephemeral OS disks in AVD: <https://learn.microsoft.com/troubleshoot/azure/virtual-desktop/troubleshoot-ephemeral-os-disks#troubleshooting-guidance>
- Required FQDNs and endpoints for AVD (US Gov): <https://learn.microsoft.com/azure/virtual-desktop/required-fqdn-endpoint#session-host-virtual-machines>
- Scalability and performance targets for Azure Files: <https://learn.microsoft.com/azure/storage/files/storage-files-scale-targets#classic-file-share-scale-targets-microsoftstorage>
- Azure Files guidance for virtual desktop workloads: <https://learn.microsoft.com/azure/storage/files/virtual-desktop-workloads#azure-files-sizing-guidance-for-azure-virtual-desktop>
- Multiregion BCDR for AVD: <https://learn.microsoft.com/azure/architecture/example-scenario/azure-virtual-desktop/azure-virtual-desktop-multi-region-bcdr#active-active-vs-active-passive>
- Global Secure Access known limitations: see `avd-assess` pinned `ref:gsa-known-limitations#no-multi-session`.

### `avd-ops` and `avd-assess` anchors

- `avd-ops`: `ADR 0058`, `ADR 0059`, `ADR 0061`, `ADR 0062`, `docs/thesis/template.md`, `docs/thesis/T4-dual-track-avd-design.md`, `docs/thesis/T4-calibration-sweep.md`.
- `avd-assess`: `gap:intake` (`C19`), `gap:discovery`, `gap:use-case-library`, `gap:decision-readiness`, `gap:migration-readiness`, `gap:scale-and-sharding` (`C28`/`C29`/`C30`).
