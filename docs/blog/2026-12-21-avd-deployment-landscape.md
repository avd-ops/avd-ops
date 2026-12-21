---
title: "AVD Deployment Landscape: Where We Are Today"
date: "2026-12-21"
summary: "Executive summary of the AVD deployment ecosystem, the FederalAVD v2 migration, where avd-ops fits after EUC World Amplify 2026, and links to the full whitepaper and maintained 53-solution catalog in avd-assess."
repos: ["avd-ops", "avd-landing-zone", "avd-current-state", "avd-benchmark", "avd-assess"]
tags: ["architecture", "ecosystem", "federalavd", "executive-summary"]
---

Ask ten virtual desktop engineers how they deploy Azure Virtual Desktop (AVD) today and you will get ten different answers—and most of them are reasonable.

It helps to remember how quickly we got here. For years, virtual desktops meant on-premises Remote Desktop Services (RDS) and traditional VDI stacks—most commonly Citrix or VMware Horizon—running on customer-owned hypervisors, brokers, gateways, and storage arrays. Microsoft took an early swing at hosted application delivery with **Azure RemoteApp** (retired in 2017), while **Amazon WorkSpaces** and **Amazon AppStream 2.0** were the original trendsetters and early market leaders that actually made cloud VDI and managed app streaming a real, mainstream category long before Windows Virtual Desktop (WVD) or AVD was even an idea.

When Microsoft later introduced Windows Virtual Desktop—now Azure Virtual Desktop—and bundled AVD entitlements and multi-session Windows into common Microsoft 365 licenses, the economics of virtual desktops tilted heavily toward Azure. Standing up the core service no longer requires justifying a separate broker license from day one, and a massive ecosystem grew around that baseline.

