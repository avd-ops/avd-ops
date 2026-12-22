---
title: "0047. Defensible AVD architecture and pre-authorized deterministic L1 containment against AOFs"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md
---

# 0047. Defensible AVD architecture and pre-authorized deterministic L1 containment against AOFs

Harden active `avd-ops` repos against AOFs with opt-in non-LLM L1 single-host isolation and 15-minute auto-revert; LLM agents stay L2/L3.

## Context and Problem Statement

Agentic offensive frameworks (AOFs) compress recon, exploitation, and lateral movement to seconds, outrunning human-in-the-loop L2 approvals and saturating `lab` ingestion caps.

Public evaluations of autonomous offensive agents ([Valenzuela, December 2026](https://www.thinkredactblue.com/blog/defending-against-agentic-offensive-frameworks)) and Microsoft DART's agentic intrusion containment and recovery guidance ([Tech Community `4582026`](https://techcommunity.microsoft.com/blog/microsoft-defender-experts/containment-and-recovery-operation-guidance-in-the-fight-against-agentic-intrusi/4582026), observing sub-3-hour compromises via ARTEX, AntiFox, Hexstrike, and CAIRN) highlight five gaps in AVD defenses under Winn Schwartau's Time-Based Security model (`P > D + R`):

1. **Containment speed vs. L2 approval (Gap A):** Even millisecond detections fail to stop automated lateral movement when containment requires waiting for a human ticket or chat approval.
2. **Burst-induced cap exhaustion and sensor scope (Gap B):** High-volume automated probing can hit the `0.05 GB/day` `lab` Log Analytics cap ([near-zero-siem-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/near-zero-siem-spec.md)), blinding hot KQL detection while mis-scoped gateway sensors mask real client-to-host flows.
3. **Session-host maneuver freedom (Gap C):** Intra-subnet east-west reachability and unrestricted outbound egress let compromised sessions probe peer hosts and reach raw-IP callbacks.
4. **Lack of low-cost estate deception (Gap D):** Automated scanners probe every reachable resource; without Azure-native decoys (and explicit scanner exclusions), defenders lose a high-signal, low-cost asymmetry.
5. **Agent-targeted repo smuggling (Gap E):** Manual PR review alone cannot reliably catch Trojan Source bidi controls, invisible Unicode Tag smuggling, or hidden prompt-injection comments aimed at coding agents.

How should `avd-ops` close all five gaps within the active core ([Decision 0034](0034-consolidate-control-planes-and-park-layers.md)) and near-`$0`-idle constraints ([never leave the meter running](https://github.com/avd-ops/avd-ops/blob/main/docs/never-leave-the-meter-running.md)) without giving any LLM autonomous write authority?

## Considered Options

Three options were weighed.

- **Keep strict L2 human approval for all Azure mutations:** Preserves the simplest governance model, but cannot stop sub-3-minute automated lateral movement or exfiltration even when dual detections fire instantaneously.
- **Authorize LLM/agentic autonomous containment (`avd-swarm` / Foundry auto-isolate):** Fast, but violates the thesis rubric and [Decision 0043](0043-foundry-is-an-optional-host-for-avd-swarm-agents.md) by placing probabilistic models and prompt-injection surfaces in the write path.
- **Deterministic, non-LLM L1 single-host isolation plus Gaps B–E in the active core (`0047`):** Pair preventive maneuver restriction, near-`$0` canary deception (with scanner exclusion), burst-aware SIEM posture, and centralized agent-safety CI with an opt-in, deterministic Azure Automation runbook that isolates at most one host for 15 minutes on correlated dual signals—zero LLM involvement.

## Decision Outcome

Chosen option: **"Deterministic, non-LLM L1 single-host isolation plus Gaps B–E in the active core (`0047`)"**.

Why: This aligns directly with the `L1` tier defined in `docs/thesis/thesis.md` §5 (*act, notify, auto-revert* within 15 minutes inside `$0` bounds) while keeping every LLM, coding agent, and `avd-swarm` workflow strictly at **L2** (propose exact plan, human approves) or **L3** (person-only).

1. **Gap A — Deterministic L1 single-host containment (`avd-landing-zone/planes/security/`):** Opt-in (`enablePreauthorizedContainment = false` default, authoritative `ContainmentEnabled = false` Automation variable kill switch, `MonthlyJobMinutesBudget = 400` circuit breaker). Azure Automation Basic account (`$0` inside 500 free job min/mo) with a dedicated-session-host-RG-scoped custom role that can only drain a session host, swap the primary NIC NSG to a quarantine NSG (blocking `Internet`, `VirtualNetwork`, and IMDS `169.254.169.254/32`), and manage tags—zero Entra, RBAC, Key Vault, Storage data, or delete rights. Track A hardening (`avd-landing-zone#257`) moves mutable quarantine state to a dedicated zero-runbook state-only Automation Account, verifies alert provenance and Automation job-minute usage server-side, guards NIC writes with HTTP `412` ETags, surfaces explicit `rollback-failed`, and enforces `<= 7d` hold-expiry bounds. `-Action Isolate` requires dual correlated signals from distinct source categories (`Host`, `Network`, `Canary`) matching the same strict canonical ARM VM ID within 15 minutes (control-plane Honey Key Vault alerts require deterministic VM mapping first), RG/pool/exclusion/already-isolated/primary-NIC checks, compensating rollback, max 1 quarantined host, and `minAvailableHosts` floor. Separate `-Action Revert` pre-checks restore the validated prior NSG after 15 minutes while keeping `allowNewSession = false` unless `-ReadmitHost` is passed (and skip when `avd-quarantine-hold=true`, paired with `avd-quarantine-hold-expires-utc`), emitting an injection-escaped L3 Cloud Shell handoff block covering Entra session revocation, registration-token rotation, VM re-image, and—aligned with DART `4582026` (tracked as a sibling-repo follow-up for `Invoke-AvdHostContainment.ps1`)—the **App/Service Principal containment sequence** (60-min bearer token persistence, CAE `cp1` bypass caveat, 90-min deactivation hold: disable Enterprise App sign-in, deactivate App Registration and remove owners, delete/rotate secrets preferring certificates/federated credentials, and remove Tenant Root Key Vault SP RBAC) plus DART's **Control-phase persistence audit** (Azure Automation including Gap A/Ghost Trap accounts, Azure Bastion C2, Storage access keys, Azure Arc hybrid/Azure Local nodes, Intune scripts, MDE unsigned scripts, and Billing Scope / Tenant Root RBAC).
2. **Gap B — Burst-aware Near-Zero SIEM (`avd-ops`, `avd-assess`, `avd-current-state`):** Keep `lab` capped at `0.05 GB/day`, explicitly document burst cap-exhaustion risk, keep cold-lake Blob exports independent of the LA cap (noting `Platform Logs Data Processed` / Blob meters are opt-in and not capped by `dailyQuotaGb`), define a quantitative `_LogOperation` `OverQuota` spike predicate (`>= 1` in 60 min or `> 2` in 24 h) with optional [Decision 0040](0040-serverless-avd-alz-alert-paging.md) paging, and track subnet flow-log / visibility posture in `C11`/`C34`.
3. **Gap C — Session-host maneuver restriction (`avd-landing-zone/bicep/modules/network.bicep`):** Enforce intra-subnet east-west deny rules (`denySessionHostEastWest = true` default) and add opt-in default-deny outbound NSG service-tag allowlisting (`restrictSessionHostEgress = false` default in `Standalone`, noting residual HTTPS risk to `AzureCloud`/`Storage` tags; `HubPeered` routes `0.0.0.0/0` via hub firewall). Enforce DART's **Tier 0 in the cloud** separation—never commingling AD DS, PKI, AD FS, or Entra Connect inside AVD session-host resource groups—and protect Tier 0 cloud assets with immutable Recovery Services Vault backups. Track WDAC/AppLocker and VM Managed Identity least-privilege posture in `C11`/`C34`.
4. **Gap D — Three-tier AVD-native canary deception (`avd-landing-zone/planes/security/`, `avd-current-state`):**
   - **Tier 1 (`$0.00/mo` idle):** Opt-in RBAC-only Honey Key Vault (`avd-security-canary=true`) plus opt-in Shape 2 Empty Honey Host Pool (`enableHoneyHostPool = false` default, 4 `$0` Activity Log Alerts checked against live subscription-wide `activityLogAlertCeiling`; `AuditEvent` export remains opt-in/variable-cost). Enforce mandatory metadata-only exclusion of canary-tagged Key Vaults, Storage Accounts, and AVD Host Pools from `avd-current-state` data-plane probes (and future `packs/maester/` sweeps).
   - **Tier 2 (`$0.00/mo` idle):** Opt-in Shape 3 in-session decoy lures (`Set-AvdInSessionCanaryLure.ps1` with OS-layer Defender and Windows Search `NotContentIndexed` exclusions, because Windows Event Log XPath 1.0 cannot match versioned `MsMpEng.exe` paths) plus narrow AMA XPath DCR (`Security!*[System[(EventID=4663)]]`).
   - **Tier 3 (opt-in `enterprise`/drill fixture, metered OS disk / `$0.00/hr` idle compute):** Shape 1 **"Ghost Trap"** (`enableCanaryGhostTrap = false` default) in a dedicated RG and zero-peered VNet with a zero-RBAC Managed Identity, born-quarantined Open NSG, and host IMDS firewall. Supports **Mode A** (CA-locked canary Entra user scoped strictly to Microsoft's public first-party AVD client App ID `9cdead84-a844-4324-93f2-b2e6bb768d07`; Entra ID P1/P2 tracked in `run-cost.json`) and **Mode B** (control-plane and Stage 3 timer drill fixture decoupled from Gap A `D + R <= 180 s` drills). Enforces a hard `15..30 min` Stage 3 Snap-Shut Automation timer with separate Ghost-Trap-RG custom roles (zero Entra/Graph write permissions; disables `startVMOnConnect`, unassigns the Canary user from the AppGroup, attaches the Seal NSG, and deallocates the VM backed by a daily VM auto-shutdown fallback, emitting an L3 Entra revocation checklist), routes `4688`/`4104`/`4663`/`WVD*` to a dedicated isolated telemetry workspace (never sharing `lab`'s `0.05 GB/day` workspace), enforces a zero-LLM raw-capture boundary ("don't look directly into the trap"), and requires strict dependency-ordered teardown (VM → NIC → OS disk → forensic snapshots after Step 0 backup/SHA-256 or `-DiscardLastCopy` → Host Pool/AppGroup/Workspace → VNet → NSGs → RG).
5. **Gap E — Centralized agent-safety CI gate (`avd-ops`, [Decision 0046](0046-centralized-script-and-report-guardrails.md)):** Extend `scripts/ops/check_hygiene.py` and fail-closed `.github/workflows/reusable-hygiene.yml` (default on, executed from trusted `.avd-ops-tools` checkout with fail-closed `use-local-tools` and `tools-ref` guards pinned across active repos) to block Trojan Source bidi controls, zero-width/Unicode Tag smuggling characters, mid-file BOMs, and hidden HTML comment prompt-override directives across active repos.

### Consequences

- Good, because defenders gain a sub-minute, deterministic, reversible containment option for fast session-host compromises without placing any LLM in the write path.
- Good, because all five gaps stay inside the active core (`avd-ops`, `avd-assess`, `avd-landing-zone`, `avd-current-state`) at `$0` idle cost in `lab`.
- Good, because the agent-safety hygiene check runs centrally once via `reusable-hygiene.yml` across every active repo (`0046`).
- Bad, because L1 containment still does not revoke stolen Entra user tokens, pre-minted SP/MI bearer tokens (SP tokens remain valid up to ~60 min and CAE can be bypassed by omitting `cp1`), or AVD registration tokens automatically—operators must execute the emitted L3 Cloud Shell checklist and DART's App-Plane (90-min deactivation hold) and Cloud Identity four-phase playbook before re-admitting a compromised host.
- Bad, because optional Tier 3 Ghost Trap (`enableCanaryGhostTrap = false` default) incurs ongoing OS-disk storage cost (and Entra ID P1/P2 licensing in Mode A), so live deployment requires a written estimate and `go batch`.
- Bad, because `avd-current-state` waits on the next `avd-assess` release tag and pin bump before vendoring the additive `C11`/`C33`/`C34` schema extensions.

## More Information

Specification, thesis rubric, and related governance decisions.

- Full technical specification: [docs/aof-defensible-architecture-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/aof-defensible-architecture-spec.md).
- DART alignment map: [DART agentic containment and recovery](../concepts/dart-agentic-containment-recovery.md).
- LASR defensive minimalism lens: [Defensive minimalism and LASR](../concepts/defensive-minimalism-lasr.md).
- Prior-art references: [Defending Against Agentic Offensive Frameworks](https://www.thinkredactblue.com/blog/defending-against-agentic-offensive-frameworks) and Microsoft DART [Containment and Recovery Operation Guidance in the Fight Against Agentic Intrusions (`4582026`)](https://techcommunity.microsoft.com/blog/microsoft-defender-experts/containment-and-recovery-operation-guidance-in-the-fight-against-agentic-intrusi/4582026) (reference only, own words).
- Related decisions: [0013](0013-azure-us-government-and-gcc-high-support.md) (`usgov` parity), [0032](0032-decouple-adopter-operations-from-github-actions.md) (no Actions dependency), [0034](0034-consolidate-control-planes-and-park-layers.md) (active core boundary), [0040](0040-serverless-avd-alz-alert-paging.md) (`OverQuota` paging), [0043](0043-foundry-is-an-optional-host-for-avd-swarm-agents.md) (LLM agents stay L2/L3), [0046](0046-centralized-script-and-report-guardrails.md) (centralized hygiene CI).
