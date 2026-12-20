---
title: "Near-zero JIT cyber recovery desktops specification"
summary: "Composable three-pattern AVD cyber recovery clean-room spec (Pattern B ephemeral v1, A stopped-pool, C pilot-burst) with Bicep and runbook contracts"
topic: concepts
status: plan
last_reviewed: 2026-12-20
---

# Near-zero JIT cyber recovery desktops specification

Composable near-zero AVD clean-room spec: Pattern B (`jit-ephemeral`) v1, with Pattern A (`stopped-pool`) and Pattern C (`pilot-burst`) on one Cold Foundation.

<!-- more -->

This specification implements [Decision 0047 (proposed)](../decisions/0047-near-zero-jit-cyber-recovery-desktops.md), incorporating Rounds 1 and 2 of 3-lens red-team review. It honors [Guardrail 5](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md#5-free-and-open-first-paid-services-need-a-decision), [Guardrail 6](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md#6-works-from-a-browser) *(with a documented exception in Decision 0047 for Tier 2 out-of-band hardware FIDO2 local `pwsh 7` execution)*, [Decision 0006](../decisions/0006-run-anywhere.md) (single PowerShell 7 scripts callable from both PowerShell and Bash), [Decision 0013](../decisions/0013-azure-us-government-and-gcc-high-support.md) (`C26` sovereign cloud parity), [Decision 0019](../decisions/0019-multi-subscription-multi-tenant-lab-topology.md) (multi-tenant isolation), [Decision 0026](../decisions/0026-github-free-limits-and-near-zero-azure-hosting.md) (near-zero idle hosting), [Decision 0042](../decisions/0042-native-first-iac-park-avd-hcl-opentofu-port.md) (native-first Bicep and AIB guards), [Decision 0044](../decisions/0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md), [Decision 0046](../decisions/0046-centralized-script-and-report-guardrails.md) (`reusable-hygiene.yml` script/report standards), and the family rules to never leave the meter running and never delete the last copy.

## Isolation tiers and cyber-recovery threat model

Separate Tier 1 (same-tenant DR/triage) from Tier 2 (separate recovery Entra tenant clean room), bootstrap verification offline, and assume endpoints are hostile.

<!-- more -->

A peacetime-idle clean room fails if it shares a blast radius with compromised production identity, accepts prod CI/CD writes, bootstraps unverified scripts from storage, or leaks data back onto infected laptops.

| Control | Tier 1: Same-tenant isolated subscription | Tier 2: Separate recovery Entra ID tenant |
|---|---|---|
| **Use case** | DR drills, regional outages, endpoint outbreaks, malware triage where prod Entra ID is still trusted | Ransomware or identity-compromise clean room where prod AD DS or prod Entra ID is untrusted |
| **Identity boundary** | Production Entra ID tenant; isolated subscription and RBAC; **explicit (non-dynamic) Entra Administrative Unit (AU)** containing only clean-room **responder** accounts and session-host devices (**break-glass operator accounts excluded**) | Dedicated recovery Entra ID tenant and subscription; zero AD trust; zero prod app registrations or SPNs; explicit (non-dynamic) clean-room responder AU (**break-glass operators excluded**) |
| **Network boundary** | Isolated VNet (`10.220.0.0/22` placeholder); no prod peering in cold state | Isolated VNet (`10.220.0.0/22` placeholder); zero VNet peering, zero VPN/ExpressRoute to prod |
| **Operator vs. responder accounts** | Separate break-glass operator account (outside responder AU) from clean-room responder accounts | Pre-staged **disabled**, cloud-only **responder** accounts (inside responder AU) separate from out-of-band FIDO2 **operator** accounts (outside responder AU) |
| **Activation trigger & execution surface** | Ephemeral Cloud Shell (`No storage account required`, `Guardrail 6`) or local `pwsh 7` | Local `pwsh 7` with hardware FIDO2 (explicit `Guardrail 6` exception in `Decision 0047`), verifying read-only `stcriac` artifacts using offline-staged keys |
| **Prod CI/CD & OIDC write paths** | **Prohibited across all clean-room scopes** (`rg-cr-foundation`, `rg-cr-compute`, `rg-cr-compute-pilot`, `rg-cr-files`, `rg-cr-imagebuild`, and `stcriac`/`stcrreceipts` data planes) | **Strictly prohibited**—no prod GitHub Actions runners, ServiceNow, or OIDC push credentials anywhere in recovery tenant |

### Non-negotiable containment rules

- **Offline-staged bootstrap & split WORM storage:** Never bootstrap `Invoke-CleanRoomActivate.ps1` unverified from `stcriac` to self-verify. Stage `Invoke-CleanRoomActivate.ps1`, the pinned offline signing public key, and the expected digest manifest out-of-band on the operator workstation (or pin verified git commit SHA in ephemeral Cloud Shell for Tier 1). Split WORM storage into two accounts:
  - **`stcriac`** (read-only IaC/scripts container): activation identity receives `Storage Blob Data Reader` only—zero write roles. Every downloaded script or Bicep template must pass detached-signature verification against the offline signing key (or pinned immutable blob `versionId` + SHA-256 digest) before execution.
  - **`stcrreceipts`** (immutable receipts and batched log archives): split into **separate containers** with matching container-level WORM policies and ABAC conditions—`incident-receipts/` and `incident-logs/` (`30–90d` locked WORM; **cannot be deleted until retention expires**) vs. `canary/` (`1–7d` or unlocked retention for disposable drills/labs). Use a **custom data-plane role** (or ABAC condition) granting blob create/write/read **without** `Microsoft.Storage/storageAccounts/blobServices/containers/blobs/delete`.
- **Hostile-endpoint RDP hardening (`hostile-endpoint` / `itar-cui` default):** Apply these AVD host pool RDP properties (Bicep/preflight **rejects `rdpHardeningProfile == 'standard'` whenever `cloud == 'usgov'`** per [Decision 0013](../decisions/0013-azure-us-government-and-gcc-high-support.md)):
  - `drivestoredirect:s:` (disable local drive redirection)
  - `redirectclipboard:i:0` (disable bidirectional clipboard)
  - `redirectprinters:i:0` (disable printer redirection)
  - `redirectcomports:i:0` (disable COM port redirection)
  - `usbdevicestoredirect:s:` (disable USB redirection)
  - `enablerdsaadauth:i:1` (enables Entra ID SSO for RDP—**not** screen-capture protection)
  - **Screen-capture protection, watermarking & FIPS/TLS 1.2+:** Enforce `fEnableScreenCaptureProtection`, `fEnableWatermarking`, and **FIPS 140 / TLS 1.2+** via **both** Intune Settings Catalog (when enrolled) **and** Local Group Policy / registry defaults baked into the golden image (mandatory fallback for air-gapped Tier 2 or Windows Server hosts without Intune).
- **Forensic vs. zero-residue split:** Use **Ephemeral OS disks** (Temp Disk placement on v5 SKUs) for stateless business-continuity desktops (guaranteed zero local residue on deletion; cannot be snapshotted or deallocated). Use **Managed OS disks** only on dedicated IR/forensics pools (`stopped-managed`) where responders must preserve live investigation state, hibernate, or capture disk snapshots.

## Composable three-pattern architecture contract

Deploy one locked Layer 1 Cold Foundation (shared Workspace only) and attach independent Layer 2 compute stacks (`ephemeral-burst`, `stopped-managed`, or both) with zero edits to Layer 1.

<!-- more -->

| Layer / Stack | Owned resources | Key configuration & lock mode | Pattern mapping |
|---|---|---|---|
| **Layer 3: Activation & governance** | Offline-staged PowerShell 7 scripts (single `.ps1`, callable from PowerShell and Bash per `Decision 0006`); optional Entra Access Packages / PIM in v2 BAU | Verifies `stcriac` detached signature or pinned `versionId` + SHA-256 via offline key; enforces `go batch` + worst-case `maxEstimatedSpendUsd` gate on every spend-bearing stack/run | Shared across Patterns A, B, and C |
| **Layer 2a: `stack-cr-compute` (`ephemeral-burst`, `rg-cr-compute`)** | Dedicated **Host Pool** (`vmNamePrefix` e.g. `cr-ephem-`; SHC in `commercial`, standard pool in `usgov`), **Application Group**, **Dynamic Autoscaling plan**, **ephemeral NAT Gateway + Standard Public IP** (outputs `natGatewayId` & `applicationGroupResourceId`; does **not** declare Layer 1 subnet or Workspace) | Ephemeral OS Disks (`$0` disk), Temp Disk placement, `MinActive = 100%`; script imperatively attaches/detaches `natGatewayId` and updates Workspace `applicationGroupReferences`; detach NAT, remove app-group ref, and scale SHC/direct VMs to `0` **before** `az stack group delete --action-on-unmanage deleteAll` | **Pattern B (v1)**; `recovery-burst` pool in **Pattern C** |
| **Layer 2b: `stack-cr-compute-pilot` (`stopped-managed`, `rg-cr-compute-pilot`)** | Dedicated **Host Pool** (`vmNamePrefix` e.g. `cr-pilot-`; standard managed), **Application Group**, **Power Management Autoscale plan**, managed-disk VMs (`S10`/`E10`), optional Personal Hibernate (outputs `applicationGroupResourceId`; does **not** declare Layer 1 Workspace) | `Start VM on Connect` (`~45–90s`); `MinActive = 0%`; `go batch` gated; script runs additive/subtractive `Update-AzWvdWorkspace`; `denyDelete` active during incidents (explicitly cleared or deallocated on stand-down, preserving forensic snapshots) | **Pattern A**; `ir-pilot` pool in **Pattern C** |
| **Layer 2c: `stack-cr-files` (`enableCleanRoomFiles`, `rg-cr-files`, optional)** | Standard Azure Files share + Entra Kerberos config + temporary Private Endpoint (`snet-cr-pe`) + Private DNS Zone | `go batch` gated; isolated from `stack-cr-compute` so `deleteAll` never wipes responder profiles; teardown requires pre-delete export/snapshot + SHA-256 verify or `-DiscardLastCopy` | Optional across Patterns A, B, and C |
| **Layer 1: `stack-cr-foundation` (`rg-cr-foundation`)** | **Shared AVD Workspace only** (no Host Pool/App Group), single-region isolated VNet (`10.220.0.0/22`), default-deny NSG, locked `acg-cr`, split WORM storage (`stcriac` + `stcrreceipts`), capped LA (`retentionInDays = 30`), Azure Budget (`ag-cr-budget`) | `--deny-settings-mode denyWriteAndDelete` with **exact `excludedActions`**: `workspaces/write` (Workspace `applicationGroupReferences`), `virtualNetworks/subnets/write` & `subnets/join/action` (NAT/NIC/PE attach-detach), `OperationalInsights/workspaces/write` (daily cap raise/reset), and `galleries/images/versions/write` & `delete` (RBAC-restricted image-promotion operator only) | Shared across Patterns A, B, and C |

### Pattern comparison and platform constraints

| Pattern | Archetype(s) | Peacetime idle floor (Azure infra) | Cold-start wait | Best for | Key Azure / AVD constraints |
|---|---|---|---|---|---|
| **Pattern B (`jit-ephemeral`, v1)** | `ephemeral-burst` (`stack-cr-compute`) | `<= $10/mo` (`stcriac`, `stcrreceipts`, 1 `acg-cr` replica, capped LA; `$0` VM, `$0` OS disk, `$0` NAT, `$0` DNS) | `~3–6 min` (create, boot, register) | Business continuity, infrequent drills, contractors, zero-residue clean room | `Start VM on Connect` cannot create VMs from `0`. Ephemeral disks cannot be deallocated. Dynamic Autoscaling (`MinActive = 100%`) is **commercial-only**; `usgov` deploys direct Ephemeral VMs with `@secure()` registration tokens and requires explicit idle shutdown/burn-down. |
| **Pattern A (`stopped-pool`)** | `stopped-managed` (`stack-cr-compute-pilot`) | `<= $10/mo` Layer 1 + `S10`/`E10` disks (+ standing NAT Gateway if not ephemeral) | `~45–90s` (`~20–40s` with Personal Hibernate) | Sporadic IR analysts expecting native Windows App start | Pooled `Start VM on Connect` starts at most **1 VM every 5 minutes**; concurrent overflow returns `No resources available`. Personal Hibernate is **incompatible with FSLogix and App Attach**. |
| **Pattern C (`pilot-burst`)** | `stopped-managed` (`ir-pilot`) + `ephemeral-burst` (`recovery-burst`) | 1–2 deallocated IR disks + Layer 1 | `<90s` IR entry; `~3–6 min` staff burst | Real ransomware events needing immediate IR entry plus elastic clean-room scale | Two **separate** stacks/pools share one Workspace (`stack-cr-foundation`) with distinct `vmNamePrefix` values (`cr-pilot-` vs. `cr-ephem-`) because AVD cannot mix managed and ephemeral disks in one SHC pool. |

### How SHC scaling works without trapping hosts at `minHostPoolSize = N`

- **Active window (Pattern B `commercial`):** Set `minHostPoolSize = 0`, `maxHostPoolSize = maxHostCount`, and `Minimum percentage of active hosts = 100%` in Dynamic Autoscaling schedules so idle hosts with zero sessions are **deleted**, not stranded. To pre-warm `N` hosts immediately on activation, set SHC desired host count to `N` (or set `minHostPoolSize = N` only inside the active ramp-up/peak schedule window while keeping off-peak `minHostPoolSize = 0`).
- **Burn-down sequence:** Never rely on `az stack group delete --action-on-unmanage deleteAll` alone for SHC VMs or attached NAT Gateways. `Invoke-CleanRoomBurnDown.ps1` sets Dynamic Autoscaling `minHostPoolSize = 0` and `maxHostPoolSize = 0` (and SHC desired count to `0`), forces logoff, polls Azure Resource Graph with a **3–5 minute cap and exponential backoff** before falling back to direct `Remove-AzVM` / `Remove-AzNetworkInterface` deletion, **detaches `properties.natGateway.id` from `snet-avd-hosts`**, and **only then** runs `az stack group delete --action-on-unmanage deleteAll`.
- **`usgov` direct Ephemeral VM lifecycle:** Direct Ephemeral VMs do not auto-delete on idle and will bill 24/7 until terminated. Pair every `usgov` activation with mandatory operator TTL stand-down (or the optional `Decision 0040`-style timer reaper) invoking `Invoke-CleanRoomBurnDown.ps1`'s direct `Remove-AzVM` + `stack-cr-compute` `deleteAll` path.
- **Mandatory RDS session timeouts:** Enforce `MaxDisconnectionTime` (`15–30 min`, strictly `> 5 min`), `MaxIdleTime` (`30–60 min`), and `ResetBroken` (`Log off`) via **Intune Settings Catalog** (avoid OMA-URI on Windows 11 multi-session) **plus** Local GPO/registry defaults baked into the golden image for non-Intune Tier 2 or Windows Server hosts.

## Live-grounded cost floor, quota, and separate-tenant licensing matrix

Verified `eastus` retail prices (2026-12-20) keep populated Layer 1 cold Azure infrastructure at `<= $10/mo`, cost all ephemeral/DNS/LA meters honestly, and separate Tier 2 licenses.

<!-- more -->

### Live `eastus` Consumption pricing baseline (Azure Retail Prices API, 2026-12-20)

| Component / SKU | Role & local temp disk | Hourly / monthly retail rate (`eastus`) | Idle cost at `0` active users | Notes |
|---|---|---|---|---|
| `Standard_D4ads_v5` | Primary Ephemeral 4 vCPU / 16 GiB RAM, **150 GiB temp disk** | `$0.206/hr` compute-only (AHB/M365); `$0.39/hr` Windows Server PAYG | `$0/mo` (deleted in Pattern B) | **Default index 0** in `skuFallbackList`; fits 127 GiB Win11 image (~23 GiB remaining temp) |
| `Standard_D4ds_v5` | Secondary Ephemeral 4 vCPU / 16 GiB RAM, **150 GiB temp disk** | `$0.226/hr` compute-only (AHB/M365); `$0.41/hr` Windows Server PAYG | `$0/mo` (deleted in Pattern B) | **Default index 1** in `skuFallbackList` (same 4 vCPU draw) |
| `Standard_E4ads_v5` | Tertiary Ephemeral 4 vCPU / 32 GiB RAM, **150 GiB temp disk** | `$0.262/hr` compute-only (AHB/M365); `$0.446/hr` Windows Server PAYG | `$0/mo` (deleted in Pattern B) | **Default index 2** in `skuFallbackList` (same 4 vCPU draw; zero vCPU doubling) |
| `Standard_E4ds_v5` | Optional 4 vCPU / 32 GiB RAM, **150 GiB temp disk** | `$0.288/hr` compute-only (AHB/M365); `$0.472/hr` Windows Server PAYG | `$0/mo` (deleted in Pattern B) | Optional Intel memory-optimized 4-vCPU Temp-Disk v5 fallback |
| `Standard_D8ds_v5` | Opt-in surge 8 vCPU / 32 GiB RAM, **300 GiB temp disk** | `$0.452/hr` compute-only (AHB/M365); `$0.82/hr` Windows Server PAYG | `$0/mo` (deleted in Pattern B) | **Opt-in surge SKU only** (removed from default fallback to avoid doubling vCPU/cost) |
| `Standard_D2ds_v5` | 2 vCPU / 8 GiB RAM, **75 GiB temp disk** | Excluded for Win11 Ephemeral | N/A | **Ineligible** for 127 GiB Win11 image on Temp Disk placement |
| **Ephemeral OS Disk** | Temp Disk placement (`ephemeral-burst`, v5 series) | `$0/mo` | `$0/mo` | Cannot deallocate, snapshot, back up, or capture image |
| `S10 LRS` (128 GiB Standard HDD) | Stopped IR/pilot OS disk (`stopped-managed`) | `$5.888/mo` (`$0.0005/10K` ops) | `$5.888/disk/mo` | Lowest managed-disk idle floor for stopped pilots |
| `E10 LRS` (128 GiB Standard SSD) | Balanced stopped IR disk (`stopped-managed`) | `$9.60/mo` (`$0.91/mo` mount, `$0.002/10K` ops) | `$9.60/disk/mo` | Better boot/interactive responsiveness for `ir-pilot` |
| `P10 LRS` (128 GiB Premium SSD) | High-IOPS managed disk (`stopped-managed`) | `$19.71/mo` (`$0.91/mo` mount) | `$19.71/disk/mo` | Avoid for idle cold pools unless IR latency requires Premium SSD |
| **Ephemeral Standard NAT Gateway + PIP** | Outbound egress for `snet-avd-hosts` (`defaultOutboundAccess = false`) | `~$0.045/hr` NAT + `$0.045/GB` data + `~$0.005/hr` Standard PIP | `$0/mo` (detached & deleted with `stack-cr-compute`) | Standing NAT Gateway for always-attached stopped pools adds `~$36.50/mo` outside `<= $10/mo` cold floor |
| **Private Endpoint (active incident only)** | Temporary backup-vault / Azure Files access (`snet-cr-pe`) | `~$0.01/hr` per PE (`~$7.30/mo` if left running) | `$0/mo` (deleted at burn-down) | Owned by `stack-cr-files` or incident activation |
| **Private DNS Zone (assigned to Layer 2c / opt-in)** | `privatelink.*` resolution per `C26` | `$0.50/zone/mo` (+ query fees) | `$0/mo` (cold v1 stateless) | Assigned to `stack-cr-files` / ephemeral activation; if retained in Layer 1, count explicitly in Check 1 |
| **WORM Blob Storage (`stcriac` + `stcrreceipts`)** | Hot LRS signed IaC + split WORM containers (`incident-*` vs `canary`) | `$0.0208/GB-mo` capacity + `$0.05/10K` Write/List ops | `<$0.50/mo` (batched compressed archives, `<10 GB`) | Locked `30–90d` WORM blocks `stcrreceipts` / `rg-cr-foundation` deletion until expiry; use `canary/` (`1–7d`/unlocked) for disposable labs |
| **Azure Compute Gallery (`acg-cr`)** | **1–2 retained** hardened image versions (1 replica each) | Standard snapshot rates (~25–50 GB used blocks/version) | `~$1.25–$5.00/mo` | Cap retention at 1–2 versions; periodic AIB build compute/staging billed separately under `go batch` |
| **Log Analytics (`PerGB2018`, `retentionInDays = 30`)** | Cold control-plane tables only (`WVDConnections`, `WVDCheckpoints`, `WVDErrors`, alerts) | **`$2.30–$2.76/GB` ingested** (`eastus`, first GB billed if billing-account grant used) + `$0.10/GB/mo` retention `>31d` | `~$0.50–$2.50/mo` steady-state | `logAnalyticsDailyCapGb = 0.5` is a **ceiling**, not a target (`0.5 GB/d * 30d` = `$34.50–$41.40/mo` if saturated); filter noisy tables and reset cap at burn-down |
| **AVD control plane** | Broker, Gateway, Web Access, Autoscale, Automated Host Pools | `$0/mo` platform fee | `$0/mo` | User licensing applies separately (see below) |

### Offline `usgov` pricing fallback (`Decision 0013` / `C26`)

When `cloud == 'usgov'` and `prices.azure.com` is blocked by a boundary firewall, preflight cost estimation falls back to the pinned US Government retail rate snapshot defined under `C26` (`avd-cloud-environments/v1`) and emits a warning stating the snapshot date.

### Single-region Temp-Disk v5 quota strategy (no `v6 NVMe`, honest scope)

- Request **free vCPU quota** ahead of time across **3 Temp-Disk-backed 4-vCPU v5 families** (`Standard_D4ads_v5`, `Standard_D4ds_v5`, `Standard_E4ads_v5`) and multiple Availability Zones **within the primary region**. *(v1 Layer 1 is single-region; multi-region failover is an explicit opt-in expansion that deploys and budgets a second-region VNet and `acg-cr` replica.)*
- **Do not include `v6 NVMe` SKUs** for AVD SHC Ephemeral OS disks until Microsoft supports NVMe Ephemeral placement for AVD. Enforce preflight `tempDiskSizeGiB >= 127` and Temp Disk placement verification for every SKU in `skuFallbackList`.
- Free quota is authorization, **not** guaranteed physical capacity during a wide-area disaster. Guaranteed capacity requires a separately approved paid Capacity Reservation addendum under [Guardrail 5](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md#5-free-and-open-first-paid-services-need-a-decision).

### Separate-tenant licensing compliance (Tier 2 critical rule)

1. **No cross-tenant entitlement carryover:** Microsoft 365 E3/E5/Business Premium or Windows Enterprise licenses assigned in **Tenant A (production)** do **not** confer AVD access rights in **Tenant B (recovery)**. (Entra ID P1 multitenant-org sharing covers Entra ID only, not AVD session rights.)
2. **Per-User Access Pricing does NOT cover internal users:** AVD Per-User Access Pricing applies strictly to **external commercial purposes**, never internal employees, IR staff, or contractors performing internal recovery work.
3. **Compliant Tier 2 options (billed separately outside the `<= $10/mo` Azure infrastructure cold floor):**
   - **Option 1 (Win11 multi-session — IR core + burst):** Pre-stage a small pool of eligible seats (Windows VDA per user or M365 F3/Business Premium/E3) for named core IR responders in the recovery tenant (recurring license cost tracked outside Azure infra meters), plus a documented CSP/NCE/EA rapid-procurement play for incident-time burst seats.
   - **Option 2 (Windows Server + RDS):** Deploy Windows Server 2022/2025 session hosts using eligible **RDS CALs with Software Assurance** or **Windows Server PAYG** compute meters (`$0.39/hr` `D4ads_v5`, `$0.41/hr` `D4ds_v5`, `$0.446/hr` `E4ads_v5` in `eastus`) where licensing terms permit during recovery activation.
   - **Option 3 (Lab/canary acceptance tests only):** Use **Azure Dev/Test** subscriptions strictly for non-production acceptance tests and drills per Microsoft's Dev/Test offer terms.

## Hardened clean-room plumbing

Refresh images in-tenant with AIB guards, bind all endpoints to `C26`, secure `usgov` registration tokens, and lock optional Entra Kerberos FSLogix.

<!-- more -->

### 1. Air-gapped image refresh (`Decision 0042` AIB-first guards)

- **Azure Image Builder (AIB) primary path:** Run AIB inside a dedicated, temporary `rg-cr-imagebuild` inside the recovery subscription with zero prod CI push credentials. (Packer remains optional only for adopters explicitly opting into HashiCorp's **BSL 1.1** license terms per [Decision 0042](../decisions/0042-native-first-iac-park-avd-hcl-opentofu-port.md).)
- **Mandatory AIB lifecycle & payload guards:**
  - Set `buildTimeoutInMinutes` (default `90`, max `120`) and preflight-check build-VM vCPU quota.
  - Pre-create/pre-tag and record exact `stagingResourceGroup` + `runId` **before** submitting the AIB build (so mid-build crashes never leave untrackable `IT_*` RGs). Never delete using a global `IT_*` wildcard prefix; verify receipt signature/SHA-256 and exact RG prefix + `runId` tag before deletion.
  - Verify SHA-256 checksums/signatures on all AIB customizer tool downloads before execution.
  - Include periodic AIB build compute, staging, Gallery (`1–2` retained versions), and temporary egress meters in the `go batch <id> $<total>` estimate.
  - Cancel any active image build **before** deleting `Microsoft.VirtualMachineImages/imageTemplates`.
- **Image contents & promotion gate:** Bake OS updates, Defender/security baseline, Edge/browser, recovery admin tools, Local GPO RDP/screen-capture/watermarking/FIPS/TLS 1.2+/session-timeout defaults (non-Intune fallback), and AVD prerequisites directly into the image. Exclude prod RMM agents, prod VPN clients, and prod AD join artifacts. Emit a SHA-256 manifest (source Marketplace version, patch level, package list, negative agent scan) to `stcrreceipts` before the RBAC-restricted image-promotion operator promotes the version into `acg-cr` and prunes versions beyond the 1–2 version cap.

### 2. Cloud-bound VNet, outbound egress, and `usgov` runtime protection (`C26`)

- **Cloud contract (`C26` / `avd-cloud-environments/v1`):** Never hardcode commercial endpoints. Bind every script and Bicep module to `cloud = 'commercial' | 'usgov'` via `avd-assess`'s canonical `contracts/cloud-environments.json` (`C26`):
  - `commercial`: `AzureCloud`, `graph.microsoft.com`, `login.microsoftonline.com`, `wvdhpustgr0prod.blob.core.windows.net` (Dynamic Autoscaling agent package), `privatelink.file.core.windows.net`, `privatelink.blob.core.windows.net`.
  - `usgov`: `AzureUSGovernment`, `graph.microsoft.us`, `login.microsoftonline.us`, `privatelink.wvd.azure.us`, `privatelink-global.wvd.azure.us`, `privatelink.file.core.usgovcloudapi.net`, `privatelink.blob.core.usgovcloudapi.net`, AVD agent/DSC download endpoints from `C26`, regions `usgovvirginia`, `usgovarizona`, `usgovtexas`.
  - **Fail-closed cloud-boundary guard:** Abort before the first network request if `Az`, `az` CLI, `MgGraph`, or handoff metadata disagree on the active cloud.
- **Outbound egress (`defaultOutboundAccess = false`):** Because Azure retired default outbound access for new VNets using API versions after March 31, 2026, `snet-avd-hosts` cannot rely on implicit public SNAT. Keep `snet-avd-hosts` owned exclusively by `stack-cr-foundation` (avoiding `DeploymentStackResourceAlreadyManagedByAnotherStack`). In Pattern B, `compute-ephemeral.bicep` deploys only the **ephemeral Standard NAT Gateway + Standard Public IP** in `rg-cr-compute` and outputs `natGatewayId` (`~$0.05/hr` + `$0.045/GB`); `Invoke-CleanRoomActivate.ps1` / `Invoke-CleanRoomBurnDown.ps1` imperatively attach and detach `natGatewayId` via `az network vnet subnet update --nat-gateway` / `--remove natGateway` while preserving the default-deny NSG (`$0/mo` cold after burn-down). Pattern A/C stopped pools either attach an ephemeral NAT Gateway on activation or budget a standing NAT Gateway (`~$36.50/mo`) outside the `<= $10/mo` cold floor.
- **Default-deny NSG rules:** Deny inbound Internet, deny east-west traffic between session hosts, and deny RFC 1918 traffic toward production CIDRs. Allow required `AzureVirtualDesktop`, `AzureCloud`, `AzureMonitor`, and KMS service tags plus the `C26`-bound AVD agent/DSC endpoints (`wvdhpustgr0prod.blob.core.windows.net` in `commercial`; `usgov` equivalents in `C26`).
- **Backup-vault plumbing (active incident only):** Keep immutable backup vault connections closed in cold state. On activation, allowlist only the immutable backup vendor's control-plane endpoints or attach a temporary **Private Endpoint** inside `snet-cr-pe`, then delete it during burn-down.
- **`usgov` direct Ephemeral VM bootstrap & token protection:** Because Dynamic Autoscaling is unavailable in `AzureUSGovernment`, `compute-ephemeral.bicep` provisions direct Ephemeral VMs using a short-lived host-pool registration token (`<= 2h` TTL), `AADLoginForWindows` Entra join, and checksum-verified DSC/CustomScript AVD agent bootstrap. Protect the registration token at runtime:
  - Pass via **`@secure()` Bicep parameter** (or in-template `listRegistrationTokens()` / Key Vault secret reference)—**never** via plaintext `az stack group create` CLI flags.
  - Inject into VM extensions strictly through **`protectedSettings`** (never public `settings` or shell-interpolated `commandToExecute`).
  - Never commit or write the token to git, logs, or `stcrreceipts`.

### 3. User state and Entra Kerberos (optional `stack-cr-files`)

- **v1 default — Stateless local profiles (`$0/mo`):** Zero Azure Files share, zero cross-session contamination, fastest boot, clean slate on burn-down.
- **Optional persistence — Standard Azure Files (`enableCleanRoomFiles = true`, isolated in `stack-cr-files`):**
  - Enable `CloudKerberosTicketRetrievalEnabled = 1` via **Intune Settings Catalog** (never OMA-URI on Windows 11 multi-session) and `LoadCredKeyFromProfile = 1`.
  - Enforce **AES-SHA1 / AES-256 Kerberos encryption** (mandatory post-April 2026 RC4 hardening).
  - When Private Endpoints are active, add the `C26` `privatelink` identifier URI (`privatelink.file.core.windows.net` or `privatelink.file.core.usgovcloudapi.net`) to the storage app registration and assign the Private DNS Zone to `stack-cr-files`.
  - **Compensating controls for MFA exclusion:** Excluding the storage account's Entra enterprise app from interactive MFA Conditional Access **must** be paired with Conditional Access constraints requiring compliant/Entra-joined clean-room devices and clean-room VNet egress, plus storage-account `defaultAction = Deny` with Private Endpoint / VNet-only access.

## v1 reference implementation design (Pattern B in `avd-landing-zone`)

Implement Pattern B as isolated Deployment Stacks (`denyWriteAndDelete` foundation with exact `excludedActions` + `deleteAll` compute) and four single-`.ps1` scripts per `Decision 0006` and `0046`.

<!-- more -->

### Target repository layout (`avd-landing-zone/planes/cyber-recovery/`)

| Path | Responsibility | Lifecycle / Stack |
|---|---|---|
| `infra/foundation.bicep` | Shared AVD Workspace **only**, single-region VNet (`10.220.0.0/22`), default-deny NSG, locked `acg-cr`, `stcriac` (read-only WORM), `stcrreceipts` (split `incident-*` / `canary` WORM containers, no-delete custom role), capped LA (`retentionInDays = 30`), multi-threshold Azure Budget (`ag-cr-budget`) | `stack-cr-foundation` (`rg-cr-foundation`, `denyWriteAndDelete` with exact `excludedActions`) |
| `infra/compute-ephemeral.bicep` | Archetype 1 (`vmNamePrefix = 'cr-ephem-'`): SHC Host Pool + App Group + Dynamic Autoscaling (`MinActive = 100%`) in `commercial`, or direct Ephemeral VMs (`@secure()` token + `protectedSettings`) in `usgov`; ephemeral NAT Gateway + PIP; outputs `natGatewayId` & `applicationGroupResourceId` (does **not** declare Layer 1 subnet or Workspace) | `stack-cr-compute` (`rg-cr-compute`, detach NAT + remove Workspace ref + scale to `0` before `deleteAll`) |
| `infra/compute-stopped.bicep` | Archetype 2 (`vmNamePrefix = 'cr-pilot-'`, Patterns A & C): Managed-disk Host Pool + App Group + `Start VM on Connect` + Power Management Autoscale (`MinActive = 0%`) + optional Personal Hibernate; outputs `applicationGroupResourceId` (does **not** declare Layer 1 Workspace) | `stack-cr-compute-pilot` (`rg-cr-compute-pilot`, `go batch` gated, `denyDelete` active) |
| `infra/files-cleanroom.bicep` | Optional Standard Azure Files + Entra Kerberos + temporary PE (`snet-cr-pe`) + Private DNS Zone | `stack-cr-files` (`rg-cr-files`, `go batch` gated, pre-delete export + `-DiscardLastCopy`) |
| `params/tier1-same-tenant.bicepparam` | Same-tenant isolated subscription defaults (`isolationTier = 'tier1'`) | Versioned in repo, zero IDs |
| `params/tier2-clean-room.bicepparam` | Separate recovery tenant defaults (`isolationTier = 'tier2'`, strict NSG, stateless default) | Versioned in repo, zero IDs |
| `scripts/Invoke-CleanRoomActivate.ps1` | **Staged/verified offline**; verifies `stcriac` signatures/hashes, `C26` guard, worst-case `go batch` gate, 4-vCPU Temp-Disk v5 fallback with full rollback; imperatively attaches `natGatewayId` and additively updates Workspace `applicationGroupReferences` (`Update-AzWvdWorkspace`); enrolls newly provisioned session-host Entra `deviceId`s into the **explicit clean-room AU** and records `registeredDeviceIds` in `stcrreceipts` | Single PowerShell 7 script callable from PowerShell & Bash (`Decision 0006`, `platforms.json`); `Get-Help -Full` / `-Log` (`Decision 0046`) |
| `scripts/Invoke-CleanRoomCanary.ps1` | Monthly 1-VM drill under explicit `go batch` cap; writes receipt to `canary/` container (`1–7d`/unlocked retention) and burns down | Single PowerShell 7 script (`platforms.json`); `Report Complete` provenance footer (`Decision 0046`) |
| `scripts/Invoke-CleanRoomBurnDown.ps1` | Timed batched log export -> disable/revoke **responders** -> remove Workspace app-group ref (subtractive `Update-AzWvdWorkspace`) -> scale SHC/direct VMs `0` (bounded ARG poll + ARM fallback) -> **detach NAT** -> reset LA cap -> `deleteAll` compute/NAT/PE -> AU device cleanup -> `burndown` receipt -> end operator session | Single PowerShell 7 script (`platforms.json`); `-DiscardLastCopy` strictly guards persistent data |
| `scripts/Remove-OrphanedCleanRoomDevices.ps1` | Regex-validates per-pool `vmNamePrefix` (`^[a-z0-9-]{3,10}$`), parameterized OData filter, verifies **explicit AU** membership + receipt `registeredDeviceIds` (or zero live ARM VM) + **live ARM VM non-existence** before Entra Graph `DELETE` (**no unattended Intune deletion in Tier 1 MI**) | Single PowerShell 7 script (`platforms.json`); `reusable-hygiene.yml` checked (`Decision 0046`) |

### Core Bicep parameter contract

| Parameter | Allowed values | Default (v1) | Behavior |
|---|---|---|---|
| `cloud` | `commercial` \| `usgov` | `commercial` | Selects `C26` (`avd-cloud-environments/v1`) endpoints, DNS zones, pricing snapshot, and `usgov` direct Ephemeral VM path |
| `isolationTier` | `tier1` \| `tier2` | `tier2` | Enforces cloud-only recovery identity, zero-peering, and AU-scoped hygiene assertions |
| `computeProfile` | `jit-ephemeral` \| `stopped-pool` \| `pilot-burst` | `jit-ephemeral` | Pattern B (`stack-cr-compute`), Pattern A (`stack-cr-compute-pilot`), or Pattern C (both pools under 1 Workspace) |
| `vmNamePrefix` | `^[a-z0-9-]{3,10}$` | `'cr-ephem-'` / `'cr-pilot-'` | Distinct per-pool prefix so Pattern C cleanup never crosses pools; regex-validated against OData injection |
| `targetHostCount` | `0..maxHostCount` | `0` (cold) | Initial session hosts on activation |
| `maxHostCount` | `1..500` | `10` | Hard ceiling preventing runaway incident/drill compute |
| `maxEstimatedSpendUsd` | positive decimal | required per run | Preflight cap priced against **worst-case** `max(skuFallbackList hourly) * maxHostCount * ttlHours + NAT/data` across ALL spend-bearing stacks/runs; re-checked before fallback SKU switches |
| `skuFallbackList` | 4-vCPU Temp-Disk v5 `string[]` (`>=127 GiB`) | `['Standard_D4ads_v5','Standard_D4ds_v5','Standard_E4ads_v5']` | Single-region 4-vCPU failover list (zero vCPU doubling; excludes `v6 NVMe` and `D8ds_v5` unless opted in as surge SKU) |
| `buildTimeoutInMinutes` | `30..120` | `90` | Mandatory AIB build timeout ceiling in `rg-cr-imagebuild` |
| `logAnalyticsDailyCapGb` | decimal (`>=0.1`) | `0.5` (cold) | Ceiling (`0.5 GB/d`), raised during active incidents and **reset to `0.5` during burn-down/rollback**; `retentionInDays = 30` |
| `budgetAmountUsd` | positive decimal | `10` (cold) | Multi-threshold Azure Budget (`50%`/`80%`/`100%` on `ag-cr-budget`, Email/Push, `$0/mo`); note Azure Budgets fire once per threshold per billing month with `4–24h` lag |
| `ttlHours` | `1..168` | `8` | Written to receipt; enforced by operator stand-down or optional `Decision 0040`-style reaper |
| `keepRunningUntil` | ISO-8601 UTC or empty | `''` | Required when opting past TTL (`never leave the meter running`) |
| `enableCleanRoomFiles` | `bool` | `false` | Deploys optional isolated `stack-cr-files` (`rg-cr-files`, `go batch` gated) with Entra Kerberos + MFA compensating controls |
| `rdpHardeningProfile` | `hostile-endpoint` \| `standard` | `hostile-endpoint` | Bicep/preflight **rejects `'standard'` when `cloud == 'usgov'`**; enforces RDP blocks, screen capture, watermarking, and FIPS/TLS 1.2+ |

### Planned Deployment Stack contract (`avd-landing-zone` PR target)

No copy-paste command block is published here until `avd-landing-zone/planes/cyber-recovery/` lands (honoring standalone Cloud Shell checks):

| Stack operation | Command & target | Key flags / guardrails |
|---|---|---|
| **Deploy Layer 1 Cold Foundation** | `az stack group create` on `stack-cr-foundation` (`rg-cr-foundation`, `./infra/foundation.bicep`) | `--action-on-unmanage detachAll`, `--deny-settings-mode denyWriteAndDelete` with six exact ARM actions across four services in `excludedActions`; requires `go batch` |
| **Activate Layer 2 Ephemeral Compute** | `az stack group create` on `stack-cr-compute` (`rg-cr-compute`, `./infra/compute-ephemeral.bicep`), then script attaches `natGatewayId`, runs additive `Update-AzWvdWorkspace`, and enrolls new Entra `deviceId`s into the explicit AU | Requires `go batch` + worst-case `maxEstimatedSpendUsd`; `@secure()` token in `usgov` (never CLI flag); never declares Layer 1 subnet or Workspace inside compute Bicep |
| **Stand down Layer 2 Ephemeral Compute** | Batched log export (bounded timeout) -> scale SHC/direct VMs `0` -> **detach NAT** -> reset LA cap -> `az stack group delete` on `stack-cr-compute` | `--action-on-unmanage deleteAll`; verifies `natGatewayCount == 0` and `publicIpCount == 0` |
| **Stand down Pattern A/C Pilot Pool** | Deallocate/hibernate `stack-cr-compute-pilot` (`rg-cr-compute-pilot`), snapshot forensics if requested | Requires `go batch` to activate; full deletion clears `denyDelete` explicitly and preserves snapshots unless `-DiscardLastCopy` |

### Ordered burn-down, rollback, TTL, and RBAC contract

1. **Burn-down order (`Invoke-CleanRoomBurnDown.ps1`):**
   - **(1) Timed, batched WORM log export:** Batch AVD/security logs into compressed archives and upload to `stcrreceipts` (`incident-logs/` or `canary/`) with a **bounded timeout (`<= 5 min`)**. If a single unreachable/compromised host or transient `stcrreceipts` outage blocks export past the timeout, record `exportStatus = 'partial' | 'failed'`, raise a high-priority operator alert, and **still proceed to terminate non-deallocatable Ephemeral VMs/NAT/PEs** so compute cannot bill indefinitely. Reserve `-DiscardLastCopy` strictly for deleting **persistent data** (`stack-cr-files`, forensic snapshots, or unexported persistent logs).
   - **(2) Disable and revoke responders (not operators):** Disable clean-room **responder** accounts and revoke responder refresh tokens while keeping the break-glass operator account (outside the responder AU) active.
   - **(3) Remove Workspace ref, scale to `0`, bounded poll, detach NAT, reset LA cap, delete compute stack:** Run subtractive `Update-AzWvdWorkspace` (removing only this stack's `applicationGroupResourceId`, preserving all other entries); force session logoff; scale SHC/Dynamic Autoscaling to `0` (`commercial`) or delete direct Ephemeral VMs (`usgov`); poll Resource Graph for **`3–5 min` max with exponential backoff** before falling back to direct `Remove-AzVM` / `Remove-AzNetworkInterface`; **detach `natGatewayId` from `snet-avd-hosts`** via `az network vnet subnet update --remove natGateway`; reset `logAnalyticsDailyCapGb = 0.5`; and **only then** delete `stack-cr-compute` (`--action-on-unmanage deleteAll`).
   - **(4) Clean up orphaned Entra devices safely:** Run `Remove-OrphanedCleanRoomDevices.ps1` (validates `^[a-z0-9-]{3,10}$` per-pool `vmNamePrefix`, parameterized OData query, explicit clean-room AU membership, presence in the activation receipt's `registeredDeviceIds` or zero live ARM VM, **and live ARM VM non-existence** before Entra Graph `DELETE`). Intune `managedDevices` cleanup is excluded from unattended Tier 1 MIs (handled via attended operator **Intune RBAC Scope Tags** or built-in Intune device cleanup rules).
   - **(5) Commit `burndown` receipt & close operator session:** Write signed/hashed `burndown` receipt with `Report Complete` provenance footer (`Decision 0046`) to `stcrreceipts`, then sign out the operator break-glass account.
2. **Complete partial-activation rollback (`Invoke-CleanRoomActivate.ps1`):** If every SKU in `skuFallbackList` fails (`QuotaExceeded` / `SkuNotAvailable`) or host registration times out—or if a fallback SKU would exceed `maxEstimatedSpendUsd`—immediately run subtractive `Update-AzWvdWorkspace`, scale SHC to `0`, delete partial VMs/NICs, **detach `natGatewayId` from `snet-avd-hosts`**, delete `stack-cr-compute` (including ephemeral NAT/PIP/PEs), reset `logAnalyticsDailyCapGb = 0.5`, and write a `failed-activation` receipt.
3. **Honest v1 TTL enforcement:** v1 baseline relies on **operator-invoked stand-down + multi-threshold `ag-cr-budget` (`50%`/`80%`/`100%`, Email/Push, `$0/mo`, notify-only, fires once/threshold/month, `4–24h` lag)**. Automated overnight TTL reaping is an explicit optional companion reusing [Decision 0040](../decisions/0040-serverless-avd-alz-alert-paging.md)'s `$0–$2/mo` Flex Consumption timer pattern with AU-scoped `Cloud Device Administrator` only (never `User Administrator`), costed separately when enabled.
4. **Activation/burn-down receipt schema (`stcrreceipts`):** Immutable JSON + SHA-256 checksum (raw IDs stay strictly inside the recovery tenant) recording `receiptType` (`activation` \| `failed-activation` \| `canary` \| `burndown`), `runId`, `timestampUtc`, `ttlExpiresAtUtc`, `keepRunningUntil`, `cloud`, `isolationTier`, `computeProfile`, `region`, `skuSelected`, `skuFallbackAttempts`, `registeredDeviceIds`, `imageGalleryVersion`, `imageSha256`, `rdpHardeningVerified`, `screenCaptureIntuneVerified`, `screenCaptureGpoVerified`, `nsgContainmentVerified`, `exportStatus` (`verified` \| `partial` \| `failed`), `localWormLogsManifestSha256`, `orphanedDevicesRemoved` (`entraCount`, `intuneCount`), and scoped `residualComputeCheck`:
   - **Must equal `0` on ephemeral burn-down:** `vmCount == 0`, `nicCount == 0`, `managedOsDiskCount == 0`, `natGatewayCount == 0`, `publicIpCount == 0`, `privateEndpointCount == 0`, `recordedAibStagingRgCount == 0`.
   - **Tracked against expected retained counts (Layer 1 / Pattern A/C / `files`):** `privateDnsZoneCount`, `forensicSnapshotCount`, `storageShareCount`.
5. **Least-privilege RBAC:**
   - Scope `Virtual Machine Contributor` strictly to `rg-cr-compute` (and `rg-cr-compute-pilot`), never `rg-cr-foundation`.
   - `stcriac`: `Storage Blob Data Reader` only. `stcrreceipts`: custom create/write/read role (**no `blobs/delete`**) ABAC-scoped to `incident-receipts/`, `incident-logs/`, and `canary/`.
   - **Entra roles:** Grant AU-scoped `Cloud Device Administrator` (**no `User Administrator`**) to `Remove-OrphanedCleanRoomDevices.ps1` and optional reapers, plus explicit **AU device-member add scope** to `Invoke-CleanRoomActivate.ps1` so newly Entra-joined hosts are enrolled into the clean-room AU at activation. Only operator activation/burn-down workflows hold AU-scoped `User Administrator` on the **responder-only AU** (break-glass operators excluded).

## Monthly canary drill, cross-repo rollout, and proving checks

Run a monthly `go batch`-gated 1-VM canary drill to prevent clean-room rot, and gate v1 acceptance on six falsifiable proving checks (`1`, `2a`, `2b`, `3`, `4`, `5`).

<!-- more -->

### Cross-repo rollout boundaries

| Repo | Artifact | Status / gating |
|---|---|---|
| `avd-ops` | This spec + [Decision 0047 (proposed)](../decisions/0047-near-zero-jit-cyber-recovery-desktops.md) | `plan` / `proposed` pending maintainer review & approval |
| `avd-landing-zone` | `planes/cyber-recovery/` Bicep Deployment Stacks + 4 single-`.ps1` scripts (`platforms.json`, `reusable-hygiene.yml` per `Decisions 0006, 0046`) | Primary active implementation (native-first per [Decision 0042](../decisions/0042-native-first-iac-park-avd-hcl-opentofu-port.md)) |
| `avd-current-state` | Read-only readiness/drift collector (canary freshness, 4-vCPU Temp-Disk v5 quota headroom, RDP/screen-capture/FIPS hardening, `denyWriteAndDelete` lock) | Future PR aligned with `C11` facts contract |
| `avd-assess` | Cyber-recovery readiness rubric checks & `C26` endpoint/offline pricing snapshot parity | Future PR aligned with `avd-current-state` |
| `avd-hcl` | Optional OpenTofu (`>= 1.11`) port | Parked per [Decision 0034](../decisions/0034-consolidate-control-planes-and-park-layers.md) and [Decision 0042](../decisions/0042-native-first-iac-park-avd-hcl-opentofu-port.md) |

### Six proving checks (falsifiable acceptance criteria before calling v1 done)

1. **Check 1 — Populated Cold Foundation idle floor & `denyWriteAndDelete`:** Deploy `stack-cr-foundation` (under `go batch`, `logAnalyticsDailyCapGb = 0.5`, `retentionInDays = 30`, multi-threshold `ag-cr-budget`), **populate 1 `acg-cr` image replica, and run 1 canary ingestion cycle**. Confirm `0` VMs/NICs/managed OS disks/NAT/PIPs/PEs/Private DNS Zones (unless opted in), `denyWriteAndDelete` blocking direct NSG/WORM edits while allowing the six exact ARM actions across four services in `excludedActions`, and projected Azure infra idle rate `<= $10/mo` (`eastus`, excluding separate Tier 2 user licenses).
2. **Check 2a — Commercial Pattern B activation, distinct fallback & containment (`targetHostCount >= 2`):** Under `go batch`, verify (i) preflight quota skip on a `0`-quota SKU (`QuotaExceeded`) and (ii) async `SkuNotAvailable` fallback handler test in unit/integration tests; confirm fallback strictly within 4-vCPU `skuFallbackList` and re-validated `maxEstimatedSpendUsd`, imperative NAT attach (`snet-avd-hosts` default-deny NSG ID unchanged) and egress to `wvdhpustgr0prod.blob.core.windows.net`, `2/2` `Available` hosts inside `10 minutes`, blocked clipboard/drive/printer/USB RDP properties, **separate assertions** for Intune and Local GPO screen-capture/watermarking/FIPS policies, blocked TCP probe against an **explicitly OS-firewall-allowed listening port** on Host 2 paired with `Get-AzEffectiveNetworkSecurityGroup` check, and `stcrreceipts` activation receipt containing `registeredDeviceIds`.
3. **Check 2b — `AzureUSGovernment` / GCC High offline CI check (`standing: guarded`):** Per [Decision 0013](../decisions/0013-azure-us-government-and-gcc-high-support.md), verify zero commercial URIs, `C26` endpoint/DNS/agent-DSC binding, fail-closed cross-SDK cloud-boundary mismatch abort, offline US Gov retail pricing fallback, rejection of `rdpHardeningProfile == 'standard'`, `@secure()` token + `protectedSettings` static check, **and mocked direct Ephemeral VM activation AND teardown**.
4. **Check 3 — Bounded burn-down, NAT detach, LA cap reset & AU-safe device hygiene:** Verify `Invoke-CleanRoomActivate.ps1` explicitly enrolled newly registered `registeredDeviceIds` into the clean-room AU. Run `Invoke-CleanRoomBurnDown.ps1` with a **simulated unreachable host / transient export outage** and verify timeout triggers alert + still terminates Ephemeral VMs/NAT/PEs (never stranding compute); verify persistent `stack-cr-files` data still requires `-DiscardLastCopy`. Confirm responder revocation and subtractive Workspace removal precede `deleteAll`, NAT detaches from `snet-avd-hosts` before stack delete, `logAnalyticsDailyCapGb` resets to `0.5`, all ephemeral `residualComputeCheck` counters equal `0` (retained Layer 1/Pattern A/C counts match expected), and `Remove-OrphanedCleanRoomDevices.ps1` removes the enrolled receipt-recorded devices while refusing both devices outside the explicit AU **and** live stopped `ir-pilot` VMs.
5. **Check 4 — Pattern A, Pattern C & pooled 5-minute cooldown assertion:** Attach `stack-cr-compute-pilot` (`cr-pilot-`) alongside `stack-cr-compute` (`cr-ephem-`) under `stack-cr-foundation` with zero edits to `foundation.bicep`; verify additive/subtractive `Update-AzWvdWorkspace` preserves **both** pools' `applicationGroupReferences` without clobbering. Verify `Start VM on Connect` boots Host 1 (`< 2 min`), assert that a second concurrent connection to a `maxSessionLimit = 1` stopped pooled host receives `No resources available` inside the 5-minute cooldown window and succeeds after cooldown or pre-warm, and confirm Personal Hibernate validation rejects deployments enabling FSLogix or App Attach.
6. **Check 5 — Monthly canary drill (`<$1/drill`, `go batch` gated):** Run `Invoke-CleanRoomCanary.ps1` (`1 x Standard_D4ads_v5` ephemeral + ephemeral NAT for `< 30 min` = `< $0.15` compute-only or `< $0.25` Windows Server PAYG plus `~$0.03` NAT/logs), verify offline-key `stcriac` signature check, Entra join, AVD registration, RDP/screen-capture/NSG checks, `canary/` receipt with `Report Complete` footer, and `0` ephemeral residual resources.
