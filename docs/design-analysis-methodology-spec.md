# Scoped AVD Design & Process Analysis Methodology Specification

- **Status:** Draft specification (governing ADR: [0061](knowledge/decisions/0061-scoped-design-analysis-methodology-and-constraint-engine.md); amends [ADR 0058](knowledge/decisions/0058-dual-track-avd-design-and-research-framework.md))
- **Date:** 2026-12-22
- **Applies to:** `avd-assess` (schemas, constraint table, fixtures, static trade-off docs) and `avd-current-state` (read-only collectors, generic evaluator, C21 output, portal UI)

> Personal project, not for production, as is, not affiliated with the author's employer,
> Liquidware, ServiceNow or Microsoft. All rules, limits, and Microsoft Learn references below are
> design inputs to be implemented and tested strictly via versioned pull requests.

## 1. Purpose, hard invariants, and explicit cuts

[ADR 0058](knowledge/decisions/0058-dual-track-avd-design-and-research-framework.md) (`T4`) introduced a two-axis estate-level matrix (`licenseTier` x `infraPosture`). A cross-family adversarial design review on 2026-12-22 identified four structural defects before surfacing `designTrack` in `avd-current-state`'s portal UI:

1. **Wrong scope:** One estate-level `designTrack` cannot honestly classify heterogeneous tenants that mix general pooled knowledge-worker pools, GPU CAD pools, and cleanroom/regulated pools.
2. **Unobserved-control score inflation:** Omitting unobserved E5 controls from the `EAR_E5` denominator lets reduced collection (for example, revoking Graph consent) raise the score.
3. **Cost declarations waiving security controls:** Using `not-applicable-track` on `asm-files-private-endpoint` and `asm-defender-servers` under `near-zero` waives security controls based on a self-declared cost label rather than a verified compensating control.
4. **Hard-`gap` opinion conflated with product fact:** Encoding `Q3` (`floor` + `enterprise`) as a hard `gap` turns a cost-risk preference into an architectural impossibility and turns regulatory profile flags into escape hatches.

This specification replaces the coarse estate-level track model with a **three-scope, constraint-first design and process analysis methodology** covering advanced networking, regulated/airgapped/cleanroom boundaries, GPU workloads, multi-session density/cost vs. availability, and licensing/identity control planes.

### 1.1 Hard invariants

- **Zero LLM in the scoring or evaluation path.** Every constraint, trap, exemption, coverage ratio, and outcome must be pure deterministic logic backed by pinned `ref:`, `obs:`, or `gap:` records.
- **Zero PII, zero tenant names, and zero free text in contracts.** `C11`, `C19`, `C20`, and `C21` carry only keyed pseudonyms, closed enums, counts/bands, public Azure values, and local salted hashes. Narrative rationale lives strictly in local private operator notes.
- **Read-only assessment.** `avd-current-state` observes, evaluates, and emits gap-to-target diffs. Target architecture synthesis and deployment live in `avd-landing-zone` / `Azure/FederalAVD`.
- **Evidence asymmetry.** Declarations that *increase* obligations are free. Declarations that *decrease* obligations require corroborating observation (`satisfied-by-alternate`) or a structured, time-bounded waiver.

### 1.2 Explicit cuts and deferrals

To avoid combinatorial sprawl and unverifiable scoring, this methodology explicitly **cuts or defers**:

- **No numeric Pareto or composite multi-objective score** in the evaluation engine. Trade-off comparisons between cost, security, availability, UX, and operational complexity live in static `avd-assess` method documentation, never as arbitrary weighted vectors.
- **No goal lattice, precedence DAG, or hand-maintained pairwise conflict matrix.** Conflicts are expressed in one flat rule table (Section 4), from which human-readable docs matrices are generated.
- **No N-axis quadrant proliferation and no single tenant-wide quadrant** on mixed estates. `Q1`-`Q4` remain derived scope labels/presets only, never rule keys.
- **No Secret / Top Secret enclave scoring in the public browser portal.** Although AVD is GA in Azure Government Secret (DoD IL6), the public portal cannot run inside air-gapped enclaves and enclave exports carry cross-domain transfer restrictions. Return `unsupported-environment`.
- **No disconnected Azure Local AVD scoring** (verified infeasible against current Learn docs; Section 4.3).
- **No hardcoded GPU performance-density cutoffs** (users per GPU/vGPU) prior to empirical `avd-benchmark` `C25` evidence. Only the published NVIDIA GRID 25-concurrent-user entitlement limit is a hard rule.
- **No headline `FOR` or `EAR_E5` score surfacing in portal UI** until calibrated, coverage-bounded, and backed by `designScopes[]` + real-estate empirical samples.

