---
title: "DART agentic containment and recovery"
summary: "Aligns AVD repos with Microsoft DART guidance (4582026) across service principals, four-phase identity containment, Tier 0 cloud isolation, and companion checks."
topic: "concepts"
status: "verified"
canonical: https://avd-ops.dev/docs/concepts/dart-agentic-containment-recovery.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/concepts/dart-agentic-containment-recovery.md
---

# DART agentic containment and recovery

Align AVD containment, identity recovery, and clean-room isolation with Microsoft DART guidance (`4582026`) while keeping all LLMs strictly at L2/L3.

Microsoft's Detection and Response Team (DART) advisory [*Containment and Recovery Operation Guidance in the Fight Against Agentic Intrusions*](https://techcommunity.microsoft.com/blog/microsoft-defender-experts/containment-and-recovery-operation-guidance-in-the-fight-against-agentic-intrusi/4582026) (co-authored by Ron Arestia and Carly Sherrod; companion TTP summary at [aka.ms/AgenticTargetingGuide](https://aka.ms/AgenticTargetingGuide)) documents threat actors using open-source agentic offensive frameworks (ARTEX, AntiFox, Hexstrike, and CAIRN) to move from initial targeting to privileged cloud access in under three hours. This page summarizes those recommendations in our own words (reference only) and maps them onto the active `avd-ops` control planes, complementing [Decision 0047](../decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md), [Decision 0048](../decisions/0048-near-zero-jit-cyber-recovery-desktops.md), and [defensive minimalism and LASR](defensive-minimalism-lasr.md). All automated LLM, coding-agent, and `avd-toolkit` (`workbench/`) workflows remain strictly at **L2** (propose, human approves) or **L3** (person-only) per [Decision 0043](../decisions/0043-foundry-is-an-optional-host-for-avd-swarm-agents.md).

> [!NOTE]
> DART stresses that aggressive containment actions intentionally disrupt service and must be run by qualified operators who weigh business risk before acting.

## Application and service principal containment

Treat overprivileged service principals and active bearer tokens as DART's first containment priority, enforcing a 90-minute deactivation window before reactivation.

Service principals (SPs) carry both Microsoft Graph API permissions and Azure RBAC assignments (`Owner`, `Key Vault Administrator`), giving a compromised app tenant-wide blast radius.

- **Bearer token persistence reality:** Once Entra issues an SP access token, it remains valid for ~60 minutes (or its configured lifetime) even after deactivating the App Registration or rotating client secrets. Continuous Access Evaluation (CAE) shortens exposure primarily for first-party apps (with up to ~15 minutes of propagation lag), and callers can currently omit the `cp1` claim on REST API requests to bypass CAE.
- **Workload Identity Conditional Access (requires Workload ID Premium or trial):**
  1. Create a dynamic Named Location containing identified malicious IoC IP addresses (plus a corporate Named Location for hardening).
  2. Deploy a Workload Identity Conditional Access Policy (CAP) blocking all owned SPs across all resources from malicious Named Locations.
  3. Deploy a Workload Identity CAP blocking all owned SPs across all resources when service principal risk is `HIGH`.
- **Ordered SP containment and recovery:**
  1. **Disable Enterprise App sign-in:** Under Enterprise Applications → Properties, set *Enabled for users to sign-in?* to `No`.
  2. **Deactivate the App Registration:** Deactivate the registration and select *Remove all owners* when prompted.
  3. **Delete and rotate credentials:** Delete every existing client secret and generate new credentials—preferring certificates or federated credentials over client secrets. Never leave SPs holding `Key Vault Administrator` or `Key Vault Secrets User` at the Tenant Root scope.
  4. **Trim privileges:** Remove unused or overprivileged Application-type API permissions and review risk ratings using Microsoft Defender for Cloud Apps (MDCA) App Governance (disable unused apps after 30 days where no ad-hoc need exists).
  5. **Hold deactivated for 90 minutes:** Keep both the Enterprise App disabled and the App Registration deactivated for **90 minutes** so pre-minted bearer tokens expire. Reactivate only while monitoring sign-in logs for failed attacker attempts; if re-compromise occurs, assume the secrets repository itself is compromised.

