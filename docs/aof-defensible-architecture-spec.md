# Defensible AVD Architecture Against Agentic Offensive Frameworks (AOFs)

Status: Phase 1 accepted (2026-12-20; [Decision 0047](knowledge/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md); 2-round 3-lens red-team complete, 0 Critical remaining). **Addendum (§2.4 Shapes 1–3, §2.5 authority-laundering limits): accepted** (2026-12-20; Decision `0047` amended; Round 1–2 addendum review tracked in section 8; live Azure Ghost Trap / Entra ID P1/P2 deployment remains gated on `go batch <id> $<total>`).

> [!NOTE]
> Community research project. Use at your own risk. No warranty. Personal project, not for production, provided "as is" and not affiliated with the author's employer, Liquidware, ServiceNow, or Microsoft.

This specification translates Time-Based Security (`P > D + R`), [Layered Attack Surface Reduction (LASR)](knowledge/concepts/defensive-minimalism-lasr.md), public research on autonomous offensive agents ([Valenzuela, December 2026](https://www.thinkredactblue.com/blog/defending-against-agentic-offensive-frameworks)), and Microsoft DART's agentic intrusion containment and recovery guidance ([Tech Community `4582026`](https://techcommunity.microsoft.com/blog/microsoft-defender-experts/containment-and-recovery-operation-guidance-in-the-fight-against-agentic-intrusi/4582026); mapped in [dart-agentic-containment-recovery.md](knowledge/concepts/dart-agentic-containment-recovery.md)) into concrete, near-`$0`-idle controls across the active `avd-ops` repositories ([Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md)): `avd-ops`, `avd-assess`, `avd-landing-zone`, and `avd-current-state`.

---

## 1. Threat Model & Core Invariants

Agentic offensive frameworks (AOFs) compress reconnaissance, tool selection, exploitation, and lateral movement from human pace to seconds while remaining bound by the environment the defender builds. Under Winn Schwartau's Time-Based Security inequality (`P > D + R`), **Protection** (`P`) must hold longer than **Detection** (`D`) plus **Response** (`R`).

Five invariants govern every control in this specification:

1. **Zero LLM in the L1 containment path.** Pre-authorized L1 containment executes strictly as a deterministic Azure Automation runbook (`Invoke-AvdHostContainment.ps1`) triggered by verified Azure Monitor alert sources or an explicit operator run—never by an LLM, chatbot, or `avd-swarm` agent. Any `LlmAgent` or unknown trigger provenance fails closed.
2. **Single-host, reversible, time-bounded blast radius.** L1 containment may only drain one session host (`allowNewSession = false`) and attach a quarantine NSG (blocking `Internet`, `VirtualNetwork`, and IMDS `169.254.169.254/32`) to its primary NIC, with an explicit **15-minute default auto-revert** (configurable `5..60` minutes). On auto-revert, **`allowNewSession` stays `false`** until an operator explicitly re-admits the host after completing the L3 checklist (Entra session revocation, host-pool registration-token rotation, and VM re-image).
3. **Active-core boundary ([Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md)).** All Phase 1 controls ship inside `avd-ops`, `avd-assess`, `avd-landing-zone` (core `bicep/` and `planes/security/`), and `avd-current-state`, with zero dependency on parked `avd-swarm`, `avd-second-brain`, `avd-remediate`, or `avd-hcl`.
4. **Zero Actions & Environment dependency ([Decision 0032](knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md) & [Decision 0006](knowledge/decisions/0006-run-anywhere.md)).** Every adopter deployment, canary check, containment action, revert, and teardown runs via Bicep/PowerShell/Azure Automation/Cloud Shell without GitHub Actions or paid SaaS.
5. **Explicit cost gates & sovereign cloud parity ([never leave the meter running](never-leave-the-meter-running.md) & [Decision 0013](knowledge/decisions/0013-azure-us-government-and-gcc-high-support.md)).** Any live Azure deployment requires a written estimate, Cost Management budget preflight, live Azure Retail Prices API (`https://prices.azure.com/api/retail/prices`) grounding for `standing-cost-ledger.json` / `run-cost.json`, and the owner's exact `go batch <id> $<total>`. Opt-in paid meters are separated explicitly from `$0.00`-idle defaults in section 3.

---

## 2. Five Hardening Gaps & Technical Designs

### 2.1 Gap A — Pre-Authorized Deterministic L1 Single-Host Containment

**Problem:** Human-in-the-loop L2 approvals beat slow privilege-escalation chains (hours), but lose to automated lateral movement or exfiltration that completes in under 3 minutes even when detections fire in milliseconds.

**Design (`avd-landing-zone/planes/security/`):**

- **Template:** `planes/security/bicep/modules/preauthorized-containment.bicep` (opt-in via `enablePreauthorizedContainment = false` default in `planes/security/bicep/main.bicep`).
  - **Dedicated session-host RG prerequisite:** The target session-host resource group MUST contain session-host VMs/NICs only—never domain controllers, jumpboxes, or shared infrastructure NICs—so least-privilege RBAC cannot modify non-AVD assets.
  - **Quarantine NSG** (`nsg-${namePrefix}-quarantine`, tag `avd-siem-role=containment-quarantine`):
    - Inbound priority `4000`: Deny `*` from `*` to `*`.
    - Outbound priority `3990`: Deny `*` to `169.254.169.254/32` (**blocks Azure IMDS Managed Identity token minting** from a quarantined host).
    - Outbound priority `4000`: Deny `*` to `Internet`.
    - Outbound priority `4010`: Deny `*` to `VirtualNetwork`.
  - **Azure Automation Account** (`aa-${namePrefix}-contain-${uniqueSuffix}`, `sku: Basic`—500 free job minutes/month, `SystemAssigned` Managed Identity, `disableLocalAuth: true`, tag `avd-siem-role=containment-automation`).
    - Variables initialized safe-off: `ContainmentEnabled = false` (authoritative kill switch), `QuarantineNsgId`, `QuarantineAutoRevertMinutes = 15`, `MinAvailableHosts = 1`, `MonthlyJobMinutesBudget = 400` (circuit breaker leaving 100 free min/mo headroom for reverts), `AllowedResourceGroupNames` (JSON array), `HostPoolResourceId`.
  - **Split Least-Privilege Custom RBAC Roles:**
    - **Session-host RG role** (`${namePrefix}-l1-host-containment`, scoped to the dedicated session-host RG): `Microsoft.Network/networkInterfaces/read`, `Microsoft.Network/networkInterfaces/write`, `Microsoft.Network/networkSecurityGroups/join/action` (paired in deployment guidance with restricting `QuarantineNsgId` and prior NSG IDs), `Microsoft.Compute/virtualMachines/read`, `Microsoft.Resources/tags/read`, `Microsoft.Resources/tags/write`, `Microsoft.DesktopVirtualization/hostPools/read`, `Microsoft.DesktopVirtualization/hostPools/sessionHosts/read`, `Microsoft.DesktopVirtualization/hostPools/sessionHosts/write`.
    - **Automation-account scheduling scope** (for one-shot auto-revert & server-side usage inspection): separate role scoped strictly to that Automation Account allowing `Microsoft.Automation/automationAccounts/schedules/write`, `Microsoft.Automation/automationAccounts/schedules/delete`, `Microsoft.Automation/automationAccounts/jobSchedules/write`, `Microsoft.Automation/automationAccounts/jobs/read`, `Microsoft.Automation/automationAccounts/usages/read`, and `Microsoft.Automation/automationAccounts/variables/read` (zero webhook-key/runbook-code write permissions). Phase 2 server-side alert verification adds read-only `Microsoft.AlertsManagement/alerts/read` **scoped to the dedicated session-host / canary RGs** (not the Automation Account, where VM/RG alerts do not reside).
    - **Forbidden in Gap A roles:** Zero `Microsoft.Authorization/*`, zero Entra/Graph permissions, zero Key Vault or Storage data actions, zero VM delete/deallocate actions (any Phase 2 hold-expiry or Ghost Trap auto-deallocation uses a separate, dedicated RG-scoped role/auto-shutdown schedule), and zero subscription-level write scope. *(Phase 2 hardening: pair NIC/NSG writes with Azure Policy / ABAC restricting updates to `QuarantineNsgId` or approved NSGs.)*
- **Trigger, Correlation, & Auto-Revert Architecture:**
  - **Phase 1 (implemented in this PR series):** Bicep infrastructure (Quarantine NSG, Automation Account, safe-off variables, split least-privilege roles) + deterministic runbook `Invoke-AvdHostContainment.ps1` verified offline across every fail-closed gate, compensating rollback, idempotency, revert hold/expiry, SSRF allowlist, and injection-escaped `l3Handoff`.
  - **Phase 2 (live sandbox drill, requires `go batch`):** Wire authenticated Azure Monitor alert webhooks through a budgeted external dedup/correlation receiver that checks `ContainmentEnabled` and `MonthlyJobMinutesBudget` *before* calling `Start-AzAutomationRunbook` (avoiding 1-minute-rounded Automation job billing on fail-closed refusals under AOF floods; receiver Azure service, Retail API meters, and flood rate limits must be specified before build) -> `Invoke-AvdHostContainment.ps1 -Action Isolate`, which verifies alert provenance server-side via `Microsoft.AlertsManagement/alerts/read`, reads subscription Automation job-minute usage via `usages/read`, and registers a **one-shot Automation schedule** at `nowUtc + AutoRevertMinutes` targeting `-Action Revert` (with schedule cleanup on `-ForceRevert`, rollback on scheduling failure, and Revert-failure retry/alerting).
  - **Canary signal mapping rule:** Control-plane Honey Key Vault Activity Log Alerts (`§2.4`) emit the Key Vault resource ID, NOT a VM ID. They MUST NOT enter Gate 3 directly unless an upstream deterministic resolver maps caller IP/identity to a single session-host VM resource ID; unmapped canary alerts trigger L3 operator paging directly.
  - **Target `D + R` timing bound (falsifiable Phase 2 drill):** Run against a **disposable non-canary test session host** inside a dedicated test host-pool RG (without `avd-security-canary=true` or `avd-containment-exclude=true`). Define `t_0` = trigger event emitted and `t_stop` = verified data-plane packet drop on the NIC (not ARM `200 OK`), counting timeouts/failures as misses. Target **all `N >= 5` runs `D + R <= 180 s`** (or `N >= 20` runs for a non-degenerate p95 estimate, `D <= 60 s`, `R <= 120 s`). Because `P` (attacker exploit hold time) varies by threat and `Standalone` leaves `AzureCloud`/`Storage` TCP `443` open with pre-minted tokens still valid, `D + R <= 180 s` measures response latency only—never a blanket guarantee that `P > D + R` for every exploit.
- **Separate Fail-Closed Chains in `Invoke-AvdHostContainment.ps1`** (Windows PowerShell 5.1 & PowerShell 7 compatible; pure ARM REST with Managed Identity endpoint or `Get-AzAccessToken`; strict `-ArmEndpoint` allowlist restricted to `https://management.azure.com`, `https://management.usgovcloudapi.net`, and `https://management.chinacloudapi.cn`; test hooks `-InvokeArmScript` and `-ReadAutomationVariable` fail closed whenever `$PSPrivateMetadata` is present):
  - **`-Action Isolate` gate chain (ALL must pass before any write):**
    1. **Kill switch (authoritative):** Reads `ContainmentEnabled` from Automation Account variable when running in Automation (`Get-AutomationVariable` or offline `-ReadAutomationVariable` provider); parameter `-ContainmentEnabled` may NEVER override a `false` Automation variable (`kill-switch-disabled`).
    2. **Job-minute circuit breaker:** Refuses new isolates if `$UsedMonthlyJobMinutes >= $MonthlyJobMinutesBudget` (default `400` of `500` free Basic min/mo, reserving headroom for reverts; Phase 2 replaces caller input with server-side `usages/read`, failing closed on error; `job-minute-budget-exhausted`).
    3. **Trigger provenance:** Both `PrimarySignal.TriggeredBy` and `SecondarySignal.TriggeredBy` must be `DeterministicAlert` or `OperatorManual`; refuse `LlmAgent` or unknown (`llm-trigger-forbidden`). Live production use requires server-side alert verification (Phase 2) before enabling `ContainmentEnabled = true`.
    4. **Dual-signal correlation & strict ARM ID grammar:** Both signals non-null, distinct `SourceCategory` (`Host`, `Network`, `Canary`), identical canonical ARM VM ID matching strict pattern `^/subscriptions/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}/resourceGroups/[A-Za-z0-9._()-]+/providers/Microsoft\.Compute/virtualMachines/[A-Za-z0-9._-]+$` (zero whitespace, quotes, backticks, `$()`, `;`, or newlines) and matching `-TargetVmResourceId`; both timestamps within `CorrelationWindowMinutes` (default `15`) of `$NowUtc` and each other (`single-signal`, `duplicate-source-category`, `signal-target-mismatch`, `invalid-resource-id`, `stale-signal`).
    5. **Scope, exclusion, cooldown, & idempotency:** Target VM RG must appear in `-AllowedResourceGroupNames` (validated case-insensitively); target VM must map to a live session host in `-HostPoolResourceId`; VM tags must NOT carry `avd-containment-exclude=true` or `avd-security-canary=true` (`out-of-scope-rg`, `host-not-in-pool`, `target-excluded`); VM must NOT already carry `avd-quarantine-state` in `@('isolating', 'isolated')` (`already-isolated`); and VM must NOT be inside the **post-revert cooldown latch** (`avd-quarantine-reverted-utc` within `AutoRevertMinutes`, preventing 15-min Isolate/Revert ping-pong loops; `post-revert-cooldown`).
    6. **Primary NIC validation:** Identify the single primary NIC (`properties.primary == true`, or the sole NIC when count is 1); refuse if ambiguous (`ambiguous-primary-nic`). Record prior NSG ID or literal `'none'` when NIC had no NSG.
    7. **Concurrency & availability floor:** Refuse if `quarantinedCount >= MaxConcurrentQuarantined` (default `1`, `concurrency-limit-reached`) or `(healthyAvailableCount - 1) < MinAvailableHosts` (default `1`, requiring `>= 2` hosts in standard pools; single-host labs stay opt-in; `availability-floor-breach`).
    8. **Safe ordering & compensating rollback:** Executes (a) transient tags `avd-quarantine-state=isolating` + `avd-scaling-exclude=true` (saving prior `avd-scaling-exclude` and `allowNewSession`; Phase 2 acquires an atomic lease/ETag lock before Gate 7, persists authoritative `prev-nsg`, `expires-utc`, holds, and exclusions in a **dedicated control-plane state store**—e.g., separate Storage Table or state-only Automation Account—*before* NIC swap, isolated from both VM `tags/write` and the main Automation Account's config variables, and defines retry/alerting if compensating rollback fails), (b) session host `allowNewSession = false`, (c) primary NIC NSG swap to `QuarantineNsgId`, (d) promote `avd-quarantine-state=isolated` ONLY after NIC swap succeeds (eliminating crash-window deadlock). If any write fails, immediately restores prior drain state and tags (`status = 'rolled-back-on-error'`). *(Note: `avd-scaling-exclude=true` only stops Autoscale from acting on the quarantined VM itself—it does NOT stop Autoscale from starting standby replacement hosts when `allowNewSession = false` or lost heartbeats reduce capacity; see cost note below.)*
  - **`-Action Revert` pre-check chain (separate from Isolate — never deadlocks on kill switch, signals, or concurrency!):**
    1. Target VM RG must be in `-AllowedResourceGroupNames` (`out-of-scope-rg`).
    2. Target VM must carry `avd-quarantine-state` in `@('isolating', 'isolated')` (`not-isolated`).
    3. If `avd-quarantine-hold=true` and not `-ForceRevert`: return `status = 'held'` (check `avd-quarantine-hold-expires-utc`, emitting an expiry warning if past due per `never-leave-the-meter-running.md`; past expiry, operator/auto-shutdown must deallocate the VM to stop billing).
    4. If `$NowUtc < avd-quarantine-expires-utc` and not `-ForceRevert`: return `status = 'not-expired'`.
    5. Validate `avd-quarantine-prev-nsg` strictly: must be `'none'` OR match the strict NSG ARM ID regex within the **same subscription** and `-AllowedResourceGroupNames` AND **NOT equal `$QuarantineNsgId`** (`invalid-prev-nsg`). Note: `-ForceRevert` falls back to clearing the NIC NSG (`'none'`) if `prev-nsg` is missing/deleted during teardown. *(Phase 2 moves `prev-nsg`, `expires-utc`, holds, and exclusions into the dedicated control-plane state store outside VM `tags/write` and separate from `ContainmentEnabled`/`MonthlyJobMinutesBudget`/`QuarantineNsgId` config variables, since Azure Automation lacks per-variable RBAC.)*
    6. Restore previous NIC NSG (or remove NSG reference if `'none'`), stamp `avd-quarantine-reverted-utc` (cooldown latch), clear quarantine metadata tags, and **keep session host `allowNewSession = false` + `avd-scaling-exclude=true` by default** (safe re-admission: operator passes `-ReadmitHost` only after completing the L3 checklist!). Note clearly that L1 auto-revert is a bounded 15-minute network pause—if the attacker alert remains unacknowledged at T+15 min, operators must place a hold (or deallocate) rather than leaving an un-reimaged host exposed.
- **Injection-safe `l3Handoff` Cloud Shell block & residual token reality:** Blocking IMDS (`169.254.169.254/32`) stops *new* Managed Identity token minting from the quarantined VM, but **pre-minted service principal bearer tokens remain valid for ~60 minutes** (and CAE can be bypassed on REST calls by omitting the `cp1` claim). Every dynamic identifier interpolated into the emitted Cloud Shell snippet passes strict regex validation AND PowerShell single-quote escaping (`'...'` doubling any `'`). Target checklist items 1–6 (items 3–5 tracked as a sibling-repo follow-up PR for `avd-landing-zone`'s `Invoke-AvdHostContainment.ps1` and `Invoke-AvdGhostTrapSnapShut.ps1`, see §6):
  1. Revoke affected Entra ID sign-in sessions (`Revoke-MgUserSignInSession`).
  2. Rotate the host-pool registration token (`New-AzWvdRegistrationInfo` with short TTL).
  3. **DART App/SP containment (when any app/SP credential may be exposed):** Disable Enterprise App user sign-in, deactivate the App Registration and remove all owners, delete/rotate client secrets (preferring certificates or federated credentials), hold disabled for **90 minutes** for bearer-token expiry, and remove SP assignments from `Key Vault Administrator` / `Key Vault Secrets User` at Tenant Root.
  4. **DART Control-phase persistence audit:** Inspect **Azure Automation** accounts/runbooks/schedules/webhooks/variables (including Gap A & Ghost Trap accounts), **Azure Bastion** (C2 abuse), **Storage** access keys, **Azure Arc** remote access/extensions (hybrid/Azure Local nodes), **Intune** platform/compliance scripts, **MDE** unsigned scripts, and **Billing Scope / Tenant Root** RBAC.
  5. **Entra CAP escalation check:** Verify DART active-attack CAPs (`CAP 6` high-risk user Block, `CAP 7` Device Code Flow Block, `CAP 8` Microsoft Graph utilities Block by authoritative App ID, and Workload ID CAPs for malicious Named Locations and High SP risk).
  6. Re-image or replace the compromised session host before passing `-ReadmitHost` or clearing `avd-quarantine-hold=true`.
- **Autoscale & hold cost risks (`never-leave-the-meter-running.md`):**
  - Blocking outbound `Internet`/`VirtualNetwork` severs RD Agent heartbeats, and `allowNewSession = false` persists after 15-minute auto-revert—both reduce available pool capacity and can trigger AVD Autoscale to start standby replacement hosts. **`avd-scaling-exclude=true` does NOT mitigate standby replacement VM billing**; on Autoscale-managed pools, pre-budget standby replacement VM hours (or configure explicit capacity/auto-shutdown controls) before enabling `ContainmentEnabled = true`, and emit a capacity-drain warning on auto-revert.
  - Setting `avd-quarantine-hold=true` MUST include `avd-quarantine-hold-expires-utc` (`<= 7` days, matching `-KeepRunning <until>`), and held VM/disk daily cost stays tracked in `run-cost.json`. In Phase 2, treat missing or past-due `avd-quarantine-hold-expires-utc` as hold expiry enforced by a dedicated VM auto-shutdown schedule or separate scoped hold-expiry deallocate runbook (outside Gap A's no-deallocate role).

### 2.2 Gap B — Burst-Aware Near-Zero SIEM & Sensor Placement

**Problem:** High-volume AOF scanning bursts (tens of thousands of requests) can exhaust `lab`'s `dailyQuotaGb = 0.05` Log Analytics cap and blind hot KQL detection, while mis-scoped gateway sensors delay Priority-1 alerts by hours.

**Design:**

- **Cap-exhaustion threat model (`docs/near-zero-siem-spec.md`):** Keep `dailyQuotaGb = 0.05` in `lab` (`0.02` when Billing Account Reader access is unavailable) to cap Log Analytics ingestion cost; explicitly document burst-induced cap exhaustion and burst-before-cutoff ingestion.
- **Cold-lake independence & burst note:** Azure Monitor Diagnostic Settings export directly to the cold-lake Blob account (`insights-activity-logs`, `insights-logs-*`), bypassing the Log Analytics `dailyQuotaGb` cutoff so evidence survives hot-LA saturation. **Important cost caveat:** `Platform Logs Data Processed` + Blob Hot-tier GB-month capacity + read/list/append transactions are **NOT** capped by `dailyQuotaGb` (append blobs cannot tier to Cool); keep cold-lake export categories narrowly scoped in `lab` and gated by Cost Management budget alerts.
- **Quantitative `OverQuota` spike predicate & paging:**
  - Define an **unexpected `OverQuota` spike** as `>= 1` `_LogOperation` `OverQuota` event in any 60-minute window outside a documented/tagged approved load-test window.
  - **Default `$0` path:** Daily free `_LogOperation` query check in `avd-current-state` (`C11`/`C34`; carries up to a 24-hour blind window for 60-minute bursts).
  - **Opt-in real-time paging path:** Scheduled Query Alert routed to a standard Azure Monitor Action Group in Phase 1 (decoupled from [Decision 0040](knowledge/decisions/0040-serverless-avd-alz-alert-paging.md), which remains `status: proposed` until accepted and implemented; separate opt-in meter in section 3, off by default in `lab`). Note that delayed Cost Management alerts do not pause Diagnostic Settings; in `lab`, keep cold-lake categories narrowly scoped or accept explicit burst-overage disclosure until an exporter-pause circuit breaker is added.
- **Sensor-scope posture (`C11` / `C34`):** Track `network.flowLogsEnabledSubnets` (`C11`) and `monitoring.overQuotaAlertConfigured` (`C11`) so operators verify whether gateway/NAT/subnet telemetry preserves true client-to-host identity.

### 2.3 Gap C — Session-Host Maneuver Restriction

**Problem:** Flat east-west subnet reachability and unrestricted outbound egress let compromised sessions probe peer hosts and reach raw-IP C2 callbacks that bypass DNS sinkholes.

**Design (`avd-landing-zone/bicep/modules/network.bicep`, `avd-assess`, `avd-current-state`):**

- **Intra-subnet east-west isolation (`denySessionHostEastWest`, default `true`):**
  - `Deny-SessionHost-IntraSubnet-Outbound` (priority `3900`, `Outbound`, `Deny`, `*`, `sessionHostSubnetPrefix` -> `sessionHostSubnetPrefix`).
  - `Deny-SessionHost-IntraSubnet-Inbound` (priority `3900`, `Inbound`, `Deny`, `*`, `sessionHostSubnetPrefix` -> `sessionHostSubnetPrefix`).
  - Blocks lateral probing without affecting reverse-connect RDP, FSLogix SMB to `snet-private-endpoints`, or Bastion-to-jumpbox access (validated by live AVD session functional check in Phase 2).
- **Default-deny session-host outbound egress (`restrictSessionHostEgress`, opt-in `false` default in `Standalone` mode):**
  - In `HubPeered` mode, `0.0.0.0/0` already routes through `hubFirewallPrivateIp` with FQDN filtering.
  - In `Standalone` mode, `restrictSessionHostEgress = true` adds explicit `Allow` outbound rules (priorities `3500`–`3570`) for required AVD service tags (`WindowsVirtualDesktop`, `AzureActiveDirectory`, `AzureCloud`, `AzureMonitor`, `AzureKeyVault`, `Storage` TCP `443`; `AzureCloud` TCP `1688` KMS; `sessionHostSubnetPrefix` -> `privateEndpointSubnetPrefix` TCP `443`/`445`), followed by `Deny-Internet-Outbound` (priority `4090`, `Outbound`, `Deny`, `*`, `*` -> `Internet`).
  - **Residual risk stated explicitly:** Broad `AzureCloud` and `Storage` TCP `443` NSG service tags still permit HTTPS egress to attacker-controlled Azure tenants or Storage accounts. For strict exfiltration/C2 blocking against Azure-hosted attacker infrastructure, narrow to regional service tags/Private Endpoints or deploy `HubPeered` Azure Firewall FQDN filtering (`enterprise`).
- **Tier 0 RG separation & immutable backups (DART `4582026`):** Never commingle Tier 0 infrastructure (AD DS, PKI, AD FS, Entra Connect) inside AVD session-host resource groups. Protect all Tier 0 cloud assets with immutable Recovery Services Vault backups so compromised admins cannot delete recovery points.
- **Execution & cross-plane IMDS posture (`C11` / `C34`):** Track `sessionHosts.wdacOrAppLockerEnforced` and `sessionHosts.managedIdentityBroadRbac` (`C11`) and evaluate `sec-host-mi-least-privilege` (`C34`).

### 2.4 Gap D — Near-`$0` Azure-Native Canary Deception & Scanner Exclusion

**Problem:** Autonomous agents systematically probe reachable resources. Without decoys, defenders must distinguish malicious probing from legitimate traffic on every real asset; without scanner exclusions, automated posture checks trigger recurring false alarms on decoys.

**Design (`avd-landing-zone/planes/security/bicep/modules/canary-deception.bicep` & `avd-current-state`):**

Gap D progresses across three opt-in AVD-native tiers implemented offline in `avd-landing-zone`: **Tier 1** (Honey Key Vault + **Shape 2** Empty Honey Host Pool) and **scanner exclusion** (`avd-current-state`), **Tier 2** (**Shape 3** in-session decoy lure script + narrow `EventID=4663` AMA XPath DCR), and **Tier 3** (**Shape 1 "Ghost Trap"** Bicep fixture + Stage 3 Snap-Shut runbook). Live Azure sandbox drills remain gated on a written cost estimate and `go batch <id> $<total>`.

- **Tier 1 — Control-Plane Decoys (`lab` default, `$0.00/mo` idle):**
  - **Honey Key Vault (Phase 1 shipped):** `kv${cleanPrefix}cn${uniqueSuffix}` (<= 24 chars, `standard` SKU, `enableRbacAuthorization: true`, `enableSoftDelete: true`, `softDeleteRetentionInDays: 7`, `enablePurgeProtection: false` in `lab` / `true` in `enterprise`), tagged `'avd-security-canary': 'true'` and `'avd-siem-role': 'canary'`.
    - **Control-plane `$0` default:** Three `$0` Azure Activity Log Alerts scoped strictly to the Honey Key Vault resource ID (`Microsoft.KeyVault/vaults/write`, `Microsoft.KeyVault/vaults/secrets/write`, `Microsoft.KeyVault/vaults/delete`), verified against the live subscription-wide `activityLogAlertCeiling` (`< 80` of `100` hard limit) via preflight script—not solely a static Bicep param.
    - **Explicit data-plane blind spot:** Activity Log Alerts detect ARM control-plane tampering only, NOT data-plane `SecretGet`/`SecretList` probing. Enabling `AuditEvent` diagnostic export incurs unledgered `Platform Logs Data Processed` / Blob or LA ingestion charges (and a paid Scheduled Query Alert to page in real time); keep optional and budgeted separately in section 3.
  - **Shape 2 — Empty Honey Host Pool (accepted; offline Bicep shipped):** Empty `Microsoft.DesktopVirtualization/hostPools` (0 session-host VMs, tagged `'avd-security-canary': 'true'` and `'avd-siem-role': 'canary'`) monitored by `$0` Activity Log Alerts (`Microsoft.DesktopVirtualization/hostPools/write`, `Microsoft.DesktopVirtualization/hostPools/sessionHosts/write`, `Microsoft.DesktopVirtualization/hostPools/delete`, plus registration-token retrieval actions where emitted by ARM Activity Log), checked against the same live subscription-wide `< 80` of `100` `activityLogAlertCeiling`.
    - **Feed-lure guard:** Optional broker-level feed lures emitting `WVDConnections`/`WVDErrors` (sharing the `5 GB/mo` PAYG Log Analytics allowance and workspace `dailyQuotaGb` cap per [`docs/near-zero-siem-spec.md`](near-zero-siem-spec.md)) MUST ONLY be assigned to canary/non-human accounts—never real employees—to prevent curiosity-driven false positives.
- **Tier 2 — Host-Side In-Session Lures (opt-in, `$0.00/mo` idle):**
  - **Shape 3 — In-Session Host Canary Lures + Narrow SACL/XPath Tripwire (accepted; offline script & DCR shipped):** Read-only decoy admin config/breadcrumb placed outside user profiles (e.g., `C:\ProgramData\...`) referencing the Gap D Honey Key Vault or an optional internal decoy URI, monitored via NTFS SACL (`Event ID 4663`) collected by an **agent-side AMA Windows Event Log XPath filter** (`0 bytes/day` idle, avoiding `> 50%` KQL DCR transformation fees) or MDE `DeviceFileEvents`.
    - **Gap A VM-ID attribution:** Unlike control-plane Honey Key Vault alerts, `Event ID 4663` carries the canonical ARM VM Resource ID, user SID, and process name—directly satisfying Gap A's deterministic VM-ID requirement for `SourceCategory = Canary`.
    - **Noise exclusion:** Windows Event Log XPath 1.0 lacks regex/wildcards and therefore **breaks on versioned Defender paths** (`Platform/<ver>/MsMpEng.exe`). Exclude the dedicated canary directory from Windows Defender, Windows Search, and backup/inventory scans at the **OS/policy layer** and/or filter process names via MDE `DeviceFileEvents`—do not rely on static AMA XPath `ProcessName` path-string exclusions as a deterministic Gap A Canary trigger.
- **Tier 3 — Full-Containment Fixture (optional `enterprise` / Phase 2 drill, metered OS disk / `$0.00/hr` idle compute):**
  - **Shape 1 — "Ghost Trap" Full-Containment Canary Session Host Fixture (accepted; offline Bicep & Snap-Shut shipped, `enableCanaryGhostTrap = false` default, live deploy gated on `go batch`):**
    - *Zero-escape topology:* Dedicated Resource Group + separate, zero-peered VNet (zero peering or routes to production VNets, hub, DCs, or Private Endpoints); isolated Entra-joined (never production AD); zero FSLogix shares; zero real apps or data; **zero Azure RBAC role assignments** on the VM Managed Identity (AMA authenticates via DCR/DCE association without ARM RBAC); tagged `'avd-security-canary': 'true'`, `'avd-scaling-exclude': 'true'`, and `'avd-containment-exclude': 'true'`.
    - *Born-quarantined network & IMDS:* Outbound NSG allows ONLY minimum AVD reverse-connect and telemetry service tags (`WindowsVirtualDesktop`, `AzureActiveDirectory`, `AzureMonitor`, KMS TCP `1688`), explicitly denying `VirtualNetwork`, `Internet`, `Storage`, and `AzureCloud:443`. Host Windows Firewall restricts IMDS (`169.254.169.254`) to `SYSTEM`/AMA processes so interactive user sessions cannot query IMDS while the trap is open.
    - *Two opt-in entry modes:*
      - **Mode A (Credential / Feed Trap):** Deallocated VM + `startVMOnConnect: true` + dedicated Canary Entra User locked by Conditional Access strictly to Microsoft's public first-party Azure Virtual Desktop client Application ID (`9cdead84-a844-4324-93f2-b2e6bb768d07`) and assigned strictly to the Ghost Trap Application Group (zero M365 licenses, zero Graph/ARM access, zero real pools; requires Entra ID P1/P2 for Conditional Access, tracked with `renewalDate` / cancel window in `run-cost.json` per [`docs/never-leave-the-meter-running.md`](never-leave-the-meter-running.md)).
      - **Mode B (Control-Plane & Trap-Timer Drill Fixture):** No canary Entra user; triggers on `$0` Activity Log Alerts (`Microsoft.Compute/virtualMachines/start/action`, `Microsoft.Compute/virtualMachines/runCommand/action`, `Microsoft.Compute/virtualMachines/extensions/write`) without requiring `WVDConnections`, serving as a safe target for testing **Ghost Trap's own Stage 3 Snap-Shut timer** and catching unauthorized ARM abuse. *(Decoupled from Gap A: `D + R <= 180 s` containment drills run against a separate disposable **non-canary** test session host without `avd-security-canary=true` or `avd-containment-exclude=true`, per §2.1 Gate 5.)*
    - *4-stage burn-after-read lifecycle:* (1) **Armed/Idle** (deallocated, `$0.00/hr` compute, OS disk meter only) -> (2) **Open & Capture** (`$0` `Microsoft.Compute/virtualMachines/start/action` Activity Log Alert pages defenders immediately; optional paid Scheduled Query Alert covers `WVDConnections` / Mode B abuse subject to ingestion + evaluation latency; one-way AMA XPath export of `4688`, `4104`, `4663`, `WVD*` routes to a **dedicated capped/isolated workspace** or cold-lake Blob export—never sharing `lab`'s `0.05 GB/day` workspace where verbose `4688`/`4104` logs would blind `WVDConnections`) -> (3) **Snap Shut** on a hard `15..30 min` deterministic Azure Automation timer using a **separate Ghost-Trap-RG custom role** (`virtualMachines/deallocate/action`, `hostPools/write`, `networkInterfaces/write`, `networkSecurityGroups/join/action`, and ARM Application Group assignment removal—keeping zero Entra/Graph write permissions in Automation by design): **disable `startVMOnConnect` and unassign the Canary Entra user from the Application Group** (preventing reconnect-wake loops on a dirty trap), attach the Seal NSG denying *all* outbound including `WindowsVirtualDesktop` and IMDS `169.254.169.254/32`, deallocate the VM to halt compute billing (backed by a **bounded Automation watchdog timer plus daily Azure VM auto-shutdown as a last-resort backstop**, noting daily auto-shutdown runs once per day at a fixed UTC hour for up to ~24h fallback exposure disclosed in `run-cost.json`), and emit the L3 operator checklist for immediate Mode A Canary Entra refresh-token revocation and sign-in disable -> (4) **Empty & Reset** (optional TTL-bounded forensic OS-disk snapshot with explicit expiry cleanup governed by [`docs/never-delete-the-last-copy.md`](never-delete-the-last-copy.md) and [`docs/never-leave-the-meter-running.md`](never-leave-the-meter-running.md), then destroy/re-image clean—never reuse a dirty trap).
    - *"Don't look directly into the trap" LLM boundary:* All telemetry captured inside the Ghost Trap is hostile untrusted data; **no LLM, `avd-swarm`, or Foundry agent ever reads raw command lines, script blocks, or files captured inside the trap**. Only typed schema metadata (timestamps, pseudonyms, counts, enums, SHA-256 hashes per [`docs/near-zero-siem-spec.md`](near-zero-siem-spec.md) Invariant 4) enters automated triage; humans inspect raw forensics out-of-band.
- **Active agent deception & prior-art note:** Public analysis of autonomous offensive agent counter-prompting (Thinkst, *Ask Artex to shut itself down*, December 2026, `https://blog.thinkst.com/2026/12/ask-artex-to-shut-itself-down.html`; reference-only prior art—never copy unlicensed code) shows that framework-specific counter-prompting is an arms-race **`P`-extender only**, never a deterministic security boundary, and external HTTP canary fleets stay adopt-not-build ([`docs/build-or-adopt.md`](build-or-adopt.md)). Any optional 2-step attribution HTTP lure (e.g., loopback inside a Ghost Trap or scale-to-zero VNet decoy) MUST drop or sanitize attacker-supplied query strings per [`docs/near-zero-siem-spec.md`](near-zero-siem-spec.md) Invariant 4 so attackers cannot reverse-inject defensive logs or triage prompts.
- **Mandatory scanner exclusion (`avd-current-state` & future `packs/maester/`):**
  - `avd_current_state_collector.ps1` inspects Key Vault and Storage metadata (`tags`) and **excludes** any resource tagged `avd-security-canary=true` from data-plane secret/key/blob probes. Metadata-only counts (`keyVaults.canaryCount`) remain safe and feed `sec-canary-deception` (`C34`).

### 2.5 Gap E — Centralized Agent-Safety & Hidden-Character CI Gate

**Problem:** Untrusted pull requests, docs, and comments can embed Trojan Source bidirectional overrides, invisible Unicode Tag smuggling, or hidden HTML prompt-injection directives targeting automated coding agents and reviewers.

**Design (`avd-ops` centralized per [Decision 0046](knowledge/decisions/0046-centralized-script-and-report-guardrails.md)):**

- Implemented once in `scripts/ops/check_hygiene.py` (`check_agent_safety`, `--check-agent-safety` default on, stdlib-only per Guardrail 6) and executed from an `avd-ops/avd-ops` checkout in `.github/workflows/reusable-hygiene.yml` (`use-local-tools: false` default; fail-closed workflow guards reject `use-local-tools: true` on non-`avd-ops` repos or fork PRs and restrict `tools-ref` to a 40-char lowercase commit SHA or `main`; callers should pin `tools-ref` to the same SHA used in `uses:`; caller `.github/workflows/hygiene.yml` edits still rely on manual review per [`docs/outside-agents.md`](outside-agents.md)).
- **Fail-closed NUL bytes:** Both `check_encoding` and `check_agent_safety` fail closed on any `\x00` byte inside `TEXT_EXTENSIONS` files instead of skipping them silently.
- Detects: bidi controls (`U+061C`, `U+200E`, `U+200F`, `U+202A`–`U+202E`, `U+2066`–`U+2069`), invisible/smuggling characters (`U+00AD`, `U+034F`, `U+200B`–`U+200D`, `U+2060`–`U+2064`, `U+FFF9`–`U+FFFB`), mid-file `U+FEFF` (leading byte-0 BOM remains allowed), variation selectors (`U+FE00`–`U+FE0F`, `U+E0100`–`U+E01EF`), Unicode Tag smuggling (`U+E0000`–`U+E007F`), and high-precision adversarial override phrases inside HTML comments (`<!-- ... -->`) and Markdown reference-link comments (`[label]: # ...` / `[label]: <> ...`) across expanded `TEXT_EXTENSIONS` (including `.sh`, `.ts`, `.txt`, `.svg`).
- **Known limit:** Pattern-based checks target HTML and Markdown reference-link comments only; code comments (`#`, `//`, `/* */`), subtle social engineering, **visible harness/hook impersonation** (forged platform, CI, egress-proxy, or budget-exhaustion notices in visible text or comments), and **worker-to-planner authority laundering** (untrusted external text transcribed by an agent into shared state or summaries) remain covered by manual diff review ([`docs/outside-agents.md`](outside-agents.md)). Deterministic CI checks remain non-waivable by LLM review summaries.

### 2.6 DART App-Plane, Identity, & Control-Plane Alignment

Host-level Gaps A–E do not replace tenant-wide identity and application-plane containment during active agentic intrusions. See [DART agentic containment and recovery](knowledge/concepts/dart-agentic-containment-recovery.md) for the complete mapping of Microsoft DART `4582026` across:

- **Application / Service Principal plane:** 60-minute SP bearer token persistence, CAE `cp1`-claim bypass caveat, 90-minute deactivation window, Workload Identity CAPs (malicious IoC Named Location + High SP risk), MDCA App Governance, and removing SPs from `Key Vault Administrator` / `Key Vault Secrets User` at Tenant Root.
- **Four-phase Cloud Identity playbook (`Isolation -> Control -> Hardening -> Reconnect`):** Minimum two FIDO2 break-glass accounts under change control, CAP 1–9 (including CAP 6 active-attack Block, CAP 7 Device Code Flow Block, CAP 8 Graph utility Block by App ID, CAP 9 named-location security registration) and APT CAPs A–C, admin SSPR disabled (standard-user SSPR enabled), admin-only app consent, cloud-only privileged admins, Billing Scope / Tenant Root / Bastion / Arc / Automation / Storage / Intune / MDE audits, Tier 0 cloud isolation + immutable backups, and net-new-only Entra Connect / AD FS reconnect.
- **M365 hardening lane boundary:** SharePoint/OneDrive `Anyone` link bans, Teams unmanaged/external domain limits, and Exchange review portals remain scoped to companion M365/Maester tooling ([Decision 0037](knowledge/decisions/0037-maester-companion-and-custom-test-pack.md)) rather than core AVD Bicep/PowerShell repos.

---

## 3. Standing Cost Ledger (`lab` Default vs. Opt-In Variable Meters)

Hard `lab` acceptance ceiling aligned with [`docs/near-zero-siem-spec.md`](near-zero-siem-spec.md): **`<= $1.00/month` standing idle / `<= $0.50` Phase A sandbox test**. Live unit prices must be queried via the Azure Retail Prices API (`https://prices.azure.com/api/retail/prices`) before any `go batch <id> $<total>` approval and recorded in `standing-cost-ledger.json` / `run-cost.json` (in `usgov`, use Decision `0013` pinned rate snapshot fallback when live retail pricing API lacks the SKU).

| Control | Tier / Default | Retail API Meter / Expected Monthly Cost | Hard Guard / Cap |
|---|---|---|---|
| Gap A Quarantine NSG | Default when Gap A enabled | `$0.00` (NSG resource + rules) | Zero paid appliances |
| Gap A Automation Account | Opt-in (`false` default) | `Basic` Process Automation (500 free job min/mo; overage per min) + Phase 2 external dedup receiver hosting/state/execution meters (TBD before build) | `MonthlyJobMinutesBudget = 400` circuit breaker (moved *outside* Automation in Phase 2 to prevent 1-min-rounded flood burn); one-shot revert schedule |
| Gap A Held Quarantine VM | Only while `avd-quarantine-hold=true` | Running VM + OS disk rate + potential Autoscale standby replacement VM hours (`avd-scaling-exclude=true` excludes only the tagged host from scaling actions) | Mandatory `avd-quarantine-hold-expires-utc` (`<= 7d`); Phase 2 auto-shutdown/deallocate past expiry |
| Gap B `_LogOperation` daily check | Default (`lab`) | `$0.00` (free daily query; up-to-24h blind window) | `dailyQuotaGb = 0.05` (`0.02` without Billing Account Reader); LA burst-before-cutoff tracked |
| Gap B Cold-lake Blob export | Phase A opt-in | `Azure Monitor: Platform Logs Data Processed`, Blob Hot-tier GB-month capacity (append blobs cannot tier to Cool), read/list/append transactions | NOT capped by `dailyQuotaGb`; Cost Management alerts don't pause exports (narrow categories or explicit burst disclosure) |
| Gap B Real-time `OverQuota` paging | Opt-in (`false` default) | Log Search / Scheduled Query Alert rule (+ optional Decision `0040` Flex Consumption Functions, Storage Table, non-US SMS/Voice meters once accepted) | Off by default in `lab`; requires `go batch` |
| Gap C NSG east-west & egress rules | `denySessionHostEastWest = true`; `restrictSessionHostEgress = false` | `$0.00` (`Standalone` NSG). Opt-in `HubPeered`: Azure Firewall deployment-hour + data-processed GB + **hub-spoke VNet Peering inbound/outbound per-GB** meters; optional Network Watcher Flow Logs per-GB + Blob | Firewall & Flow Logs strictly opt-in `enterprise` / `go batch` |
| Gap D Honey Key Vault + 3 Activity Log Alerts | Opt-in (`false` default) | `$0.00` control-plane idle (0 active secrets/transactions) | Live subscription-wide `activityLogAlertCeiling` preflight (`< 80` of `100`) |
| Gap D Canary `AuditEvent` export + data-plane alert | Opt-in (`false` default) | `Platform Logs Data Processed` / LA ingestion + Scheduled Query Alert | Disabled by default; requires `go batch` |
| Gap D Tier 1 Shape 2 Empty Honey Host Pool + Activity Log Alerts | Accepted; offline shipped (`false` default) | `$0.00` idle (0 VMs; optional `WVD*` feed lure shares the `5 GB/mo` PAYG LA allowance & `dailyQuotaGb` cap) | Live subscription-wide `activityLogAlertCeiling` preflight (`< 80` of `100`) |
| Gap D Tier 2 Shape 3 In-Session SACL + AMA XPath DCR | Accepted; offline shipped (`false` default) | `$0.00` idle ingestion + daily check (`0 B/day`); real-time `SecurityEvent` alerting adds a paid Scheduled Query Alert (1-min/5-min rules exceed `$1.00/mo` `lab` ceiling; ground exact frequency tier via Azure Retail Prices API) or MDE | Triggered bursts capped by `dailyQuotaGb` |
| Gap D Tier 3 Shape 1 Ghost Trap Fixture (`enableCanaryGhostTrap`) | Accepted; offline shipped (`false` default; `enterprise` / drill) | Retail API (`eastus`, 2026-12-20): `Standard HDD Managed Disks` `S10 LRS` `$5.888/mo` (`S10 LRS Disk`) + `$0.0005/10K` ops (or `Standard SSD` `E10 LRS` `$9.60/mo` `E10 LRS Disk` + `$0.91/mo` `E10 LRS Disk Mount` + `$0.002/10K` ops); `$0.00/hr` compute while deallocated; plus on-demand VM compute, **dedicated isolated workspace AMA LA ingestion (`4688`/`4104`/`4663`/`WVD*`), optional Scheduled Query Alert (`WVDConnections`; ground exact evaluation frequency via Retail Prices API — 1-min/5-min exceed `$1.00/mo`), optional forensic snapshot GB-month (TTL + export egress if hashed externally)**, and **Entra ID P1/P2 recurring commitment** (`renewalDate` / cancel window) for Mode A CA | Exceeds `lab`'s `$1.00/mo` ceiling; `15..30 min` auto-seal TTL + Automation watchdog + daily auto-shutdown backstop + `go batch` required |
| Gap E `check_hygiene.py` | Default on | `$0.00` public repos (private repos on GitHub Free consume the 2,000 Actions min/mo pool per Decision `0026`) | Trusted `.avd-ops-tools` checkout (`use-local-tools: false`) |

---

## 4. Teardown Ordering & Clean Parity

`planes/security/scripts/Remove-AvdNearZeroSiem.ps1` aligns strictly with [`docs/near-zero-siem-spec.md`](near-zero-siem-spec.md) §3.4 and [`docs/never-delete-the-last-copy.md`](never-delete-the-last-copy.md):

0. **Non-destructive preflight (before deleting ANY alert, exporter, or sink):**
   - When Log Analytics, cold-lake Blob, canary audit logs, or **Ghost Trap forensic OS-disk snapshots** are in scope, verify `-DiscardLastCopy` or verified external backup file + recomputed SHA-256 hash (`-VerifiedBackupPath` / `-VerifiedBackupHash`) — skip sole-copy backup checks when only Gap A is deployed.
   - Verify zero VMs carry `avd-quarantine-hold=true` and zero active Ghost Trap runs are open (abort cleanly unless operator resolves hold / seals & deallocates trap first).
   - Verify zero NICs remain attached to the Quarantine NSG (abort or require explicit `-Action Revert -ForceRevert` first).
   - Verify operator RBAC across all target resources, including `Microsoft.KeyVault/locations/deletedVaults/purge/action` (for `lab` Honey Key Vault purge) and workspace delete permissions.
1. **Remove exporters & alerts:** Subscription/Entra/resource Diagnostic Settings (including canary Key Vault diagnostics), canary Activity Log Alerts (Honey Key Vault, Shape 2 Honey Host Pool, Ghost Trap), containment trigger alerts, and opt-in Gap C Flow Logs.
2. **Remove pipelines, automation & bindings:** Containment Automation Account & schedules (including Ghost Trap snap-shut/auto-shutdown schedules), Phase 2 external dedup receiver (when deployed), **all** custom RBAC role assignments (`l1-host-containment` on session-host RG, `l1-containment-scheduler` on Automation Account, and any separate Ghost Trap VM-deallocate or hold-expiry role; wait/retry propagation before removing role definitions to avoid `RoleDefinitionHasAssignments`), Shape 3 DCR associations / AMA extensions / SACL cleanup, DCR/DCE, and Sentinel (if opted in).
3. **Remove sinks & network:** Log Analytics workspace (`forceDelete` gated on Step 0), cold-lake Storage Account, Honey Key Vault (`lab` purge-protection `false` allows purge for clean deterministic redeploys; `enterprise` purge-protection `true` reserves the vault name for 7 days and is reported explicitly as soft-deleted rather than failing teardown unexpectedly), and Quarantine NSG (confirmed zero attached NICs). For optional Phase 2 **Shape 1 Ghost Trap** and **Shape 2 Honey Host Pool** deployments, delete in strict dependency order: **seal & deallocate trap VM -> delete Ghost Trap VM -> delete trap NIC -> delete OS disk and *all* forensic snapshots (only after Step 0 verified backup + SHA-256 hash—noting snapshot export egress—or `-DiscardLastCopy`) -> delete Ghost Trap Host Pool, Application Group, and Workspace -> delete dedicated zero-peered VNet -> delete Seal/trap NSGs (after VNet removal so subnet NSG association never blocks deletion) -> delete dedicated RG -> delete empty Honey Host Pool -> remove Mode A canary Entra user/CA policy, unassign Entra ID P1/P2 licenses, and verify M365 Admin Center renewal/cancellation status** (plus opt-in `HubPeered` Azure Firewall when applicable). Finish with a post-teardown leftover query failing non-zero if any active resource remains.

---

## 5. Cloud Parity (`commercial` & `usgov`) & Exact Contract Schema Extensions

Per [Decision 0013](knowledge/decisions/0013-azure-us-government-and-gcc-high-support.md), NSG rules, Key Vault RBAC-only, Activity Log Alerts, and Azure Automation Basic exist in both `commercial` and `usgov` clouds. `Invoke-AvdHostContainment.ps1` accepts `-ArmEndpoint` (defaulting to `https://management.azure.com/`) so zero commercial URIs are hardcoded for `usgov`. For Gap D Tiers 1–3, `startVMOnConnect`, Entra Conditional Access, and AMA XPath DCRs exist in both `commercial` and `usgov` (`usgov` uses the Decision `0013` pinned rate snapshot fallback when the retail pricing API lacks a SKU; verify the Mode A AVD client app ID in sovereign clouds before any live `go batch` Ghost Trap deployment).

All schema additions in `avd-assess` are **additive optional properties** (preserving `v4.3.0` compatibility):

### 5.1 `C11` (`current-state-facts.schema.json`)

- `subscriptions[].network`:
  - `sessionHostEgressRestricted` (`boolean|null`)
  - `sessionHostEastWestDenied` (`boolean|null`)
  - `flowLogsEnabledSubnets` (`integer >= 0`)
- `subscriptions[].hostPools[].sessionHosts`:
  - `managedIdentityBroadRbac` (`integer >= 0`)
  - `wdacOrAppLockerEnforced` (`integer >= 0`)
- `subscriptions[].keyVaults`:
  - `canaryCount` (`integer >= 0`)
- `subscriptions[].monitoring`:
  - `overQuotaAlertConfigured` (`boolean|null`)
  - `preauthorizedContainmentEnabled` (`boolean|null`)

### 5.2 `C33` (`security-outputs.schema.json`)

Optional object `defensibleArchitecture` (`additionalProperties: false`):

- `egressDefaultDenyEnabled` (`boolean`)
- `eastWestIsolationEnabled` (`boolean`)
- `canaryEnabled` (`boolean`)
- `preauthorizedContainmentEnabled` (`boolean`)
- `containmentAutoRevertMinutes` (`integer`, min `5`, max `60`)

### 5.3 `C34` (`security-posture.schema.json`) & Exact 6 New Check IDs

Optional object `defensibleArchitecture` (`additionalProperties: false`): `egressRestricted`, `eastWestIsolated`, `hostMiLeastPrivilege`, `canaryDeployed`, `preauthorizedContainmentReady`, `overQuotaPagingReady` (each `boolean|null`).

| `C34` Check ID | Pillar | `claimRef` | `pass` | `warn` / `fail` | `unknown` |
|---|---|---|---|---|---|
| `sec-host-egress-default-deny` | `security-posture` | `ref:lasr#starting-points` | All collected subs `sessionHostEgressRestricted == true` | `fail`: any `false` | missing / `null` |
| `sec-host-east-west-isolation` | `security-posture` | `gap:aof-defensible-architecture` | All collected subs `sessionHostEastWestDenied == true` | `fail`: any `false` | missing / `null` |
| `sec-host-mi-least-privilege` | `security-posture` | `ref:lasr#starting-points` | `totalHosts > 0` and summed `managedIdentityBroadRbac == 0` | `fail`: `> 0` | missing or `totalHosts == 0` |
| `sec-canary-deception` | `security-posture` | `gap:aof-defensible-architecture` | Summed `canaryCount > 0` | `warn`: `0` (opt-in recommended) | missing / uncollected |
| `sec-preauthorized-containment` | `operations` | `gap:aof-defensible-architecture` | Any collected sub `preauthorizedContainmentEnabled == true` *(Phase 2: gate `pass` on verified webhook/provenance/auto-revert/non-tag state readiness, not flag alone)* | `warn`: `false` (opt-in recommended) | missing / `null` |
| `sec-siem-overquota-paging` | `operations` | `ref:avd-security-guide#audit-logs` | Any collected sub `overQuotaAlertConfigured == true` | `warn`: `false` (relies on daily check) | missing / `null` |

*`network.flowLogsEnabledSubnets` and `sessionHosts.wdacOrAppLockerEnforced` are reserved as informational `C11` telemetry fields until host-side/flow-log collectors emit them reliably. Exact role/scope definitions for `managedIdentityBroadRbac` will be pinned in the next `avd-assess` / collector contract update.*

---

## 6. Cross-Repository Mapping

| Repo | Responsibility | Key Artifact(s) |
|---|---|---|
| `avd-ops` | ADR 0047, this spec, DART alignment map, Gap E centralized CI gate | `docs/aof-defensible-architecture-spec.md`, `docs/knowledge/concepts/dart-agentic-containment-recovery.md`, `scripts/ops/check_hygiene.py`, `.github/workflows/reusable-hygiene.yml` |
| `avd-assess` | Gap note, four new `dimensions.yaml` rows, additive `C11`/`C33`/`C34` schema updates; **DART follow-up:** pinned `4582026` reference + gap/dimension updates | `gaps/aof-defensible-architecture.md`, `dimensions.yaml`, `contracts/schemas/*.schema.json` |
| `avd-landing-zone` | Gap C NSG rules, Gap D Honey Key Vault, Gap A deterministic L1 containment; **DART follow-up:** expand `l3Handoff` & Snap-Shut checklists with App/SP 90-min containment, Control-phase persistence audit, and CAP 6/7/8 pointers | `bicep/modules/network.bicep`, `planes/security/bicep/modules/{canary-deception,preauthorized-containment}.bicep`, `planes/security/scripts/{Invoke-AvdHostContainment,Invoke-AvdGhostTrapSnapShut}.ps1` |
| `avd-current-state` | Gap D canary data-plane exclusion, 6 new `C34` posture checks; **DART follow-up:** future read-only checks for Tenant Root KV SPs, Automation RBAC/local-auth, Bastion inventory, and Tier 0 backup immutability | `avd_current_state_collector.ps1`, `Export-AvdSecurityPosture.ps1`, `tests/SecurityPosture.Tests.ps1` |

---

## 7. Verification & Falsifiable Exit Tests

1. **`avd-ops` (offline, this PR):** `check_hygiene.py --root .`, `test_hygiene.py` (all bidi/invisible/tag/comment injection cases), `uvx ruff check`, `scripts/kb/build.py`, `scripts/kb/validate.py`, `unittest discover -s scripts/kb`, `node scripts/site/build-docs.mjs`, and `node --test "tests/*.test.mjs"` all pass.
2. **`avd-assess` (offline, this PR):** `build_index.py --check`, `check_method.py`, `check_contracts.py`, `check_dimensions.py`, `check_wording.py`, `check_bundle.py`, and `AvdAssessBundle.Tests.ps1` all pass with zero banned vendor names.
3. **`avd-landing-zone` (offline, this PR):** Compiled-template Pester checks verify east-west deny rules and opt-in `restrictSessionHostEgress` rules; `bicep lint` passes on all new modules (including Quarantine NSG IMDS deny `169.254.169.254/32`); deterministic Pester tests on `Invoke-AvdHostContainment.ps1` prove every single fail-closed refusal gate (authoritative kill switch, job-minute budget circuit breaker, LLM trigger, single signal, duplicate category, target mismatch, strict ARM ID regex, stale signal, out-of-scope RG, host not in pool, exclusion tag, already-isolated, ambiguous primary NIC, concurrency limit, availability floor), compensating rollback on partial write failure, injection-safe `l3Handoff`, separate Revert pre-check (succeeds with kill switch off, refuses invalid `avd-quarantine-prev-nsg`, respects `avd-quarantine-hold=true`, keeps `allowNewSession = false` unless `-ReadmitHost`), and Step 0 teardown guard checks.
4. **`avd-current-state` (offline, this PR):** Pester tests verify canary-tagged resources receive zero data-plane probe calls, existing 6-check and 10-check fixtures remain unchanged, and all 6 new AOF `C34` checks pass `Test-Json` against `contracts/security-posture.schema.json`.
5. **Phase 2 live sandbox drill (future, gated on `go batch <id> $<total>`):** Run Gap A drills against a disposable **non-canary** test session host (measuring `t_0` simulated attack event -> `t_stop` verified NIC packet drop, counting timeouts/failures as misses; target **all `N >= 5` runs `<= 180 s`** or `N >= 20` runs for p95) for end-to-end auto-isolation + one-shot auto-revert; test Ghost Trap Stage 3 Snap-Shut timer separately (Mode B); verify live AVD reverse-connect RDP & FSLogix under Gap C NSG rules; verify live subscription-wide `activityLogAlertCeiling`; and settle actual cost in `run-cost.json` via the Azure Retail Prices API (`https://prices.azure.com/api/retail/prices`).
6. **Pre-PR audit:** `pre-pr-audit` runs read-only on all four repository branches before opening pull requests.

---

## 8. Red Team Review

Round 1 3-lens adversarial review (`red-team-workflow`, `flash`, 2026-12-20): **`needs-fixes`, 1 C, 7 H, 6 M, 1 L** (18 raw -> 15 unique). All 15 findings were folded directly into this revision and `.github/workflows/reusable-hygiene.yml`:

| # | Sev | Summary | Where it landed |
|---|---|---|---|
| 1 | C | Missing auto-revert plumbing, caller-trusted inputs, unmapped canary VM ID | §2.1 (Phase 1 vs. Phase 2 wiring, authoritative Automation variable, job-minute breaker, canary resolver rule), §3 |
| 2 | H | `reusable-hygiene.yml` ran PR workspace scripts | `.github/workflows/reusable-hygiene.yml` (`use-local-tools: false` default, trusted `.avd-ops-tools` checkout), §2.5 |
| 3 | H | Unfalsifiable `P > D + R`, live AVD check, open `AzureCloud`/`Storage` 443 | §2.1 (`D+R <= 180 s` drill), §2.3 (residual HTTPS risk stated), §7 item 5 |
| 4 | H | PowerShell injection in `l3Handoff` & unvalidated `avd-quarantine-prev-nsg` | §2.1 (strict ARM/NSG regexes + single-quote escaping + same-sub/RG allowlist) |
| 5 | H | Fail-closed gate chain deadlocked `-Action Revert` | §2.1 (separate Isolate vs. Revert pre-check chains) |
| 6 | H | Non-atomic Isolate, missing idempotency/NIC guards, unsafe auto-readmission | §2.1 (already-isolated, primary NIC, compensating rollback, `allowNewSession = false` on revert) |
| 7 | H | Autoscale replacement billing & indefinite `avd-quarantine-hold` | §2.1 (`avd-quarantine-hold-expires-utc`, Autoscale exclusion note), §3 |
| 8 | H | Unledgered Phase A meters & no `$0` VM-scoped dual-signal source | §3 (separated opt-in variable meters), §2.1/§2.2 |
| 9 | M | Quarantine NSG left IMDS `169.254.169.254/32` reachable | §2.1 (priority `3990` outbound deny `169.254.169.254/32`) |
| 10 | M | Broad RG-scoped RBAC & singular/plural scope mismatch | §2.1 (dedicated session-host RG prerequisite, split role scopes) |
| 11 | M | Cold-lake/`AuditEvent` bypass `dailyQuotaGb`, control-plane canary blind spot | §2.2 (quantitative `OverQuota` spike predicate), §2.4 (blind spot stated), §3 |
| 12 | M | Teardown ordering, soft-delete purge, hold guard, RBAC propagation | §4 (Step 0 preflight, hold/NIC guards, purge note, propagation retry) |
| 13 | M | Missing `go batch`, Retail API grounding, live `activityLogAlertCeiling` | §1 invariant 5, §2.4, §3, §7 item 5 |
| 14 | M | Incomplete C11/C33/C34 field & check enumeration | §5.1–§5.3 (all fields and all 6 check IDs enumerated) |
| 15 | L | Narrow HTML-comment-only scan & extension list | `scripts/ops/check_hygiene.py` (added `.sh`, `.ts`, `.txt`, `.svg`), `docs/script-and-report-standards.md` §6, §2.5 |

Round 2 verification review (`red-team-workflow`, `flash`, 2026-12-20; 2-round cap reached): **`0 C`, `7 H`, `7 M`, `3 L`**. Zero Critical findings remained; all concrete code/spec hardening items folded directly into this revision, `scripts/ops/check_hygiene.py`, `preauthorized-containment.bicep`, and `Invoke-AvdHostContainment.ps1`:

| # | Sev | Summary | Where it landed |
|---|---|---|---|
| R2-H1 | H | Unrestricted `-ArmEndpoint` SSRF & live test-hook injection | `Invoke-AvdHostContainment.ps1` (allowlist + `$PSPrivateMetadata` refusal), §2.1 |
| R2-H2 | H | Fail-open `\x00` NUL-byte skip in `check_hygiene.py` | `scripts/ops/check_hygiene.py` + `test_hygiene.py` (fail closed), §2.5 |
| R2-H3 | H | Missing Automation `jobs/read`, `usages/read`, `schedules/delete`, Phase 2 alert read | `preauthorized-containment.bicep` (`containmentScheduleRole`), §2.1 |
| R2-H4 | H | Missing `avd-scaling-exclude` on Isolate, hold expiry action, deleted `prev-nsg` fallback | `Invoke-AvdHostContainment.ps1` (`avd-scaling-exclude`, `-ForceRevert` fallback), §2.1 |
| R2-H5 | H | Auto-revert ping-pong loops & bounded pause clarification | `Invoke-AvdHostContainment.ps1` (`avd-quarantine-reverted-utc` cooldown latch), §2.1 |
| R2-H6 | H | `P > D + R` falsifiability, tail latency, `$0` signal honesty | §2.1 (response-latency qualification), §7 item 5 (`N >= 5`, p95) |
| R2-H7 | H | Unbounded burst exposure, Blob Hot capacity, `0.02` fallback | §2.2, §3 (full Retail API meters & hard `lab` ceilings) |
| R2-M1–M7 | M | `prev-nsg != QuarantineNsgId`, `isolating` -> `isolated` ordering, `totalHosts > 0` `C34` guard, teardown RBAC/enterprise purge note, `usgov` fallback, informational `C11` fields | `Invoke-AvdHostContainment.ps1`, `Export-AvdSecurityPosture.ps1`, §2.1, §3, §4, §5.3 |
| R2-L1–L3 | L | Decision `0040` `proposed` status decoupled, GitHub Free 2,000 min/mo note, public citation note | §2.2, §3 |

### Addendum Red Team (2026-12-20 — §2.4 Shapes 1–3 & §2.5 Authority-Laundering Limits)

Round 1 3-lens adversarial review (`red-team-workflow`, `flash`, 2026-12-20): **`needs-fixes`, `0 C`, `7 H`, `10 M`, `2 L` (19 unique)**. All addendum doc/spec findings folded directly into this revision; Phase 1 runtime code changes remain explicitly deferred to Phase 2 follow-up PRs:

| # | Sev | Summary | Resolution |
|---|---|---|---|
| A1 | H | Ghost Trap Mode B contradicted Gap A Gate 5 | Decoupled Gap A drills (disposable non-canary test host) from Mode B (§2.1, §2.4, §7 item 5) |
| A2 | H | Stage 3 `startVMOnConnect` wake loop, missing auto-shutdown/RBAC, omitted meters | Disable `startVMOnConnect` + unassign Canary user before deallocate; auto-shutdown fallback; separate VM-deallocate role; exact `E10 LRS Disk Mount`, SQA, AMA LA ingestion, snapshot TTL in §2.4 & §3 |
| A3 | H | Teardown NSG-before-VM error, deferred snapshot Step 0 check, omitted resources | Moved snapshot backup/`-DiscardLastCopy` & active-trap check to Step 0; VM -> NIC -> OS disk -> NSGs -> VNet/RG ordering; added omitted resources (§4) |
| A4–A7 | H | Hold-expiry enforcement, Gate 7 lock/crash-safe tag order, `p95` `N >= 5` endpoints, circular `C34` flag | Clarified Phase 2 requirements, `t_0`->`t_stop` endpoints (`all N >= 5 <= 180 s` or `N >= 20`), and Phase 2 `C34` readiness gating (§2.1, §5.3, §7 item 5) |
| A8–A9 | M | Scriptblock test hooks & mutable VM-tag containment state | Tracked as Phase 2 `Invoke-AvdHostContainment.ps1` / Automation-store hardening (doc-only PR does not modify Phase 1 code) |
| A10–A14 | M | Cold-lake burst caveat, external receiver meters/pre-job cap, `avd-scaling-exclude` semantics, `OverQuota` 24h clause, `HubPeered` peering & Entra P1/P2 commitment | Folded into §2.1, §2.2, §2.4, §3 |
| A15 | M | Markdown ref-link comments & extra invisible/variation-selector codepoints in `check_agent_safety` | Documented as known limit in §2.5 (code enhancement deferred from doc-only PR) |
| A16–A17 | M | `Status: accepted` vs proposed Shapes 1–3, `WVD*` shared allowance, `reusable-hygiene.yml` mutable `tools-ref`, `managedIdentityBroadRbac` definition | Split Phase 1 `accepted` vs addendum `proposed` (L3); clarified `WVD*`, `reusable-hygiene.yml`, and `managedIdentityBroadRbac` (§2.4, §2.5, §3, §5.3) |
| A18–A19 | L | NIC/NSG Policy/ABAC, `alerts/read` RG scope, `\z` anchor & `.`/`..` rejection | Scoped `alerts/read` to session-host/canary RGs; noted Policy/ABAC & regex tightening for Phase 2 (§2.1) |

Round 2 verification review (`red-team-workflow`, `flash`, 2026-12-20; **2-round `flash` cap reached, no Round 3 loop**): **`needs-fixes`, `0 C`, `11 H`, `10 M`, `2 L` (23 unique)**. Zero `CRITICAL` findings remained. Concrete addendum/doc fixes folded directly into this revision: `H4` (dedicated control-plane state store reconciled between §2.1 steps 8(a) and Revert 5), `H7` (`avd-scaling-exclude` contradiction removed from §2.1 Autoscale note), `H8` (removed "immediate" `WVDConnections` SQA claim, isolated Ghost Trap workspace from `0.05 GB/day`, clarified Shape 3 SQA meter/tiers in §3), `H9`/`L2` (Stage 3 explicit Ghost-Trap-RG role, Mode B Activity Log Alert triggers, bounded watchdog + daily auto-shutdown backstop, full snapshot/Host Pool/AppGroup/Workspace/Entra P1/P2 teardown, L3 Mode A token revocation), `M9` (Windows Event Log XPath 1.0 `MsMpEng.exe` path limitation), `M10` (non-redundant `OverQuota` predicate, `Azure Retail Prices API` replacing internal tool name), and `L1` (labeled Microsoft's public first-party AVD client App ID GUID). Pre-existing Phase 1 merged-code items (`H1`–`H3`, `H5`–`H6`, `H10`–`H11`, `M1`–`M8`) remain transparently tracked as Phase 2 implementation backlog in `avd-landing-zone` / `avd-current-state` / `avd-ops`; optional single-pass cross-family review recommended before Phase 2 Bicep/PowerShell build.
