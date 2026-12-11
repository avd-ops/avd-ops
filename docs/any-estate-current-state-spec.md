# Any-estate current-state specification (`avd-current-state`)

Status: draft (2026-12-10, red-team hardened; implementation gated behind [Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) Half A under [Decision 0036](knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md)).

> Personal project, not for production, as is, not affiliated with the author's employer, Liquidware, ServiceNow or Microsoft.

This specification defines the post-Half-A changes in `avd-current-state` (`avd_current_state_collector.ps1`, `avd_current_state_facts.ps1`, `avd_deployment_validator.ps1`, `avd_current_state_drift.ps1`, and `lib/AvdRebuildMap.psm1`) so it can read, fingerprint, validate, and produce redacted `C11` facts for **any** Azure Virtual Desktop or Azure VDI deployment—whether deployed natively, by Microsoft AVD LZA, or alongside/managed by vendors including Citrix, Nerdio, Omnissa, Login VSI (Login Enterprise), Parallels, and released Liquidware tools.

---

## 1. Non-negotiable invariants

1. **Strict `Reader`-only Azure and Graph posture.**
   `avd-current-state` continues to use only Resource Graph, ARM `GET`, and Microsoft Graph `GET` endpoints listed in `rebuild/scope.json` and enforced by `tests/ReadOnlyGuard.Tests.ps1`.
2. **Zero vendor control-plane credentials or runtime calls.**
   `avd-current-state` never authenticates to Citrix Cloud, Nerdio Manager, Omnissa Horizon, Parallels RAS, Login Enterprise, or Liquidware APIs, and never bundles proprietary SDKs or binaries. Vendor classification relies strictly on observable Azure control-plane and VM metadata.
3. **Zero-PII `C11` & small-cell boundary.**
   No subscription IDs, resource names, tags, hostnames, domain FQDNs, UNC paths (`localSmbProfilePath`), AD DS `JsonADDomainExtension.properties.settings` (`DomainName`, `OUPath`, `User`), custom VNet DNS IPs, or raw extension `settings` JSON ever enter `rebuild/` outputs or `avd-current-state-facts` (`C11`). Only closed enums, banded counts (`clusterHostsBand` >= `"3-9"` for `source: estate`), booleans, public Azure values, and keyed HMAC pseudonyms leave the estate.
4. **`H1.2` frozen 55-parameter manifest preservation.**
   All generalizations preserve exact backward compatibility with `H1.2`'s frozen 55-parameter `avd-current-state-lz-parameters/v1` contract (`rebuild/lz-parameters.json` at `2c441569`) in default greenfield LZA mode; generalized join/network outputs activate only under explicit brownfield mode or additive schema fields.

---

## 2. Current blockers in `avd-current-state`

Inspection of `avd-current-state` identifies four structural assumptions that currently block arbitrary Azure VDI / AVD estates:

1. **AVD-host-pool-only inventory center:** `avd_current_state_collector.ps1`, `avd_current_state_facts.ps1`, and `lib/AvdRebuildMap.psm1` iterate over `microsoft.desktopvirtualization/hostpools`. That captures native AVD overlays (Nerdio Manager, LZA, Login Enterprise targets on AVD, and future FleetCTRL-on-AVD), but leaves VDI estates that use non-AVD brokers on Azure VMs/VMSS (Citrix DaaS/MCS/PVS, Omnissa Horizon on Azure, Parallels RAS) invisible to host-pool rollups.
2. **`AvdRebuildMap.psm1` greenfield/`avdlz` coupling:**
   - Host pool names not matching `^vdpool-([a-z0-9]{2,8})-(dev|test|prod)...$` yield `ambiguous` for `namePrefix` and `environmentName`.
   - `JsonADDomainExtension` sets `enrollInIntune` to `unexpressible` ("Session hosts join AD DS; the landing zone joins Entra ID only").
   - Egress other than `Standalone` NAT Gateway or `HubPeered` `0.0.0.0/0` VirtualAppliance+peering sets `connectivityMode` to `unexpressible`.
   - Multi-CIDR VNets and pools without Private Endpoints set `spokeAddressPrefix` / `privateEndpointSubnetPrefix` to `unexpressible`.
