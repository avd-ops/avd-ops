---
title: "0069. First-class Azure Local and AVD Hybrid support across the 5-repo core"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0069-avd-azure-local-and-hybrid-family-support.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0069-avd-azure-local-and-hybrid-family-support.md
---

# 0069. First-class Azure Local and AVD Hybrid support across the 5-repo core

Add full read, assess, benchmark, and governed-operation support for AVD on Azure Local and AVD Hybrid across the 5-repo core while staying strictly BYO-deployer under ADR 0053.

## Context and Problem Statement

The 5-repo core handles Azure IaaS AVD well, but Azure Local and AVD Hybrid support is incomplete across contracts, collectors, benchmarking, Workbench, and deploy routing.

Verified gaps across the family (2026-12-27 baseline: `avd-assess` `4259ed7ab6adfc761f3c5213da55494ce30b3b5d`, `avd-current-state` `ead5cda4aa5e236d6c134fa60067cff43035720f`, `avd-benchmark` `af7f5412b211b515c62a7f96ad9ef0b74a4fb8b8`, `avd-swarm` `fb9b1e3965200b3d27647ded77e9d56c987783cd`) block consistent assessment, benchmarking, and safe operations when session hosts run outside Azure IaaS:

- **`avd-assess` schema and register drift:** C11 (`avd-current-state-facts/v1`) allows `hostPlacement` values `azure | azure-local | mixed`, and C19 (`avd-intake/v2`) allows `azure | azure-local`. Neither includes `avd-hybrid`, so pure Azure Arc pools have `hostPlacement` omitted. `contracts/fact-register.json` defines `c11.azureLocal.*` at subscription grain (`/subscriptions/*/azureLocal/...`) while C11 schema and `avd-current-state` emit `azureLocal` at root estate grain (`/azureLocal/...`). `contracts/README.md` also states `hostPlacement` and `profileStorageType` compile into `deploy-config/v1` even though the compilers reject non-Azure targets.
- **Unpromoted assessment checks and missing RBAC evidence:** `gaps/hybrid-scope.md` defines four draft checks not yet promoted to `method.json`. Host pool managed identity `Reader` on the Arc resource group (`proposed:c11.hostPool.arcResourceGroupReaderAssigned`) is not collected, although Microsoft Learn (`ref:avd-hybrid-deploy#hostpool-identity-reader`, verified 2026-12-27) warns that missing `Reader` will prevent session hosts from becoming available in a future release. `avd_deployment_validator.ps1` emits zero Azure Local or AVD Hybrid checks, and `AvdAnyEstate.psm1` ignores `Microsoft.HybridCompute/machines` as compute hosts.
- **Azure-only benchmarking:** `avd-benchmark` (`AvdBenchmark.psm1`) and C25 (`avd-benchmark-result/v2`) lock `vmSku` to `^Standard_[A-Za-z0-9_]{1,40}$` and Azure managed disk enums. `ExternalAttach` only accepts `federalavd-handoff/v1` and has no adapter for BYO Azure Local or Arc-enabled hosts.
- **Workbench, MCP, and action blind spots:** `avd-swarm` (`workbench.js`, `status.js`, and `_tool_posture_get`) drops `hostPlacement`. `catalog/actions/host.restart-agent.yml` assumes Azure VM `runCommand` with no `Microsoft.HybridCompute/machines/runCommands` branch, and there are no hard plan-gate blocks stopping unsupported lifecycle actions on non-Azure or mixed pools.
- **Deploy-routing failures and fail-open gaps:** `avd-ops` compilers (`scripts/interrogation/compile_deploy_config.py` and `scripts/deploy/ConvertFrom-AvdIntakeToDeployConfig.ps1`) only block `hostPlacement: "azure-local"` and `profileStorageType: "local-smb"`, and silently coerce unknown `profileStorageType` values to `azureFiles` instead of failing closed or returning a structured BYO Deployer Handoff state.

How should the 5-repo core provide consistent Azure Local and AVD Hybrid support without breaking deployment agnosticism under [ADR 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) or adding new IaC maintenance burdens?

