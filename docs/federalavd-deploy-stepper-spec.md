# FederalAVD paste-back deployment stepper specification

> **Community research project. Use at your own risk. No warranty.** Built on my own time for research and learning, not affiliated with, endorsed by, or supported by my employer or Microsoft. Do not run in production or against tenants that matter without testing in a dedicated lab subscription first. **Contributions and forks are welcome and encouraged**—see the [contribution guide](../site/index.html#contribute).

Status: accepted (`2026-12-23`, PR 1 `avd-assess#186`, PR 2 `avd-ops#399`, and PR 3 `site/deploy/` UI & routing implemented), companion to [ADR 0064](knowledge/decisions/0064-federalavd-paste-back-deploy-stepper.md).

This specification defines the standalone, zero-credential, zero-network `Azure/FederalAVD` paste-back deployment stepper to be built in `avd-ops` (`site/deploy/`) on the shared Portal Engine (`pe-v1.2.0`), then folded into AVD Workbench (`deploy-blueprint/v1`, [ADR 0055](knowledge/decisions/0055-avd-workbench-single-pane-of-glass.md)) at Phase 3.

---

## 1. Scope, non-goals, and contract boundaries

### In scope (v1)

Three subscription-scoped `Azure/FederalAVD` deployment paths plus post-deploy handoff and multi-RG lab teardown:

1. **PoC Fast-Path:** `deployments/hostpoolPoc/hostpoolPoc.json` for disposable lab evaluation.
2. **Standard Host Pool:** `deployments/hostpools/hostpool.json` (Azure Commercial and Azure US Government; new `deployments/networking/networking.json` or existing VNet; optional `deployments/sharedServices/sharedServices.json`; marketplace or existing Compute Gallery image).
3. **Automated Host Pool:** `deployments/automatedHostPools/automatedHostPool.json` (Azure Commercial pooled only; uses AVD's preview managed host-pool API).
4. **Post-deploy loop:** Access verification guidance, `federalavd-handoff/v1` JSON export (explicit `exportMode: "local-attach" | "public-redacted"`), and next-step command blocks for optional `avd-landing-zone/planes/` overlays, `avd-current-state` baseline documentation, and non-production `avd-benchmark` `ExternalAttach`.

### Out of scope (deferred to v2 or excluded)

- Image Management, Image Build (custom image baking), Secret / Top Secret air-gapped transfer packages, and most standalone add-ons (deferred to v2).
- Browser authentication, Entra app registrations, tokens in browser storage, or direct Azure/ARM API calls (`connect-src 'none'`).
- Runtime fetches to `Azure/FederalAVD` or any other repository ([ADR 0003](knowledge/decisions/0003-the-family-ends-at-its-contracts.md)).
- Any new feature work inside maintenance-mode `avd-landing-zone/site/portal/` ([ADR 0053](knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md)).

---

## 2. Wizard steps, path matrix, and state machine

The stepper follows **Design System 3.1.0** ([ADR 0005](knowledge/decisions/0005-one-app-shell-for-every-page.md)): single-column top bar with horizontal `ol.wz-progress` (no legacy DS 2.5.0 left `.wz-rail`), one active screen at a time, bottom-line verdict first with detail behind `details.more`, and Settings / Report-a-problem sheets.

### Per-path capability matrix

Verified at `Azure/FederalAVD` commit `83fd7b29e25311a0761f48c06b45209946de55cf` (`2026-12-21`):

| Capability | PoC Fast-Path (`poc`) | Standard Host Pool (`standard`) | Automated Host Pool (`automated`) |
| --- | --- | --- | --- |
| Clouds | `commercial`, `usgov` (`Standard_D4ads_v5` SKU availability checked in Step 2 preflight + `C26`) | `commercial`, `usgov` | `commercial` only (pooled only; preview allowlist checked in Step 2) |
| Identity solutions (`identitySolution`) | Curated PoC default | All 5: `ActiveDirectoryDomainServices`, `EntraDomainServices`, `EntraKerberos-Hybrid`, `EntraKerberos-CloudOnly`, `EntraId` | 4 only: `ActiveDirectoryDomainServices`, `EntraDomainServices`, `EntraKerberos-Hybrid`, `EntraKerberos-CloudOnly` *(no `EntraId` storage-key mode)* |
| Networking (Step 3) | Built-in NAT VNet (skipped) | New `networking.json` or existing VNet | New `networking.json` or existing VNet |
| Shared Services (Step 4) | Built-in (skipped) | Optional standalone `sharedServices.json` | Optional standalone `sharedServices.json`; if skipped, requires an existing `logAnalyticsWorkspaceResourceId` input **or** explicitly disables monitoring |
| Image source | Curated marketplace default | Marketplace or existing Compute Gallery | Marketplace or existing Compute Gallery |
| Lab KV purge protection | Disabled via template/lab convention where supported | Override `keyVaultEnablePurgeProtection: false` **strictly in disposable-lab mode (new lab RG only)**; refuse or loudly warn on pre-existing/persistent Key Vaults | Override `keyVaultEnablePurgeProtection: false` **strictly in disposable-lab mode (new lab RG only)**; refuse or loudly warn on pre-existing/persistent Key Vaults |
| Disk key management default | Platform-managed | `PlatformManaged` (default) | **`CustomerManagedHSM` (required by pinned upstream template)** — pinned `Azure/FederalAVD` `automatedHostPool.bicep` omits pure `PlatformManaged`; disposable labs avoiding Managed HSM pool + permanent soft-delete hourly billing should use `poc` or `standard` with `PlatformManaged` |

### Steps

| Step | Phase | Purpose | Output / transition |
| --- | --- | --- | --- |
| **0. Intake (optional)** | Plan | Start blank or import local JSON (`avd-assess` [ADR 0062](knowledge/decisions/0062-deterministic-design-interrogation-engine.md) interrogation bundle / `C19` intake or `C11` brownfield facts) | Pre-populates cloud, identity, VNet reuse, and sizing hints; validated with allowlists, size/depth bounds, prototype-key rejection, and `maskSecrets()` |
| **1. Path, cloud, identity, VNet** | Plan | Choose `poc`, `standard`, or `automated`; cloud; identity model; new vs. existing VNet (marks pre-existing RGs/VNets as `referenced-not-owned`; forbids unrecorded mutations inside pre-existing RGs); marketplace vs. existing Compute Gallery image | Enforces the path capability matrix above and determines whether Steps 3 and 4 run |
| **2. Sizing, checklist & preflight** | Plan | Configure curated parameters; explicitly lock the **approved-subscription allowlist** for this run; inspect **active + standing + usage** cost estimate (pinned retail snapshot with `pricedAtUtc`, 30-day staleness warning, and blocking `unknown` mandatory lines until a defensible estimate ceiling is entered); confirm Azure-side budget awareness (noting 8–24h lag and that a browser checklist cannot enforce live Azure spend); set **both** VM auto-shutdown (where supported) **and** `teardownDeadlineUtc` (applied and verified post-deploy on every created RG); run Cloud Shell preflight checking Az context (`Subscription.Id`, `Tenant.Id`, `Environment.Name`), RPs, **Total Regional vCPUs + every active VM family** (`Standard_D4ads_v5` / chosen SKUs, `hostpoolPoc` 2-host FSLogix multiplier, `Standard_B2s` / `Standard_D2ads_v5` helper VMs, surge/`KeepOne` multipliers) **across every approved subscription**, NAT GW / Managed Disk / Public IP / Storage Account / ANF TiB / Managed HSM quotas & US Gov availability, dedicated subnet CIDR minimums (`AzureBastionSubnet` `/26`, `GatewaySubnet` `/27`, ANF `/28`), zonal SKU restrictions, Marketplace terms, `C26` `usgov` SKU gates, soft-deleted KV/HSM name collisions, and Automated Host Pool preview region/tenant allowlisting | Emits `stage: "predeploy"` (`ready` / `notready`). Separates hard blockers from advisory warnings. **Informed-consent pre-deploy checklist required before Steps 3–5 unlock.** |
| **3. Networking (optional)** | Deploy | Skipped for `poc` or existing VNet; pins `Set-AzContext` (within approved allowlist), runs `-WhatIf` preview (or explicit confirmation), verifies pinned 40-char `Azure/FederalAVD` checkout, deploys `deployments/networking/networking.json` at subscription scope with deterministic deployment/RG naming, template-matched `tags`, and post-deploy RG tagging (`avdops-lab-run=<runId>`, `teardownDeadlineUtc`) | Captures `vnetResourceId`, `subnetResourceIds`, `createdResourceGroups[]`, and any created RBAC/policy IDs |
| **4. Shared services (optional)** | Deploy | Same context/checkout/`-WhatIf`/post-deploy RG tag guards (using `sharedServices.bicep`'s scoped `tags[?'Microsoft.Resources/resourceGroups']` shape); deploys `deployments/sharedServices/sharedServices.json` at subscription scope (workspace, Key Vault, Log Analytics with default `0.05 GB/day` lab cap, DCR/DCE, Backup Vault / Recovery Services Vault) | Captures shared resource IDs, appends `createdResourceGroups[]`, and captures created RBAC/policy IDs |
| **5. Host pool** | Deploy | Same context/checkout/`-WhatIf`/post-deploy RG tag guards; deploys `hostpoolPoc.json`, `hostpool.json`, or `automatedHostPool.json` at subscription scope with in-shell `secureString` prompting or `(Get-AzKeyVaultSecret ...).SecretValue` lookup and **ARM deployment-status resume/re-query block** if Cloud Shell disconnects or hits its 20-minute timeout | Captures normalized resource IDs, `createdResourceGroups[]`, and created RBAC/policy IDs (or re-queries ARM on disconnect) |
| **6. Verify & handoff** | Use | Post-deploy access verification reminder (defers browser network probes to `/linecheck/`), exports `federalavd-handoff/v1` JSON (**`exportMode: "local-attach"`** vs. **`"public-redacted"`**), and prints next-step blocks for `planes/`, `avd-current-state`, and non-production `avd-benchmark` `ExternalAttach` | Saves handoff JSON locally (zero network egress) |
| **7. Lab teardown** | Close | Requires `AGENTS.md` sole-copy backup check / `-DiscardLastCopy`, pins `Set-AzContext` **only within the Step 2 approved-subscription allowlist**, verifies live `avdops-lab-run=<runId>` tags on RGs and exact captured IDs/scopes on subscription-scoped RBAC/policy objects before deleting **only lab-created resources** (excluding pre-existing Step 1 VNets/RGs), runs ordered multi-RG + Managed HSM/KV purge teardown with `-WhatIf`/confirmation default, and runs a cross-sub residual-meter check (including soft-deleted KVs and HSMs) | Emits `stage: "cleanup"` (`succeeded` / `failed` / `whatif`) |

---

## 3. Inline PowerShell wrapper, `deploy-core.js` hardening, and ARM resume

Because `Azure/FederalAVD` is upstream and must not be coupled to `avd-ops`, copied PowerShell blocks require **zero helper-script downloads** and **zero changes to `Azure/FederalAVD`**.

### Wrapper format, sentinel integrity, and `pe-v1.2.0` boundary

Released Portal Engine `pe-v1.2.0` files are immutable (`tests/engine.test.mjs`). `site/assets/engine/statelines.js` runs an unbounded non-greedy regex plus raw `JSON.parse()`, and `blocks.js:40` `isCommit()` accepts 7–40 hex characters. Therefore, **`site/deploy/deploy-core.js` wraps both functions** (an optional future `pe-v1.3.0` bump may promote these checks upstream) to enforce:

- **Dynamic delimiter construction** in generated PowerShell so pasted terminal echoes never match literal sentinels:
  ```powershell
  $sOpen = '<<<' + 'AVDOPS-STATE '; $sClose = ' AVDOPS-STATE>>>'
  Write-Output ($sOpen + ($flatState | ConvertTo-Json -Compress -Depth 6) + $sClose)
  ```
- **Flat output projection** before `ConvertTo-Json -Compress -Depth 6` so nested ARM outputs are never silently truncated.
- **Pre-parse `<= 512 KB` byte limit**, **post-parse nesting depth `<= 12`**, **prototype-pollution key rejection** (`__proto__`, `constructor`, `prototype`), and **strict `/^[0-9a-f]{40}$/i` commit SHA validation**.
- **Anti-spoofing extraction:** Anchor extraction to the **final valid standalone sentinel line**, reject multiple/conflicting valid state blocks, strip/escape delimiter tokens inside captured error strings, and suppress echoed-command `parseError` matches **only** when the line matches the known wrapper prefix (never silently dropping genuinely corrupted earlier-stage lines).
- **Extraction + masking order & buffer hygiene:** Run `statelines.extract()` **before** `maskSecrets()` (so `maskSecrets()` cannot eat trailing `}` JSON braces), then immediately apply `maskSecrets()`—plus a `deploy-core.js` pre-pass covering quoted passwords with spaces, JSON delimiters, `clientSecret`, `connectionString`, `sasToken`, `SharedAccessKey`, `InstrumentationKey`, non-Bearer `Authorization`, PEM private-key blocks, and hex-only keys—to **every** extracted string field (`errors[].message`, `warnings[].message`, `outputs`), `parseError.raw`, and Step 0 import before storing, rendering, or exporting. **Clear the paste `<textarea>` immediately after parsing**, avoid retaining raw transcripts, and show a concise UI notice that browser memory and undo buffers are not a secure secret store.
- **Temp-file cleanup:** Wrap staged temp `.parameters.json` / `step.ps1` files in `try/finally` (PowerShell) and `trap` (Bash).
- **Error matching:** Raw ARM/PowerShell error fallback lives in `site/deploy/deploy-core.js` (zero dependency on maintenance-mode `avd-landing-zone`'s `portal-core.js`).
- **Per-template RG tagging & ARM disconnect recovery (`stage: "resume"`):** Upstream `Azure/FederalAVD` templates do not share one uniform tag schema (`sharedServices.bicep` uses scoped `tags[?'Microsoft.Resources/resourceGroups']`, whereas `networking.bicep` accepts flat `tags` and `hostpoolPoc.bicep`, `hostpool.bicep`, and `automatedHostPool.bicep` also use scoped `tags[?'Microsoft.Resources/resourceGroups']`), and subscription-deployment tags do not automatically propagate onto created RGs. Every deploy block therefore: (1) matches the template's tag schema from `federalavd-schema-snapshot.json`; (2) uses deterministic RG/deployment naming (`<prefix>-<path>-<runId>-*`); (3) **explicitly applies and verifies `avdops-lab-run=<runId>` and `teardownDeadlineUtc` tags onto each created RG post-deploy** from deployment outputs; and (4) falls back to `Get-AzSubscriptionDeployment` / `Get-AzSubscriptionDeploymentOperation` + prefix discovery across the **Step 2 approved-subscription allowlist** if a run fails before post-deploy tagging completes. Reject any pasted or imported subscription ID outside the approved allowlist before emitting `Set-AzContext`. All parsed teardown/status values are treated as **untrusted** until reconciled live against ARM state.

### Envelope fields (`v: 1`) and explicit state transitions

| Field | Values / meaning |
| --- | --- |
| `v` | Schema version (`1`). |
| `stage` | `predeploy`, `networking`, `sharedServices`, `deploy`, `resume`, `cleanup`. |
| `status` | `ready`, `notready`, `started`, `succeeded`, `failed`, `whatif`. |
| `path` | `poc`, `standard`, `automated`. |
| `cloud` | `commercial`, `usgov`. |
| `templateRef` | Observed `Azure/FederalAVD` 40-char commit SHA from `git rev-parse HEAD` (verified against pinned SHA, `origin` URL `https://github.com/Azure/FederalAVD(.git)`, and empty `git status --porcelain`). |
| `outputs` | Flat normalized key/value outputs, `createdResourceGroups[]`, `roleAssignmentIds[]`, `policyAssignmentIds[]`, `policyDefinitionIds[]`, `subscriptionIds[]` (validated against the Step 2 approved-subscription allowlist), and `labRunId`. |
| `errors`, `warnings` | Array of `{ code, message, remediationHint }` (hard blockers vs. advisories explicitly flagged; masked before render, fully redacted before `issueUrl()`). |

**Transition rules:**
- `predeploy` + `ready` (plus Step 2 informed-consent checklist and defensible ceiling for any `unknown` mandatory line) → unlocks Step 3, 4, or 5 per the path matrix.
- `predeploy` + `notready` → blocks progression when hard blockers exist; allows explicit override only for advisory warnings.
- `networking` / `sharedServices` / `deploy` + `started` → shows in-progress notice and exposes the `resume` ARM re-query block.
- `networking` / `sharedServices` / `deploy` + `whatif` → stays on the current step and renders the preview summary.
- `networking` / `sharedServices` / `deploy` + `failed` → stays on the current step, preserves created Step 3/4 RGs + `labRunId` for Step 7 teardown, and shows raw error guidance + `resume` check.
- `networking` / `sharedServices` / `deploy` + `succeeded` → records `createdResourceGroups[]` and advances to the next active step.
- `resume` → reconciles actual live ARM state across `subscriptionIds[]` and jumps to the next incomplete step (or Step 7).
- `cleanup` + `whatif` / `failed` → stays on Step 7 and prints remaining resources; `cleanup` + `succeeded` → prompts the cross-sub residual-meter + soft-deleted KV/HSM check.

### Upstream output key normalization

Verified at `Azure/FederalAVD` commit `83fd7b29e25311a0761f48c06b45209946de55cf` (`2026-12-21`):

| Canonical field | `networking.json` | `sharedServices.json` | `hostpoolPoc.json` | `hostpools/hostpool.json` | `automatedHostPool.json` |
| --- | --- | --- | --- | --- | --- |
| `vnetResourceId` | `vnetResourceId` | — | `virtualNetworkResourceId` | — | — |
| `subnetResourceIds` | `subnetResourceIds` | — | `sessionHostSubnetResourceId` | — | — |
| `hostPoolResourceId` | — | — | `hostPoolResourceId` | `hostPoolResourceId` | `hostPoolResourceId` |
| `workspaceResourceId` | — | `avdWorkspaceResourceId` | `workspaceResourceId` | `workspaceResourceId` | `workspaceResourceId` |
| `hostResourceGroupId` | — | — | `hostResourceGroupId` | `hostResouceGroupId` *(upstream typo)* | `sessionHostResourceGroupId` |
| `logAnalyticsWorkspaceResourceId` | — | `logAnalyticsWorkspaceResourceId` | `logAnalyticsWorkspaceResourceId` | `logAnalyticsWorkspaceResourceId` | *(from Step 4, existing input, or monitoring disabled)* |
| `fslogixLocalProfileStorageAccountResourceIds` | — | — | `fslogixLocalProfileStorageAccountResourceIds` | `fslogixLocalProfileStorageAccountResourceIds` | `fslogixLocalProfileStorageAccountResourceIds` |
| `createdResourceGroups[]` | `vnet` / DNS RGs | `resourceGroupName`, `monitoringResourceGroupName`, `avdControlPlaneResourceGroupName` | `host` / PoC RGs | `host`, storage, deployment, shared RGs | `sessionHost`, storage, deployment, policy RGs |

### Concrete untrusted-input allowlists and command-injection guards

All pasted text and Step 0 JSON imports are untrusted ([`docs/portal-engine-spec.md`](portal-engine-spec.md) §8). Every value interpolated into a command passes through `core.check(value, pattern, name)` and `blocks.arg()` / `blocks.psQuote()` (rejecting control chars, newlines, leading `-`, and wildcards):

| Input | Exact pattern / guard |
| --- | --- |
| Key Vault name | `^[a-zA-Z0-9-]{3,24}$` |
| Key Vault secret name | `^[a-zA-Z0-9-]{1,127}$` |
| Local `-TemplateParameterFile` path | Reject leading `-`, control chars, and `..` traversal; assert `Test-Path -LiteralPath <path> -PathType Leaf` |
| ARM resource IDs (VNet, subnet, LA, gallery, RG) | Strict anchored `/subscriptions/[0-9a-f-]{36}/resourceGroups/[A-Za-z0-9._()-]{1,90}(/providers/...)?` (case-insensitive) |
| RG / policy names in Step 7 | `^[A-Za-z0-9._()-]{1,90}$` + mandatory live `avdops-lab-run=<runId>` tag check before deletion |
| `Azure/FederalAVD` repo URL & SHA | Pinned config only: `https://github.com/Azure/FederalAVD` + strict `/^[0-9a-f]{40}$/i` |
| URI parameters | `https://` + allowlisted Microsoft/Azure hosts only, or excluded from v1 curated schema |
| Raw error DOM rendering | Text-only DOM APIs (`textContent` / `createTextNode`), never `innerHTML` |

---

## 4. Subscription-scoped deploys, inert `.parameters.json`, secrets, and schema snapshot

### Verified v1 upstream templates and `secureString` activation predicates

All five v1 templates deploy at **subscription scope** (`New-AzSubscriptionDeployment`). Inspected at `Azure/FederalAVD` `83fd7b29e25311a0761f48c06b45209946de55cf` (`2026-12-21`):

| Path | Template | Total params | Required (no default) | All `secureString` params & activation predicates |
| --- | --- | ---: | --- | --- |
| Networking | `deployments/networking/networking.json` | 43 | *(none)* | *(none)* |
| Shared Services | `deployments/sharedServices/sharedServices.json` | 58 | *(none)* | `virtualMachineAdminUserName` / `virtualMachineAdminPassword` (only when inline deployment/helper VM is enabled); `domainJoinUserPrincipalName` / `domainJoinUserPassword` (only when AD DS / Hybrid domain operations are enabled) |
| PoC Fast-Path | `deployments/hostpoolPoc/hostpoolPoc.json` | 17 | `identifier`, `virtualMachineAdminPassword`, `virtualMachineAdminUserName`, `appGroupSecurityGroups`, `virtualMachineNamePrefix` | `virtualMachineAdminUserName`, `virtualMachineAdminPassword` *(always required)* |
| Standard Host Pool | `deployments/hostpools/hostpool.json` | 159 | `identifier`, `identitySolution`, `virtualMachineNamePrefix`, `virtualMachineSubnetResourceId` | `virtualMachineAdminUserName` / `virtualMachineAdminPassword` (when creating hosts or helper VM); `domainJoinUserPrincipalName` / `domainJoinUserPassword` (for `ActiveDirectoryDomainServices`, `EntraDomainServices`, or `EntraKerberos-Hybrid`) |
| Automated Host Pool | `deployments/automatedHostPools/automatedHostPool.json` | 152 | `identifier`, `location`, `virtualMachineSubnetResourceId`, `identitySolution`, `virtualMachineNamePrefix` | `virtualMachineAdminUserName` / `virtualMachineAdminPassword` (when creating managed hosts/helper VM); `domainJoinUserPrincipalName` / `domainJoinUserPassword` (for `ActiveDirectoryDomainServices`, `EntraDomainServices`, or `EntraKerberos-Hybrid`) |

### Inert ARM JSON parameter rules

Matching [ADR 0055](knowledge/decisions/0055-avd-workbench-single-pane-of-glass.md) (`deploy-blueprint/v1`):

- Emit ARM JSON `.parameters.json` files only (never `.bicepparam`).
- Enforce `additionalProperties: false` against the curated step schema (distinguishing JSON-file parameters from runtime-supplied `secureString` parameters so omitted secrets still validate cleanly).
- Restrict every parameter entry strictly to `{ value }`; reject `$schema` overrides and `reference.keyVault` objects inside `.parameters.json`.
- **Recursively** inspect every string across nested objects and arrays and reject whitespace-trimmed strings starting with `[` (ARM expressions).
- **Cloud Shell mode:** stage `.parameters.json` inline via `blocks.hereString` inside `try/finally` (or `trap` in Bash) so every copied block stands alone (`CLAUDE.md` rule). **Local `pwsh 7` mode:** pass `-TemplateParameterFile <path>` strictly by file path.

### Secret exclusion (`secureString`) and in-shell Key Vault lookup

- **Never collect, store, or emit any `secureString` parameter in browser UI, memory/export JSON, `sessionStorage`, `localStorage`, or `.parameters.json`.**
- Supply active `secureString` parameters strictly in-memory inside the operator's shell:
  1. Interactive prompt: `$vmAdminUser = Read-Host -AsSecureString 'VM admin username'` / `$vmAdminPass = Read-Host -AsSecureString 'VM admin password'`
  2. Optional operator-shell Key Vault lookup (**no `-AsPlainText`**): `$vmAdminPass = (Get-AzKeyVaultSecret -VaultName <vault> -Name <secret> -ErrorAction Stop).SecretValue`
- Immediately clear secret variables post-deploy (`Remove-Variable vmAdminUser, vmAdminPass -ErrorAction SilentlyContinue`) and warn operators not to enable `Start-Transcript` or echo secret variables.

### Immutable checkout verification, schema snapshot, and CI split

- Generated commands check out `Azure/FederalAVD` idempotently (`git fetch --depth 1 origin <sha40>` + `git checkout --detach <sha40>`) and **abort fail-closed** (except dry-run inspection) unless `.git` exists, `git rev-parse HEAD` equals the exact 40-char SHA, `origin` equals `https://github.com/Azure/FederalAVD` (or `.git`), and `git status --porcelain` is empty.
- `federalavd-schema-snapshot.json` stores parameter names, types (including every `secureString` + activation predicate), defaults, allowed values, billed-default flags, and output keys for the five v1 templates.
- **Deterministic PR CI (offline, ADR 0003 compliant):** Validate snapshot extraction strictly against small committed fixtures inside `avd-ops` (zero external fetch).
- **Maintainer-only upstream drift check:** A separate offline script compares `federalavd-schema-snapshot.json` against a local `Azure/FederalAVD` checkout during snapshot-bump PRs (flagging renamed params, new required fields, newly billed defaults, ANF pool size changes, and upstream typos such as `hostResouceGroupId`).

---

## 5. Shared Portal Engine reuse, CSP Level 3, storage, and offline archive

- **Engine modules:** Vendor from `site/assets/engine/` (`pe-v1.2.0`): `core.js`, `blocks.js`, `runin.js`, `statelines.js`, and `redact.js`. **Explicitly exclude `probe.js`**—no network checks run inside `/deploy/` (operators use `/linecheck/` separately).
- **Canonical HTTP edge headers & CSP Level 3:** Serve `default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'` plus `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer`:
  - **Canonical host:** `avd-ops.dev/deploy/` via Cloudflare Response Header Transform Rules (since `<meta>` CSP ignores `frame-ancestors`).
  - **`avd-ops.app/deploy/`:** proxy canonical `avd-ops.dev/deploy/` (or bind static assets in `workers/app-router/wrangler.jsonc`) and enforce the identical HTTP CSP and `Referrer-Policy: no-referrer` headers inside `workers/app-router/src/index.mjs` (overriding its default `strict-origin-when-cross-origin`).
  - **Trusted Types & `theme.js`:** Omit bare `require-trusted-types-for 'script'` and **disable `site/assets/theme.js` `applyAdopter()` dynamic `<style>` injection and `customCss` on `/deploy/`** so `style-src 'self'` works without `'unsafe-inline'` or CSS-injection sinks.
- **Two-stage paste masking, buffer clearing & full public-report redaction:**
  1. Extract state line (`statelines.extract()` via `deploy-core.js` wrapper) **before** masking.
  2. Run `maskSecrets()` (plus `deploy-core.js` pre-pass) across every extracted string field, `parseError.raw`, and Step 0 import before storing, rendering, or exporting; clear the paste `<textarea>` immediately after parsing and warn that browser memory/undo buffers are not a secure secret store.
  3. Before building any `Report a problem` `issueUrl()` link, run full `redact(text, { level: 'public', known, extraTerms, patterns })`:
     - Pass explicit named-group `(?<value>...)` `patterns` for Commercial (`.core.windows.net`, `.vault.azure.net`), US Gov (`.core.usgovcloudapi.net`, `.vault.usgovcloudapi.net`), `ussec`/`usnat` (`.scloud`, `.ic.gov`), ARM resource-ID path segments, IPv6 literals, macOS `/Users/<user>`, and multi-label `*.onmicrosoft.{com,us}` subdomains.
     - Populate `known[]` from Step 0 imports, Step 1 pre-existing resource names, user inputs (`identifier`, `virtualMachineNamePrefix`, RG/host pool/KV/storage names), and ARM outputs; warn on short (`< 5` char) prefixes.
     - Reject `exportMode: "local-attach"` payloads and subscription-GUID patterns; show a **redacted preview + explicit confirmation** before `issueUrl()` opens a GET URL.
- **In-memory state isolation:** Default pasted `AVDOPS-STATE` outputs, Step 0 imports, and resource IDs to **in-memory state only** (with optional local JSON save/reload for long deploys). Never write them to `localStorage`, and do not rely on `sessionStorage` for isolation from sibling portals proxied on `avd-ops.app` (reserve `localStorage` strictly for non-sensitive UI preferences such as shell choice and Developer Mode).
- **Public-host warning banner:** Display a persistent `.warn` banner on **all** non-loopback and non-`file:` origins (both `avd-ops.app` and `avd-ops.dev`) advising operators not to paste production IDs on a public host.
- **Offline multi-file static archive:** Distribute the downloadable offline bundle strictly as a **multi-file static archive** (external JS, CSS, fonts, DS 3.1.0 assets, engine modules, and schema snapshot) so `script-src 'self'; style-src 'self'` remains valid without inlining.

---

## 6. Shell modes, spend gate, cost meters, and multi-RG teardown

### Shell modes (Cloud Shell default via `runin.js`)

- **Default:** Azure **Cloud Shell (`pwsh`)** via `site/assets/engine/runin.js` (`cloudshell-pwsh`), matching [ADR 0044](knowledge/decisions/0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md), Guardrail 6, and [Decision 0006](knowledge/decisions/0006-run-anywhere.md).
- **Parity options:** `cloudshell-bash`, `windows` (local `pwsh 7` + `Az`), and `macos` (local `pwsh 7` + `Az`).
- **Local sign-in override:** On `windows`/`macos`, override `runin.js`'s device-code defaults (`-UseDeviceAuthentication` / `--use-device-code`) with interactive browser/WAM sign-in (`Connect-AzAccount` / `az login`); keep device-code strictly opt-in for headless terminals.
- **20-minute timeout advisory:** On Step 5 (`hostpool.json` / `automatedHostPool.json`), warn about Cloud Shell's 20-minute inactivity timeout with a one-click switch to local `pwsh 7` and the `resume` ARM status check block.

### Step 2 spend gate, `writtenCostEstimate`, and template-triggered cost meters

- **Snapshot TTL vs. live TTL:** Because `connect-src 'none'` prevents runtime pricing fetches, embed `pricedAtUtc`, `snapshotWarnDays: 30`, `regionScope`, and `priceSource` in the retail snapshot (separate from ADR 0055's 60-minute live-pricing TTL).
- **Unknown mandatory cost lines:** Any `unknown` mandatory cost line (missing, stale, or unpriced `usgov`/SKU row) **blocks Steps 3–5** until the operator enters a defensible non-zero estimate ceiling saved in run state (or skips the optional component).
- **`writtenCostEstimate` fields & `max cleanup overrun`:** Store `{ currency, pricedAtUtc, activeHourlyUsd, standingDailyUsd, standingMonthlyUsd, usageAssumedUsd, maxCleanupOverrunUsd, unknownCeilings[], totalCeilingUsd }`, where `maxCleanupOverrunUsd` sums bounded teardown-retry hours + retained failed-host VMs + 14-day Azure Files soft-delete + **full Managed HSM soft-delete retention (7-day lab minimum, up to 90 days if purge protection is on)** + ANF capacity-pool floor.
- **Active compute & standing meters:**
  - `hostpoolPoc.json`: `deployFSLogixStorage: true` default triggers `2x Standard_D4ads_v5` session hosts (8 vCPUs), `Premium_LRS` OS disks, NAT Gateway + Public IP, and `Standard/Legacy` Azure Files (14-day soft-delete).
  - `automatedHostPool.json`: **`failedSessionHostCleanupPolicy: 'KeepOne'`** (retains failed VMs/disks), validation-batch surge VMs, **`keyManagementDisks: 'CustomerManagedHSM'`** (permanent soft-delete—**cannot be disabled**; soft-deleted HSMs keep billing hourly until purged, up to 90 days with purge protection unoverridable even by Microsoft; wizard forces explicit opt-down to `PlatformManaged` for labs), and `deploymentHelper` VM (`Standard_D2ads_v5`).
  - `hostpools/hostpool.json`: session host VMs/OS disks, `deploymentHelper` VM (`Standard_B2s` when enabled), and `enableMonitoring: true` default.
  - `networking.json` / `sharedServices.json`: fixed hourly **NAT Gateway** (partial hours bill full), **Public IPs**, **Private Endpoints**, **Private DNS Zones** (per-zone + per-million queries), **`NatGatewayFlowlogsV1`**, Bastion / Virtual Network Gateway, DDoS Protection Plans, **`Recovery Services Vault`** (separate from **`Backup Vault`**), **Azure NetApp Files** (**`Azure/FederalAVD` pins `sizeTiB = 4` (`4 TiB` default in `capacityPools/deploy.bicep`)**, whereas Azure ANF supports a `1 TiB` minimum upstream + independent `Flexible` throughput meter), and **Managed HSM**.
- **Usage-based meters:** Log Analytics `PerGB2018` ingestion + 30-day retention (default lab deployments to **`dailyQuotaGb: 0.05`** on **every newly created workspace**—Step 4, `hostpoolPoc.json`, and `hostpool.json`—above Azure's `0.023 GB/day` minimum, with daily-reset/blind-spot warning), DCR >50%-drop processing, >31-day retention, Basic/Aux queries, alert rules, NAT GW/PE per-GB processing, inter-AZ/peering egress, and Azure Files Provisioned v2 meters (`Provisioned IOPS`, `Throughput MiBPS`, `Overflow Snapshot Usage`, `Soft-Deleted Usage`).
- **Informed-consent checklist vs. live enforcement & `go batch` scope:** Require **both** VM auto-shutdown (where supported; noting Automated Host Pool scaling plans) **and** a persisted `teardownDeadlineUtc` tag applied post-deploy onto every created RG (stating explicitly that auto-shutdown ignores standing meters and Azure Budgets are 8–24h lagged alert-only backstops). Treat the browser checkbox strictly as **informed consent / pre-deploy checklist** for independent external adopters—under `connect-src 'none'`, the page cannot enforce live Azure spend, and actual charges can exceed estimates without separate Azure-side budgets/controls. **Any maintainer- or agent-executed live cloud or sandbox run (attended or unattended)** still requires `AGENTS.md`'s `writtenCostEstimate` + exact `go batch <id> $<total>`.

### Step 7 ordered multi-RG lab teardown

1. Require `AGENTS.md` sole-copy backup check / `-DiscardLastCopy`.
2. Pin `Set-AzContext` **strictly against the Step 2 approved-subscription allowlist** (rejecting any pasted/imported subscription ID outside it); verify live **`avdops-lab-run=<runId>` tags** on RGs (with deployment-operation + prefix recovery only when a run failed before tagging) and exact captured **`roleAssignmentIds[]` / `policyAssignmentIds[]` / `policyDefinitionIds[]`** (scope + ownership verified live) for subscription-scoped objects—**never broad-listing subscription-wide objects for deletion by name alone**. Exclude pre-existing Step 1 VNets/RGs (`referenced-not-owned`), while explicitly removing any tagged individual resources created inside them.
3. Delete in strict dependency order:
   1. Remove `CanNotDelete` locks and exact captured lab subscription-scoped `policyAssignmentIds[]` / `policyDefinitionIds[]` after live scope/ownership check.
   2. Stop Automated Host Pool VM creation, delete app groups, run `Remove-AzWvdHostPool -Force:$true`, then explicitly delete session host VMs, OS disks, and NICs (including `KeepOne` hosts).
   3. Delete `deploymentResourceGroup` helper VMs.
   4. Unregister/stop backup items before deleting source VMs/storage (**abort cleanly** if `AlwaysOn` 14-day Enhanced Soft Delete or MUA/Resource Guard blocks deletion).
   5. Delete and purge Key Vaults (`Remove-AzKeyVault -InRemovedState`) and Managed HSMs (`Remove-AzKeyVaultManagedHsm -Name <n> -Location <loc> -InRemovedState` / `az keyvault purge --hsm-name`, noting `Managed HSM Contributor` and separate HSM purge-protection parameter; **branch explicitly to abort** when purge protection is locked).
   6. Delete ANF volumes → capacity pools → NetApp account and cross-RG Private Endpoints / peerings / SALs before the networking RG.
   7. Remove exact captured lab `roleAssignmentIds[]` (and RG-scoped lab assignments by ID; `-WhatIf` / explicit confirmation default) before deleting custom role definitions, then delete remaining lab RGs with **`3` bounded retries** (exponential backoff) for `RoleDefinitionHasAssignments`.
4. Run a **cross-subscription residual check** across every approved subscription: `Get-AzResourceGroup`, orphaned disks/NICs/PIPs/NAT Gateways, **`Get-AzKeyVault -InRemovedState`**, and **`az keyvault list-deleted --resource-type hsm`** (exact documented Azure CLI resource type).

---

## 7. Front-end intake and back-end `federalavd-handoff/v1` seams

- **Front-end optional import (Step 0):** Local JSON upload only (zero network), validated with allowlists, `<= 512 KB`, depth `<= 12`, prototype-key rejection, and `maskSecrets()`:
  - `avd-assess` [ADR 0062](knowledge/decisions/0062-deterministic-design-interrogation-engine.md) interrogation bundle / `C19` intake JSON.
  - `avd-current-state` `C11` redacted brownfield facts.
- **Back-end export (Step 6):** Canonical JSON Schema owned in `avd-assess/contracts/schemas/federalavd-handoff.schema.json` (version `federalavd-handoff/v1`), with a **hash-locked copy vendored in `avd-ops`** (mirroring `site/data/security-review.lock.json`) for offline PR CI. Require **`exportMode: "local-attach" | "public-redacted"`**:
  1. **`"local-attach"`:** Preserves real normalized resource IDs, `createdResourceGroups[]`, `subscriptionIds[]`, and pool-type flags (`standard` vs. `automated`, `isLab`) for local `avd-landing-zone/planes/` overlays, read-only `avd-current-state` baseline collection, and non-production `avd-benchmark` `ExternalAttach`. Rejected fail-closed by `issueUrl()` and public flows.
  2. **`"public-redacted"`:** Runs full `redact(..., { level: 'public', known, extraTerms, patterns })` to strip GUIDs, resource names, and sovereign endpoints for sharing or issue reports.

---

## 8. Deferred routing, repo amendments, and AVD Workbench Phase 3 fold

This spec and [ADR 0064](knowledge/decisions/0064-federalavd-paste-back-deploy-stepper.md) make **no routing, shell, or test-harness edits yet**. When `site/deploy/` is built in the follow-up implementation PR:

1. Build `site/deploy/` (`index.html`, `deploy-core.js`, CSS, `federalavd-schema-snapshot.json`, hash-locked `federalavd-handoff.schema.json` + lock file, multi-file offline archive builder, and Node tests).
2. **Canonical hosting & CSP:** Decide whether `avd-ops.app/deploy/` proxies canonical `avd-ops.dev/deploy/` or adds a static-assets binding in `workers/app-router/wrangler.jsonc`; emit identical HTTP CSP (`frame-ancestors 'none'`, `connect-src 'none'`, `style-src 'self'`) and `Referrer-Policy: no-referrer` via Cloudflare Transform Rules on `avd-ops.dev/deploy/` and `workers/app-router/src/index.mjs` on `avd-ops.app/deploy/`. Update `workers/app-router/src/routes.mjs` with a visible link to the legacy `avd-landing-zone` portal.
3. Amend **`CLAUDE.md`**, **`repos.json`**, **`scripts/site/apply-shell.mjs`**, **`scripts/site/build-agent-readiness.mjs`** (`sitemap.xml` inclusion/exclusion decision for `site/deploy/`), **`tests/site.test.mjs`** (line `166` `<script src>` subdirectory check and portal markup alongside `site/linecheck/`), **`tests/agent-readiness.test.mjs`**, and [ADR 0054](knowledge/decisions/0054-agent-readiness-for-avd-ops-sites.md) manifests.
4. Record explicit amendments to [ADR 0018](knowledge/decisions/0018-split-project-site-and-public-demo-domains.md) and [ADR 0055](knowledge/decisions/0055-avd-workbench-single-pane-of-glass.md) §5.
5. **Phase 3 fold criteria into AVD Workbench (`deploy-blueprint/v1`):** Tied to a versioned golden parity checklist confirming (a) all three v1 paths (`poc`, `standard`, `automated`), (b) inert `.parameters.json` validation and full `secureString` exclusion, (c) `deploy-core.js` sentinel parsing, checkout checks, and ARM resume, (d) Step 2 spend gate and ordered multi-RG/HSM teardown, and (e) `federalavd-handoff/v1` `exportMode` separation. *Rollback:* keep `/deploy/` active until parity passes.

---

## 9. Verification and acceptance gates (for implementation PR)

1. **Command goldens (multi-shell):** Deterministic snapshots for `poc`, `standard`, and `automated` across `cloudshell-pwsh`, `cloudshell-bash`, `windows`, and `macos`, asserting `New-AzSubscriptionDeployment`, `Set-AzContext` pinning, `-WhatIf` preview, inline `blocks.hereString` staging with `try/finally`/`trap` in Cloud Shell vs. `-TemplateParameterFile` locally, local browser/WAM sign-in override, immutable 40-char SHA checkout verification, and `(Get-AzKeyVaultSecret ...).SecretValue` + `Remove-Variable`.
2. **Sentinel, masking, buffer-clear & crafted-paste fixtures:** Assert `deploy-core.js` enforces `<= 512 KB`, depth `<= 12`, prototype-key rejection, `/^[0-9a-f]{40}$/i`, final-line anchoring, conflicting-block rejection, `extract`-before-`maskSecrets` + post-extract masking across every field, immediate paste `<textarea>` clearing, echoed-command-only suppression, approved-subscription allowlist rejection of foreign `subscriptionIds[]`, concrete regex allowlists, nested/trimmed ARM `[...]` rejection, and text-only error rendering.
3. **Static no-network, storage, `theme.js` & CSP test:** Fail on `fetch`, `XMLHttpRequest`, `WebSocket`, `EventSource`, `eval`, `new Function`, `innerHTML`, `probe.js`, or `localStorage` persistence of pasted outputs/IDs inside `site/deploy/`; verify `/deploy/` loads cleanly under exact HTTP CSP (`connect-src 'none'`, `frame-ancestors 'none'`, `style-src 'self'`) in Playwright with `theme.js` `applyAdopter()` disabled.
4. **Full public-report redaction test:** Verify `issueUrl()` calls full `redact(..., { level: 'public', known, extraTerms, patterns })`, requires preview + confirmation, rejects `exportMode: "local-attach"` and subscription GUIDs, and strips `.core.windows.net`, `.vault.azure.net`, `.core.usgovcloudapi.net`, `.vault.usgovcloudapi.net`, `.scloud`, `.ic.gov`, IPv6, macOS `/Users/<user>`, multi-label `*.onmicrosoft.{com,us}`, ARM ID path segments, and short prefixes.
5. **Cost-calculator & teardown-order tests:** Verify 30-day snapshot-age warning, informed-consent checklist + `unknown` mandatory ceiling block, `writtenCostEstimate` + HSM soft-delete max-overrun formula, `dailyQuotaGb: 0.05` on every new workspace, ANF `4 TiB` template default label, `KeyVaultEnablePurgeProtection: false` lab-only gating, per-template `tags` schema matching + post-deploy RG tagging verification, exact captured `roleAssignmentIds[]` / `policyAssignmentIds[]` / `policyDefinitionIds[]` deletion (no broad-list deletion), exact Step 7 deletion order (incl. `AlwaysOn` RSV abort, Managed HSM `-InRemovedState` purge, `3` bounded `RoleDefinitionHasAssignments` retries), `-DiscardLastCopy` gate, and cross-sub residual check (`Get-AzKeyVault -InRemovedState`, `az keyvault list-deleted --resource-type hsm`).
6. **`federalavd-handoff/v1` offline schema test:** Validate both `exportMode: "local-attach"` and `"public-redacted"` fixtures against the hash-locked vendored `federalavd-handoff.schema.json`, confirming static pool-type/lab flags (runtime `ExternalAttach` mutation bans are tested in `avd-benchmark`).
7. **Snapshot extraction (PR CI offline) vs. upstream drift check (maintainer offline):** PR CI validates extraction against committed minimal fixtures inside `avd-ops` (zero external fetch, ADR 0003); a separate maintainer-only script checks `federalavd-schema-snapshot.json` against a local `Azure/FederalAVD` checkout (including `hostResouceGroupId`, `sizeTiB`, and billed defaults).
8. **Offline archive smoke test:** Extract and load the multi-file archive with zero network requests and zero missing relative paths.
9. **Accessibility & layout:** `axe-core` clean; visual check at `390 px` and `1440 px` (DS 3.1.0 horizontal `ol.wz-progress`), light and dark modes, on both public-host warning and offline modes.
