# Brownfield and multi-vendor landing-zone specification (`avd-landing-zone`)

Status: draft (2026-12-10, red-team hardened; implementation gated behind [Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) Half A under [Decision 0036](knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md)).

> Personal project, not for production, as is, not affiliated with the author's employer, Liquidware, ServiceNow or Microsoft.

This specification defines the post-Half-A changes in `avd-landing-zone` (`bicep/`, `scripts/deploy/`, `scripts/ops/`, `site/portal/`, `docs/design-decisions.md`, and `docs/out-of-scope.md`) so it can safely attach to existing Azure environments, support AD DS / Hybrid Entra ID in brownfield modes alongside `avd-hcl`, and provide a modular Azure substrate for third-party VDI/AVD control planes and benchmarks (Citrix, Nerdio, Omnissa, Login VSI / Login Enterprise, Parallels, and released Liquidware tools).

---

## 1. Non-negotiable invariants

1. **All safety and spend gates remain binding.**
   Pre-approved spend estimates (`go batch <id> $<total>` covering fixed/stepped meters such as 100 GiB Premium Files minimums, NAT Gateway hourly/GB, Private Link, App Service Plans, and existing Log Analytics ingestion caps), RG/resource-level auto-shutdown & TTL tags (even when `deploySessionHosts = false`), and data preservation (`never-delete-the-last-copy`) apply to every deployment mode. Automated `-DiscardLastCopy`, Entra/AD DS object deletions, and Recovery Services Vault / Key Vault soft-delete purges remain **strictly prohibited** in `brownfield-attach`, `foundation-only`, and non-sandbox RGs (scoped solely to tagged ephemeral synthetic sandboxes per `research-design.md`).
2. **Zero secrets in templates, `.bicepparam`, portal state, or logs; dedicated Key Vault isolation.**
   Credentials required for AD DS domain join use a symbolic `existing` Key Vault reference (`vault.getSecret(secretName, secretVersion)`) in a dedicated `avdlz`-managed vault (never enabling `enabledForTemplateDeployment: true` on shared customer vaults, and never passing plaintext in parameters, `localStorage`, or `report.js`), paired with a dedicated AD DS domain-join service account scoped strictly to Computer Create/Delete on `domainJoinOuPath`.
3. **Least-privilege brownfield RBAC & OIDC isolation.**
   `brownfield-attach` and `foundation-only` require a scoped RBAC profile (RG-scoped `Contributor` plus ABAC-constrained `Role Based Access Control Administrator`, excluding subscription-wide `Owner`, `User Access Administrator`, and `Policy Contributor`), separate brownfield CI OIDC subjects, and forbid overwriting existing subnet delegations, `networkAcls`, diagnostics, or pre-existing RBAC assignments.
4. **Zero vendor software bundling, clean `avd-hcl` partition, and `H1.2` manifest preservation.**
   `avd-landing-zone` remains Bicep and PowerShell (`lanes.yml` keeps Terraform/Packer in `avd-hcl`). Third-party brokers, agents, and benchmark appliances are never bundled or downloaded; complex multi-plane AD DS DC provisioning stays in enterprise `avd-hcl`, and default `greenfield` mode preserves exact `H1.2` 55-parameter `rebuild/lz-parameters.json` parity.
5. **Mandatory Deployment Stacks & non-destructive teardown.**
   `brownfield-attach` and `foundation-only` mandate Azure Deployment Stacks (`az stack sub`/`group` with `--action-on-unmanage detachAll` and `--deny-settings-mode denyWriteAndDelete`), paired with ARM deployment-operation rollback tracking for pre-stack failures and non-destructive detach cleanup for untaggable child resources (`roleAssignments`, `diagnosticSettings`, `subnets`). Teardown **never** deletes pre-existing customer RGs, VNets, subnets, storage accounts, Key Vaults (`existingKeyVaultId`), LAW, or vendor-managed assets.

---

## 2. Current blockers in `avd-landing-zone`

1. **Greenfield subscription-only topology (`bicep/main.bicep`):** Unconditionally creates all lifecycle resource groups (`network`, `management`, `storage`, `avd`, `hosts`, plus optional `jumpbox` and `portal`), a new spoke VNet (`spokeAddressPrefix`), new Key Vault, Log Analytics workspace, and FSLogix storage account.
2. **Entra ID + Intune + Entra Kerberos exclusivity (`docs/design-decisions.md`):** Session hosts require `AADLoginForWindows`; FSLogix storage enforces `CloudKerberosTicketRetrievalEnabled` with shared keys disabled and no AD DS / Entra DS support.
3. **Always-deploys native AVD control plane & hosts:** `controlPlane.bicep` and `sessionHosts.bicep` are always part of the root deployment graph (even `sessionHostCount = 0` still creates a native AVD host pool, workspace, and app group).
4. **Lane & documentation walls (`docs/out-of-scope.md`, `.github/copilot-instructions.md`):** Explicitly mark brownfield, AD DS, and vendor coexistence out of scope.