## Considered Options

Three options were weighed for local and hybrid support across the active 5-repo core.

- **Option 1 — Full 5-repo read/assess/benchmark/operate support, strictly BYO-deployer ([ADR 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md)):** Close all contract, collector, validator, benchmark, Workbench, guardrail, and deploy-handoff gaps across `avd-assess`, `avd-current-state`, `avd-benchmark`, `avd-swarm`, and `avd-ops`, while shipping zero new Bicep or HCL deploy templates inside `avd-ops`.
- **Option 2 — Full 5-repo support plus thin starter deploy templates:** Do Option 1 and also revive Azure Local Bicep modules and add AVD Hybrid Arc onboarding scripts inside `avd-ops` or `avd-landing-zone` while waiting on upstream deployers.
- **Option 3 — Read-only discovery, assessment, and posture only:** Update `avd-assess`, `avd-current-state`, and read-only `avd-swarm` posture views, deferring `avd-benchmark` and `avd-swarm` guardrails/actions to a future decision.

## Decision Outcome

Chosen option: "Option 1" — full read, assess, benchmark, and governed-operation support across the 5-repo core while remaining strictly BYO-deployer.

**Amends:** [ADR 0023](0023-azure-local-support.md) — supersedes its Bicep/HCL deployment path in favor of strictly BYO-deployer ([ADR 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md)) while retaining `hostPlacement`, `no-mixed-pools`, bring-your-own local SMB, and `standing: guarded` tags for offline-only checks. Preserves the [ADR 0059](0059-formal-validation-mathematics-and-reproducibility.md) Stage 0 freeze on C25 (`avd-benchmark-result/v2`).

Why: Option 1 delivers end-to-end "see, assess, benchmark, and safely operate" parity for estates running AVD on Azure Local or AVD Hybrid while honoring [ADR 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) (deployment agnosticism) and [ADR 0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md) (5-repo core). Provisioning remains with the operator's chosen deployer (`Azure/FederalAVD`, Microsoft Learn templates, or partner tooling), avoiding duplicate IaC templates in maintenance-mode or retired repos.

### 1. Placement taxonomy and contract evolution (`avd-assess`)

- **Distinguish additive fields from enum widenings:** Widening `hostPlacement` in C11 (`avd-current-state-facts/v1`) and C19 (`avd-intake/v2`) to `azure | azure-local | avd-hybrid | mixed` affects exhaustive consumers (such as `scripts/interrogation/compile_deploy_config.py`). To prevent fail-open behavior, both `avd-ops` compilers convert to a fail-closed allowlist **inside Wave 1** before `avd-assess` widens C19. Non-Azure-Local Arc session hosts (on-premises hypervisors, dedicated headless physical servers, and non-Azure clouds) classify as `avd-hybrid`; Azure Local VM instances (`Microsoft.AzureStackHCI/virtualMachineInstances` or `Microsoft.HybridCompute/machines` with `kind: 'HCI'`) classify as `azure-local`; pools combining two or more placement models classify as `mixed`.
- **Fix `fact-register.json` grain drift:** Move `c11.azureLocal.*` entries from `grain: "subscription"` (`/subscriptions/*/azureLocal/...`) to `grain: "estate"` (`/azureLocal/...`) to match `current-state-facts.schema.json` and `avd_current_state_facts.ps1`. Promote facts already emitted by `avd-current-state` from `status: "specified"` to `status: "built"`.
- **Privacy-safe C11 host pool fields (counts and booleans only):** Never emit hostnames, resource group names, IP addresses, or principal IDs. Add:
  - `arcResourceGroupReaderAssigned` (optional boolean; **omitted** when RBAC role assignments cannot be read, paired with collector `planeCollectionState` reason metadata so the assessment engine maps omission deterministically to `unknown`).
  - `sessionHosts.clientMultisessionOnHybrid` (optional integer count of Windows 10/11 Enterprise multi-session hosts in an `avd-hybrid` pool).
  - `sessionHosts.windowsServerEntraOnlyOnHybrid` (optional integer count of Entra-only Windows Server hosts in an `avd-hybrid` pool lacking AD DS or hybrid join).