## 2. Three observable scopes and cross-scope edges

`C11` (`avd-current-state-facts/v1`) defines pseudonymous identities `est-*`, `sub-*`, `hp-*`, and `st-*`. Non-observable abstract scopes (such as free-named "apps" or "data boundaries") lack stable `C11` keys and cannot be targeted deterministically by `C19` intake. Therefore, the methodology standardizes on **three observable scopes** plus **explicit cross-scope edges**:

| Scope | Pseudonym | Owns | Derived from `C11` | Key metric / label |
|---|---|---|---|---|
| **Tenant / Identity** | `est-*` | Licensing entitlements, identity lane, tenant-wide Entra/M365/Purview controls | `subscribedSkus` + group assignments, Entra CA, tenant settings | Population-scoped `EAR_E5` (with coverage + `n/N`) |
| **Landing Zone / Subscription** | `sub-*` | Infrastructure posture, networking topology, isolation boundary, shared fixed services | Private Link, firewall/NVA routes, peering, Defender plans, LA caps, bastion | Per-landing-zone `FOR` + idle absolute-dollar floors |
| **Host Pool** | `hp-*` | Compute/GPU family, host placement (`azure` vs. `azure-local`), availability class, configured scaling limits | VM SKU family (`mixed` flagged explicitly), OS disk, session limits, scaling plan, redirection | Workload rules, GPU license cap, pool readiness |

### 2.1 Cross-scope edge facts (`isolation-boundary-integrity`)

A host pool cannot declare itself a `cleanroom` or regulated boundary in isolation. `C11` must add redacted **cross-scope edge facts** (`isolationEdges`) recording whether a scoped pool/subscription shares any of the following with a lower-isolation scope:

- VNet peering or shared hub firewall / Virtual WAN
- FSLogix storage account (`st-*`)
- Azure Compute Gallery / image store
- Log Analytics workspace
- Private DNS zone
- Entra Conditional Access exclusion group
- Subscription (`sub-*`) containment

Sharing any of those surfaces triggers an `isolation-boundary-integrity` failure (`infeasible` / `blocked` when `isolationClass: cleanroom` is declared).

### 2.2 Rollups and privacy protections

- **No averaging and no worst-of tenant verdict.** Report results **per scope** along with a scope distribution (`counts` by outcome and derived preset). When a tenant spans multiple profiles, the tenant summary displays `mixed` plus the scope distribution; neither an average (hides cleanroom/GPU anomalies) nor a worst-of verdict (lets a single tiny pool dominate the whole estate) is emitted as a single track.
- **`FOR` stays per landing zone (`sub-*`).** Shared fixed meters (firewall, Private Link, bastion, Log Analytics base) physically live at the subscription/landing-zone boundary. Never allocate hub costs to host pools heuristically. Pair `FOR` with absolute idle dollar floors (`<= $1/mo` SIEM, `<= $2/mo` paging, `<= $10/mo` JIT recovery) and component-level standing-meter checks so wasting variable compute cannot game the ratio by inflating the denominator.
- **Small-scope re-identification binning.** Scopes with very small user/host counts (for example, a 3-user cleanroom pool) must emit banded counts (`sampleBand`: `1-2`, `3-9`, `10-25`, `26-100`, `100+`) rather than exact counts in shared reports.
- **Configured limits != measured density.** Scaling plan settings and `maxSessionLimit` describe configured caps, not realized user density or UX performance. Keep configured limits separate from measured `C12`/`C25` telemetry.

## 3. Derive observable state; declare only unobservable intent

Declaring facts the collector can already observe is the primary vector for accidental drift and deliberate track shopping. The `C19` `avd-intake/v2` evolution strictly separates **derived state** from **declared intent**:

