---
title: "AVD Deployment Landscape: Where We Are Today"
date: "2026-12-21"
summary: "Executive summary of the AVD deployment ecosystem, the FederalAVD v2 migration, where avd-ops fits after WEUC Amplify 2026, and the full 52-solution matrix — with a link to the full whitepaper."
repos: ["avd-ops", "avd-landing-zone", "avd-current-state", "avd-benchmark", "avd-assess"]
tags: ["architecture", "ecosystem", "federalavd", "executive-summary"]
---

Ask ten virtual desktop engineers how they deploy Azure Virtual Desktop (AVD) today and you will get ten different answers—and most of them are reasonable.

It helps to remember how quickly we got here. For years, virtual desktops meant on-premises Remote Desktop Services (RDS) and traditional VDI stacks—most commonly Citrix or VMware Horizon—running on customer-owned hypervisors, brokers, gateways, and storage arrays. Microsoft took an early swing at hosted application delivery with **Azure RemoteApp** (retired in 2017), while **Amazon WorkSpaces** and **Amazon AppStream 2.0** were the original trendsetters and early market leaders that actually made cloud VDI and managed app streaming a real, mainstream category long before Windows Virtual Desktop (WVD) or AVD was even an idea.

When Microsoft later introduced Windows Virtual Desktop—now Azure Virtual Desktop—and bundled AVD entitlements and multi-session Windows into common Microsoft 365 licenses, the economics of virtual desktops tilted heavily toward Azure. Standing up the core service no longer requires justifying a separate broker license from day one, and a massive ecosystem grew around that baseline.