- **Fix `contracts/README.md` drift:** Update the C19-to-`deploy-config/v1` mapping documentation so it accurately states that `azure-local`, `avd-hybrid`, `mixed`, and `local-smb` fail closed in compilers and route to a structured BYO Deployer Handoff rather than compiling into `Azure/FederalAVD` v1 Azure IaaS templates.

### 2. Assessment checks, constraints, collector and validator parity (`avd-assess` + `avd-current-state`)

Promote all four draft checks from `gaps/hybrid-scope.md` into `method.json` plus two Microsoft Learn-verified checks (six total). Evaluation precedence when multiple conditions occur in a pool is **`gap > warn > unknown > pass`**; empty pools emit `not-applicable`.

| Check ID | Scope / Trigger | Pass | Gap / Warning | Unknown |
| --- | --- | --- | --- | --- |
| `asm-hybrid-no-mixed-pool` | Pool has any Arc or Azure Local host | Single placement model per pool | `gap` if placement is `mixed` | Placement not collected |
| `asm-hybrid-hostpool-identity-reader` | Pool holds Arc-enabled hosts | SystemAssigned or UserAssigned host pool MI holds `Reader` (or higher) at the Arc RG, subscription, or MG scope for every Arc server RG | `gap` if MI or effective `Reader` assignment is missing | RBAC role assignments unreadable or partial read |
| `asm-hybrid-arc-extension-healthy` | Pool holds Arc-enabled hosts | Connected Machine agent `Connected` and `CloudDeviceExtension` `Succeeded` | `gap` if extension missing or failed on any host; `warn` if disconnected (without failed/missing extension) | Arc resource group not read |
| `asm-hybrid-no-native-autoscale` | Pool is `avd-hybrid` | No Autoscale plan, Start VM on Connect, or Session Host Configuration enabled | `warn` if Azure-managed lifecycle feature is enabled (platform ignores it) | Intake or config not read |
| `asm-hybrid-supported-os` | Pool is `avd-hybrid` or `mixed` with Arc hosts | Only `Windows Server 2016–2025` (AD DS/hybrid-joined) or single-session `Windows 10/11 Enterprise` | `gap` if client multi-session or Entra-only Windows Server detected | OS or join metadata missing |
| `asm-azure-local-cluster-readiness` | Pool is `azure-local` | Registered Azure Local `23H2+` (`10.0.25398+`, noting 23H2 EOS April 2026 — prefer supported releases) cluster and Custom Location present | `gap` if cluster not registered `23H2+` or Custom Location missing | HCI resources not read |

- **Constraint and interrogation rules:** Alongside `avd-azure-local-disconnected`, add unwaivable `avd-hybrid` rules to `constraints.yaml` (`avd-hybrid-client-multisession`, `avd-hybrid-session-host-config`, `avd-hybrid-server-entra-only`). Add `avd-hybrid` to `interrogation-questions.yaml` (`q-host-placement`).
- **Regional, preview, and scale caveats:** Document in readiness checks and handoff prerequisites that AVD on Azure Local in Azure Government is preview-only without Portal provisioning (HCI 23H2+, noting 23H2 reached end of support in April 2026), and note Azure Resource Manager's default limit of 800 instances per resource type per resource group (which applies to `PrivateLinkScope`) (pin unpinned Learn claims in `avd-assess` during Wave 1B).
- **Collector and validator updates (`avd-current-state`, live RBAC path `standing: guarded`):** Emit `hostPlacement: "avd-hybrid"` for pure non-HCI `Microsoft.HybridCompute/machines` pools (`avd_current_state_facts.ps1`). Collect `arcResourceGroupReaderAssigned` using `Microsoft.Authorization/roleAssignments/read` — keeping raw RBAC payloads strictly in memory (never logged, dumped on error, or embedded in reports), remaining read-only, recommending a dedicated Arc session-host RG to bound `Reader` blast radius, and omitting the boolean with a `planeCollectionState` reason when unreadable. Mirror all six checks in `avd_deployment_validator.ps1` HTML and JSON reports with strict enum/count/boolean allowlisting and HTML-encoding, and classify `Microsoft.HybridCompute/machines` compute hosts in `lib/AvdAnyEstate.psm1`.