3. **No vendor/management-plane classification:** Neither `rebuild/scope.json` nor `C11` classifies third-party VDI control planes, image/profile/monitoring agents, or benchmark harnesses present in the estate.
4. **Validator and drift defaults:**
   - `avd_deployment_validator.ps1` assumes native AVD post-deployment patterns (including `avdlz-*` tags/image markers in some checks and Entra Kerberos expectations).
   - `avd_current_state_drift.ps1` defaults to reading `avdlz-*` subscription deployments unless the caller manually runs `-ProposeBaseline` and `-BaselinePath`, and has no built-in expected-actor patterns for third-party autoscaling or host lifecycle automation.

---

## 3. Target design

### 3.1 Dual-tier workload discovery in `avd_current_state_collector.ps1`

Keep `Microsoft.DesktopVirtualization/*` discovery intact as **Tier A (Native AVD Host Pools)** and add **Tier B (Non-AVD VDI VM Clusters)** for subscriptions or resource groups where VDI workloads run on Azure VMs/VMSS without an AVD `hostPool` resource:

- **Tier A (`native-avd`):** Every `microsoft.desktopvirtualization/hostpools` resource and its linked session hosts, app groups, workspaces, scaling plans, VMs, NICs, extensions, storage, and Private Link/DNS topology.
- **Tier B (`brokered-vm-vdi` & Azure Local):** Group unlinked Azure VMs (`microsoft.compute/virtualmachines`), VMSS (`microsoft.compute/virtualmachinescalesets`), and Azure Local VM instances (`Microsoft.AzureStackHCI/virtualMachineInstances` per Decision `0023`) into synthetic estate workload groups **only when** they carry a confirmed VDI broker/agent signature (Section 3.3). Discovery filters MUST execute server-side in paginated Azure Resource Graph `where`/`project` queries (scoped optionally by `-ResourceGroupName` and bounded by artifact size/TTL caps) before writing `rebuild/` artifacts so large mixed subscriptions never hit ARM/ARG `12,000` reads/hr limits or GitHub Free 500 MB caps.
- **False-positive & baked-agent guard:** Ordinary IaaS application/database VMs stay out of Tier B (`vdiClusters`); subscriptions emit an aggregate `unattributedVmCount` alongside confirmed `vdiClusters` so golden-image-baked agents lacking Azure extensions are flagged cleanly without misreporting IaaS servers.

### 3.2 Identity, networking, and rebuild-map generalization

1. **Identity join classification (`facts` and `rebuild`):**
   - Replace the Entra-only binary assumption with an explicit `joinModel` classification per pool/cluster: `entra-id` (`AADLoginForWindows`), `adds` (`JsonADDomainExtension` — scrubbing settings on ingestion), `hybrid-entra` (`JsonADDomainExtension` + Microsoft Graph `/devices` `trustType == ServerAd` hybrid-join signal, falling back to `unknown` when `-Planes` omits `entra`), `entra-ds`, or `unknown`.
   - Preserve exact 55-parameter `lz-parameters.json` output in `greenfield` LZA mode (`H1.2`); in brownfield mode (`mode: brownfield`), classify `enrollInIntune` as `not-applicable` or `co-managed` when `joinModel` is `adds` / `hybrid-entra`.
2. **Brownfield topology & regional quota capability checks:**
   - Generalize `connectivityMode` to recognize: `Standalone` (NAT Gateway), `HubPeered` (UDR to NVA/Azure Firewall + peering), `VirtualWan` (`virtualhubs` connection), `ExpressRoute` (`expressroutecircuits` / gateway), `AzureFirewallDirect`, `DefaultOutbound`, and `Custom`.
   - Allow multi-prefix VNets (`spokeAddressPrefix` as primary prefix + count, or `multi-prefix` status), optional Private Endpoints (`enableAvdPrivateLink = false`), and `custom-naming` pool prefixes, paired with regional VM SKU (`centralus`/target region) and topology capability checks (`VirtualWan`/`ExpressRoute`/Tier B `vmSizes`).

### 3.3 Data-driven, read-only vendor fingerprinting (`signatures/vendors.json`)

Add a versioned, declarative signature table (`signatures/vendors.json`) evaluated against server-side-filtered ARM/ARG summaries (Resource Graph VM extensions, documented vendor-global tag key prefixes, Marketplace image publisher/offer, Managed Applications, and verified Marketplace plans):

- **Closed-enum `managementPlanes` / `overlays` taxonomy:**
  - Brokers / AVD managers: `native-avd`, `avd-landing-zone`, `microsoft-lza`, `nerdio`, `citrix-daas`, `omnissa-horizon`, `parallels-ras`
  - Benchmarking / load testing: `login-enterprise`, `avd-benchmark`
  - Third-party profile / UEM / monitoring overlays (observable via Azure extensions/marketplace only): `liquidware-profileunity`, `liquidware-stratusphere`, `liquidware-commandctrl`, `third-party-overlay`
