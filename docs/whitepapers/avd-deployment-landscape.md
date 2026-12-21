# AVD Deployment Landscape: Where We Are Today

- **Version:** 1.1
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
   - [Boundary note: what is retired, retiring, or adjacent](#boundary-note-what-is-retired-retiring-or-adjacent)
3. [Exhaustive AVD deployment & ecosystem matrix (53 entries)](#exhaustive-avd-deployment--ecosystem-matrix)
4. [Spotlight: the `Azure/FederalAVD` v2 engine migration](#spotlight-the-azurefederalavd-v2-engine-migration)
5. [Structural gaps remaining in the ecosystem (and where `avd-ops` fits)](#structural-gaps-remaining-in-the-ecosystem-and-where-avd-ops-fits)
6. [Closing thought](#closing-thought)
7. [Sources and references](#sources-and-references)

## From on-premises VDI to AVD: history and complete timeline (1995–2026)

Ask ten virtual desktop engineers how they deploy Azure Virtual Desktop (AVD) today and you will get ten different answers—and most of them are reasonable. To understand why the late-2026 ecosystem looks the way it does, it helps to trace the five eras that got us here.

### Era 1: Server-based computing and on-premises VDI (1995–2012)

Modern remote Windows desktops started in the mid-1990s with **Citrix WinFrame** (1995), which extended Windows NT 3.51 via MultiWin so multiple users could share one server OS. Microsoft brought multi-user Windows natively into the mainstream with **Windows NT 4.0 Terminal Server Edition** (1998) and the early Remote Desktop Protocol (RDP). A decade later, **VMware View 3.0** (2008) helped formalize VM-based VDI alongside Citrix XenDesktop, and Windows Server 2008 R2 rebranded Terminal Services to **Remote Desktop Services (RDS)** (2009).

For years, that meant the same heavy on-premises operating model: customer-owned hypervisors, brokers, gateways, license servers, SANs, and hardware sized for peak Monday-morning logon storms. Every layer was predictable only after you had lived through enough slow logons and storage bottlenecks to tune it yourself.

### Era 2: Early cloud VDI pioneers and first experiments (2013–2017)

When cloud infrastructure matured, the first real break from on-premises VDI did not come from Microsoft—it came from AWS. **Amazon WorkSpaces** (announced November 2013, generally available March 2014) and **Amazon AppStream 2.0** (generally available December 2016) were the original trendsetters and early market leaders that proved cloud-hosted DaaS and managed application streaming could work as mainstream enterprise services long before Windows Virtual Desktop or AVD was even an idea.

Microsoft took an early swing at hosted application delivery with **Azure RemoteApp** (launched December 2014), then announced its retirement in August 2016 and [retired it in 2017](https://learn.microsoft.com/en-us/lifecycle/products/azure-remoteapp), initially leaning on third-party platforms such as **Citrix Cloud** (2015–2016) and **VMware Horizon Cloud on Microsoft Azure** (2017) while regrouping on a deeper native architecture.

### Era 3: Windows Virtual Desktop, FSLogix, and the economic tilt to Azure (2018–2021)

Everything shifted in late 2018. Microsoft announced **Windows Virtual Desktop (WVD)** in September 2018 and acquired **FSLogix** in November 2018—solving the single biggest practical blocker to non-persistent Windows desktops: fast roaming profiles and reliable Microsoft 365 caching. When WVD reached general availability on September 30, 2019, it introduced **Windows 10 Enterprise multi-session** exclusively on Azure, bundled access entitlements into common Microsoft 365 licenses, and tilted cloud VDI economics heavily toward Azure.

The Spring 2020 Update moved WVD onto **Azure Resource Manager (ARM)** just as remote work surged worldwide, accelerating demand for native management and cost-optimization layers—most notably **Nerdio Manager for Enterprise** (2020) and community tools like **WVDAdmin**. In June 2021 Microsoft renamed WVD to **Azure Virtual Desktop (AVD)**, followed by [**Windows 365**](https://learn.microsoft.com/windows-365/) GA (August 2021) and early **Windows 11 Enterprise multi-session** and Azure AD (now Entra ID) join support (October 2021).

### Era 4: Cloud-native maturation and industry consolidation (2022–2025)

Between 2022 and 2025, AVD matured away from mandatory on-premises Active Directory line of sight while the broader EUC market underwent massive consolidation. **Entra ID join** and [Intune multi-session management](https://learn.microsoft.com/intune/solutions/azure-virtual-desktop-multi-session) matured into production (2022), **RDP Shortpath for public networks** began rolling out (September 2022), **Microsoft's Flexible Virtualization Benefit** (October 2022) relaxed general Windows hosting rules on third-party clouds while keeping Windows 10/11 Enterprise multi-session exclusive to the AVD service (including [AVD on Azure Local](https://learn.microsoft.com/azure/virtual-desktop/azure-local-overview) and the [Microsoft-approved providers](https://learn.microsoft.com/azure/virtual-desktop/windows-multisession-faq), Citrix and Omnissa), and Microsoft shipped **AVD Landing Zone Accelerator** ([`Azure/avdaccelerator`](https://github.com/Azure/avdaccelerator)), **App Attach GA** (June 2024), **Windows App GA** (September 2024), and **RDP Multipath GA** (July 2025).

Over the same stretch, corporate ownership and exits reshaped almost every legacy vendor around AVD: Citrix went private under Cloud Software Group (September 2022), NetApp [discontinued **Spot PC**](https://www.crn.com/news/cloud/netapp-shuts-down-its-spot-pc-vdi-business) (February 2023), Broadcom acquired VMware (November 2023) before spinning out **Omnissa** (July 2024), [**Cloudalize NV** entered bankruptcy](https://www.faillissementsdossier.be/faillissement/1790854/cloudalize) in Ghent (February 2024; assets acquired by Radian Arc), [**IGEL acquired Stratodesk**](https://www.igel.com/about-us/press-releases/igel-acquires-stratodesk-expanding-its-customer-base-and-strengthening-its-team-in-secure-endpoint-computing/) (May 2025), and [**Login VSI acquired ITProCloud / Hydra**](https://www.loginvsi.com/company/company-news/login-vsi-acquires-hydra-bringing-cost-efficient-streamlined-avd-management-to-everyone/) (May 2025)—all as **Windows 10 End of Support** (October 2025) triggered another wave of migrations.

### Era 5: Automated host management, sovereign IaC, and day-2 operations (2026)

In 2026 the platform crossed several major architectural milestones in quick succession, tracked in Microsoft's [What's new in Azure Virtual Desktop](https://learn.microsoft.com/azure/virtual-desktop/whats-new): **RDP Shortpath over Private Link GA** (February 2026), **FSLogix / Entra Kerberos cloud-only for Azure Files GA** ([May 2026](https://learn.microsoft.com/azure/virtual-desktop/whats-new#may-2026)), **Automated Host Pools (Session Host Configuration), Dynamic Autoscaling, and Ephemeral OS Disks GA** ([June 2026](https://learn.microsoft.com/azure/virtual-desktop/whats-new#june-2026)), [**AVD Hybrid** GA for Azure Arc-enabled servers](https://learn.microsoft.com/azure/virtual-desktop/whats-new#september-2026) (September 2026—distinct from AVD on Azure Local), and the formal retirement of **AVD Classic** (September 30, 2026). Meanwhile, two legacy third-party products entered end-of-life: [**HP Anyware** ended new sales](https://anyware.hp.com/hp-anyware-end-of-life) (May 7, 2026) and [**Parallels Secure Workspace** ended new licenses](https://kb.parallels.com/en/129392) (October 31, 2026). On the open-source side, Microsoft published the six-step [`Azure/avdaccelerator#877`](https://github.com/Azure/avdaccelerator/issues/877) migration plan to adopt [`Azure/FederalAVD`](https://github.com/Azure/FederalAVD) as the next major accelerator generation (October 2026), **Hydra 3.0** landed (November 2026), and `avd-ops` traced its own arc from the summer 2026 first-principles IaC landing zone and **EUC World Amplify 2026** session to the December 2026 recentering around deployment-agnostic measurement, benchmarking, and governed automation.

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
| **Aug 31, 2017** | [**Azure RemoteApp** retired](https://learn.microsoft.com/en-us/lifecycle/products/azure-remoteapp) | Closed Microsoft's first hosted-app era ahead of a new native architecture |
| **Sep 2018** | **Windows Virtual Desktop (WVD)** announced | Introduced the vision of multi-session Windows 10 hosted natively in Azure |
| **Nov 2018** | Microsoft acquires **FSLogix** | Solved fast roaming profiles and M365 caching for non-persistent virtual desktops |
| **Mar 2019** | WVD public preview | First hands-on look at native WVD and Windows 10 Enterprise multi-session |
| **Sep 30, 2019** | **Windows Virtual Desktop (WVD)** GA | Bundled M365 access entitlements tilted cloud VDI economics sharply toward Azure |
| **Apr–Jul 2020** | WVD Spring 2020 Update (ARM migration) | Rebuilt WVD on Azure Resource Manager, RBAC, and modern portal/IaC APIs |
| **2020** | [**Nerdio Manager for Enterprise**](https://getnerdio.com/) launched | Sparked the native-AVD management and automated cost-optimization category |
| **Jun 2021** | WVD renamed to **Azure Virtual Desktop (AVD)** | Aligned branding with broader Azure workloads and multi-use-case positioning |
| **Aug 2, 2021** | [**Windows 365**](https://learn.microsoft.com/windows-365/) GA | Launched fixed-price Cloud PC SaaS alongside usage-based AVD host pools |
| **Oct 2021** | Windows 11 multi-session & early Azure AD join | Opened the door to cloud-native session hosts without traditional AD DS |
| **Early–Mid 2022** | Entra ID join & [Intune multi-session GA](https://learn.microsoft.com/intune/solutions/azure-virtual-desktop-multi-session) | Enabled domain-controller-free, modern-managed AVD deployments |
| **Sep 6, 2022** | **RDP Shortpath** (public networks) rollout | Improved UDP transport latency and resilience over public internet connections |
| **Sep 2022** | Citrix taken private (Cloud Software Group) | Reshaped enterprise VDI packaging, licensing, and delivery strategy |
| **Oct 1, 2022** | **Flexible Virtualization Benefit** effective | Relaxed general Windows hosting rules while keeping multi-session scoped to AVD |
| **Feb 2023** | [**NetApp Spot PC** discontinued](https://www.crn.com/news/cloud/netapp-shuts-down-its-spot-pc-vdi-business) | Exited the managed AVD/Cloud PC category (prior to Flexera's 2025 FinOps acquisition) |
| **Oct–Nov 2023** | Alludo rebrands Awingu → **Parallels Secure Workspace**; Broadcom closes VMware acquisition | Triggered major portfolio shifts across browser access and enterprise VDI |
| **Feb 9, 2024** | [**Cloudalize NV** declared bankrupt](https://www.faillissementsdossier.be/faillissement/1790854/cloudalize) | Ghent court opened insolvency proceedings; GPU cloud assets acquired by Radian Arc |
| **Jun 13, 2024** | **App Attach** GA | Modernized dynamic application delivery across AVD host pools |
| **Jul 2024** | [**Omnissa**](https://www.omnissa.com/) launches independently from Broadcom | Carved out Horizon and Workspace ONE as a focused EUC company |
| **Sep 2024** | **Windows App** GA | Unified Microsoft's client experience across AVD, Windows 365, and Dev Box |
| **May 2025** | [**IGEL** acquires Stratodesk](https://www.igel.com/about-us/press-releases/igel-acquires-stratodesk-expanding-its-customer-base-and-strengthening-its-team-in-secure-endpoint-computing/) | Consolidated hardware-agnostic Linux endpoint OS options for AVD and Windows 365 |
| **May 28, 2025** | [**Login VSI** acquires ITProCloud (**Hydra**)](https://www.loginvsi.com/company/company-news/login-vsi-acquires-hydra-bringing-cost-efficient-streamlined-avd-management-to-everyone/) | Backed lightweight AVD/W365 management and WVDAdmin tooling inside Login VSI |
| **Jul 2025** | **RDP Multipath** GA | Maintained multiple active transport paths for resilient AVD/W365 sessions |
| **Oct 2025** | Windows 10 End of Support | Drove a fresh wave of enterprise migrations to Windows 11 multi-session and AVD |
| **Feb 2026** | **RDP Shortpath over Private Link** GA | Extended high-performance UDP transport to private-link topologies |
| **May 7, 2026** | [**HP Anyware** End of Sale](https://anyware.hp.com/hp-anyware-end-of-life) | Ended new customer sales (renewals through Oct 31, 2027; final EOL Oct 31, 2029) |
| **May 2026** | [**FSLogix cloud-only / external identities** GA](https://learn.microsoft.com/azure/virtual-desktop/whats-new#may-2026) | Broadened cloud-native SMB/FSLogix authentication without AD DS |
| **Jun 2026** | [**Automated Host Pools (SHC) & Dynamic Autoscale** GA](https://learn.microsoft.com/azure/virtual-desktop/whats-new#june-2026) | Native AVD took over pooled VM lifecycle, updates, and create/delete scaling (Commercial) |
| **Jun 2026** | `avd-ops` begins (`avd-landing-zone`) | Started building an IaC, cloud-native AVD landing zone from first principles |
| **Sep 2026** | [**AVD Hybrid** GA (Arc-enabled)](https://learn.microsoft.com/azure/virtual-desktop/whats-new#september-2026); [**AVD Classic** retired (Sep 30)](https://learn.microsoft.com/azure/virtual-desktop/whats-new) | Extended AVD control plane to Arc-enabled hosts (single-session/Server) and closed non-ARM era |
| **Oct 2026** | [**`Azure/avdaccelerator#877`**](https://github.com/Azure/avdaccelerator/issues/877) published | Six-step plan to freeze v1 and adopt [`Azure/FederalAVD`](https://github.com/Azure/FederalAVD) as AVD Accelerator v2 |
| **Oct 31, 2026** | [**Parallels Secure Workspace** end of new licenses](https://kb.parallels.com/en/129392) | Renewal sales end Oct 31, 2027; final EOL Nov 30, 2028 |
| **Nov 2026** | **Hydra 3.0** announced (Microsoft Ignite) | Added Ask Hydra (via Microsoft Foundry) and AVD Hybrid preview support |
| **Dec 2026** | `avd-ops` ADRs 0051–0053 & `avd-assess` landscape catalog | Adopted `FederalAVD` via contracts; shifted focus to measurement, benchmarking, and governed day-2 automation |
| **Jun 28, 2027** | *Upcoming:* [**Azure Lab Services**](https://learn.microsoft.com/azure/lab-services/lab-services-overview) scheduled retirement | Microsoft directs lab/classroom adopters to AVD or Windows 365 |

This whitepaper is a practical map of **every active, transitioning, retiring, and adjacent way to deploy AVD in late 2026**, followed by a closer look at the [`Azure/FederalAVD`](https://github.com/Azure/FederalAVD) v2 engine migration now underway for Microsoft's [`Azure/avdaccelerator`](https://github.com/Azure/avdaccelerator), and an assessment of the **structural day-0 and day-2 gaps** that remain open across the ecosystem—along with a brief note on how `avd-ops` is positioning to help fill them.

## The five ways to deploy AVD today

Most active deployment choices fall into five architectural tiers. The right pick usually depends on who should own the control plane, how much day-2 automation you want to buy versus build, and whether you already run legacy VDI on-premises.

| Tier | Who owns the control plane | Typical licensing model | Primary strength | Common fit |
| --- | --- | --- | --- | --- |
| **1. Microsoft native** | Microsoft (native AVD ARM) | Included in eligible M365 / Windows licenses; pay Azure compute & storage | Lowest licensing overhead and direct access to new Azure features | Teams with Azure/IaC skills and straightforward or PoC requirements |
| **2. Native-AVD management layers** | Microsoft (native AVD) + vendor automation inside your tenant | Per-user/mo, concurrent-user/mo, flat per-tenant, or community free tier | GUI-driven image pipelines, advanced autoscale, and cost governance without replacing AVD | Organizations and MSPs committed to native AVD, Windows 365, and Intune |
| **3. Enterprise VDI / DaaS control planes & brokers** | Vendor control plane (or hybrid integration over AVD) | Vendor subscription per user/concurrent seat + Azure infrastructure | Mature protocols, hybrid on-prem + cloud parity, granular policy and broker breadth | Large enterprises migrating slowly from on-prem VDI or needing non-RDP protocols |
| **4. Browser-first & specialized platforms** | Vendor DaaS / gateway or self-hosted HTML5 gateway | Turnkey SaaS seat, lab/education pricing, or open-source | Zero-client browser access or app-only streaming | Higher education, labs, browser-only app delivery, and lightweight remote access |
| **5. Open-source & community IaC accelerators** | Microsoft (native AVD ARM), deployed via your pipelines or Cloud Shell | Free / open-source (typically MIT or Apache-2.0); pay Azure consumption | Repeatable code, peer-reviewed baselines, zero vendor lock-in, air-gapped transferability | Regulated, sovereign, platform-engineering, and research teams comfortable with code |

### 1. Microsoft native (Portal, CLI, IaC, and Automated Host Pools)

Every native AVD environment runs on `Microsoft.DesktopVirtualization` resources in Azure Resource Manager (ARM). Microsoft gives you several ways to create and maintain them directly:

- **Azure Portal and Quickstart:** People often call the portal the easy starting point, but the portal experience is rough and unforgiving. If you don't already know all the prerequisites—networking and DNS, identity join, RBAC, FSLogix storage auth, Conditional Access, and resource providers—deploying AVD on your own through portal wizards can be genuinely hard and frustrating. Even once you work through a first pool, keeping multiple pools, regions, or environments consistent with ClickOps falls apart fast.
- **PowerShell, Azure CLI, and raw IaC:** Direct automation through [`Az.DesktopVirtualization`](https://learn.microsoft.com/powershell/module/az.desktopvirtualization/), Azure CLI, ARM/Bicep, or Terraform/OpenTofu (`azurerm` paired with `azapi` for newer API properties).
- **[Azure Verified Modules (AVM)](https://azure.github.io/Azure-Verified-Modules/):** Microsoft's standardized, Well-Architected module library for both Bicep and Terraform. If you are writing custom AVD IaC from scratch today, AVM is the baseline most teams build on rather than hand-authoring every resource definition.
- **Standard vs. Automated Host Pools (Session Host Configuration):** Per Microsoft's [host pool management approaches](https://learn.microsoft.com/azure/virtual-desktop/host-pool-management-approaches) guidance, this is the biggest architectural fork inside native AVD right now:
  - *Standard host pools* leave VM lifecycle, patching, scaling (start/stop existing VMs), and image replacement to you or your tooling. They support both pooled and personal pools across Azure Commercial, Government, Secret, and Top Secret.
  - *Automated host pools* (`ManagementType = 'Automated'`) hand VM creation, native Session Host Update rollouts, and dynamic create/delete autoscaling to the AVD service via Session Host Configuration. Automated host pools, Dynamic Autoscaling, and Ephemeral OS Disks reached [**GA in June 2026**](https://learn.microsoft.com/azure/virtual-desktop/whats-new#june-2026) for pooled host pools in Azure Commercial (some API/PowerShell surfaces continue evolving)—and critically, a host pool's management type is chosen at creation time and cannot be flipped later.
- **[AVD on Azure Local](https://learn.microsoft.com/azure/virtual-desktop/azure-local-overview) (formerly Azure Stack HCI):** Runs session hosts on on-premises Azure Local (23H2+) clusters with the AVD control plane in Azure. It **supports Windows 10 and Windows 11 Enterprise multi-session** (alongside single-session Windows 10/11 Enterprise and Windows Server 2019/2022/2025). Microsoft notes explicitly that AVD on Azure Local is **not** an Azure Arc-enabled service; Azure Government remains in preview, Session Host Configuration is not supported, and portal provisioning supports AD DS / hybrid join (native Entra join is supported via PowerShell and IaC).
- **[AVD Hybrid](https://learn.microsoft.com/azure/virtual-desktop/hybrid-overview) (Azure Arc-enabled servers, GA September 2026):** A *separate* offering from AVD on Azure Local. It extends the Azure AVD control plane to existing on-premises hypervisors or headless physical servers using the Azure Arc connected machine agent and the [AVD Arc extension](https://learn.microsoft.com/azure/virtual-desktop/deploy-azure-virtual-desktop-hybrid) (`CloudDeviceExtension`). Its documented boundaries are strict: it **does not support Windows 10 or Windows 11 Enterprise multi-session** (only single-session Windows 10/11 Enterprise and Windows Server 2016–2025), and it **does not support autoscale, power management, Start VM on Connect, or Session Host Configuration**.
- **[AVD on Azure Extended Zones](https://learn.microsoft.com/azure/virtual-desktop/azure-extended-zones):** Runs native AVD ARM in metro or edge zones for low-latency or data-residency requirements.

### 2. Native-AVD management and automation platforms

These products do not replace the AVD control plane. They deploy and orchestrate native `Microsoft.DesktopVirtualization` resources inside your own Azure subscription—trading a software license for less custom scripting and faster day-2 operations:

- **[Nerdio](https://getnerdio.com/) (Nerdio Manager for Enterprise and Nerdio Manager for MSP):** The widest-adopted GUI automation layer built specifically for Microsoft's native desktop stack (AVD, Windows 365, and Intune). Known for multi-trigger autoscaling, golden image management, scripted actions, FSLogix storage autoscaling, and MSP multi-tenancy inside the customer tenant.
- **[Hydra for AVD](https://www.loginvsi.com/company/company-news/login-vsi-acquires-hydra-bringing-cost-efficient-streamlined-avd-management-to-everyone/) (Login VSI, originally ITProCloud / Marcel Meurer):** Actively developed under Login VSI following its May 2025 acquisition of ITProCloud, shipping **Hydra 3.0** in November 2026 (including Ask Hydra via Microsoft Foundry) alongside AVD Hybrid preview support. Offers a lean web management plane covering AVD, Windows 365, and hybrid hosts, with both a free community edition and concurrent-user pricing. Marcel Meurer also continues to maintain [**WVDAdmin**](https://www.itprocloud.com/), a native Windows desktop tool popular with hands-on admins for rapid provisioning and golden image workflows.
- **[Atlas AVD](https://atlasavd.com/):** A newer AVD-native management platform aimed at MSPs and lean IT teams, differentiating around flat per-tenant pricing, built-in deployment checks, image staging and rollbacks, and an independent autoscaling engine running inside the customer's subscription.
- **[Tehama](https://tehama.io/) (Tehama Manager 3.0 for AVD):** Delivers turnkey, Marketplace-deployed AVD environments paired with perimeter data governance, Entra ID, and Intune integration.
- **[MyCloudIT](https://mycloudit.com/):** Continues providing deployment, management, and cost-tracking automation for AVD and RDS workloads in Azure.
- **[Flexxible](https://www.flexxible.com/) (FlexxDesktop / FlexxClient):** Focuses on digital workspace automation, provisioning, and operations for AVD alongside endpoint and user-experience telemetry.
- **[TruGrid](https://www.trugrid.com/) (SecureRDP):** Targets SMBs and MSPs looking to reduce AVD gateway, agent, and Active Directory setup friction with built-in zero-trust MFA connectivity in front of multi-session Windows VMs on Azure.

### 3. Enterprise VDI / DaaS control planes and hybrid brokers on Azure

These platforms bring an independent control plane, display protocol, or vendor-agnostic broker onto Azure infrastructure—either layering alongside AVD components or running directly over Azure VMs:

- **Citrix (Citrix DaaS on Microsoft Azure):** One of two **Azure Virtual Desktop Approved Providers** documented in Microsoft's [Windows Enterprise multi-session FAQ](https://learn.microsoft.com/azure/virtual-desktop/windows-multisession-faq), approved to deliver Windows 10/11 Enterprise multi-session on Azure through Citrix's control plane (MCS/PVS) and HDX protocol. Strong fit for large hybrid estates unifying on-premises and cloud desktops or handling demanding multimedia and constrained WAN links. Keep Microsoft's documented boundaries in mind when using a third-party control plane: control-plane support stays with the vendor, AVD per-user external access pricing does not apply to third-party platforms, and [Intune multi-session support carries documented limitations](https://learn.microsoft.com/intune/solutions/azure-virtual-desktop#limitations) compared to native AVD.
- **[Omnissa](https://www.omnissa.com/) (Horizon Cloud Service – next-gen on Microsoft Azure, formerly VMware Horizon):** Following its spin-out from Broadcom, Omnissa is the other **Azure Virtual Desktop Approved Provider** alongside Citrix per Microsoft's [Windows Enterprise multi-session FAQ](https://learn.microsoft.com/azure/virtual-desktop/windows-multisession-faq). It bridges traditional Horizon on-premises deployments and Azure-hosted desktops with Blast Extreme, App Volumes, and unified entitlement management, subject to the same third-party control-plane support, licensing, and [Intune limitations](https://learn.microsoft.com/intune/solutions/azure-virtual-desktop#limitations) documented by Microsoft.
- **[Parallels](https://www.parallels.com/) (Parallels RAS):** Both integrates with native AVD and provides its own Remote Application Server delivery plane, offering concurrent licensing and a simpler operational footprint than larger enterprise VDI suites.
- **[Workspot](https://www.workspot.com/):** A cloud-native enterprise DaaS control plane built to orchestrate pooled, persistent, and GPU cloud desktops across Azure regions (and multi-cloud) with global placement and built-in observability.
- **[Dizzion](https://www.dizzion.com/) (Dizzion Frame):** A hypervisor-agnostic, browser-first cloud DaaS platform delivering Windows desktops and applications from Azure and other clouds, with managed offerings oriented toward regulated industries.
- **[Leostream](https://leostream.com/):** A vendor-agnostic connection broker and gateway for mixed estates combining Azure VMs/AVD, on-premises hypervisors, and physical workstations behind one broker.
- **[UDS Enterprise / UDS Cloud](https://udsenterprise.com/) (Virtual Cable):** Multi-platform VDI broker with native Azure and AVD integration.
- **[Accops](https://www.accops.com/) (HyWorks / HySecure):** Combines virtual desktop and app delivery on Azure with integrated MFA and zero-trust network access gateways.
- **[Inuvika](https://www.inuvika.com/) (OVD Enterprise):** A lighter-weight virtual app and desktop delivery platform supporting Azure-hosted workloads.
- **[Anunta](https://www.anunta.com/platforms/desktopready/) (DesktopReady / EuVantage):** Turnkey managed DaaS and AVD deployment and operations platform built on Azure.

### 4. Browser-first app delivery and specialized Azure desktop platforms

Not every team needs a full enterprise VDI broker or a traditional Windows desktop client:

- **[Apporto](https://www.apporto.com/):** Fully managed, browser-native cloud workspaces and virtual labs designed for zero-client HTML5 access, widely used in higher education and training environments.
- **[Cameyo (by Google)](https://www.cameyo.com/):** Specializes in Virtual App Delivery—publishing individual Windows applications directly into HTML5 browsers and ChromeOS from Azure without exposing a full desktop session.
- **[Thinfinity Workspace / VDI](https://www.cybelesoft.com/) (Cybele Software), [GO-Global](https://www.graphon.com/) (GraphOn), and [TSplus Remote Access](https://www.tsplus.net/):** Lightweight browser-first VDI and Windows application publishing alternatives for hosts that do not require the full native RDS/AVD session layer.
- **[Kasm Workspaces](https://kasmweb.com/):** Container-streaming and DLP/isolation layer that can front-end AVD and Windows 365.
- **[Apache Guacamole](https://guacamole.apache.org/):** An actively maintained, Apache-2.0 open-source, clientless HTML5 remote desktop gateway supporting RDP, SSH, and VNC.

### 5. Open-source and community IaC accelerators

If your organization prefers readable, version-controlled infrastructure without adding a commercial management plane, the open-source ecosystem centers on:

- **Microsoft's accelerators:** [`Azure/avdaccelerator`](https://github.com/Azure/avdaccelerator) (now transitioning its next major generation) and [`Azure/FederalAVD`](https://github.com/Azure/FederalAVD) (covered in detail below).
- **Community modules and tooling:** [AVM](https://azure.github.io/Azure-Verified-Modules/)-based Bicep and Terraform/OpenTofu reference stacks, PowerShell modules such as [`Az.Avd`](https://github.com/srozemuller/AzAvd), desktop utilities like [`WVDAdmin`](https://www.itprocloud.com/), and companion research toolkits like `avd-ops`.

### Boundary note: what is retired, retiring, dormant, or adjacent

A few lifecycle and boundary clarifications save a lot of confusion when reading older vendor comparisons:

- **Retired or insolvent:** **AVD Classic** (the original non-ARM Windows Virtual Desktop architecture) officially retired on **September 30, 2026** ([What's new in AVD](https://learn.microsoft.com/azure/virtual-desktop/whats-new)). [**Azure RemoteApp**](https://learn.microsoft.com/en-us/lifecycle/products/azure-remoteapp) retired in **2017**. [**NetApp Spot PC**](https://www.crn.com/news/cloud/netapp-shuts-down-its-spot-pc-vdi-business) (formerly CloudJumper) was discontinued in **February 2023**—Flexera's 2025 acquisition of Spot by NetApp covered FinOps tools, not Spot PC. [**Cloudalize NV**](https://www.faillissementsdossier.be/faillissement/1790854/cloudalize) was declared bankrupt by the Enterprise Court of Ghent on **February 9, 2024**; its technology and assets were acquired out of insolvency by Radian Arc. [**Ericom Connect / AccessNow**](https://www.ericom.com/support) was withdrawn from sale as the vendor pivoted to Zero Trust / RBI.
- **Retiring / End of Life:** [**HP Anyware**](https://anyware.hp.com/hp-anyware-end-of-life) (formerly Teradici) reached **End of Sale for new customers on May 7, 2026** (Trusted Zero Clients and Anyware Trust Center ended sales April 9, 2026, with full support ending October 31, 2026); existing customers may renew (one-year maximum term) through October 31, 2027 (support ends October 31, 2028), and final multi-year End of Life is **October 31, 2029**. [**Parallels Secure Workspace**](https://kb.parallels.com/en/129392) (formerly Awingu) ended **new license sales on October 31, 2026** (renewal sales end October 31, 2027; final EOL **November 30, 2028**), with Parallels pointing customers to Parallels RAS or Parallels Browser Isolation. [**Azure Lab Services**](https://learn.microsoft.com/azure/lab-services/lab-services-overview) is scheduled to retire on **June 28, 2027**, with Microsoft directing customers toward AVD or Windows 365.
- **Dormant open-source:** [**Project Myrtille**](https://github.com/cedrozor/myrtille) (`cedrozor/myrtille`) remains available as a reference HTML5/WebSocket RDP gateway, but upstream commits have been dormant since July 2021.
- **Adjacent, not AVD deployers:** [**Windows 365**](https://learn.microsoft.com/windows-365/) is Microsoft's managed, fixed-price Cloud PC SaaS (separate from AVD host pools, though often managed in the same console). **App Attach platforms** (Liquidware FlexApp, Numecent Cloudpager, Omnissa App Volumes), **DEX/monitoring and load-testing tools** (ControlUp, Liquidware Stratusphere, Goliath, Lakeside, Login Enterprise), **endpoint OS vendors** (IGEL—including acquired [Stratodesk](https://www.igel.com/about-us/press-releases/igel-acquires-stratodesk-expanding-its-customer-base-and-strengthening-its-team-in-secure-endpoint-computing/)—and ThinScale), and **local enclave tools** ([Venn](https://www.venn.com/)) complement or substitute for AVD rather than deploying AVD host pools.

## Exhaustive AVD deployment & ecosystem matrix

The table below catalogs **53 deployment solutions, management layers, brokers, gateways, accelerators, and notable boundary products** across the AVD ecosystem as of December 2026, grouped by category with current development status and direct source links.

| Solution | Category | Dev status (Dec 2026) | Control plane & notes |
| --- | --- | --- | --- |
| [Azure Portal and Quickstart (Standard Host Pools)](https://learn.microsoft.com/azure/virtual-desktop/overview) | Microsoft native | Active (GA) | Native AVD ARM; customer or tooling owns VM lifecycle; rough portal UX if you do not already know the prerequisites. |
| [AVD Automated Host Pools (Session Host Configuration and Dynamic Autoscale)](https://learn.microsoft.com/azure/virtual-desktop/host-pool-management-approaches) | Microsoft native | Active (GA Jun 2026; Commercial pooled) | Native AVD ARM manages VM lifecycle, rolling updates, and create/delete scaling; preview API/PS parity continues evolving. |
| [AVD on Azure Local (formerly Azure Stack HCI)](https://learn.microsoft.com/azure/virtual-desktop/azure-local-overview) | Microsoft native | Active (GA; Azure Gov preview) | Azure AVD control plane with session hosts on Azure Local (23H2+); supports Windows 10/11 Enterprise multi-session; not an Arc-enabled service; Session Host Configuration not supported. |
| [AVD Hybrid (Azure Arc-enabled servers)](https://learn.microsoft.com/azure/virtual-desktop/hybrid-overview) | Microsoft native | Active (GA Sep 2026) | Azure AVD control plane over on-prem VMs or headless servers via Azure Arc extension; does not support Windows 10/11 Enterprise multi-session, autoscale, power management, Start VM on Connect, or Session Host Configuration. |
| [AVD on Azure Extended Zones](https://learn.microsoft.com/azure/virtual-desktop/azure-extended-zones) | Microsoft native | Active (GA) | Native AVD ARM in metro or edge zones for low latency or data residency. |
| [Azure PowerShell (Az.DesktopVirtualization) and Azure CLI](https://learn.microsoft.com/powershell/module/az.desktopvirtualization/) | Microsoft native | Active (GA; SHC cmdlets preview) | First-party CLI and scripting surface over native AVD ARM. |
| [Azure Verified Modules (AVM - Bicep and Terraform)](https://azure.github.io/Azure-Verified-Modules/) | Microsoft native IaC | Active (GA) | Standardized Well-Architected Bicep and Terraform resource and pattern modules. |
| [Custom ARM, Bicep, Terraform, or OpenTofu (azurerm + azapi)](https://learn.microsoft.com/azure/virtual-desktop/overview) | Microsoft native IaC | Active | Direct declarative templates over native AVD ARM with full customer ownership. |
| [Azure/FederalAVD (incoming AVD Accelerator v2 engine)](https://github.com/Azure/FederalAVD) | Open-source accelerator | Active (MIT; active daily/weekly commits) | Modular Commercial/Gov/Secret/Top Secret engine migrating into Azure/avdaccelerator. |
| [Azure/avdaccelerator (AVD Landing Zone Accelerator v1)](https://github.com/Azure/avdaccelerator/issues/877) | Open-source accelerator | Transitioning (freezing v1 to legacy per issue #877) | Legacy monolithic release being preserved as next-gen imports FederalAVD. |
| [Azure/RDS-Templates](https://github.com/Azure/RDS-Templates) | Open-source accelerator | Maintenance / Legacy | Servicing PRs only; superseded by AVM and Accelerator for new builds. |
| [avd-ops/avd-landing-zone](https://github.com/avd-ops/avd-landing-zone) | Open-source accelerator | Maintenance (core Bicep) / Active (planes overlays) | Cloud-native Bicep in maintenance mode; portal and non-Azure control-plane overlays remain active. |
| [avd-ops/avd-hcl](https://github.com/avd-ops/avd-hcl) | Open-source accelerator | Retired (read-only) | History preserved; no OpenTofu port planned. Use AVM or FederalAVD. |
| [WVDAdmin (Marcel Meurer / ITProCloud)](https://www.itprocloud.com/) | Community tool | Active | Native Windows GUI utility for direct AVD provisioning and golden image workflows. |
| [Az.Avd (srozemuller/AzAvd)](https://github.com/srozemuller/AzAvd) | Community tool | Maintained (low-cadence; last commit Dec 2025) | Community PowerShell automation module wrapping AVD workflows. |
| [Nerdio Manager for Enterprise and Nerdio Manager for MSP](https://getnerdio.com/) | Native-AVD management | Active | Native AVD, Windows 365, and Intune automation inside customer subscriptions. |
| [Hydra for AVD (Login VSI, formerly ITProCloud)](https://www.loginvsi.com/company/company-news/login-vsi-acquires-hydra-bringing-cost-efficient-streamlined-avd-management-to-everyone/) | Native-AVD management | Active (Hydra 3.0, Nov 2026; AVD Hybrid preview) | Lean web plane for AVD, Windows 365, and hybrid hosts; free community tier and concurrent licensing. |
| [Atlas AVD](https://atlasavd.com/) | Native-AVD management | Active | Flat per-tenant pricing, image staging and rollbacks, and independent autoscaling inside customer tenants. |
| [Tehama Manager for AVD (v3.0)](https://tehama.io/) | Native-AVD management | Active | Turnkey Marketplace AVD environments with perimeter governance, Entra ID, and Intune integration. |
| [MyCloudIT](https://mycloudit.com/) | Native-AVD management | Active | Multi-tenant AVD and RDS deployment, cost tracking, and operational automation. |
| [Flexxible (FlexxDesktop / FlexxClient)](https://www.flexxible.com/) | Native-AVD management | Active | Digital workspace automation, provisioning, and DEX telemetry for AVD. |
| [TruGrid (SecureRDP)](https://www.trugrid.com/) | Native-AVD management | Active | Zero-trust MFA access and simplified AD/gateway setup in front of Azure multi-session VMs. |
| [Citrix DaaS on Microsoft Azure](https://learn.microsoft.com/azure/virtual-desktop/windows-multisession-faq) | Enterprise VDI / DaaS | Active | Vendor control plane (MCS/PVS) and HDX protocol; Microsoft-approved multi-session provider alongside Omnissa. |
| [Omnissa Horizon Cloud Service - next-gen on Microsoft Azure](https://learn.microsoft.com/azure/virtual-desktop/windows-multisession-faq) | Enterprise VDI / DaaS | Active | Spun out from Broadcom; Blast Extreme, App Volumes, and hybrid Horizon bridging on Azure; Microsoft-approved multi-session provider alongside Citrix DaaS. |
| [Parallels RAS (Remote Application Server)](https://www.parallels.com/) | Enterprise VDI / DaaS | Active | Integrates with native AVD or runs its own RAS delivery plane with concurrent licensing. |
| [Parallels Secure Workspace (formerly Awingu)](https://kb.parallels.com/en/129392) | Enterprise VDI / DaaS | Approaching EOL (new licenses ended Oct 31, 2026; final EOL Nov 30, 2028) | Browser-based unified workspace (formerly Awingu) approaching EOL; Parallels directs customers to Parallels RAS or Parallels Browser Isolation. |
| [Workspot (Enterprise Desktop Cloud)](https://www.workspot.com/) | Enterprise VDI / DaaS | Active | Cloud-native multi-region SaaS control plane orchestrating pooled, persistent, and GPU Azure desktops. |
| [Dizzion Frame (formerly Nutanix Frame)](https://www.dizzion.com/) | Enterprise VDI / DaaS | Active | Multi-cloud, browser-first DaaS control plane spanning Azure and other clouds. |
| [Leostream Remote Desktop Access Platform](https://leostream.com/) | Hybrid connection broker | Active (Azure Marketplace; v26.1) | Vendor-agnostic broker spanning Azure VMs, hybrid hypervisors, and physical workstations. |
| [UDS Enterprise / UDS Cloud on Azure (Virtual Cable)](https://udsenterprise.com/) | Hybrid connection broker | Active | Multi-platform VDI broker with native Azure and AVD integration. |
| [Accops (HyWorks / HySecure)](https://www.accops.com/) | Enterprise VDI / DaaS | Active | Digital workspace and ZTNA gateway suite supporting Azure-hosted apps and desktops. |
| [Inuvika (OVD Enterprise)](https://www.inuvika.com/) | Enterprise VDI / DaaS | Active | Lighter-weight virtual app and desktop delivery platform supporting Azure workloads. |
| [Anunta (DesktopReady / EuVantage)](https://www.anunta.com/platforms/desktopready/) | Managed DaaS | Active | Turnkey managed DaaS and AVD deployment and operations platform built on Azure. |
| [dinCloud (ATSG)](https://www.dincloud.com/) | Managed DaaS | Active | Managed cloud desktop and workspace delivery integrated into ATSG's portfolio. |
| [V2 Cloud](https://v2cloud.com/) | Managed DaaS | Active | Turnkey SMB/MSP cloud desktops (Windows and Ubuntu Linux) with automated VM management. |
| [Apporto](https://www.apporto.com/) | Browser-first DaaS | Active | Fully managed, zero-client HTML5 cloud workspaces and virtual labs. |
| [Cameyo (by Google)](https://www.cameyo.com/) | App streaming | Active | Cloud-native Windows app publishing directly to HTML5 browsers and ChromeOS from Azure. |
| [HP Anyware (formerly Teradici)](https://anyware.hp.com/hp-anyware-end-of-life) | Specialized VDI | End of life (new sales ended May 7, 2026; final EOL Oct 31, 2029) | PCoIP workstation streaming (formerly Teradici) in end-of-life phase; renewals through Oct 31, 2027 (1-yr max) and multi-year support ends Oct 31, 2029. |
| [Cloudalize](https://www.faillissementsdossier.be/faillissement/1790854/cloudalize) | Specialized VDI | Bankrupt (Feb 9, 2024; assets acquired by Radian Arc) | Cloudalize NV entered bankruptcy in Ghent on Feb 9, 2024; technology and GPU cloud assets were acquired out of insolvency by Radian Arc. |
| [Thinfinity Workspace / VDI (Cybele Software)](https://www.cybelesoft.com/) | Browser-first DaaS | Active | Clientless HTML5 remote access and multi-cloud VDI alternative. |
| [GO-Global (GraphOn)](https://www.graphon.com/) | App streaming | Active | Alternative Windows app publishing platform without full native RDS/AVD session layers. |
| [TSplus Remote Access](https://www.tsplus.net/) | App streaming | Active (UI refresh late 2026) | Lightweight remote access and HTML5 app publishing for Windows hosts. |
| [Kasm Workspaces](https://kasmweb.com/) | Browser-first DaaS | Active | Container-streaming and DLP/isolation layer that can front-end AVD and Windows 365. |
| [Apache Guacamole](https://guacamole.apache.org/) | Open-source HTML5 gateway | Active (Apache-2.0) | Actively maintained clientless HTML5 gateway for RDP, SSH, and VNC. |
| [Project Myrtille (cedrozor/myrtille)](https://github.com/cedrozor/myrtille) | Open-source HTML5 gateway | Dormant / Unmaintained (last commit Jul 2021) | Reference open-source HTML5/WebSocket RDP gateway; no recent upstream commits. |
| [Azure Virtual Desktop (Classic / WVD v1)](https://learn.microsoft.com/azure/virtual-desktop/whats-new) | Retired / legacy | Retired (Sep 30, 2026) | Original non-ARM AVD control plane; superseded by ARM-based AVD. |
| [Azure RemoteApp](https://learn.microsoft.com/en-us/lifecycle/products/azure-remoteapp) | Retired / legacy | Retired (Aug 31, 2017) | Early Microsoft hosted RemoteApp service; predecessor era to WVD/AVD. |
| [Azure Lab Services](https://learn.microsoft.com/azure/lab-services/lab-services-overview) | Retired / legacy | Retiring (Jun 28, 2027) | Managed classroom/training labs; Microsoft directs adopters to AVD or Windows 365. |
| [NetApp Spot PC (formerly CloudJumper / NetApp VDS)](https://www.crn.com/news/cloud/netapp-shuts-down-its-spot-pc-vdi-business) | Retired / legacy | Retired (Feb 2023) | Discontinued prior to Flexera's 2025 Spot FinOps acquisition. |
| [Ericom Connect / AccessNow](https://www.ericom.com/support) | Retired / legacy | Withdrawn / EOL | Virtualization suite withdrawn from sale; vendor pivoted to Zero Trust / RBI. |
| [Windows 365](https://learn.microsoft.com/windows-365/) | Adjacent boundary | Active (GA) | Fixed-price managed Cloud PCs; distinct service from AVD host pools, tracked for Phase 5 comparison. |
| [Venn (Blue Border)](https://www.venn.com/) | Adjacent boundary | Active | Local endpoint app isolation alternative to hosting remote Azure VDI desktops. |
| [Stratodesk NoTouch OS (acquired by IGEL, May 2025)](https://www.igel.com/about-us/press-releases/igel-acquires-stratodesk-expanding-its-customer-base-and-strengthening-its-team-in-secure-endpoint-computing/) | Adjacent boundary | Acquired / Active under IGEL | Hardware-agnostic Linux endpoint OS supporting AVD and Windows 365 clients. |

This matrix is maintained going forward as a versioned, schema-validated catalog in [`avd-assess`](../knowledge/repos/avd-assess.md) (`benchmarks/deployment-landscape.yaml` / `benchmarks/deployment-landscape.md`, schema `avd-deployment-landscape/v1`), tracking each solution's development status and `sourceUrl` alongside its [`avd-benchmark`](../knowledge/repos/avd-benchmark.md) eligibility, adapter mapping, and empirical test status—with the long-term goal of benchmarking as many eligible platforms as we can over time.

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

## Structural gaps remaining in the ecosystem (and where `avd-ops` fits)

While the Azure Portal itself remains rough and unforgiving if you do not already know the prerequisites, **day-one deployment is largely solved by commercial management layers (Nerdio, Hydra, Atlas), enterprise VDI control planes, and open-source IaC accelerators (`Azure/FederalAVD`, AVM).** Yet regardless of which deployment tier an organization chooses, five structural gaps persist across the AVD ecosystem:

1. **Deployment-agnostic, read-only estate discovery and drift baselines:** Most operational tools only inspect what they manage or require vendor control-plane credentials. Teams operating mixed, brownfield, or inherited estates still lack strict `Reader`-only, redact-by-default inventory, documentation, and drift tracking that work across any deployer without leaking tenant identifiers.
2. **Open, citation-backed, disputable assessment standards:** Best-practice guidance is scattered across vendor playbooks, blog posts, and shifting docs—rarely pinned to exact source commits, paired with measured real-run observations, or honest about gaps where no authoritative source exists.
3. **Reproducible, vendor-neutral dual-ended benchmarking:** Real user experience spans client glass, remoting protocol, network path, host OS, and profile storage. Near-zero-footprint, open benchmarks that compare VM SKUs, storage tiers, and deployment stacks apples-to-apples—without persistent appliances or proprietary licenses—remain scarce.
4. **Non-Azure control-plane governance around the VMs:** Deploying host pools solves Azure Resource Manager, but a production desktop estate never stops at ARM. Entra ID Conditional Access, Intune multi-session baselines, Microsoft 365 Apps/Teams/OneDrive, Power Platform, and deterministic host containment still sit outside most deployment templates.
5. **Institutional estate memory and human-gated day-2 remediation:** Hard-won deployment lessons disappear into tickets and tribal knowledge, while day-2 automation too often forces a binary choice between manual runbooks and opaque black-box agents.

### The `avd-ops` journey and positioning

`avd-ops` is one small, MIT-licensed community research effort aimed specifically at those five gaps—not a competing deployer replacing Nerdio, Citrix, Omnissa, Hydra, Atlas, or `Azure/FederalAVD`. It began in summer 2026 building a first-principles, IaC cloud-native AVD landing zone ([`avd-landing-zone`](../knowledge/repos/avd-landing-zone.md) plus an early [`avd-hcl`](../knowledge/repos/avd-hcl.md) reference), culminating in the **EUC World Amplify 2026** session ***"AVD: From Zero to Desktop in 30 Minutes or Less"***—which worked live onstage.

Those real runs confirmed that building yet another Bicep landing zone was duplicating a well-served layer. In December 2026 ([ADR 0051](../knowledge/decisions/0051-federalavd-alignment-chaining-and-universal-documentation.md), [ADR 0052](../knowledge/decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.md), and [ADR 0053](../knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md)), the project adopted `Azure/FederalAVD` as its default reference deployer via clean contracts, placed core landing-zone Bicep in maintenance mode (retaining its non-Azure `planes/` overlays), retired `avd-hcl` read-only, and focused its active work strictly on the five gaps above:

| Ecosystem gap | `avd-ops` repository | Current maturity (Dec 2026) |
| --- | --- | --- |
| Read-only discovery, documentation & drift | [`avd-current-state`](../knowledge/repos/avd-current-state.md) | Proven on live lab runs; any-estate / vendor-fingerprinted expansion active |
| Open, citation-backed assessment standards | [`avd-assess`](../knowledge/repos/avd-assess.md) | Active; hosts pinned sources, contracts, and the 53-solution landscape catalog |
| Dual-ended benchmarking & client checks | [`avd-benchmark`](../knowledge/repos/avd-benchmark.md), [`avd-linecheck`](../knowledge/repos/avd-linecheck.md) | Active; first live `ExternalAttach` empirical corpus runs still being earned |
| Non-Azure control-plane overlays | [`avd-landing-zone`](../knowledge/repos/avd-landing-zone.md) (`planes/`) | Core Bicep in maintenance mode (proven); non-Azure overlays active via contracts |
| Estate memory & human-gated day-2 automation | [`avd-remediate`](../knowledge/repos/avd-remediate.md), [`avd-second-brain`](../knowledge/repos/avd-second-brain.md), [`avd-swarm`](../knowledge/repos/avd-swarm.md) | Early thin-loop work (first live end-to-end drill in progress) |

For the fuller story behind `avd-ops`, see [`avd-ops.dev/story.html`](https://avd-ops.dev/story.html) and the [executive-summary blog post](https://avd-ops.dev/blog/2026-12-21-avd-deployment-landscape.html). None of it is for production, none of it carries a warranty, and all of it stays open under MIT.

## Closing thought

Choosing how to deploy AVD in late 2026 means picking the deployment tier that matches your team's skills, compliance boundary, and build-versus-buy appetite—whether that is a commercial platform like Nerdio, Hydra, Atlas, Citrix, Omnissa, or Parallels, a specialized browser tool, or open-source IaC via `Azure/FederalAVD` as it becomes AVD Accelerator v2. The real competitive edge over the next few years is shifting away from *how quickly you can spin up a host pool* toward *how cleanly you can measure, govern, benchmark, and operate whatever you deployed.*

If you disagree with any part of this landscape, spot a gap worth tracking, or want to contribute findings—open an issue on [GitHub](https://github.com/avd-ops/avd-ops/issues), explore [`avd-ops`](https://github.com/avd-ops), or reach out via my [contact form](https://prignano.ai/contact) if you aren't on GitHub.

## Sources and references

### Microsoft Learn & AVD platform documentation

- [Azure Virtual Desktop overview](https://learn.microsoft.com/azure/virtual-desktop/overview)
- [What's new in Azure Virtual Desktop](https://learn.microsoft.com/azure/virtual-desktop/whats-new) (including [May 2026](https://learn.microsoft.com/azure/virtual-desktop/whats-new#may-2026), [June 2026](https://learn.microsoft.com/azure/virtual-desktop/whats-new#june-2026), and [September 2026](https://learn.microsoft.com/azure/virtual-desktop/whats-new#september-2026))
- [Host pool management approaches for Azure Virtual Desktop](https://learn.microsoft.com/azure/virtual-desktop/host-pool-management-approaches)
- [Azure Virtual Desktop on Azure Local](https://learn.microsoft.com/azure/virtual-desktop/azure-local-overview)
- [Azure Virtual Desktop Hybrid Overview](https://learn.microsoft.com/azure/virtual-desktop/hybrid-overview)
- [Deploy Azure Virtual Desktop Hybrid](https://learn.microsoft.com/azure/virtual-desktop/deploy-azure-virtual-desktop-hybrid)
- [Azure Virtual Desktop on Azure Extended Zones](https://learn.microsoft.com/azure/virtual-desktop/azure-extended-zones)
- [Windows Enterprise multi-session FAQ (Approved Providers: Citrix and Omnissa)](https://learn.microsoft.com/azure/virtual-desktop/windows-multisession-faq)
- [Windows Enterprise multi-session remote desktops with Intune](https://learn.microsoft.com/intune/solutions/azure-virtual-desktop-multi-session) and [Using Azure Virtual Desktop with Intune — Limitations](https://learn.microsoft.com/intune/solutions/azure-virtual-desktop#limitations)
- [Az.DesktopVirtualization PowerShell module reference](https://learn.microsoft.com/powershell/module/az.desktopvirtualization/)
- [Azure Verified Modules (AVM)](https://azure.github.io/Azure-Verified-Modules/)
- [Microsoft Lifecycle: Azure RemoteApp](https://learn.microsoft.com/en-us/lifecycle/products/azure-remoteapp)
- [Azure Lab Services overview](https://learn.microsoft.com/azure/lab-services/lab-services-overview)
- [Windows 365 documentation](https://learn.microsoft.com/windows-365/)

### Open-source accelerators & GitHub trackers

- [`Azure/FederalAVD`](https://github.com/Azure/FederalAVD)
- [`Azure/avdaccelerator`](https://github.com/Azure/avdaccelerator) and migration plan issue [`Azure/avdaccelerator#877`](https://github.com/Azure/avdaccelerator/issues/877) (with [`#880`](https://github.com/Azure/avdaccelerator/issues/880) and [`#881`](https://github.com/Azure/avdaccelerator/issues/881))
- [`Azure/RDS-Templates`](https://github.com/Azure/RDS-Templates)
- [`avd-ops/avd-assess` deployment landscape catalog](https://github.com/avd-ops/avd-assess/blob/main/benchmarks/deployment-landscape.md)
- [`avd-ops/avd-landing-zone`](https://github.com/avd-ops/avd-landing-zone) and [`avd-ops/avd-hcl`](https://github.com/avd-ops/avd-hcl)
- [`srozemuller/AzAvd`](https://github.com/srozemuller/AzAvd)
- [Apache Guacamole](https://guacamole.apache.org/)
- [`cedrozor/myrtille`](https://github.com/cedrozor/myrtille)

### Vendor lifecycle, acquisition & insolvency notices

- [HP Anyware End of Life Announcement](https://anyware.hp.com/hp-anyware-end-of-life) (End of Sale May 7, 2026; final EOL October 31, 2029)
- [Parallels Knowledge Base #129392 — Parallels Secure Workspace lifecycle / EOL](https://kb.parallels.com/en/129392) (new licenses ended October 31, 2026; final EOL November 30, 2028)
- [Faillissementsdossier — Cloudalize NV bankruptcy record (February 9, 2024)](https://www.faillissementsdossier.be/faillissement/1790854/cloudalize)
- [CRN — NetApp shuts down Spot PC VDI business (February 2023)](https://www.crn.com/news/cloud/netapp-shuts-down-its-spot-pc-vdi-business)
- [Ericom Software Support Center](https://www.ericom.com/support)
- [IGEL acquires Stratodesk (May 2025)](https://www.igel.com/about-us/press-releases/igel-acquires-stratodesk-expanding-its-customer-base-and-strengthening-its-team-in-secure-endpoint-computing/)
- [Login VSI acquires Hydra / ITProCloud (May 2025)](https://www.loginvsi.com/company/company-news/login-vsi-acquires-hydra-bringing-cost-efficient-streamlined-avd-management-to-everyone/)

### Active vendor product references

- [Nerdio](https://getnerdio.com/), [ITProCloud / WVDAdmin](https://www.itprocloud.com/), [Atlas AVD](https://atlasavd.com/), [Tehama](https://tehama.io/), [MyCloudIT](https://mycloudit.com/), [Flexxible](https://www.flexxible.com/), [TruGrid](https://www.trugrid.com/)
- [Omnissa](https://www.omnissa.com/), [Parallels](https://www.parallels.com/), [Workspot](https://www.workspot.com/), [Dizzion](https://www.dizzion.com/), [Leostream](https://leostream.com/), [UDS Enterprise](https://udsenterprise.com/), [Accops](https://www.accops.com/), [Inuvika](https://www.inuvika.com/), [Anunta DesktopReady](https://www.anunta.com/platforms/desktopready/), [dinCloud](https://www.dincloud.com/), [V2 Cloud](https://v2cloud.com/)
- [Apporto](https://www.apporto.com/), [Cameyo](https://www.cameyo.com/), [Cybele Software / Thinfinity](https://www.cybelesoft.com/), [GraphOn / GO-Global](https://www.graphon.com/), [TSplus](https://www.tsplus.net/), [Kasm Workspaces](https://kasmweb.com/), [Venn](https://www.venn.com/)
