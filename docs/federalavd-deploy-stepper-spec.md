# FederalAVD paste-back deployment stepper specification

> **Community research project. Use at your own risk. No warranty.** Built on my own time for research and learning, not affiliated with, endorsed by, or supported by my employer or Microsoft. Do not run in production or against tenants that matter without testing in a dedicated lab subscription first. **Contributions and forks are welcome and encouraged**—see the [contribution guide](../site/index.html#contribute).

Status: proposed (`2026-12-23`), companion to [ADR 0064](knowledge/decisions/0064-federalavd-paste-back-deploy-stepper.md).

This specification defines the standalone, zero-credential, zero-network `Azure/FederalAVD` paste-back deployment stepper to be built in `avd-ops` (`site/deploy/`) on the shared Portal Engine (`pe-v1.2.0`), then folded into AVD Workbench (`deploy-blueprint/v1`, [ADR 0055](knowledge/decisions/0055-avd-workbench-single-pane-of-glass.md)) at Phase 3.

---

## 1. Scope, non-goals, and contract boundaries

### In scope (v1)

Three core `Azure/FederalAVD` deployment paths plus post-deploy handoff and lab teardown:

1. **PoC Fast-Path:** `deployments/hostpoolPoc/hostpoolPoc.json` for disposable lab evaluation.
2. **Standard Host Pool:** `deployments/hostpools/hostpool.json` (Azure Commercial and Azure US Government; new `deployments/networking/networking.json` or existing VNet; optional `deployments/sharedServices/sharedServices.json`; marketplace or existing Compute Gallery image).
3. **Automated Host Pool:** `deployments/automatedHostPools/automatedHostPool.json` (Azure Commercial pooled only; uses AVD's preview managed host-pool API).
4. **Post-deploy loop:** Verify access, export `federalavd-handoff/v1` JSON, and emit next-step blocks for optional `avd-landing-zone/planes/` overlays, `avd-current-state` baseline documentation, and `avd-benchmark` `ExternalAttach`.

### Out of scope (deferred to v2 or excluded)

- Image Management, Image Build (custom image baking), Secret / Top Secret air-gapped transfer packages, and most standalone add-ons (deferred to v2).
- Browser authentication, Entra app registrations, tokens in browser storage, or direct Azure/ARM API calls (`connect-src 'none'`).
- Runtime fetches to `Azure/FederalAVD` or any other repository ([ADR 0003](knowledge/decisions/0003-the-family-ends-at-its-contracts.md)).
- Any new feature work inside maintenance-mode `avd-landing-zone/site/portal/` ([ADR 0053](knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md)).

---

## 2. Wizard steps and state machine

The stepper uses the shared Design System wizard layout (left step rail grouped by phase, one active screen at a time, bottom-line verdict first with detail behind `details.more`, and Settings / Report-a-problem sheets):

| Step | Phase | Purpose | Output / transition |
| --- | --- | --- | --- |
| **0. Intake (optional)** | Plan | Start blank or import JSON (`avd-assess` [ADR 0062](knowledge/decisions/0062-deterministic-design-interrogation-engine.md) interrogation bundle / `C19` intake or `C11` brownfield facts) | Pre-populates cloud, identity, VNet reuse, and sizing hints; untrusted input validated against field allowlists |
| **1. Path, cloud, identity, VNet** | Plan | Choose PoC Fast-Path, Standard, or Automated Host Pool; cloud (`commercial` or `usgov`, Automated locked to `commercial`); identity model; new vs. existing VNet; marketplace vs. existing Compute Gallery image | Determines which optional steps (3, 4) are active and checks valid combinations |
| **2. Sizing, cost, preflight** | Plan | Configure curated parameters, inspect standing-meter cost estimate (pinned retail snapshots), run local `pwsh 7` preflight (Az context, cloud, resource providers, regional VM SKU quota) | Emits `<<<AVDOPS-STATE>>>` `stage: "predeploy"` (`ready` / `notready`); blocks progression only on hard errors |
| **3. Networking (optional)** | Deploy | Skipped when PoC Fast-Path or existing VNet is selected; generates inert `.parameters.json` and runs `deployments/networking/networking.json` | Captures `vnetResourceId` and `subnetResourceIds` for Step 5 |
| **4. Shared services (optional)** | Deploy | Optional standalone `deployments/sharedServices/sharedServices.json` (workspace, Key Vault, Log Analytics, DCR/DCE, backup vault) | Captures shared resource IDs for Step 5 |
| **5. Host pool** | Deploy | Generates inert `.parameters.json` and deploys `hostpoolPoc.json`, `hostpool.json`, or `automatedHostPool.json` with interactive shell prompts for any `secureString` values | Captures normalized resource IDs and outputs |
| **6. Verify & handoff** | Use | Post-deploy access verification reminder (defers browser network probes to `/linecheck/`), exports `federalavd-handoff/v1` JSON, and prints tailored next-step blocks for `planes/`, `avd-current-state`, and `avd-benchmark` | Saves handoff JSON locally (zero network egress) |
| **7. Lab teardown** | Close | Emits matching resource-group / role-assignment cleanup commands for disposable lab deployments, warning about standing meters and sole-copy preservation | Prints `stage: "cleanup"` state line |

---

## 3. Inline PowerShell wrapper and `<<<AVDOPS-STATE>>>` contract

Because `Azure/FederalAVD` is upstream and must not be coupled to `avd-ops`, copied PowerShell blocks require **zero helper-script downloads** and **zero changes to `Azure/FederalAVD`**.

### Wrapper format

Each command block runs the operator's `Az` / `FederalAVD` call inside a short inline PowerShell footer that builds a compact JSON object and prints a single sentinel line:

```text
<<<AVDOPS-STATE {"v":1,"stage":"deploy","status":"succeeded",...} AVDOPS-STATE>>>
```

- Parsed using `site/assets/engine/statelines.js` (`extract(text, 'AVDOPS-STATE', { newlines: ... })`).
- If a command throws or disconnects before the footer runs, `portal-core` falls back to structured raw ARM/PowerShell error text matching (quota, auth, RBAC, soft-deleted Key Vault, invalid subnet CIDR, preview RP unregistered).

### Envelope fields (`v: 1`)

| Field | Values / meaning |
| --- | --- |
| `v` | Schema version (`1`). |
| `stage` | `predeploy`, `networking`, `sharedServices`, `deploy`, `verify`, `cleanup`. |
| `status` | `ready`, `notready`, `started`, `succeeded`, `failed`, `whatif`. |
| `path` | `poc`, `standard`, `automated`. |
| `cloud` | `commercial`, `usgov`. |
| `templateRef` | Pinned `Azure/FederalAVD` commit/tag label the operator ran (informational mismatch notice only). |
| `outputs` | Normalized key/value outputs required by downstream steps or `federalavd-handoff/v1`. |
| `errors`, `warnings` | Array of `{ code, message, remediationHint }` (truncated and redacted before issue reporting). |

### Upstream output key normalization

The parser normalizes upstream `Azure/FederalAVD` output keys into canonical `avd-ops` fields (verified at `Azure/FederalAVD` commit `83fd7b29e25311a0761f48c06b45209946de55cf`, `2026-12-21`):

| Canonical field | `hostpoolPoc.json` | `hostpools/hostpool.json` | `automatedHostPool.json` |
| --- | --- | --- | --- |
| `hostPoolResourceId` | `hostPoolResourceId` | `hostPoolResourceId` | `hostPoolResourceId` |
| `workspaceResourceId` | `workspaceResourceId` | `workspaceResourceId` | `workspaceResourceId` |
| `hostResourceGroupId` | `hostResourceGroupId` | `hostResouceGroupId` *(upstream typo)* | `sessionHostResourceGroupId` |
| `logAnalyticsWorkspaceResourceId` | `logAnalyticsWorkspaceResourceId` | `logAnalyticsWorkspaceResourceId` | *(from `sharedServices` output)* |
| `fslogixLocalProfileStorageAccountResourceIds` | `fslogixLocalProfileStorageAccountResourceIds` | `fslogixLocalProfileStorageAccountResourceIds` | `fslogixLocalProfileStorageAccountResourceIds` |

### Untrusted-paste validation

All pasted values are treated as untrusted input ([`docs/portal-engine-spec.md`](portal-engine-spec.md) §8):

- Every value interpolated into a generated command passes through `core.js` `check(value, pattern, name)` and `blocks.js` `arg()` / `psQuote()` (rejecting control characters, newlines, and untrusted quoting).
- Resource IDs, regions, prefixes, SKUs, and URIs must match strict regex allowlists. Unknown keys inside pasted JSON are dropped.
- Repo URL and git ref are pinned in config—never accepted from pasted text or Step 0 imports.

---

## 4. Inert `.parameters.json`, secret exclusion, and schema snapshot

### Verified v1 upstream templates

Inspected at `Azure/FederalAVD` `83fd7b29e25311a0761f48c06b45209946de55cf` (`2026-12-21`):

| Path | Template | Total params | Required (no default) |
| --- | --- | ---: | --- |
| Networking | `deployments/networking/networking.json` | 43 | *(none)* |
| Shared Services | `deployments/sharedServices/sharedServices.json` | 58 | *(none)* |
| PoC Fast-Path | `deployments/hostpoolPoc/hostpoolPoc.json` | 17 | `identifier`, `virtualMachineAdminPassword`, `virtualMachineAdminUserName`, `appGroupSecurityGroups`, `virtualMachineNamePrefix` |
| Standard Host Pool | `deployments/hostpools/hostpool.json` | 159 | `identifier`, `identitySolution`, `virtualMachineNamePrefix`, `virtualMachineSubnetResourceId` |
| Automated Host Pool | `deployments/automatedHostPools/automatedHostPool.json` | 152 | `identifier`, `location`, `virtualMachineSubnetResourceId`, `identitySolution`, `virtualMachineNamePrefix` |

### Inert ARM JSON parameter rules

Matching [ADR 0055](knowledge/decisions/0055-avd-workbench-single-pane-of-glass.md) (`deploy-blueprint/v1`):

- Emit ARM JSON `.parameters.json` files only (never `.bicepparam`).
- Enforce `additionalProperties: false` against the curated step schema.
- Reject `$schema` overrides, `reference.keyVault` objects, and string values starting with `[` (ARM expressions)—fail validation rather than passing executable template expressions.
- Pass parameter files to PowerShell strictly by file path (`-TemplateParameterFile <path>`), never via interpolated JSON command-line strings.

### Secret exclusion (`secureString`)

- **Never collect, store, or emit `secureString` values in browser UI, `localStorage`, or downloaded `.parameters.json`.**
- For `hostpoolPoc.json`, both `virtualMachineAdminUserName` and `virtualMachineAdminPassword` are typed `securestring` with no defaults. The generated PowerShell command prompts interactively in the operator's own shell (`Read-Host -AsSecureString`) and passes them as in-memory parameters to `New-AzResourceGroupDeployment`, keeping credentials out of files, browser state, and command history.

### Pinned schema snapshot and offline drift check

- Commit a build-time `federalavd-schema-snapshot.json` extracted from a pinned `Azure/FederalAVD` commit/release containing only the v1 templates' parameter names, types, allowed values, defaults, and output keys.
- Run an offline drift-check script during maintenance/bump PRs (comparing the snapshot against a local `Azure/FederalAVD` checkout) to flag renamed parameters, new required fields, or fixed upstream typos (such as `hostResouceGroupId`) before users hit failures.

---

## 5. Shared Portal Engine reuse, CSP Level 3, and offline bundle

- **Engine modules:** Vendor from `site/assets/engine/` (`pe-v1.2.0`): `core.js`, `blocks.js`, `runin.js`, `statelines.js`, and `redact.js`. **Explicitly exclude `probe.js`**—no network checks run inside `/deploy/` (operators use `/linecheck/` separately).
- **CSP Level 3:** Serve with `default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'; require-trusted-types-for 'script'`, plus `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer`.
- **Paste-time redaction:** Run `redact.js` (`maskSecrets`) immediately on paste before rendering or parsing, so tokens, SAS signatures, passwords, or device codes never appear on screen or in `Report a problem` GitHub issue links.
- **Public-host warning banner:** When served from `avd-ops.app/deploy/`, display a persistent `.warn` notice advising operators not to paste production tenant, subscription, or subnet IDs into a public website.
- **Downloadable offline bundle:** Package a self-contained static archive (single folder / HTML bundle containing the DS 3.1.0 assets, engine modules, and schema snapshot) so regulated operators can run the exact stepper offline from `file://` or `127.0.0.1` with zero external requests.
- **Design system:** Follow Design System 3.1.0 tokens, sentence-case headings/pills, `.warn` and `details.notice`, and Developer Mode (`avd-ops-devmode`) to toggle internal contract codes.

---

## 6. Shell modes and standing-meter safety

- **Default shell:** Local **PowerShell 7 (`pwsh 7` + `Az` module)**, matching [ADR 0044](knowledge/decisions/0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md) and `Azure/FederalAVD`'s helper scripts.
- **Toggle:** Azure Cloud Shell (PowerShell), displaying an explicit **20-minute inactivity timeout warning** on Step 5 full deployments (`hostpool.json` / `automatedHostPool.json`).
- **Standing-meter cost estimate:** Step 2 displays an indicative pre-deploy standing-meter breakdown from pinned retail price snapshots (Commercial and US Gov), calling out meters that bill even when session hosts are deallocated: NAT Gateway, `100 GiB` Premium Azure Files minimum, Private Endpoints, Azure NetApp Files, CMK-HSM, and OS disks. Label clearly as retail-API indicative (not EA/MCA/sovereign contract pricing).
- **Lab teardown:** Step 7 always renders a matching teardown command block with sole-copy preservation notes and role-assignment cleanup checks, so disposable lab runs do not leave meters running.

---

## 7. Front-end intake and back-end `federalavd-handoff/v1` seams

- **Front-end optional import (Step 0):** Accept local JSON file upload (zero network) for:
  - `avd-assess` [ADR 0062](knowledge/decisions/0062-deterministic-design-interrogation-engine.md) interrogation bundle / `C19` intake JSON (maps cloud, identity, sizing, and region hints).
  - `avd-current-state` `C11` redacted brownfield facts (pre-populates existing VNet/subnet/Log Analytics/gallery image hints).
- **Back-end export (Step 6):** Emit a validated, redacted `federalavd-handoff/v1` JSON artifact containing:
  - `schemaVersion: "federalavd-handoff/v1"`, `federalAvdRef`, `path` (`poc` | `standard` | `automated`), `cloud`, `identitySolution`, normalized resource IDs (optional local-only fields stripped in public export mode), and `deployedAtUtc`.
  - Copyable next-step command blocks for:
    1. Optional non-Azure `avd-landing-zone/planes/` overlays (`entra`, `intune`, `m365`, `power-platform`, `security`).
    2. Read-only `avd-current-state` baseline collection and validation.
    3. Optional `avd-benchmark` `ExternalAttach` (non-production lab pools only, enforcing [ADR 0052](knowledge/decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.md) Automated host-pool mutation restrictions).

---

## 8. Deferred routing and AVD Workbench fold plan

This spec and [ADR 0064](knowledge/decisions/0064-federalavd-paste-back-deploy-stepper.md) intentionally make **no routing or shell edits yet**. When `site/deploy/` is built in the follow-up implementation PR:

1. Build `site/deploy/` (HTML, JS, CSS, `federalavd-schema-snapshot.json`, offline bundle builder, and Node tests).
2. Update `workers/app-router/src/routes.mjs` so `https://avd-ops.app/deploy/` serves `site/deploy/` (retaining a visible link to the legacy `avd-landing-zone` portal), and update `scripts/site/shell.mjs` switcher and `CLAUDE.md` wording.
3. Update `avd-ops` agent-readiness manifests ([ADR 0054](knowledge/decisions/0054-agent-readiness-for-avd-ops-sites.md)) to document `/deploy/`.
4. At **AVD Workbench Phase 3** ([ADR 0055](knowledge/decisions/0055-avd-workbench-single-pane-of-glass.md)), fold `site/deploy/` into `deploy-blueprint/v1`, reusing the exact `federalavd-handoff/v1` contract, inert `.parameters.json` validator, secret-exclusion rules, and schema snapshot.

---

## 9. Verification and acceptance gates (for implementation PR)

1. **Command goldens:** Deterministic snapshots for all three paths across both `pwsh 7` local and Cloud Shell modes, verifying `-TemplateParameterFile` usage and interactive `secureString` prompting.
2. **Crafted-paste injection fixtures:** Feed malicious strings (quotes, newlines, control chars, ARM `[...]` expressions, unknown JSON keys, fake repo URLs) through every state-line and Step 0 import field; assert zero unsafe values reach generated commands.
3. **Static no-network & CSP test:** Fail on `fetch`, `XMLHttpRequest`, `WebSocket`, `EventSource`, `eval`, `new Function`, `innerHTML`, or `probe.js` inside `site/deploy/`; verify `connect-src 'none'` header/meta parity.
4. **Schema-snapshot drift check:** Offline script validating `federalavd-schema-snapshot.json` against a pinned local `Azure/FederalAVD` checkout (including the `hostResouceGroupId` typo normalization).
5. **Offline bundle smoke test:** Extract and verify the bundle works with zero network requests and no missing relative asset paths.
6. **Accessibility & layout:** `axe-core` clean; visual check at `390 px` and `1440 px`, light and dark modes.