| Attribute | Source | Scope | Notes |
|---|---|---|---|
| License SKUs / eligible entitlements | **Derived (`C11`)** | `est-*` | Read from `subscribedSkus` + assigned groups; `C19` override only when Graph read is unconsented (forces `unresolved` coverage penalty). |
| Networking posture (hub/FW, Private Link, peering, egress) | **Derived (`C11`)** | `sub-*` | Replaces a separate hand-declared "advanced networking track". |
| Compute / GPU family & host placement | **Derived (`C11`)** | `hp-*` | Derived per session host, aggregated to pool (`mixed` is an explicit finding). |
| Configured scaling & `maxSessionLimit` | **Derived (`C11`)** | `hp-*` | Configured cap only; measured density comes from `C12`/`C25`. |
| `isolationClass` | **Declared (`C19`)** | `sub-*` / `hp-*` | Closed enum: `standard \| regulated-itar-cui \| sovereign-usgov \| cleanroom \| sovereign-enclave`. Acts as a **catalog selector / environment gate**. |
| `availabilityClass` | **Declared (`C19`)** | `hp-*` / `sub-*` | Closed enum RPO/RTO band: `best-effort \| standard-business \| mission-critical-sub-hour \| multi-region-active`. |
| `legacyAuthRequired` | **Declared (`C19`)** | `hp-*` | Closed enum: `none \| entra-kerberos-only \| ad-ds-ntlm-ldap \| unknown`. Unobservable by read-only collector. |
| `thirdPartySubstitutes` | **Declared (`C19`)** | `est-*` / `sub-*` | Per-control mapping (never whole control family by name); corroborated by observable destinations where available (for example, Event Hub / diagnostic export for SIEM). |
| `infraPosture` (target) | **Declared (`C19`)** | `sub-*` | Closed enum: `near-zero \| enterprise \| undecided`. Retained as cost-posture target; no longer waives security controls. |

## 4. Flat data-driven constraint rule table (`avd-assess`)

All feasibility, eligibility, and trade-off conflict rules live in **one flat, versioned table** in `avd-assess` (evolving `tracks.yaml` into `constraints.yaml`). There is no lattice, no precedence DAG, and no hand-maintained pairwise matrix (a Markdown matrix for docs is generated directly from the flat table). Rules support predicates of **arity 1 to 3** to capture three-way conflicts (for example, `cleanroom + GPU + legacy AD/NTLM`).

### 4.1 Two orthogonal axes: `class` and `outcome`

| Axis | Values | Meaning |
|---|---|---|
| **Rule `class`** (why the rule exists) | `infeasible` | Published product or architectural fact. `waivable: false`. |
| | `ineligible` | Published licensing or entitlement fact. `waivable: false`. |
| | `tension` | Quantitative cost, availability, UX, or posture trade-off. `waivable: true`. |
| **Evaluator `outcome`** (what the run concludes) | `blocked` | Matched `infeasible`/`ineligible` constraint; scope cannot be scored as coherent. |
| | `conditional` | Matched `tension` or prerequisite requiring mitigation or structured waiver. |
| | `unresolved` | Required `C11`/`C19` fact is missing/unknown. Never pass, never fail, never silently omitted. |
| | `allowed` | Required facts are present and constraint passes. |

### 4.2 Rule row contract

Every row in `avd-assess` `constraints.yaml` must carry:

- `id`: stable kebab-case identifier
- `scope`: `est` | `sub` | `hp` | `cross-scope`
- `when`: deterministic predicate over closed enums / numeric fields (arity `<= 3`)
- `class`: `infeasible` | `ineligible` | `tension`
- `defaultOutcome`: `blocked` | `conditional`
- `resolutions[]`: closed-enum options (`raise-license-tier`, `lower-availability-goal`, `switch-identity-lane`, `enable-alternate-control`, `isolate-shared-dependency`, `migrate-off-multisession`, `remove-desktop-apps`, `attest-waiver`, `unsupported-environment`)
- `waivable`: boolean (`false` for `infeasible`/`ineligible`)
- `claims[]`: pinned `ref:` required for every `infeasible`/`ineligible` row; rules backed only by `standing: prior` ship **advisory-only** (`tension`)
- `positiveFixture` and `negativeFixture`: one failing fixture and one legitimate non-failing fixture

