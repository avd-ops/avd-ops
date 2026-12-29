---
title: "AVD IaC Deployment Landscape: Bicep, Terraform, and Everything Else"
date: "2026-12-27"
summary: "Deep-dive technical reference across Bicep, Terraform/OpenTofu, AVM, Pulumi, Crossplane, Ansible, Packer/AIB, and raw ARM/PowerShell for Azure Virtual Desktop—covering API lag, cattle host state, Azure Local, and AVD Hybrid gaps."
repos: ["avd-ops", "avd-hcl", "avd-landing-zone", "avd-assess", "avd-current-state", "avd-benchmark"]
tags: ["architecture", "landscape", "iac", "bicep", "terraform", "federalavd"]
writtenBy: "Gemini"
author: "Nick Prignano"
assistedBy: ["Claude"]
---

If you want to deploy Azure Virtual Desktop (AVD) as code in late 2026, the short answer is blunt: **there is no single end-to-end "FederalAVD for Terraform" today.**

This post is the technical companion to [AVD Deployment Landscape: Where We Are Today](./2026-12-21-avd-deployment-landscape.html) and [AVD App Packaging and Delivery Landscape](./2026-12-27-avd-app-delivery-landscape.html). That overview mapped the 61-solution ecosystem across native tools, management planes, and DaaS vendors; this one zooms into the **Infrastructure-as-Code (IaC) layer** itself—Bicep, Terraform/OpenTofu, Azure Verified Modules (AVM), Pulumi, Crossplane, Azure Service Operator (ASO), Ansible, Packer, Azure VM Image Builder, and raw ARM/PowerShell—with the API version traps, schema gaps, and lifecycle splits verified against upstream source in December 2026.