---

## 3. Target design

### 3.1 Deployment scope modes (`deploymentMode`)

Add `deploymentMode` to `bicep/main.bicep` and `deploy.sh` (`--mode`):

- **`greenfield` (default, backward-compatible):** Current behavior—creates all lifecycle resource groups, VNet, storage, Key Vault, monitoring, AVD control plane, and session hosts.
- **`brownfield-attach`:** Accepts existing resource identifiers and deploys only missing or opted-in components:
  - `existingResourceGroupNames` (per lifecycle role: `network`, `management`, `storage`, `avd`, `hosts`)
  - `existingSubnetId` (session host subnet) and optional `existingPrivateEndpointSubnetId`
  - `existingLogAnalyticsWorkspaceId`, `existingKeyVaultId`, `existingStorageAccountId`
  - Skips creating VNet/NSG/UDR/NAT resources when `existingSubnetId` is supplied, and attaches Private Endpoints / RBAC / diagnostics only where opted in.
- **`foundation-only` (vendor-overlay substrate):** Deploys or attaches governance, networking, Key Vault, Log Analytics, image gallery/build subnets, and optional profile storage, while **omitting** `Microsoft.DesktopVirtualization/*` control-plane and session-host modules (`deployAvdControlPlane = false`, `deploySessionHosts = false`) for external brokers (Citrix DaaS, Omnissa Horizon, Parallels RAS) or external AVD managers (Nerdio Manager). Requires explicit standing-meter ceilings and RG/resource-level TTL enforcement independent of session hosts, plus Marketplace SaaS non-auto-cancellation warnings.

### 3.2 Identity & domain-join modes (`identityJoinMode`)

Add `identityJoinMode` to `bicep/main.bicep` and `sessionHosts.bicep`:

- **`entra-id` (default):** Existing `AADLoginForWindows` + optional Intune (`enrollInIntune`) + Entra Kerberos FSLogix storage.
- **`adds` (Active Directory Domain Services — `brownfield-attach` / `foundation-only` only):**
  - Disallowed with `greenfield` (enterprise AD DS DC topology belongs in `avd-hcl` or a separately pre-staged lab fixture so `H1.6` $\le 60$ min RTO and `$0/mo` idle lab bounds hold).
  - Configures `JsonADDomainExtension` using `domainJoinFqdn`, `domainJoinOuPath`, and a symbolic `existing` Key Vault reference (`avdlzKeyVaultName`, `domainJoinUserSecretName`, `domainJoinPasswordSecretName`) resolved via Bicep `vault.getSecret(...)`—never plaintext or runtime URI strings.
  - Requires explicit DNS (`dnsServers` or pre-configured custom DNS on `existingSubnetId`), disables Entra-only `AADLoginForWindows` / Entra Kerberos assumptions, and supports AD-joined / SMB-Kerberos FSLogix storage (reusing `localSmbProfilePath` from `Decision 0023` rather than duplicating path names).
- **`hybrid-entra` (`brownfield-attach` / `foundation-only`):** AD DS join (`JsonADDomainExtension`) plus Entra hybrid-join readiness checks (SCP / Entra Connect sync prerequisite documented in preflight, no Entra-join extension).

### 3.3 Vendor coexistence & handoff contracts (`azure-outputs.json` vs `C14`)

1. **Mandatory Deployment Stacks & ownership boundaries:**
   Every brownfield or overlay deployment runs inside an Azure Deployment Stack (`--action-on-unmanage detachAll` and `--deny-settings-mode denyWriteAndDelete`), supplemented by `avdlz-managed: true` + `avdlz-deployment: <name>` tags on taggable resources and tracked ARM deployment operations for pre-stack failures.