### 4.3 Live-verified seed rule table (Microsoft Learn checked 2026-12-22)

| ID | Scope | `when` (summary) | Class | Waivable | Verified grounding (2026-12-22) |
|---|---|---|---|---|---|
| `avd-azure-local-disconnected` | `hp` | `hostPlacement == azure-local` AND `connectivity == disconnected` | `infeasible` | No | AVD for Azure Local requires Azure-hosted AVD brokering and is absent from Azure Local disconnected operations supported services (`azure-local-overview`, `disconnected-operations-overview?view=azloc-2611`). Note: Azure Local for Azure Government is preview only with no portal provisioning. |
| `sovereign-enclave-portal-gate` | `sub` | `isolationClass == sovereign-enclave` (Secret / Top Secret) | `infeasible` | No | AVD is GA in Azure Government Secret (DoD IL6, air-gapped cloud) per `documentation-government-product-roadmap`, but the public portal cannot execute inside air-gapped enclaves. Return `unsupported-environment`. |
| `e7-gsa-multisession` | `hp` | `hostType == pooled` AND `hostAgent == sse-ztna-client` (GSA) | `infeasible` | No | Windows Global Secure Access client does not support AVD multi-session (`ref:gsa-known-limitations#no-multi-session`). |
| `entra-only-legacy-ad-auth` | `hp` | `identityLane == entra-only` AND `legacyAuthRequired == ad-ds-ntlm-ldap` | `infeasible` | No | Cloud-only Entra-joined hosts support Entra Kerberos for Azure Files / AVD SSO (`authentication`, `entra/identity/authentication/kerberos`), but external identities cannot use Kerberos/NTLM to on-prem resources and legacy AD DS / NTLM / LDAP apps require `hybrid-ad` or `entra-ds`. |
| `cleanroom-cloud-ai-service` | `sub` | `isolationClass == cleanroom` AND `cloudOnlyServiceEnabled == true` (Copilot / cloud Purview / Sentinel Data Lake) | `infeasible` | No | Disconnected/zero-exfil cleanroom boundaries cannot route data to public cloud AI/governance control planes; catalog selector excludes cloud-only `EAR_E5` controls. |
| `cleanroom-shared-edge` | `cross-scope` | `isolationClass == cleanroom` AND shares peering, `st-*`, gallery, LA workspace, DNS, CA exclusion, or `sub-*` with `standard` | `infeasible` | No | Violates isolation-boundary integrity; requires dedicated boundary resources (`isolate-shared-dependency`). |
| `gpu-grid-25-user-cap` | `hp` | `gpuVendor == nvidia` AND `poolType == pooled` AND `maxSessionLimit > 25` | `ineligible` | No | *"VM sizes with an NVIDIA GPU come with a GRID license that supports 25 concurrent users."* (`graphics-enable-gpu-acceleration`). Note: fractional GPUs (`NVadsA10 v5-series`) have no published users-per-GPU performance limit, so performance density stays empirical (`tension`/advisory). |
| `f1-ineligible` | `est` | `licenseSku == m365-f1` AND no `rds-cal-sa` / `windows-enterprise-or-vda` / `per-user-access` | `ineligible` | No | M365 F1 is ineligible for Windows 10/11 Enterprise multi-session (`ref:avd-licensing#eligible-windows-client-skus`). |
| `f3-desktop-apps` | `hp` | `licenseSku == m365-f3` AND desktop M365 apps deployed (`sharedComputerActivation` / `outlookCachedMode`) | `ineligible` | No | M365 F3 excludes M365 desktop client apps (`ref:m365-frontline-plans#f3-no-desktop-apps`). |
| `e5-sentinel-grant-misuse` | `sub` | `licenseTier in [e5, e7]` AND (`sentinelDataLakeAttached` OR M365/Entra logs routed to LA without Sentinel enabled) | `tension` | Yes | Eligible M365 E5 data grant applies only when Sentinel is enabled (`ref:sentinel-billing#sentinel-separate-azure-meters`); non-granted LA ingestion and Data Lake incur separate meters. |
| `q3-cost-risk-inversion` | `sub` | `licenseTier == floor` AND `infraPosture == enterprise` | `tension` | Yes | Demoted from hard `gap` to attestable `tension`: paying standing enterprise Azure meters with floor licensing may be contractually justified, while `regulated-itar-cui` activates the regulatory check catalog rather than providing a free escape hatch. |
| `near-zero-subhour-rto` | `sub` | `infraPosture == near-zero` AND `availabilityClass in [mission-critical-sub-hour, multi-region-active]` | `tension` | Yes | Requirement-to-standing-cost-floor mismatch derived from the offline pricing sweep (`T4-calibration-sweep.md`). Advisory until budget envelope and settled `C17` ledger data exist. |

