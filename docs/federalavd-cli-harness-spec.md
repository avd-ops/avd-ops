# FederalAVD PowerShell CLI orchestration harness specification

> **Community research project. Use at your own risk. No warranty.** Built on my own time for research and learning, not affiliated with, endorsed by, or supported by my employer or Microsoft. Do not run in production or against tenants that matter without testing in a dedicated lab subscription first. **Contributions and forks are welcome and encouraged**—see the [contribution guide](../site/index.html#contribute).

Status: proposed (`2026-12-23`, Round 1–3 red-team fixes applied), companion to [ADR 0064](knowledge/decisions/0064-federalavd-paste-back-deploy-stepper.md) and [docs/federalavd-deploy-stepper-spec.md](federalavd-deploy-stepper-spec.md).

This specification defines **`Invoke-FederalAvdDeploy.ps1`** (backed by **`FederalAvdDeploy.psm1`**), a single-command PowerShell 7+ orchestration harness that executes the exact same `Azure/FederalAVD` state machine, spend gates, security controls, and `federalavd-handoff/v1` contract as `/deploy/` (`site/deploy/`)—eliminating bidirectional copy-paste without modifying `Azure/FederalAVD` or introducing competing IaC.

---

## 1. Purpose, scope, and zero-coupling boundary

- **Home:** `avd-ops` (`scripts/deploy/Invoke-FederalAvdDeploy.ps1` and `scripts/deploy/FederalAvdDeploy.psm1`). No new repository ([ADR 0056](knowledge/decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.md)) and zero feature work inside maintenance-mode `avd-landing-zone` ([ADR 0053](knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md)).
- **Runtime target:** PowerShell 7+ (`pwsh`), targeting Windows, macOS, Linux (default maintainer experience per [ADR 0044](knowledge/decisions/0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md)), and Azure Cloud Shell (`pwsh`). Zero external TUI, JSON-Schema, or CLI binary dependencies are required at runtime; dependencies are limited strictly to standard `Az.*` modules (`Az.Accounts`, `Az.Resources`, `Az.Compute`, `Az.MarketplaceOrdering`, `Az.Network`, `Az.KeyVault`, `Az.DesktopVirtualization`, `Az.OperationalInsights`, `Az.RecoveryServices`, `Az.DataProtection`, `Az.NetAppFiles`). When an older `Az.KeyVault` module lacks Managed HSM `-InRemovedState` cmdlets, the harness calls **`Invoke-AzRestMethod -DefaultProfile $pinnedContext`** directly against the documented Azure Key Vault ARM REST API—eliminating any unpinned external `az` CLI dependency or `~/.azure` extension exposure.
- **Upstream boundary ([ADR 0003](knowledge/decisions/0003-the-family-ends-at-its-contracts.md)):** Never modifies `Azure/FederalAVD`, ships zero competing Bicep/ARM templates, and never executes sibling repositories directly.
- **v1 deployment paths:** Identical to `/deploy/`—`poc` (`deployments/hostpoolPoc/hostpoolPoc.json`), `standard` (`deployments/hostpools/hostpool.json`), and `automated` (`deployments/automatedHostPools/automatedHostPool.json`), plus optional `networking.json` (Step 3) and `sharedServices.json` (Step 4). All five v1 templates deploy at **subscription scope** (`New-AzSubscriptionDeployment`).
- **Out of scope (v1):** Image Management, custom Image Build, Secret/Top Secret air-gapped transfer packs, full-screen TUI widgets, automatic cloning/running of sibling repos, and any browser-based credentials.

---

## 2. Hybrid interaction model and CLI interface

Running `./scripts/deploy/Invoke-FederalAvdDeploy.ps1` with no configuration arguments walks **Steps 0–6** interactively via plain `Read-Host` prompts. Fresh deployments append a cryptographically random suffix (`>= 64` bits via `System.Security.Cryptography.RandomNumberGenerator`) to `labRunId`. After Step 6, the script prints the separate Step 7 dry-run command referencing the newly written `deploy-checkpoint.json` (teardown is intentionally isolated in its own parameter set). Passing `-ConfigFile` or `-Resume` runs repeatably (or with `-Unattended`) while preserving explicit spend consent, digest-bound approvals, subscription/tenant allowlist checks, teardown confirmation gates, and in-shell `secureString` supply.

### Parameter sets

Explicit PowerShell `ParameterSetName` groups prevent conflicting flags:

- **`Interactive`** (default): no `-ConfigFile`, `-Resume`, or `-Teardown`; walks Steps 0–6 interactively.
- **`Config`**: requires `-ConfigFile`; allows `-Unattended`, `-ApproveEstimate`, `-ApproveEstimateDigest`, `-ApprovalExpiresUtc`, `-ConfirmManagedHsmSoftDeleteBilling`, `-GoBatchRef`, `-AllowSmallUnknownCeiling`, `-SmallCeilingJustification`, `-AllowExtendedDeadline`, `-ApprovedKeyVaults`.
- **`Resume`**: requires `-Resume`; forbids `-ConfigFile`; allows `-TenantId`, `-ApprovedSubscriptions`, `-Unattended`, `-ApproveEstimate`, `-ApproveEstimateDigest`, `-ApprovalExpiresUtc`, `-ConfirmManagedHsmSoftDeleteBilling`, `-GoBatchRef`, `-AllowSmallUnknownCeiling`, `-SmallCeilingJustification`, `-ApprovedKeyVaults`.
- **`Teardown`**: requires `-Teardown`; forbids `-ConfigFile`; accepts `-Resume` (mandatory when `-Unattended` is set; when interactive `-Teardown` omits `-Resume`, scans `~/.avd-ops/runs/*/deploy-checkpoint.json` for explicit operator selection and fails closed if none exist), `-TenantId`, `-ApprovedSubscriptions`, `-Execute`, `-DiscardLastCopy`, `-Unattended`. `-Execute` and `-DiscardLastCopy` belong exclusively to `Teardown`.

### Parameters

| Parameter | Type | Default | Parameter Sets | Purpose |
| --- | --- | --- | --- | --- |
| `-ConfigFile` | `string` | *(none)* | `Config` | Path to a `deploy-config/v1` JSON file exported from `/deploy/` or authored locally (validated against `site/deploy/deploy-config.schema.json`). |
| `-IntakeFile` | `string` | *(none)* | `Interactive`, `Config` | Optional Step 0 local JSON (`avd-assess` `C19` interrogation bundle or `avd-current-state` `C11` facts). |
| `-FederalAvdPath` | `string` | *(prompt / cwd)* | `Interactive`, `Config`, `Resume` | Local `Azure/FederalAVD` checkout verified fail-closed against exact pinned 40-char SHA, `origin`, hardened `git` config, index flags, blob hashes, and clean working tree (mutating `cwd` requires confirmation). |
| `-Resume` | `string` | *(none)* | `Resume`, `Teardown` | Path to an existing `deploy-checkpoint.json` validated against `site/deploy/deploy-checkpoint.schema.json` to reconcile live ARM state and continue from the next incomplete step (or run Step 7). Mandatory in `Teardown` when `-Unattended` is set. |
| `-TenantId` | `string` | *(from config / prompt)* | `Resume`, `Teardown` | Explicit tenant GUID required alongside `-ApprovedSubscriptions` in `-Unattended` `-Resume` or `-Teardown`; verified against both live context and checkpoint. |
| `-ApprovedSubscriptions` | `string[]` | *(from config / prompt)* | `Resume`, `Teardown` | Explicit subscription GUID allowlist required alongside `-TenantId` for unattended `-Resume` or `-Teardown` (otherwise prompts for operator confirmation). |
| `-ApprovedKeyVaults` | `string[]` | *(none)* | `Interactive`, `Config`, `Resume` | Explicit Key Vault name allowlist required for `-UseKeyVaultLookup` in `-Unattended` mode (interactive mode confirms each vault/secret ref). |
| `-Teardown` | `switch` | `$false` | `Teardown` | Run Step 7 ordered multi-RG/KV/HSM teardown in **dry-run mode by default** (prints the ordered plan and mutates nothing unless `-Execute` is also supplied). |
| `-Execute` | `switch` | `$false` | `Teardown` | Actually execute Step 7 `-Teardown` mutations (never conflated with PowerShell `-Confirm:$false` or `-WhatIf`). Still gated on live-verified out-of-band lab marker, live deployment-op ownership, `-DiscardLastCopy`, and approved subscriptions. |
| `-DiscardLastCopy` | `switch` | `$false` | `Teardown` | Required by `AGENTS.md` before `-Teardown -Execute` deletes logs, evidence, or backups. |
| `-Unattended` | `switch` | `$false` | `Config`, `Resume`, `Teardown` | Explicit non-interactive mode (never inferred solely from omitted flags). Forbids any `Read-Host` prompt and enforces deterministic exit behavior (Section 6). |
| `-LivePricing` | `switch` | `$false` | `Interactive`, `Config`, `Resume` | Opt-in live Azure Retail Prices API query for Commercial meters (Section 4). |
| `-OutputPath` | `string` | `~/.avd-ops/runs/<labRunId>/` | All | Directory for checkpoint JSON, temp parameter files, handoffs, `summary.md`, and optional structured masked log. **Refuses git working trees** unless `-AllowInRepo`. |
| `-AllowInRepo` | `switch` | `$false` | All | Explicit override for the git working-tree output refusal (never recommended for real runs; writes only `summary-public-redacted.md` inside the repo). |
| `-Log` | `switch` | `$false` | All | Opt-in **structured write-through masked logger** inside `-OutputPath` (replaces `Start-Transcript`; pre-created `0600`/ACL-hardened file; refuses `-Debug`; see Section 5). |
| `-HeadlessDeviceCode` | `switch` | `$false` | All | Opt-in device-code login for headless terminals (local runs default to interactive browser/WAM sign-in). |
| `-UseKeyVaultLookup` | `switch` | `$false` | `Interactive`, `Config`, `Resume` | Supply active `secureString` parameters via `(Get-AzKeyVaultSecret).SecretValue` (never `-AsPlainText`) after confirming vault intent/allowlist, checking `Enabled`/`NotBefore`/`Expires`, pinning context, and verifying vault subscription/tenant membership. |
| `-ApproveEstimate` | `decimal` | *(none)* | `Config`, `Resume` | Pre-approved finite positive ceiling USD (`[decimal]`, bounded by contract upper sanity cap); fails closed if computed `totalCeilingUsd` exceeds it or if invalid. |
| `-ApproveEstimateDigest` | `string` | *(none)* | `Config`, `Resume` | Required in `-Unattended` mode: lowercase 64-char SHA-256 hex digest matching `estimateDigest = SHA-256(canonical resolvedConfig + written-cost-estimate/v2)` (prevents replaying an approval across different configs or subscriptions). |
| `-ApprovalExpiresUtc` | `string` | *(none)* | `Config`, `Resume` | Optional ISO-8601 UTC `Z` expiry timestamp bounding unattended approval validity (validated via `Test-IsoUtcTimestamp`). |
| `-ConfirmManagedHsmSoftDeleteBilling` | `switch` | `$false` | `Config`, `Resume` | Required dedicated acknowledgment when resolved effective defaults activate `CustomerManagedHSM` (including `automated` defaults and `fslogixKeyManagementStorage` `*HSM*` modes). |
| `-GoBatchRef` | `string` | *(none)* | `Config`, `Resume` | Auditable operator attestation tag matching `\Ago batch [A-Za-z0-9._-]+ \$[0-9]+(\.[0-9]{1,2})?\z` (rejects bare `go`) whose parsed USD amount must be `>= totalCeilingUsd`. Required in `-Unattended` mode; note that a CLI flag is an audit tag, not cryptographic proof of owner typing. |
| `-AllowSmallUnknownCeiling` | `switch` | `$false` | `Config`, `Resume` | Explicit CLI opt-in required whenever an `unknown` meter ceiling falls below its pinned `minFloorUsd` (replaces self-bypassing JSON flags). |
| `-SmallCeilingJustification` | `string` | *(none)* | `Config`, `Resume` | Mandatory non-empty rationale (max 240 chars, control/ANSI stripped) recorded in `writtenCostEstimate` when `-AllowSmallUnknownCeiling` is used. |
| `-AllowExtendedDeadline` | `switch` | `$false` | `Config` | Explicit CLI opt-in required in `-Unattended` mode when `teardownDeadlineUtc` exceeds the contract-pinned lab maximum (`14` days); requires justification recorded in checkpoint. |

Secrets (`virtualMachineAdminUserName`, `virtualMachineAdminPassword`, `domainJoinUserPrincipalName`, `domainJoinUserPassword`) are **never** accepted as CLI parameters (preventing exposure in process lists, shell history, and logs).

The entry-point script MUST carry full comment-based help passing `scripts/ops/Check-PsHelpParity.ps1` (blank line before `<#`, non-empty `.SYNOPSIS`, complete `.PARAMETER` parity, zero orphaned `.PARAMETER` entries, zero AST parse errors).

### Uniform untrusted-JSON parsing (`Read-DeployJsonSafe`)

Every JSON input (`-IntakeFile`, `-ConfigFile`, `-Resume`, and live pricing payloads) MUST pass through `Read-DeployJsonSafe`:

1. **Single-handle bounded read (no TOCTOU):** Validate the path via `Assert-SafeLocalPath` (Section 5), verify it is a regular leaf file (`Test-Path -LiteralPath <p> -PathType Leaf`), reject device paths (`\\.\`, `\\?\`, `/dev/`, `/proc/`), named pipes, FIFOs, and UNC paths. Open a single `System.IO.FileStream` and read at most `maxJsonBytes + 1` (`524289`) bytes using a hard byte counter—reject immediately if exceeded. Parse strictly from that same in-memory buffer.
2. **Strict `JsonDocument` configuration:** Decode with strict UTF-8 (`new UTF8Encoding($false, $true)` — `throwOnInvalidBytes = true`; reject stray BOM if disallowed by schema). Parse using `System.Text.Json.JsonDocument` with `JsonDocumentOptions`:
   - `MaxDepth = 12`
   - `CommentHandling = Disallow`
   - `AllowTrailingCommas = false`
   Treat the validated `JsonDocument` as the **sole** source of parsed values—never re-parse with `ConvertFrom-Json`.
3. **Duplicate, reserved & control-char key rejection:** Walk every decoded property name recursively and reject:
   - Duplicate keys (case-insensitively, preventing `"isLab":false,...,"isLab":true` parser-differential smuggling across PowerShell's case-insensitive property lookup).
   - Prototype-pollution and PowerShell-reserved keys (`__proto__`, `constructor`, `prototype`, `psobject`, `psbase`, `psadapted`, `psextended`, `pstypenames`) case-insensitively (catching Unicode-escaped forms like `\u005f\u005fproto\u005f\u005f`).
   - Keys containing non-ASCII characters, NUL, or C0/C1 control characters.
4. **Schema & semantic validation:** Validate via `Test-DeployJsonSchema` (Section 3), contract pattern checks (`deploy-contract.json` `patterns.*`), semantic `armResourceId` segment/provider checks, and semantic ISO-8601 UTC validation (`Test-IsoUtcTimestamp`, Section 3).
5. **Secret-masked & ANSI-stripped diagnostics:** Strip C0/C1 control chars and ESC (`\x1b`) and run `maskDeploySecrets` over any untrusted string before logging, displaying, writing to Markdown, or returning error diagnostics.

---

## 3. Shared single source of truth (`deploy-contract.json`), schemas, and `/deploy/` bridge

To prevent JavaScript (`site/deploy/deploy-core.js`) and PowerShell (`scripts/deploy/FederalAvdDeploy.psm1`) from drifting:

1. **Shared contract file (`site/deploy/deploy-contract.json`):** Extract canonical definitions currently hardcoded in `deploy-core.js`:
   - `pinnedRepoUrl`: `https://github.com/Azure/FederalAVD`
   - `pinnedSha40`: exact 40-char commit SHA matching `federalavd-schema-snapshot.json`
   - `retailPricesApiVersion`: `"2023-01-01-preview"`
   - `pathMatrix`: per-path templates, allowed clouds, allowed `identitySolutions`, `tagParamShape` (`networking` = `flat`; `sharedServices`, `hostpoolPoc`, `hostpool`, and `automatedHostPool` = `scoped-resourceGroups`), defaults (`keyManagementDisks`, `failedSessionHostCleanupPolicy`, `deployFSLogixStorage`, `enableMonitoring`)
   - `stageTemplates`: stage-to-template-path and `tagParamShape`
   - `patterns`: **unanchored** whole-string regex cores with explicit case-sensitivity flag (`{ core, caseSensitive }`)—never storing `\z` inside the JSON file because `\z` matches literal `z` (or throws under `/u`) in JS `RegExp`. Each loader applies runtime anchors: `^...$` (without `m` flag) in JavaScript and `\A...\z` in .NET/PowerShell (`RegexOptions.CultureInvariant`, `matchTimeout = 100 ms`, `NonBacktracking` where supported). Covers `sha40`, `guid`, `keyVaultName`, `secretName`, `rgName`, `prefix`, `region`, `labRunId`, `armResourceId` (strict safe character class banning backticks, `$()`, `;`, `|`, `&`, `*`, `?`, `\`, `..`, and control chars; parsed semantically per field for expected provider/type and approved subscription GUID), `vmSize`, `ipv4`, and `policyOrRoleId`.
     - **Clear separation from JSON Schema `pattern`:** Shared `deploy-contract.json` `patterns.<name>` cores are whole-string assertions. Draft 2020-12 `pattern` preserves standard unanchored **search** semantics (schemas explicitly write `^...$` when whole-string validation is intended; CI lint forbids unanchored or alternation-with-anchor patterns like `^a$|^b$` in committed schemas).
   - `regexVectors`: shared positive and negative test vectors per pattern (including uppercase/lowercase variants, trailing `\n`, and trailing literal `z`) verified identically by Node and Pester.
   - `azureDnsSuffixes`: shared list of commercial and sovereign DNS suffixes (`windows.net`, `azure.net`, `usgovcloudapi.net`, `microsoft.scloud`, `eaglex.ic.gov`, `azurewebsites.net`, `azurewebsites.us`, `database.windows.net`, `servicebus.windows.net`, `wvd.microsoft.com`, `wvd.azure.us`, `azurecr.io`, `cloudapp.azure.com`, `cloudapp.usgovcloudapi.net`) used by both JS and PowerShell public-redaction checks.
   - `meterDefinitions`: declarative meter-line catalog where every entry carries `meterKey`, `category` (`active | standing | usage | cleanup`), **mutually exclusive** `billingAggregation` (`activeHourly | standingDaily | fixedMonthly | usageQuantity`), `fixedHorizonMode` (`prorateAfterFirstMonth | ceilMonth` when `fixedMonthly`), `unit`, `billingUnitQuantity`, `quantitySource`, `quantityPeriod` (`hour | day | month`), `tierMode` (`flat | graduated`), `armFilterSpec` (documented Retail Prices API filterable properties + template substitutions validated against `patterns.*`), `minFloorUsd`, and `note`.
   - `cleanupDefaults`: pinned canonical defaults (`survivorHoldHours: 24`, `retryBufferUsd: 5.00`, `shortMonthDivisorHours: 672`, `shortMonthDivisorDays: 28`).
   - `safeLimits`: `maxJsonBytes: 524288`, `maxJsonDepth: 12`, `maxEstimateUsdSanity: 100000`, `snapshotWarnDays: 30`, `livePriceTtlMinutes: 60`, `defaultDailyQuotaGb: 0.05`, `defaultLogRetentionDays: 30`, `anfPoolSizeTiBDefault: 4`, `hsmMinRetentionDays: 7`, `hsmPurgeProtectedDefaultRetentionDays: 90`, `defaultLabTtlHours: 72`, `maxLabDeadlineDays: 14`, `maxLivePricePages: 5`, `maxLivePriceRequests: 15`, `livePriceBudgetSeconds: 30`, `ceilingMonthDays: 31`, `ceilingMonthHours: 744`, `regexTimeoutMs: 100`.
2. **Committed `deploy-config/v1` schema (`site/deploy/deploy-config.schema.json`, Draft 2020-12):**
   - Sets `$schema: "https://json-schema.org/draft/2020-12/schema"` and **`additionalProperties: false` on every object schema** (including nested maps). Every string carries `maxLength` and safe pattern; maps restrict keys via `propertyNames`.
   - Enumerates allowed properties: `schema` (`const: "deploy-config/v1"`, req), `federalAvdRef` (`sha40`, req), `labRunId` (`labRunId`, req), `path` (`poc | standard | automated`, req), `cloud` (`commercial | usgov`, req), `location` (`region`, req), `tenantId` (`guid`, req), `approvedSubscriptions` (unique `guid[]`, `minItems: 1`, req), `targetSubscriptionId` (`guid`, req), `identifier` (`prefix`, req), `virtualMachineNamePrefix` (`prefix`, req), `identitySolution` (req, constrained by `path`), `isLab` (`boolean`, req), `teardownDeadlineUtc` (ISO-8601 UTC `Z`, req), `horizonDays` (`integer >= 1`, default `31`), `sessionHostCount` (`integer >= 1`), `virtualMachineSize` (`vmSize`), `deployNetworking`, `defaultRouting` (`default | nva | nat`, matching pinned `Azure/FederalAVD` `networking.bicep`), `nvaIpAddress` (`ipv4`, req when `defaultRouting == "nva"`), `deployDDoSNetworkProtection`, `virtualNetworkGatewayOnHub`, `existingVnetResourceId`, `existingSubnetResourceId`, `deploySharedServices`, `deployFSLogixStorage`, `storageBackend` (`azureFiles | anf`), `fslogixShardOptions` (`maxLength`, safe pattern), `fslogixKeyManagementStorage` (`PlatformManaged | CustomerManaged | CustomerManagedHSM`), `enableMonitoring`, `reuseExistingLogAnalyticsWorkspace`, `existingLogAnalyticsWorkspaceResourceId`, `estimatedMonthlyIngestionGb` (`exclusiveMinimum: 0`), `logAnalyticsOverrunUsd` (`minimum: 0`), `usageAssumptions` (`propertyNames` enum/pattern → non-negative number), `reuseExistingKeyVault`, `keyVaultEnablePurgeProtection`, `keyVaultRetentionInDays` (`7..90`), `keyManagementDisks`, `hsmRetentionDays` (`7..90`), `enableVmAutoShutdown`, `autoShutdownOptOutReason` (`maxLength: 240`, safe pattern), `externalAttachEligible`, `unknownCeilings` (`propertyNames` matching `meterKey` → `exclusiveMinimum: 0`; no self-bypass key), `keyVaultSecretRefs` (`propertyNames` enum of the 4 allowed secret parameter names → `{ vaultName, secretName }`, `additionalProperties: false`).
   - Explicitly forbids `virtualMachineAdminUserName`, `virtualMachineAdminPassword`, `domainJoinUserPrincipalName`, `domainJoinUserPassword`, and any other `secureString` key (`additionalProperties: false` plus `not: { required: [...] }`).
   - Enforces `allOf`/`if`/`then` constraints (`automated` → `commercial` and not `EntraId`; `isLab: false` → `externalAttachEligible: false` and `keyVaultEnablePurgeProtection: true`; `defaultRouting: "nva"` → requires `nvaIpAddress`).
3. **Committed `deploy-checkpoint/v1` schema (`site/deploy/deploy-checkpoint.schema.json`, Draft 2020-12):**
   - `additionalProperties: false` at root and **every** nested object.
   - Required top-level fields: `schema` (`const: "deploy-checkpoint/v1"`), `labRunId`, `federalAvdRef`, `path`, `cloud`, `tenantId`, `approvedSubscriptions[]`, `isLab`, `teardownDeadlineUtc`, `resolvedConfig` (complete immutable validated `deploy-config/v1` snapshot persisted before Step 3; upgrades of `schema` or `federalAvdRef` across `-Resume` are refused fail-closed), `resolvedConfigDigest` (SHA-256 of canonical `resolvedConfig`), `estimateDigest` (SHA-256 of canonical `resolvedConfig + written-cost-estimate/v2`), optional `checkpointHmac` (local defense-in-depth HMAC keyed from `~/.avd-ops/keys/`, `0600`/ACL—disclosing that it guards against accidental/offline edits, not a same-user attacker), `stages` (each with `stage`, bounded `deploymentName`, `subscriptionId`, `location`, `status`: `started | accepted | creating | running | succeeded | failed | canceled | other`, `startedAtUtc`, `completedAtUtc`, masked error codes only—never raw ARM `statusMessage`—and typed nonsecret **`outputs`** container required before transitioning to `succeeded`), `createdResourceGroups[]` (full ARM RG IDs), `taggedOwnedResources[]`, `roleAssignmentIds[]`, `roleDefinitionIds[]`, `policyAssignmentIds[]`, `policyDefinitionIds[]`, `keyVaults[]`/`managedHsms[]` (`{ resourceId, name, location, subscriptionId }`), `blockedResources[]`/`blockedResourceGroups[]` (`{ resourceId, reason (maxLength 240), scheduledPurgeDateUtc }`), `completedTeardownSteps[]`, `cachedLivePrices` (`{ pricedAtUtc, apiVersion, items[] }` with `additionalProperties: false` and bounded strings), and `writtenCostEstimate` (`written-cost-estimate/v2`).
4. **Zero-dependency PowerShell JSON Schema validator (`Test-DeployJsonSchema`) & semantic UTC parser (`Test-IsoUtcTimestamp`):**
   - Implemented inside `FederalAvdDeploy.psm1` using only `System.Text.Json.JsonDocument`.
   - Three explicit keyword buckets:
     1. **Implemented validation keywords:** `type`, `const`, `enum`, `required`, `properties`, `propertyNames`, `items`, `uniqueItems`, `minItems`, `maxItems`, `maxProperties`, `maxLength`, `minimum`, `exclusiveMinimum`, `maximum`, `pattern` (preserving unanchored Draft 2020-12 search semantics with `CultureInvariant` + `100 ms` `matchTimeout`; CI lint rejects alternation-with-anchor patterns), `additionalProperties`, `not`, `$defs`, `$ref` (local `#/$defs/...`), and `allOf` with `if`/`then`.
     2. **Recognized metadata / annotations (accepted, non-failing):** `$schema`, `$id`, `title`, `description`, `default`, `$comment`.
     3. **Unsupported keywords:** fail closed at schema-load time.
   - **Semantic timestamp validator (`Test-IsoUtcTimestamp`):** Invariant-culture `DateTimeOffset.TryParseExact` enforcing explicit terminal `Z`, valid calendar date/time (including leap years), 0–7 fractional-second digits, and comparison against a single captured `$nowUtc`. Fresh deploys require `teardownDeadlineUtc > $nowUtc` and `<= $nowUtc + 14 days` in `-Unattended` unless `-AllowExtendedDeadline` with justification is supplied. `-Resume` and `-Teardown` accept past timestamps so overdue runs can be flagged or torn down.
5. **Consumers:** `scripts/deploy/build-deploy-data.mjs` bundles `deploy-contract.json`, `deploy-config.schema.json`, and `deploy-checkpoint.schema.json` with `federalavd-schema-snapshot.json` and `retail-prices.snapshot.json` into `site/deploy/deploy-data.js` (zero `fetch()`). `FederalAvdDeploy.psm1` reads those files plus `site/deploy/federalavd-handoff.schema.json` directly from disk.
6. **`deploy-config/v1` bridge in `/deploy/`:**
   - Add an **Export CLI config (`deploy-config.json`)** button in `site/deploy/index.html` plus two copyable variants:
     - **Local checkout:** `pwsh -NoProfile -File scripts/deploy/Invoke-FederalAvdDeploy.ps1 -ConfigFile ./deploy-config.json`
     - **Standalone Azure Cloud Shell:** `$avdOpsSha` MUST match a signed release tag published in `avd-ops` GitHub release notes (documenting the web-origin trust model that a compromised site could display an altered SHA). Neutralize system/global git config, reject symlinks/reparse points, verify local config denylist, index flags, and blob hashes, and invoke via resolved absolute path after explicit upload/inline-staging of `./deploy-config.json`:
       1. Upload downloaded `deploy-config.json` via **Manage files → Upload** to `./deploy-config.json` (or save via single-quoted here-string + `Set-Content -LiteralPath ./deploy-config.json -Encoding utf8`).
       2. Run:
       ```powershell
       $avdOpsSha = '<pinned-avd-ops-40-char-sha-from-signed-release>'
       $nullDev = if ($IsWindows) { 'NUL' } else { '/dev/null' }
       $env:GIT_CONFIG_NOSYSTEM = '1'; $env:GIT_CONFIG_GLOBAL = $nullDev; $env:GIT_TERMINAL_PROMPT = '0'
       $gitBase = @('-c',"core.hooksPath=$nullDev",'-c','core.fsmonitor=false','-c','core.useBuiltinFSMonitor=false','-c','core.pager=cat','-c','filter.lfs.process=','-c','filter.lfs.smudge=','-c','filter.lfs.required=false','-c','credential.helper=','-c','include.path=','-c','core.symlinks=false','-c','submodule.recurse=false','-c','fetch.recurseSubmodules=false','-c','protocol.allow=never','-c','protocol.https.allow=always','-c','http.sslVerify=true')
       $repoDir = [IO.Path]::GetFullPath((Join-Path (Get-Location).Path 'avd-ops'))
       $cfgPath = [IO.Path]::GetFullPath((Join-Path (Get-Location).Path 'deploy-config.json'))
       if (-not (Test-Path -LiteralPath $cfgPath -PathType Leaf)) { throw 'deploy-config.json must be a regular file.' }
       if (-not (Test-Path -LiteralPath $repoDir)) {
         & git @gitBase clone --no-checkout https://github.com/avd-ops/avd-ops.git $repoDir
         if ($LASTEXITCODE -ne 0) { throw 'git clone failed.' }
         & git -C $repoDir @gitBase fetch --depth 1 origin $avdOpsSha
         if ($LASTEXITCODE -ne 0) { throw 'git fetch failed.' }
         & git -C $repoDir @gitBase checkout --detach $avdOpsSha
         if ($LASTEXITCODE -ne 0) { throw 'git checkout failed.' }
       }
       $repoItem = Get-Item -LiteralPath $repoDir -Force
       $gitItem = Get-Item -LiteralPath (Join-Path $repoDir '.git') -Force
       if ($repoItem.Attributes -band [IO.FileAttributes]::ReparsePoint -or $gitItem.PSIsContainer -eq $false -or $gitItem.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Symlink/reparse point or non-directory .git rejected.' }
       $badCfg = & git -C $repoDir @gitBase config --local --list | Where-Object { $_ -match '^(url\..*\.(insteadOf|pushInsteadOf)|filter\.|http\.extraHeader|http\..*proxy|include\.|credential\.)' }
       if ($badCfg) { throw "Forbidden local git config detected: $badCfg" }
       $origin = & git -C $repoDir @gitBase remote get-url origin
       if ($LASTEXITCODE -ne 0 -or $origin -notmatch '\Ahttps://github\.com/avd-ops/avd-ops(\.git)?\z') { throw "Unexpected origin: $origin" }
       $head = & git -C $repoDir @gitBase rev-parse HEAD
       if ($LASTEXITCODE -ne 0 -or $head -cne $avdOpsSha) { throw "HEAD mismatch: $head" }
       $hidden = & git -C $repoDir @gitBase ls-files -v | Where-Object { $_ -cmatch '^[hS] ' }
       if ($hidden) { throw 'assume-unchanged/skip-worktree entries detected.' }
       $dirty = & git -C $repoDir @gitBase status --porcelain --ignored | Where-Object { $_ -notmatch '^!! (\.vscode/|\.DS_Store)$' }
       if ($LASTEXITCODE -ne 0 -or $dirty) { throw 'Working tree is not clean.' }
       $scriptPath = [IO.Path]::GetFullPath((Join-Path $repoDir 'scripts/deploy/Invoke-FederalAvdDeploy.ps1'))
       pwsh -NoProfile -File $scriptPath -ConfigFile $cfgPath
       ```

---

## 4. Step 2 preflight, pricing, opt-in `-LivePricing`, and spend gate

### Complete Step 2 preflight (across all `approvedSubscriptions`)

Before Step 3 mutates any resource, Step 2 runs read-only preflight checks using explicit `-DefaultProfile $pinnedContext`:

1. **Out-of-band `isLab` verification:** Verify `isLab = true` against an out-of-band lab marker before allowing purge-protection disablement, `externalAttachEligible`, or teardown purge—either a subscription tag (`avdops-lab-subscription=true`) OR an entry inside a local interactively created `~/.avd-ops/lab-subscriptions.json` (`0600`/ACL-hardened). Fail closed in `-Unattended` mode if the marker is absent.
2. **Excess-privilege warning:** Detect and warn if the active principal holds `Owner` or subscription-wide `User Access Administrator` (recommending PIM just-in-time activation for Steps 3–5 and Step 7).
3. **Compute VM quotas:** Query `Get-AzVMUsage` and sum **`Total Regional vCPUs`** separately from each distinct SKU family across Steps 4 and 5 (incl. `hostpoolPoc` 2x hosts when FSLogix is enabled, `deploymentResourceGroup` helper VMs, and surge/`KeepOne` headroom).
4. **SKU availability, restrictions & Marketplace terms:** Check `Get-AzComputeResourceSku` zone/region restrictions (incl. `usgov`), Automated Host Pool preview allowlisting, and `Az.MarketplaceOrdering` `Get-AzMarketplaceTerms` where a Marketplace image is selected.
5. **Network CIDR minimums & IP headroom:** Validate subnet CIDR sizes (`/26` Azure Bastion, `/27` VPN/ExpressRoute Gateway, `/28` ANF delegated subnet) and available IP headroom.
6. **Disk, network, storage, ANF, and HSM quotas:** Check Managed Disks, Public IP, NAT Gateway, Storage Account, NetApp Files capacity pool (`4 TiB` pinned minimum), and Managed HSM regional instance / soft-delete slot quotas where enabled.
7. **Soft-deleted name collisions:** Check `Get-AzKeyVault -InRemovedState` and `Get-AzKeyVaultManagedHsm -InRemovedState` (falling back to `Invoke-AzRestMethod -DefaultProfile $pinnedContext` against the Key Vault ARM REST API if an older `Az.KeyVault` lacks HSM `-InRemovedState`).
8. **Resource provider registration:** Verify registration state for `Microsoft.DesktopVirtualization`, `Microsoft.Compute`, `Microsoft.Network`, `Microsoft.Storage`, `Microsoft.KeyVault`, `Microsoft.OperationalInsights`, `Microsoft.Insights`, `Microsoft.ManagedIdentity`, `Microsoft.NetApp`, `Microsoft.RecoveryServices`, `Microsoft.DataProtection`, and `Microsoft.Authorization`. Fail closed if a required RP is not `Registered`.
9. **Referenced resource live verification:** Parse every `existing*ResourceId` semantically for expected provider/type and approved subscription GUID, then verify existence and tenant ownership via `Get-AzResource -DefaultProfile $pinnedContext`.

### Pricing sources

- **Default (offline-first):** Reads `site/deploy/retail-prices.snapshot.json` with zero HTTP calls (works offline, air-gapped, and in Azure US Government). Emits a staleness warning if `pricedAtUtc` is older than `30` days (`snapshotWarnDays`). Fill missing Commercial standing meters (`natGateway:Standard`, disks, Azure Files, private endpoints) in the implementation PR.
- **Opt-in `-LivePricing` (Commercial only):**
  - Sends unauthenticated HTTPS `GET` strictly to:
    ```text
    https://prices.azure.com/api/retail/prices?api-version=2023-01-01-preview&currencyCode='USD'&meterRegion='primary'&$filter=<documented filterable properties only>
    ```
    (`api-version` pinned in `deploy-contract.json`; `currencyCode` and `meterRegion` are top-level query parameters, validated locally on every returned item alongside `isPrimaryMeterRegion`).
  - Uses **`System.Net.Http.SocketsHttpHandler`** configured with `SslProtocols = Tls12 | Tls13` (no custom certificate callback), `UseCookies = false`, `Credentials = null`, `PreAuthenticate = false`, `AllowAutoRedirect = false`, and capped `MaxResponseHeadersLength`. Enforces the `524288`-byte cap on the **decompressed** stream (preventing compression bombs) and parses strictly with `JsonDocument` (`MaxDepth = 12`, `CommentHandling = Disallow`, `AllowTrailingCommas = false`).
  - Builds `$filter` strictly from contract `armFilterSpec` templates, validating substituted values (`armSkuName`, `armRegionName`) against `patterns.vmSize`/`patterns.region` and escaping OData single quotes (`'` → `''`) prior to URI encoding.
  - **Paid & tier selection (`tierMinimumUnits`):** Determine paid status from `retailPrice > 0` and billing terms—never discard a valid base tier solely because `tierMinimumUnits == 0`. Evaluate graduated tiers separately using `tierMinimumUnits` and modeled consumption quantity.
  - **Price sanity check:** Parse `retailPrice` as `[decimal]` invariant culture; reject non-finite, negative, or values exceeding sanity bounds (triggering atomic snapshot fallback).
  - **Strict `NextPageLink` validation:** Check `Uri.IsWellFormedUriString`, `Scheme == 'https'`, ordinal-ignore-case `Host == 'prices.azure.com'` (no trailing dot), `Port == 443`, empty `UserInfo`, empty `Fragment`, `AbsolutePath == '/api/retail/prices'`, and assert `api-version`, `currencyCode`, `meterRegion`, and `$filter` **equal** the original query (only `$skip` may differ).
  - Caps at `maxLivePricePages: 5` per meter, `maxLivePriceRequests: 15` total, `10s` per request, and `30s` total wall-clock budget; honors `429 Retry-After` (max 2 retries).
  - **Unique match & atomic fallback:** Require exactly `1` applicable tier/item match per meter (or deterministic graduated-tier brackets). Any error, redirect, timeout, budget exhaustion, oversized/decompressed/deep payload, truncation, or `usgov` cloud triggers an **all-or-nothing atomic fallback** to `retail-prices.snapshot.json`.
  - **Unit preservation & normalization:** Preserve native units (`1 Hour`, `1/Day`, `1/Month`, `1 GiB/Hour`, `1 GiB/Month`, `1 GB`, `1 GB/Month`, `10K`, `1M`; fail closed on unrecognized units). Hourly → `* 744`; daily → `* 31`; fixed monthly stays native; consumption units (`1 GB`, `10K`, `1M`) compute strictly via `(monthlyQuantity / billingUnitQuantity) * retailPrice` (with graduated brackets when applicable). Monthly-allowance-to-hourly cleanup conversions use the conservative short-month divisor **`28` days / `672` hours** (not `744`).
  - **TTL & `-Resume` re-check:** `60`-minute `livePriceTtlMinutes` TTL. On `-Resume`, expired live prices warn and refresh (if `-LivePricing`) or fall back to snapshot, then re-run the entire spend gate.

### Full meter-line model, `written-cost-estimate/v2`, and mandatory spend gate

- **Mutually exclusive `billingAggregation`:** Every `meterDefinitions` entry carries exactly one class (`activeHourly | standingDaily | fixedMonthly | usageQuantity`) so every meter contributes **once** to `horizonUsd`. Cleanup-only charges live strictly inside `maxCleanupOverrunUsd`.
- **Template-complete meters:**
  - **`activeHourly`:** session hosts (incl. `hostpoolPoc` 2x when FSLogix is enabled).
  - **`standingDaily`:** helper VMs (`Standard_D2ads_v5`/`Standard_B2s`), NAT Gateway, Static Public IP, Private Endpoints, Private DNS Zones, `NatGatewayFlowlogsV1`, Bastion / VPN or ER Gateway / DDoS, and Managed HSM hourly billing (triggered when resolved `keyManagementDisks` **or** `fslogixKeyManagementStorage` selects `*HSM*`).
  - **`fixedMonthly`:** OS disks, Recovery Services / Backup Vault base fees, `Azure/FederalAVD`'s pinned `4 TiB` ANF pool + Flexible throughput, and separate `fslogixLocalOffice*`/`fslogixRemote*` storage accounts.
  - **`usageQuantity`:**
    - **Routing / NVA invariant:** `networking.bicep` accepts `defaultRouting` ∈ `['default', 'nva', 'nat']` and routes `nva` to a pre-existing NVA/firewall IP (`nvaIpAddress`) rather than deploying Azure Firewall (fixture-backed invariant). Model incremental NVA/firewall processing/egress quantities when `defaultRouting == 'nva'`.
    - **Monitoring (new *and* reused workspaces):** Newly created workspaces model configured ingestion target as `dailyQuotaGb * 31` (`1.55 GB/month` at `0.05 GB/day`, per workspace, aligned with `PATH_MATRIX` `enableMonitoring`) **plus** explicit operator-approved `logAnalyticsOverrunUsd` (Microsoft Learn documents excess ingestion past daily cap remains billable). Reused workspaces (`reuseExistingLogAnalyticsWorkspace = true` and `enableMonitoring` true) emit an incremental meter from `estimatedMonthlyIngestionGb` (or blocking `unknown`) and **never** modify the reused workspace's cap or retention.
    - Other usage meters: Azure Files Provisioned v2 (IOPS, Throughput MiBPS, Overflow Snapshot, Soft-Deleted Usage), DCR `>50%`-drop, `>31`-day retention, Basic/Aux queries, alert rules, NAT GW & PE per-GB processing, Private DNS per-million queries, and inter-AZ/peering egress.
- **Managed HSM / CMK retention:** Tie `hsmRetentionDays` to `keyVaultRetentionInDays` (default `90`, `7..90`; CMK forces purge protection ON in upstream `automatedHostPool.bicep`). Gate both KV and HSM purge-protection disablement strictly to live-verified `isLab = true` on new lab RGs. Compute `hsmOverrunUsd` from resolved HSM rate (native hourly rate or `unknownCeilings['managedHsm:StandardB1'] / 672`).
- **Canonical `written-cost-estimate/v2` schema & exact formula:**
  - Fields: `schema: "written-cost-estimate/v2"`, `currency`, `horizonDays` (`>= 1`), `pricedAtUtc`, `priceSource`, `unknownCeilings`, `smallCeilingOverride`, `goBatchRef`, `estimateDigest`, `activeMonthlyUsd`, `standingMonthlyUsd`, `usageMonthlyUsd`, `activeHourlyUsd`, `standingDailyUsd`, `usageAssumedDailyUsd` (`usageMonthlyUsd / 31`), `fixedHorizonUsd` (per-meter sum: `fixedMonthlyUsd * max(1, horizonDays / 31)` for `prorateAfterFirstMonth` or `fixedMonthlyUsd * ceil(horizonDays / 31)` for `ceilMonth`), `horizonUsd` (`fixedHorizonUsd + activeHourlyUsd * 24 * horizonDays + standingDailyUsd * horizonDays + usageAssumedDailyUsd * horizonDays`), `hsmOverrunUsd` (`hsmCount * hsmRetentionDays * 24 * hsmOverrunHourlyUsd`), `backupSoftDeleteOverrunUsd`, `azureFilesSoftDeleteOverrunUsd`, `logAnalyticsOverrunUsd`, `survivorHoldUsd` (`survivorVmCount * survivorHoldHours * survivorHourlyUsd`, defaults `1` for `KeepOne`, `24h`), `anfOverrunUsd` (`anfRemainingMinimumHours * anfHourlyUsd`), `retryBufferUsd` (`5.00` default), `maxCleanupOverrunUsd` (sum of all 7 overrun terms), and `totalCeilingUsd` (`horizonUsd + maxCleanupOverrunUsd`).
- **Unknown ceilings & pinned `minFloorUsd`:** Require strictly positive (`exclusiveMinimum: 0`) ceilings for every `unknown` mandatory meter. Reject below `minFloorUsd` unless confirmed interactively or via `-AllowSmallUnknownCeiling -SmallCeilingJustification "<reason>"`.
- **Mandatory Log Analytics cap & retention (newly created `labRunId` workspaces only):** Inside `try/finally` (covering partial failures and `-Resume`), run `Set-AzOperationalInsightsWorkspace -DefaultProfile $pinnedContext -DailyQuotaGb 0.05 -RetentionInDays 30`, read back and verify both settings. Step 4 cap-verification failure is a **hard blocker** preventing Step 5 from executing (disclosing UTC reset, blind spot, and soft-cap overrun risk).
- **Digest-bound unattended approval:** Print `estimateDigest = SHA-256(canonical resolvedConfig + written-cost-estimate/v2)` in dry-run/interactive output. On **both** `-ConfigFile` and `-Resume` in `-Unattended`, require: (1) `[decimal]` `-ApproveEstimate` (`>= totalCeilingUsd` and `<= safeLimits.maxEstimateUsdSanity`), (2) `-ApproveEstimateDigest` matching `estimateDigest` (plus unexpired `-ApprovalExpiresUtc` if supplied), (3) `-ConfirmManagedHsmSoftDeleteBilling` whenever resolved defaults enable any `*HSM*` mode, and (4) `-GoBatchRef` matching `\Ago batch [A-Za-z0-9._-]+ \$[0-9]+(\.[0-9]{1,2})?\z` with amount `>= totalCeilingUsd`.
- **Disposable-lab deadline:** Validate `teardownDeadlineUtc` via `Test-IsoUtcTimestamp` (default `now + 72h` for `isLab = true`; max `14` days in `-Unattended` unless `-AllowExtendedDeadline` with justification). State explicitly that RG tags carry zero Azure-side enforcement, VM auto-shutdown ignores standing meters, and Azure Budgets lag 8–24 hours (alert-only).

---

## 5. Security, secrets, least-privilege RBAC, checkout verification, and `-OutputPath`

### Per-phase least-privilege RBAC table

| Phase | Minimum Azure RBAC / Scope | Elevation / Notes |
| --- | --- | --- |
| Step 2 preflight / Step 7 dry-run | `Reader` on `approvedSubscriptions` + `Key Vault Reader` (metadata) | Zero mutations; recommends PIM JIT activation for elevated phases below. |
| `-UseKeyVaultLookup` | `Key Vault Secrets User` on approved vault(s) | Read-only in-memory secret fetch after allowlist + sub/tenant + expiry check. |
| Steps 3–5 deploy | `Contributor` + ABAC-conditioned `Role Based Access Control Administrator` | Subscription-scoped `New-AzSubscriptionDeployment`. |
| Step 7.1–7.6 teardown (`-Execute`) | `Contributor` + `Key Vault Purge` / `Key Vault Administrator` + `Managed HSM Crypto User`/purge | Requires out-of-band lab marker + live deployment-op ownership + `-DiscardLastCopy`. |
| Step 7.7 RBAC/policy/RG cleanup | ABAC-conditioned `Role Based Access Control Administrator` (prefer over subscription-wide `User Access Administrator`) + `Resource Policy Contributor` + `Contributor` | Scoped strictly to verified `labRunId`-owned IDs; refuses deleting custom role definitions with non-owned assignments. |

### Guardrails

- **Named process-scoped context & explicit `-DefaultProfile`:** Call `Disable-AzContextAutosave -Scope Process` at startup (noting MSAL token cache may still persist under `~/.Azure` on shared hosts). Create a dedicated named context (`Set-AzContext -Name "avdops-$labRunId" -Scope Process -SubscriptionId <id> -TenantId <tid>`), pass **`-DefaultProfile $pinnedContext`** to **every** `Az.*` cmdlet (never relying on ambient context across polling/retries), and re-assert `Subscription.Id`, `Tenant.Id`, and `Environment.Name` after each call. Reject any subscription outside `approvedSubscriptions`.
- **Unified safe path guard (`Assert-SafeLocalPath`):** Applied to **every** local path parameter (`-OutputPath`, `-ConfigFile`, `-IntakeFile`, `-Resume`, `-FederalAvdPath`) and `labRunId`. Rejects Windows reserved device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1..9`, `LPT1..9`, superscript `COM¹²³`/`LPT¹²³`, `CONIN$`, `CONOUT$`), trailing dots/spaces, NTFS alternate data streams (`:` beyond drive letter), `\\?\`/`\\.\` device prefixes, `/dev/`/`/proc/` paths, and UNC paths.
- **Outside-repo guard & symlink/reparse checks:** Resolve non-existent paths with `[IO.Path]::GetFullPath()` and walk upward to the nearest existing ancestor; dereference symlinks/junctions/reparse points in `Test-IsInsideGitRepo` before checking upward for `.git`. Refuse git working trees unless `-AllowInRepo` is set. Detect OneDrive/cloud-synced paths (`$env:OneDrive*`) and warn interactively (or refuse in `-Unattended`).
- **Create-time permissions & owner checks (no post-create race):**
  - **Linux/macOS:** Create directories with `Directory.CreateDirectory(path, UnixFileMode.UserRead|UserWrite|UserExecute)` (`0700`) and files with `FileStreamOptions.UnixCreateMode` (`0600`).
  - **Windows:** Pass explicit `DirectorySecurity` on directory creation restricting access to current owner SID, `NT AUTHORITY\SYSTEM`, and `BUILTIN\Administrators` (inheritance disabled; strips `Users`, `Everyone`, `Authenticated Users`), explicitly set and verify current-SID owner on read-back, or fail closed.
  - Before **every** write or atomic rename, reject any symlink or reparse point on the target or any component under `-OutputPath`, verify pre-existing directories are owned by the current user with no broader permissions, and create temp files with `FileMode.CreateNew`.
- **Zero `secureString` persistence & template type assertion:** Never accept secrets as CLI args or write them to JSON/logs/summaries. Before passing any secret via `-TemplateParameterObject` (never inside `.parameters.json`), **assert from the pinned template JSON that the target parameter's `type` is `secureString`** (fail closed otherwise). Document clearly that `.NET` `SecureString` is unencrypted in memory on Linux/macOS. Guard `$null -ne $var` before calling `$var.Dispose()`, then `Remove-Variable`. Enforce via AST/PSScriptAnalyzer test that `ConvertFrom-SecureString -AsPlainText` and `NetworkCredential.Password` never appear in harness code.
- **Hardened `-UseKeyVaultLookup`:** Require interactive confirmation of every vault/secret ref OR an explicit `-ApprovedKeyVaults` allowlist in `-Unattended`. Restrict `keyVaultSecretRefs` keys via schema `propertyNames` enum to the four allowed secret parameter names. Pin context, verify `Get-AzKeyVault` `SubscriptionId` in `approvedSubscriptions` and matching `TenantId`, assert secret `Enabled = $true` and within `NotBefore`/`Expires`, fetch `.SecretValue`, and log only vault name, secret name, and version.
- **Structured write-through masked logger (replaces `Start-Transcript`):** When `-Log` is set, write structured JSON-lines/text strictly through `maskDeploySecrets` to a pre-created `0600`/ACL-hardened log file (zero `Start-Transcript` capture of raw host output, `Parameters`, or HTTP debug dumps). Force `$DebugPreference`, `$VerbosePreference`, and `$InformationPreference` to `SilentlyContinue`, and refuse `-Debug` when `-Log` is set. Expand `maskDeploySecrets` to cover:
  - JWTs (`eyJ[\w-]+\.[\w-]+\.[\w-]+`), `Bearer `, SAS params (`sig=`, `se=`, `sv=`), `AccountKey=`, `SharedAccessSignature`, connection strings, escaped JSON quotes (`\"`), unquoted `password`/`pwd`/`apiKey`, URL-safe base64 (`-`/`_`), and template secret parameter names.
  - **Run-scoped exact-value mask list:** Hold active `virtualMachineAdminUserName` and `domainJoinUserPrincipalName` in memory for exact-match scrubbing across all outputs/diagnostics, and never persist raw ARM `statusMessage` strings into checkpoints.
- **Immutable `Azure/FederalAVD` checkout guard (hardened `git` + integrity checks):**
  1. Validate `-FederalAvdPath` via `Assert-SafeLocalPath` (`-LiteralPath`); require confirmation before mutating caller's `cwd`.
  2. Require `.git` to be a real directory (not a symlink/reparse point or `gitdir:` file).
  3. Set `$env:GIT_CONFIG_NOSYSTEM = '1'`, `$env:GIT_CONFIG_GLOBAL = $nullDev`, `$env:GIT_TERMINAL_PROMPT = '0'`, use `--` separators, and pass `-c core.hooksPath=<NUL|/dev/null> -c core.fsmonitor=false -c core.useBuiltinFSMonitor=false -c core.pager=cat -c filter.lfs.process= -c filter.lfs.smudge= -c filter.lfs.required=false -c credential.helper= -c include.path= -c core.symlinks=false -c submodule.recurse=false -c fetch.recurseSubmodules=false -c protocol.allow=never -c protocol.https.allow=always -c http.sslVerify=true` (never `--recurse-submodules`), asserting `$LASTEXITCODE -eq 0`.
  4. Inspect `git config --local --list` and fail closed on `url.*.insteadOf`, `url.*.pushInsteadOf`, `filter.*`, `http.extraHeader`, `http.*proxy`, `include.*`, or `credential.*`.
  5. Assert `remote get-url origin` matches `\Ahttps://github\.com/Azure/FederalAVD(\.git)?\z`.
  6. Offline fast path skips `fetch` when `HEAD == pinnedSha40`, **and still runs full integrity verification**: `git ls-files -v` rejecting `h`/`S` (`assume-unchanged`/`skip-worktree`), `git status --porcelain --ignored` rejecting ignored files under executable/template paths (allowing only benign `.vscode/` or `.DS_Store` outside loaded paths), verifying `git ls-tree -r <sha>` blob hashes against `git hash-object` for every loaded `.ps1`/`.psm1`/template file, and checking template hashes against `federalavd-schema-snapshot.json`.
- **Inert `.parameters.json` staging:** Sweep and delete stale staging dirs left by prior crashed runs at startup. Stage inside a create-time `0700`/ACL-hardened subdir of `-OutputPath` using `FileMode.CreateNew`, deleted in `finally`. Enforce `additionalProperties: false`, `{ value }`-only entries (no `reference.keyVault`, no `$schema`), reject `[` ARM expressions after trimming **Unicode** whitespace, and assert zero run-scoped known-secret values appear in the staged file.
- **No dynamic `Invoke-Expression`:** Invoke `Az` and `git` strictly via splatted hashtables or argument arrays.

---

## 6. Multi-stage execution, checkpoint/resume, and ordered teardown

- **Collision guard, WhatIf safety & atomic `"started"` checkpoint:** Refuse fresh `-ConfigFile` runs colliding with an existing incomplete checkpoint sharing `labRunId`. Skip `"started"` checkpoints during `-WhatIf`. Before mutating Steps 3–5, run `New-AzSubscriptionDeployment -WhatIf` (or `Get-AzSubDeploymentWhatIfResult` where available in `Az.Resources`) and **fail closed** on any `Delete`, or any `Modify` targeting `referenced-not-owned` resources, unless confirmed interactively (zero override in `-Unattended`). Immediately before invoking a mutating `New-AzSubscriptionDeployment`, atomically write (`FileMode.CreateNew` + rename inside symlink-checked `-OutputPath`) the checkpoint containing immutable `resolvedConfig`, `resolvedConfigDigest`, `estimateDigest`, optional `checkpointHmac`, and `"started"` stage entry.
- **Scope-aware recursive deployment-operation capture & tagging (`try/finally`):** Dispatch by deployment resource ID scope (with visited deployment-ID set to prevent cycles):
  | Deployment scope | Cmdlet |
  | --- | --- |
  | Subscription | `Get-AzSubscriptionDeploymentOperation -DefaultProfile $pinnedContext` |
  | Resource group | `Get-AzResourceGroupDeploymentOperation -DefaultProfile $pinnedContext` |
  | Other / missing / expired (>800 pruned) | Fail closed to manual review (never fall back silently to checkpoint) |
  Capture full ARM IDs (`createdResourceGroups[]`, `taggedOwnedResources[]`, `roleAssignmentIds[]`, `roleDefinitionIds[]`, `policyAssignmentIds[]`, `policyDefinitionIds[]`, `locksCreated[]`, `keyVaults[]`, `managedHsms[]`). Never persist raw ARM `statusMessage` strings. Apply template `tagParamShape` (`flat` for `networking.json`; `scoped-resourceGroups` for the other four), **and** post-deploy apply/verify `avdops-lab-run=<labRunId>` and `teardownDeadlineUtc` via `Update-AzTag` on new RGs and owned resources in `referenced-not-owned` Step 1 RGs (**blocking** on failure).
- **Stage outputs & chaining:** Persist typed stage `outputs` into `deploy-checkpoint.json`; require downstream outputs before transitioning to `succeeded`.
- **`-Resume <checkpointPath>` integrity & state machine:**
  1. Parse/validate via `Read-DeployJsonSafe` + `deploy-checkpoint.schema.json` + `Test-IsoUtcTimestamp`. Verify `schema`, `federalAvdRef`, `resolvedConfigDigest`, and optional `checkpointHmac` match (treat `resolvedConfig` as **immutable** on resume; print diff interactively or fail closed in `-Unattended`).
  2. In `-Unattended`, require matching `-TenantId` and `-ApprovedSubscriptions` verified against both live context and checkpoint.
  3. Flag overdue `teardownDeadlineUtc` timestamps.
  4. Re-run Step 2 live-price TTL refresh/fallback and full spend gate (incl. `-ApproveEstimateDigest`).
  5. Query each recorded deployment by **exact deployment name** (aligning `deploy-core.js` `buildResumeCommand`), separating **lookup outcomes** (`Found | NotFound | QueryError`) from **provisioning states** (`Accepted | Creating | Running | Succeeded | Failed | Canceled | Other`), polling boundedly for nonterminal states and stopping cleanly on `QueryError` (`1`), `Other` (`1`), or timeout (`4`).

### Deterministic `-Unattended` transition table & exit-code precedence

In `-Unattended` mode, `Read-Host` is strictly prohibited. Exit-code precedence is **`1` > `4` > `3` > `2` > `0`** (failures in `finally` may only elevate, never lower, the exit code). Register `[Console]::CancelKeyPress` and PowerShell `Exiting` handlers to flush checkpoint and structured log safely.

| Condition | Required `-Unattended` Behavior | Exit Code |
| --- | --- | --- |
| Clean completion / dry-run | Checkpoint flushed, zero unexpected residuals | `0` |
| Known billing-blocked residuals only (post-teardown) | Print `scheduledPurgeDateUtc` and remaining burn | `2` |
| Overdue `teardownDeadlineUtc` (on `-Resume`) | Do not prompt or mutate; print overdue alert and teardown command | `3` |
| Nonterminal (`Accepted`/`Creating`/`Running`) timeout | Checkpoint current state, stop (no duplicate deployment) | `4` |
| `Failed`/`Canceled`, `QueryError`, `Other`, missing input, digest/HMAC mismatch, missing lab marker, unapproved sub/tenant/vault, `WhatIf` unexpected `Delete`/`Modify`, or confirmation required | Fail closed, reconcile/checkpoint where applicable, never invoke `Read-Host` | `1` |

### Step 7 ordered `-Teardown`

1. **Dry-run default:** Without `-Execute`, print the ordered deletion plan and exit `0`.
2. **Hard safety gates (`-Execute`):** Require `-DiscardLastCopy`, matching `-TenantId`/`-ApprovedSubscriptions`, out-of-band lab marker verified live (Section 4), and exclude `referenced-not-owned` Step 1 VNets/RGs.
3. **Deployment-op-proven ownership (never tag-only):** Run scope-aware live deployment-operation discovery inside `-Teardown`. If deployment history is missing/pruned, **fail closed to manual review** (never fall back to mutable checkpoint tags). Every RG deleted MUST appear as a `Microsoft.Resources/resourceGroups` create operation in a live `labRunId`-owned deployment with creation time `>=` checkpoint `startedAtUtc`. Display full RG list and resource count interactively; refuse `-Unattended` deletion if any RG holds resources not attributable to owned deployments. Pin `-DefaultProfile $pinnedContext` per subscription before every `Remove-Az*`.
4. **Explicit ordered `Az` deletion steps** (persisting `completedTeardownSteps[]`, `blockedResources[]`, `blockedResourceGroups[]`, and remaining IDs atomically after each step):
   - **Step 7.1 (Locks & policies):** Remove **only** locks verified as created by the harness's own deployments (`locksCreated[]` / deployment ops)—treat any human-added `CanNotDelete` lock or inherited RG-level lock on `referenced-not-owned` RGs as `blocked` (never auto-removed in `-Unattended`). Then remove verified `policyAssignmentIds[]` and `policyDefinitionIds[]`.
   - **Step 7.2 (Pause Automated controllers):** Pause/remove `sessionHostManagement`, `sessionHostConfiguration`, and `scalingPlanResourceId` associations **first** to stop replacement-VM churn.
   - **Step 7.3 (Backup protection — BEFORE deleting VMs/storage):** Unregister/stop Recovery Services Vault (`Az.RecoveryServices` `Disable-AzRecoveryServicesBackupProtection`) **and** Backup Vault (`Az.DataProtection` for `fslogixBackupVaultResourceId`). Record `AlwaysOn`/MUA blocks in `blockedResources[]`/`blockedResourceGroups[]`, continue only independent deletions, and print remaining burn.
   - **Step 7.4 (AVD, session host VMs & helper VMs):** Remove app groups, `Remove-AzWvdHostPool -Force:$true`, session host VMs/OS/data disks/NICs (incl. `KeepOne`), and `deploymentResourceGroup` helper VMs—skipping backup-blocked resources.
   - **Step 7.5 (Key Vault & Managed HSM — active delete + scoped purge):** Target strictly verified `{ name, location, subscriptionId }` entries owned by `labRunId`. Key Vault: `Remove-AzKeyVault` → poll `Get-AzKeyVault -Location <loc> -InRemovedState` → `Remove-AzKeyVault -Location <loc> -InRemovedState -Force`. Managed HSM: active `Remove-AzKeyVaultManagedHsm` **first** → poll `Get-AzKeyVaultManagedHsm -Location <loc> -InRemovedState` → `Remove-AzKeyVaultManagedHsm -Location <loc> -InRemovedState -Force` (if an older `Az.KeyVault` lacks HSM `-InRemovedState`, call **`Invoke-AzRestMethod -DefaultProfile $pinnedContext`** against the Key Vault ARM REST API—no `az` CLI fallback). Record purge-protection locks with `scheduledPurgeDateUtc` as blocked and continue independent deletions.
   - **Step 7.6 (ANF, Private DNS VNet links & cross-RG networking):** Delete ANF volumes → pools → account, then owned Private DNS Zone VNet links, cross-RG PEs, VNet peerings, SALs, and owned tagged resources inside `referenced-not-owned` Step 1 RGs.
   - **Step 7.7 (RBAC & unblocked lab RGs):** Remove verified `roleAssignmentIds[]`. Before removing any custom `roleDefinitionIds[]`, enumerate assignments subscription-wide and **refuse** if any non-`labRunId`-owned assignment exists. Then delete deployment-op-verified unblocked lab RGs (`Remove-AzResourceGroup -Force`) with `3` bounded exponential-backoff retries for `RoleDefinitionHasAssignments`.
5. **Expanded cross-subscription residual check:** Check `Get-AzResourceGroup`, orphaned managed disks, NICs, static Public IPs, NAT Gateways, ANF accounts/pools, Recovery Services/Backup Vaults, and exact `labRunId`-owned soft-deleted KVs/HSMs (`-InRemovedState` / `Invoke-AzRestMethod`). Exit `0` (clean), `2` (known billing-blocked only), or `1` (unexpected residuals/errors).

---

## 7. Step 6 contract-boundary handoff, redaction parity, and standard report footer

At Step 6, write inside `-OutputPath`:

1. **`federalavd-handoff-local-attach.json`** (`exportMode: "local-attach"`): preserves normalized real resource IDs, `createdResourceGroups[]`, `subscriptionIds[]`, `automatedHostPool`, and `externalAttachEligible` (`false` unless live-verified `isLab = true`). *(Omitted if `-AllowInRepo` is set.)*
2. **`federalavd-handoff-public-redacted.json`** (`exportMode: "public-redacted"`): applies `ConvertTo-PublicRedactedText` strictly to free-text/identifier fields (`outputs.*` including `outputs.labRunId`, `extensions` recursively, and error/warning text)—never over schema-constrained enum/SHA/timestamp metadata (`schema`, `exportMode`, `path`, `cloud`, `identitySolution`, `federalAvdRef`, `deployedAtUtc`; note explicitly that exact `deployedAtUtc` + `federalAvdRef` correlation is acceptable).
3. **`summary.md`** (with prominent top banner: **`INTERNAL -- contains tenant identifiers; share summary-public-redacted.md instead`**; omitted when `-AllowInRepo` is set) and **`summary-public-redacted.md`** (fully redacted). Both carry `maskDeploySecrets` scrubbing, the ADR 0046 provenance footer (script version/commit SHA, `estimateDigest`, `goBatchRef`, start/end UTC ISO-8601 `Z`, elapsed duration, `PSEdition`/`PSVersion`, `CloudShell` vs `Local` host, key `Az.*` versions, warning count), and explicit `Report Complete` trailer line.

### Public-redaction parity (`ConvertTo-PublicRedactedText`)

- **`PUBLIC_IDS` reconciliation:** Do **not** exempt `redact.js` `PUBLIC_IDS` GUIDs in `public-redacted` exports—redact every GUID to `<guid-N>` so `federalavd-handoff.schema.json` `noRawGuid` always passes. (Track adding `noRawGuid` to `outputs.labRunId` and `extensions` in `avd-assess`.)
- **Expanded `known[]` set:** Config `identifier`, `virtualMachineNamePrefix`, Step 0/1 names, `labRunId`, `$env:USERNAME`, `virtualMachineNames[]`, verified tenant domains (`Get-AzTenant`), subscription display names, and bare RG names. Use token-boundary matching for short (`< 5` char) values and fail closed (or require explicit acknowledgment) if a short known value survives.
- **Exact pattern parity + generic DNS suffix gate:** Redact GUIDs, **RFC1918 private IPv4/CIDR** and public IPv4, full IPv6 (incl. leading-`::`), emails/UPNs, custom domains, `/home/<user>`, `/Users/<user>`, `[A-Za-z]:\\Users\\<user>`, ANF mount paths (`\\<ip>\<volume>`), ARM path segments, multi-label `*.onmicrosoft.{com,us}`, and any FQDN ending in a contract-shared `azureDnsSuffixes` entry (covering storage, vault, managed HSM, vaultcore, privatelink, `azurewebsites`, `database`, `servicebus`, `wvd`, `azurecr`, and `cloudapp` across Commercial and sovereign clouds).
- **Final-byte fail-closed gate:** Scan the **final serialized UTF-8 bytes** of `federalavd-handoff-public-redacted.json` and `summary-public-redacted.md`; fail closed if **any** raw GUID, email/UPN, `azureDnsSuffixes` FQDN, PEM header, JWT/SAS/secret token, ANSI escape, or `known[]` value (case-insensitive, length `>= 3`) survives.

Validate both handoff JSON files against `site/deploy/federalavd-handoff.schema.json` via `Test-DeployJsonSchema`. Print copy-paste next-step commands for optional `avd-landing-zone/planes/` overlays, read-only `avd-current-state` baseline discovery, and non-production `avd-benchmark ExternalAttach`.

---

## 8. Verification, CI wiring, and falsifiable acceptance gates

Implementation PR scope MUST include:

1. **Cross-language parity, regex lint, independent schema check & upstream fixtures:** Load `deploy-contract.json`, `deploy-config.schema.json`, and `deploy-checkpoint.schema.json` directly in both `tests/deploy-core.test.mjs` (Node) and `tests/deploy/Invoke-FederalAvdDeploy.Tests.ps1` (Pester). Assert identical `pathMatrix`, `stageTemplates`, unanchored `patterns` (`100 ms` timeout), `azureDnsSuffixes`, Draft 2020-12 search semantics, `exclusiveMinimum: 0`, `propertyNames`, `maxLength`/`maxItems`/`maxProperties`, `meterDefinitions`, `pinnedSha40`, and `regexVectors`. Add a CI lint forbidding unanchored or alternation-with-anchor patterns in committed schemas. Validate committed schemas + shared fixtures in **CI only** via an independent Draft 2020-12 validator. Verify `tagParamShape`, `defaultRouting` (`default | nva | nat`), and `keyVaultRetentionInDays` against a committed upstream-template fixture snapshot.
2. **Offline mocked Pester v5 suite (`tests/deploy/Invoke-FederalAvdDeploy.Tests.ps1`):** Zero live Azure calls; mocks `Az.*` cmdlets, `Invoke-AzRestMethod`, `git`, and HTTP streams to verify:
   - Unmocked clean-environment `Get-Command` check for all §1 `Az.*` modules (incl. `Az.MarketplaceOrdering` and `Az.DataProtection`; zero `az` CLI required).
   - AST/PSScriptAnalyzer ban on `ConvertFrom-SecureString -AsPlainText`, `NetworkCredential.Password`, `Start-Transcript`, and `Invoke-Expression`.
   - `ParameterSetName` enforcement (`-TenantId`/`-ApprovedSubscriptions`, `-ApprovedKeyVaults`, `-ApproveEstimateDigest`, `-AllowExtendedDeadline`, interactive Steps 0–6).
   - `Assert-SafeLocalPath` (reserved names incl. superscript `COM¹²³`, `CONIN$`, ADS, UNC, `/dev/*`), OneDrive detection, create-time `UnixCreateMode`/`DirectorySecurity`, current-SID ownership, symlink/reparse write refusal, `FileMode.CreateNew`, and stale staging sweep.
   - `Read-DeployJsonSafe` single-handle bounded `FileStream` (`maxJsonBytes + 1`), `CommentHandling = Disallow`, `AllowTrailingCommas = false`, strict UTF-8, case-insensitive duplicate-key & `psadapted`/`psextended` rejection, `Test-DeployJsonSchema`, `Test-IsoUtcTimestamp`, and `armResourceId` semantic segment/provider checks.
   - `-UseKeyVaultLookup` allowlist, expiry/`Enabled`/`NotBefore` check, pinned template `secureString` type assertion, run-scoped exact username masking, and guarded `.Dispose()`.
   - Structured write-through masked logger (`-Log`) with `-Debug` refusal, JWT/SAS/`AccountKey=`/connection-string masking, and zero raw ARM `statusMessage` persistence.
   - `-LivePricing` `SocketsHttpHandler` (`Tls12|Tls13`, `Credentials=$null`, `UseCookies=$false`, decompressed byte cap), documented `api-version=2023-01-01-preview&currencyCode='USD'&meterRegion='primary'` query shape, paid `tierMinimumUnits == 0` fixtures, strict `NextPageLink` query equality, `[decimal]` sanity bounds, atomic fallback, and `-Resume` TTL re-check.
   - `written-cost-estimate/v2` golden vectors (`horizonDays` = `1, 30, 31, 32, 62, 93`), mutually exclusive `billingAggregation`, `/ 672` cleanup conversion, reused-workspace incremental monitoring, newly created LA workspace cap/retention (`0.05`/`30`), `estimateDigest` binding, immutable `resolvedConfig` on `-Resume`, and out-of-band `isLab` marker verification.
   - Hardened `git` checkout & Cloud Shell bootstrap (`GIT_CONFIG_NOSYSTEM`, `GIT_CONFIG_GLOBAL`, `GIT_TERMINAL_PROMPT`, `ls-files -v`, scoped `--ignored`, blob-hash & snapshot template-hash verification, reparse-point refusal).
   - Fresh-process checkpoint round-trip, `WhatIf` unexpected `Delete`/`Modify` blocking, scope-aware recursive traversal (`Get-AzResourceGroupDeploymentOperation` on nested RG deployment), `-Unattended` zero-`Read-Host` enforcement, exit-code precedence (`1 > 4 > 3 > 2 > 0`), and `CancelKeyPress` flush.
   - Step 7 `-Teardown` exact order (locks created by harness only → stop Automated controllers → **backup unregister BEFORE VM/storage deletion** → AVD/VMs/helpers → active `Remove-AzKeyVaultManagedHsm` + polling + `-Location` scoped purge + `Invoke-AzRestMethod` fallback → ANF/Private DNS links/cross-RG → RBAC custom-role assignment check & deployment-op-verified unblocked RGs), missing-history fail-closed, and expanded orphan check.
   - Step 6 handoffs, final-byte `known[]`/RFC1918/`azureDnsSuffixes` fail-closed gate, `INTERNAL` banner on `summary.md`, `-AllowInRepo` public-only summary, and full ADR 0046 provenance footer assertions (`estimateDigest`, `goBatchRef`, start/end UTC, duration, `PSEdition`/`PSVersion`, host, `Az.*` versions, warnings, `Report Complete`).
3. **CI wiring in the implementation PR:** Wire `Invoke-FederalAvdDeploy.ps1` into `.github/workflows/hygiene.yml` (`ps-entry-points`, synthetic `summary.md` under `report-files`), add `node scripts/deploy/build-deploy-data.mjs --check` and schema regex lint to `.github/workflows/ci.yml`, and add a **Pester v5-pinned** job across **`ubuntu-latest`, `windows-latest`, and `macos-latest`**.
4. **`Check-PsHelpParity.ps1`:** Zero AST errors and full `.PARAMETER` parity.
5. **Companion `deploy-core.js`, snapshot & KB-capture alignment:** Extract `deploy-contract.json`, fill Commercial standing meters in `retail-prices.snapshot.json`, fix `hsmRetentionDays` (`90`, `/ 672`), align `automated` `keyManagementDisks` (`deploy-core.js:482` vs `755`), fix `logAnalytics:PerGB2018` (`dailyQuotaGb * 31` + `PATH_MATRIX` `enableMonitoring` + `logAnalyticsOverrunUsd`), switch `buildResumeCommand` to exact matching, align Step 7 backup-before-VM teardown order, and satisfy `AGENTS.md` KB capture (or `No KB entry: <reason>`).
6. **Cloud Shell smoke test & separate live lab proof (costed):** Document a non-mutating Cloud Shell smoke check (`pwsh` version, `Az.*` commands, JSON validation, `-OutputPath`, checkpoint round-trip, dry-run `-Teardown`). Run one `PoC` fast-path deploy → handoff → `-Teardown -Execute` pass only after `avd-sandbox-handoff` Mode 0 and explicit `go batch <id> $<total>`, explicitly documenting remaining mocked-only paths afterward (Steps 3–4, `automatedHostPool`, `-Resume`, `-UseKeyVaultLookup`, Backup Vault, `Invoke-AzRestMethod` HSM fallback, `-LivePricing`).