- **Confidence levels & strict Marketplace validation:** Every detected entry carries `confidence`: `confirmed-resource` (strictly official Azure Marketplace plan ID / Managed Application / ARM resource provider—never generic co-located PaaS heuristics), `confirmed-extension` (VM extension publisher+type), or `heuristic-tag` (strictly documented vendor-global tag key prefixes such as `NMW_` or `Citrix*`, never reading tag values or non-standard keys).
- **Zero-leak rule:** `signatures/vendors.json` matches only against known public publisher/extension/key prefixes; it never copies custom tag values, VM names, or extension settings strings into `C11`.

### 3.4 Schema (`C11`) & privacy floor (`Decision 0035`)

Bump `contracts/current-state-facts.schema.json` to **`avd-current-state-facts/v1.1`** (additive minor schema bump synced with `C15` `fact-register.json`) with privacy-hardened fields:

- `subscriptions[].managementPlanes[]`: `{ vendor, role, confidence }` (closed enums).
- `subscriptions[].hostPools[].joinModel`: `entra-id | adds | hybrid-entra | entra-ds | mixed | unknown`.
- `subscriptions[].vdiClusters[]` (optional, for Tier B non-AVD-brokered VMs): `{ id (HMAC cluster pseudonym), cloudRegionBand, joinModel, clusterHostsBand, vmSizes, managementPlanes }`, enforcing Decision `0035` §2's small-cell privacy floor (`clusterHostsBand` >= `"3-9"` for `source: estate`, refusing `"1-2"`).
- Extend the mandatory $k \ge 3$ / $l \ge 2$ quasi-identifier check (`avd-assess/scripts/check_evidence.py` and `research-design.md` §6) to include `managementPlanes` and `joinModel` (with `cloudRegionBand` coarsened or omitted when cell size drops below floor).

### 3.5 Validator and drift adjustments

1. **`avd_deployment_validator.ps1`:**
   - Gate Entra-only checks (`AADLoginForWindows`, Entra Kerberos app consent/CA exclusion) on `joinModel == entra-id`.
   - When `joinModel` is `adds` or `hybrid-entra`, check `Reader`-only ARM/Resource Graph VNet and NIC custom DNS configuration (`dnsServers` non-empty / non-Azure-default) plus explicit `-Planes` expectations across the 5 planes under `adds`/`foundation-only` (without claiming in-VNet DNS resolution from a `Reader` token).
   - When verified third-party autoscaling or broker extensions exist, report missing native AVD scaling plans as `INFO`.
2. **`avd_current_state_drift.ps1`:**
   - Promote `-ProposeBaseline` / `-BaselinePath` to first-class support for non-`avdlz` and vendor-managed estates so operators baseline any live Azure VDI deployment and track drift.
   - Allow a strictly scoped `vendorActors` rule layer (digest-approved via `-ConfigPath`, binding exact SPN `objectId`, allowed compute/pool ARM actions, and SKU/count bounds—never masking IAM/RBAC/Key Vault/network writes or planted `H1.5` faults).

---

## 4. Red-team resolution & implementation prerequisites

1. **Privacy & QI enforcement (`Resolved`):** Band `clusterHostsBand` (`>= "3-9"` for `source: estate`), coarsen `cloudRegionBand`, and include `managementPlanes` and `joinModel` in `check_evidence.py` $k \ge 3$ / $l \ge 2$ validation before ingesting any estate record.
2. **Tier B attribution boundary (`Resolved`):** Emit subscription `unattributedVmCount` alongside confirmed `vdiClusters` and include `Microsoft.AzureStackHCI/virtualMachineInstances` parity (`Decision 0023`).
3. **Tag-key & scrub boundaries (`Resolved`):** Match only documented vendor-global tag keys and explicitly strip `JsonADDomainExtension` settings, UNC paths (`localSmbProfilePath`), and custom VNet DNS IPs during collection.
4. **Offline test & Half A gate (`Remaining pre-implementation`):** Wait for Decision `0034` Half A core proof runs (`A0`–`A2`) before coding; add paginated ARG mocks, deterministic signature fixtures, and `ReadOnlyGuard.Tests.ps1` checks with every implementation PR.