### 4.4 Rule-table CI linter (`avd-assess`)

Before any rule ships, `avd-assess` CI must lint `constraints.yaml` for:

- Unreachable or shadowed predicates
- Directly contradictory active rules on the same scope
- Any `infeasible` or `ineligible` row missing a pinned `ref:` claim
- Any row missing `positiveFixture` or `negativeFixture`
- Unknown enum values (evaluators fail toward `unresolved` / lower coverage, never `allowed`)

## 5. Anti-gaming semantics: 4-state N/A, coverage floors, waivers, and track fingerprint

### 5.1 Four-state N/A taxonomy (replaces single `not-applicable-track`)

| Status | Source | Shrinks denominator? | Reporting bucket |
|---|---|---|---|
| `not-applicable-structural` | Derived from `C11` observation (for example, no multi-session pools, no GPU hosts) | **Yes** | Structural N/A |
| `not-applicable-declared` | Declared in `C19` without observable proof (for example, unverified airgap intent) | **No** | Separate `attested` bucket |
| `satisfied-by-alternate` | Verified compensating control check (for example, Service Endpoints + default-deny NSG + Resource Instance Rules for `asm-files-private-endpoint`; Foundational CSPM + verified EDR for `asm-defender-servers`) | Replaced by alternate check result | Verified alternate |
| `waived` | Structured `C19` waiver (Section 5.3) | **No** | Separate `waived` bucket (auto-reverts on expiry) |

### 5.2 Coverage-bounded metrics (closing unobserved-control inflation)

- **Unobserved = `unresolved` / `unknown`.** Missing Graph permissions, skipped collectors, or partial `C11` payloads lower **coverage** and NEVER shrink the denominator to boost scores.
- **Headline output:** `verified / applicableCatalog`, always displayed alongside `coverage`, `attestedShare`, and `waivedShare`.
- **Provisional gate:** Any metric (`EAR_E5`, pillar score) below its coverage floor (for example, `< 70%`, `standing: prior`) is flagged **`provisional`**.
- **`EAR_E5` population weighting:** Weight active controls by assigned user-group coverage (a Conditional Access policy assigned to 1 test user or in `reportOnly` mode does NOT count as active). Always display `n/N`; if substitutions reduce `N` below a minimum denominator (for example, `N < 4`), report `insufficient` instead of a misleading percentage.

### 5.3 Zero-free-text `C19` waiver schema