## Four-phase cloud identity containment

Execute DART's Isolation, Control, Hardening, and Reconnect phases in order to evict persistence across Entra ID, Azure control planes, and hybrid Tier 0 infrastructure.

| Phase | Core DART actions mapped to AVD estates | Key caution / AVD tie-in |
|---|---|---|
| **1. Isolation** | Maintain **at least two cloud-only FIDO2 break-glass accounts** under documented change control. Configure corporate and IoC Named Locations. Enforce baseline **CAPs 1–9** and emergency APT **CAPs A–C** (isolate M365 apps, non-M365 apps, and all workload identities, exempting break-glass and critical admins). Run bulk `revokeSignInSessions`, perform affirmative-control admin password resets, and shut down Entra Connect and AD FS during hybrid compromise. | **CAP 6:** During an active attack, *block* high-risk users outright instead of requiring password change/auth strength. **CAP 7:** Block Device Code Flows (exclude legitimate room/appliance identities). **CAP 8:** Block Microsoft Graph utilities by authoritative App ID per DART `4582026` Figure 2 (disrupts legitimate tooling; no standard Learn template). **CAP 9:** Restrict security-info registration to named locations. CAPs A–C do *not* revoke already-issued SP bearer tokens. |
| **2. Control** | Audit Entra domain names, app/SP owners, and RBAC at **Billing Scopes** (higher than Tenant Root; allows creating new subscriptions), **Tenant Root Management Group** (`Owner`, `Contributor`, `User Access Administrator`, Key Vault roles), Management Groups, Subscriptions, and Resource Groups. Inspect **Azure Bastion**, **Azure Arc** (disable Remote Access and machine configuration agent, audit extensions, evict unknown/offline nodes), **Azure Automation**, **Azure Storage** (RBAC, access keys, modified containers/shares), **Azure App Services**, **Azure Data Factory**, **Intune** (AV, config, platform/compliance scripts), **MDE** (alerts, disable unsigned scripts), and IaaS. | Directly governs `avd-ops` active-core assets: audit [Decision 0047](../decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md) Gap A and Ghost Trap **Azure Automation** accounts (runbooks, schedules, webhooks, variables, RBAC), confirm jumpbox **Azure Bastion** instances are legitimate (not attacker C2), and cover **Azure Arc** nodes on hybrid/Azure Local AVD ([Decision 0023](../decisions/0023-azure-local-support.md)). Billing Scope admins require phishing-resistant MFA. |
| **3. Hardening** | Restrict application consent to administrators only. Enforce least-privilege RBAC and review Tenant Root `User Access Administrator` grants. Investigate risky apps (App Governance, OAuth alerting, or scripted review). **Enable SSPR for standard users and disable SSPR for administrators.** Restrict external/guest collaboration, disable Basic Auth on Azure apps, lock down workstations, restrict Azure Billing/EA portals, separate **Tier 0 in the cloud** (AD DS, PKI, AD FS, Entra Connect) into dedicated Tier 0 RGs, and configure **immutable Recovery Services Vault backups** for all Tier 0 assets. | Never commingle Tier 0 assets inside AVD session-host resource groups—matches [Decision 0047](../decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md)'s dedicated session-host RG prerequisite and [Decision 0048](../decisions/0048-near-zero-jit-cyber-recovery-desktops.md)'s clean-room isolation rules. |
| **4. Reconnect** | Remove emergency APT CAPs A–C and monitor. Transition User Risk CAP from Block back to Require Password Change. Update Named Locations. Migrate all privileged role holders to **cloud-only accounts** (Global Admins first). Rebuild hybrid identity connectors (**Entra Connect**, **AD FS**) from **net-new installations only**. | Reconnecting compromised hybrid servers re-introduces persistence into a recovered Entra tenant. Applies directly to [Decision 0048](../decisions/0048-near-zero-jit-cyber-recovery-desktops.md) Tier 1/Tier 2 recovery sequencing. |

