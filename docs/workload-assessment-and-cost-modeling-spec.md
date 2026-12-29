# Unified Workload Assessment, Rightsizing, Full-Stack Cost Modeling, and Target Placement Specification

- **Status:** Accepted (companion to [ADR 0074](knowledge/decisions/0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md), `accepted`)
- **Date:** 2026-12-28
- **Applies to:** `avd-assess`, `avd-ops` (`migration-factory`, `scripts/interrogation`, `scripts/finops`, `scripts/deploy`, `site/deploy`), `avd-current-state`, `avd-swarm` (AVD Workbench & `avd-swarm-mcp`), and `avd-benchmark` (read-only `C25 v2` corpus producer)
- **Prior art:** [workload-assessment-cost-modeling-prior-art.md](knowledge/sources/workload-assessment-cost-modeling-prior-art.md) (`checked: 2026-12-28`)
- **Review status:** Approved (`2026-12-28`; 1 internal 3-lens `pro` red-team pass + 1 cold Grok `grok-4.7` external review resolved).

> Community research project, not for production, provided as is; not affiliated with the author's employer or Microsoft. Neutral third-party product names are referenced for technical comparison only ([ADR 0036](knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md)).

---

## 1. Scope, Non-Goals, and Architectural Invariants

### 1.1 Problem: Four Disconnected Islands

As of December 2026, sizing, cost modeling, and target placement span four incompatible silos across `avd-ops`:

| Island | Current Location | What It Has | Critical Gaps |
| :--- | :--- | :--- | :--- |
| **Migration Factory (`avdmf`)** | `migration-factory/src/avdmf/core/{analyze,design,verify}.py` | App clustering, persona matching, 4-way placement, sharding, `C30` recalibration | Hardcodes 4 VM SKUs, stale flat W365 rates (`$14`–`$95`), omits `p99` memory/OS disk/ANF/autoscale/W365 Flex Shared/Reserve/`avd-hybrid`/Retain Physical PC, emits maintenance-mode `C14` instead of `deploy-config/v2` |
| **T7 Parametric Simulator** | `scripts/finops/t7_crossover_sim.py` + `t7_pricing_snapshot_centralus.json` | Pure-stdlib `PAYG/SP/RI`, `Pooled/Personal/W365`, `v5/v6`, Ephemeral vs. Managed OS disk, Provisioned v1/v2, `T4` `FOR` toggle | Standalone thesis sweep (`centralus` only, 5 SKUs, fixed active-hours grid instead of `hourlyConcurrency[24]`, disconnected from design/Workbench) |
| **Front-Door Interrogation & Deploy** | `scripts/interrogation/{interrogate,compile_deploy_config}.py`, `scripts/deploy/ConvertFrom-AvdIntakeToDeployConfig.ps1`, `constraints.yaml`, `site/deploy/` | `T6 -> C37 -> T2 -> T1` pipeline, `compile_deploy_config.py` emitting `deploy-config/v2`, `written-cost-estimate/v2` 24x7 ceiling gate, 5-model compute comparison, Pricing Calculator CSV, `byo-deployer-handoff/v1` | Separate `constraints.yaml` + `retail-prices.snapshot.json` rate silos; manual 3-SKU dropdown; compute-only 5-model table; zero licensing, autoscale schedule, W365, or multi-cohort placement |
| **Standards & Collection** | `avd-assess` (`C11`, `C25 v2`, `C27`, `C28`, `T7`), `avd-current-state` | `k >= 10` `measured-usage/v1` schema, Advisor cost facts, `hostPlacement`, `11` `C25 v2` pilot records | `C11` omits per-pool `vmSize`/`maxSessionLimit`/`osDiskSku`; `workload-tiers.json` has `tierThresholds: null`; no `Export-AvdInsightsUsage.ps1` in `avd-ops`; no live brownfield rightsizing engine |

### 1.2 Goal

Consolidate all four islands behind **one shared deterministic Sizing, Cost, and Placement Engine** backed by **one canonical externally SHA-256-pinned pricing catalog (`avd-pricing-catalog/v1`)** and **one versioned output contract (`avd-workload-plan/v1`)** that feeds `Interrogate`, `Deploy`, `Migration Factory`, and `AVD Workbench / avd-swarm-mcp`.

### 1.3 Non-Goals

- **No opaque weighted multi-objective score:** Preserves [ADR 0061](knowledge/decisions/0061-scoped-design-analysis-methodology-and-constraint-engine.md)'s ban on laundering arbitrary weights across cost, security, UX, and simplicity into a single composite score.
- **No LLM in the sizing, pricing, or placement solver path:** Preserves [ADR 0062](knowledge/decisions/0062-deterministic-design-interrogation-engine.md)'s zero-LLM deterministic core. Any LLM usage remains strictly an untrusted, scrubbed, human-confirmed front-end translator or read-only narrator.
- **No new Bicep/HCL deployers for non-Azure targets:** Preserves [ADR 0053](knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) and [ADR 0069](knowledge/decisions/0069-avd-azure-local-and-hybrid-family-support.md) strictly BYO-deployer posture (`Azure/FederalAVD` for Azure IaaS; `byo-deployer-handoff/v1` for `azure-local`/`avd-hybrid`; `win365-handoff/v1` inert Graph/Intune starter for Windows 365).
- **No mutation inside UI or MCP:** Preserves [ADR 0055](knowledge/decisions/0055-avd-workbench-single-pane-of-glass.md) strictly zero-write UI (`tokenStore: { enabled: false }`; `avd_workload_model` is strictly L0 read-only, while L2 proposal-only `avd_evidence_query_metered` remains separate per ADR 0055 §4; all L2/L3 mutations stay out-of-band).
- **No new targets for retiring platforms:** **Microsoft Dev Box** (retiring `2028-09-18T17:00:00Z`) and **AVD Classic** (retired `2026-09-30`) are excluded as placement targets. AVD Classic remains valid solely as a `C28` migration source.
- **No unrequested third-party SaaS broker targets in Wave 1–3:** Citrix DaaS, Omnissa Horizon, AWS WorkSpaces/AppStream, and GCP VDI remain `C28` migration *sources* — not destination targets — unless a separate ADR expands scope.

### 1.4 Hard Invariants (Must Never Regress)

1. **`written-cost-estimate/v2` safety ceiling stays intact.** Autoscale duty-cycle TCO models (`730` hrs/mo basis) never replace or weaken `site/deploy/`'s `estimateCost()` controls (`horizonDays` `1..365`, `isLab` `horizonHours` `1..24`, `744`-hour ceiling gate, Step 3–5 blocking on unknown mandatory lines until `unknownCeilings` are provided, `caf-audit-retention-gate`, and `go batch` matching per [ADR 0064](knowledge/decisions/0064-federalavd-paste-back-deploy-stepper.md) and [ADR 0072](knowledge/decisions/0072-enhance-avd-design-engine-front-door.md)).
2. **`C25 v2` (`avd-benchmark-result/v2`) freeze stays intact.** Non-Azure enum expansions stay in `euc-benchmark-run/v2` until coordinated `C25 v3` ([ADR 0059](knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md), [ADR 0069](knowledge/decisions/0069-avd-azure-local-and-hybrid-family-support.md)).
3. **Privacy floor `k >= 10` and complementary suppression enforced across all exported plans.** Cohorts with `< 10` users are suppressed with boolean `hasSuppressedSmallCohorts` (never integer counts). Per [ADR 0065](knowledge/decisions/0065-cross-repo-interrogation-integration.md), apply complementary suppression whenever removing a small cohort would leave a single remaining cell derivable by subtraction. `estateSummary` totals, `forStanding` denominators, and `planFingerprint` are computed strictly over visible surviving cohorts (forbidding complementary re-export that leaks suppressed spend or personal `hosts == user_count` counts). `cohortId` uses a `>= 128`-bit per-export random salt (or is omitted). No hostnames, UPNs, tenant/subscription IDs, tag keys/values, or IPs enter exported bundles.
4. **Local-only pricing overrides never leak or permit algebraic rate recovery.** Custom EA/AOS-G/CSP discounts and private hardware quotes (`avd-pricing-overrides/v1`) carry `"exportable": false` and must reside outside `.git` and OneDrive trees (matching `compile_deploy_config.py`). Any `avd-workload-plan/v1` computed with `customOverridesApplied: true` is marked `"exportable": false` (local-only): every override-derived exact dollar, ratio, and prose field (`EXACT_DOLLAR_KEYS`: `currentMonthlyTco`, `rightsizedMonthlyTco`, `monthlySavingsUsd`, `costBreakdown`, `costModels`, `estateSummary`, `breakEvenUsdPerUserMonth`, `pricedCompleteTotalUsd`, `partialSubtotalUsd`, `forStandingLandingZoneMonthlyUsd`, `dualRunPeakMonthUsd`, `recurringMonthlyTco`, `monthlyUsd`, `annualUsd`, `costPerGoodUserHour`, `costPerModeledUserHour`, `deltaMonthlyUsd`, `breakEvenPerUnitUsd`, `monthlyCostUsd`, `floorDeltaUsd`, `effectiveHourlyUsd`, `commitmentHourlyUsd`, `partialMinActiveCommitmentMonthlyUsd`, `breakEvenUtilizationPct`, `forStandingAllocatedInfo`, plus `quoteRequiredAlternatives`, `runnerUpSimplicityCallouts`, and inline currency/whitespace prose variants such as `$\d`, `$ 42`, `USD 42`, `42 USD`, and fullwidth `＄`) must be stripped via `strip_override_dollars()` or recomputed strictly on retail list before leaving local storage. Whenever fields are stripped, `planFingerprint` is recomputed over the stripped projection (or omitted) so discount percentages cannot be brute-forced against the hash. Egress enforcement spans `redact_guard.py` (rejecting `exportable: false`, `customOverridesApplied: true`, `exportMode: "local-attach"`, and `avd-pricing-overrides/v1` across JSON and non-JSON text, aligning `BANNED_TERMS_RE` with ADR 0036), `migration-factory/avdmf`, `t7_crossover_sim.py`, `compile_deploy_config.py`, `scripts/sizing_cost_engine/`, `site/deploy/`, `avd-current-state/site/interrogate/`, and `avd-swarm-mcp`. *(Note: `avd-ops/brain/estate_rag` remains restricted to ADR 0065 §2's `C21`-only allowlist unless amended.)*
5. **Fail closed on missing prices, stale/future snapshots, and unknown sovereign availability.** Omitted meters, US Gov Windows 365 list prices, US Gov Savings Plans, Azure Local/Hybrid core fees, and unavailable per-SKU RI/SP terms return `"unknown"` / `"unavailable"` / `"quote-required"` — never `$0.00`. Snapshot age uses injectable UTC clock: `age_days < 0` (clock skew) fails closed immediately; `age_days > snapshotWarnDays` fails closed to `"unknown"` for pricing guards / spend gates while allowing offline exploratory TCO display strictly with a visible `stale_price_snapshot` warning banner. Live pricing retains ADR 0064's `60`-minute TTL.
6. **Zero-network Zone A compatibility and bounded Zone B bundles.** Static browser portals (`site/deploy/`, `avd-current-state/site/interrogate/`, offline `.zip` bundles) keep `connect-src 'none'` using two explicit classic-script transports (zero `fetch()` of `.json` files): (a) on HTTP(S) origins, embed build-time SRI (`sha384-...`) directly in HTML `<script>` tags (or inert `<script type="application/json">` payload tags verified before `JSON.parse()`), and verify raw-LF-byte SHA-256 via WebCrypto **before `JSON.parse()`**; (b) on `file://` offline `.zip` bundles, verify those same payload strings via a pure-JS SHA-256 fallback without requiring secure-context WebCrypto ([ADR 0055](knowledge/decisions/0055-avd-workbench-single-pane-of-glass.md)), noting explicitly that co-located `.zip` pins protect against accidental corruption unless the `.zip` archive itself is verified out-of-band. Zone B evaluates catalogs server-side (zero Zone B browser pricing-slice bloat) to stay within `avd-swarm`'s CI byte budgets (`<= 60 KiB` gz initial JS / `<= 80 KiB` gz per-route JS / `<= 400 KiB` gz total; see §6.3.1 F for the relationship to ADR 0055/0075's `80 KB` / `350 KB` baseline).

---

## 2. Five-Repo Ownership Split & Contract Architecture

Ownership follows change cadence so frequent Azure retail price refreshes never force contract-release churn in `avd-assess`:

| Repo | Authoritative Ownership | Update Cadence |
| :--- | :--- | :--- |
| **`avd-assess`** | JSON Schemas (`avd-pricing-catalog/v1`, `avd-pricing-overrides/v1`, `avd-workload-plan/v1`, `win365-handoff/v1`), additive `C11` host-pool fields, cloud-parity `constraints.yaml` rules, expanded SKU capability catalog (`vm-skus.json`), and `C25` empirical calibration corpus (`benchmarks/corpus.json`) | Contract / standard version cadence |
| **`avd-ops`** | Dated multi-region retail snapshot (`data/pricing/retail-catalog.snapshot.json`) + external hash pin (`data/pricing/retail-catalog.lock.json`), pure-stdlib refresh script (`scripts/finops/refresh_pricing_catalog.py`), unified pure-stdlib core engine (`scripts/sizing_cost_engine/`), migrations of `migration-factory/avdmf`, `t7_crossover_sim.py`, `compile_deploy_config.py`, and `ConvertFrom-AvdIntakeToDeployConfig.ps1`, plus Zone A browser engine (`site/deploy/`, parity fixtures for `avd-current-state/site/interrogate/`) | Price refresh (`<= 30d`) / engine feature cadence |
| **`avd-current-state`** | `Export-AvdInsightsUsage.ps1` (`C27`), additive redacted `C11` host-pool sizing fields (`vmSize`, `osDiskSku`, `maxSessionLimit`, `currentHostCount`), optional Reader-only regional SKU/AZ/quota snapshot (`capacity-toolkit` pattern), and `avd-current-state/site/interrogate/` JS conformance sync | Collector / portal release cadence |
| **`avd-swarm`** | Wave 3 Zone B AVD Workbench read-only Layer 0 Artifact (`workload-placement/v1`), deterministic 0-token slash commands (`/rightsize`, `/cost`, `/place`), and read-only `avd-swarm-mcp` tool (`avd_workload_model`) | Workbench / MCP phase cadence |
| **`avd-benchmark`** | Empirical `C25 v2` (`sandbox`/`lab`) knee curves feeding `avd-assess/benchmarks/corpus.json` (`maxPassingSessionsPerVcpu`, burst cliffs); no change to `C25 v2` schema | Lab benchmark cadence |

### 2.1 `avd-pricing-catalog/v1` (Single Canonical Price Table)

Replaces all four drifting rate silos (`site/deploy/retail-prices.snapshot.json`, `scripts/finops/t7_pricing_snapshot_centralus.json`, `scripts/interrogation/constraints.yaml` `retailRateSnapshot`, and `migration-factory` `scale-and-sharding.yaml` / `analyze.py` hardcoded constants).

