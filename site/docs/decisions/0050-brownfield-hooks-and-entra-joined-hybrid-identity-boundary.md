---
title: "0050. Brownfield hooks and the Entra-joined hybrid identity boundary"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0050-brownfield-hooks-and-entra-joined-hybrid-identity-boundary.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0050-brownfield-hooks-and-entra-joined-hybrid-identity-boundary.md
---

# 0050. Brownfield hooks and the Entra-joined hybrid identity boundary

Keep `avd-landing-zone` Entra ID-joined with four optional brownfield hooks, and gate any future AD DS join mode on a US Gov pilot.

## Context and Problem Statement

Should `avd-landing-zone` stay Entra ID-joined with narrow brownfield hooks, or add a Hybrid AD / AD DS session-host join switch now?

Many organizations evaluating `avd-landing-zone` already have hub-peered virtual networks, shared Log Analytics workspaces, existing SMB profile shares, or `Azure/avdaccelerator` estates—and still rely on Active Directory for user identities or legacy file shares. Adding an `ADDS` / `HybridAD` host-join switch (`JsonADDomainExtension`) looks small in parameters, but it introduces domain-join credential lifecycle requirements across scale-out and blue/green rotation, post-join reboot sequencing hazards, GPO/STIG collisions with unsigned Run Commands, and rebuild/drift fidelity gaps for protected join settings. Should `avd-landing-zone` stay Entra-joined with narrow brownfield hooks, or ship a full Hybrid AD session-host join mode now?

## Considered Options

Three options were weighed.

- **Option A (Entra-joined only, docs only):** Keep `avd-landing-zone` greenfield and Entra-joined; send all existing-infra and Hybrid AD adopters to `Azure/avdaccelerator`.
- **Option B (Add a Hybrid AD / AD DS host-join switch now):** Add `joinType = 'ADDS'` with `JsonADDomainExtension`, domain/OU parameters, and join credentials alongside brownfield hooks.
- **Option C (Entra-joined core + narrow brownfield hooks + `avdaccelerator` read-only support):** Keep session hosts Entra ID-joined, add four opt-in brownfield parameters in `avd-landing-zone` with preflight guards, add read-only `Azure/avdaccelerator` discovery and brownfield hook round-trip in `avd-current-state`, and document the hybrid identity boundary explicitly.

## Decision Outcome

Chosen option: "Option C (Entra-joined core + narrow brownfield hooks + `avdaccelerator` read-only support)".

Why: Option C delivers immediate brownfield and `Azure/avdaccelerator` value without taking on the domain-join credential, GPO/STIG, and reboot-ordering support obligations of Option B before a government-cloud pilot proves them.

- **Strictly Entra ID-joined session hosts:** `avd-landing-zone` does not deploy `JsonADDomainExtension` in v1.
- **Four narrow optional brownfield hooks:** `existingSessionHostSubnetId`, `existingPrivateEndpointSubnetId`, `existingLogAnalyticsWorkspaceId`, and `existingProfileShareUncPath` allow adopting existing spoke subnets, a shared Log Analytics workspace, or an external SMB profile share while skipping creation of those landing-zone modules. Preflight guards reject half-supplied subnet pairs, validate region match and blue/green IP headroom, and warn on customer-owned network, workspace, and storage boundaries.
- **Read-only `Azure/avdaccelerator` and brownfield round-trip:** `avd-current-state` recognizes `Azure/avdaccelerator` resource types, naming, and dual `FileStorage` accounts, maps the four brownfield hooks (plus opt-in `-ReuseExisting`), and marks reused external infrastructure as `referenced-not-owned` in drift baselines and reports.
- **Separate hybrid identity mechanisms clearly:**
  - **Hybrid identities on Entra-joined hosts** use synced user accounts and line of sight to domain controllers for Kerberos access to on-premises or AD DS-backed SMB resources; this does not require domain-joining the session hosts themselves.
  - **Hybrid-joined session hosts** require `JsonADDomainExtension`, an AD Service Connection Point (SCP), device sync, and sovereign-cloud registration endpoints—joining AD DS alone does not complete hybrid join during deployment.
  - **Windows Hello for Business Cloud Kerberos Trust** and **Microsoft Entra Kerberos for Azure Files** are distinct mechanisms with separate prerequisites; they must not be conflated.
- **Azure US Government caveat:** Do not assume Microsoft Entra Kerberos for Azure Files is supported for every user type or scenario in Azure US Government. Adopters in `usgov` / `itar-cui` environments using `existingProfileShareUncPath` must verify their chosen SMB authentication path (AD DS-authenticated Azure Files, Azure NetApp Files, or on-premises SMB) end to end—sign-in, sign-out, and reconnect—on a fresh session host before relying on it.

### Consequences

- Good, because brownfield and `Azure/avdaccelerator` adopters can assess read-only and deploy `avd-landing-zone` into existing subnets, shared monitoring, and external profile shares without duplicating infrastructure.
- Good, because `avd-landing-zone` keeps its credential-light, Intune-managed, zero-management-VM security baseline and avoids leaking join credentials into deployment history or rebuild maps.
- Good, because drift checks distinguish `referenced-not-owned` shared resource groups from landing-zone-owned resource groups, avoiding false unexplained-change noise.
- Bad, because adopters with mandatory machine-account Kerberos, ADCS machine certificates, or GPO-only baselines that Intune cannot satisfy cannot use `avd-landing-zone` session hosts directly today.
- Bad, because external subnets, shared workspaces, and external profile shares do not inherit the landing zone's default NSG, egress, DNS link, retention, encryption, private-endpoint, or backup guarantees; adopters remain responsible for those controls.

## Reversal Criteria

Consider adding a narrow, opt-in AD DS host-join mode (`joinType = 'ADDS'`) only when both criteria are met:

1. **Demonstrated demand:** Multiple real `usgov` or `itar-cui` adopters have written requirements for machine-account Kerberos/NTLM, ADCS machine certificates, or GPO/STIG controls that Entra-joined hosts managed by Intune cannot satisfy.
2. **Proven Azure US Government lifecycle pilot:** A spike in Azure US Government passes fresh deploy, redeploy, and blue/green host rotation with STIG GPOs applied, verifies SSO and profile share mount without a management VM or DSC, keeps join credentials out of logs and rebuild outputs, and reports protected join settings as `unknown`/`unverifiable` in drift detection rather than falsely matching.

## More Information

Related guides, decisions, and implementation references.

- [Brownfield and AVD Accelerator guide](../getting-started/brownfield-and-accelerator.md)
- Related decision: [0013. Support Azure US Government and Microsoft 365 GCC High across all five control planes](0013-azure-us-government-and-gcc-high-support.md)
- Related decision: [0036. Relax third-party vendor wording and greenfield-only scope for research](0036-relax-vendor-and-greenfield-stance-for-research.md)
- Implementation references: `avd-landing-zone#265` and `avd-current-state#155`