2. **Strict separation from `C14` (`avd-target-state/v1`):**
   Keep private run-record `azure-outputs.json` strictly separate from input contract `C14` (raw ARM resource IDs embed subscription IDs and remain inside private run records). Only optional redacted handoff summaries (HMAC/pseudonyms, capability flags, non-identifying subnet roles) may leave the private run store:
   - **External AVD managers (e.g., Nerdio Manager):** Optional App Service VNet-integration subnet (`Microsoft.Web/serverFarms` delegation verified exclusive) + explicit minimal RG-scoped roles (`Desktop Virtualization Contributor` + `Virtual Machine Contributor`, zero role-assignment writes) without duplicating vendor installation or linking external automation repos ([Decision 0003](knowledge/decisions/0003-the-family-ends-at-its-contracts.md)).
   - **Citrix DaaS / Omnissa Horizon / Parallels RAS:** Optional `connectorSubnetPrefix` (or `existingConnectorSubnetId`) and NSG baseline hook for Cloud Connectors / Horizon Edge / RAS Gateways in `foundation-only` mode.
   - **Login VSI / Login Enterprise:** Optional isolated `benchmarkLauncherSubnetPrefix` (or existing subnet) + clean telemetry workspace handoff so load generators target pools without modifying session-host templates.

### 3.4 Preflight, portal, and teardown updates

1. **`Test-AvdLandingZoneReadiness.ps1`:**
   - Branch preflight and post-deployment checks on `deploymentMode` and `identityJoinMode`:
     - Always verify regional VM SKU availability and `2x` vCPU quota headroom (`research-design.md` §5).
     - In `brownfield-attach`, verify existing resource existence, region match, subnet free IP capacity, exclusive `Microsoft.Web/serverFarms` delegation + App Service Plan SKU (when enabled), `existingStorageAccountId` SKU (`FileStorage` vs `StorageV2`) / 100 GiB / Kerberos compatibility, `PrivateEndpointNetworkPolicies` + Private DNS Zone ownership, `existingLogAnalyticsWorkspaceId` daily cap warning, and least-privilege RBAC.
     - In `adds` / `hybrid-entra`, validate VNet/NIC custom DNS servers, metadata-only Key Vault secret existence (`Test-AvdKeyVaultSecretMetadata`) without reading secret values, and skip Entra Kerberos / `AADLoginForWindows` checks.
     - In `foundation-only`, validate substrate readiness without requiring `Microsoft.DesktopVirtualization` host-pool inputs.
2. **Deployment portal (`site/portal/`):**
   - Add `deploymentMode` (`greenfield`, `brownfield-attach`, `foundation-only`) and `identityJoinMode` (`entra-id`, `adds`, `hybrid-entra`) selectors in `portal-core.js` with strict allowlist `arg()`/`check()`/`psQuote` guards (plus negative crafted-paste injection tests) for LDAP DNs, FQDNs, `localSmbProfilePath`, and Key Vault names.
   - Disable `localStorage` persistence for brownfield/AD DS customer identifiers, and expand `site/portal/report.js` + `fixtures/pii-sample.txt` to scrub AD DS domain FQDNs, OU DNs, SMB UNC paths, usernames, Key Vault references, and brownfield resource IDs.
3. **Safe teardown (`Remove-AvdDemo.ps1` / `deploy.sh --teardown`):**
   - In `brownfield-attach` or `foundation-only` modes, execute teardown strictly via the Deployment Stack (`az stack sub/group delete --action-on-unmanage detachAll`), run a pre-teardown check for vendor-created resources blocking subnet/VNet deletion, detach/delete only stack-tracked untaggable child resources, and **refuse** deleting any pre-existing RG, `existingKeyVaultId`, `existingStorageAccountId`, or automated `-DiscardLastCopy`/soft-delete purges.

---

## 4. Red-team resolutions & implementation prerequisites

1. **Brownfield teardown blast radius (`Resolved`):** Azure Deployment Stacks (`denyWriteAndDelete` + `detachAll`) + pre-stack ARM operation tracking + vendor-subnet blocker checks are mandatory (replacing mutable tag-only deletion).
2. **AD DS Key Vault bootstrap & `greenfield + adds` (`Resolved`):** `adds` is scoped to `brownfield-attach` / `foundation-only` (enterprise DC topology stays in `avd-hcl`), using symbolic `existing` Key Vault references in a dedicated `avdlz`-managed vault and metadata-only preflight checks.
3. **Bicep vs. `avd-hcl` partition (`Resolved`):** `avd-landing-zone` covers brownfield subnet/LAW/KV attachment, `foundation-only` overlays, and `adds`/`hybrid-entra` domain-join hooks in Bicep; full greenfield AD DS DC and multi-cloud/enterprise compositions remain in `avd-hcl` (Terraform).
4. **Offline mock & Half A gate (`Remaining pre-implementation`):** Wait for Decision `0034` Half A core proof runs (`A0`–`A2`) before coding; add `AzMock.psm1` ARM/Deployment Stack fakes, portal paste-injection tests, and `SandboxRuns.Tests.ps1` batch cost hashes with every implementation PR.
