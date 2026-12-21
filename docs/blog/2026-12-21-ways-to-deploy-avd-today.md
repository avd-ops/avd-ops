---
title: "Every way to deploy Azure Virtual Desktop today — and where avd-ops fits"
date: "2026-12-21"
summary: "A neutral field guide to every active Azure Virtual Desktop deployment option, the FederalAVD v2 engine migration for AVD Accelerator, and how avd-ops shifted from building a landing zone to deployment-agnostic measurement and governed automation."
repos: ["avd-ops", "avd-landing-zone", "avd-current-state", "avd-benchmark", "avd-assess"]
tags: ["architecture", "ecosystem", "federalavd", "deep-dive"]
---

Ask ten virtual desktop engineers how they deploy Azure Virtual Desktop (AVD) today and you will get ten different answers—and most of them are reasonable.

It helps to remember how quickly we got here. For years, virtual desktops meant on-premises Remote Desktop Services (RDS) and traditional VDI stacks—most commonly Citrix or VMware Horizon—running on customer-owned hypervisors, brokers, gateways, and storage arrays. Microsoft took an early swing at hosted application delivery with **Azure RemoteApp** (retired in 2017), while **Amazon WorkSpaces** and **Amazon AppStream 2.0** were the original trendsetters and early market leaders that actually made cloud VDI and managed app streaming a real, mainstream category long before Windows Virtual Desktop (WVD) or AVD was even an idea.

When Microsoft later introduced Windows Virtual Desktop—now Azure Virtual Desktop—and bundled AVD entitlements and multi-session Windows into common Microsoft 365 licenses, the economics of virtual desktops tilted heavily toward Azure. Standing up the core service no longer requires justifying a separate broker license from day one. What grew around that baseline is a remarkably wide ecosystem: you can click through the Azure Portal, wrap native AVD in a commercial management layer, bring a full third-party VDI control plane onto Azure virtual machines, stream apps straight to a browser, or run open-source Infrastructure as Code.

This post is a practical map of **every active way to deploy AVD in late 2026**, followed by a closer look at the **`Azure/FederalAVD` v2 engine migration** now underway for Microsoft's `Azure/avdaccelerator`, and an honest, low-ego update on where **`avd-ops`** started this summer, why its direction shifted in December, and what it actually brings to the table.