### 3. Non-Azure benchmarking and BYO ExternalAttach (`avd-benchmark` + `euc-benchmark-run/v2`)

- **Preserve ADR 0059 Stage 0 freeze on C25 (`avd-benchmark-result/v2`):** Do **not** expand enums in `avd-benchmark-result/v2` (`avd-assess` `v5.x`). Defer C25 non-Azure enum expansion (`hostPlacement`, `hypervisor`, non-Azure `osDiskType`, neutral capacity descriptors, and optional `physicalCores` / `azureLocalTier` `L1 | L2` — excluding disconnected `L3`, where AVD is unsupported) to coordinated **C25 `/v3` (`avd-assess` `v6.0.0`)** Stage 2.5.
- **Wave 2 schema target (`euc-benchmark-run/v2` + `avd-target-adapter/v1`):** Implement non-Azure benchmarking in Wave 2 through `euc-benchmark-run/v2` and `avd-target-adapter/v1` with these controls:
  - **Source quarantine (Decisions 0035/0059):** Restrict `hostPlacement`, `hypervisor` (`azure-iaas | azure-local-hci | hyper-v | vmware-vsphere | nutanix-ahv | kvm | physical | other`), non-Azure `osDiskType` (`LocalStorageSpacesDirect | LocalNVMe | LocalSSD | LocalSAN | ExternalSMB | Unknown`), and neutral capacity descriptors strictly to `source: sandbox` and `source: lab` records. Keep `source: estate` records offline-quarantined with banded sizes only.
  - **Strict descriptor regex and placement binding:** Keep `^Standard_[A-Za-z0-9_]{1,40}$` enforced when `hostPlacement` is omitted or `azure`. Bind non-Azure performance-only capacity descriptors (explicitly **not** billing proxies for physical-core host fees) to placement with zero/leading-zero rejection: `^AzureLocal_[1-9][0-9]{0,2}vCPU_[1-9][0-9]{0,3}GiB$` for `azure-local`, and `^(Hybrid|Custom)_[1-9][0-9]{0,2}vCPU_[1-9][0-9]{0,3}GiB$` for `avd-hybrid`. Fail-closed reject `mixed` pools from benchmarking.
- **BYO `ExternalAttach` adapter (`ConvertFrom-ByoAvdTarget`):** Emit `avd-target-adapter/v1` with `targetSource: "byo-external-attach"`, `hostPlacement`, and `executionTransport` (`arc-run-command | log-analytics-only | manual-ingest`):
  - **Admissibility & production pinning:** Classify `log-analytics-only` and `manual-ingest` as **observational-only** (excluded from ADR 0041/0059 paired dual-ended confirmatory inference in `corpus.json`). Require provenance, clock-skew, and redaction attestation for `manual-ingest`. Default BYO production pools to `log-analytics-only` or `manual-ingest`, forbid `arc-run-command` and active probes without explicit L2 / `go batch` approval, and enforce fail-closed non-production pinning on `avd-target-adapter/v1` (preserving Decision 0041 bans on `rpa-ui-responsiveness` and invasive probes on production pools).
  - **Decision 0052 in-batch redactor:** Mandate fail-closed redaction before artifacts leave the host or resource group, stripping SMB/UNC paths, on-premises hostnames, private IPs, and sovereign endpoints (`.core.usgovcloudapi.net`, `.core.microsoft.scloud`, `.core.eaglex.ic.gov`, `.vault.*`).
  - **Log Analytics ingestion and query caps (`log-analytics-only`):** Verify or apply a `dailyQuotaGb` cap (`0.05 GB/day` default for lab workspaces, disclosing daily-reset blind spots), restrict benchmark queries to `Analytics` tables within the included 31-day retention window, document DCR `> 50%`-drop processing fees and that `Purge` does not reduce billing, and disclose non-Azure egress plus Arc Private Link Scope/PE meters.

