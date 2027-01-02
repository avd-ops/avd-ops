---
title: "AVD Deployment Landscape: Where We Are Today"
date: "2026-12-21"
summary: "Overview of the AVD deployment ecosystem, the planned FederalAVD v2 migration, where avd-ops fits after EUC World Amplify 2026, and the maintained 61-solution matrix in avd-assess."
repos: ["avd-ops", "avd-landing-zone", "avd-current-state", "avd-benchmark", "avd-assess"]
tags: ["architecture", "ecosystem", "federalavd", "landscape"]
image: "blog/2026-12-21-avd-deployment-landscape.png"
imageAlt: "AVD Deployment Landscape: Where We Are Today. 61 solutions, 44 active."
writtenBy: "Gemini"
author: "Nick Prignano"
assistedBy: ["Claude"]
---

Ask five EUC engineers how they deploy Azure Virtual Desktop (AVD) and you'll get five answers. Most of them are fine.

For a long time, virtual desktops meant on-premises RDS and traditional VDI stacks like Citrix or VMware Horizon, with you owning the hypervisors, brokers, gateways, and storage arrays. Microsoft tried hosted apps early with **Azure RemoteApp** (retired in 2017), while **Amazon WorkSpaces** and **Amazon AppStream 2.0** helped make cloud desktops and app streaming mainstream before Windows Virtual Desktop (WVD) or AVD arrived.

When Microsoft launched WVD (now AVD) and folded access rights and multi-session Windows into common Microsoft 365 licenses, the math shifted toward Azure. You no longer had to justify a separate broker license just to get started, and a whole ecosystem grew on top of that baseline.