Every waiver in `C19` uses closed enums plus a local salted hash (no free text leaves the operator's machine):

```json
{
  "checkId": "asm-files-private-endpoint",
  "scopeId": "sub-1a2b3c4d",
  "reasonCode": "regulatory-boundary | third-party-equivalent | product-unsupported | accepted-risk | transitional",
  "compensatingControlClass": "service-endpoints-default-deny",
  "approverRole": "security-architect | cloud-platform-lead | compliance-officer | risk-owner",
  "expiryDays": 90,
  "approvedOn": "2026-12-22",
  "evidenceHash": "sha256:<64-hex-salted-local-note>"
}
```

Expired waivers automatically revert the check to its underlying unwaived outcome.

### 5.4 Track fingerprint (drift anti-gaming)

Every `C21` report emits `trackFingerprint`: the SHA-256 hash of `(sorted resolvedScopeVectors + sorted activeWaivers)`. Whenever `trackFingerprint` changes between runs, `avd-current-state` emits an explicit **track-shift drift event** so historical trend lines never reward silently switching tracks or adding waivers to make a score rise.

## 6. Eight-stage deterministic design and assessment process

The legacy 5-stage flow (`Collection -> Discovery -> Analysis -> Review -> Recommendations`) placed intent before discovery (circular under `hp-`/`sub-` pseudonyms) and lacked a feasibility gate before scoring. The vetted process runs in eight stages:

0. **Environment and scope gate:** Validate cloud (`commercial`, `usgov`) and `isolationClass`. Return `unsupported-environment` for `sovereign-enclave` (Secret / Top Secret) or disconnected enclaves that cannot run the public portal.
1. **Collection (`C11`):** Strictly read-only telemetry capture across Azure, Entra, Intune, M365, and Power Platform (including `subscribedSkus` and cross-scope edge facts).
2. **Discovery:** Build the 3-scope graph (`est-*`, `sub-*`, `hp-*`), derive observable attributes, and surface cross-scope isolation edges.
3. **Intent declaration (`C19`):** Bind unobservable intents (`isolationClass`, `availabilityClass`, `legacyAuthRequired`, per-control `thirdPartySubstitutes`, `infraPosture`) to discovered pseudonyms; compute the **observed-vs-declared diff**.
4. **Feasibility gate:** Evaluate `infeasible` and `ineligible` rules from `constraints.yaml`. Any `blocked` scope is flagged and **not scored as if the design were coherent**.
5. **Analysis:** Evaluate checks under the resolved scope tuple using the 4-state N/A taxonomy, coverage-bounded metrics, and `trackFingerprint`. Consult static `avd-assess` trade-off catalogs for qualitative Pareto context.
6. **Review:** Human review and attestation of `tension` findings and structured closed-enum waivers (local notes stay private; only `evidenceHash` enters `C19`).
7. **Gap-to-target recommendations and drift:** Emit deterministic gap-to-target remediation diffs (target architecture authoring remains in `avd-landing-zone` / `Azure/FederalAVD`) and track `trackFingerprint` changes across runs.

## 7. Repo lane split and contract migration roadmap

| Repo | Owns | Planned milestone |
|---|---|---|
| **`avd-ops`** | Methodology spec (this file), ADR [0061](knowledge/decisions/0061-scoped-design-analysis-methodology-and-constraint-engine.md), `T4` amendment | **Complete (this PR)** |
| **`avd-assess`** | 3-scope model, `constraints.yaml` flat rule table + CI linter + fixtures, 4-state N/A & waiver taxonomy, static trade-off catalog, updated Learn refs (`NVadsA10`/GRID, disconnected Azure Local, Secret/IL6, Entra Kerberos), contract bumps (`C11` edge facts + `subscribedSkus`, `C19` `avd-intake/v2`, `C20` `avd-assess-method/v2` cross-scope predicates, `C21` `avd-assessment/v3` `designScopes[]` + `trackFingerprint`) | Next spec + PRs (before any portal UI work) |
| **`avd-current-state`** | Read-only collectors (edge facts, SKU derivation), **generic** data-driven constraint evaluator (replacing hardcoded `tracks.yaml` rules in `lib/AvdAssess.psm1`), local private notes store + waiver expiry checks, and portal UI / status dashboard surfacing | Gated on `avd-assess` contracts + small real-estate empirical sample |

### Verified Microsoft Learn references (checked 2026-12-22)

- Enable GPU acceleration for AVD (NVIDIA GRID 25-user license cap, fractional `NVadsA10 v5-series` without published users-per-GPU number): https://learn.microsoft.com/azure/virtual-desktop/graphics-enable-gpu-acceleration
- AVD on Azure Local (Azure-hosted broker required, not standalone/Arc, USGov preview without portal provisioning): https://learn.microsoft.com/azure/virtual-desktop/azure-local-overview
- Disconnected operations for Azure Local (`azloc-2611` supported services omit AVD): https://learn.microsoft.com/azure/azure-local/manage/disconnected-operations-overview?view=azloc-2611
- Azure Government product roadmap (AVD GA across FedRAMP High, DoD IL4, DoD IL5 WI, DoD IL6 Azure Government Secret): https://learn.microsoft.com/azure/azure-government/documentation-government-product-roadmap
- Supported identities and authentication methods for AVD & Entra Kerberos: https://learn.microsoft.com/azure/virtual-desktop/authentication and https://learn.microsoft.com/entra/identity/authentication/kerberos