### 4. AVD Workbench, Companion MCP, guardrails and BYO deploy routing (`avd-swarm` + `avd-ops`)

- **Placement visibility and XSS safety:** Surface `hostPlacement` badges (`Azure`, `Azure Local`, `AVD Hybrid`, `Mixed`) and Azure Local/Arc posture summaries in `avd-swarm` Workbench UI (`buddy/app/workbench.js`), Zone A `/status/` (`status.js`), and Companion MCP (`_tool_posture_get`). Enforce strict enum/count/boolean allowlisting and HTML-encoding / DOM text-node rendering across all UI, MCP, and report surfaces. Emit an idle-spend warning on `avd-hybrid` posture and handoff views stating that external hypervisor/cloud schedules own 24/7 idle-cost control.
- **Hard plan-gate guardrails:** Enforce placement checks in `avd-swarm` (`avd_propose_change` and plan validation):
  - On `avd-hybrid` pools, block Autoscale plans, Start VM on Connect, Azure VM start/stop/deallocate, and Session Host Configuration actions.
  - On `azure-local` pools, block Azure IaaS VM additions and Azure Files profile migration recommendations ([ADR 0023](0023-azure-local-support.md)).
  - On `mixed` pools, fail closed on lifecycle, scaling, VM-addition, and storage mutations until split into homogeneous pools.
- **Arc `runCommands` execution branch (`standing: guarded`):** Add an approved `Microsoft.HybridCompute/machines/runCommands` (preview; requires Connected Machine agent `>= 1.33`) execution path for safe host-level actions (`catalog/actions/host.restart-agent.yml` and read-only host diagnostics) with mandatory controls:
  - **Least-privilege custom RBAC:** Scope strictly to `Microsoft.HybridCompute/machines/runCommands/{read,write,delete}`. Forbid `Azure Connected Machine Resource Administrator`, `extensions/*`, and `runAsPassword` in automated runs.
  - **L2 out-of-band approval:** Bind execution to ADR 0055 §2 L2 approval (`planHash`, `approvalBatchHash`, `halt-actions`, zero UI execute button).
  - **Pinned static scripts & inline output:** Allow only static, integrity-verified script allowlists (no LLM-generated inline `source.script` or unpinned SAS `scriptUri`) with strict machine, RG, and parameter regex validation. Default to inline scripts with `<= 4 KB` output (no Blob URIs unless lifecycle TTL deletion and Storage/egress meters are explicitly enabled).
  - **Execution safety & cleanup:** Require `Connected` pre-flight, fail closed if `azcmagent` blocks `microsoft.cplat.core/runcommandhandlerwindows`, enforce timeout/idempotency bounds and session-drain/concurrency caps, treat `instanceView`/blob outputs as untrusted data (redacting secrets/hostnames/IPs before returning to `avd-swarm`), delete completed `runCommands/<name>` child resources (`Remove-AzConnectedMachineRunCommand` or fixed-name reuse), and perform post-action `C11`/`C21` re-verification.