> **Read the full whitepaper & catalog:** This post is the executive summary. For the full 1995–2026 virtual desktop timeline, vendor-by-vendor notes, source citations, technical breakdown of the `Azure/FederalAVD` v2 migration, retired/retiring/adjacent boundaries, and the five structural gaps still open across the ecosystem, read the **[full whitepaper](https://github.com/avd-ops/avd-ops/blob/main/docs/whitepapers/avd-deployment-landscape.md)** and the **[maintained 53-solution catalog in `avd-assess`](https://github.com/avd-ops/avd-assess/blob/main/benchmarks/deployment-landscape.md)**.
>
> **Neutrality note:** Third-party product names and trademarks belong to their respective owners and appear here for neutral technical identification only, with no endorsement, affiliation, support, or SLA implied. Disagree with anything written here, think I missed an active vendor, or spotted a status change? Open an issue on [GitHub](https://github.com/avd-ops/avd-ops/issues)—or, if you aren't on GitHub, reach out directly through my [contact form](https://prignano.ai/contact).

## The short version: five tiers, three big takeaways

Most active AVD deployment choices fall into five architectural tiers:

| Tier | Who owns the control plane | Typical licensing model | Common fit |
| --- | --- | --- | --- |
| **1. Microsoft native** | Microsoft (native AVD ARM) | Included in eligible M365 / Windows licenses; pay Azure compute & storage | Teams with Azure/IaC skills and straightforward or PoC requirements |
| **2. Native-AVD management layers** | Microsoft (native AVD) + vendor automation in your tenant | Per-user/mo, concurrent-user/mo, flat per-tenant, or community free tier | Organizations and MSPs committed to native AVD, Windows 365, and Intune |
| **3. Enterprise VDI / DaaS & hybrid brokers** | Vendor control plane (or hybrid integration over AVD) | Vendor subscription + Azure infrastructure | Enterprises bridging on-prem VDI to Azure or needing non-RDP protocols |
| **4. Browser-first & specialized platforms** | Vendor DaaS / gateway or self-hosted HTML5 gateway | Turnkey SaaS seat, education pricing, or open-source | Higher ed, labs, browser-only apps, and lightweight remote access |
| **5. Open-source & community IaC accelerators** | Microsoft (native AVD ARM), run via pipelines or Cloud Shell | Free / open-source (MIT / Apache-2.0); pay Azure consumption | Regulated, sovereign, platform-engineering, and research teams |

Three practical takeaways stand out right now:

- **The Azure Portal still isn't the easy button:** People often treat the portal as the fast starting point, but honestly the portal experience sucks. If you don't already know all the prerequisites—networking and DNS, identity join, RBAC, FSLogix storage auth, Conditional Access, and resource providers—deploying AVD on your own through portal wizards is genuinely hard and frustrating, and ClickOps falls apart fast after pool one. That said, native **Automated Host Pools** (Session Host Configuration and Dynamic Autoscaling, **GA June 2026** for Commercial pooled pools) raised the ceiling once the foundation is wired properly. On-premises options also split cleanly into two separate Microsoft offerings: **AVD on Azure Local** (multi-session Windows 10/11 Enterprise on Azure Local clusters; not Arc-enabled) and **AVD Hybrid** (**GA September 2026**, Arc-enabled servers with single-session Windows or Windows Server only—no multi-session and no autoscale).
- **`Azure/FederalAVD` is becoming AVD Accelerator v2:** Microsoft's [`Azure/avdaccelerator#877`](https://github.com/Azure/avdaccelerator/issues/877) plan freezes the legacy monolithic release and imports [`Azure/FederalAVD`](https://github.com/Azure/FederalAVD)'s modular deployment engine as the next major generation—no brittle universal parameter translator, four clouds (Commercial, Government, Secret, Top Secret), five identity models, nine independent add-ons, and candid documentation about what is and isn't turned on by default.
- **Why `avd-ops` pivoted away from competing IaC:** In summer 2026 I built [`avd-landing-zone`](../docs/repos/avd-landing-zone.html) from first principles as an IaC, cloud-native deployment solution—and took it onstage for my **EUC World Amplify 2026** session, ***"AVD: From Zero to Desktop in 30 Minutes or Less"*** (it worked!). Those real runs taught a humbling lesson: between commercial management platforms (Nerdio, Hydra, Atlas), enterprise VDI control planes (including Microsoft-approved multi-session providers Citrix and Omnissa), and open-source IaC accelerators like `Azure/FederalAVD`, day-one deployment is well served—even if the portal itself isn't. In December 2026 ([ADR 0051](../docs/decisions/0051-federalavd-alignment-chaining-and-universal-documentation.html), [ADR 0052](../docs/decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.html), [ADR 0053](../docs/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.html)), we adopted `Azure/FederalAVD` as the default reference deployer via contracts, moved `avd-landing-zone` core Bicep to maintenance mode (keeping its non-Azure `planes/` overlays), retired `avd-hcl` read-only, and recentered on deployment-agnostic measurement ([`avd-current-state`](../docs/repos/avd-current-state.html)), open standards ([`avd-assess`](../docs/repos/avd-assess.html)), dual-ended benchmarking ([`avd-benchmark`](../docs/repos/avd-benchmark.html)), and early human-gated day-2 automation.

## The 53-solution landscape at a glance

Instead of duplicating a 53-row table inside a blog post where statuses go stale quickly, the full row-by-row matrix lives as a schema-validated catalog (`avd-deployment-landscape/v1`) in [`avd-assess`](../docs/repos/avd-assess.html)—linking every entry to its primary source and tracking [`avd-benchmark`](../docs/repos/avd-benchmark.html) eligibility and empirical test coverage over time.

| Group | Count | Snapshot (Dec 2026) |
| --- | ---: | --- |
| Microsoft native & native IaC | 8 | Portal, Automated Host Pools, AVD on Azure Local, AVD Hybrid (Arc), Extended Zones, CLI/PowerShell, AVM, custom IaC |
| Open-source accelerators & community tools | 7 | `Azure/FederalAVD` (active), `avdaccelerator` v1 (transitioning), `RDS-Templates` & `avd-landing-zone` (maintenance), `avd-hcl` (retired), `WVDAdmin`, `Az.Avd` |
| Native-AVD management platforms | 7 | Active layers including Nerdio, Hydra, Atlas, Tehama, MyCloudIT, Flexxible, TruGrid |
| Enterprise VDI / DaaS, hybrid brokers & managed DaaS | 13 | 12 active (incl. Microsoft-approved multi-session providers Citrix & Omnissa); 1 approaching EOL (Parallels Secure Workspace) |
| Browser-first, app streaming, specialized VDI & gateways | 10 | 7 active; 1 EOL (HP Anyware, new sales ended May 2026); 1 bankrupt (Cloudalize, Feb 2024); 1 dormant (Project Myrtille) |
| Retired / retiring / withdrawn legacy entries | 5 | AVD Classic, Azure RemoteApp, Azure Lab Services (retiring Jun 2027), NetApp Spot PC, Ericom Connect |
| Adjacent boundary products | 3 | Windows 365, Venn (Blue Border), Stratodesk NoTouch OS (acquired by IGEL) |
| **Total cataloged** | **53** | **39 active · 1 transitioning · 3 maintenance · 1 dormant · 3 retiring/EOL · 5 retired/bankrupt · 1 withdrawn** |

- **Browse the live catalog (all 53 rows with source links & benchmark status):** [`avd-ops/avd-assess/benchmarks/deployment-landscape.md`](https://github.com/avd-ops/avd-assess/blob/main/benchmarks/deployment-landscape.md)
- **Read the machine-readable JSON:** [`benchmarks/deployment-landscape.json`](https://github.com/avd-ops/avd-assess/blob/main/benchmarks/deployment-landscape.json) (40 solutions eligible for future `avd-benchmark` coverage; 6 adapter-ready, 34 untested)

## Read the full whitepaper & get in touch

- **Full whitepaper:** [AVD Deployment Landscape: Where We Are Today](https://github.com/avd-ops/avd-ops/blob/main/docs/whitepapers/avd-deployment-landscape.md) — five-era history and full 1995–2026 timeline, vendor-by-vendor notes, primary source references, retired/retiring/adjacent boundaries, the six-step `Azure/FederalAVD` v2 engine migration breakdown, and the five structural gaps remaining across the ecosystem (with a brief note on where `avd-ops` fits).
- **Disagree, spot a gap, or see a status change?** Open an issue or PR in [`avd-ops/avd-assess`](https://github.com/avd-ops/avd-assess/issues)—or, if you aren't on GitHub, send me a note directly through my [contact form](https://prignano.ai/contact).