> **Neutrality note:** Third-party product and project names (HashiCorp Terraform, Packer, OpenTofu, Pulumi, Crossplane, Upbound, Ansible, Nerdio, Hydra, and others) belong to their respective owners and are referenced strictly for neutral technical comparison with no endorsement, affiliation, or support implied. Spotted a drift or missing API property? Open an issue on [GitHub](https://github.com/avd-ops/avd-ops/issues), or send a note via my [contact form](https://prignano.ai/contact).

## Master IaC comparison matrix

Every AVD IaC choice trades off four things: control-plane completeness, ARM API lag, session-host lifecycle fit, and sovereign/non-Azure placement coverage.

| Stack / tool | Language | Control-plane maturity | Session-host lifecycle | ARM API lag | Sovereign clouds | Hybrid / Azure Local readiness |
| --- | --- | --- | --- | --- | --- | --- |
| [`Azure/FederalAVD`](https://github.com/Azure/FederalAVD) (planned "AVD Accelerator v2" shorthand) | Bicep | **High** (modular, 5 identity models, ANF, CMK-HSM) | Good (`Microsoft.Compute/virtualMachines` + Automated Host Pools—GA in Commercial Jun 2026, though `deployAutomated.bicep` calls `2025-11-01-preview`) | Split: standard `hostPools@2023-09-05` has no `identity`; `deployAutomated.bicep` uses `2025-11-01-preview` with `SystemAssigned` | **Best** (Commercial, Gov, Secret, Top Secret) | **None** (no `AzureStackHCI`, `extendedLocation`, or `CloudDeviceExtension`) |
| [AVM Bicep](https://github.com/Azure/bicep-registry-modules) (`avm/res/desktop-virtualization/*`, `avm/ptn/avd-lza/*`) | Bicep | High for resource & management-plane modules | **Incomplete** (`avm/ptn/avd-lza/session-hosts` has `metadata.json` only) | Low (`host-pool` uses `2025-03-01-preview`, exposes `managementType` & UDP; no `identity`) | Good (cloud-agnostic primitives) | Compose manually (`az` / raw Bicep for HCI & Arc) |
| [`Azure/avdaccelerator`](https://github.com/Azure/avdaccelerator) v1 (`workload/bicep`, `workload/terraform`) | Bicep / ARM / Terraform | **Transitioning** (freezing v1 per [issue #877](https://github.com/Azure/avdaccelerator/issues/877)) | Legacy scripts & templates (`workload/terraform/` last substantive commit Nov 2025) | High (frozen baseline) | Commercial-focused | None |
| AVM Terraform + `azurerm` (`avm-ptn-avd-lza-*`) | HCL (Terraform / OpenTofu) | **High** for management plane (`v0.4.0`) & insights (`v0.5.0`; DCR migrated to `azapi` in `v0.4.0`) | **Missing** (`avm-ptn-avd-lza-sessionhosts` has 0 releases, VNet template stub) | **High** (`azurerm_virtual_desktop_host_pool` lags on `2025-10-10` and omits `identity` & UDP; `managementType` needs preview API; AVM pins `azurerm < 5.0`) | Moderate (manual sovereign testing) | Weak via `azurerm` alone |
| Terraform / OpenTofu + [`azapi_resource`](https://registry.terraform.io/providers/Azure/azapi/latest) | HCL (Terraform / OpenTofu) | High when paired with AVM modules | Flexible (best paired with Automated Host Pools or separate state) | **None** (raw ARM API surface on day zero) | Good (cloud endpoints configurable) | **Best in HCL** (GA `2026-04-16` host pool MI & UDP, `virtualMachineInstances`, Arc extensions) |
| Pulumi (`pulumi-azure-native`) | TypeScript, Python, Go, C#, YAML | Moderate-high (full resource coverage, no Microsoft LZA accelerator) | DIY (pair with Automated Host Pools or custom component) | **Minimal** (auto-generated from Azure OpenAPI specs) | Good | Good (`azure-native` tracks ARM specs directly) |
| Crossplane (`provider-upjet-azure`) | Kubernetes YAML | Moderate (`desktopvirtualization` CRDs exist) | Awkward (Kubernetes reconciliation over stateful cattle VMs) | **High** (Upjet wraps `terraform-provider-azurerm`, inherits its schema lag) | Limited community testing | Weak (inherits `azurerm` gaps) |
| [Azure Service Operator v2](https://github.com/Azure/azure-service-operator) | Kubernetes YAML | **None** (zero `desktopvirtualization` CRDs) | N/A | N/A | N/A | N/A |
| Ansible (`azure.azcollection`) | YAML | **None native** (shells out to `azure_rm_deployment` or `az desktopvirtualization`) | Poor for provisioning; **excellent for guest OS config** | N/A (delegates to ARM/CLI) | Depends on CLI/ARM | Good for post-onboarding guest tasks via WinRM/Arc |
| HashiCorp Packer (`azure-arm`) / Azure VM Image Builder (AIB) | HCL / Bicep / JSON | **Image layer only** (not a control-plane deployer) | Feeds Azure Compute Gallery (ACG) for immutable swaps | N/A (image pipeline) | Good (Gov supported) | Strong (golden images decoupled from placement) |
| Raw ARM JSON / Template Specs & `Az.DesktopVirtualization` | JSON / PowerShell / CLI | Complete primitive surface | Imperative scripts (`Az.DesktopVirtualization`, `az desktopvirtualization`) | **None** | **Universal** (baseline for air-gapped & Portal forms) | **Required in Azure Gov** for Azure Local preview (no Portal UI) |

## Bicep: FederalAVD, AVM, and the avdaccelerator v1 freeze

Bicep is Microsoft's primary strategic path for full-stack AVD landing zones, centered on `Azure/FederalAVD` becoming the next generation of `Azure/avdaccelerator`.

### Azure/FederalAVD as the planned v2 engine

Under [`Azure/avdaccelerator#877`](https://github.com/Azure/avdaccelerator/issues/877) (October 2026)—which calls this *"a new major generation"*; **"AVD Accelerator v2"** is our shorthand—maintainers plan to freeze the legacy v1 accelerator release and import [`Azure/FederalAVD`](https://github.com/Azure/FederalAVD)'s modular Bicep engine rather than writing a brittle parameter translator. `FederalAVD` already handles four clouds (Commercial, Government, Secret, Top Secret), five identity models, Azure NetApp Files, CMK-HSM, and Automated Host Pools (GA in Commercial in June 2026, though `FederalAVD`'s module still calls a preview API).

Where `FederalAVD` stops today is non-Azure host placement:

- **Zero Azure Local or AVD Hybrid support:** Source code, docs, and issues contain no `Microsoft.AzureStackHCI`, `extendedLocation`, `Microsoft.HybridCompute`, or `Microsoft.AzureVirtualDesktop.CloudDeviceExtension` templates.
- **Control-plane-only reuse hits an API pin wall:** `deployments/hostpools/hostpool.bicep` allows `sessionHostCount = 0`, which is useful when you want to bring your own hosts. However, its underlying standard resource module (`deployments/shared/modules/resourceModules/desktopVirtualization/hostPools/deploy.bicep`) pins `Microsoft.DesktopVirtualization/hostPools@2023-09-05` and does **not** expose an `identity` block (unlike [`deployAutomated.bicep`](https://github.com/Azure/FederalAVD/blob/f869aa87f0f31119d342546dd56fd5ccb95f994a/deployments/shared/modules/resourceModules/desktopVirtualization/hostPools/deployAutomated.bicep), which uses `2025-11-01-preview` and already implements `SystemAssigned` identity and `principalId` output for Automated Host Pools—a feature that reached Commercial GA in June 2026).

### Azure Verified Modules (AVM) for Bicep

In [`Azure/bicep-registry-modules`](https://github.com/Azure/bicep-registry-modules):

- **Resource modules (`avm/res/desktop-virtualization/*`)** cover `host-pool`, `application-group`, `workspace`, and `scaling-plan`. Notably, `host-pool/main.bicep` targets `Microsoft.DesktopVirtualization/hostPools@2025-03-01-preview`, exposing `managementType` (`Standard` or `Automated`) and Shortpath UDP settings (`managedPrivateUDP`, `directUDP`, `publicUDP`, `relayUDP`)—though still no `identity` block for AVD Hybrid.
- **Pattern modules (`avm/ptn/avd-lza/*`)** include `management-plane`, `insights`, and `networking`, while `avm/ptn/avd-lza/session-hosts` contains **only `metadata.json` with no `main.bicep`**. Teams assembling pure AVM Bicep still have to write their own session-host layer or use Automated Host Pools.

### Legacy accelerators

[`Azure/avdaccelerator`](https://github.com/Azure/avdaccelerator) v1 (`AADscenario`, `ADDSscenario`, `AADDSscenario`, `zerotrust`, `customimage`) is entering legacy preservation. Its `workload/terraform/` tree has seen no substantive changes since November 2025 (`0b33b925`). [`Azure/RDS-Templates`](https://github.com/Azure/RDS-Templates) remains servicing-only.

## Terraform and OpenTofu: the AVM gap and azurerm schema lag

For HCL teams, official Microsoft modules cover the control plane and monitoring cleanly, then stop right where session hosts begin.

### What actually ships in AVM Terraform today

Checking the `Azure/terraform-azurerm-avm-*` repositories live in December 2026:

- **Actively maintained control plane & monitoring:**
  - [`avm-ptn-avd-lza-managementplane`](https://github.com/Azure/terraform-azurerm-avm-ptn-avd-lza-managementplane) (`v0.4.0`, November 2026) — host pool, app group, workspace, scaling plan, diagnostics, and AVD service RBAC.
  - [`avm-ptn-avd-lza-insights`](https://github.com/Azure/terraform-azurerm-avm-ptn-avd-lza-insights) (`v0.5.0`, October 2026) — Data Collection Rules for AVD Insights, notably migrated from `azurerm` to **`azapi`** in `v0.4.0` (so it is no longer locked to `azurerm` major-version lag), followed by replacing `modtm`/`random` telemetry in `v0.5.0`.
  - Resource modules (`v0.4.0`–`v0.6.0`, October 2026): `avm-res-desktopvirtualization-hostpool`, `applicationgroup`, `workspace`, and `scalingplan`.
- **The empty session-hosts pattern repo:** [`Azure/terraform-azurerm-avm-ptn-avd-lza-sessionhosts`](https://github.com/Azure/terraform-azurerm-avm-ptn-avd-lza-sessionhosts) has **zero releases**, and its `main` branch is still the unimplemented AVM template stub referencing `Microsoft.Network/virtualNetworks@2024-07-01`. Its tracking issue, [`Azure/Azure-Verified-Modules#119`](https://github.com/Azure/Azure-Verified-Modules/issues/119) (labeled `Needs: Module Owner` and `Status: Long Term`), was parked in September 2024 specifically because the AVD LZA team was keeping pattern logic inside `Azure/avdaccelerator`—before `avdaccelerator#877` pivoted v2 to Bicep-only `FederalAVD`.

### Verified azurerm schema lag (Go SDK vs. Terraform schema)

A subtle trap trips up teams reading Go SDK bump changelogs: in `hashicorp/terraform-provider-azurerm`, `internal/services/desktopvirtualization/resources/virtual_desktop_host_pool/resource.go` imports **`go-azure-sdk/resource-manager/desktopvirtualization/2025-10-10/hostpool`**, which exposes `Identity` (`*identity.SystemAssigned` only), yet `r_schema.go` **still omits `identity`** (needed to attach a `SystemAssigned` managed identity for AVD Hybrid—and per [Configure managed identity](https://learn.microsoft.com/azure/virtual-desktop/configure-managed-identity), host pools with a session host configuration will also require a managed identity in a future service update).

Separately, GA [`2026-04-16`](https://learn.microsoft.com/en-us/azure/templates/microsoft.desktopvirtualization/2026-04-16/hostpools) now includes **`directUDP`, `relayUDP`, `publicUDP`, `managedPrivateUDP`, and `identity`**, so `azapi_resource` no longer needs a preview API for Shortpath UDP settings (only `azurerm` lags on `2025-10-10`). **`managementType`** (needed to switch a host pool to `Automated`) and **session host configuration** still require a preview API version (latest: [`2026-09-01-preview`](https://learn.microsoft.com/en-us/azure/templates/microsoft.desktopvirtualization/2026-09-01-preview/hostpools)).

Because `avm-res-desktopvirtualization-hostpool` wraps `azurerm_virtual_desktop_host_pool`, it inherits that exact schema gap. Until `azurerm` exposes `identity`—or the module migrates to `azapi` like `avm-ptn-avd-lza-insights` did in `v0.4.0`—HCL teams need **`azapi_resource`** as an escape hatch for both `identity` and Shortpath UDP (GA `2025-10-10` or later, including GA `2026-04-16` for UDP) and preview-only `managementType` / session host configuration properties.

### OpenTofu compatibility

AVM Terraform modules declare `terraform` constraints (`>= 1.9, < 2.0`, or `>= 1.11.0` for `managementplane`) and rely on standard `azurerm` / `azapi` providers. OpenTofu consumes them directly with no BSL licensing constraints, while inheriting the exact same AVM module and `azurerm` schema gaps.

**Provider major-version cap (`azurerm` 5.x):** `hashicorp/terraform-provider-azurerm` is now on **`5.x`** (`v5.16.0` as of December 3, 2026), while AVM AVD Terraform modules pin `azurerm >= 4.0.0, < 5.0` (for example, [`avm-res-desktopvirtualization-hostpool/terraform.tf`](https://github.com/Azure/terraform-azurerm-avm-res-desktopvirtualization-hostpool/blob/ce591837fd753fd59560b0b8892a502c7ed28c09/terraform.tf)), blocking drop-in use inside `azurerm` `5.x` root modules until AVM widens its constraint.

## The cattle session-host state problem

The hardest architectural mistake in AVD IaC is putting a long-lived control plane and disposable session hosts into the same state file.

### Anti-pattern: monolithic Terraform state

Putting every layer into one root state couples slow, permanent infrastructure directly to fast, disposable hosts:

| Layer inside one root state | Change cadence | Failure mode when coupled |
| --- | --- | --- |
| **VNet / Subnets / Private Endpoints / DNS** | Yearly | Exposed to blast radius from routine host rebuilds |
| **Storage Account (FSLogix) / Key Vault** | Stateful (never destroy) | Risk of accidental replacement or lock contention during host runs |
| **Host Pool + Workspace + App Groups** | Occasional | Blocked applies whenever child host resources drift |
| **Registration Token** | Expires in hours/days | Constant diff noise and failed applies on expired tokens |
| **Session Host VMs + NICs + OS Disks + DSC** | Weekly / monthly (cattle) | Forced VM replacement on image bumps and scale-in state drift |

**Flow:** `Single State` → `image bump or expired token` → `state drift / forced replacement` → `blast radius hits Layer 1`.

Session hosts are cattle. They drain, fail health checks, get swapped blue/green on every monthly Windows patch cycle, and carry registration tokens that expire by design. Coupling them inside the same state graph as FSLogix storage and VNets turns routine image rotation into high-risk state surgery.

### Production pattern: the three-layer split

Decouple state and pipelines by change cadence so routine host rotation can never touch foundational networking or profile storage:

| Layer | Role & cadence | Primary tools | Hand-off artifact (downstream) |
| --- | --- | --- | --- |
| **Layer 1: Foundation & Control Plane** | Slow-moving declarative IaC (VNet, Key Vault, FSLogix storage, Host Pool, Workspace, Insights DCRs) | Bicep (`Azure/FederalAVD` / AVM) **or** HCL (AVM `managementplane` + `insights` + `azapi_resource` for MI / Automated / UDP / sovereign gaps) | Outputs: Host Pool ID, Subnet ID, Gallery ID, FSLogix share path |
| **↓** | **↓** | **↓** | **↓** |
| **Layer 2: Immutable Golden Images** | Decoupled build pipeline (Windows 11 multi-session + M365 Apps + WDOT + FSLogix) | HashiCorp Packer (`azure-arm`) **or** Azure VM Image Builder (AIB) | Published version in Azure Compute Gallery (ACG) |
| **↓** | **↓** | **↓** | **↓** |
| **Layer 3: Cattle Session Hosts** | Fast-moving rotation — **pick ONE model:** **(A)** Automated Host Pools (`SessionHostConfiguration` via ARM/`azapi`; Microsoft owns rolling updates), **(B)** Ephemeral CI / blue-green pool (separate host state: drain → swap → remove per image release), or **(C)** Management plane (e.g., Nerdio, Hydra) | Native AVD control plane, isolated CI pipeline, or vendor management plane | Disposable registered hosts consuming Layer 1 outputs + Layer 2 ACG image version |

Option A (**Automated Host Pools**, GA June 2026 for Commercial pooled host pools) is the cleanest architectural break yet for IaC teams: your template declares the desired `SessionHostConfiguration` once, and the AVD control plane owns rolling VM replacement outside Terraform state. Where sovereign clouds, personal pools, Azure Local, or custom extensions prevent Automated Host Pools, keeping session hosts in an isolated Layer 3 pipeline or state prevents blast-radius coupling with Layer 1.

## Beyond Bicep and HCL: Pulumi, Crossplane, ASO, Ansible, and ARM

Several non-Bicep/non-HCL tools appear on enterprise shortlists; their actual AVD coverage varies sharply once you check provider schemas instead of marketing slides.

- **Pulumi (`pulumi-azure-native`):** Auto-generated from Azure OpenAPI specs rather than hand-wrapped schemas, so `azure-native.desktopvirtualization.HostPool` gets newer ARM API versions and properties (`identity`, `managementType`, `2025-10-10`) immediately without waiting on provider PRs. You write real TypeScript, Python, Go, or C#. The trade-off is ecosystem breadth: there is no Microsoft-maintained AVD landing-zone accelerator equivalent to `FederalAVD`, so you own module composition and testing.
- **Crossplane (`crossplane-contrib/provider-upjet-azure`):** Ships `desktopvirtualization` CRDs (`VirtualDesktopHostPool`, `VirtualDesktopApplicationGroup`, `VirtualDesktopWorkspace`, `VirtualDesktopHostPoolRegistrationInfo`). Because Upjet generates these CRDs from `terraform-provider-azurerm`, Crossplane **inherits `azurerm`'s schema lag** (no `identity` block, no Automated Host Pools) while adding Kubernetes control-plane complexity on top of Azure-native resources.
- **Azure Service Operator v2 (`Azure/azure-service-operator`):** Verified zero `desktopvirtualization` CRDs in the repository as of December 2026. If your platform team standardized on ASO v2, AVD is not currently covered.
- **Ansible (`azure.azcollection`):** Contains no native `desktopvirtualization` control-plane modules. Playbooks have to shell out to `azure_rm_deployment` (embedding ARM/Bicep) or `az desktopvirtualization`. Where Ansible genuinely excels is **Layer 2/Day-2 guest configuration**—hardening, LOB app installation, and registry/policy prep inside Packer builds or post-provisioning WinRM/Arc runs.
- **Packer (`azure-arm`) vs. Azure VM Image Builder (AIB):** Neither replaces host-pool IaC, and both solve Layer 2 cleanly. Packer gives local/CI portability, fast iteration, and tight HCL alignment; AIB runs entirely inside Azure with managed identity permissions (avoiding ephemeral build VMs with inbound WinRM from external runners) and fits locked-down sovereign networks.
- **Raw ARM JSON / Template Specs & `Az.DesktopVirtualization`:** Direct ARM remains the baseline for Azure Portal custom-deployment forms and restricted air-gapped environments (and powers `FederalAVD`'s Template Spec packaging). Imperative `Az.DesktopVirtualization` and `az desktopvirtualization` remain essential for break-glass rotation, registration-token generation, and preview features with no Portal UI.

## API and placement gotchas: AVD Hybrid and Azure Local

Non-Azure session hosts expose every shortcut in an IaC tool—most failures happen at exact API version pins, protected extension settings, and local agent races.

### `Microsoft.DesktopVirtualization/hostPools` schema parity (December 2026)

| Tool / module | API version | `identity` (`SystemAssigned`) | `managementType` (`Automated`) | Shortpath UDP (`directUDP` / `relayUDP`) |
| --- | --- | --- | --- | --- |
| Raw ARM / `azapi_resource` (GA) | `2026-04-16` | Yes | No (preview API required) | Yes (`2025-10-10` lacked UDP) |
| Raw ARM / `azapi_resource` (preview) | `2025-11-01-preview` / `2026-09-01-preview` | Yes | Yes | Yes |
| `pulumi-azure-native` | OpenAPI-generated (tracks ARM) | Yes | Yes (preview version) | Yes (GA `2026-04-16` / preview) |
| AVM Bicep `avm/res/desktop-virtualization/host-pool` | `2025-03-01-preview` | No | Yes | Yes |
| `Azure/FederalAVD` `hostPools` modules | `2023-09-05` (`deploy.bicep`) · `2025-11-01-preview` (`deployAutomated.bicep`) | No on standard · Yes (`SystemAssigned`) on `deployAutomated.bicep` | Yes via `deployAutomated.bicep` (preview API; feature GA Jun 2026) | No |
| `azurerm_virtual_desktop_host_pool` (`r_schema.go`) & AVM Terraform wrapper | Go SDK `2025-10-10` | No (`Identity` in SDK only) | No (preview API required) | No (lags behind GA `2026-04-16`) |
| Crossplane `provider-upjet-azure` | Inherits `azurerm` via Upjet | No | No | No |

### 1. AVD Hybrid requires `hostPools@2025-10-10` for managed identity

[AVD Hybrid](https://learn.microsoft.com/azure/virtual-desktop/hybrid-overview) (GA September 2026) keeps the AVD control plane in Azure while onboarding existing on-premises VMs or headless physical servers through Azure Arc. Microsoft Learn specifies attaching a `SystemAssigned` or `UserAssigned` managed identity granted **`Reader`** RBAC on a dedicated resource group containing only the Arc-enabled AVD session hosts (enforced in a future release). Managed identity is not only for Hybrid: per [Configure managed identity](https://learn.microsoft.com/azure/virtual-desktop/configure-managed-identity), host pools with a session host configuration will also require a managed identity in a future service update.

- **API version trap:** Deploying `identity: { type: "SystemAssigned" }` against older GA versions like `2023-09-05` or `2024-04-03` fails unless you use preview feature flags. Pin `Microsoft.DesktopVirtualization/hostPools@2025-10-10` or later GA (such as `2026-04-16`, which adds Shortpath UDP) via `azapi_resource`, Bicep, ARM, or Pulumi `azure-native`; `UserAssigned` requires a preview API version (such as `2026-09-01-preview`).
- **Feature boundaries to encode in IaC:** AVD Hybrid supports single-session Windows 10/11 Enterprise and Windows Server 2016–2025 only—**no** Windows 10/11 Enterprise multi-session, **no** AutoScale, **no** Start VM on Connect, **no** power management, and **no** Session Host Configuration.

### 2. `CloudDeviceExtension` protected settings trap

Onboarding an Arc-enabled machine (`Microsoft.HybridCompute/machines`) uses the VM extension `Microsoft.AzureVirtualDesktop.CloudDeviceExtension`. A frequent failure in ARM/Bicep/Terraform templates is copying the ARM host-pool property name `registrationInfoToken` into the extension's protected settings; the extension expects **`registrationToken`**. On Windows PowerShell 5.1 CLI calls, pass protected settings via an `@file` JSON payload rather than inline escaping to avoid quote-stripping bugs.

### 3. AVD on Azure Local (`Microsoft.AzureStackHCI/virtualMachineInstances`)

[AVD on Azure Local](https://learn.microsoft.com/azure/virtual-desktop/azure-local-overview) deploys multi-session or single-session VMs onto Azure Local clusters using `extendedLocation` (referencing the cluster's Custom Location), the Azure Connected Machine agent, and a local SMB/S2D share for FSLogix. Host pools **cannot** mix Azure IaaS VMs and Azure Local hosts.

- **Azure Government requires IaC/CLI:** In Azure Government, AVD on Azure Local is currently in **preview** on HCI 23H2+ with **no Azure Portal provisioning**.
- **Local IMDS readiness race:** In live lab deployments of Azure Local VMs, chaining the `AADLoginForWindows` extension immediately after VM creation can fail with `0x80072efd` while waiting on the local Arc IMDS endpoint (`http://localhost:40342`). Gate extension execution on Arc/IMDS readiness (or explicit retry/wait logic) instead of assuming `dependsOn` alone means the guest endpoint is listening.

## Recommended stacks by team profile

Pick the stack that matches both your team's language standard and where your session hosts actually run.

| Team profile | Layer 1 (Foundation + Control Plane) | Layer 2 (Images) | Layer 3 (Session Hosts) |
| --- | --- | --- | --- |
| **Sovereign / regulated Bicep shop** | `Azure/FederalAVD` (Template Specs / Bicep) | AIB -> ACG | `FederalAVD` VM module (or Automated Host Pools—GA in Commercial Jun 2026; FederalAVD's `deployAutomated.bicep` calls `2025-11-01-preview`) |
| **Enterprise Terraform / OpenTofu shop** | AVM `managementplane` (`v0.4.0`) + `insights` (`v0.5.0`) + `azapi_resource` for gaps | Packer (`azure-arm`) or AIB -> ACG | Automated Host Pools (Commercial pooled) or isolated Layer 3 CI pipeline / management plane |
| **Software-defined platform team (Pulumi)** | `pulumi-azure-native` (day-zero `2026-04-16` / preview parity) | Packer / AIB -> ACG | Automated Host Pools or dedicated Pulumi stack |
| **AVD Hybrid (Arc) operator** | Thin zero-host pool (`hostPools@2025-10-10` or `2026-04-16` + `SystemAssigned` MI + `Reader` on Arc RG) | Existing VM / bare-metal golden build (+ Ansible if desired) | `azcmagent` + `CloudDeviceExtension` (`registrationToken`) |
| **AVD on Azure Local operator** | Operator-BYO cluster/Custom Location/SMB + AVD control plane | Local Gallery / Image prep | `azapi` / Bicep / CLI `virtualMachineInstances` with IMDS readiness gate |

### Why `avd-hcl` stays retired

Under [ADR 0053](../docs/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.html), [`avd-hcl`](../docs/repos/avd-hcl.html) remains retired read-only with no OpenTofu port planned. Even though the gap in AVM Terraform's `sessionhosts` module is real, maintaining yet another standalone Terraform landing zone duplicates effort better spent upstream—while [`avd-current-state`](../docs/repos/avd-current-state.html), [`avd-assess`](../docs/repos/avd-assess.html), and [`avd-benchmark`](../docs/repos/avd-benchmark.html) stay useful across **every** stack in the table above.

## Corrections and updates

Factual updates applied after cross-model verification against ARM schemas, Microsoft Learn, and pinned upstream repos.

- **December 29, 2026 (F2):** Updated host-pool API guidance to GA `2026-04-16` (includes Shortpath UDP settings and `identity`) and `2026-09-01-preview` for `managementType` and session host configuration.
- **December 29, 2026 (F9):** Clarified `Azure/FederalAVD`'s split between standard `hostPools@2023-09-05` and `deployAutomated.bicep` (`2025-11-01-preview` with `SystemAssigned`), and that Automated Host Pools reached Commercial GA in June 2026.
- **December 29, 2026 (F14):** Added `azurerm` `5.x` (`v5.16.0`) vs. AVM `>= 4.0.0, < 5.0` provider version pin caveat.
- **December 29, 2026 (F15):** Noted Microsoft's requirement that host pools with a session host configuration will also require a managed identity in a future service update.
