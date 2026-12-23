# FederalAVD paste-back deployment stepper specification

> **Community research project. Use at your own risk. No warranty.** Built on my own time for research and learning, not affiliated with, endorsed by, or supported by my employer or Microsoft. Do not run in production or against tenants that matter without testing in a dedicated lab subscription first. **Contributions and forks are welcome and encouraged**—see the [contribution guide](../site/index.html#contribute).

Status: proposed (`2026-12-23`, Round 1 red-team fixes applied), companion to [ADR 0064](knowledge/decisions/0064-federalavd-paste-back-deploy-stepper.md).

This specification defines the standalone, zero-credential, zero-network `Azure/FederalAVD` paste-back deployment stepper to be built in `avd-ops` (`site/deploy/`) on the shared Portal Engine (`pe-v1.2.0`), then folded into AVD Workbench (`deploy-blueprint/v1`, [ADR 0055](knowledge/decisions/0055-avd-workbench-single-pane-of-glass.md)) at Phase 3.

---

## 1. Scope, non-goals, and contract boundaries

### In scope (v1)

Three subscription-scoped `Azure/FederalAVD` deployment paths plus post-deploy handoff and multi-RG lab teardown:

1. **PoC Fast-Path:** `deployments/hostpoolPoc/hostpoolPoc.json` for disposable lab evaluation.
2. **Standard Host Pool:** `deployments/hostpools/hostpool.json` (Azure Commercial and Azure US Government; new `deployments/networking/networking.json` or existing VNet; optional `deployments/sharedServices/sharedServices.json`; marketplace or existing Compute Gallery image).
3. **Automated Host Pool:** `deployments/automatedHostPools/automatedHostPool.json` (Azure Commercial pooled only; uses AVD's preview managed host-pool API).
4. **Post-deploy loop:** Access verification guidance, `federalavd-handoff/v1` JSON export (separate local-attach and public-redacted modes), and next-step command blocks for optional `avd-landing-zone/planes/` overlays, `avd-current-state` baseline documentation, and non-production `avd-benchmark` `ExternalAttach`.

### Out of scope (deferred to v2 or excluded)

- Image Management, Image Build (custom image baking), Secret / Top Secret air-gapped transfer packages, and most standalone add-ons (deferred to v2).
- Browser authentication, Entra app registrations, tokens in browser storage, or direct Azure/ARM API calls (`connect-src 'none'`).
- Runtime fetches to `Azure/FederalAVD` or any other repository ([ADR 0003](knowledge/decisions/0003-the-family-ends-at-its-contracts.md)).
- Any new feature work inside maintenance-mode `avd-landing-zone/site/portal/` ([ADR 0053](knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md)).

---

## 2. Wizard steps, path matrix, and state machine

The stepper uses the shared Design System wizard layout (left step rail grouped by phase, one active screen at a time, bottom-line verdict first with detail behind `details.more`, and Settings / Report-a-problem sheets).

### Per-path capability matrix

| Capability | PoC Fast-Path (`poc`) | Standard Host Pool (`standard`) | Automated Host Pool (`automated`) |
| --- | --- | --- | --- |
| Clouds | `commercial`, `usgov` | `commercial`, `usgov` | `commercial` only (pooled only) |
| Networking (Step 3) | Built-in NAT VNet (skipped) | New `networking.json` or existing VNet | New `networking.json` or existing VNet |
| Shared Services (Step 4) | Built-in (skipped) | Optional standalone `sharedServices.json` | Optional standalone `sharedServices.json`; if skipped, requires an existing `logAnalyticsWorkspaceResourceId` input (or sets monitoring disabled) |
| Image source | Curated marketplace default | Marketplace or existing Compute Gallery | Marketplace or existing Compute Gallery |
| Lab KV purge protection | Disabled via template/lab convention where supported | Override `keyVaultEnablePurgeProtection: false` for lab runs | Override `keyVaultEnablePurgeProtection: false` for lab runs |
| Disk key management default | Platform-managed | `PlatformManaged` (default) | **`CustomerManagedHSM` (upstream default!)** — wizard forces explicit opt-down to `PlatformManaged` for labs unless operator confirms HSM pool cost |

### Steps

| Step | Phase | Purpose | Output / transition |
| --- | --- | --- | --- |
| **0. Intake (optional)** | Plan | Start blank or import local JSON (`avd-assess` [ADR 0062](knowledge/decisions/0062-deterministic-design-interrogation-engine.md) interrogation bundle / `C19` intake or `C11` brownfield facts) | Pre-populates cloud, identity, VNet reuse, and sizing hints; validated against allowlists and prototype-key guards |
| **1. Path, cloud, identity, VNet** | Plan | Choose `poc`, `standard`, or `automated`; cloud; identity model; new vs. existing VNet (marks pre-existing RGs/VNets as `referenced-not-owned`); marketplace vs. existing Compute Gallery image | Enforces the path capability matrix above and determines whether Steps 3 and 4 run |
| **2. Sizing, spend gate & preflight** | Plan | Configure curated parameters, inspect **active + standing + usage** cost estimate (pinned retail snapshots with `pricedAtUtc`/TTL and fail-closed `unknown` handling), check subscription/RG budget and auto-shutdown or `teardownDeadlineUtc`, and run Cloud Shell preflight (Az context, cloud, RPs, **summed multi-family vCPU quota** including `hostpoolPoc` 2-host FSLogix multiplier, concurrent `deploymentHelper` VMs `Standard_B2s`/`Standard_D2ads_v5`, and surge/`KeepOne` headroom; Public IP, Storage Account, subnet IP, zonal SKU restrictions, Marketplace terms, `C26` `usgov` SKU gates, ANF 4 TiB pool feasibility, and Automated preview RP/SP prerequisites) | Emits `stage: "predeploy"` (`ready` / `notready`). Separates hard blockers from advisory warnings. **Hard spend-gate acknowledgment required before Steps 3–5 unlock.** |
| **3. Networking (optional)** | Deploy | Skipped for `poc` or existing VNet; deploys `deployments/networking/networking.json` at subscription scope with deterministic deployment/RG naming | Captures `vnetResourceId`, `subnetResourceIds`, and `createdResourceGroups[]` |
| **4. Shared services (optional)** | Deploy | Optional standalone `deployments/sharedServices/sharedServices.json` at subscription scope (workspace, Key Vault, Log Analytics with lab `dailyQuotaGb` cap, DCR/DCE, backup vault) | Captures shared resource IDs and appends `createdResourceGroups[]` |
| **5. Host pool** | Deploy | Deploys `hostpoolPoc.json`, `hostpool.json`, or `automatedHostPool.json` at subscription scope with in-shell `secureString` prompting/Key Vault lookup and **ARM deployment-status resume/re-query block** if Cloud Shell disconnects or hits its 20-minute timeout | Captures normalized resource IDs and `createdResourceGroups[]` (or re-queries ARM on disconnect) |
| **6. Verify & handoff** | Use | Post-deploy access verification reminder (defers browser network probes to `/linecheck/`), exports `federalavd-handoff/v1` JSON (**local-attach** vs. **public-redacted** mode), and prints next-step blocks for `planes/`, `avd-current-state`, and non-production `avd-benchmark` `ExternalAttach` | Saves handoff JSON locally (zero network egress) |
| **7. Lab teardown** | Close | Generates ordered multi-RG / cross-sub cleanup commands scoped strictly to **lab-created RGs** (excluding pre-existing Step 1 VNets/RGs), with `-WhatIf`/confirmation default, plus a post-teardown residual-meter check | Emits `stage: "cleanup"` (`succeeded` / `failed` / `whatif`) |

---

## 3. Inline PowerShell wrapper, `<<<AVDOPS-STATE>>>` contract, and ARM resume

Because `Azure/FederalAVD` is upstream and must not be coupled to `avd-ops`, copied PowerShell blocks require **zero helper-script downloads** and **zero changes to `Azure/FederalAVD`**.

### Wrapper format and echoed-command guard

Each command block runs the operator's `Az` / `Azure/FederalAVD` call inside a short inline PowerShell footer that constructs the sentinel delimiter dynamically so pasting a terminal buffer that includes the echoed command line never collides with `statelines.js`:

```powershell
$sOpen = '<<<' + 'AVDOPS-STATE '; $sClose = ' AVDOPS-STATE>>>'
Write-Output ($sOpen + ($state | ConvertTo-Json -Compress -Depth 6) + $sClose)
```

- **Extraction order:** Always run `statelines.extract(text, 'AVDOPS-STATE', { newlines: ... })` **before** calling `redact.maskSecrets()` (running `maskSecrets()` first can consume trailing JSON braces such as `}` in `redact.js`). Ignore echoed-command `parseError` matches when a valid trailing state line exists.
- **Error matching:** Raw ARM/PowerShell error text fallback lives in a new `site/deploy/deploy-core.js` module (zero dependency on maintenance-mode `avd-landing-zone`'s `portal-core.js`) covering quota, auth, RBAC, soft-deleted Key Vault, invalid subnet CIDR, Marketplace terms, and unregistered preview RPs.
- **ARM disconnect recovery (`stage: "resume"`):** Because Steps 3–5 span multiple resource groups and full deployments can outlast Cloud Shell's 20-minute inactivity timeout, every deploy block uses **deterministic deployment and RG naming** and tags created RGs before Step 5 begins. A companion `Resume / check ARM status` block queries `Get-AzSubscriptionDeployment` and `Get-AzResourceGroup` directly so operators recover completed Step 3/4 RGs and Step 5 outputs even when `<<<AVDOPS-STATE>>>` never printed.

### Envelope fields (`v: 1`) and explicit state transitions

| Field | Values / meaning |
| --- | --- |
| `v` | Schema version (`1`). |
| `stage` | `predeploy`, `networking`, `sharedServices`, `deploy`, `resume`, `cleanup`. |
| `status` | `ready`, `notready`, `started`, `succeeded`, `failed`, `whatif`. |
| `path` | `poc`, `standard`, `automated`. |
| `cloud` | `commercial`, `usgov`. |
| `templateRef` | Observed `Azure/FederalAVD` commit SHA from `git rev-parse HEAD` when `.git` is present, else `unknown` (informational mismatch notice against the snapshot pin; never trusted for command generation). |
| `outputs` | Normalized key/value outputs, `createdResourceGroups[]`, and `subscriptionIds[]` required by downstream steps, Step 7 teardown, and `federalavd-handoff/v1`. |
| `errors`, `warnings` | Array of `{ code, message, remediationHint }` (hard blockers vs. advisories explicitly flagged; redacted before issue reporting). |

**Transition rules:**
- `predeploy` + `ready` (and Step 2 spend-gate acknowledgment) → unlocks Step 3 (`networking`), Step 4 (`sharedServices`), or Step 5 (`deploy`) per the path matrix.
- `predeploy` + `notready` → blocks progression when hard blockers exist; allows explicit override only for advisory warnings.
- `networking` / `sharedServices` / `deploy` + `started` → shows in-progress notice and exposes the `resume` ARM re-query block.
- `networking` / `sharedServices` / `deploy` + `whatif` → stays on the current step and renders the preview summary.
- `networking` / `sharedServices` / `deploy` + `failed` → stays on the current step, keeps any previously created Step 3/4 RGs recorded for Step 7 teardown, and displays raw error guidance + `resume` check.
- `networking` / `sharedServices` / `deploy` + `succeeded` → records `createdResourceGroups[]` and advances to the next active step.
- `resume` → reconciles actual ARM state for Steps 3–5 and jumps to the next incomplete step (or Step 7 if cleaning up).
- `cleanup` + `whatif` / `failed` → stays on Step 7 and prints remaining resources; `cleanup` + `succeeded` → prompts the post-teardown residual-meter check.

### Upstream output key normalization

Verified at `Azure/FederalAVD` commit `83fd7b29e25311a0761f48c06b45209946de55cf` (`2026-12-21`):

| Canonical field | `networking.json` | `sharedServices.json` | `hostpoolPoc.json` | `hostpools/hostpool.json` | `automatedHostPool.json` |
| --- | --- | --- | --- | --- | --- |
| `vnetResourceId` | `vnetResourceId` | — | `virtualNetworkResourceId` | — | — |
| `subnetResourceIds` | `subnetResourceIds` | — | `sessionHostSubnetResourceId` | — | — |
| `hostPoolResourceId` | — | — | `hostPoolResourceId` | `hostPoolResourceId` | `hostPoolResourceId` |
| `workspaceResourceId` | — | `avdWorkspaceResourceId` | `workspaceResourceId` | `workspaceResourceId` | `workspaceResourceId` |
| `hostResourceGroupId` | — | — | `hostResourceGroupId` | `hostResouceGroupId` *(upstream typo)* | `sessionHostResourceGroupId` |
| `logAnalyticsWorkspaceResourceId` | — | `logAnalyticsWorkspaceResourceId` | `logAnalyticsWorkspaceResourceId` | `logAnalyticsWorkspaceResourceId` | *(from Step 4 or existing input)* |
| `fslogixLocalProfileStorageAccountResourceIds` | — | — | `fslogixLocalProfileStorageAccountResourceIds` | `fslogixLocalProfileStorageAccountResourceIds` | `fslogixLocalProfileStorageAccountResourceIds` |
| `createdResourceGroups[]` | `vnet` / DNS RGs | `resourceGroupName`, `monitoringResourceGroupName`, `avdControlPlaneResourceGroupName` | `host` / PoC RGs | `host`, storage, deployment, shared RGs | `sessionHost`, storage, deployment, policy RGs |

### Untrusted-paste and import validation

All pasted text and Step 0 JSON imports are treated as untrusted input ([`docs/portal-engine-spec.md`](portal-engine-spec.md) §8):

- Every value interpolated into a generated command passes through `core.check(value, pattern, name)` and `blocks.arg()` / `blocks.psQuote()` (rejecting control characters, newlines, and untrusted quoting).
- Enforce **prototype-pollution key rejection** (`__proto__`, `constructor`, `prototype`), **file-size limits** (`<= 512 KB`), and **max JSON nesting depth** (`<= 12`) in both Step 0 import parsing and `statelines.extract()`.
- Validate resource IDs, regions, prefixes, and SKUs against strict regex allowlists. Unknown keys inside pasted JSON are dropped.
- Pin URI parameters to `https://` and allowlisted Microsoft/Azure hosts, or exclude URI parameters from the curated v1 schema.
- Repo URL and immutable **40-character commit SHA** (`blocks.isCommit` with length `=== 40`) come strictly from pinned config—never from pasted text or Step 0 imports.
- Render raw ARM/PowerShell error text exclusively via text-only DOM APIs (`textContent` / `createTextNode`), never `innerHTML`.

---

## 4. Subscription-scoped deploys, inert `.parameters.json`, secrets, and schema snapshot

### Verified v1 upstream templates

All five v1 templates deploy at **subscription scope** (`New-AzSubscriptionDeployment`, not `New-AzResourceGroupDeployment`). Inspected at `Azure/FederalAVD` `83fd7b29e25311a0761f48c06b45209946de55cf` (`2026-12-21`):

| Path | Template | Total params | Required (no default) | All `secureString` params (required + conditional) |
| --- | --- | ---: | --- | --- |
| Networking | `deployments/networking/networking.json` | 43 | *(none)* | *(none)* |
| Shared Services | `deployments/sharedServices/sharedServices.json` | 58 | *(none)* | `virtualMachineAdminUserName`, `virtualMachineAdminPassword`, `domainJoinUserPrincipalName`, `domainJoinUserPassword` |
| PoC Fast-Path | `deployments/hostpoolPoc/hostpoolPoc.json` | 17 | `identifier`, `virtualMachineAdminPassword`, `virtualMachineAdminUserName`, `appGroupSecurityGroups`, `virtualMachineNamePrefix` | `virtualMachineAdminUserName`, `virtualMachineAdminPassword` |
| Standard Host Pool | `deployments/hostpools/hostpool.json` | 159 | `identifier`, `identitySolution`, `virtualMachineNamePrefix`, `virtualMachineSubnetResourceId` | `virtualMachineAdminUserName`, `virtualMachineAdminPassword`, `domainJoinUserPrincipalName`, `domainJoinUserPassword` |
| Automated Host Pool | `deployments/automatedHostPools/automatedHostPool.json` | 152 | `identifier`, `location`, `virtualMachineSubnetResourceId`, `identitySolution`, `virtualMachineNamePrefix` | `virtualMachineAdminUserName`, `virtualMachineAdminPassword`, `domainJoinUserPrincipalName`, `domainJoinUserPassword` |

### Inert ARM JSON parameter rules

Matching [ADR 0055](knowledge/decisions/0055-avd-workbench-single-pane-of-glass.md) (`deploy-blueprint/v1`):

- Emit ARM JSON `.parameters.json` files only (never `.bicepparam`).
- Enforce `additionalProperties: false` against the curated step schema (explicitly distinguishing JSON-file parameters from runtime-supplied `secureString` parameters so omitted secrets still validate cleanly).
- Restrict every parameter entry strictly to `{ value }`; reject `$schema` overrides and `reference.keyVault` objects inside `.parameters.json`.
- **Recursively** inspect every string across nested objects and arrays and reject whitespace-trimmed strings starting with `[` (ARM expressions).
- **Cloud Shell mode:** stage `.parameters.json` inline via `blocks.hereString` to a temporary file inside Cloud Shell so every copied block stands alone (`CLAUDE.md` rule). **Local `pwsh 7` mode:** pass `-TemplateParameterFile <path>` strictly by file path (never interpolated JSON CLI args).

### Secret exclusion (`secureString`) and in-shell Key Vault lookup

- **Never collect, store, or emit any `secureString` parameter in browser UI, `sessionStorage`, `localStorage`, or `.parameters.json`.**
- Generated commands detect which `secureString` parameters are active for the chosen path and identity model (`virtualMachineAdmin*` always for `poc`, conditionally for `standard`/`automated`/`sharedServices`; `domainJoin*` for AD DS / Hybrid identity) and supply them strictly in-memory inside the operator's shell via either:
  1. Interactive prompt: `$vmAdminUser = Read-Host -AsSecureString 'VM admin username'` / `$vmAdminPass = Read-Host -AsSecureString 'VM admin password'`
  2. Optional operator-shell Key Vault lookup: `Get-AzKeyVaultSecret -VaultName <vault> -Name <secret> -AsPlainText | ConvertTo-SecureString -AsPlainText -Force` (keeping `reference.keyVault` banned in `.parameters.json` itself).

### Immutable commit pin, schema snapshot, and CI split

- Generated commands check out or invoke `Azure/FederalAVD` at the **exact 40-character commit SHA** recorded in `federalavd-schema-snapshot.json` (never floating `main`).
- `federalavd-schema-snapshot.json` stores parameter names, types (including every `secureString`), defaults, allowed values, billed-default flags, and output keys for the five v1 templates.
- **Deterministic PR CI (offline, ADR 0003 compliant):** Test snapshot extraction and validation strictly against small committed fixtures inside `avd-ops`—no external repo fetch in PR CI.
- **Maintainer-only upstream drift check:** A separate offline script compares `federalavd-schema-snapshot.json` against a local `Azure/FederalAVD` checkout during snapshot-bump PRs to flag renamed parameters, new required fields, newly billed defaults, or upstream typo fixes (such as `hostResouceGroupId`).

---

## 5. Shared Portal Engine reuse, CSP Level 3, storage, and offline archive

- **Engine modules:** Vendor from `site/assets/engine/` (`pe-v1.2.0`): `core.js`, `blocks.js`, `runin.js`, `statelines.js`, and `redact.js`. **Explicitly exclude `probe.js`**—no network checks run inside `/deploy/` (operators use `/linecheck/` separately).
- **HTTP edge headers & CSP Level 3:** Serve with `default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'` plus `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer`:
  - **`avd-ops.app/deploy/`:** emit via `workers/app-router/src/index.mjs` (overriding its default `strict-origin-when-cross-origin` referrer policy for `/deploy/`).
  - **`avd-ops.dev/deploy/`:** emit via Cloudflare Response Header Transform Rules (because `<meta>` CSP ignores `frame-ancestors`).
  - **Trusted Types note:** Omit bare `require-trusted-types-for 'script'` until `site/assets/theme.js` (`wireCustomizer`) drops `innerHTML` or an explicit `trusted-types` policy is declared and tested.
- **Two-stage paste & issue-report redaction:**
  1. Run `statelines.extract()` **before** `maskSecrets()`.
  2. Apply `redact.maskSecrets()` at paste time before displaying raw text on screen.
  3. Before generating any `Report a problem` `issueUrl()` link, run full `redact(text, { level: 'public', known, extraTerms, patterns })`, passing all user-entered and parsed identifiers (`identifier`, `virtualMachineNamePrefix`, resource group, host pool, Key Vault, and storage account names) plus sovereign endpoint patterns (`.core.usgovcloudapi.net`, `.vault.usgovcloudapi.net`, etc.).
- **Shared-origin storage isolation:** Because `avd-ops.app` hosts multiple portals on one origin, keep pasted `AVDOPS-STATE` outputs, Step 0 imports, and resource IDs **in memory or ephemeral `sessionStorage` with an explicit Clear button**—never `localStorage`. Reserve `localStorage` strictly for non-sensitive UI preferences (shell choice, Developer Mode).
- **Public-host warning banner:** Display a persistent `.warn` banner on **all** non-loopback and non-`file:` origins (both `avd-ops.app` and `avd-ops.dev`) advising operators not to paste production IDs on a public host.
- **Offline multi-file static archive:** Distribute the downloadable offline bundle strictly as a **multi-file static archive** (external JS, CSS, fonts, DS 3.1.0 assets, engine modules, and schema snapshot) so `script-src 'self'; style-src 'self'` remains valid without inlining. Do not ship a single-HTML inline bundle.
- **Design system:** Follow Design System 3.1.0 tokens, sentence-case headings/pills, `.warn` and `details.notice`, and Developer Mode (`avd-ops-devmode`) to toggle internal contract codes.

---

## 6. Shell modes, spend gate, cost meters, and multi-RG teardown

### Shell modes (Cloud Shell default via `runin.js`)

- **Default:** Azure **Cloud Shell (`pwsh`)** via `site/assets/engine/runin.js` (`PLACES`: `cloudshell`, `windows`, `macos`; `platformKey`: `cloudshell-pwsh`, `cloudshell-bash`, `windows`, `macos`), matching [ADR 0044](knowledge/decisions/0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md), Guardrail 6, and [ADR 0006](knowledge/decisions/0006-run-anywhere.md).
- **Parity options:** `cloudshell-bash`, `windows` (local `pwsh 7` + `Az`), and `macos` (local `pwsh 7` + `Az`).
- **20-minute timeout advisory:** On Step 5 (`hostpool.json` / `automatedHostPool.json`), display an advisory warning about Cloud Shell's 20-minute inactivity timeout with a one-click switch to local `pwsh 7` (`windows`/`macos`) and the `resume` ARM status check block.

### Step 2 spend gate and template-triggered cost meters

Step 2 derives active compute, fixed standing, and usage-based estimates directly from the selected template's parameter defaults (Commercial and US Gov retail snapshots):

- **Snapshot metadata & fail-closed pricing:** Embed `pricedAtUtc`, `priceTtlMinutes`, `regionScope`, and `priceSource` in the retail snapshot; display snapshot age with a staleness warning; and mark missing, stale, or unsupported `usgov`/SKU rows as **`unknown`** (never silently `$0`).
- **Active compute & standing meters surfaced:**
  - `hostpoolPoc.json`: `deployFSLogixStorage: true` default triggers `2x Standard_D4ads_v5` session hosts (8 vCPUs), `Premium_LRS` OS disks, NAT Gateway + Public IP (`defaultRouting: 'nat'`), and `Standard/Legacy` Azure Files (14-day soft-delete).
  - `automatedHostPool.json`: **`failedSessionHostCleanupPolicy: 'KeepOne'`** (retains failed VMs/disks) and **`keyManagementDisks: 'CustomerManagedHSM'`** (high idle hourly pool cost—forced opt-down prompt for labs), plus `deploymentHelper` VM (`Standard_D2ads_v5`).
  - `hostpools/hostpool.json`: `deploymentHelper` VM (`Standard_B2s` when enabled), OS disks, and `enableMonitoring: true` default.
  - `networking.json` / `sharedServices.json`: NAT Gateway, Public IPs, Bastion / Virtual Network Gateway, DDoS Protection Plans, Private Endpoints, Private DNS Zones, Recovery Services Vault (Backup Vault), Azure NetApp Files (**4 TiB minimum capacity pool floor**), and CMK-HSM commitment floors.
- **Usage-based meters:** Log Analytics `PerGB2018` ingestion + 30-day retention + DCR/DCE/NSG diagnostics (default lab deployments to a `dailyQuotaGb` cap or monitoring opt-in), NAT Gateway/PE per-GB processing, and Azure Files snapshots/IOPS/transactions.
- **Hard spend-gate acknowledgment:** Steps 3–5 stay locked until the operator acknowledges the `writtenCostEstimate` (hourly active burn + daily/monthly standing burn + max cleanup overrun), confirms subscription/RG budget status (warning if none exists), and sets an auto-shutdown schedule or `teardownDeadlineUtc` for lab runs. Note explicitly that retail snapshots are indicative (not EA/MCA/sovereign contract pricing) and unattended/automated runs still require `AGENTS.md`'s `go batch <id> $<total>` gate.

### Step 7 ordered multi-RG lab teardown

1. Separate **lab-created RGs/resources** from pre-existing Step 1 VNets/RGs/Compute Galleries (`referenced-not-owned`); never delete pre-existing resources.
2. Delete in dependency order: Automated Host Pool (stop VM recreation first) → host pool / session hosts → `deploymentResourceGroup` helper VMs → Recovery Services Vault protected items (stop backup + disable soft-delete in labs) → Key Vault / CMK-HSM (`keyVaultEnablePurgeProtection: false` for labs; otherwise enforce unique lab suffixes and warn of the 90-day name lock) → subscription-scoped `policyAssignments`/`policyDefinitions` (`automatedHostPool.json`) → lab-created storage/monitoring/shared/networking RGs.
3. Scope `Remove-AzRoleAssignment` strictly to explicit lab-created RG/resource IDs with `-WhatIf` or explicit confirmation default, and retry `RoleDefinitionHasAssignments` errors.
4. End with a **post-teardown residual-meter check** (`Get-AzResourceGroup` / orphaned disks, NICs, PIPs, NAT Gateways) and handle missing `<<<AVDOPS-STATE>>>` via Step 3–5 deterministic naming discovery.

---

## 7. Front-end intake and back-end `federalavd-handoff/v1` seams

- **Front-end optional import (Step 0):** Local JSON upload only (zero network), validated with allowlists, size/depth bounds, and prototype-key rejection:
  - `avd-assess` [ADR 0062](knowledge/decisions/0062-deterministic-design-interrogation-engine.md) interrogation bundle / `C19` intake JSON.
  - `avd-current-state` `C11` redacted brownfield facts.
- **Back-end export (Step 6):** Canonical JSON Schema owned in `avd-assess/contracts/schemas/federalavd-handoff.schema.json` (version `federalavd-handoff/v1`), with **two distinct export modes**:
  1. **Local-attach export:** Preserves real normalized resource IDs and `createdResourceGroups[]` for local `avd-landing-zone/planes/` overlays (`entra`, `intune`, `m365`, `power-platform`, `security`), read-only `avd-current-state` baseline collection, and non-production `avd-benchmark` `ExternalAttach` (enforcing [ADR 0052](knowledge/decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.md) Automated host-pool mutation restrictions and production-pool bans). Never uploaded to public issues.
  2. **Public-redacted export:** Runs full `redact(..., { level: 'public', known, extraTerms, patterns })` to strip GUIDs, subscription IDs, and environment names for sharing or issue reports.

---

## 8. Deferred routing, repo amendments, and AVD Workbench Phase 3 fold

This spec and [ADR 0064](knowledge/decisions/0064-federalavd-paste-back-deploy-stepper.md) make **no routing, shell, or test-harness edits yet**. When `site/deploy/` is built in the follow-up implementation PR:

1. Build `site/deploy/` (`index.html`, `deploy-core.js`, CSS, `federalavd-schema-snapshot.json`, multi-file offline archive builder, and Node tests).
2. Update **`workers/app-router/src/routes.mjs`** (serve `site/deploy/` at `https://avd-ops.app/deploy/` with a visible link to the legacy `avd-landing-zone` portal) and **`workers/app-router/src/index.mjs`** (emit HTTP CSP including `frame-ancestors 'none'` and `Referrer-Policy: no-referrer` for `/deploy/`).
3. Configure Cloudflare Response Header Transform Rules for `avd-ops.dev/deploy/` (HTTP CSP + `Referrer-Policy: no-referrer`).
4. Amend **`CLAUDE.md`**, **`repos.json`**, **`scripts/site/apply-shell.mjs`**, **`tests/site.test.mjs`** (handling `site/deploy/`'s portal markup and `<pre>` conventions alongside `site/linecheck/`), **`tests/agent-readiness.test.mjs`**, **`pages.yml`** (if scoping `avd-ops.dev/deploy/` exposure), and [ADR 0054](knowledge/decisions/0054-agent-readiness-for-avd-ops-sites.md) manifests.
5. Record the explicit amendments to [ADR 0018](knowledge/decisions/0018-split-project-site-and-public-demo-domains.md) and [ADR 0055](knowledge/decisions/0055-avd-workbench-single-pane-of-glass.md) §5.
6. **Phase 3 fold criteria into AVD Workbench (`deploy-blueprint/v1`):** Fold completes only when automated tests confirm parity across (a) all three v1 paths (`poc`, `standard`, `automated`), (b) inert `.parameters.json` validation and full `secureString` exclusion, (c) dynamic sentinel parsing and ARM resume, (d) Step 2 spend gate and ordered multi-RG teardown, and (e) `federalavd-handoff/v1` local-attach and public-redacted exports.

---

## 9. Verification and acceptance gates (for implementation PR)

1. **Command goldens (multi-shell):** Deterministic snapshots for `poc`, `standard`, and `automated` across `cloudshell-pwsh`, `cloudshell-bash`, `windows`, and `macos`, asserting `New-AzSubscriptionDeployment`, inline `blocks.hereString` staging in Cloud Shell vs. `-TemplateParameterFile` locally, immutable 40-char commit SHA pinning, and active `secureString` prompting / `Get-AzKeyVaultSecret` passing.
2. **Paste-order, sentinel-collision & crafted-paste fixtures:** Assert `statelines.extract()` runs before `maskSecrets()`, echoed-command sentinel text does not produce a false failure, and malicious values (quotes, newlines, control chars, prototype keys, oversized/deep JSON, nested/trimmed ARM `[...]` expressions, untrusted URIs, fake repo URLs) never enter commands or DOM HTML.
3. **Static no-network, storage & CSP test:** Fail on `fetch`, `XMLHttpRequest`, `WebSocket`, `EventSource`, `eval`, `new Function`, `innerHTML`, `probe.js`, or `localStorage` persistence of pasted outputs/IDs inside `site/deploy/`; verify HTTP CSP (`connect-src 'none'`, `frame-ancestors 'none'`) and `Referrer-Policy: no-referrer` config parity.
4. **Full public-report redaction test:** Verify `issueUrl()` calls full `redact(..., { level: 'public', known, extraTerms, patterns })` and strips GUIDs, emails, `identifier`, `virtualMachineNamePrefix`, RG/KV/storage names, and sovereign endpoints.
5. **Cost-calculator & teardown-order tests:** Verify `pricedAtUtc`/TTL staleness warnings, fail-closed `unknown` handling (never `$0`), billed-default surfacing (`hostpoolPoc` 2-host/NAT, `automatedHostPool` `KeepOne`/`CustomerManagedHSM`, ANF 4 TiB, DDoS, RSV), Step 2 spend-gate lock, lab-only RG/RBAC `-WhatIf` scoping, and ordered multi-RG teardown + residual-meter checks.
6. **`federalavd-handoff/v1` schema & `ExternalAttach` guard tests:** Validate both local-attach and public-redacted export fixtures against the canonical `avd-assess/contracts/` schema and confirm production/Automated-pool mutation restrictions.
7. **Snapshot extraction (PR CI offline) vs. upstream drift check (maintainer offline):** PR CI validates extraction against committed minimal fixtures inside `avd-ops` (zero external fetch, ADR 0003); a separate maintainer-only script checks `federalavd-schema-snapshot.json` against a local `Azure/FederalAVD` checkout (covering `hostResouceGroupId` normalization and billed defaults).
8. **Offline archive smoke test:** Extract and load the multi-file archive with zero network requests and zero missing relative paths.
9. **Accessibility & layout:** `axe-core` clean; visual check at `390 px` and `1440 px`, light and dark modes, on both public-host warning and offline modes.