> **Neutrality note:** Third-party product names and trademarks belong to their respective owners and appear here for neutral technical identification only. Nothing in this article implies endorsement, affiliation, support, or any SLA for any vendor—nor for `avd-ops`, which is a personal, MIT-licensed community research project provided as is. If an active vendor or platform was missed or recently changed status, please open an issue on [GitHub](https://github.com/avd-ops/avd-ops/issues) so we can keep the map accurate.

## The five ways to deploy AVD today

Most active deployment choices fall into five architectural tiers. The right pick usually depends on who should own the control plane, how much day-2 automation you want to buy versus build, and whether you already run legacy VDI on-premises.

| Tier | Who owns the control plane | Typical licensing model | Primary strength | Common fit |
| --- | --- | --- | --- | --- |
| **1. Microsoft native** | Microsoft (native AVD ARM) | Included in eligible M365 / Windows licenses; pay Azure compute & storage | Lowest licensing overhead and direct access to new Azure features | Teams with Azure/IaC skills and straightforward or PoC requirements |
| **2. Native-AVD management layers** | Microsoft (native AVD) + vendor automation inside your tenant | Per-user/mo, concurrent-user/mo, flat per-tenant, or community free tier | GUI-driven image pipelines, advanced autoscale, and cost governance without replacing AVD | Organizations and MSPs committed to native AVD, Windows 365, and Intune |
| **3. Enterprise VDI / DaaS control planes & brokers** | Vendor control plane (or hybrid integration over AVD) | Vendor subscription per user/concurrent seat + Azure infrastructure | Mature protocols, hybrid on-prem + cloud parity, granular policy and broker breadth | Large enterprises migrating slowly from on-prem VDI or needing non-RDP protocols |
| **4. Browser-first & specialized platforms** | Vendor DaaS / gateway or self-hosted HTML5 gateway | Turnkey SaaS seat, lab/education pricing, or open-source | Zero-client browser access, app-only streaming, or high-end GPU workstation streaming | Higher education, labs, browser-only app delivery, and CAD/VFX engineering |
| **5. Open-source & community IaC accelerators** | Microsoft (native AVD ARM), deployed via your pipelines or Cloud Shell | Free / open-source (typically MIT or Apache-2.0); pay Azure consumption | Repeatable code, peer-reviewed baselines, zero vendor lock-in, air-gapped transferability | Regulated, sovereign, platform-engineering, and research teams comfortable with code |

### 1. Microsoft native (Portal, CLI, IaC, and Automated Host Pools)

Every native AVD environment runs on `Microsoft.DesktopVirtualization` resources in Azure Resource Manager (ARM). Microsoft gives you several ways to create and maintain them directly:

- **Azure Portal and Quickstart:** Still the fastest path for a first proof of concept or learning exercise. It gets hard to keep consistent across multiple pools, regions, or environments unless you pair it with disciplined standards.
- **PowerShell, Azure CLI, and raw IaC:** Direct automation through `Az.DesktopVirtualization`, Azure CLI, ARM/Bicep, or Terraform/OpenTofu (`azurerm` paired with `azapi` for newer API properties).
- **Azure Verified Modules (AVM):** Microsoft's standardized, Well-Architected module library for both Bicep and Terraform. If you are writing custom AVD IaC from scratch today, AVM is the baseline most teams build on rather than hand-authoring every resource definition.
- **Standard vs. Automated Host Pools (Session Host Configuration):** This is the biggest architectural fork inside native AVD right now:
  - *Standard host pools* leave VM lifecycle, patching, scaling (start/stop existing VMs), and image replacement to you or your tooling. They support both pooled and personal pools across Azure Commercial, Government, Secret, and Top Secret.
  - *Automated host pools* (`ManagementType = 'Automated'`) hand VM creation, native Session Host Update rollouts, and dynamic create/delete autoscaling to the AVD service via Session Host Configuration. Today that path is Azure Commercial only, pooled only, and relies on the preview `2025-11-01-preview` API—and critically, a host pool's management type is chosen at creation time and cannot be flipped later.
- **Beyond standard public regions:** Native AVD also runs on **Azure Local** (formerly Azure Stack HCI) for on-premises or edge session hosts, and **Azure Extended Zones** for metro-level latency or data-residency requirements. Note that Session Host Configuration is not currently supported on Azure Local.

### 2. Native-AVD management and automation platforms

These products do not replace the AVD control plane. They deploy and orchestrate native `Microsoft.DesktopVirtualization` resources inside your own Azure subscription—trading a software license for less custom scripting and faster day-2 operations:

- **Nerdio (Nerdio Manager for Enterprise and Nerdio Manager for MSP):** The widest-adopted GUI automation layer built specifically for Microsoft's native desktop stack (AVD, Windows 365, and Intune). Known for multi-trigger autoscaling, golden image management, scripted actions, FSLogix storage autoscaling, and MSP multi-tenancy inside the customer tenant.
- **Hydra for AVD (Login VSI, originally ITProCloud / Marcel Meurer):** Now actively developed under Login VSI following its acquisition of ITProCloud. Offers a lean web management plane covering AVD, Windows 365, and hybrid AVD session hosts (Azure Local / Arc), with both a free community edition and concurrent-user pricing. Marcel Meurer also continues to maintain **WVDAdmin**, a native Windows desktop tool popular with hands-on admins for rapid provisioning and golden image workflows.
- **Atlas AVD:** A newer AVD-native management platform aimed at MSPs and lean IT teams, differentiating around flat per-tenant pricing, built-in deployment checks, image staging and rollbacks, and an independent autoscaling engine running inside the customer's subscription.
- **Flexxible (FlexxDesktop / FlexxClient):** Focuses on digital workspace automation, provisioning, and operations for AVD alongside endpoint and user-experience telemetry.
- **TruGrid (SecureRDP):** Targets SMBs and MSPs looking to reduce AVD gateway, agent, and Active Directory setup friction with built-in zero-trust MFA connectivity in front of multi-session Windows VMs on Azure.

### 3. Enterprise VDI / DaaS control planes and hybrid brokers on Azure

These platforms bring an independent control plane, display protocol, or vendor-agnostic broker onto Azure infrastructure—either layering alongside AVD components or running directly over Azure VMs:

- **Citrix (Citrix DaaS on Microsoft Azure):** Approved by Microsoft to publish Windows 10/11 Enterprise multi-session on Azure through Citrix's control plane (MCS/PVS) and HDX protocol. Strong fit for large hybrid estates unifying on-premises and cloud desktops or handling demanding multimedia and constrained WAN links. Keep Microsoft's documented boundaries in mind when using a third-party control plane: control-plane support stays with the vendor, AVD per-user external access pricing does not apply to third-party platforms, and Intune multi-session support carries documented limitations compared to native AVD.
- **Omnissa (Horizon Cloud Service – next-gen on Microsoft Azure, formerly VMware Horizon):** Following its spin-out from Broadcom, Omnissa continues bridging traditional Horizon on-premises deployments and Azure-hosted desktops with Blast Extreme, App Volumes, and unified entitlement management.
- **Parallels (Parallels RAS):** Both integrates with native AVD and provides its own Remote Application Server delivery plane, offering concurrent licensing and a simpler operational footprint than larger enterprise VDI suites.
- **Workspot:** A cloud-native enterprise DaaS control plane built to orchestrate pooled, persistent, and GPU cloud desktops across Azure regions (and multi-cloud) with global placement and built-in observability.
- **Dizzion (Dizzion Frame):** A hypervisor-agnostic, browser-first cloud DaaS platform delivering Windows desktops and applications from Azure and other clouds, with managed offerings oriented toward regulated industries.
- **Leostream:** A vendor-agnostic connection broker and gateway for mixed estates combining Azure VMs/AVD, on-premises hypervisors, and physical workstations behind one broker.
- **Accops (HyWorks / HySecure):** Combines virtual desktop and app delivery on Azure with integrated MFA and zero-trust network access gateways.
- **Inuvika (OVD Enterprise):** A lighter-weight virtual app and desktop delivery platform supporting Azure-hosted workloads.
- **Anunta (DesktopReady / EuVantage):** Turnkey managed DaaS and AVD deployment and operations platform built on Azure.

### 4. Browser-first app delivery and specialized Azure desktop platforms

Not every team needs a full enterprise VDI broker or a traditional Windows desktop client:

- **Apporto:** Fully managed, browser-native cloud workspaces and virtual labs designed for zero-client HTML5 access, widely used in higher education and training environments.
- **Cameyo (by Google):** Specializes in Virtual App Delivery—publishing individual Windows applications directly into HTML5 browsers and ChromeOS from Azure without exposing a full desktop session.
- **HP Anyware (formerly Teradici):** Streams high-performance remote workstations over PCoIP on Azure GPU VMs for CAD, VFX, and media engineering workloads. It functions as an alternative Azure VDI protocol and broker rather than native AVD.
- **Project Myrtille:** An open-source, agentless HTML5/WebSocket remote desktop gateway for teams needing lightweight browser access directly to Windows hosts.

### 5. Open-source and community IaC accelerators

If your organization prefers readable, version-controlled infrastructure without adding a commercial management plane, the open-source ecosystem centers on:

- **Microsoft's accelerators:** `Azure/avdaccelerator` (now transitioning its next major generation) and **`Azure/FederalAVD`** (covered in detail in the next section).
- **Community modules and tooling:** AVM-based Bicep and Terraform/OpenTofu reference stacks, PowerShell modules such as `Az.Avd`, desktop utilities like `WVDAdmin`, and companion research toolkits like `avd-ops`.

### Boundary note: what is retired or adjacent

Two quick clarifications save a lot of confusion when reading older blog posts:

- **Retired or retiring:** **AVD Classic** (the original non-ARM Windows Virtual Desktop architecture) officially retired on **September 30, 2026**. **NetApp Spot PC** (formerly CloudJumper) was discontinued back in **February 2023**—Flexera's 2025 acquisition of Spot by NetApp covered FinOps tools, not Spot PC. **Azure Lab Services** is scheduled to retire on **June 28, 2027**, with Microsoft directing customers toward AVD or Windows 365.
- **Adjacent, not AVD deployers:** **Windows 365** is Microsoft's managed, fixed-price Cloud PC SaaS (separate from AVD host pools, though often managed in the same console). **App Attach partners** (Liquidware FlexApp, Numecent Cloudpager, Omnissa App Volumes), **DEX/monitoring and load-testing tools** (ControlUp, Liquidware Stratusphere, Goliath, Lakeside, Login Enterprise), and **endpoint OS vendors** (IGEL, ThinScale) complement AVD deployments rather than replacing the deployment engine itself.

## Spotlight: the `Azure/FederalAVD` v2 engine migration

The biggest shift in the open-source AVD deployment space right now is happening right inside Microsoft's own GitHub organization: **`Azure/avdaccelerator` is migrating its next major generation to the deployment engine from [`Azure/FederalAVD`](https://github.com/Azure/FederalAVD).**

The agreed public plan is tracked in [`Azure/avdaccelerator#877`](https://github.com/Azure/avdaccelerator/issues/877) and breaks into six straightforward steps:

1. **Freeze the legacy release** ([`#880`](https://github.com/Azure/avdaccelerator/issues/880)) — tag the untouched legacy commit, publish a pinned, runnable legacy release with integrity hashes and a maintenance branch, and keep only agreed temporary legacy URLs.
2. **Keep and adapt GitHub automation** (`#896`) — preserve useful CI, workflows, and repo governance before swapping the engine.
3. **Import the new deployment engine** ([`#881`](https://github.com/Azure/avdaccelerator/issues/881)) — bring `FederalAVD`'s modular Bicep/ARM modules, operational tools, tests, and examples into `avdaccelerator` intentionally *without* a universal old-parameter translator or automatic in-place upgrade path.
4. **Rebrand docs, forms, and examples** (`#888`) — align documentation as **Azure Virtual Desktop Accelerator** across Commercial, Government, Secret, and Top Secret (explicitly noting that China remains unvalidated and branding does not create new Microsoft support commitments).
5. **Validate the release** (`#898`) — run verification across retained scanners, Bicep/ARM sync, Pester, portal form contracts, and deployment scenarios.
6. **Publish and switch onboarding** (`#902`) — update public deployment links only after validation passes.

### Why this engine matters technically

Having spent time aligning with and reviewing `Azure/FederalAVD`, it is easy to see why it is replacing the older monolithic accelerator layout:

- **Modular, composable deployment sequence:** Networking, AVD Shared Services, Image Management, Image Build (baking custom images *without* depending on Azure VM Image Builder), Standard Host Pools, Automated Host Pools, and **nine independent operational add-ons** (AVD Alerts, standalone FSLogix Storage, Session Host Replacer, Storage Quota Manager, M365 Route Table Updater, Additional Session Hosts, Session Host Policy, Run Commands on VMs, and Update FSLogix Storage Key). Teams deploy only the pieces that do not already exist in their landing zone.
- **Built for four clouds and air-gapped reality:** Most core modules run across Azure Commercial, Azure US Government, Secret, and Top Secret. Template Spec portal forms and PowerShell/CLI paths work even in disconnected environments after file transfer, while the README is candid about where boundaries apply (for instance, Blue Button links are Commercial/Government only, and Automated Host Pools are Commercial-only on the preview API).
- **Five identity solutions and flexible profile storage:** Active Directory Domain Services, Microsoft Entra Domain Services, Entra Kerberos (Hybrid), Entra Kerberos (Cloud-Only), and Entra ID with storage keys—paired with Azure Files (including Provisioned v2 and sharding) or Azure NetApp Files, plus FSLogix Profile, Profile + Office, and Cloud Cache modes, optional CMK, Private Link, and opt-in customer STIG artifacts.
- **Refreshing honesty about defaults:** Controls are documented as conditional rather than magically on. For example, the repository explicitly points out that its AVD Insights configuration does *not* collect the Windows Security event log and that teams with audit requirements need a supplemental DCR or SIEM agent.

For a huge share of organizations that want open, MIT-licensed, Microsoft-adjacent IaC without paying for a third-party control plane, this migration makes **AVD Accelerator v2 / `FederalAVD`** a very compelling default starting point.

## Where `avd-ops` fits: summer landing zone work, current direction, and what we bring

If you have followed [`avd-ops`](../story.html) since it started in June 2026, you might wonder why a project that began by building an AVD landing zone is writing a love letter to `Azure/FederalAVD` and cataloguing every commercial vendor.

The short version is simple: real runs humble you fast.

### Summer 2026: an IaC, cloud-native landing zone built from first principles

After years in RDS, Citrix, Amazon WorkSpaces, and AVD going back to the WVD days, I started `avd-ops` on my own time in June 2026 to answer a personal itch: *what does an Infrastructure-as-Code, cloud-native AVD landing zone look like when you build it from first principles—readable, near-zero management overhead, and still approachable for VDI admins who don't live in a terminal?*

That summer work produced two main deployment repositories:

- **[`avd-landing-zone`](../docs/repos/avd-landing-zone.html):** An opinionated, cloud-native Bicep deployment solution built from first principles—Entra ID-joined, Intune-managed, Entra Kerberos with no storage keys, Private Link by default, a browser-based deployment portal with topology diagrams and cost estimation, sandbox budget/teardown safety harnesses, and five control-plane overlays across Entra ID, Intune, Microsoft 365, Azure, and Power Platform.
- **[`avd-hcl`](../docs/repos/avd-hcl.html):** An early HCL reference path exploring how the same patterns would translate for Terraform-oriented teams.

The capstone test of that summer build was my **WEUC Amplify 2026** session, ***"AVD: From Zero to Desktop in 30 Minutes or Less."*** I took it onstage to see whether a first-principles, IaC cloud-native landing zone could actually stand up from scratch to a working desktop inside half an hour—and it worked.

Every real run that broke something along the way turned into a public lesson and a guard test. That work proved the point—`avd-landing-zone` and `avd-current-state` worked on real lab deployments—and it also surfaced a quiet, humbling truth: **day-one deployment is already a pretty well-solved problem.** Between native AVD, Nerdio, Hydra, Atlas, Citrix, Omnissa, Parallels, AVM, and now `FederalAVD` becoming AVD Accelerator v2, the world does not urgently need one more personal Bicep landing zone competing for attention.

### The December 2026 course correction

Instead of doubling down on competing IaC, we wrote down a deliberate reset across three public architecture decision records ([ADR 0051](../docs/decisions/0051-federalavd-alignment-chaining-and-universal-documentation.html), [ADR 0052](../docs/decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.html), and [ADR 0053](../docs/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.html)):

- **Adopt `Azure/FederalAVD` as the default reference deployer** via clean, zero-coupling contracts (`federalavd-handoff/v1`, `C11`, `C25`), and contribute small, repository-scoped fixes upstream rather than re-implementing AD DS, Azure NetApp Files, CMK-HSM, or air-gapped transfer bundles.
- **Move `avd-landing-zone` core Bicep into maintenance mode** (bug fixes, security fixes, and demo parity only), while keeping its browser portal, sandbox spend/teardown guardrails, and non-Azure `planes/` overlays available through contract handoffs.
- **Retire `avd-hcl` read-only** with history preserved and no OpenTofu port planned—pointing HCL adopters directly to upstream Azure Verified Modules or `FederalAVD`.

### What `avd-ops` actually brings to the table

To be crystal clear: `avd-ops` is **not** trying to replace Nerdio, Citrix, Omnissa, Hydra, Atlas, or `Azure/FederalAVD`. It is a small, MIT-licensed community research project—built through AI pair programming with every change reviewed and merged by a human—focused on the quieter gap *around* any deployer: **deployment-agnostic measurement, validation, estate memory, and human-gated day-2 automation.**

Here is what that looks like in practice:

- **Read-only estate discovery, documentation, and drift ([`avd-current-state`](../docs/repos/avd-current-state.html)):** Strict `Reader`-only inventory, validation, human-readable reports, redacted `C11` facts (keeping tenant IDs, subscription IDs, hostnames, and secrets out of shared outputs), and drift baselines. Built to observe `FederalAVD`, brownfield, `avd-landing-zone`, and eventually vendor-managed estates without needing vendor control-plane credentials.
- **Open, citation-backed standards ([`avd-assess`](../docs/repos/avd-assess.html)):** Shared contracts and assessment checks where claims link back to pinned upstream docs (`ref:`), measured lab observations (`obs:`), or explicit gaps (`gap:`) anyone can inspect and dispute.
- **Empirical benchmarking and client checks ([`avd-benchmark`](../docs/repos/avd-benchmark.html) and [`avd-linecheck`](../docs/repos/avd-linecheck.html)):** A correlated, dual-ended host and storage benchmark harness aligned with `FederalAVD`'s four clouds and air-gapped packaging (via `ExternalAttach`, gated behind written cost estimates and explicit approval before any paid run), paired with a zero-install browser network check.
- **Non-Azure control-plane overlays ([`avd-landing-zone/planes/`](../docs/repos/avd-landing-zone.html)):** Because a working AVD estate never ends inside Azure Resource Manager—Entra ID, Intune, Microsoft 365, Power Platform, and deterministic L1 security containment still need clear guardrails around whatever deployed the VMs.
- **Triage, estate memory, and human-gated automation ([`avd-remediate`](../docs/repos/avd-remediate.html), [`avd-second-brain`](../docs/repos/avd-second-brain.html), and [`avd-swarm`](../docs/repos/avd-swarm.html)):** Guided host diagnostics, a structured record of what past deployments taught, and an early L0–L3 oversight experiment where agents can investigate and propose remediation while humans hold the approval gate and kill switch.

### Keeping the maturity labels honest

Just as important as what we are building is being straight about what is ready today versus what is still experimental:

- **Proven on real lab runs:** `avd-current-state` (read-only discovery and validation) and the original cloud-native `avd-landing-zone` path.
- **Active, still earning proof:** `avd-benchmark`'s first live `ExternalAttach` empirical corpus runs (locking hardcoded fixtures strictly to offline mode) and expanding `avd-current-state` for any-estate / vendor-fingerprinted discovery.
- **Early thin-loop work:** Reconciling estate memory in `avd-second-brain`, decoupling `avd-remediate`'s remediation bridge from `avd-landing-zone`, and proving one live end-to-end fault → diagnose → human-gated action → kill-switch → re-measure drill in `avd-swarm`.

None of it is for production, none of it carries a warranty, and all of it stays open under MIT.

## Closing thought

If you are choosing how to deploy AVD in late 2026, you are in a good spot: pick the deployment layer that matches your team's skills, compliance boundary, and appetite for building versus buying—whether that is a commercial platform like Nerdio, Hydra, Atlas, Citrix, Omnissa, or Parallels, a specialized browser/workstation tool, or open-source IaC via `Azure/FederalAVD` as it becomes AVD Accelerator v2.

And if you ever want an open, read-only second pair of eyes to document what is deployed, benchmark how it actually performs, track drift, or experiment carefully with human-gated automation—we would genuinely welcome you to kick the tires on [`avd-ops`](https://github.com/avd-ops), open an issue where we got something wrong, or fork whatever is useful.
