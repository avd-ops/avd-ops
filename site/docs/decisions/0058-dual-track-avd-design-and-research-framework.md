---
title: "0058. Adopt a two-axis Near-Zero vs. E5 AVD design methodology and multi-thesis research framework"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0058-dual-track-avd-design-and-research-framework.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0058-dual-track-avd-design-and-research-framework.md
---

# 0058. Adopt a two-axis Near-Zero vs. E5 AVD design methodology and multi-thesis research framework

Model AVD design along `licenseTier` (`floor`/`e5`/`e7`) × `infraPosture` (`near-zero`/`enterprise`) and register new theses in `docs/thesis/theses.yaml` without mutating locked Program 01.

## Context and Problem Statement

`avd-assess` grades every estate against one implicit checklist, while `docs/thesis/` holds one locked 2026-12-10 manuscript with no structure for new research programs.

Across `avd-ops`, Near-Zero architecture patterns are scattered across separate specs and decisions ([near-zero-siem-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/near-zero-siem-spec.md), [Decision 0026](0026-github-free-limits-and-near-zero-azure-hosting.md), [Decision 0040](0040-serverless-avd-alz-alert-paging.md), [Decision 0047](0047-defensible-avd-architecture-and-preauthorized-l1-containment.md), and [Decision 0048](0048-near-zero-jit-cyber-recovery-desktops.md)), while Top-of-the-Line M365 E5 (and optional E7 Frontier) licensing is barely modeled. In `avd-assess`, `C19` intake captures neither an architectural track nor M365 tier granularity, so deliberate Near-Zero estates take false penalties for omitting standing enterprise meters while E5 estates can score well with paid security, Purview, and AI entitlements left inactive. At the same time, [docs/thesis/thesis.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/thesis.md) and [docs/thesis/research-design.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/research-design.md) are frozen at their 2026-12-10 pre-registration lock. How should `avd-ops` formalize Near-Zero vs. E5 as an opinionated, claim-backed AVD design methodology and track future research theses without reopening Program 01?

## Considered Options

Three options were weighed.

- **Single-enum design track (`near-zero | enterprise-e5 | enterprise-e7`) inside `thesis.md`:** Simple, but cannot represent the common enterprise "E5 + Near-Zero Azure infrastructure" combination and reopens a frozen pre-registration.
- **Keep one implicit checklist and add informal prose guides:** Avoids new schemas and framework files, but leaves Near-Zero false penalties, E5 shelfware, and licensing/multi-session traps unmeasured.
- **Two-axis design matrix (`licenseTier` × `infraPosture`) as `T4` in a multi-thesis `docs/thesis/` framework:** Keeps Program 01 immutable, separates per-user licensing from standing Azure overhead, enforces opinionated claim-backed `gap` rules, and lets future theses register cleanly.

## Decision Outcome

Chosen option: "Two-axis design matrix (`licenseTier` × `infraPosture`) as `T4` in a multi-thesis `docs/thesis/` framework".

Why: Most real enterprises choose licensing and Azure standing infrastructure independently (especially owning M365 E5 on a corporate EA while refusing unnecessary standing Azure firewall or SIEM taxes). Separating the two axes over one Shared Non-Negotiable Floor captures all three valid archetypes (**Q1 Pure Near-Zero**, **Q2 License-Rich / Infra-Lean**, **Q4 Full Enterprise E5 / Frontier E7**) and explicitly flags **Q3 Cost-Risk Inversion** ("Half-Built Enterprise") alongside E5 **Shelfware** and Microsoft Learn licensing traps.

### 1. Multi-thesis research framework (`docs/thesis/`)

- Keep Program 01 ([thesis.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/thesis.md) and [research-design.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/research-design.md)) **frozen verbatim** at its 2026-12-10 lock (append-only amendments only).
- Add [docs/thesis/README.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/README.md) (program index and lifecycle rules), [docs/thesis/theses.yaml](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/theses.yaml) (`avd-ops-theses/v1` machine-readable registry validated offline by `scripts/kb/test_theses.py`), and [docs/thesis/template.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/template.md) for future theses (`T5`+).
- Register [T4-dual-track-avd-design.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/T4-dual-track-avd-design.md) as **Program 02 (`T4`, `status: proposed`)**, keeping all manuscripts off `site/` per existing `tests/site.test.mjs` rules.

### 2. Two-axis AVD design model (`T4`)

