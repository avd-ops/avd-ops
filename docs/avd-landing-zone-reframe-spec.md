# avd-landing-zone Reframe Specification: AI-Assisted AVD & Windows 365 Landing-Zone Front Door

**Status:** Accepted (paired with [ADR 0078](knowledge/decisions/0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md))  
**Date:** 2026-12-28  
**Scope:** Cross-repository architecture, contract boundaries, ownership split, and sequenced migration plan across `avd-ops`, `avd-landing-zone`, `avd-assess`, `avd-benchmark`, and `avd-swarm`.

> Community research project. Use at your own risk. No warranty. Test first in a dedicated lab subscription and tenant before using in production.

---

## 1. Executive Summary & Scope Boundaries

This specification reframes `avd-ops/avd-landing-zone` from a maintenance-mode, standalone cloud-native Bicep template into the **active GitHub, CLI, AI-agent, and MCP orchestration front door** for deploying a complete, contract-chained Azure Virtual Desktop (AVD) and Windows 365 landing zone.

### 1.1 Core Commitments

- **Six-repo active core (Option A Wave 0/1 sequencing):** Promoting `avd-landing-zone` from `maintenance` to `active` expands the active core from five to six repositories (`avd-ops`, `avd-landing-zone`, `avd-current-state`, `avd-assess`, `avd-benchmark`, `avd-swarm`). `avd-hcl` stays archived read-only; `avd-liquidware` stays dormant. Under Option A, Wave 0 flips `lifecycle.json` to `active` while legacy root `bicep/` and `site/portal/` remain frozen against feature edits pending Wave 1 deletion; rolling back Wave 1 returns `lifecycle` to `maintenance` in the same commit that restores the annotated protected tag.
- **Upstream-first, zero competing enterprise AVD IaC:** Per [build or adopt](build-or-adopt.md) and [ADR 0003](knowledge/decisions/0003-the-family-ends-at-its-contracts.md), `avd-landing-zone` does **not** compete with Microsoft upstream deployers. It composes pinned `Azure/missionlz` (Platform/Hub) and `Azure/FederalAVD` (AVD Spoke) solely through sanitized, schema-validated, digest-pinned contracts with zero cross-repo runtime coupling.
- **Clear catalog ownership:** `avd-assess` owns canonical schemas (including `avd-pricing-catalog/v1` schema, `C19`, `C37`, `deploy-config/v2`, `federalavd-handoff/v1`, and `win365-handoff/v1`); `avd-ops` owns the dated snapshot bytes (`data/pricing/retail-catalog.snapshot.json` + `data/pricing/retail-catalog.lock.json`, `site/deploy/missionlz-retail-prices.snapshot.json`, `site/deploy/retail-prices.snapshot.json`, `site/deploy/missionlz-contract.json`, and `site/deploy/deploy-contract.json`).
- **Single hosted browser UI:** `https://avd-ops.app/workbench/deploy/` (Zone A zero-network paste-back stepper + offline `.zip`, preserving [ADR 0055](knowledge/decisions/0055-avd-workbench-single-pane-of-glass.md) PR 4b `301` redirects) remains the sole hosted browser deployment UI. ADR 0055's *Workbench* Windows 365/Intune UI scope stays deferred to post-v1 Expansion, while `avd-landing-zone` v1 delivers CLI/Graph Windows 365 readiness. Legacy `avd-landing-zone/site/portal/` retires to a static link-only redirect notice.
- **Unambiguous HEAD (no competing root Bicep):** Existing root `bicep/main.bicep` and `bicep/modules/` are preserved via an annotated, protected ADR 0029 SemVer tag, then removed from `avd-landing-zone` HEAD so neither humans nor AI agents confuse them with `Azure/missionlz` + `Azure/FederalAVD`. Only non-competing `planes/` Bicep (plus an optional minimal Windows 365 ANC spoke template when `networkOwner: anc-mini`) remains.
- **ADR 0066 supersession lock preserved:** `avd-benchmark` retains sole ownership of the sandbox runner and measurement fleet kit (`scripts/runner/` and `infra/guard/`). `lifecycle.json` `superseded_paths` remain enforced by `scripts/ops/check_hygiene.py` Rule B as a deterministic CI stop-sign even while `avd-landing-zone` is `active` (backed by `master` branch protection and owner-only merges).

### 1.2 Explicit Non-Goals (v1)

- No competing Azure AVD host-pool, workspace, or hub/firewall Bicep/Terraform implementation.
- No browser-authenticated Azure/Graph write portal or token storage (`connect-src 'none'` on Zone A `/workbench/deploy/`).
- No autonomous LLM-driven Azure/Graph mutations or spend without deterministic validation, `-WhatIf`, `written-cost-estimate/v2`, and interactive human `go batch <id> $<total> <estimate-sha256>` approval.
- No automated purchasing of Microsoft 365, Intune, or Windows 365 licenses ([ADR 0012](knowledge/decisions/0012-desktop-devops-for-avd-win365-and-intune.md)).
- No Secret/Top Secret Windows 365, MissionLZ, or FederalAVD v1 support claims (all Secret/Top Secret inputs fail closed with `"not publicly documented — verify with Microsoft account team"`).
- No changes to `avd-current-state` (read-only), `avd-benchmark` runner ownership ([ADR 0066](knowledge/decisions/0066-avd-benchmark-sandbox-runner-and-fleet-kit.md)), or `avd-ops` snapshot ownership under [ADR 0074 — Unified Workload Assessment](knowledge/decisions/0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md).

---

## 2. End-to-End Architecture & Layer Stack

