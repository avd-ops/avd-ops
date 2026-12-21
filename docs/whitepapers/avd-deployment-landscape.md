# AVD Deployment Landscape: Where We Are Today

- **Version:** 1.0
- **Date:** 2026-12-21
- **Author:** Nick Prignano
- **Companion catalog:** [`avd-ops/avd-assess`](https://github.com/avd-ops/avd-assess/blob/main/benchmarks/deployment-landscape.md) (schema `avd-deployment-landscape/v1`)
- **Executive summary blog post:** [AVD Deployment Landscape: Where We Are Today](https://avd-ops.dev/blog/2026-12-21-avd-deployment-landscape.html)

> **Neutrality & research notice:** Community research paper, provided as is under MIT with no warranty and not for production. Not affiliated with, endorsed by, or supported by the author's employer, Liquidware, ServiceNow, or Microsoft. Third-party product names and trademarks belong to their respective owners and appear here for neutral technical identification only, with no endorsement, affiliation, support, or SLA implied. If you disagree with anything written here, think an active vendor was missed, or spotted a status change, open an issue on [GitHub](https://github.com/avd-ops/avd-ops/issues)—or, if you aren't on GitHub, reach out directly through my [contact form](https://prignano.ai/contact).

## Contents

1. [From on-premises VDI to AVD: history and complete timeline (1995–2026)](#from-on-premises-vdi-to-avd-history-and-complete-timeline-19952026)
2. [The five ways to deploy AVD today](#the-five-ways-to-deploy-avd-today)
   - [1. Microsoft native (Portal, CLI, IaC, and Automated Host Pools)](#1-microsoft-native-portal-cli-iac-and-automated-host-pools)
   - [2. Native-AVD management and automation platforms](#2-native-avd-management-and-automation-platforms)
   - [3. Enterprise VDI / DaaS control planes and hybrid brokers on Azure](#3-enterprise-vdi--daas-control-planes-and-hybrid-brokers-on-azure)
   - [4. Browser-first app delivery and specialized Azure desktop platforms](#4-browser-first-app-delivery-and-specialized-azure-desktop-platforms)
   - [5. Open-source and community IaC accelerators](#5-open-source-and-community-iac-accelerators)
   - [Boundary note: what is retired or adjacent](#boundary-note-what-is-retired-or-adjacent)
3. [Exhaustive AVD deployment & ecosystem matrix (52 entries)](#exhaustive-avd-deployment--ecosystem-matrix)
4. [Spotlight: the `Azure/FederalAVD` v2 engine migration](#spotlight-the-azurefederalavd-v2-engine-migration)
5. [Where `avd-ops` fits: summer landing zone work, current direction, and what we bring](#where-avd-ops-fits-summer-landing-zone-work-current-direction-and-what-we-bring)
6. [Closing thought](#closing-thought)

## From on-premises VDI to AVD: history and complete timeline (1995–2026)

Ask ten virtual desktop engineers how they deploy Azure Virtual Desktop (AVD) today and you will get ten different answers—and most of them are reasonable. To understand why the late-2026 ecosystem looks the way it does, it helps to trace the five eras that got us here.

### Era 1: Server-based computing and on-premises VDI (1995–2012)

Modern remote Windows desktops started in the mid-1990s with **Citrix WinFrame** (1995), which extended Windows NT 3.51 via MultiWin so multiple users could share one server OS. Microsoft brought multi-user Windows natively into the mainstream with **Windows NT 4.0 Terminal Server Edition** (1998) and the early Remote Desktop Protocol (RDP). A decade later, **VMware View 3.0** (2008) helped formalize VM-based VDI alongside Citrix XenDesktop, and Windows Server 2008 R2 rebranded Terminal Services to **Remote Desktop Services (RDS)** (2009).

For years, that meant the same heavy on-premises operating model: customer-owned hypervisors, brokers, gateways, license servers, SANs, and hardware sized for peak Monday-morning logon storms. Every layer was predictable only after you had lived through enough slow logons and storage bottlenecks to tune it yourself.

### Era 2: Early cloud VDI pioneers and first experiments (2013–2017)

When cloud infrastructure matured, the first real break from on-premises VDI did not come from Microsoft—it came from AWS. **Amazon WorkSpaces** (announced November 2013, generally available March 2014) and **Amazon AppStream 2.0** (generally available December 2016) were the original trendsetters and early market leaders that proved cloud-hosted DaaS and managed application streaming could work as mainstream enterprise services long before Windows Virtual Desktop or AVD was even an idea.

Microsoft took an early swing at hosted application delivery with **Azure RemoteApp** (launched December 2014), then announced its retirement in August 2016 and shut it down on August 31 / September 1, 2017, initially leaning on partner platforms such as **Citrix Cloud** (2015–2016) and **VMware Horizon Cloud on Microsoft Azure** (2017) while regrouping on a deeper native architecture.

### Era 3: Windows Virtual Desktop, FSLogix, and the economic tilt to Azure (2018–2021)

Everything shifted in late 2018. Microsoft announced **Windows Virtual Desktop (WVD)** in September 2018 and acquired **FSLogix** in November 2018—solving the single biggest practical blocker to non-persistent Windows desktops: fast roaming profiles and reliable Microsoft 365 caching. When WVD reached general availability on September 30, 2019, it introduced **Windows 10 Enterprise multi-session** exclusively on Azure, bundled access entitlements into common Microsoft 365 licenses, and tilted cloud VDI economics heavily toward Azure.

The Spring 2020 Update moved WVD onto **Azure Resource Manager (ARM)** just as remote work surged worldwide, accelerating demand for native management and cost-optimization layers—most notably **Nerdio Manager for Enterprise** (2020) and community tools like **WVDAdmin**. In June 2021 Microsoft renamed WVD to **Azure Virtual Desktop (AVD)**, followed by **Windows 365** GA (August 2021) and early **Windows 11 Enterprise multi-session** and Azure AD (now Entra ID) join support (October 2021).

### Era 4: Cloud-native maturation and industry consolidation (2022–2025)

Between 2022 and 2025, AVD matured away from mandatory on-premises Active Directory line of sight while the broader EUC market underwent massive consolidation. **Entra ID join** and Intune multi-session management matured into production (2022), **RDP Shortpath for public networks** began rolling out (September 2022), **Microsoft's Flexible Virtualization Benefit** (October 2022) relaxed general Windows hosting rules on third-party clouds while keeping Windows 10/11 Enterprise multi-session exclusive to Azure and Azure Local, and Microsoft shipped **AVD Landing Zone Accelerator** (`Azure/avdaccelerator`), **App Attach GA** (June 2024), **Windows App GA** (September 2024), and **RDP Multipath GA** (July 2025).

Over the same stretch, corporate ownership reshaped almost every legacy vendor around AVD: Citrix went private under Cloud Software Group (September 2022), NetApp discontinued **Spot PC** (February 2023), Broadcom acquired VMware (November 2023) before spinning out **Omnissa** (July 2024), **IGEL acquired Stratodesk** (May 2025), and **Login VSI acquired ITProCloud / Hydra** (2025)—all as **Windows 10 End of Support** (October 2025) triggered another wave of migrations.

### Era 5: Automated host management, sovereign IaC, and day-2 operations (2026)

In 2026 the platform crossed several major architectural milestones in quick succession: **RDP Shortpath over Private Link GA** (February 2026), **Entra Kerberos cloud-only for Azure Files GA** (May 2026), **Automated Host Pools (Session Host Configuration), Dynamic Autoscaling, and Ephemeral OS Disks GA** (June 2026), **AVD Hybrid GA** (September 2026), and the formal retirement of **AVD Classic** (September 30, 2026). On the open-source side, Microsoft published the six-step **`Azure/avdaccelerator#877`** migration plan to adopt **`Azure/FederalAVD`** as the next major accelerator generation (October 2026), **Hydra 3.0** landed (November 2026), and `avd-ops` traced its own arc from the summer 2026 first-principles IaC landing zone and **WEUC Amplify 2026** session to the December 2026 recentering around deployment-agnostic measurement, benchmarking, and governed automation.

Standing up the core AVD service no longer requires justifying a separate broker license from day one. What grew around that baseline is a remarkably wide ecosystem: you can fight through the Azure Portal, wrap native AVD in a commercial management layer, bring a full third-party VDI control plane onto Azure virtual machines, stream apps straight to a browser, or run open-source Infrastructure as Code.

### Complete virtual desktop & AVD timeline (1995–2026)

| Date | Milestone | Why it mattered |
| --- | --- | --- |
| **1995** | Citrix WinFrame released | MultiWin on Windows NT 3.51 proved multi-user Windows thin-client computing |
| **1998** | Windows NT 4.0 Terminal Server Edition | Brought native multi-user Windows and early RDP into the mainstream Microsoft stack |
| **2008** | VMware View 3.0 (evolution of VDM) | Formalized VM-based on-premises VDI alongside Citrix XenDesktop |
| **2009** | Windows Server 2008 R2 rebrands Terminal Services to **RDS** | Unified session-based desktops, RemoteApp, and VM-based VDI under one Windows role |
| **Nov 2013** | **Amazon WorkSpaces** announced | First major hyperscaler managed DaaS bet—put cloud VDI on the industry map |
| **Mar 2014** | **Amazon WorkSpaces** GA | Proved cloud-hosted virtual desktops could operate as a mainstream utility service |
| **Dec 2014** | **Azure RemoteApp** GA | Microsoft's first hosted RemoteApp service in Azure |
| **2015–2016** | Citrix Cloud early releases | Shifted traditional VDI broker control planes toward vendor-hosted SaaS |
| **Aug 2016** | Azure RemoteApp retirement announced | Signaled a reset of Microsoft's native cloud desktop strategy |
| **Dec 2016** | **Amazon AppStream 2.0** GA | Re-architected cloud app streaming; cemented AWS as early cloud VDI/streaming leader |
| **2017** | VMware Horizon Cloud on Microsoft Azure | Early third-party enterprise VDI control plane targeting Azure IaaS |
| **Sep 1, 2017** | **Azure RemoteApp** retired | Closed Microsoft's first hosted-app era ahead of a new native architecture |
| **Sep 2018** | **Windows Virtual Desktop (WVD)** announced | Introduced the vision of multi-session Windows 10 hosted natively in Azure |
| **Nov 2018** | Microsoft acquires **FSLogix** | Solved fast roaming profiles and M365 caching for non-persistent virtual desktops |
| **Mar 2019** | WVD public preview | First hands-on look at native WVD and Windows 10 Enterprise multi-session |
| **Sep 30, 2019** | **Windows Virtual Desktop (WVD)** GA | Bundled M365 access entitlements tilted cloud VDI economics sharply toward Azure |
| **Apr–Jul 2020** | WVD Spring 2020 Update (ARM migration) | Rebuilt WVD on Azure Resource Manager, RBAC, and modern portal/IaC APIs |
| **2020** | **Nerdio Manager for Enterprise** launched | Sparked the native-AVD management and automated cost-optimization category |
| **Jun 2021** | WVD renamed to **Azure Virtual Desktop (AVD)** | Aligned branding with broader Azure workloads and multi-use-case positioning |
| **Aug 2, 2021** | **Windows 365** GA | Launched fixed-price Cloud PC SaaS alongside usage-based AVD host pools |
| **Oct 2021** | Windows 11 multi-session & early Azure AD join | Opened the door to cloud-native session hosts without traditional AD DS |
| **Early–Mid 2022** | Entra ID join & Intune multi-session GA | Enabled domain-controller-free, modern-managed AVD deployments |
| **Sep 6, 2022** | **RDP Shortpath** (public networks) rollout | Improved UDP transport latency and resilience over public internet connections |
| **Sep 2022** | Citrix taken private (Cloud Software Group) | Reshaped enterprise VDI packaging, licensing, and partner strategy |
| **Oct 1, 2022** | **Flexible Virtualization Benefit** effective | Relaxed general Windows hosting rules while keeping multi-session exclusive to Azure / Azure Local |
| **Feb 2023** | **NetApp Spot PC** discontinued | Exited the managed AVD/Cloud PC category (prior to Flexera's 2025 FinOps acquisition) |
| **Oct–Nov 2023** | Alludo rebrands Awingu → **Parallels Secure Workspace**; Broadcom closes VMware acquisition | Triggered major portfolio shifts across browser access and enterprise VDI |
| **Jun 13, 2024** | **App Attach** GA | Modernized dynamic application delivery across AVD host pools |
| **Jul 2024** | **Omnissa** launches independently from Broadcom | Carved out Horizon and Workspace ONE as a focused EUC company |
| **Sep 2024** | **Windows App** GA | Unified Microsoft's client experience across AVD, Windows 365, and Dev Box |
| **May 2025** | **IGEL** acquires Stratodesk | Consolidated hardware-agnostic Linux endpoint OS options for AVD and Windows 365 |
| **Mid-2025** | **Login VSI** acquires ITProCloud (**Hydra**) | Backed lightweight AVD/W365 management and WVDAdmin tooling inside Login VSI |
| **Jul 2025** | **RDP Multipath** GA | Maintained multiple active transport paths for resilient AVD/W365 sessions |
| **Oct 2025** | Windows 10 End of Support | Drove a fresh wave of enterprise migrations to Windows 11 multi-session and AVD |
| **Feb 2026** | **RDP Shortpath over Private Link** GA | Extended high-performance UDP transport to private-link topologies |
| **May 2026** | **Entra Kerberos cloud-only** (Azure Files) GA | Broadened cloud-native SMB/FSLogix authentication without AD DS |
| **Jun 2026** | **Automated Host Pools (SHC), Dynamic Autoscale & Ephemeral OS Disks** GA | Native AVD took over pooled VM lifecycle, updates, and create/delete scaling (Commercial) |
| **Jun 2026** | `avd-ops` begins (`avd-landing-zone`) | Started building an IaC, cloud-native AVD landing zone from first principles |
| **Sep 2026** | **AVD Hybrid** GA (Commercial); **AVD Classic** retired (Sep 30) | Unified cloud control plane with on-prem/edge hosts and closed the non-ARM era |
| **Oct 2026** | **`Azure/avdaccelerator#877`** published | Six-step plan to freeze v1 and adopt `Azure/FederalAVD` as AVD Accelerator v2 |
| **Nov 2026** | **Hydra 3.0** announced (Microsoft Ignite) | Added Ask Hydra (via Microsoft Foundry) and AVD Hybrid preview support |
| **Dec 2026** | `avd-ops` ADRs 0051–0053 & `avd-assess` landscape catalog | Adopted `FederalAVD` via contracts; shifted focus to measurement, benchmarking, and governed day-2 automation |
| **Jun 28, 2027** | *Upcoming:* **Azure Lab Services** scheduled retirement | Microsoft directs lab/classroom adopters to AVD or Windows 365 |

This whitepaper is a practical map of **every active way to deploy AVD in late 2026**, followed by a closer look at the **`Azure/FederalAVD` v2 engine migration** now underway for Microsoft's `Azure/avdaccelerator`, and an honest, low-ego update on where **`avd-ops`** started this summer, why its direction shifted in December, and what it actually brings to the table.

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

- **Azure Portal and Quickstart:** People often call the portal the easy starting point, but honestly the portal experience sucks. If you don't already know all the prerequisites—networking and DNS, identity join, RBAC, FSLogix storage auth, Conditional Access, and resource providers—deploying AVD on your own through portal wizards can be genuinely hard and frustrating. Even once you fight your way to a working first pool, keeping multiple pools, regions, or environments consistent with ClickOps falls apart fast.
- **PowerShell, Azure CLI, and raw IaC:** Direct automation through `Az.DesktopVirtualization`, Azure CLI, ARM/Bicep, or Terraform/OpenTofu (`azurerm` paired with `azapi` for newer API properties).
- **Azure Verified Modules (AVM):** Microsoft's standardized, Well-Architected module library for both Bicep and Terraform. If you are writing custom AVD IaC from scratch today, AVM is the baseline most teams build on rather than hand-authoring every resource definition.
- **Standard vs. Automated Host Pools (Session Host Configuration):** This is the biggest architectural fork inside native AVD right now:
  - *Standard host pools* leave VM lifecycle, patching, scaling (start/stop existing VMs), and image replacement to you or your tooling. They support both pooled and personal pools across Azure Commercial, Government, Secret, and Top Secret.
  - *Automated host pools* (`ManagementType = 'Automated'`) hand VM creation, native Session Host Update rollouts, and dynamic create/delete autoscaling to the AVD service via Session Host Configuration. Automated host pools, Dynamic Autoscaling, and Ephemeral OS Disks reached **GA in June 2026** for pooled host pools in Azure Commercial (some API/PowerShell surfaces such as `2025-11-01-preview` and preview `Az.DesktopVirtualization` cmdlets continue evolving)—and critically, a host pool's management type is chosen at creation time and cannot be flipped later.
- **Beyond standard public regions:** **AVD Hybrid** (running session hosts on **Azure Local**, formerly Azure Stack HCI, and Windows Server 2025 via Azure Arc) reached **GA in September 2026** for Azure Commercial (Azure Government and China remain in preview, and Session Host Configuration is not currently supported on Azure Local). Native AVD also runs on **Azure Extended Zones** for metro-level latency or data-residency requirements.

### 2. Native-AVD management and automation platforms

These products do not replace the AVD control plane. They deploy and orchestrate native `Microsoft.DesktopVirtualization` resources inside your own Azure subscription—trading a software license for less custom scripting and faster day-2 operations:

- **Nerdio (Nerdio Manager for Enterprise and Nerdio Manager for MSP):** The widest-adopted GUI automation layer built specifically for Microsoft's native desktop stack (AVD, Windows 365, and Intune). Known for multi-trigger autoscaling, golden image management, scripted actions, FSLogix storage autoscaling, and MSP multi-tenancy inside the customer tenant.
- **Hydra for AVD (Login VSI, originally ITProCloud / Marcel Meurer):** Now actively developed under Login VSI following its acquisition of ITProCloud, shipping **Hydra 3.0** in November 2026 (including Ask Hydra via Microsoft Foundry) alongside AVD Hybrid preview support. Offers a lean web management plane covering AVD, Windows 365, and hybrid AVD session hosts (Azure Local / Arc), with both a free community edition and concurrent-user pricing. Marcel Meurer also continues to maintain **WVDAdmin**, a native Windows desktop tool popular with hands-on admins for rapid provisioning and golden image workflows.
- **Atlas AVD:** A newer AVD-native management platform aimed at MSPs and lean IT teams, differentiating around flat per-tenant pricing, built-in deployment checks, image staging and rollbacks, and an independent autoscaling engine running inside the customer's subscription.
- **Tehama (Tehama Manager 3.0 for AVD):** Delivers turnkey, Marketplace-deployed AVD environments paired with perimeter data governance, Entra ID, and Intune integration.
- **MyCloudIT:** Continues providing deployment, management, and cost-tracking automation for AVD and RDS workloads in Azure.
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
- **Apache Guacamole:** An actively maintained, Apache-2.0 open-source, clientless HTML5 remote desktop gateway supporting RDP, SSH, and VNC.
- **Project Myrtille (`cedrozor/myrtille`):** An open-source HTML5/WebSocket remote desktop gateway for lightweight browser access to Windows hosts, though upstream commits have been dormant since July 2021.

### 5. Open-source and community IaC accelerators

If your organization prefers readable, version-controlled infrastructure without adding a commercial management plane, the open-source ecosystem centers on:

- **Microsoft's accelerators:** `Azure/avdaccelerator` (now transitioning its next major generation) and **`Azure/FederalAVD`** (covered in detail below).
- **Community modules and tooling:** AVM-based Bicep and Terraform/OpenTofu reference stacks, PowerShell modules such as `Az.Avd`, desktop utilities like `WVDAdmin`, and companion research toolkits like `avd-ops`.

### Boundary note: what is retired or adjacent

Two quick clarifications save a lot of confusion when reading older blog posts:

- **Retired or retiring:** **AVD Classic** (the original non-ARM Windows Virtual Desktop architecture) officially retired on **September 30, 2026**. **NetApp Spot PC** (formerly CloudJumper) was discontinued back in **February 2023**—Flexera's 2025 acquisition of Spot by NetApp covered FinOps tools, not Spot PC. **Azure Lab Services** is scheduled to retire on **June 28, 2027**, with Microsoft directing customers toward AVD or Windows 365.
- **Adjacent, not AVD deployers:** **Windows 365** is Microsoft's managed, fixed-price Cloud PC SaaS (separate from AVD host pools, though often managed in the same console). **App Attach partners** (Liquidware FlexApp, Numecent Cloudpager, Omnissa App Volumes), **DEX/monitoring and load-testing tools** (ControlUp, Liquidware Stratusphere, Goliath, Lakeside, Login Enterprise), and **endpoint OS vendors** (IGEL, ThinScale) complement AVD deployments rather than replacing the deployment engine itself.

## Exhaustive AVD deployment & ecosystem matrix

The table below catalogs **52 deployment solutions, management layers, brokers, gateways, accelerators, and notable boundary products** across the AVD ecosystem as of December 2026, grouped by category with current development status.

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

This matrix is maintained going forward as a versioned, schema-validated catalog in [`avd-assess`](../knowledge/repos/avd-assess.md) (`benchmarks/deployment-landscape.yaml` / `benchmarks/deployment-landscape.md`, schema `avd-deployment-landscape/v1`), tracking each solution's development status alongside its [`avd-benchmark`](../knowledge/repos/avd-benchmark.md) eligibility, adapter mapping, and empirical test status—with the long-term goal of benchmarking as many eligible platforms as we can over time.

Disagree with an entry, spotted a solution missing from the matrix, or saw a status change after December 2026? Open an issue or PR in [`avd-ops/avd-assess`](https://github.com/avd-ops/avd-assess/issues)—or, if you're not on GitHub, send me a note directly through my [contact form](https://prignano.ai/contact).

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

If you have followed [`avd-ops`](https://avd-ops.dev/story.html) since it started in June 2026, you might wonder why a project that began by building an AVD landing zone is writing a love letter to `Azure/FederalAVD` and cataloguing every commercial vendor.

The short version is simple: real runs humble you fast.

### Summer 2026: an IaC, cloud-native landing zone built from first principles

After years in RDS, Citrix, Amazon WorkSpaces, and AVD going back to the WVD days, I started `avd-ops` on my own time in June 2026 to answer a personal itch: *what does an Infrastructure-as-Code, cloud-native AVD landing zone look like when you build it from first principles—readable, near-zero management overhead, and still approachable for VDI admins who don't live in a terminal?*

That summer work produced two main deployment repositories:

- **[`avd-landing-zone`](../knowledge/repos/avd-landing-zone.md):** An opinionated, cloud-native Bicep deployment solution built from first principles—Entra ID-joined, Intune-managed, Entra Kerberos with no storage keys, Private Link by default, a browser-based deployment portal with topology diagrams and cost estimation, sandbox budget/teardown safety harnesses, and five control-plane overlays across Entra ID, Intune, Microsoft 365, Azure, and Power Platform.
- **[`avd-hcl`](../knowledge/repos/avd-hcl.md):** An early HCL reference path exploring how the same patterns would translate for Terraform-oriented teams.

The capstone test of that summer build was my **WEUC Amplify 2026** session, ***"AVD: From Zero to Desktop in 30 Minutes or Less."*** I took it onstage to see whether a first-principles, IaC cloud-native landing zone could actually stand up from scratch to a working desktop inside half an hour—and it worked.

Every real run that broke something along the way turned into a public lesson and a guard test. That work proved the point—`avd-landing-zone` and `avd-current-state` worked on real lab deployments—and it also surfaced a quiet, humbling truth: **day-one deployment is already a pretty well-solved problem.** Between native AVD, Nerdio, Hydra, Atlas, Citrix, Omnissa, Parallels, AVM, and now `FederalAVD` becoming AVD Accelerator v2, the world does not urgently need one more personal Bicep landing zone competing for attention.

### The December 2026 course correction

Instead of doubling down on competing IaC, we wrote down a deliberate reset across three public architecture decision records ([ADR 0051](../knowledge/decisions/0051-federalavd-alignment-chaining-and-universal-documentation.md), [ADR 0052](../knowledge/decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.md), and [ADR 0053](../knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md)):

- **Adopt `Azure/FederalAVD` as the default reference deployer** via clean, zero-coupling contracts (`federalavd-handoff/v1`, `C11`, `C25`), and contribute small, repository-scoped fixes upstream rather than re-implementing AD DS, Azure NetApp Files, CMK-HSM, or air-gapped transfer bundles.
- **Move `avd-landing-zone` core Bicep into maintenance mode** (bug fixes, security fixes, and demo parity only), while keeping its browser portal, sandbox spend/teardown guardrails, and non-Azure `planes/` overlays available through contract handoffs.
- **Retire `avd-hcl` read-only** with history preserved and no OpenTofu port planned—pointing HCL adopters directly to upstream Azure Verified Modules or `FederalAVD`.

### What `avd-ops` actually brings to the table

To be crystal clear: `avd-ops` is **not** trying to replace Nerdio, Citrix, Omnissa, Hydra, Atlas, or `Azure/FederalAVD`. It is a small, MIT-licensed community research project—built through AI pair programming with every change reviewed and merged by a human—focused on the quieter gap *around* any deployer: **deployment-agnostic measurement, validation, estate memory, and human-gated day-2 automation.**

Here is what that looks like in practice:

- **Read-only estate discovery, documentation, and drift ([`avd-current-state`](../knowledge/repos/avd-current-state.md)):** Strict `Reader`-only inventory, validation, human-readable reports, redacted `C11` facts (keeping tenant IDs, subscription IDs, hostnames, and secrets out of shared outputs), and drift baselines. Built to observe `FederalAVD`, brownfield, `avd-landing-zone`, and eventually vendor-managed estates without needing vendor control-plane credentials.
- **Open, citation-backed standards ([`avd-assess`](../knowledge/repos/avd-assess.md)):** Shared contracts and assessment checks where claims link back to pinned upstream docs (`ref:`), measured lab observations (`obs:`), or explicit gaps (`gap:`) anyone can inspect and dispute.
- **Empirical benchmarking and client checks ([`avd-benchmark`](../knowledge/repos/avd-benchmark.md) and [`avd-linecheck`](../knowledge/repos/avd-linecheck.md)):** A correlated, dual-ended host and storage benchmark harness aligned with `FederalAVD`'s four clouds and air-gapped packaging (via `ExternalAttach`, gated behind written cost estimates and explicit approval before any paid run), paired with a zero-install browser network check.
- **Non-Azure control-plane overlays ([`avd-landing-zone/planes/`](../knowledge/repos/avd-landing-zone.md)):** Because a working AVD estate never ends inside Azure Resource Manager—Entra ID, Intune, Microsoft 365, Power Platform, and deterministic L1 security containment still need clear guardrails around whatever deployed the VMs.
- **Triage, estate memory, and human-gated automation ([`avd-remediate`](../knowledge/repos/avd-remediate.md), [`avd-second-brain`](../knowledge/repos/avd-second-brain.md), and [`avd-swarm`](../knowledge/repos/avd-swarm.md)):** Guided host diagnostics, a structured record of what past deployments taught, and an early L0–L3 oversight experiment where agents can investigate and propose remediation while humans hold the approval gate and kill switch.

### Keeping the maturity labels honest

Just as important as what we are building is being straight about what is ready today versus what is still experimental:

- **Proven on real lab runs:** `avd-current-state` (read-only discovery and validation) and the original cloud-native `avd-landing-zone` path.
- **Active, still earning proof:** `avd-benchmark`'s first live `ExternalAttach` empirical corpus runs (locking hardcoded fixtures strictly to offline mode) and expanding `avd-current-state` for any-estate / vendor-fingerprinted discovery.
- **Early thin-loop work:** Reconciling estate memory in `avd-second-brain`, decoupling `avd-remediate`'s remediation bridge from `avd-landing-zone`, and proving one live end-to-end fault → diagnose → human-gated action → kill-switch → re-measure drill in `avd-swarm`.

None of it is for production, none of it carries a warranty, and all of it stays open under MIT.

## Closing thought

If you are choosing how to deploy AVD in late 2026, you are in a good spot: pick the deployment layer that matches your team's skills, compliance boundary, and appetite for building versus buying—whether that is a commercial platform like Nerdio, Hydra, Atlas, Citrix, Omnissa, or Parallels, a specialized browser/workstation tool, or open-source IaC via `Azure/FederalAVD` as it becomes AVD Accelerator v2.

And if you ever want an open, read-only second pair of eyes to document what is deployed, benchmark how it actually performs, track drift, or experiment carefully with human-gated automation—I'd genuinely welcome you to kick the tires on [`avd-ops`](https://github.com/avd-ops), open an issue where we got something wrong, fork whatever is useful, or reach out via my [contact form](https://prignano.ai/contact) if you aren't on GitHub.