- **Axis 1 — `licenseTier`:** `floor` (AVD-eligible minimum: M365 F3, Business Premium, E3, Windows Enterprise E3 / VDA, or RDS CAL w/ SA; flags M365 F1 ineligibility and F3 desktop-app exclusion), `e5` (primary enterprise anchor including Entra ID P2, Defender XDR / MDE P2, Purview Suite, Security Copilot, and the Sentinel E5 data grant), and optional additive `e7` Frontier rung (M365 Copilot + SAM, Entra Suite with GSA multi-session exclusion, and Agent 365). Intune Suite stays tracked as a separate add-on.
- **Axis 2 — `infraPosture`:** `near-zero` (consumption-first minimalism targeting `$0` idle standing overhead, lean native / AVM / stripped-down `Azure/FederalAVD` plus `avd-landing-zone/planes/` overlays) vs. `enterprise` (`Azure/FederalAVD` via `federalavd-handoff/v1` per [Decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md), hub/firewall, Private Link, Sentinel + paid Defender for Cloud, ANF/multi-region DR, sovereign clouds).
- **Shared Non-Negotiable Floor:** UX gate (RTT/input delay `< 150 ms`, Shortpath, Teams optimization), identity/host security (MFA + CA, Entra-joined default, two FIDO2 break-glass, Tier 0 separation, Trusted Launch, Encryption at Host, zero public RDP, zero Storage Shared Keys, Entra Kerberos + SMB encryption, reviewed OS baseline/WDOT, FSLogix ACLs), and FinOps/oversight hygiene apply across every quadrant.

### 3. Opinionated validation math and calibrated priors

- **E5 shelfware (`EAR_E5`):** Score inactive applicable E5 controls as hard `gap` (excluding genuine `not-applicable` third-party substitutes), reporting `EAR_E5` alongside transparent commercial list-price delta upper bounds (`~$21/user/mo` E5 vs. E3; `~$39/user/mo` E7 vs. E5). Starting prior: `EAR_E5 >= 80%` (`standing: prior`).
- **Near-Zero overhead (`FOR`):** Pair idle absolute-dollar floors (`<= $1/mo` SIEM, `<= $2/mo` paging, `<= $10/mo` JIT recovery) with active steady-state Fixed Overhead Ratio (`FOR <= 5%`, `standing: prior`, tightened from `15%` on `2026-12-22` after a 6-band `centralus` Retail Prices sweep showed leaks slipping under `15%` at `100+` users and full Enterprise Q4 dropping to `14.54%` at `2,500` users). Uncapped Log Analytics (`-1`) or unapproved standing meters score hard `gap` in `near-zero` at every scale.
- **Calibrate priors through research:** Both starting numbers are tagged `standing: prior`. Offline `H4.2`/`H4.3` calibration sweeps are recorded in [T4-calibration-sweep.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/T4-calibration-sweep.md) (confirming `EAR_E5 >= 80%` and the `~59`-user Q3 crossover); `T+3d` settled `C17` ledgers and paired `avd-benchmark` (`C25`) A/B UX/density tax runs (`H4.4`) remain pending.
- **Step 2 landed (`avd-assess`):** Merged via `avd-ops/avd-assess#161` (reference pins, `methods/design-tracks.md`, `gaps/design-tracks.md`, `tracks.yaml`, and optional backwards-compatible `C15`/`C19`/`C20`/`C21` contract fields).

### Consequences

- Good, because Q1 (Near-Zero), Q2 (E5 + Near-Zero Infra), and Q4 (Full Enterprise E5/E7) each get clean, claim-backed scoring with zero false penalties or shelfware blind spots.
- Good, because locked Program 01 (`T1`–`T3`) remains untouched while `docs/thesis/theses.yaml` gives every future research program a consistent, CI-validated home.
- Good, because starting thresholds (`FOR <= 5%`, `EAR_E5 >= 80%`) are explicitly calibrated by sweeps and empirical runs rather than treated as dogmatic rules.
- Bad, because Step 2 adds optional `C19`/`C20`/`C21` fields and new reference pins that `avd-assess` and `avd-current-state` must adopt and maintain.
- Bad, because empirical validation of `H4.4` (E5 agent UX/density tax) requires future spend-gated `avd-benchmark` runs (`go batch <id> $<total>`).

## More Information

Links to the new program index, `T4` draft, and related governance decisions.

- Public front-door guide: [Near-Zero vs. E5: two-axis AVD design](../concepts/near-zero-vs-e5-design.md).
- Multi-thesis program index and registry: [docs/thesis/README.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/README.md) and [docs/thesis/theses.yaml](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/theses.yaml).
- `T4` pre-registered manuscript and calibration sweep: [docs/thesis/T4-dual-track-avd-design.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/T4-dual-track-avd-design.md) and [docs/thesis/T4-calibration-sweep.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/T4-calibration-sweep.md).
- Related decisions: [0019](0019-multi-subscription-multi-tenant-lab-topology.md), [0026](0026-github-free-limits-and-near-zero-azure-hosting.md), [0035](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md), [0036](0036-relax-vendor-and-greenfield-stance-for-research.md), [0040](0040-serverless-avd-alz-alert-paging.md), [0047](0047-defensible-avd-architecture-and-preauthorized-l1-containment.md), [0048](0048-near-zero-jit-cyber-recovery-desktops.md), and [0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md).