> **Neutrality note:** Third-party product names and trademarks belong to their respective owners and are used here strictly for neutral identification, with no endorsement, affiliation, support, or SLA implied. If you disagree with something, think a vendor is missing, or spotted a status change, open an issue on [GitHub](https://github.com/avd-ops/avd-ops/issues), or send me a note via my [contact form](https://prignano.ai/contact) if you are not on GitHub.

> **Update (December 29, 2026):** Under [ADR 0078](../docs/decisions/0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.html), `avd-landing-zone` returned to `active` status as an AI-assisted front door coordinating `Azure/missionlz`, `Azure/FederalAVD`, and non-Azure `planes/` overlays—legacy root Bicep stays frozen/retired and we still do not build a competing deployer. The 61-solution table below remains pinned to the December 21 `avd-assess` snapshot pending a separate catalog sync PR in `avd-assess`.

> **Update (December 31, 2026):** Under [ADR 0084](../docs/decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.html), `avd-ops` consolidated into three active repos (`avd-ops`, `avd-inspect`, and `avd-toolkit`, where `standards/`, `deploy/`, `benchmark/`, and `workbench/` now live), plus `avd-archive` and five archived stubs (`avd-assess`, `avd-benchmark`, `avd-current-state`, `avd-landing-zone`, `avd-swarm`). Historical repo names and pinned snapshot links below are preserved for reference.

## Landscape series reading guide

This hub introduces the five-tier model and 61-solution catalog; use the companion deep dives below for architecture, licensing, pricing, and sovereign-cloud specifics.

| Focus | Companion post / catalog | Scope |
| --- | --- | --- |
| **Tiers 1 & 5 (IaC)** | [AVD IaC Deployment Landscape](./2026-12-27-avd-iac-deployment-landscape.html) | Bicep (`FederalAVD`, AVM, `avdaccelerator`), Terraform/OpenTofu, Pulumi, Crossplane/ASO, Ansible, Packer/AIB, API lag, and Azure Local / Hybrid gaps |
| **Tiers 2–4 (Commercial & brokers)** | [AVD Management Planes, Enterprise Brokers, and DaaS Landscape](./2026-12-28-avd-management-planes-and-brokers-landscape.html) | All 7 native-AVD overlays, flagship VDI/DaaS brokers, HTML5/browser platforms, multi-session licensing rules, sovereign clouds, TCO, and exit lock-in |
| **App delivery** | [AVD App Packaging and Delivery Landscape](./2026-12-27-avd-app-delivery-landscape.html) | Golden images, AVD App Attach, Intune Win32 and EAM, WinGet packagers, FSLogix App Masking, and third-party app layering |
| **Windows 365 IaC** | [Windows 365 IaC and Automation Landscape](./2026-12-28-windows-365-iac-landscape.html) | Microsoft Graph Cloud PC APIs, UTCM, Terraform providers, Microsoft365DSC, sovereign clouds, and licensing traps |
| **AVD vs. Windows 365** | [AVD vs. Windows 365: Architecture, Cost, and Sovereign Cloud Matrix](./2026-12-28-avd-vs-windows-365-landscape.html) | Control planes, session models, live-grounded break-even math, and Commercial vs. US Government parity |
| **Remote display protocols** | [Remote Display Protocols Landscape](./2027-01-02-remote-display-protocols-landscape.html) | Direct Stream (RDP), Citrix HDX/ICA, Amazon DCV, Omnissa Blast Extreme, PCoIP Ultra, HTML5/WebRTC, failure modes, and companion [`M05` physics math](./2027-01-02-math-of-avd-operations-remote-protocol-physics-and-ux.html) |
| **Full 61-solution catalog** | [`avd-ops/avd-assess` deployment-landscape.md](https://github.com/avd-ops/avd-assess/blob/e7723db22f70eb7c0674f747e777953dcdb24006/benchmarks/deployment-landscape.md) | Pinned snapshot of the schema-validated catalog (`avd-deployment-landscape/v1`) with source links, lifecycle statuses, and `avd-benchmark` eligibility |

## Five ways teams deploy AVD today

Most active options fall into five buckets:

| Tier | Who owns the control plane | Typical licensing model | Common fit |
| --- | --- | --- | --- |
| **1. Microsoft native** | Microsoft (native AVD ARM) | Included in eligible M365 / Windows licenses; pay Azure compute & storage | Teams with Azure/IaC skills and straightforward or PoC requirements |
| **2. Native-AVD management layers** | Microsoft (native AVD) + vendor automation in your tenant | Per-user/mo, concurrent-user/mo, flat per-tenant, or community free tier | Organizations and MSPs committed to native AVD, Windows 365, and Intune |
| **3. Enterprise VDI / DaaS & hybrid brokers** | Vendor control plane (or hybrid integration over AVD) | Vendor subscription + Azure infrastructure | Enterprises bridging on-prem VDI to Azure or needing non-RDP protocols |
| **4. Browser-first & specialized platforms** | Vendor DaaS / gateway or self-hosted HTML5 gateway | Turnkey SaaS seat, education pricing, or open-source | Higher ed, labs, browser-only apps, and lightweight remote access |
| **5. Open-source & community IaC accelerators** | Microsoft (native AVD ARM), run via pipelines or Cloud Shell | Free / open-source (MIT / Apache-2.0); pay Azure consumption | Regulated, sovereign, platform-engineering, and research teams |

### The Azure Portal still isn't the easy button

People call the portal the quick starting point, but honestly the portal experience sucks. If you don't already know the prerequisites (networking, DNS, identity join, RBAC, FSLogix storage auth, Conditional Access, and resource providers), deploying AVD on your own through portal wizards is rough. Even if you get one pool working, ClickOps breaks down fast once you need a second pool or repeatable builds.

Native **Automated Host Pools** (Session Host Configuration and Dynamic Autoscaling, **GA June 2026** for Commercial pooled pools) help a lot once the foundation is already wired up. On-premises is also split into two separate Microsoft products:

- **AVD on Azure Local** runs only on Azure Local clusters and supports Windows multi-session.
- **AVD Hybrid** (**GA September 2026**) uses Arc-enabled servers for single-session Windows or Windows Server only, with no multi-session and no autoscale.

### Azure/FederalAVD is planned to become AVD Accelerator v2

Microsoft's open proposal in [`Azure/avdaccelerator#877`](https://github.com/Azure/avdaccelerator/issues/877) calls this *"a new major generation"* (our shorthand here: **AVD Accelerator v2**), planning to freeze the legacy monolithic release and import [`Azure/FederalAVD`](https://github.com/Azure/FederalAVD)'s modular engine as the next major version. It skips trying to build a brittle parameter translator from v1, supports four clouds (Commercial, Government, Secret, Top Secret), five identity models, and nine standalone add-ons, and is upfront about what is and isn't turned on by default.

### Why avd-ops stopped building competing IaC

In summer 2026 I built [`avd-landing-zone`](../docs/repos/avd-landing-zone.html) from first principles as a cloud-native IaC deployment tool, then ran it live onstage at **EUC World Amplify 2026** for ***"Zero to AVD Landing Zone in 30 Minutes: A Full-Stack Deployment Blueprint"*** (it worked!).

Doing those live runs made one thing clear: day-one deployment is already well covered by commercial management tools (Nerdio, Hydra, Atlas), enterprise VDI platforms (including Microsoft-approved multi-session providers Citrix and Omnissa), and open-source IaC like `Azure/FederalAVD`. The portal itself still isn't the easy button, so building yet another Bicep landing zone wasn't where I could add the most value.

In December 2026 ([ADR 0051](../docs/decisions/0051-federalavd-alignment-chaining-and-universal-documentation.html), [ADR 0052](../docs/decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.html), [ADR 0053](../docs/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.html)), we adopted `Azure/FederalAVD` as the default reference deployer through contracts and started sending small fixes upstream, like [`Azure/FederalAVD#95`](https://github.com/Azure/FederalAVD/pull/95) pinning artifact-refresh test baselines. `avd-landing-zone` core Bicep is now in maintenance mode (keeping its non-Azure `planes/` overlays), `avd-hcl` is retired read-only, and active work focuses on deployment-agnostic measurement ([`avd-current-state`](../docs/repos/avd-current-state.html)), cited standards ([`avd-assess`](../docs/repos/avd-assess.html)), dual-ended benchmarking ([`avd-benchmark`](../docs/repos/avd-benchmark.html)), and early human-gated day-2 automation.

## The 61-solution landscape at a glance

A 61-row table inside a blog post goes stale quickly, so the full list lives as a schema-validated catalog (`avd-deployment-landscape/v1`) in [`avd-assess`](../docs/repos/avd-assess.html). Every row includes a source link and tracks [`avd-benchmark`](../docs/repos/avd-benchmark.html) eligibility and test coverage.

| Group | Count | Snapshot (Dec 2026) |
| --- | ---: | --- |
| Microsoft native & native IaC | 8 | Portal, Automated Host Pools, AVD on Azure Local, AVD Hybrid (Arc), Extended Zones, CLI/PowerShell, AVM, custom IaC |
| Open-source accelerators & community tools | 8 | `Azure/FederalAVD` & `microsoft/LinuxBrokerForAVDAccess` (active), `avdaccelerator` v1 (transitioning), `RDS-Templates` & `avd-landing-zone` (maintenance), `avd-hcl` (retired), `WVDAdmin`, `Az.Avd` |
| Native-AVD management platforms | 7 | 6 active (Nerdio, Hydra with Hyper-V Hybrid GA, Atlas, Tehama, MyCloud Manager, Flexxible); 1 announced/pre-release (Liquidware FleetCTRL, preview Q1 2027) |
| Enterprise VDI / DaaS, hybrid brokers & managed DaaS | 17 | 16 active (incl. Citrix DaaS/CVAD, Omnissa Horizon Cloud next-gen & Horizon 8 on AVS, Parallels RAS & DaaS, TruGrid, Workspot, Dizzion Frame); 1 approaching EOL (Parallels Secure Workspace) |
| Browser-first, app streaming, specialized VDI & gateways | 10 | 7 active; 1 EOL (HP Anyware, new sales ended May 2026); 1 bankrupt (Cloudalize, Feb 2024); 1 dormant (Project Myrtille) |
| Retired / retiring / withdrawn legacy entries | 7 | AVD Classic, Azure RemoteApp, Horizon Cloud first-gen (EOL Jan 2025 / shutdown Jan 2026), NetApp Spot PC, Ericom Connect, Azure Lab Services (retiring Jun 2027), Microsoft Dev Box (retiring Sep 2028) |
| Adjacent boundary products | 4 | Windows 365, Windows Server RDS on Azure IaaS, Venn (Blue Border), Stratodesk NoTouch OS (acquired by IGEL) |
| **Total cataloged** | **61** | **44 active · 1 preview · 1 transitioning · 3 maintenance · 1 dormant · 4 retiring/EOL · 6 retired/bankrupt · 1 withdrawn** |

- **Markdown catalog (all 61 rows):** [`avd-ops/avd-assess/benchmarks/deployment-landscape.md`](https://github.com/avd-ops/avd-assess/blob/main/benchmarks/deployment-landscape.md)
- **JSON catalog:** [`avd-ops/avd-assess/benchmarks/deployment-landscape.json`](https://github.com/avd-ops/avd-assess/blob/main/benchmarks/deployment-landscape.json) (46 solutions eligible for future `avd-benchmark` coverage; 6 adapter-ready, 40 untested)
- **Disagree or spotted a change?** Open an issue or PR in [`avd-ops/avd-assess`](https://github.com/avd-ops/avd-assess/issues), or reach out via my [contact form](https://prignano.ai/contact).
