---
title: "Workload assessment, rightsizing, and cost modeling prior art"
summary: "Phase 0 prior-art audit of permissive repositories and live Microsoft Learn rules informing ADR 0074 and the unified sizing, cost, and placement engine"
topic: assessment
status: verified
last_reviewed: 2026-12-28
sources:
  - "https://github.com/microsoft/finops-toolkit"
  - "https://github.com/microsoft/capacity-toolkit"
  - "https://github.com/Azure/azure-migrate-explore"
  - "https://github.com/infracost/infracost"
  - "https://github.com/microsoft/Windows365-PSScripts"
  - "https://github.com/zhshah/AVD-Solution-Sizer"
---

# Workload assessment, rightsizing, and cost modeling prior art

Six permissive repos and live Microsoft Learn docs were audited on 2026-12-28 for [ADR 0074](../decisions/0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md).

<!-- more -->

This record extends [design engine front-door prior art](./design-engine-front-door-prior-art.md) (ADR 0072) from front-door operator UX to full-stack workload assessment, UX-gated rightsizing, layered TCO modeling, and multi-target placement. No upstream source code is copied into `avd-ops`, `avd-assess`, `avd-current-state`, or `avd-swarm`. Five newly audited permissive repositories are recorded in the root `credits.json`; `zhshah/AVD-Solution-Sizer` was already recorded under ADR 0072.

## Prior-Art & Build-vs-Adopt Card

No active permissively licensed upstream repository unifies measured EUC sizing, full-stack AVD/W365/hybrid TCO, and deterministic placement routing.

- **Checked:** 2026-12-28
- **Surface:** Workload assessment, rightsizing, full-stack TCO/FinOps modeling, and EUC target placement across Design Engine, `migration-factory`, AVD Workbench, and `avd-swarm-mcp`
- **Orgs/Docs Checked:** `org:Azure`, `org:microsoft`, GitHub OSS, and live Microsoft Learn (AVD sizing, Windows 365 Enterprise/Flex/Reserve, Microsoft Dev Box retirement, AVD on Azure Local, AVD Hybrid, Azure Migrate, Azure Advisor, Retail Prices API, and AVD Insights)

| Source / Repo | License | Freshness / Spec | Verdict | Impact on Design |
| :--- | :--- | :--- | :--- | :--- |
| `microsoft/finops-toolkit` | MIT | 2026-12-28 (FOCUS / AOE) | Interop / Borrow Pattern | Align brownfield actuals with FOCUS cost exports and Advisor rightsizing consumption patterns; does not size multi-session VDI or compare AVD vs. Windows 365. |
| `microsoft/capacity-toolkit` | MIT | 2026-12-16 (Reader-only) | Interop / Borrow Pattern | Ground candidate rightsized SKUs against regional SKU availability, availability zones, and vCPU quota instead of blindly recommending unavailable SKUs. |
| `Azure/azure-migrate-explore` + Learn Azure Migrate | MIT / Learn Docs | 2026-08-11 / live 2026-12-28 | Borrow Pattern | Adopt performance-based percentile windows, comfort factors, confidence ratings, and uptime/commitment toggles; lacks native AVD multi-session density, FSLogix storm IOPS, and Windows 365 placement. |
| `zhshah/AVD-Solution-Sizer` | MIT | 2026-12-27 | Borrow Pattern (Adopted) | Already adapted under ADR 0072 Wave 1 (5-model PAYG/SP/RI comparison, CSV export, advisories); extend from compute-only to full-stack layered TCO and placement. |
| `infracost/infracost` | Apache-2.0 | Live 2026-12-28 | Watch / Interop | Strong IaC resource PR diffing, but does not model VDI session density, autoscale concurrency curves, FSLogix IOPS, Windows 365 SaaS, or workload placement. |
| `microsoft/Windows365-PSScripts` + Learn W365 / AVD / Retail API | MIT / Learn Docs | 2026-11-18 / live 2026-12-28 | Adopt APIs & Rules | Inform inert `win365-handoff/v1` Graph/Intune starters and live product-parity placement rules. |
| `raandree/AvdFlightDeck` | All Rights Reserved | 2026-12-27 | Exclude (License) | Non-OSI license; no code or patterns adopted. |
| `Shabeer1024/deskmedic-avd-agent-src` | None | 2026-12-27 | Exclude (License) | Missing `LICENSE` file; no code or patterns adopted. |

- **Why Build?** No active permissively licensed upstream repository unifies measured EUC workload assessment (`C27`/`C28`/`C25`), UX-bounded multi-session and storage rightsizing, full-stack AVD/Windows 365/Azure Local/Hybrid/Physical-PC cost modeling (with autoscale schedules, `T4` `FOR` standing overhead, and Commercial vs. US Gov parity), and deterministic placement routing into `deploy-config/v2` and AVD Workbench.
- **Re-check Trigger:** GA of a Microsoft-native unified AVD + Windows 365 sizer/placement CLI, an Azure Retail Prices API schema bump, or >30 days elapsed alongside a new UI/MCP surface.

## Live Microsoft Learn product boundaries (2026-12-28)

Live Microsoft Learn checks confirmed five product-lifecycle and sovereign-cloud rules required for placement feasibility elimination.

- **Windows 365 Flex (formerly Frontline) & Reserve:** Windows 365 Flex provides Dedicated mode (up to 3 Cloud PCs per license, 1 concurrent) and Shared mode (1 non-persistent Cloud PC per license plus Cloud Apps; listed as Global Cloud only). Windows 365 Reserve covers physical-PC contingency bursts.
- **Windows 365 Government & air-gapped clouds:** Windows 365 Enterprise and Flex Dedicated span GCC and GCC High topologies; Flex Shared, Cloud Apps, and GPU Cloud PCs have no US Gov region listings as of 2026-12-28. Secret and Top Secret availability is not publicly documented and must be marked `"unverified — verify with Microsoft account team"` rather than asserted unavailable.
- **Microsoft Dev Box retirement:** Microsoft Learn publishes Microsoft Dev Box retirement at `17:00 UTC` on September 18, 2028 (closing down September 14, 2028), transitioning developer workstations to Windows 365. Dev Box is excluded as a new placement target.
- **AVD Classic retirement:** AVD Classic retired September 30, 2026; it appears strictly as a migration source (`C28`), never a target.
- **AVD on Azure Local & AVD Hybrid (Arc):** Connected-only Azure Local supports multi-session (GA Commercial, Preview US Gov; requires a supported 24H2+ build inside Microsoft's N-6 support window — 23H2 reached EOS April 2026 and is excluded for new deployments); AVD Hybrid (Arc) supports single-session client OS or AD DS/hybrid-joined Windows Server without Azure autoscale or Start VM on Connect ([ADR 0069](../decisions/0069-avd-azure-local-and-hybrid-family-support.md)).

## Excluded repositories (not adopted)

Two non-OSI repositories noted during the 2026-12-27 front-door sweep remain excluded with zero code or design reuse.

- `raandree/AvdFlightDeck` — All Rights Reserved (excluded).
- `Shabeer1024/deskmedic-avd-agent-src` — no `LICENSE` file (excluded).
