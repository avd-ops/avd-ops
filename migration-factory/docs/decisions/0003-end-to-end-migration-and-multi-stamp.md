# 0003. End-to-end migration automation: two-layer split, multi-stamp sharding, and configurable wave solver

- **Status:** Accepted (Nick, 2026-10-27)
- **Context:** The seed spec (`docs/spec.md`, 2026-10-21) stopped at a single-pool pseudonymous C14 manifest and left re-identification, multi-pool/multi-subscription scaling, FSLogix profile cutover, wave execution, and non-AVD source inventory outside the repo. Meanwhile, `avd-current-state` added rebuild fidelity (`rebuild/` and `rebuild-map.json`) plus assessment review and remediation plans (`C23`, `C24`), and `avd-landing-zone` expanded `bicep/main.bicep` to support multiple workspaces, Pooled and Personal host pools, Desktop and RemoteApp application groups, HubPeered networking, and AVD Private Link. To automate `current state -> target state` migrations for any environment size while keeping this repository private and built to be opened later, we need clear architectural boundaries.

## Decisions

### 1. Two-layer split inside `avd-migration-factory`
- **Layer A — Pseudonymous Core Engine (`src/avdmf/core/`):** Strictly pseudonymous, offline, and built to be opened. It never sees a user, machine, tenant, subscription, VNet, or group name or ID. It joins pseudonymous inputs (`C11`, `C21`, `C24`, `C19`, `use-cases.yaml`, `source-inventory/v1`, `measured-usage/v1`), runs the decision-quality gate, classifies pools (`in-place-upgrade` vs. `side-by-side-migrate`), shards estates of any size into multi-stamp `C14` manifests, solves migration waves, and evaluates before/after parity (`C4`, `C12`).
- **Layer B — Local Operator Binder & Migration Factory Portal (`src/avdmf/binder/` and `site/portal/`):** Runs on the operator's machine or Azure Cloud Shell alongside the customer's private vault (`rebuild/rebuild-map.json`, `estate.key`, local source identity map). It binds the approved pseudonymous `C14` manifest and `wave-plan.json` to real Azure subscriptions, VNets, storage accounts, and Entra security groups to emit complete `.bicepparam` files per stamp, profile migration scripts, wave cutover/rollback scripts, and `C17` run records. Real names stay in the operator's local vault and never enter git.

### 2. Source environments and three input fidelity tiers
- **Supported sources:** Brownfield AVD, on-premises Remote Desktop Services (RDS), and another VDI platform (desktops and published applications). Physical PC estates are out of scope for the automated cutover loop.
- **Three telemetry tiers:**
  1. **Tier 1 (Config & assessment only):** `C11` / `source-inventory/v1` + `C19` intake + `C21`/`C24` findings, using `avd-assess` baselines and `use-cases.yaml` priors at `low` to `medium` confidence.
  2. **Tier 2 (Native Azure telemetry):** Tier 1 plus an AVD Insights / Log Analytics KQL exporter (`Export-AvdInsightsUsage.ps1`) that writes `measured-usage/v1` directly from `WVDConnections`, `WVDCheckpoints`, and `Perf`.
  3. **Tier 3 (External telemetry):** Tier 1 plus `measured-usage/v1` from an external producer (such as Liquidware Stratusphere UX or a VDI telemetry exporter), supporting full in-guest app fingerprinting and `high` confidence across all decisions.

### 3. Scaling to any environment size via multi-stamp sharding
- `avd-landing-zone` deploys one landing zone per subscription. To scale from 50 to 50,000+ users, the design stage shards workloads across **subscription stamps (`stamps[]`)**, **host pools (`tp-NN`)**, and **Premium Azure Files profile storage accounts (`st-NN`)** bounded by region, blast-radius cap, subscription vCPU/VM ceilings, and Azure Files share capacity and peak IOPS ceilings.
- Each stamp renders to one complete multi-workspace, multi-pool `.bicepparam` file targeting `avd-landing-zone/bicep/main.bicep`.
- Brownfield AVD pools that already match the target identity lane, region, and landing-zone layout are classified as **`in-place-upgrade`** (Bicep parameter update + blue/green host rotation via `Invoke-AvdHostRotation.ps1`); all other brownfield AVD, RDS, and VDI pools route to **`side-by-side-migrate`**.

### 4. Three rule-driven profile migration paths
Per persona and wave, the profile engine selects one of three automated paths across the AD DS SID to Entra Kerberos boundary:
1. **Path 1 — Fresh profile + OneDrive Known Folder Move (KFM):** Default when KFM is active or local profile state is negligible.
2. **Path 2 — AzCopy pre-stage + cutover delta sync with SID/ACL guard:** Selected when source profiles are FSLogix VHD(X) and users are hybrid Entra ID synced (`onPremisesSecurityIdentifier` preserved) with Entra Kerberos (`AADKERB`).
3. **Path 3 — Profile transformation / Liquidware ProfileUnity bridge:** Selected when migrating from RDS User Profile Disks (UPD), roaming profiles, third-party VDI profile containers, or across a SID change (AD DS to cloud-only Entra ID).

### 5. User-selectable wave solver constraints
- Rather than forcing all wave constraints as hard rules, the Wave Solver (`avdmf waves`) exposes four independently selectable factors—`affinity` (app/department/share affinity graph), `bandwidth` (profile delta-sync volume vs. maintenance window hours), `capacity` (help-desk and change-window caps), and `stamp-ready` (target stamp preflight, quota, and post-deployment validation gate).
- The operator sets each factor to **`enforce`** (hard bound), **`warn`** (advisory check), or **`off`** via CLI flags, `overrides.json`, or the Migration Factory Portal.

### 6. Private incubation of new schemas and renderers
- While `avd-migration-factory` remains private, zero mentions or factory-specific changes are placed into the public repos (`avd-ops`, `avd-second-brain`, `avd-assess`, `avd-current-state`, `avd-landing-zone`).
- New and extended contracts (`measured-usage/v1`, `source-inventory/v1`, multi-stamp `target-state` v1.1 extension, `wave-plan/v1`) and the multi-pool `.bicepparam` renderer are incubated inside `contracts/incubating/` and `src/avdmf/renderers/` using the foundation's JSON Schema 2020-12 conventions so they can be upstreamed later without rewriting.