**External pre-parse integrity pin (non-circular):** The SHA-256 hash of `data/pricing/retail-catalog.snapshot.json` raw LF-UTF-8 bytes is **never** embedded inside the JSON bytes it hashes. It is stored externally in `data/pricing/retail-catalog.lock.json` (and build constants for offline HTML/JS bundles, matching ADR 0065 §1 and `check_pinned_dependencies`). Every consumer (Python stdlib, Node, PowerShell, Browser Zone A WebCrypto, and `avd-swarm-mcp`) verifies raw-byte SHA-256 **before `JSON.parse()`**. Optional post-parse RFC 8785 JCS content digests reject `NaN`/`Infinity` and `|n| > 2^53 - 1`.

**Nullable/fail-closed meter schema:** Every optional or sovereign-gated meter uses a strict JSON Schema `oneOf` discriminating between a finite non-negative number and `{ "status": "unavailable" | "quote-required" | "unknown" }` (`additionalProperties: false`), preventing omitted rates from deserializing as `0`.

**Meter unit & semantics tagging:** Every meter carries `billingUnit: "perHour" | "perMonth" | "perTermUpfront"` and `priceSemantics: "hourly" | "upfront-total" | "monthly"`. Files Provisioned v2 hourly meters (`gibHourUsd`, `iopsHourUsd`, `throughputMibpsHourUsd`) convert to annualized monthly TCO strictly via `hoursPerMonthAnnualized` (`730`), never `744`.

**Canonical cloud-environment mapping table:**

| `cloudEnvironment` | `pricingCloudKey` | `constraints.cloud` | `win365CloudTopology` |
| :--- | :--- | :--- | :--- |
| `commercial` | `commercial` | `commercial` | `commercial-global` |
| `gcc` | `commercial` (FedRAMP) or `usgov` (Gov) | `commercial` or `usgov` | `gcc-fedramp` or `gcc-gov` |
| `gcch` | `usgov` | `usgov` | `gcch-native` |
| `dod` | `usgov` | `usgov` | `verify-with-microsoft` |
| `ussec` | `usgov` (air-gapped notice) | `usgov` | `verify-with-microsoft` |
| `usnat` | `usgov` (air-gapped notice) | `usgov` | `verify-with-microsoft` |

Required top-level fields (`additionalProperties: false`):

- `schema`: `"avd-pricing-catalog/v1"`
- `catalogVersion`: SemVer string
- `pricedAtUtc`: ISO-8601 UTC timestamp (`YYYY-MM-DDTHH:MM:SSZ`)
- `snapshotWarnDays`: integer (default `30`; `age_days < 0` rejects clock skew; `age_days > 30` fails pricing guards closed to `"unknown"` and warns `stale_price_snapshot` on offline exploratory display)
- `livePriceTtlMinutes`: `60` (preserving ADR 0064 live-pricing cache TTL)
- `currencyCode`: `"USD"`
- `hoursPerMonthAnnualized`: `730` (used strictly for annualized TCO and commitment comparison; reservation dividers `8760` and `26280` intentionally ignore leap days so February comparisons stay stable)
- `hoursPerMonthCeiling`: `744` (used strictly by `written-cost-estimate/v2` lab ceiling gate)
- `priceSources`: object pinning `retailPricesApiVersion: "2023-01-01-preview"`, `endpoint: "https://prices.azure.com/api/retail/prices"`, OData filter digest, query timestamp, and maintainer-reviewed Windows 365 structured fixture date (**zero runtime web scraping** in CI or browser portals)
- `regions`: map keyed by `<pricingCloudKey>:<region>` (e.g., `commercial:eastus2`, `commercial:centralus`, `commercial:eastus`, `usgov:usgovvirginia`, `usgov:usgovarizona`, `usgov:usgovtexas`, plus `commercial:Global` / `usgov:Global`):
  - `vms`: map keyed by Azure VM SKU (`D`, `E`, `F`, `NV` families, `v5`/`v6`, Intel/AMD, Ephemeral-eligible `Dadsv5`/`Dadsv6`/`Ddsv5`/`Ddsv6`, and GPU SKUs `NVadsA10_v5`/`NV16as_v4` etc.) containing:
    - `vcpu`, `memoryGiB`, `tempDiskGiB`, `cacheDiskGiB`, `quotaFamily` (for estate-wide vCPU aggregation), `ephemeralOsEligible` (bool; **always `false` in US Gov**, verified on Microsoft Learn `ephemeral-os-disks`), `gpuCount`, `gpuVramGiB`, `gridIncludedMaxUsers` (`25` per VM for supported NVIDIA GRID SKUs per Microsoft Learn, else `0`)
    - `ahbHourly` (non-Windows/base Linux rate), `windowsPaygHourly`
    - `sp1yHourly` / `sp3yHourly` (`oneOf` number or `{ "status": "unavailable" }`; always `"unavailable"` in US Gov)
    - `ri1yTotal` / `ri3yTotal` (`oneOf` number or `{ "status": "unavailable" }`, per-SKU gaps allowed, e.g., `Standard_D8ads_v6`, `Standard_B2s`) with `priceSemantics: "upfront-total"` and derived `ri1yHourly = ri1yTotal / 8760`, `ri3yHourly = ri3yTotal / 26280`
  - `osDisksMonthly`: `P6_LRS`, `P10_LRS`, `P15_LRS`, `E10_LRS`, `E15_LRS`, `P10_ZRS`, `S10_LRS` (`oneOf` number or `{ "status": "unavailable" }`), including `deprecatedOn: "2028-09-08"` and `autoConvertTo: "StandardSSD_LRS"` metadata on `Standard_LRS`
  - `profileStorage`:
    - `filesPremiumV1Lrs` / `Zrs`: `gibMonthUsd`, `minGiB: 100`, `maxPoolGiB: 102400`, `maxShareIops: 100000`
    - `filesProvisionedV2SsdLrs` / `Zrs` & `HddLrs` / `Zrs`: `gibHourUsd`, `iopsHourUsd`, `throughputMibpsHourUsd`, `minGiB: 32`, `freeIopsBase`, `freeIopsPerGiB`, `freeThroughputBaseMibps`, `freeThroughputPerGiBMibps`. Per Microsoft Learn (`file-estimate-cost`, `understanding-billing`, live-verified `2026-12-28`): **SSD** includes a flat free baseline of **`3,000 IOPS` and `100 MiB/s`** per share (`freeIopsPerGiB: 0`, `freeThroughputPerGiBMibps: 0`; limits `3,000–102,400` data IOPS, `100–10,340 MiB/s`, metadata `35,000` with SMB metadata caching or NFS / `12,000` without caching; recommendation `3,000 + ceil(1 * GiB)` IOPS and `100 + ceil(0.1 * GiB)` MiB/s); **HDD** includes **zero free baseline (`0 IOPS` / `0 MiB/s`)** (`minGiB: 32`, min `500 IOPS` / `60 MiB/s`, max `50,000` data IOPS, `12,000` metadata IOPS, `5,120 MiB/s`; recommendation `1,000 + ceil(0.2 * GiB)` IOPS and `60 + ceil(0.02 * GiB)` MiB/s; `20,000` IOPS is legacy `StorageV2` HDD PAYG). Both SSD and HDD enforce a **`5×` recommended-value provisioning guardrail** independently on IOPS and throughput (e.g., `32 GiB` SSD -> recommended `3,032 IOPS` -> max `15,160 IOPS`; `32 GiB` HDD -> max `5,035 IOPS`). *(Catalog-refresh follow-up: aligning existing snapshot entries from `freeIopsPerGiB: 1` / `freeThroughputPerGiBMibps: 0.04` to flat `0` plus `5×` guardrail enforcement in `sizing.py` is queued for the next pricing-catalog refresh PR so this spec/hardening PR avoids snapshot SHA/slice churn.)*
    - `anf`: capacity pools `standard`, `premium`, `ultra`, and `flexible` — each directly holding an hourly GiB-hour `meterOneOf` (`billingUnit: "perHour"`, `priceSemantics: "hourly"`, multiplied by `hoursPerMonthAnnualized` = `730` to compute monthly USD; **never** `gibMonthUsd`), plus `learnMinPoolTiB: 1` and `federalAvdTemplateFloorTiB: 4` (`oneOf` number or `{ "status": "unavailable" }`). Standard provides `16 MiB/s/TiB` and Premium provides `64 MiB/s/TiB`. Separately, `anf.flexibleThroughput` is an hourly **MiB/s-hour** meter whose quantity basis is provisioned MiB/s above free pool throughput (`anfFlexibleThroughputMiBps`, never multiplied by GiB).
  - `networkAndStanding`: `natGatewayHourly`, `natGatewayPerGb`, `publicIpStaticHourly`, `privateEndpointHourly`, `privateEndpointDataProcessedPerGb`, `privateDnsZoneMonthly`, `privateDnsQueriesPerMillion`, `firewallBasicHourly`, `firewallStandardHourly`, `firewallPremiumHourly`, `bastionBasicHourly`, `bastionStandardHourly`, `natGatewayFlowlogsV1`, `networkInterAzEgressPerGb`, `nvaDataProcessedPerGb`, `vpnGatewayVpnGw1Hourly`, `erGatewayStandardHourly`, `helperVmStandardHourly`, `dcrDropProcessingPerGb`, `logAnalyticsIngestionPerGb`, `logAnalyticsExtendedRetentionPerGb`, `logAnalyticsBasicAuxQueryPerGb`, `monitorAlertRuleMonthly`, `sentinelIngestionPerGb`, `defenderForServersHourly`, `backupVaultInstanceMonthly`, `filesSoftDeletedUsagePerGb`, `filesOverflowSnapshotPerGb`, `recoveryServicesVaultBaseMonthly`, `ddosNetworkProtectionMonthly`, `managedHsmStandardB1Hourly` (active `deploy-contract.json` / `T4-calibration-sweep.md` meters; any unpriced meter explicitly `{ "status": "unavailable" }`, never `0`).
  - `windows365Monthly`:
    - Commercial (ingested via maintainer-reviewed fixture): `enterprise`, `flexDedicated` (`maxUsersPerLicense: 3`), `flexShared` (`maxUsersPerLicense: 1`, Global Cloud only), `reserve` (burst/contingency per-seat fee + burst-day quota/overage metadata), keyed by SKU (`2vcpu_8gb_128gb`, `4vcpu_16gb_128gb`, `8vcpu_32gb_256gb`, `16vcpu_64gb_512gb`, `32vcpu_128gb_1tb`, and GPU tiers), plus ANC customer-VNet note and MHN RAM-tiered outbound egress overage rates
    - US Gov (`gcc`, `gcch`, `dod`): `{ "status": "quote-required" }`
  - `externalUserAccessMonthly`: Commercial client-OS only (`appsOnly: 5.50`, `desktopsAndApps: 10.00`, non-prorated; marked `{ "status": "unavailable" }` for Windows Server and US Gov)
  - `hybridAndLocal`: `{ "azureLocalPhysicalCoreMonthly": { "status": "quote-required" }, "azureLocalActiveVcpuMonthly": { "status": "quote-required" }, "avdHybridUserFeeMonthly": { "status": "quote-required" }, "arcWsPaygHourly": { "status": "quote-required" }, "ws2016EsuMonthly": { "status": "quote-required" }, "notes": "31-day post-delete ARM residual on v12.2504.1001.20+, Arc WS 7d trial + 24-48h lag, WS 2016 ESU Jan 2027 retroactive + 5d lag, avd-hybrid dual OS+service entitlement" }`
  - `forPresetQuantities`: canonical `T4` presets (`none`, `nz_clean`, `ent_std_q4_e5`) specifying exact meter quantities derived from `T4-calibration-sweep.md` (including Sentinel `$5.22/GB`, Defender hourly basis, workspace-level `5 GB/mo` LA free grant `max(0, hosts - 5)` applied once per new workspace / `0` on reused workspaces, and NAT GW/PIP/data-processing alignment). Fails closed if any preset component meter is unavailable (including absent US Gov `bastion`/`logAnalytics`).

**Dual-snapshot build invariant (`FORBIDDEN_METER_PREFIXES`):** While `avd-pricing-catalog/v1` holds all active `deploy-contract.json` / T4 meters for full-stack TCO modeling, the build generator emitting the compatibility file `site/deploy/retail-prices.snapshot.json` **must strip** `FORBIDDEN_METER_PREFIXES` (`managedHsm:`, `anf:`, `ddos:`, `bastion:`, `logAnalytics:`) so Step 2's fail-closed unknown-ceiling gate and `scripts/deploy/refresh_retail_prices.py --check` remain intact.

**Retail Prices API refresh hardening (`scripts/finops/refresh_pricing_catalog.py`):** Carries forward all `scripts/deploy/refresh_retail_prices.py` + `deploy-contract.json` safeguards verbatim: `https://prices.azure.com` host allowlist, `api-version=2023-01-01-preview`, `NextPageLink` host re-validation, redirect refusal, OData literal escaping, `maxLivePricePages: 5`, `maxLivePriceRequests: 60`, `livePriceBudgetSeconds: 60`, `2 MiB` response cap, `20s` timeout, 429 backoff, finite non-negative validation, `$0` free-tier filtering (e.g., LA `$2.76`), `minFloorUsd`, and DevTest/Spot/Low Priority/Windows-on-AHUB exclusion. Explicitly ports `convert_reservation_to_hourly` (treating Reservation `retailPrice` as full 1Y/3Y upfront total even when `unitOfMeasure == "1 Hour"`) separately from already-hourly `savingsPlan[].retailPrice`.

### 2.2 `avd-pricing-overrides/v1` (Local-Only Overlay, Never Exported)

Allows enterprises and US Gov teams to supply EA/AOS-G/CSP unit rates, Windows 365 Gov quotes, Azure Local L1/L2 per-core/active-vCPU fees, AVD Hybrid fees, M365 license delta costs, and Physical PC CapEx/refresh costs without mutating the pinned catalog:

- **Hard disk confinement:** Must reside outside `.git` working trees and OneDrive sync directories (matching `compile_deploy_config.py`).
- **Hard egress rule:** Carries `"exportable": false`. `redact_guard.py` (enforcing `exportable: false`, `customOverridesApplied: true`, `exportMode: "local-attach"`, and aligning `BANNED_TERMS_RE` with ADR 0036), `migration-factory/avdmf`, `t7_crossover_sim.py`, `compile_deploy_config.py`, `scripts/sizing_cost_engine/`, `site/deploy/`, `avd-current-state/site/interrogate/`, and `avd-swarm-mcp` refuse to serialize `avd-pricing-overrides/v1` contents or unbanded override-derived dollar breakdowns into public bundles, draft PRs, MCP responses, or `avd-ops/brain/estate_rag`. `public-redacted` and MCP outputs **reject** `exportable: false`, `customOverridesApplied: true`, `exportMode: "local-attach"`, and `pricingBasis: "local-override"`. Any shareable output must either be recomputed strictly on retail list (`pricingBasis: "retail-list"`, `customOverridesApplied: false`, `exportable: true`) or remain a local-only stripped summary with zero override-derived dollars and recomputed/omitted `planFingerprint`.

### 2.3 `avd-workload-plan/v1` (Unified Output Contract)