```mermaid
flowchart TD
    L4["Layer 4: AI-Assisted Front Door (avd-landing-zone)\nAgent skills (Claude/Copilot/Antigravity/Codex)\n+ Subordinated zero-credential stdio MCP"]
    L0["Layer 0: Intake, Sizing & Pricing\navd-assess schemas (C19 / avd-pricing-catalog/v1)\navd-ops dated snapshots -> avd-workload-plan/v1"]
    L1["Layer 1: Platform / Hub Landing Zone\nPinned Azure/missionlz (MIT, SHA-pinned)\nor brownfield hub -> emits C37"]
    L2["Layer 2: AVD Spoke\nPinned Azure/FederalAVD (MIT, SHA-pinned)\nconsumes deploy-config/v2 + C37 -> emits federalavd-handoff/v1"]
    L3["Layer 3: Shared Control Planes & Windows 365\nplanes/entra | planes/intune (filters + W365 Graph)\nplanes/m365 | planes/security (L1) | planes/platform | planes/power-platform"]
    UI["Hosted Browser UI (avd-ops.app/workbench/deploy/)\nZone A static zero-network stepper + offline .zip"]
    OBS["Day-2 Observation & Measurement\navd-current-state (C11/C21) | avd-benchmark (C25)\navd-swarm Workbench (L0/L1/L2 oversight)"]

    L4 -->|"intent -> schema-validated contracts"| L0
    L0 -->|"deploy-config/v2, win365-handoff/v1"| L4
    L4 -->|"human-approved CLI"| L1
    L1 -->|"C37 (avd-caf-binding/v1)"| L2
    L1 -.->|"optional ANC spoke VNet/egress (networkOwner=missionlz)"| L3
    L2 -->|"federalavd-handoff/v1"| L3
    UI -.->|"same digest-pinned JSON contracts"| L1
    UI -.->|"same digest-pinned JSON contracts"| L2
    L2 --> OBS
    L3 --> OBS
```

| Layer | Responsibility | Primary Owner / Upstream | Contract Boundary |
| :--- | :--- | :--- | :--- |
| **Layer 0** | Deterministic interrogation, workload rightsizing, 5-model pricing, and target placement | `avd-assess` schemas + `avd-ops` snapshot bytes | `C19`, `avd-workload-plan/v1`, `deploy-config/v2`, `win365-handoff/v1`, `avd-pricing-catalog/v1` |
| **Layer 1** | SCCA-aligned Hub VNet, Azure Firewall, DNS Proxy, central Private DNS zones, Ops LAW, AMPLS | Pinned `Azure/missionlz` (MIT, SHA `31545b31...`) or brownfield Hub | `C37` (`avd-caf-binding/v1`) |
| **Layer 2** | Subscription-scoped AVD spoke (`networking`, `sharedServices`, `hostpoolPoc`, `hostpool`, `automatedHostPool`) | Pinned `Azure/FederalAVD` (MIT, SHA `83fd7b29...`) | `deploy-config/v2`, inert `.parameters.json`, `federalavd-handoff/v1` |
| **Layer 3** | Shared Entra groups/CA/Kerberos, Intune assignment filters + W365 Graph provisioning, M365 VDI baselines, deterministic L1 containment, alert paging, optional ANC-mini | `avd-landing-zone/planes/` (`entra`, `intune`, `m365`, `security`, `platform`, `power-platform`, `networking`) | `federalavd-handoff/v1`, `win365-handoff/v1`, `C37`, `networkOwner` mutex |
| **Layer 4** | Human- and AI-agent front door (README, `AGENTS.md`, read-only skills/prompts, CLI harnesses, subordinated stdio MCP) | `avd-landing-zone` | Read-only / validate / emit inert JSON; zero write tokens or subprocesses in MCP |
| **Browser UI** | Zero-network paste-back stepper and offline `.zip` archive | `avd-ops.app/workbench/deploy/` (Zone A) | Same digest-pinned `deploy-config/v2` + `federalavd-handoff/v1` contracts |

**Network ownership mutex (`networkOwner`):** Every deployment contract declares a single `networkOwner` enum value: `missionlz | brownfield | anc-mini | microsoft-hosted`. Schema validation and preflight checks fail closed if a second network writer is configured. `microsoft-hosted` strictly forbids ANC bindings and `planes/networking/`.

### 2.1 Planes Inventory inside `avd-landing-zone/planes/`

- `planes/entra/`: Security groups, Conditional Access baselines, and Entra Kerberos app consent checks (no secrets committed). Conditional Access baselines default to **Report-Only** with a verified named break-glass exclusion and require L3 human confirmation before switching to Enforce.
- `planes/intune/`: Assignment filters (`avd-multisession`, `avd-personal`, `win365-cloudpc`, `physical-desktop`), Settings Catalog baselines, compliance/update rings, and **Windows 365 Graph provisioning policies, user settings, and optional ANC health checks**.
- `planes/m365/`: OneDrive KFM, Teams VDI media optimization, and Microsoft 365 Apps configuration baselines.
- `planes/security/`: Opt-in deterministic, non-LLM L1 single-host containment with 15-minute auto-revert ([ADR 0047](knowledge/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md)). **Excluded from agent skills and MCP**; operated strictly through a separate human runbook.
- `planes/platform/`: Optional serverless alert paging router ([ADR 0040](knowledge/decisions/0040-serverless-avd-alz-alert-paging.md)).
- `planes/power-platform/`: Optional day-2 environments and approval workflows.
- `planes/networking/`: Allowed **only** when `networkOwner: anc-mini` to provide a minimal Windows 365 ANC spoke template (explicit outbound NAT Gateway or Firewall) when neither `Azure/missionlz` nor an existing brownfield VNet supplies it; carries standing-meter cost, tag, `teardownDeadlineUtc`, ordered teardown, and quota gates, and never duplicates `Azure/missionlz` or `Azure/FederalAVD` networking.

---

## 3. AI-Assistance Trust Model & Deterministic Boundary

"AI-assisted" means **agent-native and MCP-assisted over a deterministic core**. LLMs accelerate intent translation, parameter explanation, and preflight interpretation; they never execute cloud mutations, handle secrets, or bypass deterministic validation, spend gates, or human execution approval.

### 3.1 What Lives in the Agent / MCP Layer (Untrusted Producer)

