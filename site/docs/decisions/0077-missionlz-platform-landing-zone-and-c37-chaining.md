---
title: "0077. Adopt Azure/missionlz as the Platform/Hub Landing Zone layer via C37 chaining"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0077-missionlz-platform-landing-zone-and-c37-chaining.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0077-missionlz-platform-landing-zone-and-c37-chaining.md
---

# 0077. Adopt Azure/missionlz as the Platform/Hub Landing Zone layer via C37 chaining

Adopt upstream `Azure/missionlz` (MIT, `v2.0.0`, pinned SHA `31545b31b8ba08c6acc35e2114f68864917c5e38`) as the greenfield Platform/Hub layer, chained into `Azure/FederalAVD` through C37.

## Context and Problem Statement

`Azure/FederalAVD` deploys AVD spoke workloads but intentionally omits the shared Platform/Hub Landing Zone (Hub VNet, Azure Firewall, DNS Proxy, central Private DNS zones, Operations LAW, and AMPLS).

Teams starting greenfield with AVD as the first workload still need a repeatable, SCCA-aligned Hub before running `Invoke-FederalAvdDeploy.ps1`. Reviving [`avd-landing-zone`](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) or writing a competing platform template would violate our upstream-first rule.

## Considered Options

Evaluate adopting `Azure/missionlz` against Enterprise-Scale ALZ accelerators, building an `avd-ops` hub template, or invoking MissionLZ's built-in AVD add-on.

- **Option 1 — Adopt `Azure/missionlz` (`src/mlz.json` + add-ons) via contracts and C37 chaining (selected):** Pin `Azure/missionlz` at `31545b31b8ba08c6acc35e2114f68864917c5e38` (MIT, post-`v2.0.0` commit `2026-10-30`; tag `v2.0.0` is `09652133`, `2026-10-20`), run a dedicated lifecycle helper (`Invoke-MissionLzDeploy.ps1`), and emit local-only C37 (`avd-caf-binding/v1`) into `Invoke-FederalAvdDeploy.ps1`.
- **Option 2 — Adopt `Azure/alz-bicep-accelerator` or `Azure/alz-terraform-accelerator` as the primary greenfield deployer:** Strong for Commercial enterprise platform teams, but US Government parity is not supported out of the box on Microsoft Learn and HCL stays out of our core lane. Existing Commercial ALZ customers attach via brownfield C37 instead.
- **Option 3 — Invoke `Azure/missionlz`'s `src/add-ons/azure-virtual-desktop`:** Duplicates and diverges from `Azure/FederalAVD`, which [ADR 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) designates as the sole AVD workload deployer.
- **Option 4 — Build a custom `avd-ops` Hub/Platform Bicep landing zone:** High maintenance burden with <20% unique gap over active MIT-licensed Microsoft upstream templates.

### Prior Art Check (2026-12-28)

Checked official Microsoft upstream repos, protocol/template versions, and licenses on `2026-12-28` before drafting this record.

| Candidate | Upstream / Pin | License | Cloud Parity | Verdict |
| --- | --- | --- | --- | --- |
| Mission Landing Zone | `Azure/missionlz` (`31545b31`, `2026-10-30`, post-`v2.0.0` `09652133` `2026-10-20`) | MIT | Commercial, US Gov | Adopt as Platform/Hub LZ layer |
| ALZ Bicep / Terraform Accelerators | `Azure/alz-bicep-accelerator`, `Azure/alz-terraform-accelerator` | MIT | Commercial enterprise | Brownfield C37 attach guidance |
| AVM Sub Vending | `Azure/bicep-registry-modules` (`avm/ptn/lz/sub-vending`) | MIT | Commercial | Reference for ALZ vending |
| Sovereign Landing Zone | `Azure/sovereign-landing-zone` (superseded; `platform/slz` now in `Azure/Azure-Landing-Zones-Library`) | MIT | Azure Public Sovereign Cloud (distinct from US Gov) | Do not adopt as hub deployer; declarative policy/archetype/Private DNS reference only |
| MissionLZ AVD Add-On | `Azure/missionlz` (`src/add-ons/azure-virtual-desktop`) | MIT | Commercial, US Gov | Do not invoke |

