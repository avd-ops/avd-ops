---
title: "Near-Zero vs. E5: two-axis AVD design"
summary: "How to design and assess Azure Virtual Desktop estates along per-user license tier and standing Azure infrastructure posture without landing in the Muddy Middle"
topic: "concepts"
status: "verified"
canonical: https://avd-ops.dev/docs/concepts/near-zero-vs-e5-design.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/concepts/near-zero-vs-e5-design.md
---

# Near-Zero vs. E5: two-axis AVD design

Design an AVD estate by separating per-user Microsoft 365 licensing from standing Azure platform overhead over one shared security and UX floor.

Most struggling Azure Virtual Desktop (AVD) estates do not fail because they chose the wrong end of the spectrum; they fail because they land in the **Muddy Middle** — either paying standing enterprise Azure taxes while running floor licensing (**Half-Built Enterprise**) or paying for Microsoft 365 E5/E7 while leaving paid controls unconfigured (**Shelfware Enterprise**). This guide summarizes the two-axis methodology implemented in `avd-toolkit/standards/` (`methods/design-tracks.md`, `tracks.yaml`) and decided in [Decision 0058](../decisions/0058-dual-track-avd-design-and-research-framework.md).

## The two axes and four quadrants

Choose `licenseTier` (`floor`, `e5`, or optional `e7`) independently from `infraPosture` (`near-zero` or `enterprise`) to land in one of three valid archetypes.

| License tier \ Infra posture | `near-zero` (lean / consumption-first) | `enterprise` (full standing platform) |
|---|---|---|
| `floor` (F3, BP, E3, VDA, RDS; F1 flagged) | **Q1: Pure Near-Zero.** Minimum eligible license plus near-`$0` idle Azure overhead; compensates with Entra P1 CA, Edge/RDP controls, cold Blob lake, and deterministic L1 automation. | **Q3: Cost-Risk Inversion (anti-pattern).** Standing Azure Firewall, Private Link, and paid Defender for Cloud while identity, endpoint, and data stay at floor licensing. Hard `gap` unless a regulatory override applies. |
| `e5` (+ optional `e7` Frontier rung) | **Q2: License-Rich, Infra-Lean.** Common enterprise sweet spot: activates 100% of applicable E5 (or E7) entitlements atop consumption-first Azure compute, networking, paging, and JIT cyber recovery. | **Q4: Full Enterprise E5 / Frontier E7.** Maximum depth across both planes: full E5 (or E7) activation paired with `Azure/FederalAVD`, hub/firewall, Private Link, Sentinel, paid Defender for Cloud, and ANF/multi-region DR. |

- **`licenseTier: floor`** covers Microsoft 365 F3, Business Premium (`<= 300` users), E3, Windows Enterprise E3/VDA, or Windows Server + RDS CAL with Software Assurance.
- **`licenseTier: e5`** adds Entra ID P2, Defender XDR (MDE Plan 2, Defender for Cloud Apps), Purview Suite, included Security Copilot, and the Sentinel E5 data grant.
- **Optional additive `e7` Frontier rung** (GA May 1, 2026) adds Microsoft 365 Copilot with SharePoint Advanced Management, Microsoft Entra Suite, and Microsoft Agent 365. Intune Suite remains a separate add-on in every tier, and Azure IaaS/PaaS meters bill separately.

## The Shared Non-Negotiable Floor

Near-Zero never means insecure, and Full Enterprise never excuses sloppy FinOps: every quadrant enforces the same UX, security, and oversight floor.

- **UX gate:** P95 round-trip time under `150 ms`, P95 input delay under `150 ms` good, UDP Shortpath prioritized, Teams media optimization on, and density proven by measurement.
- **Identity and host floor:** MFA + Conditional Access, Entra-joined default unless legacy AD is required, two cloud-only FIDO2 break-glass accounts, Tier 0 separation, Trusted Launch, Encryption at Host, zero public RDP (`3389`), `allowSharedKeyAccess: false`, Entra Kerberos + SMB encryption, explicit RDP redirection posture, reviewed OS baseline/WDOT, and per-user FSLogix ACLs.
- **FinOps and oversight floor:** scaling plans on pooled pools, deallocation or hibernation on personal pools, cost-allocation tags, active budgets, read-only `C11` collection, and L0–L3 human oversight (zero LLM in the write path).

## Calibrated math and live pricing (`2026-12-22`)

An offline `centralus` sweep tightened the Near-Zero active overhead prior from `15%` to `5%`, found a `~59`-user Q3 crossover, and confirmed `EAR_E5 >= 80%`.