Single contract consumed by `Interrogate`, `Deploy`, `Migration Factory`, `avd-current-state` reports, and `avd-swarm` Workbench:

- `schema`: `"avd-workload-plan/v1"`
- `exportMode`: `"local-attach" | "public-redacted"` (public/issue/PR/MCP flows reject `"local-attach"`)
- `exportable`: boolean (`false` whenever `customOverridesApplied == true` or raw local-only fields exist)
- `planFingerprint`: `^sha256:[0-9a-f]{64}$` (RFC 8785 JCS over `round_half_away_from_zero` 2dp USD / 4dp unit-hour decimals and Unicode NFC-normalized visible surviving projection, rejecting lone surrogates and post-NFC key collisions; excludes suppressed `< 10` cohorts; `cohortId` uses an injected fixed salt strictly in golden parity tests).
- **Suppressed-cohort billing vs. privacy policy:** Internal `local-attach` runs compute Layer C `forStandingLandingZoneMonthlyUsd` across all estate hosts (including suppressed `< 10` cohorts). `public-redacted` exports lock strictly to **visible surviving hosts only (`survivingCohortsOnly: true`)** so suppressed `< 10` host counts cannot be recovered from standing totals. Complementary-suppression tie-breaking selects the smallest surviving `userCount` first, then lexicographic `cohortId`. Whenever `hasSuppressedSmallCohorts: true` in `public-redacted` exports, `candidates[].sizing.hosts`, `currentVsRightsized.currentHostCount`/`rightsizedHostCount`, `win365-handoff/v1` `licenseCount` (`licenseCountBand`, e.g., `"10-24"`, `"25-49"`, `"50+"`), and linear 1:1 dollar figures derivable by dividing by public retail SKU prices must be binned or suppressed rather than emitting exact headcounts.
- `pricingCatalogSha256`: external pinned raw-LF-byte SHA-256 of the exact `avd-pricing-catalog/v1` snapshot used
- `pricedAtUtc`: timestamp from catalog + `stalePriceSnapshot` (bool)
- `pricingBasis`: `"retail-list" | "local-override" | "mixed-with-quote-required"`
- `customOverridesApplied`: boolean
- `hasSuppressedSmallCohorts`: boolean (true if any cohort `< 10` users or complementary cell was suppressed; **no integer count**)
- `cloudEnvironment`: `"commercial" | "gcc" | "gcch" | "dod" | "ussec" | "usnat"`
- `region`: target Azure region (plus `sovereignNotice` when `ussec`/`usnat`)
- `designPhilosophy`: reference to `avd-design-philosophy/v1` (`licenseTier`, `infraPosture`, `forStandingPreset`, `ahubEligibleAttested`)
- `inputConfidence`: `"prior" | "observed" | "observed-external" | "mixed"`
- `tcoDisclosure`: explicit object declaring `{ includedForPreset, includedLicensingLayer, includedDualRunLayer, includedPhysicalPcBaseline, excludedMeters[], unknownMeters[], ceilingGateSeparate: true, survivingCohortsOnly: true, forStandingScope: "landing-zone-estate" }`
- `cohorts[]`: for each visible cohort (`userCount >= 10`, surviving complementary suppression; personal `hosts` binned or suppressed consistently so exact suppressed counts cannot be recovered):
  - `cohortId`: pseudonymous ID derived with a `>= 128`-bit per-export random salt (`4..12` alnum or `8`-hex per [ADR 0065](knowledge/decisions/0065-cross-repo-interrogation-integration.md)), or omitted
  - `personaId`: matched from all 7 `use-cases.yaml` personas + overlays
  - `inputConfidence`: `"prior" | "observed" | "observed-external"`
  - `regionalCapacityStatus`: `"available" | "constrained" | "quota-exceeded" | "unknown"` (aggregated estate-wide per `(subscription, region, quotaFamily)`)
  - `currentVsRightsized` (brownfield only): `{ currentTarget, currentVmSku, currentHostCount, currentMonthlyTco, rightsizedTarget, rightsizedVmSku, rightsizedHostCount, rightsizedMonthlyTco, monthlySavingsUsd, uxGateBlocked: bool, uxBlockReasons[] }` (exact dollars omitted when `exportable == false`)
  - `eliminatedTargets[]`: `{ target, stage: "feasibility" | "sovereignty" | "entitlement" | "capacity", ruleId, citationId, reason }`
  - `candidates[]`: right-sized feasible options with full `sizing` (CPU/RAM/IOPS/GPU/hosts/storage/density basis `prior|c25-pilot|c25-replicated`), `autoscaleSchedule`, `costModels` (`payg`, `sp1y`, `sp3y`, `ri1y`, `ri3y`, plus optional `partialMinActiveCommitment` with `breakEvenUtilizationPct` and `riTrapDetected` bool), `costBreakdown` (`compute`, `computeMeterName`, `osDisk`, `profileStorage`, `profileStorageFloor`, `backup`, `licensingDelta`, `externalUserAccess`, `dualRunOneTime`, `physicalPcBaseline`, plus optional labeled informational-only `forStandingAllocatedInfo` excluded from primary sort), `costPerGoodUserHour` (strictly UX-validated Tier 2/3; Tier 1 emits `costPerModeledUserHour`), `opsOverheadTier` (`"saas-managed" | "azure-iaas-managed" | "customer-hci-hybrid" | "local-pc"`), `uxFit`, `isolationFit`, `isParetoOptimal` (bool), `status: "priced" | "partial-quote-required"`
  - `recommendation`: `{ primaryCandidateId (string | null), primaryStatus, rationale, runnerUpCandidateIds[], runnerUpSimplicityCallouts[] }` (zero composite numeric score)
  - `handoff`: typed union pointer (**zero GUIDs in exported plans**):
    - `deploy-config-seed` (redacted sizing seed completed locally with tenant/sub GUIDs into `deploy-config/v2` -> `Azure/FederalAVD`)
    - `byo-deployer-handoff/v1` (`azure-local` or `avd-hybrid` per ADR 0069, incl. teardown deps: `DoNotDelete` locks, Arc bridge, Custom Location, 2 storage accounts, KV purge)
    - `win365-handoff/v1` (Windows 365 Enterprise / Flex Dedicated / Flex Shared / Reserve)
    - `retain-local` (Retain Physical PC / Browser SaaS disposition record)
- `estateSummary`: computed strictly over visible surviving cohorts (`pricedCompleteTotalUsd` nullable when mandatory meters are unknown/quote-required, `partialSubtotalUsd`, `unpricedCohortCount`, `forStandingLandingZoneMonthlyUsd` held at landing-zone/estate scope per `design-analysis-methodology-spec.md` §2.2, `hasQuoteRequiredTargets`, `hasUnknownMeters`, `dualRunPeakMonthUsd`, and `writtenCostEstimateCeiling744Ref` recomputed from the verified catalog for Azure IaaS deployments).

### 2.4 `win365-handoff/v1` (Inert SaaS Starter)

Emits zero secrets, zero Graph tokens, zero GUIDs, and zero executable mutations:

- `schema`: `"win365-handoff/v1"`
- `cloudTopology`: `"commercial-global" | "gcc-fedramp" | "gcc-gov" | "gcch-native" | "verify-with-microsoft"`
- `sku`, `edition` (`"enterprise" | "flex-dedicated" | "flex-shared" | "reserve"`), `licenseCount`, `concurrencyMode`
  - **License quantity formulas:** `enterprise` & `flex-shared` = `user_count` (1:1); `flex-dedicated` = `max(ceil(user_count / 3), peak_concurrent_users)`; `reserve` = `ceil(physical_pc_fleet * expected_concurrent_failure_pct)` (plus burst-day quota/overage metadata).
- `networkMode`: `"mhn" | "anc"` (noting MHN RAM-tiered outbound allowances, zero gateway Private Link, and customer-VNet infra meters when `anc` is selected for T4 `FOR` parity)
- `prerequisites[]`: base licenses (Windows 10/11 Enterprise + Intune + Entra ID P1), cross-tenant `GCCSetupTool.exe` guidance strictly for `gcc-gov` + ANC/custom images (linking allowlisted `https://learn.microsoft.com/` documentation only — no direct `.exe` download URLs — with required `Get-AuthenticodeSignature` check `Status -eq 'Valid'` and exact `Microsoft Corporation` signer pinning), procurement channel (`EA/CSP/Web` vs. `EA(LSP)/AOS-G only` for GCC High)
- `policyStarter`: inert JSON matching Microsoft Graph `virtualEndpoint/provisioningPolicies` shape under strict `additionalProperties: false` schema (zero credentials, scripts, or GUIDs) for manual review or pinned-SHA/tag `microsoft/Windows365-PSScripts` workflows.

### 2.5 Additive `C11` & `capacity-toolkit` Extensions (`avd-current-state`)

Add non-identifying per-pool sizing facts to `current-state-facts.schema.json` (`C11`) so brownfield rightsizing works from native estate snapshots without exposing resource names:

- `hostPools/*/sizing`: `{ vmSize, osDiskSku, osDiskGiB, maxSessionLimit, currentHostCount, deallocatedHostCount, sessionHostConfigEnabled }`
- `hostPools/*/regionalCapacityStatus`: `"available" | "constrained" | "quota-exceeded" | "unknown"` (optional least-privilege check adopting `microsoft/capacity-toolkit` patterns: `Microsoft.Compute/skus/read`, `Microsoft.Compute/locations/usages/read`, and workspace-scoped Log Analytics Reader; disclose explicitly if subscription `Reader` is used; fail closed to `"unknown"` on denied/partial reads).
- `Export-AvdInsightsUsage.ps1` emits `C27` (`avd-measured-usage/v1`): parameterized KQL over **Analytics tables only** (never Basic/Auxiliary LA queries, which ADR 0055 §2 classifies as L2 metered with `0 GB` default allowance), bounded timespan/row caps, stripping `SessionHostName`, UPNs, client IPs, and ARM resource IDs, adding optional `memoryPerUserGiB.p99`, and requiring `n` (minimum sample count), `quantileMethod`, `telemetryIntegrity` (`dailyCapTruncated`, `ingestionFlushComplete`, `allLogsUsed` for `kql-tdigest` exports), and aggregation window alignment metadata per [ADR 0059](knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md). `measurementGate.passed` is defined deterministically as `windowDays >= 14`, coverage `>= 80%`, `n >= 100` for `p99` (`n >= 20` for `p95`), and `peakIncluded == true`.

### 2.6 Normative JSON Contract Shapes (`additionalProperties: false`)

The minimal skeletons below lock field names, types, and fail-closed wrappers so `avd-assess` JSON Schemas and Wave 1 Python/JS/PowerShell implementations match byte-for-byte.

**Normative relative-path allowlist (`catalogPath`, `seedRef`, `writtenCostEstimateCeiling744Ref`):** Every relative path string emitted or read inside contract payloads must match `^[a-zA-Z0-9._/-]+$` with zero `..` segments, no leading `/`, no backslashes, no drive letters (`C:`), no UNC prefixes (`\\`), and no alternate data streams (`:`).

#### `data/pricing/retail-catalog.lock.json` & `oneOf` Meter Wrapper

```json
{
  "schema": "avd-pricing-catalog-lock/v1",
  "catalogPath": "data/pricing/retail-catalog.snapshot.json",
  "catalogVersion": "1.0.0",
  "pricedAtUtc": "2026-12-28T00:00:00Z",
  "rawLfSha256": "sha256:<64-lowercase-hex>",
  "bytes": 0
}
```

```json
// Priced meter (oneOf branch A)
{ "value": 0.41, "billingUnit": "perHour", "priceSemantics": "hourly" }

// Unpriced / fail-closed meter (oneOf branch B — never 0)
{ "status": "unavailable", "reason": "usgov-savings-plan-not-published" }
```

#### `avd-pricing-overrides/v1` (Local-Only, Outside `.git` / OneDrive)

```json
{
  "schema": "avd-pricing-overrides/v1",
  "exportable": false,
  "effectiveDate": "2026-12-28",
  "vmRates": {
    "usgov:usgovvirginia:Standard_D8as_v6": { "ahbHourly": { "value": 0.34, "billingUnit": "perHour", "priceSemantics": "hourly" } }
  },
  "windows365Monthly": {
    "gcch:enterprise:4vcpu_16gb_128gb": { "value": 52.00, "billingUnit": "perMonth", "priceSemantics": "monthly" }
  },
  "hybridAndLocal": {
    "azureLocalPhysicalCoreMonthly": { "value": 10.00, "billingUnit": "perMonth", "priceSemantics": "monthly" },
    "azureLocalActiveVcpuMonthly": { "value": 24.00, "billingUnit": "perMonth", "priceSemantics": "monthly" }
  },
  "licensingDeltaMonthly": {},
  "physicalPcBaseline": { "deviceCostUsd": 1400.00, "accessoriesUsd": 200.00, "refreshMonths": 48, "supportMonthlyUsd": 18.00 }
}
```

#### `avd-workload-plan/v1` (Minimal Output Skeleton)

```json
{
  "schema": "avd-workload-plan/v1",
  "exportMode": "public-redacted",
  "exportable": true,
  "planFingerprint": "sha256:<64-lowercase-hex>",
  "pricingCatalogSha256": "sha256:<64-lowercase-hex>",
  "pricedAtUtc": "2026-12-28T00:00:00Z",
  "stalePriceSnapshot": false,
  "pricingBasis": "retail-list",
  "customOverridesApplied": false,
  "hasSuppressedSmallCohorts": false,
  "cloudEnvironment": "commercial",
  "region": "eastus2",
  "inputConfidence": "observed",
  "tcoDisclosure": {
    "includedForPreset": "ent_std_q4_e5",
    "includedLicensingLayer": false,
    "includedDualRunLayer": false,
    "includedPhysicalPcBaseline": false,
    "excludedMeters": [],
    "unknownMeters": [],
    "ceilingGateSeparate": true,
    "survivingCohortsOnly": true,
    "forStandingScope": "landing-zone-estate"
  },
  "cohorts": [
    {
      "cohortId": "c1a2b3c4",
      "personaId": "knowledge-worker",
      "inputConfidence": "observed",
      "regionalCapacityStatus": "available",
      "eliminatedTargets": [],
      "candidates": [
        {
          "candidateId": "avd-pooled:Standard_D8as_v6",
          "target": "avd-pooled",
          "status": "priced",
          "isParetoOptimal": true,
          "opsOverheadTier": "azure-iaas-managed",
          "costBreakdown": {
            "compute": 1369.28,
            "computeMeterName": "windowsPaygHourly",
            "osDisk": 78.84,
            "profileStorage": 325.80,
            "profileStorageFloor": 0.00,
            "backup": 0.00,
            "licensingDelta": 0.00,
            "externalUserAccess": 0.00,
            "dualRunOneTime": 0.00,
            "physicalPcBaseline": 0.00
          },
          "costPerGoodUserHour": 0.0986
        }
      ],
      "recommendation": {
        "primaryCandidateId": "avd-pooled:Standard_D8as_v6",
        "primaryStatus": "priced",
        "rationale": "lowest-recurring-tco-matching-posture",
        "runnerUpCandidateIds": [],
        "runnerUpSimplicityCallouts": []
      },
      "handoff": { "type": "deploy-config-seed", "seedRef": "seeds/c1a2b3c4.json" }
    }
  ],
  "estateSummary": {
    "pricedCompleteTotalUsd": 1773.92,
    "partialSubtotalUsd": 0.00,
    "unpricedCohortCount": 0,
    "forStandingLandingZoneMonthlyUsd": 1202.20,
    "hasQuoteRequiredTargets": false,
    "hasUnknownMeters": false,
    "dualRunPeakMonthUsd": 0.00,
    "writtenCostEstimateCeiling744Ref": "ceilings/written-cost-estimate-v2.json"
  }
}
```

