---
title: "Defensive minimalism and LASR"
summary: "How Layered Attack Surface Reduction (LASR) complements AVD baseline checks across three threat starting points, four AVD gaps, and offline review bundles"
topic: "concepts"
status: "verified"
canonical: https://avd-ops.dev/docs/concepts/defensive-minimalism-lasr.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/concepts/defensive-minimalism-lasr.md
---

# Defensive minimalism and LASR

Layered Attack Surface Reduction (LASR) helps AVD teams find high-leverage removals, choke points, and isolation boundaries before hardening every remaining surface.

Nextron Labs' [LASR](https://github.com/Nextron-Labs/LASR) (MIT license, working draft December 2026) organizes attack surface reduction into a matrix of nine layers (*Knowledge*, *Data*, *Management & Control*, *Trust & Dependencies*, *Execution*, *Operating System*, *Identity & Session*, *Application*, and *Network & Service*) and six strategies (*Eliminate*, *Restrict*, *Isolate*, *Choke Points*, *Substitute*, and *Limit Time*). Rather than replacing baseline compliance checks in [avd-assess](../repos/avd-assess.md) or Maester ([Decision 0037](../decisions/0037-maester-companion-and-custom-test-pack.md)), LASR acts as a complementary starting-point review lens aimed at autonomous, agentic offensive probing. Because LASR is still a working draft, `avd-ops` treats it as pinned prior art rather than a fixed scoring schema.

## Three AVD threat starting points

Walk the nine LASR layers from three concrete attacker positions instead of treating every control as equally urgent.

| Starting point | Primary LASR layers tested | What `avd-ops` already bounds vs. checks next |
|---|---|---|
| Compromised end-user AVD session | *Execution*, *Operating System*, *Data*, *Knowledge*, *Network & Service* | Built-in Trusted Launch, Encryption at Host, Entra Kerberos, and Screen Capture checks exist; host execution controls, IMDS scope, FSLogix share ACLs, and egress choke points need deeper verification. |
| Anonymous internet user or stolen credentials | *Identity & Session*, *Application*, *Network & Service* | Private Link (`connection`/`feed`/`global`) eliminates inbound exposure and planned Maester Conditional Access What-If checks cover access; FIDO2 substitution and RemoteApp-over-desktop narrowing remain key levers. |
| Compromised CI/CD runner or operations agent | *Trust & Dependencies*, *Management & Control*, *Knowledge* | Protected by [Decision 0038](../decisions/0038-ci-security-gates-and-sbom-automation.md) (Trivy, CodeQL, SHA-pinned Actions, SPDX 2.3 SBOM), read-only [avd-current-state](../repos/avd-current-state.md), zero-write [avd-second-brain](../repos/avd-second-brain.md), and human-gated [avd-swarm](../repos/avd-swarm.md). |

## Four high-leverage AVD gaps

Applying LASR to AVD exposes four attack-surface gaps that standard Azure configuration checklists rarely score directly.

- **Execution control and workload substitution:** Enforce App Control for Business (WDAC) or AppLocker, strip unneeded script interpreters, and substitute RemoteApp or browser-only delivery for full desktops whenever a role needs only specific apps.
- **Session-host egress choke point:** Force session-host outbound internet traffic through a controlled firewall or egress gateway instead of unrestricted default outbound access, while keeping required AVD service-tag bypass routes intact in [avd-landing-zone](../repos/avd-landing-zone.md).
- **Session-host managed identity and IMDS minimization:** Ensure session-host VMs do not carry overly broad Azure RBAC managed identities reachable over the Instance Metadata Service (IMDS) from an interactive user session.
- **In-session Knowledge and Data compartmentalization:** Enforce per-user FSLogix share ACLs, keep backups off session-host-reachable shares, separate administrative identities from regular desktop sessions, and scope internal shares and documentation access to least privilege.

## Offline single-file review bundles

Bundle the security review map into one dependency-free HTML file that opens directly from disk with zero network requests.

Inspired by LASR's single-file bundle workflow and aligned with [Decision 0006](../decisions/0006-run-anywhere.md), running `node scripts/site/build-security.mjs --bundle` compiles `site/security.html` with inlined CSS tokens, `theme.js`, base64 SVG brand marks, and stripped `@font-face` rules into `dist/avd-ops-security-review.html`. Security reviewers can open the file directly from disk in restricted or air-gapped environments to inspect every pinned claim, standing, and gap without running a local server.

## Time-Based Security, deception, and deterministic L1 containment

Complement static attack-surface reduction with machine-speed defense built on zero-LLM Azure-native primitives ([Decision 0047](../decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md), [AOF defensible architecture spec](https://github.com/avd-ops/avd-ops/blob/main/docs/aof-defensible-architecture-spec.md)).

Applying Winn Schwartau's Time-Based Security model (`P > D + R`) against autonomous offensive frameworks pairs LASR's preventive choke points with four operational controls in the active core: intra-subnet east-west isolation and opt-in default-deny session-host egress, burst-aware `_LogOperation` `OverQuota` paging with LA-independent cold-lake exports, opt-in AVD-native deception (Honey Key Vault, `$0` empty Honey Host Pool, opt-in in-session SACL/XPath host lures for VM-ID attribution, and an optional isolated "Ghost Trap" containment fixture; all tagged `avd-security-canary=true` and excluded from `avd-current-state` data-plane sweeps), and opt-in deterministic non-LLM L1 single-host isolation with 15-minute auto-revert and an L3 token-revocation checklist. Active deception extends `P` without replacing deterministic Gaps A–C, raw trap/host text stays isolated from LLM triage, and LLM and coding agents stay strictly at L2/L3. See [DART agentic containment and recovery](dart-agentic-containment-recovery.md) for how Microsoft DART's `4582026` guidance extends these host-level controls with App/Service Principal containment (90-minute deactivation window), Tier 0 cloud isolation with immutable backups, and Billing/Tenant Root/Automation/Bastion/Arc control-plane audits. For the companion operator runbook, AVD threat coverage matrix, sovereign capability table, and preflight checklist, see [near-zero security posture and detection validation](../getting-started/near-zero-security-validation.md).