- **Structured BYO Deployer Handoff and `/deploy/*` routing:** Note the ADR 0055 `301` redirect from `/deploy/*` to `/workbench/deploy/*` (`workers/app-router/src/routes.mjs`). In Wave 1, compilers (`scripts/interrogation/compile_deploy_config.py` and `scripts/deploy/ConvertFrom-AvdIntakeToDeployConfig.ps1`) enforce a fail-closed allowlist (`hostPlacement` omitted or `azure`; `profileStorageType` omitted, `azure-files`, legacy `azureFiles`, or `anf`). In Wave 2, update `avd-swarm` `_tool_blueprint_draft`, `/workbench/deploy/`, and both compilers to return a structured BYO Deployer Handoff state (emitting **no** `deploy-config/v1`) with links constrained to a static allowlist of `https://learn.microsoft.com/` URLs, plus explicit non-Azure billing and teardown disclosures below.
- **Non-Azure billing meters (explicit `unknown`/manual ceilings, never `$0`):**
  - **Azure Local (3 layers; `L3` disconnected excluded):** Flat monthly per-physical-core host fee (`L1` hyperconverged or `L2` SAN/multi-rack; OEM-licensed deployments with external storage follow separate pricing terms per Microsoft Learn — confirm host-fee eligibility rather than assuming a waiver; disconnected `L3` is excluded because AVD requires Azure cloud brokering and is unsupported on disconnected operations), AVD-for-Azure-Local per-active-vCPU fee, and user access/guest OS charges unless AHB/SA applies.
  - **AVD Hybrid:** Requires **both** an eligible OS user entitlement (M365/Windows Enterprise/VDA for client OS; RDS CAL with SA or RDS USL for Windows Server) and the AVD Hybrid per-user service license (`hybrid-overview#supported-operating-systems-and-licensing`). Separately, when internal already-licensed users access a subscription enrolled in external commercial per-user access pricing, note the double-billing warning (`virtual-desktop/licensing#eligible-licenses-to-use-azure-virtual-desktop`).
  - **Opt-in Arc services:** Arc Windows Server PAYG (auto-bills per physical core/hr after 7-day trial), Windows Server 2016 ESUs (billing Jan 13, 2027), and Change Tracking/Inventory or Best Practices Assessment Log Analytics ingestion.
- **Azure Local and Arc teardown delta & residual billing lag:** BYO handoff docs and future Mode 0 lab estimates must document: removing default `DoNotDelete` locks, deleting the Azure Local ARM resource (on `v12.2504.1001.20+`, deleting only hardware/VMs keeps billing per physical core until disconnected `> 31` days), deleting the Arc resource bridge, custom location, witness/audit storage accounts, and dedicated Key Vault (with soft-delete purge), and budgeting the up-to-24 h Arc WS PAYG billing-adjustment lag, 31-day Azure Local residual window, and the standard 60-day free trial cutoff for new Azure Local registrations in `writtenCostEstimate` max overrun.

### 5. Two-wave rollout, pin sequencing, rollback triggers, and `$0` offline proving bar

| Wave | Repo | Scope | `$0` Offline Proving Check | Rollback Trigger |
| --- | --- | --- | --- | --- |
| Wave 1A | `avd-ops` | ADR 0069, cross-link `avd-hybrid-arc.md`, H1 fail-closed compiler allowlist (`compile_deploy_config.py`, `ConvertFrom-AvdIntakeToDeployConfig.ps1`) | `py -3 scripts/kb/build.py`, `py -3 scripts/kb/validate.py`, `py -3 -m unittest discover -s scripts/kb`, `node scripts/site/build-docs.mjs`, `node --test tests/site.test.mjs`, compiler negative parity tests | Revert PR if any valid `azure`/`azure-files`/`anf` fixture fails |
| Wave 1B | `avd-assess` | C11/C19 updates (keeping C25 `/v2` frozen per ADR 0059), `fact-register.json` grain fix, 6 `method.json` checks, `constraints.yaml`, `interrogation-questions.yaml`, `contracts/README.md`, release tag | `tests/check_contracts.py` and fixtures for `azure-local`, `avd-hybrid`, `mixed`, and `source: estate` quarantine | Hold tag/pin bump if any downstream contract test breaks |
| Wave 2 | `avd-current-state` | Bump `avd-assess` pin, emit `avd-hybrid` placement, `arcResourceGroupReaderAssigned` (`standing: guarded`, in-memory RBAC only), 6 validator checks, `AvdAnyEstate.psm1` Arc compute | Pester tests: pure `avd-hybrid`, `azure-local`, `mixed`, empty pool, RBAC-denied/partial read, HTML encoding | Pin rollback to Wave 1B previous tag on regression |
| Wave 2 | `avd-benchmark` | Bump `avd-assess` pin, `euc-benchmark-run/v2` + `ConvertFrom-ByoAvdTarget` (3 transports), redactor, LA caps | Pester/unit + negative tests: `mixed`, `0vCPU`/`0GiB`, prefix mismatch, observational non-comparability, prod-pool refusal, `source: estate` quarantine | Disable `arc-run-command` transport behind feature flag; fall back to `log-analytics-only` |
| Wave 2 | `avd-swarm` | Bump `avd-assess` pin, placement badges, `mixed`/hybrid/local guardrails, guarded `HybridCompute` `runCommands` (`standing: guarded`) with L2 + custom RBAC + cleanup, BYO blueprint state | Python unit tests for `_tool_posture_get`, guardrails, L2/RBAC/allowlist/redaction checks, JS/UI XSS fixture tests | Revert `runCommands` action branch to manual runbook |
| Wave 2 | `avd-ops` | Structured BYO Deployer Handoff in compilers + `/workbench/deploy/`, static Learn URL allowlist, extend `tests/site.test.mjs` to cover `site/deploy/` | Compiler parity tests asserting **no** `deploy-config/v1` emitted on non-Azure targets + `site/deploy/` HTML/URI safety tests | Fall back to Wave 1A fail-closed compiler throw |