- **Repo-native read-only skills & prompts:** Instruction/skill packs targeting Claude Code (`.claude/skills/`), GitHub Copilot (`.github/prompts/`, `.github/instructions/`), Antigravity (`GEMINI.md`, `AGENTS.md`), and Codex (`AGENTS.md`) covering greenfield AVD, MissionLZ + FederalAVD chaining, Windows 365 Microsoft-hosted vs. ANC onboarding, brownfield `C37` attachment, and safe teardown guidance. Agent skills and prompts are **read-only and emit inert JSON only**: they are forbidden from executing `Invoke-*`, `az deployment`, `Connect-MgGraph`, or `planes/` commands. Wave 1/3 adds a CI lint check verifying repo skills and prompts do not instruct agents to run those commands.
- **Subordinated zero-credential stdio MCP (from [ADR 0072](knowledge/decisions/0072-enhance-avd-design-engine-front-door.md) Wave 3):** Pure-stdlib Python 3.11+ stdio MCP server hosted in `avd-landing-zone` (relocating ADR 0072 Wave 3 `avd-design-mcp` out of `avd-ops`, whose queued entry is retired/disabled in the same Wave 3 release).
  - **Compiler reuse (no forked silo):** Reuses `compile_deploy_config.py` via pinned vendoring or a contract-tested shared stdlib module, guarded by cross-repo golden-vector parity tests.
  - **Frozen tool allowlist & kill switch:** Exposes only deterministic validate, explain, price-lookup, and inert-emit tools on a frozen read-only allowlist. Wave 3 ships the MCP/Graph apply flag **default OFF** behind an explicit opt-in kill switch owned by the repo operator config.