#### `win365-handoff/v1` (`policyStarter` Inert Shape)

```json
{
  "schema": "win365-handoff/v1",
  "cloudTopology": "commercial-global",
  "edition": "flex-dedicated",
  "sku": "4vcpu_16gb_128gb",
  "licenseCount": 30,
  "concurrencyMode": "dedicated-3-to-1",
  "networkMode": "mhn",
  "prerequisites": ["windows-enterprise", "intune", "entra-id-p1"],
  "policyStarter": {
    "displayName": "avd-ops-win365-flex-starter",
    "provisioningType": "dedicated",
    "microsoftManagedDesktop": { "managedType": "starterManaged" },
    "domainJoinConfigurations": [{ "domainJoinType": "azureADJoin", "regionName": "eastus2" }],
    "enableSingleSignOn": true
  }
}
```

#### Additive `C11` `hostPools/*/sizing` & `C27` Quantile Metadata

```json
// C11 hostPools/*/sizing
{
  "vmSize": "Standard_D8as_v6",
  "osDiskSku": "Premium_LRS",
  "osDiskGiB": 128,
  "maxSessionLimit": 24,
  "currentHostCount": 4,
  "deallocatedHostCount": 1,
  "sessionHostConfigEnabled": false
}

// C27 quantile metadata block (per metric / window; ADR 0059 tail-resolution floors: n >= 100 for p99, n >= 20 for p95, n >= 10 for p90)
// KQL exports emit "kql-tdigest" with telemetryIntegrity; locally sorted raw series emit "exact-hf7". If memoryPerUserGiB.p99 is absent, fail closed (never silently substitute p95).
{
  "n": 1440,
  "quantileMethod": "kql-tdigest",
  "windowDays": 14,
  "windowStartUtc": "2026-12-14T00:00:00Z",
  "windowEndUtc": "2026-12-28T00:00:00Z",
  "telemetryIntegrity": {
    "dailyCapTruncated": false,
    "ingestionFlushComplete": true,
    "allLogsUsed": true
  }
}
```

---

## 3. Three-Tier Workload Assessment & UX-Gated Rightsizing Engine

### 3.1 Input Confidence Ladder

| Tier | Source | Confidence Tag | Rightsizing Behavior |
| :--- | :--- | :--- | :--- |
| **Tier 1 — Guided Intake** | `C19` / `interrogate.py` persona intake (all 7 `use-cases.yaml` personas: `task-worker`, `knowledge-worker`, `heavy`/`developer`, `graphics-power`, `contact-center`, `external-contractor`, `external-customer` + overlays incl. `temporary-workforce`) | `prior` | Uses pinned `workload-tiers.json` / `targets-benchmarks.md` priors (`6/4/2/1 u/vCPU`) overridden by `C25` `replicated` corpus cells when matched. Explicitly marks estimates `prior — validate with pilot` and labels unit cost `$/modeled-user-hour`. |
| **Tier 2 — Native Estate Observed** | `C11` (`vmSize`, `maxSessionLimit`, `osDiskSku`, Advisor `rightSizeVms`/`unattachedDisks`, `hostPlacement`) + `C27` (`Export-AvdInsightsUsage.ps1`, `k >= 10`, `>= 14` days recommended, `peakIncluded`) + optional `capacity-toolkit` quota check | `observed` | Runs full UX-gated brownfield rightsizing against current `C11` host pools, flags idle/underutilized hosts and over-provisioned Personal VMs (`-> W365 Enterprise` break-even), and validates target SKUs against estate-wide regional quota. |
| **Tier 3 — External Telemetry Adapters** | Optional local-only CSV/JSON normalizers for RVTools (`vSphere`), Intune Endpoint Analytics, Citrix Director, Omnissa Horizon, Liquidware Stratusphere, and Lakeside mapped into `C27` + `C28` | `observed-external` | Same `k >= 10` floor, `measurementGate` coverage check, and sizing math as Tier 2; records `producer.name` and source caveat (e.g., hypervisor contention vs. guest telemetry). |

- **Tier 3 untrusted-input security boundary:** Local-only normalization; bounded parsing (`maxJsonBytes: 524288`, `maxJsonDepth: 12`, row caps; prefer UTF-8 CSV/JSON — disable XXE/macros and cap unzip expansion if `.xlsx` is supported); strict numeric/enum column allowlisting (dropping hostnames, IPs, GUIDs, UPNs/emails, MACs, UNC/datastore paths, annotations, and formula cells); deterministic redaction before emitting `C27`/`C28`; and CSV formula neutralization on re-export.
- **Missing telemetry policy:** If `measurementGate.passed` is `false` (insufficient days, `< 80%` coverage, insufficient `n`, or peak missed), downgrade confidence to `prior` for recommendations and block aggressive downsizing (`uxGateBlocked: true`, reason: `measurement-gate-failed`).

### 3.2 Multi-SKU UX-Bounded Sizing Equations

For each cohort and each candidate Azure VM SKU `s` in `avd-pricing-catalog/v1`:

- **SKU filtering & quota aggregation:** Filter to cloud/region availability. Apply `vcpu <= 32` **strictly to CPU-only multi-session SKUs** (per Microsoft Learn multi-session sync-overhead guidance); allowlisted GPU SKUs (e.g., `Standard_NV36ads_A10_v5` at 36 vCPU) bypass the 32-vCPU cap and record the rule ID whenever any SKU is eliminated. Aggregate vCPU demand estate-wide per `(subscription, region, quotaFamily)` across existing/deallocated VMs + all cohorts + dual-run + rolling-update surge.
- **Fail-closed domain guards:** Reject SKUs/inputs where `cpu_p95_per_user <= 0`, `mem_p99_per_user <= 0`, `s.memoryGiB <= os_overhead_gib`, `gpu_required && s.gridIncludedMaxUsers <= 0`, or computed `max_sessions < 1`.
- **Coincident vs. marginal percentiles:** Prefer coincident host-level aggregate percentiles from `C27`/`C25` when available; when sizing strictly from marginal per-user `p95`/`p99` tails, label the result explicitly as a conservative upper bound (non-additive across simultaneous users).