Pricing comes from live `azure-mcp` `pricing_get` queries in `centralus` (`2026-12-22`: `Standard_D8as_v6`, `Standard_D8ads_v5`, `P10 LRS`, `Premium Files`, `ANF Standard`, `Azure Firewall`, `Bastion`, `Private DNS Zone`, `Log Analytics`, `Sentinel`, `Defender for Servers P2`) plus disclosed `avd-ops` documented rates where exact API filters returned empty (`NAT Gateway` `$0.045/hr`, `Private Endpoint` `$0.01/hr`).

- **Near-Zero Fixed Overhead Ratio (`FOR <= 5%`, `standing: prior`):** clean Near-Zero sits at **`0.01%–0.71%`** (`$1.70/mo` standing) and **`0.03%–2.73%`** with a `$5/mo` JIT cyber recovery cold floor. A `$91.35/mo` standing leak (`NAT Gateway` + `4` Private Endpoints + `15 GB/mo` uncapped LA) slips under `15%` at `100+` users (`7.74%`), and full Enterprise Q4 drops to `14.54%` at `2,500` users — so `FOR` is tightened to **`<= 5%`** and paired with **mandatory component-level prohibition checks** above `~200` users.
- **Idle dollar floors:** `<= $1/mo` SIEM idle ([near-zero-siem-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/near-zero-siem-spec.md)), `<= $2/mo` paging idle ([serverless-alert-paging-spec.md](serverless-alert-paging-spec.md)), and `<= $10/mo` JIT cyber recovery cold floor ([Decision 0048](../decisions/0048-near-zero-jit-cyber-recovery-desktops.md)).
- **Q3 Cost-Risk Inversion crossover (`~59` users):** at **`5` users**, standard Enterprise standing overhead (`$246.16/u/mo`) is **`11.72×`** the commercial list delta from E3 to E5 (`$21/u/mo`); at **`25` users** it is **`2.34×`** (`$49.23/u/mo`); only above **`~59` users** does per-user Enterprise infrastructure fall below `$21/u/mo` (`$12.99/u/mo` at `100` users).
- **E5 Entitlement Activation Ratio (`EAR_E5 >= 80%`, `standing: prior`):** counts active applicable E5 (or additive E7) controls while excluding genuine third-party substitutes (`not-applicable`). Sensitivity checks across unweighted, severity, and risk weights cleanly pass full-activation and 3P-substituted fixtures at `100%` and reject partial/shelfware fixtures (`0%–64.7%`). Commercial list delta upper bounds (`~$252/u/yr` E5 vs. E3, `~$468/u/yr` E7 vs. E5) are reported beside `EAR_E5`.

## Five deterministic claim-validated traps

Every quadrant runs five hard `gap` checks pinned to published Microsoft Learn claims so misconfigurations fail clearly even when aggregate scores look healthy.

1. **Microsoft 365 F1 ineligibility:** F1 is not an eligible Windows 10/11 Enterprise multi-session license without VDA, Windows Enterprise E3, or RDS CAL with Software Assurance.
2. **Microsoft 365 F3 desktop-app exclusion:** F3 is AVD-eligible but excludes M365 desktop client apps (web and mobile only).
3. **E5 Sentinel grant misuse:** routing eligible M365 security or Entra tables to Log Analytics without Sentinel enabled (or accidental Sentinel Data Lake attachment) triggers variable Azure ingestion meters.
4. **E7 Global Secure Access multi-session trap:** the Windows GSA client does not support AVD multi-session; apply it only to client devices and single-session personal AVD or Windows 365.
5. **Q3 Cost-Risk Inversion:** `enterprise` standing Azure infrastructure paired with `floor` licensing under `complianceProfile: standard` with no documented regulatory override.

## Where this lives across the repos

Methodology, contracts, and observations stay in `avd-toolkit/standards/`, decisions and the public guide stay in `avd-ops`, and empirical benchmarks run in `avd-toolkit/benchmark/`.

- Decision record: [0058. Adopt a two-axis Near-Zero vs. E5 AVD design methodology and multi-thesis research framework](../decisions/0058-dual-track-avd-design-and-research-framework.md).
- Methodology and registry: [avd-toolkit `standards/methods/design-tracks.md`](https://github.com/avd-ops/avd-toolkit/blob/main/standards/methods/design-tracks.md) and [`tracks.yaml`](https://github.com/avd-ops/avd-toolkit/blob/main/standards/tracks.yaml) (`map.json` `designTracks`, optional `C15`/`C19`/`C21` contract fields).
- Pre-registered research program (`T4`) and calibration tables: [`docs/thesis/T4-dual-track-avd-design.md`](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/T4-dual-track-avd-design.md) and [`docs/thesis/T4-calibration-sweep.md`](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/T4-calibration-sweep.md).
