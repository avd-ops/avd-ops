---
title: "0061. Adopt a three-scope AVD design analysis methodology and flat constraint engine"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0061-scoped-design-analysis-methodology-and-constraint-engine.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0061-scoped-design-analysis-methodology-and-constraint-engine.md
---

# 0061. Adopt a three-scope AVD design analysis methodology and flat constraint engine

Amend ADR 0058 with three observable scopes (`est-`, `sub-`, `hp-`), a flat constraint rule table, and 4-state N/A anti-gaming semantics before surfacing tracks in `avd-current-state`.

## Context and Problem Statement

An adversarial review found four structural flaws in [Decision 0058](0058-dual-track-avd-design-and-research-framework.md)'s estate-level 2x2 matrix for real mixed estates.

Real AVD estates mix general pooled knowledge-worker pools, GPU CAD pools, and regulated or cleanroom pools inside one tenant, while making distinct choices across networking, isolation, compute, density vs. availability, and licensing. Evaluating an adversarial 2-round multi-lab panel review (2026-12-22) surfaced four defects in the initial `T4` / `avd-current-state#191` implementation:

1. One estate-level `designTrack` object cannot represent heterogeneous tenants, and tenant-wide `FOR` or `Q1`-`Q4` labels distort mixed estates.
2. Omitting unobserved E5 controls from the `EAR_E5` denominator lets less collection raise the score.
3. Marking `asm-files-private-endpoint` and `asm-defender-servers` as `not-applicable-track` under `near-zero` waives security controls on a self-declared cost label instead of verifying compensating controls.
4. Encoding `Q3` (`floor` + `enterprise`) as a hard `gap` conflates a cost-risk opinion with a product or entitlement impossibility, while `lib/AvdAssess.psm1` currently hardcodes rule logic instead of running data-driven rules from `avd-assess`.

Live Microsoft Learn verification (2026-12-22) also confirmed four boundary facts: NVIDIA GPU VM sizes include a GRID license for **25 concurrent users** (with no published users-per-GPU performance number for fractional GPUs like `NVadsA10 v5-series`); AVD on Azure Local requires Azure-hosted brokering and is absent from disconnected operations (`azloc-2611`); AVD is GA in Azure Government Secret (DoD IL6), which cannot run the public browser portal; and Entra-only hosts support Entra Kerberos for Azure Files / AVD SSO but cannot satisfy legacy AD DS / NTLM / LDAP app dependencies.

## Considered Options

Three options were weighed.

- **Expand the estate-level 2x2 into an N-axis matrix or overlay hierarchy with precedence rules:** Multiplies combinatorial states and turns overlapping overlays (cleanroom, GPU, networking, cost) into an untestable implicit precedence table while keeping the single-estate scope bug.
- **Build a numeric Pareto / weighted multi-objective scoring engine:** Laundering arbitrary weights across cost, security, availability, UX, and ops complexity into a single score invites gaming and lacks an enumerated alternative set in a zero-LLM read-only assessor.
- **Three observable scopes (`est-`, `sub-`, `hp-`) + flat constraint rule table + 4-state N/A taxonomy:** Keeps zero-LLM determinism and zero-free-text `C19` contracts, eliminates scope distortion and unobserved-control inflation, derives observable state from `C11`, and keeps Pareto trade-offs in static method docs.

## Decision Outcome

Chosen option: "Three observable scopes (`est-`, `sub-`, `hp-`) + flat constraint rule table + 4-state N/A taxonomy".

This decision **amends [Decision 0058](0058-dual-track-avd-design-and-research-framework.md)** on four points while preserving the multi-thesis `docs/thesis/` framework, the Shared Non-Negotiable Floor, and `Q1`-`Q4` as derived scope labels/presets. Full contract and process detail lives in [design-analysis-methodology-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/design-analysis-methodology-spec.md).

### 1. Three observable scopes and cross-scope edges

