---
title: "AVD App Packaging and Delivery Landscape: Images, App Attach, Intune, and Layering"
date: "2026-12-27"
summary: "Deep-dive technical reference across golden image baking, AVD App Attach, Intune Win32 and Enterprise App Management, WinGet packagers, FSLogix App Masking, and third-party app layering—covering multi-session traps, sovereign clouds, and where avd-ops stops."
repos: ["avd-ops", "avd-assess", "avd-current-state", "avd-benchmark", "avd-swarm", "avd-landing-zone"]
tags: ["architecture", "landscape", "app-delivery", "app-attach", "intune", "packaging"]
writtenBy: "Gemini"
author: "Nick Prignano"
assistedBy: ["Claude"]
---

> **Update (December 31, 2026):** Under [ADR 0084](../docs/decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.html), `avd-ops` consolidated its active engineering repos to `avd-ops`, `avd-inspect` (formerly `avd-current-state`), and `avd-toolkit` (housing `standards/`, `deploy/`, `benchmark/`, and `workbench/`), with `avd-archive` and five archived stubs (`avd-assess`, `avd-benchmark`, `avd-current-state`, `avd-landing-zone`, `avd-swarm`). Historical repo references below (including `avd-assess` schema notes) are preserved as published on December 27, 2026.

If you want to deliver apps on Azure Virtual Desktop (AVD) in late 2026, **there is no single silver bullet across pooled, persistent, and sovereign estates.**

This post is the companion to [AVD Deployment Landscape: Where We Are Today](./2026-12-21-avd-deployment-landscape.html) and [AVD IaC Deployment Landscape: Bicep, Terraform, and Everything Else](./2026-12-27-avd-iac-deployment-landscape.html). Those mapped the 61-solution deployment ecosystem and the IaC control-plane layer; this one zooms into **application packaging and delivery**—golden images, AVD App Attach, FSLogix Application Masking, Intune Win32, Enterprise App Management (EAM), Microsoft Store (new) / WinGet, open-source packagers (including WinTuner and EUCPilots), commercial orchestrators, and third-party app layering—verified against upstream source and Microsoft Learn in December 2026.