**Pin bump sequencing:** Release `avd-assess` (Wave 1B) and update `PINS.json` / lock files strictly before merging Wave 2 consumer PRs. All Wave 1 and Wave 2 work is proven offline at `$0` cloud spend using synthetic fixtures; live-API collector/execution paths (`Microsoft.Authorization/roleAssignments/read`, `Microsoft.HybridCompute/machines/runCommands`) stay tagged **`standing: guarded`** until verified in a separate spend-gated lab pass requiring `avd-sandbox-handoff` Mode 0, a written cost estimate, and explicit owner `go batch <id> $<total>` approval.

**Rollout status (2026-12-28 — Wave 1A–2C complete):**

- **Wave 1A (`avd-ops/avd-ops#478`):** Merged `2026-12-28T01:17:27Z` (`dc2c2af517221e01a41482efd72d141358e9ce84`) — ADR 0069 proposal, `avd-hybrid-arc.md` cross-link, and H1 fail-closed compiler allowlist.
- **Wave 1B (`avd-ops/avd-assess#212`):** Merged `2026-12-28T02:21:32Z` (`e6e83fcc02b5a98bf6cc39701c688d6b7daa803d`), released in `avd-assess` `v5.7.0` (`6a102314925d595a6ef613c0877e9749e856205a`, `2026-12-28T04:14:27Z`) and `v5.8.0` (`10ac7885e47730c12476f63d413b363d7d9200b0`, `2026-12-28T05:20:21Z`), preserving C25 `/v2` freeze.
- **Wave 2A:**
  - `avd-ops/avd-current-state#220`: Merged `2026-12-28T07:14:38Z` (`8422b882a0a0dce2622d573d1560f180ec6912cd`) — 4-way `hostPlacement`, `standing: guarded` RBAC helper, 6 validator checks, `AvdAnyEstate.psm1` Arc compute, `status.js` UI.
  - `avd-ops/avd-benchmark#81`: Merged `2026-12-28T07:14:59Z` (`b13e157caba91f2ea2d8d0985c5bf22220724463`), released in `avd-benchmark` `v0.3.0` (`00682cb17fc786657976e143e6c5db6d53882053`, `2026-12-28T16:17:41Z`) — `euc-benchmark-run/v2` quarantine, `ConvertFrom-ByoAvdTarget`, Decision 0052 redactor, LA quota guards, C25 `/v2` byte-frozen.
  - `avd-ops/avd-ops#492`: Merged `2026-12-28T07:15:20Z` (`b4c06b6a51063c2776915569877b462c142cc8fd`) — `byo-deployer-handoff/v1` contract (`deployerContract: "none"`, exit `3` default / `0` with `--allow-byo-handoff`), `/deploy/` UI lock + static `learnLinks`, and `site/deploy/` XSS/URI tests.