> **Read the full whitepaper:** This post is the executive summary and reference matrix. For the full 1995–2026 virtual desktop timeline, vendor-by-vendor analysis, technical breakdown of the `Azure/FederalAVD` v2 migration, retired/adjacent boundaries, and the five structural gaps still open across the ecosystem, read the **[full whitepaper: AVD Deployment Landscape: Where We Are Today](https://github.com/avd-ops/avd-ops/blob/main/docs/whitepapers/avd-deployment-landscape.md)**.
>
> **Neutrality note:** Third-party product names and trademarks belong to their respective owners and appear here for neutral technical identification only, with no endorsement, affiliation, support, or SLA implied. Disagree with anything written here, think I missed an active vendor, or spotted a status change? Open an issue on [GitHub](https://github.com/avd-ops/avd-ops/issues)—or, if you aren't on GitHub, reach out directly through my [contact form](https://prignano.ai/contact).

## The short version: five tiers, three big takeaways

Most active AVD deployment choices fall into five architectural tiers:

| Tier | Who owns the control plane | Typical licensing model | Common fit |
| --- | --- | --- | --- |
| **1. Microsoft native** | Microsoft (native AVD ARM) | Included in eligible M365 / Windows licenses; pay Azure compute & storage | Teams with Azure/IaC skills and straightforward or PoC requirements |
| **2. Native-AVD management layers** | Microsoft (native AVD) + vendor automation in your tenant | Per-user/mo, concurrent-user/mo, flat per-tenant, or community free tier | Organizations and MSPs committed to native AVD, Windows 365, and Intune |
| **3. Enterprise VDI / DaaS & hybrid brokers** | Vendor control plane (or hybrid integration over AVD) | Vendor subscription + Azure infrastructure | Enterprises bridging on-prem VDI to Azure or needing non-RDP protocols |
| **4. Browser-first & specialized platforms** | Vendor DaaS / gateway or self-hosted HTML5 gateway | Turnkey SaaS seat, education pricing, or open-source | Higher ed, labs, browser-only apps, and CAD/VFX GPU workstations |
| **5. Open-source & community IaC accelerators** | Microsoft (native AVD ARM), run via pipelines or Cloud Shell | Free / open-source (MIT / Apache-2.0); pay Azure consumption | Regulated, sovereign, platform-engineering, and research teams |

Three practical takeaways stand out right now:

- **The Azure Portal still isn't the easy button:** People often treat the portal as the fast starting point, but honestly the portal experience sucks. If you don't already know all the prerequisites—networking and DNS, identity join, RBAC, FSLogix storage auth, Conditional Access, and resource providers—deploying AVD on your own through portal wizards is genuinely hard and frustrating, and ClickOps falls apart fast after pool one. That said, native **Automated Host Pools** (Session Host Configuration and Dynamic Autoscaling, **GA June 2026** for Commercial pooled pools) and **AVD Hybrid** (**GA September 2026** on Azure Local / Windows Server 2025 via Arc) significantly raised the ceiling on what native AVD can manage once the foundation is wired properly.
- **`Azure/FederalAVD` is becoming AVD Accelerator v2:** Microsoft's [`Azure/avdaccelerator#877`](https://github.com/Azure/avdaccelerator/issues/877) plan freezes the legacy monolithic release and imports [`Azure/FederalAVD`](https://github.com/Azure/FederalAVD)'s modular deployment engine as the next major generation—no brittle universal parameter translator, four clouds (Commercial, Government, Secret, Top Secret), five identity models, nine independent add-ons, and candid documentation about what is and isn't turned on by default.
- **Why `avd-ops` pivoted away from competing IaC:** In summer 2026 I built [`avd-landing-zone`](../docs/repos/avd-landing-zone.html) from first principles as an IaC, cloud-native deployment solution—and took it onstage for my **WEUC Amplify 2026** session, ***"AVD: From Zero to Desktop in 30 Minutes or Less"*** (it worked!). Those real runs also taught a humbling lesson: day-one deployment is already well served. In December 2026 ([ADR 0051](../docs/decisions/0051-federalavd-alignment-chaining-and-universal-documentation.html), [ADR 0052](../docs/decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.html), [ADR 0053](../docs/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.html)), we adopted `Azure/FederalAVD` as the default reference deployer via contracts, moved `avd-landing-zone` core Bicep to maintenance mode (keeping its non-Azure `planes/` overlays), retired `avd-hcl` read-only, and recentered on deployment-agnostic measurement ([`avd-current-state`](../docs/repos/avd-current-state.html)), open standards ([`avd-assess`](../docs/repos/avd-assess.html)), dual-ended benchmarking ([`avd-benchmark`](../docs/repos/avd-benchmark.html)), and early human-gated day-2 automation.

## The 52-solution AVD deployment landscape matrix

This table catalogs **52 deployment solutions, management layers, brokers, gateways, accelerators, and notable boundary products** as of December 2026, with category and development status.

| Solution | Category | Dev status (Dec 2026) | Control plane & notes |
| --- | --- | --- | --- |
| Azure Portal & Quickstart (Standard Host Pools) | Microsoft native | Active (GA) | Native AVD ARM; customer/tooling owns VM lifecycle; rough portal UX if you don't already know the prerequisites |
| AVD Automated Host Pools (Session Host Configuration & Dynamic Autoscale) | Microsoft native | Active (GA Jun 2026; Commercial pooled) | Native AVD ARM manages VM lifecycle, rolling updates, and create/delete scaling; preview API/PS parity continues evolving |
| AVD Hybrid (Azure Local & Windows Server 2025 via Azure Arc) | Microsoft native | Active (GA Sep 2026; Gov/China preview) | Azure control plane with on-prem/edge session hosts; SHC not supported on Azure Local |
| AVD on Azure Extended Zones | Microsoft native | Active (GA) | Native AVD ARM in metro/edge zones for low latency or residency |
| Azure PowerShell (`Az.DesktopVirtualization`) & Azure CLI | Microsoft native | Active (GA; SHC cmdlets preview) | First-party CLI/scripting surface over native AVD ARM |
| Azure Verified Modules (AVM — Bicep & Terraform) | Microsoft native IaC | Active (GA) | Standardized Well-Architected Bicep and Terraform resource/pattern modules |
| Custom ARM / Bicep / Terraform / OpenTofu (`azurerm` + `azapi`) | Microsoft native IaC | Active | Direct declarative templates over native AVD ARM; full customer ownership |
| `Azure/FederalAVD` (incoming AVD Accelerator v2 engine) | Open-source accelerator | Active (MIT; active daily/weekly commits) | Modular Commercial/Gov/Secret/Top Secret engine migrating into `Azure/avdaccelerator` |
| `Azure/avdaccelerator` (AVD Landing Zone Accelerator v1) | Open-source accelerator | Transitioning (freezing v1 to legacy per `#877`) | Legacy monolithic release being preserved as next-gen imports `FederalAVD` |
| `Azure/RDS-Templates` | Open-source accelerator | Maintenance / Legacy | Servicing PRs only; superseded by AVM and Accelerator for new builds |
| `avd-ops/avd-landing-zone` | Open-source accelerator | Maintenance (core Bicep) / Active (`planes/` overlays) | Cloud-native Bicep in maintenance mode; portal and non-Azure control-plane overlays active |
| `avd-ops/avd-hcl` | Open-source accelerator | Retired (read-only) | History preserved; no OpenTofu port planned—use AVM or `FederalAVD` |
| `WVDAdmin` (Marcel Meurer / ITProCloud) | Community tool | Active | Native Windows GUI utility for direct AVD provisioning and golden image workflows |
| `Az.Avd` (`srozemuller/AzAvd`) | Community tool | Maintained (low-cadence; last commit Dec 2025) | Community PowerShell automation module wrapping AVD workflows |
| Nerdio Manager for Enterprise & Nerdio Manager for MSP | Native-AVD management | Active | Native AVD, Windows 365, and Intune automation inside customer subscriptions |
| Hydra for AVD (Login VSI, formerly ITProCloud) | Native-AVD management | Active (Hydra 3.0, Nov 2026; AVD Hybrid preview) | Lean web plane for AVD, Windows 365, and hybrid hosts; free community tier and concurrent licensing |
| Atlas AVD | Native-AVD management | Active | Flat per-tenant pricing, image staging/rollbacks, and independent autoscaling inside customer tenants |
| Tehama Manager for AVD (v3.0) | Native-AVD management | Active | Turnkey Marketplace AVD environments with perimeter governance, Entra ID, and Intune integration |
| MyCloudIT | Native-AVD management | Active | Multi-tenant AVD and RDS deployment, cost tracking, and operational automation |
| Flexxible (FlexxDesktop / FlexxClient) | Native-AVD management | Active | Digital workspace automation, provisioning, and DEX telemetry for AVD |
| TruGrid (SecureRDP) | Native-AVD management / access | Active | Zero-trust MFA access and simplified AD/gateway setup in front of Azure multi-session VMs |
| Citrix DaaS on Microsoft Azure | Enterprise VDI / DaaS | Active | Vendor control plane (MCS/PVS) and HDX protocol; Microsoft-approved multi-session integration |
| Omnissa Horizon Cloud Service – next-gen on Microsoft Azure | Enterprise VDI / DaaS | Active | Spun out from Broadcom; Blast Extreme, App Volumes, and hybrid Horizon bridging on Azure |
| Parallels RAS (Remote Application Server) | Enterprise VDI / DaaS | Active | Integrates with native AVD or runs its own RAS delivery plane with concurrent licensing |
| Parallels Secure Workspace (formerly Awingu) | Enterprise VDI / workspace | Active (acquired by Alludo 2022; rebranded 2023) | Browser-based unified workspace and secure remote access complementing Parallels RAS |
| Workspot (Enterprise Desktop Cloud) | Enterprise DaaS | Active | Cloud-native multi-region SaaS control plane orchestrating pooled, persistent, and GPU Azure desktops |
| Dizzion Frame (formerly Nutanix Frame) | Enterprise DaaS | Active | Multi-cloud, browser-first DaaS control plane spanning Azure and other clouds |
| Leostream Remote Desktop Access Platform | Hybrid connection broker | Active (Azure Marketplace; v26.1) | Vendor-agnostic broker spanning Azure VMs, hybrid hypervisors, and physical workstations |
| UDS Enterprise / UDS Cloud on Azure (Virtual Cable) | Hybrid connection broker | Active | Multi-platform VDI broker with native Azure and AVD integration |
| Accops (HyWorks / HySecure) | Enterprise VDI / ZTNA | Active | Digital workspace and ZTNA gateway suite supporting Azure-hosted apps and desktops |
| Inuvika (OVD Enterprise) | Enterprise VDI / app delivery | Active | Lighter-weight virtual app and desktop delivery platform supporting Azure workloads |
| Anunta (DesktopReady / EuVantage) | Managed DaaS | Active | Turnkey managed DaaS and AVD deployment/operations platform built on Azure |
| dinCloud (ATSG) | Managed DaaS | Active | Managed cloud desktop and workspace delivery integrated into ATSG's portfolio |
| V2 Cloud | Turnkey DaaS | Active | Turnkey SMB/MSP cloud desktops (Windows and Ubuntu Linux) with automated VM management |
| Apporto | Browser-first DaaS | Active | Fully managed, zero-client HTML5 cloud workspaces and virtual labs |
| Cameyo (by Google) | App streaming (VAD) | Active | Cloud-native Windows app publishing directly to HTML5 browsers and ChromeOS from Azure |
| HP Anyware (formerly Teradici) | Specialized workstation VDI | Active | PCoIP streaming for GPU-heavy CAD/VFX/media workstations on Azure VMs (alternative to native AVD) |
| Cloudalize | Specialized GPU DaaS | Active (GPU cloud / edge aligned) | GPU-powered cloud workstations for CAD, BIM, and 3D rendering |
| Thinfinity Workspace / VDI (Cybele Software) | Browser-first / VDI | Active | Clientless HTML5 remote access and multi-cloud VDI alternative |
| GO-Global (GraphOn) | App publishing | Active | Alternative Windows app publishing platform without full native RDS/AVD session layers |
| TSplus Remote Access | App publishing / web access | Active (UI refresh late 2026) | Lightweight remote access and HTML5 app publishing for Windows hosts |
| Kasm Workspaces | Browser isolation / workspace | Active | Container-streaming and DLP/isolation layer that can front-end AVD and Windows 365 |
| Apache Guacamole | Open-source HTML5 gateway | Active (Apache-2.0) | Actively maintained clientless HTML5 gateway for RDP, SSH, and VNC |
| Project Myrtille (`cedrozor/myrtille`) | Open-source HTML5 gateway | Dormant / Unmaintained (last commit Jul 2021) | Reference open-source HTML5/WebSocket RDP gateway; no recent upstream commits |
| Azure Virtual Desktop (Classic / WVD v1) | Microsoft native (legacy) | Retired (Sep 30, 2026) | Original non-ARM AVD control plane; superseded by ARM-based AVD |
| Azure RemoteApp | Microsoft native (legacy) | Retired (Aug 31, 2017) | Early Microsoft hosted RemoteApp service; predecessor era to WVD/AVD |
| Azure Lab Services | Microsoft native (adjacent) | Retiring (Jun 28, 2027) | Managed classroom/training labs; Microsoft directs adopters to AVD or Windows 365 |
| NetApp Spot PC (formerly CloudJumper / NetApp VDS) | Native-AVD management (legacy) | Retired (Feb 2023) | Discontinued prior to Flexera's 2025 Spot FinOps acquisition |
| Ericom Connect / AccessNow | Enterprise VDI / gateway | Withdrawn / EOL | Virtualization suite withdrawn from sale; vendor pivoted to Zero Trust / RBI |
| Windows 365 | Adjacent (Microsoft Cloud PC SaaS) | Active (GA) | Fixed-price managed Cloud PCs; distinct service from AVD host pools |
| Venn (Blue Border) | Adjacent (local secure enclave) | Active | Local endpoint app isolation alternative to hosting remote Azure VDI desktops |
| Stratodesk NoTouch OS (acquired by IGEL, May 2025) | Adjacent (endpoint OS) | Acquired / Active under IGEL | Hardware-agnostic Linux endpoint OS supporting AVD and Windows 365 clients |

This matrix is maintained going forward as a versioned, schema-validated catalog in [`avd-assess`](../docs/repos/avd-assess.html) (`benchmarks/deployment-landscape.yaml` / `benchmarks/deployment-landscape.md`, schema `avd-deployment-landscape/v1`), tracking each solution's development status alongside its [`avd-benchmark`](../docs/repos/avd-benchmark.html) eligibility, adapter mapping, and empirical test status—with the long-term goal of benchmarking as many eligible platforms as we can over time.

## Read the full whitepaper & get in touch

- **Full whitepaper:** [AVD Deployment Landscape: Where We Are Today](https://github.com/avd-ops/avd-ops/blob/main/docs/whitepapers/avd-deployment-landscape.md) — five-era history and full 1995–2026 timeline, vendor-by-vendor notes, retired/adjacent boundaries, the six-step `Azure/FederalAVD` v2 engine migration breakdown, and the five structural gaps remaining across the ecosystem (with a brief note on where `avd-ops` fits).
- **Disagree, spot a gap, or see a status change?** Open an issue or PR in [`avd-ops/avd-assess`](https://github.com/avd-ops/avd-assess/issues)—or, if you aren't on GitHub, send me a note directly through my [contact form](https://prignano.ai/contact).