## Lane boundaries across AVD repos and companion tools

Keep AVD-specific containment and posture controls in the active core while delegating broad tenant and M365 hygiene to companion tools like Maester.

| Layer / Owner | In-lane DART `4582026` responsibility |
|---|---|
| **`avd-ops`** | Governance ADRs ([0047](../decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md), [0048](../decisions/0048-near-zero-jit-cyber-recovery-desktops.md)), this concept map, [AOF defensible architecture spec](https://github.com/avd-ops/avd-ops/blob/main/docs/aof-defensible-architecture-spec.md), [cyber recovery JIT desktops spec](cyber-recovery-jit-desktops-spec.md), and [Maester companion spec](https://github.com/avd-ops/avd-ops/blob/main/docs/maester-pack-and-adapter-spec.md). |
| **`avd-toolkit` (`deploy/`)** | Deterministic non-LLM L1 single-host containment & Ghost Trap Snap-Shut runbooks (emitting L3 checklists covering App/SP 90-min containment and Control-phase audits), dedicated session-host / Tier 0 RG separation, and JIT clean-room stacks. |
| **`avd-toolkit` (`standards/`) & `avd-inspect`** | Pinned reference entry for DART `4582026`, AVD-scoped gap/dimension mapping, and future read-only `C11`/`C34` posture checks for Tenant Root KV SP roles, Automation/Bastion/Arc hygiene, and Tier 0 immutable backups. |
| **Companion M365 / Maester ([Decision 0037](../decisions/0037-maester-companion-and-custom-test-pack.md))** | Tenant-wide CAP 1–9 / Workload Identity baseline coverage (`EIDSCA`/`MT.*`/`CISA`/`CIS`), admin-only app consent, admin SSPR disabled, and **M365 hardening** (SharePoint/OneDrive blocking `Anyone` links and setting expiration; Teams external domain allow/deny list and disabling unmanaged Teams comms; Exchange skip-listing, Configuration Analyzer, outbound malware, forwarding, delegation, and priority-account reviews). |

## Sibling repository follow-ups

Track required code, contract, and pinned-reference updates cleanly in sibling active-core repositories without crossing lane boundaries here.

| Repository | Follow-up work (separate PR per repo) |
|---|---|
| **`avd-toolkit` (`standards/`)** | Add pinned reference entry for DART `4582026` (and `aka.ms/AgenticTargetingGuide`), update `standards/gaps/aof-defensible-architecture.md` with App/SP 90-min containment, Billing/Tenant Root/Automation/Bastion/Arc audits, and Tier 0 cloud isolation + immutable backups; evaluate additive `dimensions.yaml` and `C11`/`C34` checks. |
| **`avd-toolkit` (`deploy/`)** | Expand `l3Handoff` in `deploy/planes/security/scripts/Invoke-AvdHostContainment.ps1` (and Snap-Shut checklist in `Invoke-AvdGhostTrapSnapShut.ps1`) to include SP/App 90-min containment (Enterprise App sign-in off, App Registration deactivate + remove owners, secret rotation preferring certs/federated creds, Tenant Root KV SP RBAC check), Control-phase persistence audit (Automation, Bastion, Storage keys, Arc, Intune, MDE, Billing/Tenant Root), and DART CAP 6/7/8 escalation pointers. |
| **`avd-inspect`** | After `avd-toolkit` (`standards/`) contract bump, add optional read-only posture collection covering Tenant Root Key Vault SP assignments, `Azure Bastion` inventory, `Azure Automation` RBAC/local-auth checks, and Tier 0 Recovery Services Vault immutability flags (keeping zero-write read-only bounds). |