- **Hard MCP invariants:**
  1. **Zero subprocess, shell, network, or cloud credentials:** Bans **all** subprocess/`pwsh`/shell/network spawning and imports (`subprocess`, `os.system`, `os.popen`, `socket`, `urllib`, `http.client`) — including `-WhatIf` and read-only calls — with zero `Az.*` logins and zero Microsoft Graph tokens. Enforced in Wave 3 via an AST/import-allowlist CI test and stripped `AZ_*`/`GRAPH_*` runtime environment (run network-disabled where supported). Live `-WhatIf` and Graph preflight remain operator-executed.
  2. **Host-client egress & redaction boundary:** Server-process `no HTTP egress` does **not** prevent cloud-backed MCP host clients from forwarding prompts and tool outputs to LLM providers. The MCP rejects `exportMode: "local-attach"` and `exportable: false` `avd-pricing-overrides/v1` files by default, reads only explicit operator-passed paths (never auto-scanning `~/.avd-ops/runs/`), and scrubs all MCP responses with `maskDeploySecrets` plus `public-redacted` checks. Local `win365-handoff/v1` files (which may carry UPNs or group IDs) are classified local-only, gitignored, and redacted in logs and MCP replies.
  3. **Platform-neutral secret handling:** Following `docs/guardrails.md §2`, secrets stay in the human shell only via `Read-Host -AsSecureString` or `(Get-AzKeyVaultSecret -VaultName <v> -Name <s>).SecretValue` (never `-AsPlainText`). ARM `reference.keyVault` entries are explicitly forbidden inside inert `.parameters.json`, and all `secureString` values are excluded from emitted files and MCP responses.
  4. **Strict input & output validation plus write confinement:** Enforces Draft 2020-12 `additionalProperties: false`, `<= 512 KB` payload cap, nesting depth `<= 12`, case-insensitive duplicate-key checks, and `__proto__`/`constructor`/`prototype`/`ps*` key rejection on **both** MCP inputs and outputs (`deploy-config/v2`, `avd-caf-binding/v1`, `win365-handoff/v1`, `written-cost-estimate/v2`). Emitted bundles return inline (zero disk writes) or write strictly inside an operator-specified outside-repo directory rejecting symlinks/reparse points, NTFS ADS, UNC paths, and `..` traversal (matching `docs/federalavd-cli-harness-spec.md §5`).
  5. **Full untrusted-input, ARM-expression & shell-metacharacter screening:** Treats pasted logs, ARM outputs, and issue/PR text as untrusted data. Applies `check_hygiene.py`'s full hidden-character set (bidi, zero-width, Unicode tags, BMP/supplementary variation selectors `U+FE00–U+FE0F` and `U+E0100–U+E01EF`, mid-file `U+FEFF`, control characters) plus HTML-comment prompt-override checks. Enforces recursive `{ value }`-only `.parameters.json` validation, rejects `[` after Unicode-whitespace trimming across nested parameter values (or escapes via ARM literal form), bans `$schema`, `reference.keyVault`, and `listKeys`, and rejects `'`, CR/LF, C0/C1 controls, `$()`, and backticks on emitted CLI snippets derived from untrusted fields.

### 3.2 What Stays Strictly Deterministic (Trusted Gate)

- Schema validation and cross-contract SHA-256 digest verification (40-char immutable commit SHAs for `Azure/missionlz` and `Azure/FederalAVD`, plus SHA-256 verification of all pinned contract and snapshot JSONs).
- Pricing and overrun math (`written-cost-estimate/v2`, separating the `744` hrs/mo spend-ceiling gate from `730` hrs/mo annualized comparisons per [ADR 0072](knowledge/decisions/0072-enhance-avd-design-engine-front-door.md) and [ADR 0074 — Unified Workload Assessment](knowledge/decisions/0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md)).
- Non-lab Defender enforcement: non-lab `deploy-config/v2` profiles must set `deployDefender` explicitly and refuse the `deployDefender: false` lab default.
- Pre-deployment `Get-AzSubscriptionDeploymentWhatIfResult` (fail-closed on `Status`, `Error`, `Delete`, or referenced-not-owned `Modify` changes) and Graph read-only preflight.
- Interactive human spend approval (`go batch <id> $<total> <estimate-sha256>` bound to the canonical SHA-256 digest of `written-cost-estimate/v2` from an interactive human prompt that agent stdout cannot satisfy), `teardownDeadlineUtc` tags, `-Pause`/`-ResumePaused`, and ordered multi-RG teardown with sole-copy `-DiscardLastCopy` gate.
- Human execution: Operators invoke `Invoke-MissionLzDeploy.ps1`, `Invoke-FederalAvdDeploy.ps1`, and `planes/` scripts directly in their local `pwsh 7` shell (or Cloud Shell where supported per [ADR 0044](knowledge/decisions/0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md)).

---

## 4. Windows 365 Deployment & Sovereign Parity Contract

### 4.1 Network Deployment Models

Per Microsoft Learn (checked `2026-12-28`):

1. **Microsoft-hosted network (recommended default):** No Azure subscription or customer VNet required for Cloud PC connectivity; Microsoft manages egress, updates, and RDP brokering. Supports Microsoft Entra join and automatic multi-region selection within an **explicit required `geography` enum** matching the active cloud profile. Sets `networkOwner: microsoft-hosted`, which strictly forbids ANC bindings and `planes/networking/`.
2. **Azure Network Connection (ANC, opt-in only):** Used only when at least one of these constraints applies: (a) Microsoft Entra hybrid join (AD DS line-of-sight), (b) direct network-level connectivity to on-premises resources/legacy protocols, or (c) customer-managed egress, firewall inspection, UDRs, or private DNS requirements. Sets `networkOwner` to `missionlz`, `brownfield`, or `anc-mini`, binds the ANC VNet resource ID to the **exact same Azure ARM cloud** as the active cloud profile, and validates ANC supported regions plus PublicIP/Prefix quotas in Wave 3. Because Azure retires default outbound access, any ANC VNet created or wired by `avd-landing-zone` **must** specify an explicit outbound method (NAT Gateway, Azure Firewall via `Azure/missionlz` `C37`, or approved NVA/load balancer rule).

### 4.2 Target Editions, Graph Surface, Permissions & License Boundary

Consumes `win365-handoff/v1` (canonical schema owned by `avd-assess` per [ADR 0074 — Unified Workload Assessment](knowledge/decisions/0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md)):

- **Supported Windows 365 targets (v1):** `win365-enterprise`, `win365-flex-dedicated`, `win365-flex-shared` (Global Cloud only), and `win365-reserve` (Commercial only until Government Learn documentation exists).
- **Graph runtime & portability:** Uses REST-first `Invoke-MgGraphRequest` over the minimal `Microsoft.Graph.Authentication` module (Cloud Shell portable where module/auth allows, or documented local `pwsh 7` execution per [ADR 0044](knowledge/decisions/0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md)) with fail-closed cloud-host and tenant token assertions before any request.
- **Microsoft Graph surface (`deviceManagement/virtualEndpoint/*`) & delegated-only scope ceiling:**
  - **Read-only preflight (`-WhatIf` / audit mode):** Delegated `CloudPC.Read.All`, `DeviceManagementConfiguration.Read.All`, and `Organization.Read.All` only (`GET` checks for provisioning policies, user settings, device images, ANC health checks, and `subscribedSkus` license counts).
  - **Declarative apply (human-executed, separate session):** Windows 365 Administrator role or delegated `CloudPC.ReadWrite.All` plus minimum Intune filter/configuration write scope (`DeviceManagementConfiguration.ReadWrite.All`). Long-lived app-only secrets are **banned in v1**. Broad roles/scopes (`Directory.ReadWrite.All`, `RoleManagement.ReadWrite.Directory`, `Application.ReadWrite.All`, `Global Administrator`) are strictly forbidden.
  - **Identity isolation:** Write sessions never share tokens or identities with `avd-plan` ([ADR 0072](knowledge/decisions/0072-enhance-avd-design-engine-front-door.md)), `avd-current-state`, or `planes/security/` L1 Automation ([ADR 0047](knowledge/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md)).
  - **Idempotency & partial-apply rollback:** Borrow idempotent JSON export/diff/drift-check semantics from `almenscorner/IntuneCD` (MIT) without Windows-only DSC dependencies. Record each created/updated object ID in a local checkpoint so partial multi-step Graph failures report exact completed vs. pending changes and safe compensating steps instead of retrying blindly.
- **Assignment-filter convergence ([ADR 0012](knowledge/decisions/0012-desktop-devops-for-avd-win365-and-intune.md)):** Pin explicit filter rule expressions distinguishing Cloud PC enrollment profiles/models (`win365-cloudpc`), multi-session OS SKUs (`avd-multisession`), single-session AVD hosts (`avd-personal`), and physical endpoints (`physical-desktop`). Block device configuration policy assignment until Graph confirms the filters are assigned and evaluated so multi-session FSLogix/ServerRdsh settings never collide with single-session Cloud PCs.
- **License and data-loss guardrails:** Scripts **never** purchase Windows 365 or Intune licenses (preflight warns on missing SKUs and blocks apply cleanly). Cloud PC reprovisioning or grace-period termination with `-DiscardLastCopy` requires a verified restore-point ID **or** interactive operator re-typing of the target Cloud PC ID, and rejects `-DiscardLastCopy` in non-interactive sessions.

### 4.3 Sovereign Parity Matrix & Mutually Exclusive Cloud Profiles (Verified 2026-12-28)

Three mutually exclusive fail-closed cloud profiles govern ARM, Entra, and Graph endpoints. Unknown or mixed pins abort before any `Connect-AzAccount`, `Connect-MgGraph`, or deployment call:

- **`commercial`:** ARM `AzureCloud` (`management.azure.com`), Entra `login.microsoftonline.com`, Graph `graph.microsoft.com`.
- **`w365-gcc`:** Explicit dual pin — Commercial Entra `login.microsoftonline.com` + Graph `graph.microsoft.com`, paired with `AzureUSGovernment` (`management.usgovcloudapi.net`) ARM only for ANC / gov-cloud data boundary (or `AzureCloud` for FedRAMP IL2 Enterprise/Flex).
- **`usgov-gcch`:** Strict `AzureUSGovernment` (`management.usgovcloudapi.net`), Entra `login.microsoftonline.us`, Graph `graph.microsoft.us` (preserving [ADR 0013](knowledge/decisions/0013-azure-us-government-and-gcc-high-support.md) fail-closed pinning).

| Capability | `commercial` | `w365-gcc` | `usgov-gcch` | Secret / Top Secret |
| :--- | :--- | :--- | :--- | :--- |
| `Azure/missionlz` Hub (`C37`) | Supported | Supported (dual pin) | Supported (`IL5` gated) | `"not publicly documented — verify with Microsoft account team"` (unsupported in v1) |
| `Azure/FederalAVD` AVD Spoke | Supported | Supported (dual pin) | Supported | `"not publicly documented — verify with Microsoft account team"` (unsupported in v1) |
| Windows 365 Enterprise / Flex Dedicated | Supported ([W365 Network](https://learn.microsoft.com/windows-365/enterprise/windows-365-network-deployment-options)) | Supported ([W365 Gov](https://learn.microsoft.com/windows-365/enterprise/introduction-windows-365-government)) | Supported ([W365 Gov](https://learn.microsoft.com/windows-365/enterprise/introduction-windows-365-government)) | `"not publicly documented — verify with Microsoft account team"` |
| Windows 365 Flex Shared | Supported (Global Cloud only per [ADR 0074](knowledge/decisions/0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md)) | Not supported | Not supported | `"not publicly documented — verify with Microsoft account team"` |
| Windows 365 Reserve | Supported (Commercial) | `"not publicly documented — verify with Microsoft account team"` | `"not publicly documented — verify with Microsoft account team"` | `"not publicly documented — verify with Microsoft account team"` |
| Windows 365 Microsoft-Hosted Multi-Region | Supported ([MHN Resiliency](https://learn.microsoft.com/windows-365/enterprise/enhanced-resiliency-mhn)) | Explicit `geography` pin required; verify on Learn | Explicit `geography` pin required; verify on Learn | `"not publicly documented — verify with Microsoft account team"` |
| Windows 365 ANC | Supported ([ANC](https://learn.microsoft.com/azure/architecture/virtual-desktop/windows-365-azure-network-connection)) | Supported (same ARM cloud + explicit outbound) | Supported (same ARM cloud + explicit outbound) | `"not publicly documented — verify with Microsoft account team"` |
| Graph endpoint (`virtualEndpoint`) | `graph.microsoft.com` ([Graph API](https://learn.microsoft.com/graph/api/virtualendpoint-post-provisioningpolicies?view=graph-rest-1.0)) | `graph.microsoft.com` (dual pin) | `graph.microsoft.us` (fail-closed) | `"not publicly documented — verify with Microsoft account team"` |

---

## 5. Repo Ownership Split, Migration Parity & Superseded Paths

### 5.1 File-Level Split: `avd-ops/scripts/deploy/` & Snapshot/Contract Inventory

**Canonical ownership rule:** `avd-assess` owns canonical schemas (`avd-pricing-catalog/v1`, `C19`, `C37`, `deploy-config/v2`, `federalavd-handoff/v1`, `win365-handoff/v1`). `avd-ops` owns the dated snapshot bytes below and publishes them with SHA-256 digests. `avd-landing-zone` consumes pinned snapshots and contracts by explicit `-ContractRoot` or a vendored, SHA-256-locked contract directory (never unpinned schema copies).

| File / Asset | Destination | Role / Region Key / Lockfile |
| :--- | :--- | :--- |
| `Invoke-MissionLzDeploy.ps1` + `MissionLzDeploy.psm1` | **Move -> `avd-landing-zone/scripts/deploy/`** (Wave 2, parity-gated) | Core Platform/Hub lifecycle CLI harness |
| `Invoke-FederalAvdDeploy.ps1` + `FederalAvdDeploy.psm1` | **Move -> `avd-landing-zone/scripts/deploy/`** (Wave 2, parity-gated) | Core AVD Spoke lifecycle CLI harness (Tier 4 verified) |
| `ConvertFrom-AvdIntakeToDeployConfig.ps1` | **Move -> `avd-landing-zone/scripts/deploy/`** (Wave 2, parity-gated) | Intake-to-`deploy-config/v2` CLI converter |
| `tests/deploy/*.Tests.ps1` (8 suites) + `tests/deploy/fixtures/` | **Move -> `avd-landing-zone/tests/deploy/`** (Wave 2, parity-gated) | Unit, contract, and security-guard Pester v5 suites for the moved harnesses |
| `build-deploy-data.mjs`, `build-missionlz-data.mjs`, `build-offline-archive.mjs` | **Stay in `avd-ops/scripts/deploy/`** | Build inputs for `avd-ops.app/workbench/deploy/` static Zone A bundle |
| `extract-federalavd-snapshot.mjs`, `extract-missionlz-snapshot.mjs` | **Stay in `avd-ops/scripts/deploy/`** | Produce pinned snapshot JSONs consumed by `site/deploy/` and `avd-landing-zone` |
| `watch-federalavd-drift.mjs`, `watch-missionlz-drift.mjs` | **Stay in `avd-ops/scripts/deploy/`** | Upstream SHA drift watchers aligned with `avd-ops` central CI |
| `refresh_retail_prices.py`, `probe-contract.json` | **Stay in `avd-ops/scripts/deploy/`** | Refresh helper (`retail-prices.snapshot.json` only) and shared probe contract |
| `data/pricing/retail-catalog.snapshot.json` + `retail-catalog.lock.json` | **Stay in `avd-ops`** (SHA-256 locked) | Canonical `avd-pricing-catalog/v1` snapshot bytes; explicit regional keys |
| `site/deploy/retail-prices.snapshot.json` | **Stay in `avd-ops`** (SHA-256 locked in Wave 2) | FederalAVD stepper snapshot (`Global` + regional keys; refreshed via `refresh_retail_prices.py`) |
| `site/deploy/missionlz-retail-prices.snapshot.json` | **Stay in `avd-ops`** (add SHA-256 lockfile pre-Wave 2) | MissionLZ meter snapshot (`eastus2`, `usgovvirginia`; expand with `centralus`, `usgovarizona` or `-LivePricing`) |
| `site/deploy/missionlz-contract.json`, `site/deploy/deploy-contract.json` | **Stay in `avd-ops`** (SHA-256 locked in Wave 2) | Upstream parameter, meter-definition, and contract manifests |

**Snapshot staleness gate:** All three pricing snapshots carry distinct `pricedAtUtc` timestamps and enforce a 30-day `snapshotWarnDays` gate (`canApproveGoBatch=false` when stale). Overlapping meter lookups (`natGateway:Standard`, `privateEndpoint:Standard`, `Global` vs. regional keys) are deduplicated during Wave 2/3 alignment.

**`avd-ops` callers updated in the Wave 2 removal PR (all 6):**
1. `.github/workflows/hygiene.yml`
2. `.github/workflows/ci.yml`
3. `.github/workflows/azure-double-spike.yml`
4. `tests/test_compiler_parity.py` (retains a pinned cross-repo golden-vector parity suite against `compile_deploy_config.py`)
5. `tests/deploy-ui.test.mjs`
6. `scripts/site/build-agent-readiness.mjs`

### 5.2 Cross-Repo Responsibilities

| Repo | Lifecycle | Primary Ownership After Reframe |
| :--- | :--- | :--- |
| `avd-ops` | `active` | Front-door website (`avd-ops.dev`), KB (`docs/knowledge/`), `avd-ops.app/workbench/deploy/` Zone A static stepper & `.zip`, dated pricing snapshot bytes, centralized `reusable-*.yml` CI, `lifecycle.json`, `repos.json` |
| `avd-landing-zone` | **`active`** (was `maintenance`) | Unified AVD + Windows 365 deployment front door: CLI harnesses (`MissionLZ`, `FederalAVD`, unified orchestrator), `planes/` (`entra`, `intune`/W365, `m365`, `security`, `platform`, `power-platform`, optional `networking` ANC-mini), repo-native read-only agent skills/prompts, subordinated zero-credential stdio MCP |
| `avd-assess` | `active` | Zero-Azure standards library, citation graph, interrogation pack, canonical schemas (`C19`, `C37`, `deploy-config/v2`, `federalavd-handoff/v1`, `win365-handoff/v1`, `avd-pricing-catalog/v1`) |
| `avd-benchmark` | `active` | Benchmark harness, two-tier sandbox runner (`scripts/runner/`), and measurement fleet kit (`infra/guard/`) — **sole owner per [ADR 0066](knowledge/decisions/0066-avd-benchmark-sandbox-runner-and-fleet-kit.md)** |
| `avd-current-state` | `active` | Read-only estate collector, validator, drift engine, `C11`/`C21` producer, and `/interrogate/` portal |
| `avd-swarm` | `active` | AVD Workbench (Zone B hosted/local 3-pane UI), Desktop DevOps triage/remediation, and L0–L3 governed automation |

### 5.3 ADR 0066 `superseded_paths` Enforcement on an `active` Repo

`scripts/ops/check_hygiene.py` (`check_lifecycle()`, under `# Rule B:`) evaluates `superseded_paths` **unconditionally before** checking `if state in ("maintenance", "dormant"):`. Therefore:

- Promoting `avd-landing-zone` to `lifecycle: "active"` lifts Rule C (`Maintenance-Scope:` PR-title/path restrictions) so normal `feat:` PRs work cleanly.
- Keeping `superseded_adr: "0066"`, `superseded_by`, and `superseded_paths` in `lifecycle.json` keeps Rule B active as a **deterministic CI stop-sign** (owner-only merge and branch rulesets on `master` remain the hard security boundary, because Rule B evaluates PR file lists rather than direct pushes). Wave 0 requires branch protection and `check_hygiene.py` on `master`.
- Wave 0 adds three runner globs (`scripts/deploy/*Sandbox*.ps1`, `scripts/runner/**`, `infra/guard/**`) alongside the existing 10 ADR 0066 `superseded_paths` globs and locks Rule B on an `active` `avd-landing-zone` in `scripts/ops/test_hygiene.py`.

### 5.4 Legacy Root Bicep & Portal Retirement

1. **Annotated, protected tag before deletion:** Cut an **annotated, protected** ADR 0029 SemVer tag (for example `vX.Y.Z` / `vX.Y.Z-legacy-bicep` with tag update/delete protection enabled on `avd-ops/avd-landing-zone`) before removing root Bicep so full history stays immutable. Link legacy teardown and budget-shutdown guidance from the Wave 1 `README.md`.
2. **Remove competing root Bicep from HEAD:** Remove `bicep/main.bicep`, `bicep/modules/`, `parameters/` targeting root `main.bicep`, and its duplicate PSRule/AVM workflow steps. Retain non-competing Bicep inside `planes/` (`planes/security/`, `planes/platform/`, optional `planes/networking/` when `networkOwner: anc-mini`).
3. **Retire `site/portal/`:** Replace `avd-landing-zone/site/portal/` with a minimal **static link-only notice** containing `<meta name="referrer" content="no-referrer">` and **zero JS/meta auto-redirect query or hash forwarding**, linking to literal `https://avd-ops.app/workbench/deploy/`.

---

## 6. Sequenced 4-Wave Rollout, Exit Gates & Rollback Criteria

| Wave | Repo(s) | Deliverables | Exit Gate (Proving Check) | Rollback Trigger / Action |
| :--- | :--- | :--- | :--- | :--- |
| **Wave 0** | `avd-ops` | Stage A (ADR 0078 + spec + 1+1 reviews + owner approval); Stage B (ADR 0078 `accepted`, Option A `lifecycle.json` -> `active` with root `bicep/` & `site/portal/` frozen pending Wave 1 and 3 added `superseded_paths` globs, `test_hygiene.py` Rule B-on-active test, `AGENTS.md`, `CLAUDE.md`, `repos.json`, `docs/knowledge/repos/avd-landing-zone.md`, `scripts/site/build-diagrams.mjs`, `credits.json`, `master` branch-protection + `check_hygiene.py` confirmed) | `pr_preflight.py --fix`, `tests/site.test.mjs`, `tests/deploy-ui.test.mjs`, `scripts/ops/test_hygiene.py`, `scripts/kb/validate.py`, `check_hygiene.py --check-workflows` all green | Revert Wave 0 PR; `avd-landing-zone` returns to `maintenance` cleanly |
| **Wave 1** | `avd-landing-zone` | Cut annotated protected tag; remove root `bicep/main.bicep`/`bicep/modules/` & duplicate PSRule/AVM CI; link legacy teardown/budget docs; replace `site/portal/` with static `no-referrer` link-only notice; reframe `README.md`, `AGENTS.md`, `GEMINI.md`, read-only `.claude/skills/`, `.github/prompts/` (CI-checked against `Invoke-*`/`az deployment`/`Connect-MgGraph`/`planes/`); bump `reusable-hygiene.yml` SHA + 40-char `tools-ref` (`use-local-tools: false`, `check-lifecycle: true`, `'edited'` in `pull_request.types`) | `check_hygiene.py --check-lifecycle` blocks un-overridden `superseded_paths` while allowing normal `feat:` PRs; `family-check.mjs` confirms `'edited'` event + hygiene; link/notice/skill-safety checks green | Restore legacy files from the annotated protected tag **and** revert `lifecycle.json` back to `maintenance` in the same commit |
| **Wave 2** | `avd-landing-zone`, `avd-ops` | **Prerequisite gate (before deleting from `avd-ops`):** fix verified `MissionLzDeploy.psm1` bugs (fail-closed teardown M.2–M.6 & M.8 + post-M.8 residual sweep + reset all MissionLZ Defender plans in M.1; align all 7 omitted `deploy-contract.json` meters + `trafficAnalytics:PerGB10Min`, scale `logAnalyticsOverrunUsd` for cloud & `deploySentinel`, cap daily-quota LA `monthly744hUsd` at `31 * laDailyGb`, report `pausedStandingMonthlyUsd` in `Invoke-MissionLzPause`; add `-LivePricing` or expand MLZ snapshot with `centralus`/`usgovarizona` + add MLZ snapshot SHA-256 lockfile; fail-closed quota/SKU/Restriction checks). Then migrate 5 CLI harnesses + 8 Pester suites/fixtures into `avd-landing-zone` with `-ContractRoot`/hash-locked contracts; update all 6 `avd-ops` callers upon removal | Pester v5 (Linux + Windows), `PSScriptAnalyzer`, ADR 0046 help/report hygiene, `docs/federalavd-cli-harness-spec.md §5/§7` security-guard parity tests, exact SHA-256 baseline check against `avd-ops@<sha>`, **both** MissionLZ Core deploy+teardown and FederalAVD `hostpoolPoc` live smoke proofs (or chained `MissionLZ -> C37 -> FederalAVD`; `3/3` fresh runs if logic changes beyond path resolution) with `written-cost-estimate/v2` + owner `go batch <id> $<total> <estimate-sha256>` + `"0 leftovers"` (zero ARM resources AND zero recoverable soft-deleted Key Vaults/Managed HSMs/disks) | Keep `avd-ops/scripts/deploy/` CLI harnesses until Wave 2 prereq + parity + live proofs pass; pin immutable pre-removal `avd-ops` tag/SHA rollback anchor |
| **Wave 3** | `avd-landing-zone`, `avd-ops`, `avd-assess` | Implement `win365-handoff/v1` Graph read-only preflight + declarative apply (`Invoke-MgGraphRequest`, delegated-only least-privilege scopes, partial-apply checkpoint/rollback) + pinned Intune filter convergence + `networkOwner` mutex + ANC region/PublicIP/Prefix quota checks + pre-apply spend/teardown gates on all mutating `planes/` paths; ship subordinated zero-credential stdio MCP (default-OFF apply flag) reusing `compile_deploy_config.py` and retire/disable `avd-ops`'s queued ADR 0072 Wave 3 `avd-design-mcp` entry in the same release | Mocked Graph Pester v5 tests (`commercial`, `w365-gcc`, `usgov-gcch`, zero license purchase, interactive `-DiscardLastCopy` guard), MCP AST/import-allowlist + schema input/output + zero-write/env-strip tests, `avd-pricing-catalog/v1` hash verification, and 1 red-team/audit pass before merge | Keep MCP/Graph apply flag **OFF** by default; read-only preflight and AVD spoke chaining stay unaffected |

---

## 7. Prior Art and Upstream Validation

### Prior-Art & Build-vs-Adopt Card
- **Checked:** `2026-12-28` | **Surface:** Unified AVD + Windows 365 landing-zone orchestration, Graph provisioning, and AI-assisted/MCP deployment front door | **Orgs/Docs Checked:** `Azure/*`, `microsoft/*`, `almenscorner/IntuneCD`, Microsoft Learn (Windows 365 networking/ANC, Graph `virtualEndpoint`, W365 Government, enhanced MHN multi-region resiliency)

| Source / Repo | License | Freshness / Spec | Verdict | Impact on Design |
| :--- | :--- | :--- | :--- | :--- |
| `Azure/missionlz` (`31545b31`, post-`v2.0.0`) | MIT | `2026-10-30` (`v2.0.0` `09652133`: `2026-10-20`) | Adopt | Platform/Hub LZ layer chained via `C37` ([ADR 0077](knowledge/decisions/0077-missionlz-platform-landing-zone-and-c37-chaining.md)) |
| `Azure/FederalAVD` (`83fd7b29`) | MIT | Verified Tier 4 `2026-12-26` | Adopt | Default Azure AVD spoke deployer via `deploy-config/v2` + `federalavd-handoff/v1` |
| `microsoft/Windows365-PSScripts` | MIT | `2026-11-18` | Reference / Interop | Individual Graph sample scripts; no multi-plane orchestration, C37/ANC wiring, or spend/contract gates |
| `microsoft/Microsoft365DSC` | MIT | Active | Borrow Pattern / Optional Interop | Broad M365/Intune/Entra DSC engine, heavy Windows PowerShell/DSC footprint (not Cloud Shell portable, no MissionLZ/FederalAVD/C37 spend-gated orchestration) |
| `almenscorner/IntuneCD` | MIT | Active | Borrow Pattern / Optional Interop | Python backup/restore/CI-CD for Intune & W365 JSON; useful diffing pattern, lacks Azure Hub/AVD composition, deterministic interrogation, or subordinated MCP contracts |
| `microsoft/WindowsCloudAcademy` | MIT | `2026-12-04` | Reference | Hands-on workshop labs, not a governed landing-zone orchestrator |
| `Azure/WindowsAppKiosk` | MIT | `2026-09-02` | Reference | Thin-client kiosk helper, outside landing-zone orchestration scope |

- **Why Build?** No active permissive upstream composes `Azure/missionlz` + `Azure/FederalAVD` + Entra/Intune/Windows 365/M365/Security overlays behind deterministic schema-validated contracts (`deploy-config/v2`, `C37`, `win365-handoff/v1`), zero-credential subordinated MCP/read-only agent skills, and spend-gated teardown.
- **Re-check Trigger:** Official Microsoft unified AVD + Windows 365 landing-zone orchestrator release, major `Azure/FederalAVD` or `Azure/missionlz` breaking release, or >30 days + new deployment surface.

---

## 8. Verification Matrix & Failure Modes

### 8.1 Cost & Standing-Meter Disclosures

- **`Azure/missionlz` Core Hub:** Standing Azure Firewall (`Standard`), Private Endpoint, and Private DNS zone counts are read dynamically from the pinned `Azure/missionlz` snapshot at estimate time (never hardcoded). Disclosed meters include `nva:DataProcessed`, NAT Gateway hourly + data processed, 2x static Public IPs, `trafficAnalytics:PerGB10Min`, `logAnalytics:ExtendedRetention`, `dcr:DropProcessing`, `logAnalytics:BasicAuxQuery`, `network:InterAzEgress`, CMK temp VM burst, RSA-HSM keys, diagnostic storage, and the pre-PATCH `1 GB/day` Log Analytics exposure (`$2.76–$2.88/day`, `$7.52–$8.26/day` with Sentinel).
- **Pause/resume & fixed monthly meters:** `Invoke-MissionLzPause` reports ongoing fixed monthly meters (`pausedStandingMonthlyUsd`: Private DNS zones, RSA-HSM keys, ADDS `P10_LRS` disks, diagnostic storage) alongside `pausedStandingHourlyUsd`. `pausePhase='degraded'` after IP drift blocks `C37` export while Firewall billing continues until resumed or torn down.
- **AVD Spoke (`Azure/FederalAVD`):** `written-cost-estimate/v2` reports dominant meters including AVD session-host compute, NAT/Firewall data processed, Public IPs, Managed HSM hourly + soft-delete retention, disk/Key Vault soft-delete retention, and the `0.05 GB/day` Log Analytics cap (via ARM REST `2023-09-01` PATCH). Non-lab profiles must explicitly set `deployDefender` (refusing the `deployDefender: false` lab default).
- **Windows 365 & mutating `planes/`:** Microsoft-hosted network adds zero Azure VNet meters; ANC adds customer-billed VNet/egress (NAT Gateway or Hub Firewall) meters. Scripts never purchase W365/Intune licenses; estimates disclose Flex/Frontline concurrency vs. named-user licensing. Every mutating `planes/` path (`planes/intune/`, `planes/networking/`, `planes/security/`, `planes/platform/`) requires a pre-apply `written-cost-estimate/v2` (or W365 seat-count diff + ANC standing-meter ceiling), `go batch`, and disclosures for `planes/security/` (Ghost Trap OS disk, isolated LAW, Entra P1/P2, cold-lake Blob) and `planes/platform/` (Flex Consumption/Table Storage + non-US SMS/Voice).
- **Staleness gate:** Pricing snapshots older than 30 days (`snapshotWarnDays`) set `canApproveGoBatch=false` until refreshed.

### 8.2 Key Failure Modes & Guards

| Failure Mode | Impact | Guard / Mitigation |
| :--- | :--- | :--- |
| Contributor/agent edits superseded runner scripts inside `avd-landing-zone` | Splits runner ownership against ADR 0066 | `lifecycle.json` `superseded_paths` (including `scripts/deploy/*Sandbox*.ps1`, `scripts/runner/**`, `infra/guard/**`) enforced by `check_hygiene.py` Rule B as a CI stop-sign backed by `master` branch protection + owner-only merge + `test_hygiene.py` |
| Cloud-backed agent executes shell mutators or hallucinates prices/secrets | Unauthorized spend, mutated tenant, credential leaks | Read-only agent skills (CI-checked ban on `Invoke-*`/`az deployment`/`Connect-MgGraph`/`planes/`), zero-subprocess/zero-network stdio MCP (AST/import allowlist), interactive `go batch <id> $<total> <estimate-sha256>`, host-client egress disclosure, `maskDeploySecrets` scrubbing |
| Sovereign cloud pin mismatch (`w365-gcc` vs. `usgov-gcch`) | Token/resource routed across sovereign boundary | Three mutually exclusive fail-closed profiles; unknown/mixed pins abort before login; Secret/Top Secret fail closed with account-team string |
| Multiple layers create competing VNets/egress | Overlapping routing, double-billed NAT/Firewall | Explicit `networkOwner` mutex (`missionlz | brownfield | anc-mini | microsoft-hosted`); `microsoft-hosted` forbids ANC and `planes/networking/` |
| Duplicate CLI harnesses drift or silent MissionLZ teardown orphans meters | Broken parity, silent standing Firewall/Bastion/VPN charges | Wave 2 prerequisite fixes (fail-closed M.2–M.6 & M.8 + residual sweep + Defender M.1 + cost/quota fixes) + separate MissionLZ & FederalAVD live proofs + `"0 leftovers"` definition before removing from `avd-ops` |
| Intune multi-session AVD policies hit Windows 365 Cloud PCs | Broken Cloud PCs / FSLogix conflicts | Pinned filter rule expressions + Graph verification that filters are assigned and evaluated prior to device configuration assignment |
| Windows 365 ANC VNet deployed without explicit outbound path | Provisioning failures after default outbound retirement | Schema + preflight require explicit NAT Gateway, Hub Firewall (`C37`), or NVA egress on the same ARM cloud + region/PublicIP quota check |
| `avd-ops` `site/deploy/` breaks when CLI harnesses move | Hosted `/workbench/deploy/` regression | Build/snapshot/drift/pricing scripts stay in `avd-ops/scripts/deploy/`; all 6 `avd-ops` callers updated in the Wave 2 removal PR |
| Upstream `Azure/missionlz` or `Azure/FederalAVD` drifts | Silent parameter/template breakage | 40-char immutable commit SHA pinning + `watch-*-drift.mjs` + SHA-256 contract locks + fail-closed `git status --porcelain` / `origin` checks |