- **Wave 2B (`avd-ops/avd-swarm#245`):** Merged `2026-12-28T08:20:22Z` (`52bd9a802eb39cfcf8ce874c40103d1648e9d72e`) — `avd-assess@v5.8.0` pin sync, `byo-blueprint/v1`, `hostPlacement` badges/warnings, canonicalized allowlist plan-gate guardrails.
- **Wave 2C (`avd-ops/avd-swarm#247`):** Merged `2026-12-28T16:04:49Z` (`a1f35727ce791c682af22056447327f99c6be639`) — `Microsoft.HybridCompute/machines/runCommands` (`standing: guarded`) transport, `host.arc-diagnostics.yml`, RG-scoped custom RBAC Bicep template, and redact-before-truncate egress hardening.

Live-API paths (`Microsoft.Authorization/roleAssignments/read`, `Microsoft.HybridCompute/machines/runCommands`) remain `standing: guarded` pending a future spend-gated lab pass (`avd-sandbox-handoff` Mode 0 + explicit owner `go batch`).

### Consequences

- **Good:** Closes the `avd-hybrid` and `mixed` blind spots end to end without breaking ADR 0059's C25 `/v2` freeze, duplicating IaC templates, or allowing fail-open Azure IaaS compiles between waves.
- **Good:** Eliminates `fact-register.json` grain drift, quarantines non-Azure descriptors from `source: estate`, and turns silent missing-RBAC failures into deterministic checks before Microsoft enforces `Reader` availability.
- **Good:** Hardens Arc `runCommands` and BYO benchmarking with least-privilege RBAC, L2 approval, in-batch redaction, ingestion caps, and explicit non-Azure billing/teardown disclosures.
- **Bad:** Multi-repo pin sequencing across Wave 1A -> Wave 1B -> Wave 2 requires coordinated PR ordering and keeping `avd-benchmark` non-Azure results in `euc-benchmark-run/v2` until C25 `/v3` (`v6.0.0`).
- **Bad:** Operators deploying greenfield Azure Local or AVD Hybrid still need external IaC tooling (`Azure/FederalAVD`, Microsoft Learn templates, or BYO scripts) until upstream deployers add native support.
- **Neutral:** `avd-hcl` remains retired and `avd-landing-zone` Bicep remains in maintenance mode.

## More Information

Related decisions, family knowledge pages, and upstream Microsoft Learn references grounding this specification.

- Amends [ADR 0023: Azure Local support](0023-azure-local-support.md)
- Aligns with [ADR 0053: Recenter on measurement, benchmarking, and governed automation](0053-recenter-on-measurement-benchmarking-and-governed-automation.md)
- Aligns with [ADR 0056: CI policy reforms and staged repo consolidation](0056-ci-policy-reforms-and-staged-repo-consolidation.md)
- Preserves [ADR 0059: Adopt formal validation mathematics and offline internal verification](0059-formal-validation-mathematics-and-reproducibility.md)
- [AVD Hybrid and Azure Arc](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/landing-zone/avd-hybrid-arc.md)
- [Microsoft Learn: Azure Virtual Desktop on Azure Local](https://learn.microsoft.com/azure/virtual-desktop/azure-local-overview)
- [Microsoft Learn: Azure Virtual Desktop Hybrid overview](https://learn.microsoft.com/azure/virtual-desktop/hybrid-overview)
- [Microsoft Learn: Deploy Azure Virtual Desktop Hybrid](https://learn.microsoft.com/azure/virtual-desktop/deploy-azure-virtual-desktop-hybrid)
- [Microsoft Learn: Azure Arc-enabled servers Run command](https://learn.microsoft.com/azure/azure-arc/servers/run-command)
- Amended by [Decision 0084](0084-consolidate-org-to-three-active-repos-and-archive-vault.md) (consolidates `avd-current-state` into `avd-inspect` and `avd-assess`, `avd-benchmark`, `avd-swarm`, and `avd-landing-zone` into `avd-toolkit`).