Note: Sovereign Landing Zone (`platform/slz`) now lives inside [`Azure/Azure-Landing-Zones-Library`](https://github.com/Azure/Azure-Landing-Zones-Library) for Azure Public Sovereign Cloud (distinct from Azure US Government) as a declarative policy, archetype, and Private DNS reference and upstream contribution target, while standalone `Azure/sovereign-landing-zone` is superseded.

## Decision Outcome

Chosen option: **Option 1** — keep `Azure/missionlz` unmodified behind a 40-char SHA-pinned `Az.*` PowerShell harness with separate Hub lifecycle, strict spend gates, and C37 handoff.

### Key Architecture Boundaries

Maintain strict lifecycle separation between the shared Hub and individual AVD workload stamps while presenting one Trust Zone A front door under `/deploy/`.

- **Templates adopted:** `src/mlz.json` (core Hub, Ops, Shared Services, optional Identity/ADDS, Bastion, jumpboxes), `src/add-ons/nat-gateway/solution.json`, and `src/add-ons/virtual-network-gateway/solution.json`.
- **Canonical C37 union map (16 keys):** `avd-caf-binding/v1` and `deploy-config/v2` share `$defs/privateDnsZoneMap` covering MissionLZ's 15 emitted zones (`agentSvc`, `azureAutomation`, `websites`, `websitesScm`, `avdFeed`, `avdGlobalFeed`, `file`, `queue`, `table`, `blob`, `vault`, `monitor`, `ods`, `oms`, `sql`) plus FederalAVD's `backup` zone.
- **Additive `deploy-config/v2` wiring (`75/80` properties):** Adds `customDnsServers` (mapped to FederalAVD's exact `customDNSServers` casing), `includeAvdBypassRoutes` (requires `defaultRouting == "nva"`), and `existingPrivateDnsZoneResourceIds`, keeping `maxProperties: 80` and `site/deploy/deploy-data.js <= 163,840` bytes.
- **Separate pricing snapshot & zero-dollar contract:** `site/deploy/missionlz-contract.json` contains zero dollar literals; MLZ-only meters (`bastion:*`, `logAnalytics:*`, `sentinel:*`, `vpnGateway:*`, `publicIpPrefix:*`, `flowLogs:*`, `trafficAnalytics:*`) live in `site/deploy/missionlz-retail-prices.snapshot.json` so `retail-prices.snapshot.json`'s `FORBIDDEN_METER_PREFIXES` invariant remains intact.
- **Security & lab defaults:** Override `mlz.bicep` defaults `deployDefender: true` to `false` and `logAnalyticsWorkspaceCappingDailyQuotaGb: -1` to `1` during deploy before ARM REST `2023-09-01` PATCH to `0.05` with fail-closed read-back. Enforce lowercase `identifier` (`^[a-z0-9]{1,5}$`), explicit `firewallSkuTier`, `IL5` gated strictly to `usgov`, strict 5-key `keyVaultSecretRefs` (plaintext secrets banned), and `emitCafBindingReadOnlyPlatform` keyed strictly on subscription writability (never `isLab`).
- **Known upstream quirks mitigated:** `nat-gateway/solution.bicep:43` parses `split(hubVirtualNetworkResourceId, '/')[10]` (harness passes `<hubVnetResourceId>/subnets/AzureFirewallSubnet` and drift watcher asserts it); `customer-managed-keys.bicep` requires `Microsoft.Compute/EncryptionAtHost` and self-deletes temporary VMs asynchronously via `Remove-VirtualMachine.ps1`; Key Vault `enablePurgeProtection: true` is hardcoded (`7` days for `dev|test`, `90` days for `prod`).

### Consequences

Adopting `Azure/missionlz` avoids rebuilding a compliant Hub while introducing explicit standing-cost, teardown, and upstream-drift obligations.

- **Positive:** Greenfield Commercial and US Government teams get a pinned, auditable Hub with AVD Firewall Rule Presets (`terminateTLS: false`), DNS Proxy, and 1-click C37 chaining into `Azure/FederalAVD` (see [ADR 0071](0071-org-repo-lifecycle-and-supersession-enforcement.md) and [ADR 0072](0072-enhance-avd-design-engine-front-door.md)).
- **Negative:** Even a minimal MLZ Core lab carries standing Azure Firewall (`Standard`), 14 Private Endpoints, and 15 Private DNS zone costs; `-Pause`/`-ResumePaused` and deployment-op-verified `-Teardown` with an external-peering refusal gate are mandatory to prevent orphaned meters or broken spokes.
- **Out of scope (v1):** Secret and Top Secret clouds remain out of scope for v1; existing Commercial ALZ hubs continue to attach via brownfield C37.
- **Related decisions:** Builds on [ADR 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md), [ADR 0066](0066-avd-benchmark-sandbox-runner-and-fleet-kit.md), [ADR 0071](0071-org-repo-lifecycle-and-supersession-enforcement.md), and [ADR 0072](0072-enhance-avd-design-engine-front-door.md).

## Links

Relative references linking this decision into the `avd-ops` knowledge graph and upstream sources.

- [Decision records index](index.md)
- [ADR 0053 — Recenter on measurement, benchmarking, and governed automation](0053-recenter-on-measurement-benchmarking-and-governed-automation.md)
- [ADR 0066 — avd-benchmark sandbox runner and fleet kit](0066-avd-benchmark-sandbox-runner-and-fleet-kit.md)
- [ADR 0071 — Org repo lifecycle and supersession enforcement](0071-org-repo-lifecycle-and-supersession-enforcement.md)
- [ADR 0072 — Enhance AVD design engine front door](0072-enhance-avd-design-engine-front-door.md)
- [Azure/missionlz (MIT, post-v2.0.0 commit 31545b31, 2026-10-30)](https://github.com/Azure/missionlz/tree/31545b31b8ba08c6acc35e2114f68864917c5e38)
- [Azure/Azure-Landing-Zones-Library (MIT)](https://github.com/Azure/Azure-Landing-Zones-Library)