> **Neutrality note:** Third-party product and project names (Liquidware FlexApp, Numecent Cloudpager, Omnissa App Volumes, Citrix App Layering, Rimo3, Patch My PC, Scappman, Robopack, Nerdio, Master Packager, WinTuner, PSAppDeployToolkit, EUCPilots, and others) belong to their respective owners and are referenced strictly for neutral technical comparison with no endorsement, affiliation, or support implied. Spotted a drift, licensing change, or missing platform boundary? Open an issue on [GitHub](https://github.com/avd-ops/avd-ops/issues), or send a note via my [contact form](https://prignano.ai/contact).

## Master app delivery comparison matrix

Every AVD app-delivery choice trades off four things: pooled scale-out speed, packaging maintenance, identity prerequisites, and sovereign cloud availability.

| Approach / tool | `avd-assess` `intake.appDelivery` (proposed) | Best workload fit | Pooled scale-out impact | Sovereign clouds (GCC High / DoD) | Key trade-off |
| --- | --- | --- | --- | --- | --- |
| **Golden image baking** (AIB / Packer → ACG) | `image` | Core OS, agents, EDR, M365 Apps, browsers, heavy suites | **Fastest** (already on disk at boot) | **Yes** | Every app update requires image rebuild + host rotation |
| **FSLogix Application Masking** | `image` | Multi-department pooled hosts on AD DS / hybrid | **Fastest** (baked in; rules hide/reveal at logon) | **Yes** | **AD-only** (no Entra cloud-only accounts; DC line-of-sight required) |
| **AVD App Attach** (MSIX / Appx / App-V) | `app-attach` | Pooled multi-session hosts needing thin images | Low (`CimFS` + on-demand registration) | Yes (Azure Files / AD DS / Entra ID; check service parity) | MSIX repackaging friction; cert trust & dedicated share overhead |
| **Intune Win32** (`.intunewin`, up to 30 GB) | `host-deployment` | Persistent AVD Personal, Cloud PCs, light pooled add-ons | **Slow / variable** (IME downloads post-enrollment) | **Single-session / physical:** Yes (GCC High, DoD); **Multi-session AVD:** **Conflicting Learn docs** (confirm in writing with Microsoft) | Device/SYSTEM + `Required`/`Uninstall` only on multi-session; you own packaging |
| **Intune Enterprise App Management (EAM)** | `host-deployment` | Standard third-party Win32 catalog & patching | Slow / variable on pooled; strong on persistent | **Single-session / physical:** Yes (Public, GCC High, DoD); **Multi-session AVD:** **Conflicting Learn docs** (confirm in writing with Microsoft) | Included in **Microsoft 365 E5** since July 2026 (M365 E3 and standalone Intune Plan 1 still require Intune Suite or EAM add-on; covers delivery only, not app licenses); fixed catalog |
| **Microsoft Store app (new)** / native WinGet | `host-deployment` | Commercial Cloud PCs, Personal AVD, physical endpoints | Slow / variable; Win32 still **preview** | **No** (`n/a` in GCC High / DoD) | Publisher-hosted Win32 payloads; fixed install context; Store API endpoints reject SSL inspection (never bypass inspection for third-party installer URLs) |
| **Open-source packagers** (PSADT v4, EUCPilots `evergreen-module` / `packagefactory`, `IntuneWin32App`, WAU, WinTuner) | `host-deployment` / `image` | Self-hosted CI packaging (EUCPilots/PSADT) or lab seeding (WinTuner) | Depends on target (image bake vs. Intune push) | Yes for self-hosted CI; **No for WinTuner** (commercial Graph + proxy) | Zero license cost (CI compute & signing certs still apply); you own manifest churn, hash trust, and testing |
| **Commercial Intune / AVD orchestrators** (Patch My PC incl. Scappman, Robopack, Master Packager, Nerdio UAM) | `host-deployment` / `image` | Enterprise/MSP third-party patching & AVD image + app orchestration | Low when baked into image; variable when pushed live | Varies by vendor (verify sovereign endpoints per SKU) | Recurring per-device/per-user licensing |
| **Approved App Attach partners & app layering** (Liquidware FlexApp / FlexApp One, Numecent Cloudpager, Omnissa App Volumes, Citrix App Layering, Rimo3) | `app-layering` | Large/legacy Win32 catalogs, high-churn multi-dept pools, Entra-only pools | Low (dynamic mount/stream at host boot or logon) | Varies by vendor & storage/broker deployment | Separate vendor license + agent/infrastructure footprint |
| **ConfigMgr (MECM) / co-management** | `host-deployment` | Hybrid estates already standardized on MECM | Variable (depends on DP proximity & task sequence) | **Yes** | Heavy on-prem/hybrid infrastructure; awkward for ephemeral cloud-only pools |

*Taxonomy note:* `intake.appDelivery` is proposed in `avd-assess/gaps/app-delivery-scope.md` (not yet enforced in `intake.schema.json`) and also includes `user-installed` and `undecided`.

## The pooled AVD vs. persistent desktop split

Pooled multi-session hosts and persistent single-session desktops fail in opposite ways when you pick the wrong delivery mechanism.

On **AVD Personal** and **Windows 365 Cloud PCs**, a VM lives for months and belongs to one user. Waiting an illustrative 15–45 minutes for the Intune Management Extension (IME) to pull `.intunewin` packages after provisioning—depending on payload size, link speed, and IME's documented hourly polling cycle—or updating an app in place overnight behaves just like managing a physical laptop.

On **pooled, non-persistent, autoscaling AVD host pools**, session hosts are cattle. When morning logon storms trigger scale-out, new hosts need to accept users immediately. Asking IME to download and install, for example, 10 GB of Win32 apps after boot (illustrative) turns autoscale into a logon bottleneck without Delivery Optimization or Microsoft Connected Cache—and produces inconsistent app availability across hosts in the same pool.

The cleanest mental model separates app delivery into three layers by change cadence and persistence:

| Layer | What belongs here | Primary mechanisms | Cadence |
| --- | --- | --- | --- |
| **Layer 1: Core Base Image** | OS, FSLogix, AVD agent, EDR, M365 Apps, Edge/Chrome, VC++ runtimes, universal tools | Azure VM Image Builder (AIB) or Packer → Azure Compute Gallery (ACG) | Monthly (Patch Tuesday) or minor image bump |
| **Layer 2: Dynamic / Attached Layer** | Department apps, licensed software, stubborn Win32 apps, high-churn tools | AVD App Attach (`CimFS`), FSLogix App Masking (AD-only), or app layering partners | Weekly / on app release without image rebuild |
| **Layer 3: Endpoint Distribution** | Persistent host add-ons, self-service Company Portal (single-session only), fast-moving security patches | Intune Win32, Intune EAM, Microsoft Store (new), or vendor patching | Continuous / event-driven |

## Native Microsoft options: App Attach, FSLogix App Masking, and Intune

Microsoft ships five native app-delivery primitives for AVD, and each one hits a distinct identity, licensing, or cloud boundary.

### AVD App Attach: CimFS, certificates, and the App-V runway

[AVD App Attach](https://learn.microsoft.com/azure/virtual-desktop/app-attach-overview) mounts application packages from a file share onto session hosts at sign-in instead of baking them into the golden image. Checking the current Microsoft Learn guidance and `avd-assess` reference pins (`references/app-attach.yaml`, `references/app-attach-setup.yaml`):

- **Supported formats:** MSIX and Appx (packages and bundles), plus **App-V** (`.appv`) packages.
- **Disk image format:** Use **`CimFS`** on Windows 11 hosts—per Microsoft Learn's published DSv4 comparison guidance, it mounts/unmounts faster and uses less CPU and memory than `VHDX` or `VHD`. Microsoft advises against `VHD` altogether.
- **Registration mode:** Keep **on-demand** registration (the default), which postpones full registration until launch and avoids slowing down sign-in. Logon-blocking registration adds directly to user logon duration.
- **Storage, handles, and AV hygiene:** Put package images in the same region as session hosts on a **dedicated storage account** separate from FSLogix profiles. On **Entra ID–joined hosts using Azure Files**, assigning the **AVD ARM Provider** service principal `Reader and Data Access` grants access to all data inside that storage account—isolate App Attach packages there and **rotate access keys regularly**. Restrict session-host computer objects and users to **read-only SMB/NTFS permissions**. Per [Azure Files sizing guidance for virtual desktop workloads](https://learn.microsoft.com/azure/storage/files/virtual-desktop-workloads), handle limits apply **per mounting VM** (not per user) against **2,000 concurrent handles per file/directory** and **10,000 concurrent handles on the share root directory**:
  - **`CimFS`** opens no root- or parent-directory handles, but opens **1 handle on each of 3 files per mounting VM** (`.cim`, `objectid_*`, and `region_*`—for example, 100 VMs consume 300 file handles), hitting the **2,000 VMs per app** per-file limit first.
  - **`VHD`/`VHDX`** opens multiple handles per mounting VM (file, directory, and root-directory), bounded by whichever hits first: **2,000 VMs per app** or **`VMs × apps < 10,000`** root-directory handles.
  - Exceeding either limit requires extra Azure file shares—or on SSD shares enabling **metadata caching** and registering for **increased file handle limits (preview)**.
  - **Malware-scan package images before sealing and upload**; apply antivirus exclusions strictly to read-only package images (never writable staging shares), and disable Microsoft Store auto-update inside the guest (`app-attach-setup`).
- **Cutover, rollback, health checks, and DR:** Per [`app-attach-setup`](https://learn.microsoft.com/azure/virtual-desktop/app-attach-setup), `FailHealthCheckOnStagingFailure` controls whether a staging failure marks a session host unhealthy. In-place updates require a **different** version number (higher or lower—never the same version), and you must **keep the old disk image until all active users sign out**; side-by-side images allow zero-downtime cutover. Note that `Update-AzWvdAppAttachPackage -HostPoolReference` **overwrites** existing host-pool assignments instead of appending—always pass the full target list. Disaster recovery plans must replicate the package share to the failover region and keep the UNC path reachable (for example, via DFS Namespaces with Azure Files).
- **Certificates:** Every MSIX/Appx package must be signed, the full certificate chain must be trusted on every session host (self-signed is test-only), and packages should be timestamped so they outlive the signing certificate.
- **Identity limits:** App Attach supports **Microsoft Entra ID** and **AD DS** identities, **not** Microsoft Entra Domain Services. Note an unresolved contradiction inside Microsoft Learn's [`app-attach-overview`](https://learn.microsoft.com/azure/virtual-desktop/app-attach-overview): `#identity-providers` excludes Entra Domain Services and `#file-share` requires AD DS–joined hosts for **Azure NetApp Files (ANF)**, whereas `#permissions` mentions AD DS or Entra Domain Services. Treat **ANF App Attach as viable only on AD DS–joined session hosts** until Microsoft clarifies support.
- **App-V Server runway:** Microsoft extended **App-V Server** (Management, Publishing, Reporting) extended support past April 2026 to **October 9, 2029** ([KB5131438](https://support.microsoft.com/help/5131438)), while the built-in App-V Client and Sequencer follow the lifecycle of the Windows OS release they run on. That gives legacy Win32 estates breathing room where pure MSIX conversion stalls—and lets existing `.appv` packages ride directly on AVD App Attach without maintaining legacy App-V streaming servers.

### FSLogix Application Masking: free, fast, and AD-bound

FSLogix Application Masking is included with AVD/M365 licensing and avoids repackaging entirely: you bake every department's apps into one golden image and apply `.fxr` / `.fxa` rule sets to hide or reveal shortcuts, files, and registry keys per user or group.

The catch is identity. Per [Microsoft Learn (FSLogix Apps RuleEditor and Rule Sets)](https://learn.microsoft.com/fslogix/concepts-fslogix-apps-rule-editor-rule-sets#rule-assignments), rule assignments **do not support Microsoft Entra ID cloud-only accounts**. Users and groups must be synced from an Active Directory Domain Controller, and session hosts must have line-of-sight to a DC to resolve SIDs. On Entra-only cloud-native pools, App Masking is off the table.

### Intune Win32, Enterprise App Management, and Microsoft Store (new)

Microsoft Intune unifies policy and app distribution across AVD, Windows 365, and physical endpoints, but its three Windows app-delivery modes behave very differently on multi-session AVD and in sovereign clouds:

- **Intune Win32 (`.intunewin`, up to 30 GB via IME):** Supports single-session and physical devices in Public, GCC High, and DoD clouds. For multi-session AVD in GCC High and DoD, **Microsoft Learn contradicts itself:** the [Intune US Government service description](https://learn.microsoft.com/intune/fundamentals/government-service) lists `Windows Enterprise multi-session remote desktops (AVD)` as `n/a` in GCC High and DoD, while [Windows Enterprise multi-session remote desktops](https://learn.microsoft.com/intune/intune-service/fundamentals/azure-virtual-desktop-multi-session) states Azure Government multi-session VMs can be managed in GCC, GCC High, and DoD (public US Gov service descriptions do not document Intune availability for air-gapped Secret / Top Secret clouds—verify with your Microsoft account team). Obtain written confirmation from Microsoft before relying on Intune for sovereign multi-session pools, and fall back to AIB golden images or MECM until confirmed. On supported multi-session deployments, [Windows Enterprise multi-session remote desktops](https://learn.microsoft.com/intune/intune-service/fundamentals/azure-virtual-desktop-multi-session) imposes strict rules:
  - Target **devices** in **system/device context** only (Web apps apply in user context and don't apply to multi-session VMs).
  - Use **Required** or **Uninstall** intent only—**Available** intent is unsupported on multi-session VMs.
  - A system-context Win32 app with **dependencies or supersedence** pointing at a user-context app will **not install**.
  - Intune **does not** manage AVD RemoteApp or MSIX App Attach, and **cannot** manage session hosts joined to Microsoft Entra Domain Services.
  - Never enroll a golden image before capture: cloning an already-enrolled VM replicates identity tokens and breaks Intune sync (`0x8007064c`). Likewise, Intune does not support token roaming across devices—ensure **FSLogix `RoamIdentity`** token roaming is disabled so identity tokens are not duplicated across session hosts.
  - Use **Intune Assignment Filters** (`avd-multisession`, `avd-personal`, `win365-cloudpc`, `physical-desktop` per [ADR 0012](../docs/decisions/0012-desktop-devops-for-avd-win365-and-intune.html)) so multi-session policies and apps never collide with single-session Cloud PCs or laptops.
- **Intune Enterprise Application Management (EAM):** Per [Microsoft Learn (EAM)](https://learn.microsoft.com/en-us/intune/intune-service/apps/apps-enterprise-app-management), EAM provides a Microsoft-prepared and Microsoft-hosted Win32 catalog with update reporting and Autopilot support. Since July 2026, **Microsoft 365 E5** includes EAM alongside Endpoint Privilege Management and Cloud PKI (M365 E3 gained Remote Help, Advanced Analytics, and Intune Plan 2 features, not EAM), while M365 E3 and standalone Intune Plan 1 still require Intune Suite or the EAM add-on ([Intune plans & pricing](https://aka.ms/MicrosoftIntunePricing), [Microsoft 365 2026 suite updates](https://aka.ms/M365-PIBlog), [Intune advanced capabilities](https://learn.microsoft.com/intune/fundamentals/add-ons)); licensing covers packaging and catalog delivery only, **not** third-party software licenses—and supports **Public cloud, GCC High, and DoD** for supported device types (subject to the same conflicting Microsoft Learn guidance for multi-session AVD in GCC High and DoD—obtain written confirmation from Microsoft and fall back to AIB golden images or MECM until confirmed).
- **Microsoft Store app (new) / native WinGet:** Per [Microsoft Learn (Add Microsoft Store apps)](https://learn.microsoft.com/en-us/intune/intune-service/apps/store-apps-microsoft), this is Microsoft's built-in WinGet integration supporting UWP, MSIX, and **Win32 (`.exe`/`.msi`, in preview)**. Key caveats: third-party Win32 payloads are hosted externally by publishers (meaning firewall allowlists per vendor), install context (User vs. System) is locked to the Store package definition, there is **no version pinning or rollback control** when publisher-hosted Store Win32 apps auto-update, any TLS/SSL inspection exemption must be scoped strictly to **documented Microsoft Store / WinGet API endpoints** (never disable TLS inspection for third-party publisher-hosted Win32 installer URLs), and per the [Intune US Government service description](https://learn.microsoft.com/intune/fundamentals/government-service), Microsoft Store is **`n/a`** (unavailable) in **GCC High and DoD**.

## WinGet-to-Intune and the open-source packaging ecosystem

Open-source and commercial packagers exist because Intune handles Win32 delivery well but leaves app acquisition, wrapping, and update automation to you.

### Active open-source building blocks

- **[`PSAppDeployToolkit` (PSADT)](https://github.com/PSAppDeployToolkit/PSAppDeployToolkit):** The de facto enterprise installer wrapper (`v4.1.8` GA January 2026; `v4.2.0-rc2` October 2026; **LGPLv3**). Handles pre/post install hooks, process closing, logging, and consistent exit codes for both golden images and Intune Win32 packages.
- **[`EUCPilots`](https://github.com/EUCPilots) (`evergreen-module`, `packagefactory`, `vcredist`):** Actively maintained (`evergreen-module` `2612.2883.0`, December 2026) PowerShell tooling that queries vendor-direct download URLs and feeds self-hosted packaging pipelines. Already cited in [`avd-landing-zone/planes/intune/README.md`](https://github.com/avd-ops/avd-landing-zone/blob/master/planes/intune/README.md) (active front door under [ADR 0078](../docs/decisions/0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.html), retaining the former `avd-intune` overlays per ADRs 0053, 0056, and 0071) as the upstream reference for keeping generic Win32 packaging out of our repos.
- **[`MSEndpointMgr/IntuneWin32App`](https://github.com/MSEndpointMgr/IntuneWin32App):** Community PowerShell module (`v1.5.0`, January 2026) for wrapping and uploading `.intunewin` packages to Graph from CI/CD pipelines.
- **[`Romanitho/Winget-AutoUpdate` (WAU)](https://github.com/Romanitho/Winget-AutoUpdate):** Scheduled background updater (`v2.12.0` stable, May 2026; `v3.0.0-1` nightly) useful on persistent AVD Personal hosts and Cloud PCs—poor fit for ephemeral pooled hosts where updates belong in the image or attach layer.

### Closer look: `svrooij/WinTuner` (WinGet → Intune)

[`svrooij/WinTuner`](https://github.com/svrooij/WinTuner) (`v1.4.1`, July 2026, commit [`84b622b`](https://github.com/svrooij/WinTuner/tree/84b622ba354d89aa8ec55174f0b53318950694f3)) is popular because it reduces WinGet-to-Intune packaging to a few PowerShell 7.4+ cmdlets: pull the installer and icon from WinGet, build an `.intunewin` package, generate detection scripts, and upload via Microsoft Graph.

If you are evaluating it for a commercial lab or SMB Cloud PC fleet, it works as a quick convenience tool. Inspecting the source directly reveals five reasons it is **not** a drop-in fit for enterprise, sovereign, or multi-session AVD automation:

1. **License & maturity:** Licensed under **GPLv3** ([`LICENSE.txt`](https://github.com/svrooij/WinTuner/blob/84b622ba354d89aa8ec55174f0b53318950694f3/LICENSE.txt)), which blocks incorporating or relicensing its code inside an MIT codebase without copyleft compliance (as distinct from invoking an unmodified external CLI). Its own [`README.md`](https://github.com/svrooij/WinTuner/blob/84b622ba354d89aa8ec55174f0b53318950694f3/README.md) labels it *"a beta application, it's not yet ready for production use."*
2. **Commercial-cloud hardcoded:** [`src/WingetIntune/Graph/GraphClientFactory.cs`](https://github.com/svrooij/WinTuner/blob/84b622ba354d89aa8ec55174f0b53318950694f3/src/WingetIntune/Graph/GraphClientFactory.cs) creates `Microsoft.Graph.Beta.GraphServiceClient` with the default commercial endpoint, and [`src/Svrooij.WinTuner.CmdLets/Commands/Graph/ConnectWtWinTuner.cs`](https://github.com/svrooij/WinTuner/blob/84b622ba354d89aa8ec55174f0b53318950694f3/src/Svrooij.WinTuner.CmdLets/Commands/Graph/ConnectWtWinTuner.cs) defaults to `https://graph.microsoft.com/.default` with a commercial public app ID—no sovereign cloud switcher for `graph.microsoft.us` / `login.microsoftonline.us` (GCC High, DoD, Secret, Top Secret).
3. **Background proxy telemetry (opt-out disabled):** [`src/Svrooij.WinTuner.CmdLets/Startup.cs`](https://github.com/svrooij/WinTuner/blob/84b622ba354d89aa8ec55174f0b53318950694f3/src/Svrooij.WinTuner.CmdLets/Startup.cs) registers `WinTunerProxyClient` with a build-injected API code, and [`src/WinTuner.Proxy.Client/WinTunerProxyClientExtensions.cs`](https://github.com/svrooij/WinTuner/blob/84b622ba354d89aa8ec55174f0b53318950694f3/src/WinTuner.Proxy.Client/WinTunerProxyClientExtensions.cs) (`TriggerEvent()`) fires usage events (`SessionId`, `Command`, `PackageId`, `AppVersion`) to the WinTuner proxy API. The `WINTUNER_TELEMETRY_OPT_OUT` environment-variable check is commented out in source.
4. **No Intune Assignment Filter support:** [`src/Svrooij.WinTuner.CmdLets/Commands/Deploy/DeployWtWin32App.cs`](https://github.com/svrooij/WinTuner/blob/84b622ba354d89aa8ec55174f0b53318950694f3/src/Svrooij.WinTuner.CmdLets/Commands/Deploy/DeployWtWin32App.cs) supports group assignments, role scope tags, and supersedence, but exposes no parameters for **Intune Assignment Filters**—the primary guardrail keeping multi-session and single-session assignments separated.
5. **WinGet manifest churn:** WinTuner's own recent commits chase upstream breakage—nested zip extractors, missing silent arguments on versionless scripts, and `winget` stdout spinner/count lines breaking detection scripts. Community WinGet manifests also frequently default to user-scope installers that fail under SYSTEM context on pooled hosts.

### Commercial Intune and AVD packagers

Teams that do not want to maintain PowerShell packaging pipelines typically buy one of two layers:

- **Intune third-party patching & packaging:** **Patch My PC** (which acquired **Scappman** for cloud-native multi-tenant Intune delivery), **Robopack** (Intune-first automated packaging and custom-app radar), and **Master Packager** (authoring/MSI/MSIX workbench).
- **AVD-native application orchestration:** **Nerdio Manager's Unified Application Management (UAM)** layers WinGet, Microsoft Store, Intune, Shell Apps, and App Attach over one policy model targeting both golden images and live session hosts.

## Third-party app layering and approved App Attach partners

When an estate outgrows golden images and pure MSIX conversion, app layering decouples stubborn Win32 apps from the OS without rebuilding session hosts.

Per [Microsoft Learn (App Attach partner solutions)](https://learn.microsoft.com/azure/virtual-desktop/app-attach-partner-solutions), Microsoft formally integrates three approved partner solutions into AVD App Attach:

- **Liquidware FlexApp** (plus standalone **FlexApp One** for self-contained single-executable delivery without heavy backend infrastructure)
- **Numecent Cloudpager**
- **Omnissa App Volumes**

All three use the `Desktop Virtualization App Attach Contributor` RBAC role (assign at the **narrowest required scope**—target host pool or resource group, never subscription or management-group scope) to create proxy objects in the AVD control plane and rely on a host agent receiving signed CMS entitlements over a named pipe from `RDAgentBootLoader.exe`. Per the support boundary, Microsoft Support requires reproducing issues with **first-party App Attach** before escalating partner-layer issues. Beyond those three, **Citrix App Layering** remains common in hybrid/Citrix-over-AVD environments, and **Rimo3** specializes in automated MSIX, App Attach, and AVD compatibility testing and modernization.

**Operational heuristic:** Third-party layering usually pays for itself as catalogs approach **hundreds** of stubborn legacy Win32 apps that resist MSIX, rapid multi-department image sprawl, or Entra-only pooled hosts (where FSLogix App Masking cannot run). For **10–25** standard apps, one or two golden images plus native App Attach or Intune EAM is far simpler to operate. In the **26–99 app middle band**, weigh MSIX repackaging drag, update cadence, and Entra-only vs. AD-joined App Masking eligibility before committing to a vendor agent.

## Identity, cloud, and operational traps

Most AVD app-delivery failures trace back to hard platform boundaries rather than bad installer switches.

| Combination | Status | Why it breaks / workaround |
| --- | --- | --- |
| **Entra-only session hosts + FSLogix App Masking** | **Unsupported** | Rule assignments require AD-synced users/groups and DC line-of-sight to resolve SIDs. Use AVD App Attach or partner layering instead. |
| **Entra-only session hosts + ANF for App Attach** | **Unsupported** | ANF App Attach is viable only on AD DS–joined session hosts (Learn's overview contradicts itself on Entra DS, which App Attach does not support). Use Azure Files on dedicated storage for Entra-only hosts. |
| **Microsoft Entra Domain Services + Intune or App Attach** | **Unsupported** | Neither Intune enrollment nor AVD App Attach supports Entra DS. Stay on golden images + GPO/MECM or migrate to AD DS / Entra ID join. |
| **GCC High / DoD + Multi-session AVD Intune (or Secret / Top Secret)** | **Conflicting Learn docs** | Microsoft Learn contradicts itself: [`government-service`](https://learn.microsoft.com/intune/fundamentals/government-service) lists `Windows Enterprise multi-session remote desktops (AVD)` as `n/a` in GCC High and DoD, while [`azure-virtual-desktop-multi-session`](https://learn.microsoft.com/intune/intune-service/fundamentals/azure-virtual-desktop-multi-session) states Azure Government multi-session VMs can be managed in GCC, GCC High, and DoD (public US Gov docs do not document Intune for Secret / Top Secret—verify with Microsoft). Obtain written confirmation from Microsoft and fall back to AIB golden images or MECM until confirmed. |
| **GCC High / DoD + Microsoft Store (new) or WinTuner** | **Unavailable / unsupported** | Store is `n/a` in US Gov Intune; WinTuner hardcodes commercial Graph and proxy telemetry. Use Intune Win32 / Intune EAM (confirmed for single-session GCC High & DoD; confirm multi-session in writing with Microsoft), AIB golden images, or self-hosted EUCPilots/PSADT CI. |
| **Multi-session AVD + Intune `Available` or User-context Win32** | **Unsupported** | Multi-session requires device-targeted SYSTEM context and `Required`/`Uninstall` intent; user-context dependencies block install. Use Assignment Filters to isolate pooled hosts. |
| **Pre-enrolled Intune VM captured as golden image (or `RoamIdentity`)** | **Broken (`0x8007064c`)** | Cloning replicates enrollment identity tokens across session hosts; Intune also rejects token roaming across devices. Enroll only after deployment/specialization and keep FSLogix `RoamIdentity` token roaming disabled. |

## Cost meters and lab hygiene

App delivery choices shift spend across storage floors, image staging, egress gateways, and diagnostics—not just tool licenses.

- **App Attach storage floors & meters:** [Azure NetApp Files capacity pools](https://learn.microsoft.com/azure/azure-netapp-files/azure-netapp-files-set-up-capacity-pool) have a **1 TiB** minimum with Standard network features or **4 TiB** with Basic network features; the **Flexible** service level requires manual QoS with **128 MiB/s** minimum throughput and a **24-hour cool-down** on decreases. Azure Files splits between **Provisioned v2** (capacity/IOPS/throughput) and **Standard** pay-as-you-go (boot-burst transactions), plus Private Endpoint hourly + per-GB charges, DR share replication, and retaining superseded side-by-side images until pruned.
- **Golden-image AIB & ACG meters:** Azure VM Image Builder bills build VM compute (defaults `Standard_D1_v2` Gen1 / `Standard_D2ds_v4` Gen2, with **no Windows Server Hybrid Benefit**), retains `IT_*` staging resource groups billing storage until the template is deleted (or failed-build RGs are manually removed), incurs cross-region distribution egress, and bills Azure Compute Gallery snapshot storage per **version × replica × region**—prune superseded versions and replicas.
- **Post-boot Win32 egress & disk meters:** Pulling multi-GB `.intunewin` or externally hosted WinGet installers per scaled-out host drives **Azure NAT Gateway** (hourly + per-GB data processing; orphaned gateways keep billing), **Azure Firewall** per-GB inspection, and OS-disk capacity/IOPS overhead during extraction. Evaluate **Delivery Optimization** peer caching (or narrowly scoped direct bypass only where supported and compliant with TLS policy).
- **Third-party licenses & secondary operational costs:** Intune Suite / EAM (included in Microsoft 365 E5 since July 2026; paid add-on for M365 E3 and standalone Intune Plan 1) covers packaging and catalog delivery only—not third-party software licenses. Self-hosted "zero license cost" packagers still carry CI compute/storage/egress and code-signing certificate costs; FSLogix App Masking increases golden-image OS-disk/ACG storage and requires always-on AD DS DC compute; diagnostics add Log Analytics / Azure Monitor ingestion and retention.
- **Lab & benchmark teardown hygiene:** Tear down test session hosts, orphaned NAT Gateways, failed AIB `IT_*` staging resource groups, and temporary Cloud PC / Intune / EAM lab licenses immediately after validation or benchmark runs.

## Recommended stacks by estate profile

Pick the combination that matches your host persistence model, identity join type, and cloud boundary.

| Estate profile | Layer 1 (Base image) | Layer 2 (Dynamic / dept apps) | Layer 3 (Ongoing distribution / patching) |
| --- | --- | --- | --- |
| **Pooled Commercial (standard app set)** | AIB / Packer → ACG (OS, FSLogix, M365, EDR, browsers) | AVD App Attach (`CimFS`, on-demand registration) | Optional Intune EAM, Patch My PC, or Robopack for persistent add-ons |
| **Sovereign / regulated (GCC High, DoD, Secret, Top Secret)** | AIB → ACG (via `Azure/FederalAVD`) | Direct App Attach (where supported) or image bake | Intune Win32 / Intune EAM for **single-session** GCC High & DoD; for **multi-session** GCC High/DoD (conflicting Microsoft Learn docs—confirm in writing with Microsoft) and **Secret / Top Secret** (not publicly documented), default to AIB golden images, MECM, or self-hosted EUCPilots/PSADT CI |
| **Entra-only multi-department pooled** | Thin AIB / Packer golden image | AVD App Attach (dedicated Azure Files) or approved partner (FlexApp / Cloudpager / App Volumes) | Intune Win32 (SYSTEM + `Required` + Assignment Filters); **no** FSLogix App Masking |
| **AVD Personal & Windows 365 Cloud PCs** | Thin base / gallery image | Optional (rarely needed for 1:1 desktops) | Intune Win32 + Assignment Filters (`avd-personal`, `win365-cloudpc`) backed by EAM, Patch My PC, or Robopack *(WinTuner only for commercial labs/SMBs accepting its caveats)* |
| **Legacy heavy-app / App-V migration** | Thin golden image with runtimes | App-V on AVD App Attach (Server extended support to Oct 2029) + approved layering partner | Rimo3 compatibility triage; retire App-V Server before Oct 2029 |

## Why avd-ops stays out of owning a packager

Just like we adopted Azure/FederalAVD and retired avd-hcl instead of competing on IaC, avd-ops avoids owning or bundling a WinGet-to-Intune packager.

Under [ADR 0053](../docs/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.html), building a wrapper around community WinGet manifests would turn into a high-churn maintenance treadmill while pulling third-party binary supply-chain risk into our repos—all while Microsoft's Store (new), Intune EAM, EUCPilots/PSADT, Patch My PC, and Robopack already cover that lane directly. Operational KB memory from the now-archived `avd-second-brain` lives in `avd-ops`, and generic Intune overlays live in `avd-landing-zone/planes/intune/` (active front door under [ADR 0078](../docs/decisions/0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.html); ADRs 0053, 0056, and 0071).

Where `avd-ops` **does** add value is staying neutral above the packager:

- **[`avd-assess`](../docs/repos/avd-assess.html)** specifies the neutral `intake.appDelivery` taxonomy (`image`, `app-attach`, `host-deployment`, `app-layering`, `user-installed`, `undecided`—proposed in `gaps/app-delivery-scope.md`, not yet enforced in `intake.schema.json`) and pins Learn references like App Attach and partner integrations without forcing a single tool.
- **[`avd-current-state`](../docs/repos/avd-current-state.html)** is a read-only control-plane collector (no host-side collector or share-to-pool join yet; host-level FSLogix, App Attach share mapping, and Intune checks remain operator-reviewed until built).
- **[`avd-swarm`](../docs/repos/avd-swarm.html)** is in early workbench/spike maturity (`S1a` runs) with a separate human-gated (`C9`) write plane—it is not purely read-only and is not yet a turnkey multi-session Intune auditor.
- **[`avd-benchmark`](../docs/repos/avd-benchmark.html)** is a `pre-beta` benchmark harness (no comparative app-delivery matrix published yet), built to measure the real logon and host-readiness impact of baked images vs. App Attach vs. post-boot distribution as benchmark runs expand.

## Corrections and updates

Factual updates applied after cross-model verification against Microsoft Learn and repository governance records.

- **December 29, 2026 (F1):** Updated Intune EAM licensing to reflect Microsoft 365 E5 inclusion since July 2026 (M365 E3 and standalone Intune Plan 1 still require Intune Suite or the EAM add-on).
- **December 29, 2026 (F3):** Replaced flat `n/a` claims for Intune multi-session AVD in GCC High/DoD with the documented Microsoft Learn conflict and recommended written confirmation plus AIB/MECM fallback.
- **December 29, 2026 (F5):** Updated `avd-landing-zone` wording from maintenance mode to active front door per ADR 0078.