1. **Usable capacity at target utilization** (`u_target = 0.80`, matching ADR 0062 packing discipline; intentional multi-session packing override relative to ADR 0059's `0.60` default simulation ceiling):
   - `usable_ram_gib = s.memoryGiB - os_overhead_gib` (`os_overhead_gib` defaults to `3.0 GiB` Win11 multi-session prior, overridable by `C25`).
   - `cpu_cap = floor((s.vcpu * u_target) / cpu_p95_per_user)` (with `s.vcpu * max_users_per_vcpu` guidance fallback on Tier 1).
   - `mem_cap = floor((usable_ram_gib * u_target) / mem_p99_per_user)` — closing `design.py`'s `p95`-only memory gap.
   - `gpu_cap = min(floor(s.gpuVramGiB / vram_per_user), s.gridIncludedMaxUsers)` when GPU is required (`gridIncludedMaxUsers = 25` per VM for NVIDIA GRID-licensed SKUs per Microsoft Learn; zero invented fractional-GPU user densities without `C25`).
   - `empirical_cap = floor(s.vcpu * c25_cell.maxPassingSessionsPerVcpu)` when a matching `C25` cell exists (`c25-pilot` advisory or `c25-replicated` authoritative).
   - `max_sessions = min(cpu_cap, mem_cap, gpu_cap_if_req, empirical_or_guidance_cap)` (recording `boundBy` ∈ `{cpu, memory, gpu, grid-entitlement, c25-empirical, guidance}`).
2. **Host count with resilience & burst headroom:**
   - Production pooled: `base_hosts = ceil(peak_concurrent_users / max_sessions)`; `storm_buffer = ceil(base_hosts * 0.10)`; `n_plus_1 = 1`; `hosts = max(2, base_hosts + max(storm_buffer, n_plus_1))`.
   - Explicitly declared `poc`/`single-host` pooled (`n_plus_1 = 0`, `storm_buffer = 0`): `hosts = max(1, base_hosts)`.
   - Personal: `hosts = user_count` (1:1).
   - Sharding caps (ADR 0062 / `scale-and-sharding.yaml`): `maxHostsPerPool = 150`, `maxConcurrentSessionsPerPool = 2500`, `maxHostsPerStamp = 400`, `maxUsersPerStamp = 5000`.
3. **OS disk & profile storage sizing:**
   - OS disk: Prefer **Ephemeral** (`tempDiskGiB` / `cacheDiskGiB` fit verified against OS image size, `s.ephemeralOsEligible == true`) **only** on Commercial pooled hosts with Session Host Configuration; note Ephemeral VMs delete/re-image rather than stop-deallocate, and disclose `automatedHostPool.bicep`'s forced `CustomerManaged` (KV purge protection) / `CustomerManagedHSM` (`$3+/hr` + 7–90d soft-delete) and `KeepOne` orphan-host billing before recommending Ephemeral + Session Host Configuration. Otherwise use Managed Disk (`P6`/`P10`/`P15`/`E10`). Never select Ephemeral in US Gov.
   - Profile capacity (packing ceiling included **once** — do not double-count `1.25 * (1 / 0.80) = 1.5625x`): `required_gib = ceil(user_count * profile_p95_gib * 1.25)`. Share count is `ceil(required_gib / share_cap_gib)` directly because `required_gib` already includes the `1 / 0.80` packing headroom. *(Tracked Wave 1 regression delta vs. `design.py`'s legacy `1.20` factor.)*
   - Profile IOPS: Size storage tier performance and the `storage-storm-clip` gate strictly to **true peak morning logon storm** `peak_storm_iops = ceil(peak_concurrent_users * storm_iops_p95 * storm_arrival_factor)` (`storm_arrival_factor` in `(0, 1]`, default `1.0` conservative simultaneous-arrival bound when arrival-window telemetry is absent). `monthly_avg_iops` (`0.75 * steady_iops_p95 + 0.25 * storm_iops_p95`) is retained **strictly as an informational blended metric** and is **never** used for Provisioned v2 billing.
   - Storage tier ceilings & billing: Compare `Azure Files Provisioned v1` (`minGiB: 100` per share, `billable_gib = max(required_gib, shares_required * min_gib)`, `100,000` IOPS/share ceiling, pack `<= 80,000` IOPS/share), `Provisioned v2 SSD/HDD` (`minGiB: 32` per share; bills **provisioned peak IOPS and throughput** × `730` hr/mo above the share's free baseline — SSD flat `3,000 IOPS` / `100 MiB/s`, HDD zero `0 IOPS` / `0 MiB/s`, never consumed average — with conservative throughput prior `max(60, peak_storm_iops * 16 / 1024)` MiB/s when omitted and multi-share sharding enabled by default; SSD `102,400` data IOPS, `10,340 MiB/s` max throughput, metadata ceiling gated by `smbMetadataCaching`: `35,000` cached/NFS vs. `12,000` uncached; HDD `50,000` data IOPS, `12,000` metadata IOPS, `5,120 MiB/s`; subject to Microsoft Learn's `5×` recommended-value provisioning guardrail independently on IOPS and throughput — catalog-field alignment to flat `0` per-GiB baseline and `5×` enforcement queued for next catalog refresh), and `ANF Standard/Premium/Ultra/Flexible` (hourly GiB-hour `perHour` meter × `730` hr/mo; `learnMinPoolTiB: 1` / `federalAvdTemplateFloorTiB: 4`, e.g., 4 TiB ANF Standard on `centralus` = `4096 * 0.000202 * 730 = $604.00/mo`; throughput limits `16 MiB/s/TiB` Standard, `64 MiB/s/TiB` Premium).

### 3.3 Brownfield UX Safety Gate (Anti-Naive-Downsizing)

Before recommending any SKU downsize, host reduction, or higher session density on an existing `C11` + `C27` host pool, evaluate the UX gate (`tune-rightsize.md` rule: *fix UX first, rates last*). Target sizing in §3.2 uses `u_target = 0.80` for headroom; the brownfield gate blocks downsizing existing/overridden pools above `85%` aggregate host utilization (both `0.80` and `0.85` are intentional multi-session packing overrides relative to ADR 0059's `0.60` default simulation ceiling):

- Block downsizing (`uxGateBlocked: true`) if **any** condition triggers:
  - `logonDurationSeconds.p95 > 45` (`logon-hot`)
  - `inputDelayMs.p95 > 100` (when observed via `C25`/`C27` — `input-delay-hot`)
  - **Aggregate projected RAM** `(projected_sessions_per_host * memoryPerUserGiB.p99) / (s.memoryGiB - os_overhead_gib) > 0.85`, OR observed host RAM `p99 > 85%` (`memory-tight`)
  - **Aggregate projected CPU** `(projected_sessions_per_host * cpuPerUserCores.p95) / s.vcpu > 0.85`, OR observed host CPU `p95 > 85%` (`cpu-tight`)
  - True peak `peak_storm_iops` exceeds `80%` of target storage tier IOPS (`storage-storm-clip`)
  - `measurementGate.passed == false` (`insufficient-telemetry`)
- When blocked, the engine **still emits** the remediation action (e.g., WDOT optimization, FSLogix exclusions, storage tier upgrade, or upsize) and marks cost-cutting downsize as `deferred-pending-ux-fix`.
- **Re-platforming check:** Automatically evaluate always-on Personal AVD pools (`active_hours >= break_even_hours`) for migration to `Windows 365 Enterprise` (or shift-based cohorts to `Windows 365 Flex Dedicated`), flagging exact savings or `quote-required` status in US Gov.

---

## 4. Full-Stack Layered TCO & Autoscale Schedule Simulator

### 4.1 `hourlyConcurrency[24]` Autoscale Schedule Simulation

Simulates **all `730` calendar hours/month** deterministically (falling back to a labeled Tier 1 shift profile when `hourlyConcurrency[24]` is absent):

- Enforce `business_days * 24 <= 730` (guarding against negative `deallocated_host_hours` when 31-day inputs are passed; `off_hours_month = 730 - (business_days * 24)` covers weekends/holidays).
- For each hour `h` ∈ `[0..23]` across business days (default `22` days = `528` hrs):
  - `active_users(h) = ceil(user_count * hourlyConcurrency[h])`
  - Optional `+1` pre-start ramp-up lead hour before morning storm + `drain_buffer(h)` (hosts remaining active while draining disconnected/sign-out sessions) + scheduled patching window hours
  - `active_hosts_biz(h) = clamp(ceil(active_users(h) / max_sessions) + drain_buffer(h), minActiveHosts, totalHosts)`
- For the remaining `off_hours_month` weekend/holiday hours (`202` hrs at 22 business days): apply `minActiveHosts_offhours` (defaulting to `minActiveHosts` when 24×7 floor is configured, or `0` when weekend shutdown is configured).
- `active_host_hours = sum_biz_hours + (off_hours_month * minActiveHosts_offhours) + patching_host_hours` (validated `active_host_hours <= totalHosts * 730`); `deallocated_host_hours = (totalHosts * 730) - active_host_hours` (guarding against negative values from overlapping patching windows); `autoscale_duty_cycle_pct = (active_host_hours / (totalHosts * 730)) * 100`.
- Personal pools with `Start VM on Connect` + hibernation/deallocation model `active_host_hours` separately from persistent OS disk billing (`totalHosts * os_disk_monthly`, which bills 24x7 even while deallocated). Note Ephemeral hosts delete/re-image rather than deallocate. Guest-OS shutdown (`Stopped` ≠ `Deallocated`) continues billing **both VM compute and Defender for Servers**.
- **Lab spend-ceiling separation:** `site/deploy/`'s `written-cost-estimate/v2` continues to run all `estimateCost()` controls (`horizonDays`, `isLab` `horizonHours`, `744 * hosts`) unconditionally for `go batch` approvals.

### 4.2 Five-Model Commitment Math & RI Trap Detection

Compute monthly and annual (`12 * 730`) compute cost. **Fail-safe default:** default to **`windowsPaygHourly`** unless eligible AHUB/M365 licensing is attested in `designPhilosophy.ahubEligibleAttested` or `C11` (`subscribedSkus`), naming the exact active compute meter in `costBreakdown.computeMeterName`. Note RI/SP discounts base compute only — Windows OS licensing still bills per active running hour on top of RI/SP:

| Model | Monthly Compute Formula (AHUB attested) | Windows-Included Retail Formula (no AHUB) | US Gov Behavior |
| :--- | :--- | :--- | :--- |
| **`PAYG + Autoscale`** | `active_host_hours * ahbHourly` | `active_host_hours * windowsPaygHourly` | Available |
| **`1Y Savings Plan`** | `totalHosts * 730 * sp1yHourly` | `commitmentBase + (windowsPaygHourly - ahbHourly) * active_host_hours` | `"unavailable"` (fail closed) |
| **`3Y Savings Plan`** | `totalHosts * 730 * sp3yHourly` | `commitmentBase + (windowsPaygHourly - ahbHourly) * active_host_hours` | `"unavailable"` (fail closed) |
| **`1Y Reserved Instance`** | `totalHosts * (ri1yTotal / 8760) * 730` | `commitmentBase + (windowsPaygHourly - ahbHourly) * active_host_hours` | Per-SKU (may be `"unavailable"`) |
| **`3Y Reserved Instance`** | `totalHosts * (ri3yTotal / 26280) * 730` | `commitmentBase + (windowsPaygHourly - ahbHourly) * active_host_hours` | Per-SKU (may be `"unavailable"`) |

- **Leap-year convention:** `8760` (`730 * 12`) and `26280` (`730 * 36`) match `t7_crossover_sim.py` and intentionally ignore leap days so February comparisons stay stable.
- **Break-even utilization:** Computed on the canceling base rate (guarded by `ahbHourly > 0`): `breakEvenPct = (commitmentHourly / ahbHourly) * 100`.
- **Automatic 24/7 RI Trap alert:** Set `riTrapDetected: true` whenever `autoscale_duty_cycle_pct < breakEvenPct`.
- **Partial-commitment sensitivity & 3Y liability:** Alongside the 100%-fleet RI-trap alert, compute `partialMinActiveCommitment = (minActiveHosts * 730 * commitmentHourly) + (0 if ahubEligibleAttested else (windowsPaygHourly - ahbHourly) * min(active_host_hours, minActiveHosts * 730)) + max(0, active_host_hours - minActiveHosts * 730) * activePaygHourly` (failing closed on `windowsPaygHourly < ahbHourly` rate inversions) so operators see when covering the always-on floor with RI/SP + burst PAYG beats pure PAYG. Surface total 36-month non-cancelable commitment exposure (`ri3yTotal * totalHosts` or `36 * totalHosts * 730 * sp3yHourly`) alongside monthly/annual figures so lock-in risk is explicit.

### 4.3 Layered TCO Components & Disclosure Invariant

Every candidate outputs an itemized, toggleable stack (`costBreakdown`):

1. **Layer A — Direct Compute & Power:** `active_host_hours` / commitment compute (above) with explicit `computeMeterName`.
2. **Layer B — OS Disk, Profile Storage & Backup:** Managed/Ephemeral OS disk (24x7 for Managed), FSLogix storage explicitly enforcing `billable = max(required, minimum)` as a visible `profileStorageFloor` breakdown line (`v1` min `100 GiB`, `v2` min `32 GiB` converted strictly by `730`, `ANF` `learnMinPoolTiB` / `federalAvdTemplateFloorTiB`, or `local-smb` quote-required), snapshot/Azure Backup storage.
3. **Layer C — `T4` `FOR` Standing Infrastructure Toggle (Estate / Landing-Zone Scope Only):**
   - **Strict alignment with [design-analysis-methodology-spec.md](design-analysis-methodology-spec.md) §2.2:** Shared hub/landing-zone fixed meters (`Firewall`, `NAT GW`, `Private Endpoints`, `Private DNS`, `Bastion`, `Sentinel`, `Defender`, `Log Analytics` base) live at the landing-zone (`sub-*`) boundary in `estateSummary.forStandingLandingZoneMonthlyUsd` and **must never be heuristically allocated into per-pool `$/good-user-hour` or primary placement sort** (larger variable-compute denominators game the ratio). If displayed per user in the UI, label it strictly as an informational view (`forStandingAllocatedInfo`) excluded from primary sort.
   - `none`: active workload meters only (flagged non-apples-to-apples vs. W365).
   - `nz_clean`: minimal Entra-only standing floor (no Firewall/Bastion/PEs).
   - `ent_std_q4_e5`: full Enterprise landing-zone floor derived from `forPresetQuantities` (`fixedMonthly` applied once per landing-zone hub; workspace-level `5 GB/mo` LA free grant `max(0, hosts - 5)` once per new workspace / `0` on reused workspaces; fails closed on any unavailable US Gov component meter).

#### 4.3.1 Exact `T4` `forPresetQuantities` Table (Grounded in [T4-calibration-sweep.md](thesis/T4-calibration-sweep.md) §1–§2)

All `FOR` presets apply **once per landing-zone hub (`sub-*`)** inside `estateSummary.forStandingLandingZoneMonthlyUsd` (`730` hrs/mo basis). NAT Gateway is **`0`** in `ent_std_q4_e5` and is included only when `defaultRouting == "nat"` or in the `nz_leaked` diagnostic comparison:

| Preset | Firewall | Private Endpoints | Private DNS Zones | Bastion | Defender for Servers (P2) | LA + Sentinel (`$7.98/GB` non-granted) | Storage Floor / Misc |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`none`** | `0` | `0` | `0` | `0` | `0` | `0` | `0` (non-apples-to-apples vs. W365) |
| **`nz_clean`** | `0` | `0` | `0` | `0` | `0` | `0` | `$1.70/mo` minimal Entra-only standing baseline |
| **`nz_clean_with_jit_dr`** | `0` | `0` | `0` | `0` | `0` | `0` | `nz_clean` + `$5.00/mo` JIT recovery baseline |
| **`ent_std_q3_floor`** | `1` Standard (`730h`) | `5` (`730h` ea) | `3` zones | `1` Standard (`730h`) | `defenderForServersHourly` (`$0.02/node-hr` × estate `active_host_hours`) | `1 GB/host/mo`, billable `max(0, totalEstateHosts - 5)` (`0` grant if workspace reused) | `0` (Files v1 in Layer B; NAT GW + Static PIP added if `defaultRouting == "nat"`) |
| **`ent_std_q4_e5`** | `1` Standard (`730h`) | `5` (`730h` ea) | `3` zones | `1` Standard (`730h`) | `defenderForServersP2MdatpHourly` (`$0.0137/node-hr` × estate `active_host_hours`) | `1 GB/host/mo`, billable `max(0, totalEstateHosts - 5)` (`0` grant if workspace reused) | `0` (Files v1 in Layer B; NAT GW + Static PIP added if `defaultRouting == "nat"`) |
| **`ent_full_q4_e5_anf`** | `1` Premium (`730h`) | `5` (`730h` ea) | `3` zones | `1` Standard (`730h`) | `defenderForServersP2MdatpHourly` (`$0.0137/node-hr` × estate `active_host_hours`) | `1 GB/host/mo`, billable `max(0, totalEstateHosts - 5)` (`0` grant if workspace reused) | Unused `4 TiB` ANF Standard pool floor delta `max(0, 4096 - total_cohort_anf_gib) * rate * 730` (`$604.00/mo` `centralus` at `0 GiB` in Layer B; `$0.00/mo` once Layer B covers `>= 4,096 GiB`) |
| **`nz_leaked` (diagnostic)** | `0` | `4` (`730h` ea, `$29.20`) | `0` | `0` | `0` | `15 GB/mo` LA-only (`$2.76/GB`, `sentinelIncluded: false`, `10 GB` billable = `$27.60`) | `1` idle NAT Gateway (`$32.85`) + `1` Static PIP (`$3.65`) + `$1.70` `fixedMiscMonthlyUsd` -> `$95.00/mo` total (`centralus`) |

Unpriced/unavailable residual meters (`backup:not-modeled`, `natGatewayPerGb`, `privateEndpointDataProcessedPerGb`, `privateDnsQueriesPerMillion`, `dcrDropProcessingPerGb`, `logAnalyticsExtendedRetentionPerGb`, `monitorAlertRuleMonthly`, `backupVaultInstanceMonthly`, `filesSoftDeletedUsagePerGb`, `managedHsmStandardB1Hourly`, etc.) are populated dynamically into `tcoDisclosure.excludedMeters`. When `sessionHostConfigEnabled` (`automatedHostPool`) is enabled on multi-session AVD candidates, `status` is set to `"partial-quote-required"` (`statusReason: "automated-host-pool-unmodeled-residual-meters"`) and `automatedHostPool:{helperVm,managedHsm,keepOneOrphanHosts}` are recorded in `excludedMeters`. Teardown/retention disclosures also flag Managed HSM `7–90d` soft-delete billing (`$504–$6,480/HSM` until purged), Azure Files soft-deleted share retention billing, and Log Analytics `31`-day commitment-tier lock-in / non-refundable `Purge` behavior.
4. **Layer D — Optional Licensing, External Access, Dual-Run & Physical PC Baseline:**
   - M365/Windows Enterprise/VDA/RDS CAL marginal delta (user-supplied or skipped with explicit `"assumed already owned"` badge).
   - AVD External Per-User Access (`$5.50`/`$10.00` commercial client OS only; emits mandatory warning: **isolate in a separate subscription or licensed internal users are double-charged**).
   - Windows 365 ANC customer-VNet infra meters (for `T4` `FOR` parity), MHN egress overage estimates, and Reserve burst-day overages.
   - Azure Local / Arc residual disclosures per [ADR 0069](knowledge/decisions/0069-avd-azure-local-and-hybrid-family-support.md) §4 (per-physical-core + per-active-vCPU, 31-day post-delete residual, Arc WS 7d trial / 24–48h lag, WS 2016 ESU Jan 2027 retroactive / 5d lag).
   - Migration Dual-Run Overlap modeled as [ADR 0063](knowledge/decisions/0063-open-source-near-zero-avd-migration-factory.md)'s fixed+variable step-function schedule and stalled-wave cost-of-delay (not a flat `sourceMonthly * overlapMonths`), stored in `dualRunOneTime` and **excluded from recurring `MonthlyTCO` and `$/good-user-hour`**.
   - Physical PC CapEx/refresh baseline (`(deviceCost + accessories) / refreshMonths + supportMonthly`, user-supplied via `avd-pricing-overrides/v1` or labeled illustrative prior).

### 4.4 `$/good-user-hour` Metric (`T7` Alignment)

$$\text{CostPerGoodUserHour}(c) = \frac{\text{RecurringMonthlyTCO}_{\text{layers A+B(+selected recurring D)}}(c)}{N_{\text{users}} \cdot \text{active\_hours\_per\_user\_month}}$$

- `dualRunOneTime` and landing-zone Layer C `FOR` totals are excluded from per-pool `$/good-user-hour` (Layer C is compared strictly at estate level in `estateSummary`).
- `active_hours_per_user_month` derives explicitly from `hourlyConcurrency[24]` (or observed `C27` sessions) with a `> 0` denominator guard.
- The `"good"` label applies strictly to UX-gate-passing `C25`/`C27` cohorts; Tier 1 emits `costPerModeledUserHour` (`unvalidated-prior`).

---

## 5. Three-Stage Deterministic Placement Pipeline & Cloud Parity Matrix

### 5.1 Stage 1 — Hard Feasibility, Sovereignty & Entitlement Elimination

Every cohort evaluates all **10 targets** against declarative rules in `avd-assess` `constraints.yaml`. Eliminated targets are recorded in `eliminatedTargets[]` with `{ ruleId, citationId, reason }`:

| Target | Key Feasibility / Entitlement Rules | Commercial | GCC | GCC High (IL4) | DoD (IL5) | Secret (IL6) / Top Secret |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **`avd-pooled`** | Multi-session OS eligible; fails on `needsLocalAdmin`, strict 1:1 isolation, `< 10 ms` local HW, or on-prem sovereignty | GA | GA | GA | GA | GA (IL6) / Verify TS |
| **`avd-personal`** | Supports 1:1 isolation, local admin, full VM/GPU catalog, Confidential VMs; requires VNet + eligible license | GA | GA | GA | GA | GA (IL6) / Verify TS |
| **`avd-remoteapp`** | Single-app publishing on multi-session/Server; fails if full desktop required | GA | GA | GA | GA | GA (IL6) / Verify TS |
| **`win365-enterprise`** | Entra or Hybrid (ANC); single-session Win10/11 only (no Server/multi-session/Entra DS/gateway Private Link); needs M365/Win Ent + Intune + P1 | GA | GA (`FedRAMP` or `Gov`) | GA (native `.us`; EA/AOS-G only) | Verify with MS | **Not publicly documented — verify with MS** |
| **`win365-flex-dedicated`** | Up to 3 Cloud PCs/license, 1 concurrent (`max(ceil(u/3), peak_concurrent)`); exempt from F1/F3 limits; no Entra DS | GA | GA | GA (EA/AOS-G only) | Verify with MS | **Not publicly documented — verify with MS** |
| **`win365-flex-shared`** | Non-persistent 1:1 + **Cloud Apps**; Global Cloud only (eliminated in US Gov) | GA | Excluded | Excluded | Excluded | Excluded (public docs list Global only; verify if custom) |
| **`win365-reserve`** | Physical-PC contingency/temporary bursts only (not primary daily desktop replacement) | GA | Verify with MS | Verify with MS | Verify with MS | **Not publicly documented — verify with MS** |
| **`azure-local`** | Connected-only (`avd-azure-local-disconnected` blocks air-gapped); multi-session; **requires supported Azure Local 24H2+ build inside Microsoft's N-6 support window** (`2605–2611` as of `azloc-2611`); **23H2 (EOS April 2026) and out-of-window builds are eliminated for new deployments** | GA | Preview (no portal; AD DS) | Preview (no portal; AD DS) | Verify with MS | Blocked (disconnected ops unsupported) |
| **`avd-hybrid`** | Arc-enabled non-HCI compute; **single-session client OS or AD DS/hybrid Win Server only** (no client multi-session, no Entra-only Win Server, no Azure autoscale) | GA | Verify Gov availability | Verify Gov availability | Verify with MS | Verify with MS |
| **`retain-physical-pc`** | Non-VDI baseline for low-VDI-need, offline, specialized peripheral, or high-latency remote users (browser SaaS / Intune-managed) | Available | Available | Available | Available | Available |

*Excluded non-targets:* **Microsoft Dev Box** (`retiring 2028-09-18` -> transition to Windows 365) and **AVD Classic** (`retired 2026-09-30` -> `C28` source only).

*Cloud GPU caveat:* Windows 365 GPU Cloud PCs list no US Gov VA/AZ/TX regions as of 2026-12-28 — cohorts requiring GPU in GCC/GCCH eliminate `win365-*` and route to quota-checked Azure Gov N-series AVD or `retain-physical-pc`.

*Sovereign wording rule:* Never claim Windows 365 is unavailable in air-gapped Secret/Top Secret clouds solely from omission in public GCC/GCCH docs — always emit `"not publicly documented — verify with Microsoft account team"`.

#### 5.1.1 Canonical Stage 1 `constraints.yaml` Rule IDs (`avd-assess`)

| `ruleId` | Scope | Class | Waivable | Effect / Target Eliminated |
| :--- | :--- | :--- | :---: | :--- |
| `win365-flex-shared-global-only` | `sub` | `infeasible` | No | Eliminates `win365-flex-shared` in GCC, GCCH, DoD, USSEC, USNAT |
| `win365-gov-gpu-unavailable` | `hp` | `infeasible` | No | Eliminates `win365-*` GPU SKUs in US Gov regions (`pricingCloudKey != commercial`; GCC FedRAMP routes to Commercial) |
| `win365-single-session-only` | `hp` | `infeasible` | No | Eliminates `win365-*` when `multiSessionRequired` or Server OS requested |
| `win365-no-entra-ds` | `est` | `infeasible` | No | Eliminates `win365-*` when `identityLane == entra-ds` |
| `win365-no-gateway-privatelink` | `sub` | `infeasible` | No | Eliminates `win365-*` when `gatewayPrivateLinkRequired == true` |
| `azure-local-eos-23h2-or-outside-n6` | `hp` | `infeasible` | No | Eliminates `azure-local` builds on 23H2 (EOS Apr 2026) or outside N-6 window |
| `avd-azure-local-disconnected` | `hp` | `infeasible` | No | Eliminates `azure-local` when `connectivity == disconnected` (ADR 0061) |
| `avd-hybrid-no-client-multisession` | `hp` | `infeasible` | No | Eliminates `avd-hybrid` for Windows 10/11 client multi-session |
| `avd-hybrid-no-entra-only-server` | `hp` | `infeasible` | No | Eliminates `avd-hybrid` for Entra-only Windows Server |
| `avd-pooled-needs-local-admin` | `hp` | `ineligible` | No | Eliminates `avd-pooled` when `needsLocalAdmin == true` |
| `avd-pooled-strict-1to1` | `hp` | `infeasible` | No | Eliminates `avd-pooled` when strict 1:1 isolation required |
| `gpu-grid-25-user-cap` | `hp` | `ineligible` | No | Caps NVIDIA GRID pooled hosts at `25` concurrent users/VM (ADR 0061) |
| `cpu-multisession-32-vcpu-cap` | `hp` | `tension` | Yes | Filters CPU-only multi-session SKUs `> 32` vCPU (allowlisted GPU SKUs exempt) |
| `devbox-retiring-excluded` | `hp` | `infeasible` | No | Excludes Microsoft Dev Box (retiring `2028-09-18T17:00:00Z`) |
| `avd-classic-retired-excluded` | `hp` | `infeasible` | No | Excludes AVD Classic (retired `2026-09-30`; `C28` source only) |

### 5.2 Stage 2 — UX-Bounded Candidate Rightsizing per Feasible Target

Runs Section 3.2 equations for every target surviving Stage 1, producing right-sized compute/storage/schedule candidates (or SaaS SKU tiers for Windows 365, node BOM for `azure-local`, and Intune/refresh baseline for `retain-physical-pc`).

### 5.3 Stage 3 — Pareto Frontier & Transparent Trade-Off Selection

Each surviving candidate is evaluated on **four un-blended dimensions** (strictly setting `isParetoOptimal: true` iff no other feasible candidate is weakly better on all four dimensions and strictly better on at least one; Layer C `FOR` stays at estate level per §4.3):

1. **Recurring Monthly TCO & `$/good-user-hour`** (`partial-quote-required` sorts separately so unpriced Gov W365 / HCI does not falsely win at `$0`).
2. **Ops Overhead Tier:** `saas-managed` (`win365-*`) < `azure-iaas-managed` (`avd-*`) < `customer-hci-hybrid` (`azure-local`, `avd-hybrid`) < `local-pc` (`retain-physical-pc`).
3. **UX, Latency & Isolation Fit (closed ordinal tuple `uxIsolationFitRank`):** `standing_rank * 2 + isolation_bonus`, where `standing_rank` is `{"replicated": 2, "pilot": 1, "prior": 0}` and `isolation_bonus` is `1` for dedicated/1:1 targets (`avd-personal`, `win365-enterprise`, `win365-flex-dedicated`, `retain-physical-pc`) and `0` for pooled/multi-session. Higher ranks strictly dominate.
4. **Sovereign & Governance Fit (closed ordinal rank `sovereignFitRank`):** `2` when sovereign/non-commercial residency and governance controls match (`cloudEnvironment != "commercial"`), else `1` (higher ranks strictly dominate).

Selection rule (deterministic, zero opaque weights):

- **Recommended Primary:** Must satisfy `isParetoOptimal: true` and `uxGateBlocked != true`. Picks the lowest fully priced, UX-valid candidate matching the estate's `avd-design-philosophy/v1` posture (`licenseTier`/`infraPosture`: `"saas-first"` prefers `win365-*`, `"azure-iaas"` prefers `avd-*`, `"hybrid-first"` prefers `azure-local`/`avd-hybrid`, `"undecided"` evaluates all feasible targets equally without preference). Tie-break: lower `opsOverheadTier`, then higher `C25` standing, then deterministic `targetId` alphabetical order, then SKU alphabetical order.
- **Zero-priced-candidates fallback:** When zero candidates are fully priced (e.g., air-gapped or US Gov cohorts without local overrides), set `primaryCandidateId: null` and `primaryStatus: "quote-required-only"`.
- **Simplicity Runner-Up Callout:** Evaluates **`priced` candidates only** (never `partial-quote-required`). Highlights any feasible lower-ops-tier candidate satisfying `alt.recurringMonthlyTco <= primary.recurringMonthlyTco * (1 + threshold)` (default `threshold = 0.15`); when primary TCO is `$0` (100% pre-owned licenses), suppress ratio division and emit an explicit absolute-dollar delta callout (`+$XX/mo`).
- **Quote-Required Alternative:** Surface unpriced strong candidates in `runnerUpCandidateIds[]` with `status: "partial-quote-required"` and break-even threshold expressed in **each target's native billing unit** with explicit canceling layers (e.g., `"Wins vs. AVD primary if quoted <= $XX/user/mo"` for W365, or `$/physical-core/mo + $/active-vCPU/mo` for Azure Local per ADR 0069 §4).

---

## 6. Three-Wave Rollout, Workbench/MCP Security, and Fold Gate

### 6.1 Wave 1 — Canonical Contracts, Pricing Catalog & Python Stdlib Core (`avd-assess` + `avd-ops` + `avd-current-state`)

- **Strict cross-repo release/pin sequencing:** (1) Merge & tag `avd-assess` schemas/constraints/corpus -> (2) bump `PINS.json` -> (3) merge `avd-ops` & `avd-current-state` consumers -> (4) run shadow-diff parity before retiring legacy snapshots.
- **Contracts (`avd-assess`):** Add `avd-pricing-catalog/v1`, `avd-pricing-overrides/v1`, `avd-workload-plan/v1`, `win365-handoff/v1` schemas (`oneOf` fail-closed meters, `additionalProperties: false`) + valid/invalid fixtures; additive `C11` `hostPools/*/sizing` and `regionalCapacityStatus`; update `constraints.yaml` with full 10-target cloud-parity rules (incl. Azure Local N-6 / 23H2 EOS elimination); populate `vm-skus.json` (D/E/F/NV v5/v6 + `quotaFamily`).
- **Catalog & Core Engine (`avd-ops`):** Create `data/pricing/retail-catalog.snapshot.json` + external `data/pricing/retail-catalog.lock.json`, `scripts/finops/refresh_pricing_catalog.py` (pure Python 3 stdlib, porting `convert_reservation_to_hourly` and all safeguards from `scripts/deploy/refresh_retail_prices.py`; legacy `refresh_retail_prices.py --check` stays active against the generated `FORBIDDEN_METER_PREFIXES`-stripped `site/deploy/retail-prices.snapshot.json` until consumers cut over), and `scripts/sizing_cost_engine/` (pure Python 3 stdlib: `pricing.py`, `sizing.py`, `autoscale.py`, `tco.py`, `placement.py`, `ux_gate.py`, `handoffs.py`).
- **Silo Retirement, Tracked Deltas & Dual-Compiler Parity (`avd-ops`):**
  - Refactor `migration-factory/src/avdmf/core/{analyze,design,verify}.py` to call `scripts/sizing_cost_engine/`, add `avd-hybrid` / `win365-flex-shared` / `win365-reserve` / `retain-physical-pc` placement, and emit `deploy-config-seed` + `byo-deployer-handoff/v1` + `win365-handoff/v1` alongside optional legacy `C14`. Track `1.20 -> 1.25` packing, storm-IOPS peak sizing, and `frontline -> flexDedicated` key rename as explicit Wave 1 regression deltas.
  - Refactor `scripts/finops/t7_crossover_sim.py` to read `retail-catalog.snapshot.json` (shadow-diff before retiring `t7_pricing_snapshot_centralus.json`).
  - Refactor `scripts/interrogation/compile_deploy_config.py`, `scripts/deploy/ConvertFrom-AvdIntakeToDeployConfig.ps1` (preserving dual-compiler parity), and `interrogate.py` `evaluate_cost_guard()` to read `retail-catalog.snapshot.json` (shadow-diff before retiring `constraints.yaml`'s `retailRateSnapshot`).
  - **Wave 1 rollback trigger:** Any shadow-diff divergence exceeding `$0.01` on unchanged cohorts/meters (excluding the 3 explicitly tracked Wave 1 regression deltas above: `1.20 -> 1.25` packing, storm-IOPS peak sizing, and `frontline -> flexDedicated` rename), broken `refresh_retail_prices.py --check`, or failed `ConvertFrom-AvdIntakeToDeployConfig.ps1` parity reverts the cutover PR while retaining the old snapshot files.
- **Collectors (`avd-current-state`):** Add `Export-AvdInsightsUsage.ps1` (`C27`, Analytics-only parameterized KQL, optional `p99` memory, `n`/`quantileMethod`/window metadata), emit redacted `C11` `hostPools/*/sizing`, and add optional least-privilege regional SKU/quota probe (`capacity-toolkit` pattern).

#### 6.1.1 Wave 1 CLI & Module Contracts (`avd-ops`, Pure Python 3 Stdlib)

- **`scripts/finops/refresh_pricing_catalog.py`**
  - Flags: `--check` (offline structural, `oneOf`, `rawLfSha256`, and `FORBIDDEN_METER_PREFIXES` check), `--write` (fetch & update catalog + lockfile), `--emit-deploy-snapshot` (generate `FORBIDDEN_METER_PREFIXES`-stripped `site/deploy/retail-prices.snapshot.json`), `--fixture <path>`, `--catalog <path>`, `--lock <path>`, `--now-utc <iso>`.
  - Exit codes: `0` pass, `1` schema/invariant/hash/stale failure, `2` usage/fetch/host-allowlist/OData error.
- **`scripts/sizing_cost_engine/`**
  - Modules: `pricing.py` (pre-parse lockfile verification + unit conversion), `sizing.py` (multi-SKU equations + domain guards), `ux_gate.py` (brownfield aggregate host-load & storm gates), `autoscale.py` (`730`-hr calendar simulation), `tco.py` (5-model + Layers A–D + `T4` `forPresetQuantities`), `placement.py` (3-stage elimination/Pareto/tie-break), `handoffs.py` (`deploy-config-seed`, `byo-deployer-handoff/v1`, `win365-handoff/v1`, `retain-local`), `canonical.py` (integer-cent math, Unicode NFC, RFC 8785 JCS, `planFingerprint`, `exportable: false` egress enforcement).
  - CLI: `py -3 -m scripts.sizing_cost_engine --intake <path> --catalog <path> --lock <path> [--overrides <path>] [--c11 <path>] [--c27 <path>] [--export-mode local-attach|public-redacted] [--now-utc <iso>] --out <path>`
  - Exit codes: `0` valid plan emitted, `1` fail-closed / blocked / unverified catalog or clock skew, `2` invalid input / schema / override-egress violation (combining `--overrides` with `--export-mode public-redacted` exits `2` unless `--export-mode local-attach` is selected).

### 6.2 Wave 2 — Zone A Offline Browser Integration (`avd-ops` + `avd-current-state`)

- Verify `retail-catalog.snapshot.json` raw-LF-byte SHA-256 **before `JSON.parse()`** against the external build pin, keeping `connect-src 'none'` on `site/deploy/` and Zone A CSP intact: HTTP(S) origins embed build-time SRI (`sha384-...`) directly in HTML `<script>` tags (or inert `<script type="application/json">` payload tags verified before `JSON.parse()`), while `file://` offline `.zip` bundles verify those same payload strings via a pure-JS SHA-256 fallback (no `fetch()` of `.json` files; co-located `.zip` pins protect against accidental corruption unless the `.zip` archive is verified out-of-band).
- **Untrusted `avd-workload-plan/v1` import/export guards (`site/deploy/`):** Enforce `exportMode` discrimination (reject `"local-attach"` in public/issue flows), `deploy-core.js`-equivalent pre-parse bounds (`maxJsonBytes: 524288`, `maxJsonDepth: 12`, duplicate-key rejection, reserved/prototype-key rejection for `__proto__`/`constructor`/`prototype`/`PS*`, smuggling-char rejection, `additionalProperties: false`, zero filesystem reads from imported fields), `planFingerprint` verification, catalog recomputation of Step 2 `written-cost-estimate/v2` ceilings (rejecting forged lower ceilings), raw-HTML-free Markdown (`https:` links only, no images per ADR 0055), `textContent`-only DOM rendering, and CSV formula neutralization.
- Upgrade `avd-current-state/site/interrogate/` JS modules to emit `avd-workload-plan/v1` with **100% Python/JS/PowerShell parity**: integer-cent math (or explicit half-away-from-zero rounding) + Unicode NFC normalization prior to RFC 8785 JCS hashing (`workload-conformance-transcripts.json` extended with placement/cost and `Export-AvdInsightsUsage.ps1` percentile vectors).
- Maintain classic-script `file://` `.zip` offline bundle compatibility (zero ES module CORS failures, zero external CDNs).
- **Wave 2 rollback trigger:** Any `planFingerprint` mismatch across Python/JS/PS, WebCrypto verification bypass, or CSP violation blocks Zone A publication and reverts browser wiring to Wave 1 CLI output.

#### 6.2.1 Exact `planFingerprint` Algorithm (Python / Node / Browser / PowerShell Parity)

1. Round all serialized numeric values deterministically using **`round_half_away_from_zero`** strictly to `2` decimals for USD totals and `4` decimals for `$/good-user-hour` / unit-hour rates (never Python banker's rounding `round()`). Intermediate sums may use integer cents internally, but canonical JSON emits decimal numbers (`2dp` USD / `4dp` unit-hour).
2. Normalize every string value and key to **Unicode NFC** (a `workload-plan/v1`-specific rule distinct from ADR 0062/0065 `interrogation` JCS vectors), **rejecting lone UTF-16 surrogates and post-NFC duplicate object keys**.
3. Construct the **visible surviving exported projection** (excluding `planFingerprint` itself and any suppressed `< 10` cohorts or complementary cells). Golden parity tests inject a fixed deterministic salt (`>= 128`-bit) for `cohortId`; production exports use a per-export random CSPRNG salt.
4. Reject `NaN`, `Infinity`, `-Infinity`, and numbers with `|n| > 2^53 - 1`.
5. Serialize strictly via **RFC 8785 JCS** canonical UTF-8 bytes (no BOM, LF-clean).
6. Hash with SHA-256 and emit `"sha256:" + lowercaseHexDigest64`.

### 6.3 Wave 3 — Zone B AVD Workbench Artifact & Read-Only MCP Tool (`avd-swarm`)

Must pass **all 7 Fold Gate criteria** in [ADR 0055](knowledge/decisions/0055-avd-workbench-single-pane-of-glass.md):

1. `ADR 0074` is `accepted` and Waves 1–2 are offline/live proven.
2. Zero `'unsafe-inline'`, zero external `connect-src` loosening inside Zone B (`require-trusted-types-for 'script'`).
3. **Strictly zero-write UI:** L0 reads only; zero deploy, resize, purchase, or approval buttons.
4. Evaluates server-side SHA-pinned `avd-ops/scripts/sizing_cost_engine/` over externally SHA-256-verified `data/pricing/retail-catalog.snapshot.json` + `retail-catalog.lock.json` (zero Zone B browser pricing-slice bloat; pre-parse `rawLfSha256` verified before `JSON.parse()`).
5. Fits inside existing `avd-swarm` CI byte budgets (`<= 60 KiB` gz Zone B initial JS in `test_workbench_mission_ui.py`, `<= 80 KiB` gz per-route JS, and `<= 400 KiB` gz combined `totalPathsGz` in `buddy/build_artifacts.py`; zero-build + SHA-384 SRI). Zone A `buddy/app/deploy/` Wave 2 vendor sync is explicitly deferred to a separate PR to preserve `totalPathsGz` headroom.
6. Passes Golden Parity, per-route HTTP CSP CI checks, `axe-core` WCAG 2.2 AA, and fail-closed `schemaVersion` checks.
7. Tightens the core operator loop (*assess -> rightsize/place/cost -> deploy/optimize -> evidence*).

Surfaces added in `avd-swarm` (recording explicit **ADR 0055 §4 and ADR 0075 cross-amendments** updating the frozen `avd-swarm-mcp` tool allowlist `11 -> 12`, closed shared Artifact schemas `7 -> 8` / `envelope.v1.schema.json` payloads `10 -> 11`, and zero-JS `ui://avd-workbench/*` MCP Apps `7 -> 8`):

- **Layer 0 Artifact:** `workload-placement/v1` rendering per-cohort UX gate status, `"Why Not"` elimination drawer, Pareto comparison table (with estate-level `FOR` kept separate from per-pool primary sort), autoscale duty-cycle RI-trap banner, and brownfield current-vs-rightsized deltas.
- **Zero-JS MCP App:** `ui://avd-workbench/placement` matching all 10 `MCP_APP_CSP` directives verbatim (`ext-apps` `2026-01-26`).
- **0-token deterministic slash commands:** `/budget` takes over AI token spend-cap readout (`binding_cap_summary()`, matching `avd_budget_check`); `/rightsize`, `/cost` (with compact 1-line AI-budget footer pointing to `/budget`), and `/place` route deterministically (Stage 0–1, zero LLM spend) to `workload-placement/v1`.
- **Read-only MCP tool (`avd-swarm-mcp`):** `avd_workload_model` — L0 read-only, bound strictly to `{Mcp.Tools.Harness.Read, Mcp.Tools.ReadWrite}` (`isHarness` presenting `Mcp.Tools.ReadWrite` receives `403 harness-scope-escalation`), gated by `halt-agents`, `requestedBy := token.oid`, `cacheScope: "private"`, `ttlMs: 0`, strict `additionalProperties: false` banning caller-supplied file paths, URLs, and inline `avd-pricing-overrides/v1` payloads (rejecting before serialization), enforcing `k >= 10` + complementary suppression, zero mutations, and emitting `approvable: false`.

#### 6.3.1 Wave 3 Wire, MCP & Workbench UI Contract Addendum (`avd-swarm`)

##### A. Deterministic Vendor-Sync & Pin Manifest (`avd-swarm`)

- Bump `contracts/PINS.json` to `avd-assess@v5.10.0` (`56ca0d4a947218eeab4810cdcbcbde55e2d2e821`).
- Deterministically vendor `avd-ops/scripts/sizing_cost_engine/*.py`, `data/pricing/retail-catalog.snapshot.json`, and `data/pricing/retail-catalog.lock.json` under `mcp_server/avd_swarm_mcp/vendor/sizing_engine/` alongside a SHA-256 manifest (`sizing-engine-manifest.json` pinned to a 40-char `avd-ops` commit SHA) verified offline in CI (`--verify`, matching `buddy/vendor_sync.py --verify`).
- Every server-side invocation verifies `retail-catalog.lock.json` `rawLfSha256` against raw LF bytes **before `JSON.parse()`** and enforces injectable UTC clock checks (`age_days < 0` fails closed; `age_days > snapshotWarnDays` sets `sourceStatus: "stale-price-snapshot"` and fails pricing guards closed).

##### B. Artifact Schema (`contracts/artifacts/workload-placement.v1.schema.json` + `envelope.v1.schema.json`)

- Add `"workload-placement/v1"` to `envelope.v1.schema.json` `schemaVersion` enum (`10 -> 11` payload schemas; `7 -> 8` shared ADR 0055 Artifacts).
- Strict `additionalProperties: false` across structured objects; envelope enforces `layer: 0`, `tokenCost: 0`, `redacted: true`, `_untrusted: true`.
- Unconditional `EgressChokepoint.filter_and_scrub()` + `apply_f4_guard()` runs before returning any payload (treating producer `redacted` flags as advisory only).
- Minimal payload skeleton:

```json
{
  "mode": "intake",
  "sourceStatus": "ok",
  "sourceWarnings": [],
  "targetFocus": "all",
  "plan": {
    "schema": "avd-workload-plan/v1",
    "exportMode": "public-redacted",
    "exportable": true,
    "customOverridesApplied": false,
    "hasSuppressedSmallCohorts": false,
    "pricingCatalogSha256": "sha256:<64-lowercase-hex>",
    "pricedAtUtc": "2026-12-28T00:00:00Z",
    "stalePriceSnapshot": false,
    "tcoDisclosure": {
      "survivingCohortsOnly": true,
      "forStandingScope": "landing-zone-estate",
      "ceilingGateSeparate": true
    },
    "cohorts": [],
    "estateSummary": {
      "pricedCompleteTotalUsd": 0.00,
      "partialSubtotalUsd": 0.00,
      "unpricedCohortCount": 0,
      "forStandingLandingZoneMonthlyUsd": 0.00,
      "hasQuoteRequiredTargets": false,
      "hasUnknownMeters": false
    }
  },
  "uxGateSummary": {
    "blockedCohortCount": 0,
    "reasons": []
  },
  "riTrapCohorts": [],
  "aiBudgetNote": null
}
```

- `mode`: `"intake" | "estate" | "demo"`.
- `sourceStatus`: `"ok" | "missing-estate-telemetry" | "stale-price-snapshot"`; `sourceWarnings[]` carries simultaneous non-fatal warnings (e.g., `["missing-estate-telemetry", "stale-price-snapshot"]`). Clock skew (`age_days < 0`) fails closed immediately with HTTP `503` (MCP `-32001`).
- `targetFocus`: `"all" | "rightsize" | "cost" | "place"`.
- `plan`: redacted `avd-workload-plan/v1` with `exportMode: "public-redacted"`, `exportable: true`, `customOverridesApplied: false`, `hasSuppressedSmallCohorts`, `cohorts[]` with `userCount >= 10` post-complementary-suppression, and `estateSummary` keeping Layer C `forStandingLandingZoneMonthlyUsd` strictly separate from per-pool primary sort.
- `aiBudgetNote`: optional single-line string populated on `/cost` pointing to `/budget` (null otherwise).

##### C. `avd_workload_model` MCP Tool Contract (`mcp_server/avd_swarm_mcp/tools.py`, `http_server.py`, `confinement.py`)

- **Registration (`MCP-13`):** 12th tool in `FROZEN_TOOL_ALLOWLIST` (`TOOL_SPECS`, assigned requirement ID **`MCP-13`** since `MCP-01..MCP-12` are already allocated in `avd-swarm/docs/mcp-server-spec.md`), L0 `category: "read"`, `sideEffects: "none"`, `readOnlyHint: true`, **`approvable: false` unconditionally**, `_meta["io.avd-ops/readOnly"]["hasApproveButton"] = False`, returning `workload-placement/v1`.
- **OAuth 2.1, JWT, egress & kill-switch matrix (matching `http_server.py` and `kill_switch.py`; `Mcp.Tools.ReadOnly` does not exist in `avd-swarm`):**
  - **JWT & caller identity:** Validate exact `aud` (`api://<swarm-mcp-app-id>`, RFC 8707 resource indicator), enforce positive `azp`/`appid` allowlist, derive `isHarness` strictly from server-verified JWT `azp`/`appid`/app-role claims (never caller headers or input flags; fail closed if ambiguous), forbid token passthrough to downstream APIs, exclude `avd-security-canary=true` resources at the tool layer, and maintain Phase A `--egress-mode redacted` parity.
  - **Allowed scopes:** `{Mcp.Tools.Harness.Read, Mcp.Tools.ReadWrite}` (`isHarness` presenting `Mcp.Tools.ReadWrite` -> `403 harness-scope-escalation`; `Mcp.Tools.Harness.Propose` is excluded on L0 read-only `avd_workload_model`, matching ADR 0055 and ADR 0074).
  - **Server-enforced export policy:** Assert and reject any non-exportable input (`exportable is not True`, `exportMode != "public-redacted"`, `customOverridesApplied is not False`, or `pricingBasis == "local-override"`) **before** stamping output flags (`exportMode: "public-redacted"`, `exportable: true`, `customOverridesApplied: false`) — never launder local-only inputs.
  - `halt-all` or `switch_unreadable` -> HTTP `503` (stdio `-32001`).
  - `halt-agents` -> stdio `-32001`; HTTP `isHarness` -> `403 halt-agents-harness-blocked`; human browser L0 reads remain open.
  - `halt-actions` -> remains allowed (L0 read).
  - Spoofed `requestedBy` in inputs -> rejected (`400 spoofed-requested-by` / `FORBIDDEN_INPUT_KEYS`); server stamps `requestedBy := token.oid`.
  - MCP `2026-07-28` envelope stamps `resultType: "complete"`, `cacheScope: "private"`, `ttlMs: 0`.
- **Input schema (`additionalProperties: false`, required `mode` in `["intake", "estate"]`):**
  - `mode: "intake"` (Tier 1 structured parameters): required `cloudEnvironment` (`commercial|gcc|gcch|dod|ussec|usnat`), `region` (`^[a-z0-9]{2,32}$`), `cohorts` (`minItems: 1`, `maxItems: 10`; each object `additionalProperties: false` with `personaId` enum of all 7 personas in `use-cases.yaml`, `userCount` integer `10..1000000`, `peakConcurrencyPct` number `0.05..1.0`, optional booleans `needsLocalAdmin`, `strict1to1`, `gpuRequired`, `remoteAppOnly`, `externalUsers`, optional `shiftPattern` enum, optional `hourlyConcurrency` array of 24 finite numbers in `[0, 1]`); optional `forPreset` enum matching §4.3.1, optional `ahubEligibleAttested` boolean (default `false`), optional `targetFocus` (`all|rightsize|cost|place`).
  - `mode: "estate"` (Tier 2 server-confined read): optional `forPreset`, `ahubEligibleAttested` (default `false`), `targetFocus`. Reads only exact fixed filenames (`c11-facts.json`, `c27-measured-usage.json`, `workload-plan.json`) under `vault_dir` via `confinement.read_confined_text()` with symlink/reparse-point refusal and `*override*` blocking (preserving `_RAW_INPUT_PATTERNS` blocking `.zip`, `current-state-package`, `stratusphere-raw`, `c14`, `target-state-manifest`), applies Wave 2 pre-parse bounds (`maxJsonBytes: 524288`, `maxJsonDepth: 12`, duplicate-key & `__proto__`/`constructor`/`prototype`/`PS*` rejection, smuggling-char rejection, `additionalProperties: false`), verifies `planFingerprint` and `pricingCatalogSha256` against `retail-catalog.lock.json` on precomputed plans, enforces `k >= 10` + complementary suppression, and applies positive-equality checks (`exportable is True`, `exportMode == "public-redacted"`, `customOverridesApplied is False`, `pricingBasis != "local-override"`). Fails closed with `sourceStatus: "missing-estate-telemetry"` (no invented numbers) if no confined estate inputs exist.
- **Hard input bans (`FORBIDDEN_INPUT_KEYS` + `additionalProperties: false`):** Reject any key at any nesting depth matching `schema`, `overrides`, `pricingOverrides`, `avd-pricing-overrides/v1`, `vmRates`, `ahbHourly`, `windowsPaygHourly`, `deviceCostUsd`, `accessoriesUsd`, `supportMonthlyUsd`, `refreshMonths`, `diskRates`, `storageRates`, `win365Rates`, `windows365Monthly`, `hybridAndLocal`, `azureLocalPhysicalCoreMonthly`, `azureLocalActiveVcpuMonthly`, `physicalPcBaseline`, `licensingDeltaMonthly`, `exportMode`, `exportable`, `customOverridesApplied`, `pricingBasis`, `seedRef`, `writtenCostEstimateCeiling744Ref`, `vaultDir`, `dir`, `tenantId`, `subscriptionId`, `path`, `filePath`, `file`, `url`, `uri`, `requestedBy`, `catalogPath`, or `lockPath` before serialization or execution.

##### D. Zero-JS MCP App (`ui://avd-workbench/placement`, `mcp_apps.py`)

- 8th `UI_RESOURCE_SPECS` entry (`mimeType: "text/html;profile=mcp-app"`, `_meta.ui.csp = {"connectDomains": [], "resourceDomains": []}`, zero `sandbox` key, all 10 `MCP_APP_CSP` directives verbatim: `default-src 'none'; script-src 'none'; style-src 'none'; ... frame-ancestors 'none'`).
- Pure semantic HTML rendered via `_sanitize_mcp_text()` (NFKC + control/bidi/tag stripping + `html.escape(..., quote=True)`): zero `<script>`, `<style>`, `style=""`, `<form>`, `<foreignObject>`, `on*`, `javascript:`, or `data:` URIs; zero approve buttons; explicit desktop on-disk retention notice.
- Displays summary/catalog-freshness banner, UX-gate status + brownfield deltas, Pareto comparison table (Layer C `FOR` isolated in a separate landing-zone callout), RI-trap warning banner, and `"Why Not"` eliminated targets table with rule IDs and citation IDs.

##### E. 0-Token Slash Commands (`buddy/assistant_router.py` + `buddy/server.py`)

- `/budget`: stance `brief`, tab `posture`, reads `binding_cap_summary()` (replaces `/cost` for AI token spend-cap readout; aligns with `avd_budget_check`).
- `/rightsize`, `/cost`, `/place`: stance `brief`, tab `placement`, Stage 0–1 (0 tokens) setting `targetFocus` (`rightsize` / `cost` / `place`); `/cost` appends a 1-line `aiBudgetNote` footer pointing to `/budget`.
- Intake argument parsing uses bounded deterministic `key=value` tokenization (`<= 1000` chars, strict allowlist of Tier 1 intake keys, rejecting duplicate keys, control/bidi characters, `NaN`/`Infinity`, paths, URLs, and override keys).

##### F. Workbench UI, Tier 0/1/2 Routing & Bundle Budget (`buddy/server.py`, `spikes/s1a/agent_api/`, `buddy/app/`)

- `GET /api/artifacts/workload-placement`:
  - **Tier 0 (`?sim=1` / `sim_mode=True`):** Browser renders local `DEMO_ARTIFACTS.placement` in `fixtures.js`; server `sim_mode` invokes `mcp_core` demo path.
  - **Tier 1 (`buddy/local_bridge.py`):** Loopback `mcp_core` over local confined `vault_dir`.
  - **Tier 2 (hosted ACA, `not sim_mode` and (`agent_api_url` or `runtime_tier == "hosted"` or `require_easy_auth`)):** Enforce Easy Auth/JWT validation (`X-MS-CLIENT-PRINCIPAL`, validating `aud`/`iss`/`tid`/`exp`/`nbf`), scope/RBAC check, and `halt-all`/`switch_unreadable` gating (HTTP `503`) on **both** `buddy/server.py` and `spikes/s1a/agent_api/`. Proxy fail-closed to `agent_api` `GET /api/artifacts/workload-placement` using UAMI Bearer + `AVD_INTERNAL_SIGNING_KEY` HMAC assertion binding `method`, `path`, normalized query string, caller `oid`/`tid`, UTC timestamp/TTL (`<= 60s`), and nonce/replay protection. Enforce an `https://` origin allowlist, TLS verification, bounded timeout (`<= 10s`), and max response-byte cap on `AGENT_API_URL` before validating `schemaVersion == "workload-placement/v1"` + `validate_envelope()`. Emit `Cache-Control: no-store` on **all** responses (`200` and all error statuses). Return HTTP `502` `{"error": "tier2-placement-unavailable"}` on missing `AGENT_API_URL`, upstream non-200/error, or invalid schema — never falling back to demo data or local `mcp_core`.
- **7th right-pane tab (`Placement`)** in `#artifact-pane`: Trusted Types `createElement`/`textContent`-only DOM (zero `innerHTML`, zero inline styles, zero write controls, SHA-384 SRI, `axe-core` WCAG 2.2 AA across `390`/`1023`/`1024`/`1199`/`1200 px`), plus a compact read-only drill-down badge on `mission-overview/v1`.
- **Runtime disable switch & Wave 3 rollback trigger:** Guard the surface with `AVD_WORKLOAD_PLACEMENT=0` (default `'1'`), which disables the `Placement` tab, `/rightsize`/`/cost`/`/place` routing, `avd_workload_model`, and `ui://avd-workbench/placement` without code revert or image rebuild on any CSP, scrubber, schema, or bundle-budget regression.
- **Byte budget:** Keep Placement renderer + `?sim=1` fixture `<= ~3.5 KiB` gz so `zone_b_js <= 60 KiB` (`test_workbench_mission_ui.py`), per-route JS `<= 80 KiB`, and combined `totalPathsGz <= 400 KiB` (`4,317 B` current headroom in `buddy/build_artifacts.py`) all stay green without raising caps. *(Note: ADR 0055/0075 state the initial `80 KB` gz JS / `350 KB` gz total baseline; `avd-swarm`'s stricter `60 KiB` initial JS and `400 KiB` combined `totalPathsGz` multi-route artifact CI checks govern Wave 3 merge.)* Defer Zone A `buddy/app/deploy/` Wave 2 vendor sync to a separate PR.

##### G. Wave 3 Falsifiable Verification Matrix

| Test Category | Deterministic Check / Fixture | Pass Criterion |
| :--- | :--- | :--- |
| **Allowlist & schema counts** | `test_avd_swarm_mcp.py` + `contracts/artifacts/` validation | `FROZEN_TOOL_ALLOWLIST == 12`, `UI_RESOURCE_SPECS == 8`, `envelope.v1.schema.json` `schemaVersion` enum `== 11` |
| **Engine vendor & catalog integrity** | `sizing-engine-manifest` `--verify` + tampered byte / `-1d` / `31d` clock fixtures | Pre-parse `rawLfSha256` rejects tampered bytes; `-1d` fails closed; `31d` sets `sourceStatus: "stale-price-snapshot"` and fails pricing guards closed |
| **Input confinement & ban fuzzing** | `overrides`, `pricingOverrides`, `avd-pricing-overrides/v1`, `path`, `filePath`, `file`, `url`, `uri`, `requestedBy`, `catalogPath`, `lockPath` at nested depths + `.zip`/`c14`/raw-input paths | Rejected before serialization/execution (`FORBIDDEN_INPUT_KEYS` / `400 spoofed-requested-by` / `confinement.py`) |
| **Privacy & local-only rejection** | Cohort `userCount: 8`, complementary single-cell estate, and `exportable: false` / `local-attach` / `customOverridesApplied: true` plan | Suppressed from `cohorts[]`/`estateSummary`; `hasSuppressedSmallCohorts: true`; non-exportable plans rejected |
| **OAuth scopes & kill switches** | `isHarness` + `Mcp.Tools.ReadWrite`; `halt-agents`, `halt-actions`, `halt-all`, unreadable flag | Harness `ReadWrite` -> `403 harness-scope-escalation`; `halt-agents` blocks stdio (`-32001`) & HTTP harness (`403`) while browser L0 reads stay open; `halt-actions` allows L0 read; `halt-all`/unreadable -> `503` |
| **Tier 2 fail-closed proxy** | Missing `AGENT_API_URL`, upstream `500`/timeout, bad `schemaVersion`/envelope | `GET /api/artifacts/workload-placement` returns HTTP `502` `tier2-placement-unavailable` with `Cache-Control: no-store` (zero fallback) |
| **Zero-JS MCP App CSP & XSS** | `ui://avd-workbench/placement` + `<script>`, `style=""`, `<foreignObject>`, `on*`, `javascript:`, `data:` fuzzing | All 10 `MCP_APP_CSP` directives verbatim; zero `<script>`/`<style>`/`<form>`/approve button; desktop retention notice present |
| **0-token slash router** | `/budget`, `/rightsize`, `/cost`, `/place` + invalid `key=value` / path / URL args | `tokenCost == 0`; `/budget` returns AI spend cap; `/rightsize`/`/cost`/`/place` target `placement` tab (`/cost` includes `aiBudgetNote`); banned args rejected |
| **Bundle budget & a11y** | `buddy/build_artifacts.py --verify`, `test_workbench_mission_ui.py`, Playwright + `@axe-core/playwright` | `zone_b_js <= 60 KiB`, per-route JS `<= 80 KiB`, `totalPathsGz <= 400 KiB`; WCAG 2.2 AA clean across `390..1200 px` |

---

## 7. Falsifiable Verification Matrix

| Test Category | Deterministic Check / Fixture | Pass Criterion |
| :--- | :--- | :--- |
| **Single-catalog & retired-snapshot scan** | Explicit scan over `site/deploy/`, `scripts/finops/`, `scripts/interrogation/` + schema validation | Zero ungenerated duplicate rate snapshots; all consumers match `retail-catalog.lock.json` raw-LF SHA-256 pre-parse |
| **Tampered / stale / future catalog** | Mutated byte + injectable clock at `30d`, `31d`, and `-1d` (`age_days < 0`) | Pre-parse SHA-256 rejects tampered bytes across Python/Node/Browser/MCP; `30d` passes, `31d` fails pricing guard to `"unknown"` + warns offline display, `-1d` fails closed |
| **Retail API reservation semantics** | Raw API fixture (`Consumption` + `savingsPlan[]` + `Reservation` w/ `unitOfMeasure == "1 Hour"`) | `convert_reservation_to_hourly` divides upfront total by `8760`/`26280`; SP stays hourly; `NextPageLink` off-host fails refresh |
| **Fail-closed `oneOf` meter schema** | Omitted SP, US Gov W365, and hybrid fee fixtures | Schema rejects `0` substitution; deserializes strictly as `{ "status": "unavailable" | "quote-required" }` |
| **US Gov fail-closed** | `cloudEnvironment: "gcch"` fixture | `sp1y`/`sp3y` == `"unavailable"`, `win365-*` == `"quote-required"`, `ephemeralOsEligible == false`, `flex-shared` eliminated, Secret/TS returns `"not publicly documented — verify with Microsoft account team"` |
| **Override egress & algebraic-recovery guard** | `avd-pricing-overrides/v1` loaded + export invoked | `exportable: false`; `redact_guard.py`, `public-redacted`, and MCP reject `exportable: false`, `customOverridesApplied: true`, `exportMode: "local-attach"`, and `pricingBasis: "local-override"` (shareable outputs must recompute on retail list with `customOverridesApplied: false`, or remain stripped local-only summaries with recomputed/omitted `planFingerprint`) |
| **Privacy `< 10` & complementary suppression** | Cohort `userCount: 8` + single-remaining-cell estate | Suppressed from `cohorts[]`, `estateSummary`, and `planFingerprint`; `hasSuppressedSmallCohorts: true` (no integer count leaked) |
| **Untrusted JSON & Markdown import** | Oversized (`> 512 KB`), deep (`> 12`), `__proto__`/`PS*`, forged ceiling, raw HTML | Rejected before mutation; Step 2 ceiling recomputed from verified catalog; Markdown emits zero raw HTML/images |
| **UX-gated brownfield block (`C1`)** | Hot logon (`58s`, CPU `22%`) + **low per-user p99 (`2 GiB`) / high session count saturating RAM (`95%`)** | Both return `uxGateBlocked: true` (`logon-hot`, `memory-tight`); remediation action still emitted |
| **True peak storm IOPS (`G1`) & `1.25x` packing (`G7`)** | `steady: 4`, `storm: 200` IOPS + profile sizing | Tier & `storage-storm-clip` gate bind on `ceil(peak_concurrent * 200 * storm_arrival_factor)` (default `1.0`, not blend); `required_gib` applies `1.25x` once (not `1.5625x`) |
| **Weekend floor, non-AHUB & RI trap** | `180` active hrs/mo + `22` biz days w/ `minActiveHosts: 2` + no AHUB attestation | All `730` calendar hrs accounted for; defaults to `windowsPaygHourly`; `riTrapDetected: true`; partial-commitment row emitted |
| **744-hr lab ceiling intact** | Run `estimateCost()` alongside `buildCostComparison()` | `written-cost-estimate/v2` preserves `horizonDays`/`horizonHours`/`744 * hosts`/unknown-ceiling blocking unchanged |
| **Azure Local EOS & Hybrid rules** | `azure-local` `23H2` build + `avd-hybrid` Win11 multi-session | `23H2` (EOS Apr 2026) and pre-N-6 builds eliminated; `avd-hybrid` blocks client multi-session & flags ADR 0069 §4 residuals |
| **Quote-required & zero-priced fallbacks** | GCCH Personal cohort + all-unpriced enclave fixture | Primary stays priced AVD (or `null` / `"quote-required-only"` when none priced); W365 shows native-unit break-even |
| **Python/JS/PowerShell parity & `file://`** | `workload-conformance-transcripts.json` + `ConvertFrom-AvdIntakeToDeployConfig.ps1` + `Export-AvdInsightsUsage.ps1` | Identical **`$0.00` exact** `round_half_away_from_zero` / NFC / JCS `planFingerprint`, percentiles, eliminated targets, hosts, and TCO for fingerprinted fields; classic-script `file://` `.zip` passes offline via pure-JS SHA-256 |
| **Dev Box / Classic exclusion** | Target enumeration test | Neither `dev-box` nor `avd-classic` ever appears as a valid target; `avd-classic` accepted as `C28` source |

---

## 8. Prior Art and Upstream Validation

- **Checked:** 2026-12-28 | **Surface:** Workload assessment, rightsizing, full-stack TCO/FinOps modeling, and EUC target placement across Design Engine, `migration-factory`, AVD Workbench, and `avd-swarm-mcp`.
- Full card, license audit, live Microsoft Learn rules, and excluded non-OSI repositories are recorded in [docs/knowledge/sources/workload-assessment-cost-modeling-prior-art.md](knowledge/sources/workload-assessment-cost-modeling-prior-art.md) and root `credits.json`.
- **Adopted conceptually (zero copied code):** `microsoft/finops-toolkit` (MIT), `microsoft/capacity-toolkit` (MIT), `Azure/azure-migrate-explore` (MIT), `zhshah/AVD-Solution-Sizer` (MIT, ADR 0072), `microsoft/Windows365-PSScripts` (MIT). **Watched:** `infracost/infracost` (Apache-2.0). **Excluded (non-OSI):** `raandree/AvdFlightDeck`, `Shabeer1024/deskmedic-avd-agent-src`.
- **Re-check Trigger:** GA of a Microsoft-native unified AVD + Windows 365 sizer/placement CLI, an Azure Retail Prices API schema bump, or `> 30` days elapsed alongside a new UI/MCP surface.