- Standardize evaluation on `est-*` (Tenant/Identity: licensing entitlements, identity lane, population-scoped `EAR_E5`), `sub-*` (Landing Zone/Subscription: `infraPosture`, networking posture, `isolationClass`, per-landing-zone `FOR`), and `hp-*` (Host Pool: compute/GPU class, `availabilityClass`, `legacyAuthRequired`, workload rules).
- Add `C11` cross-scope edge facts (`isolationEdges`) to detect `cleanroom`/regulated pools sharing peering, FSLogix storage, compute gallery, Log Analytics workspace, DNS zones, CA exclusions, or subscriptions with lower-isolation scopes.
- Report scope-level results and distributions (tenant label = `mixed` + scope list when heterogeneous); bin tiny scope counts to prevent re-identification.

### 2. Flat data-driven constraint table (`class` x `outcome`)

- Replace ad hoc hardcoded track rules with one flat `avd-assess` rule table (`constraints.yaml`) supporting predicates of arity 1-3, CI-linted for unreachable/contradictory rules, unpinned hard rules, and missing positive/negative fixtures.
- Separate **rule class** (`infeasible`, `ineligible`, `tension`) from **evaluator outcome** (`blocked`, `conditional`, `unresolved`, `allowed`). Unknown facts always produce `unresolved`, never pass or silent omission.
- Demote **`Q3` Cost-Risk Inversion** from hard `gap` to an attestable `tension` (and require regulatory catalogs to actually activate under `regulated-itar-cui`).
- Reserve `infeasible`/`ineligible` for pinned product and entitlement facts (including disconnected Azure Local AVD, E7 GSA multi-session, Entra-only + legacy AD/NTLM/LDAP, cleanroom + cloud-only AI/Purview, NVIDIA GRID 25-user entitlement cap, F1 ineligibility, and F3 desktop apps). Return `unsupported-environment` for Secret/Top Secret enclaves in the public portal.

### 3. Anti-gaming semantics and 8-stage process

- Replace single `not-applicable-track` exemptions with the **4-state N/A taxonomy**: `not-applicable-structural`, `not-applicable-declared` (separate `attested` bucket; does not shrink denominator), `satisfied-by-alternate` (verified compensating control check), and `waived` (closed-enum, expiring 30/90/180/365 days, local salted `evidenceHash`).
- Close unobserved-control inflation in `EAR_E5`: unobserved controls stay `unresolved`/lower coverage, enforce minimum applicable denominator and population weighting, and mark metrics below coverage floors as `provisional`.
- Emit a `trackFingerprint` SHA-256 hash of `(resolvedScopeVectors + activeWaivers)` in `C21` to expose track-switching drift.
- Run the **8-stage deterministic process**: `0. Environment gate -> 1. Collection -> 2. Discovery -> 3. Intent declaration -> 4. Feasibility gate -> 5. Analysis -> 6. Review -> 7. Gap-to-target recommendations & drift`.

### 4. Gate before UI surfacing

Hold `avd-current-state` portal UI surfacing of design tracks until `avd-assess` defines the updated contracts (`C11` edge facts + `subscribedSkus`, `C19` `avd-intake/v2`, `C20` `avd-assess-method/v2` cross-scope predicates, `C21` `avd-assessment/v3` `designScopes[]` + `trackFingerprint`), `constraints.yaml`, and a generic evaluator replaces hardcoded rule logic in `lib/AvdAssess.psm1`.

### Consequences

- Good, because heterogeneous tenants, regulated boundaries, GPU caps, and hybrid constraints are modeled accurately at their real observable scope without combinatorial explosion.
- Good, because unobserved controls, self-declared cost labels, and silent track switches can no longer inflate assessment scores.
- Good, because all `infeasible` and `ineligible` rules trace to live-verified Microsoft Learn claims (2026-12-22) with zero LLM in the scoring path.
- Bad, because evolving `C19`/`C20`/`C21` adds a coordinated contract migration across `avd-assess` and `avd-current-state` before portal UI work proceeds.
- Bad, because unobservable legitimate exemptions (`not-applicable-declared`) lose headline credit until corroborated by an observable alternate check, trading fake precision for honesty.

## More Information

Links to the full specification, amended ADR, and `T4` manuscript.

- Full specification: [docs/design-analysis-methodology-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/design-analysis-methodology-spec.md).
- Amended decision: [0058](0058-dual-track-avd-design-and-research-framework.md).
- Research manuscript (`T4`): [docs/thesis/T4-dual-track-avd-design.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/T4-dual-track-avd-design.md).
- Related decisions: [0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) and [0059](0059-formal-validation-mathematics-and-reproducibility.md).
