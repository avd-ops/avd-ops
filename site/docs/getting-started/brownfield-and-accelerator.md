---
title: "Brownfield and AVD Accelerator"
summary: "How to inspect an existing or Azure/avdaccelerator estate read-only and adopt avd-landing-zone using existing subnets, monitoring, and profile storage"
topic: "getting-started"
status: "verified"
canonical: https://avd-ops.dev/docs/getting-started/brownfield-and-accelerator.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/getting-started/brownfield-and-accelerator.md
---

# Brownfield and AVD Accelerator

Inspect existing or `Azure/avdaccelerator` estates read-only with `avd-current-state`, then deploy `avd-landing-zone` into existing infrastructure with Entra-joined hosts.

Everything here is a personal research project, not for production, provided as is, and not affiliated with the author's employer or Microsoft. See [decision 0050](../decisions/0050-brownfield-hooks-and-entra-joined-hybrid-identity-boundary.md) for the full design rationale and Hybrid AD boundary.

## 1. Inspect an existing or Accelerator estate read-only

Run `avd-current-state` first to capture what is already deployed without changing anything:

- **Scope & discovery:** The collector (`avd_current_state_collector.ps1`) reads `Azure/avdaccelerator` resource types—Application Security Groups, Disk Encryption Sets, User-Assigned Managed Identities, and DDoS Protection Plans—and identifies Accelerator naming (`vdpool-<prefix>-<env>-<loc>-NNN` and 4-digit host suffixes) plus dual `FileStorage` accounts (FSLogix vs. App Attach) via the `FSLogixPath` resource group tag or share heuristics.
- **Validation:** `avd_deployment_validator.ps1` handles dual App Attach storage parameters and cloud-aware Private DNS zone wording.
- **Drift baselines:** `avd_current_state_drift.ps1 -ProposeBaseline` collects all linked resource groups (control plane, compute, network, storage, monitoring/DCR) and separates external brownfield targets into `referencedResources` with `ownership: "referenced-not-owned"` so shared resource groups do not create false unexplained-change drift.
- **Rebuild map reuse mode:** Call `Get-LzRebuildMap -ReuseExisting` when evaluating how an existing or Accelerator host pool maps onto `avd-landing-zone`'s four brownfield hooks.

## 2. Deploy `avd-landing-zone` with the four brownfield hooks

When reusing existing infrastructure, set the optional parameters in `bicep/main.bicep` (all default to empty strings so greenfield deployments are unchanged):

| Parameter | What it reuses | Modules skipped |
|---|---|---|
| `existingSessionHostSubnetId` | Existing subnet for session host NICs | `network` (paired with PE subnet), `rgNetwork`, `bastion`, `jumpbox` |
| `existingPrivateEndpointSubnetId` | Existing subnet for private endpoints | Same pair as above; both subnet IDs must be set together |
| `existingLogAnalyticsWorkspaceId` | Existing Log Analytics workspace | New workspace creation inside `monitoring` |
| `existingProfileShareUncPath` | External SMB UNC path for FSLogix profiles | `storage`, `rgStorage`, `backup` |

Run preflight (`Test-AvdLandingZoneReadiness.ps1 -PreDeployment`) before deploying. It checks for:

- Half-supplied subnet pairs (fails if only one of the two subnet IDs is set).
- Valid ARM resource ID syntax and subnet/workspace reachability.
- Subnet region match and available IP headroom (fails if fewer than `sessionHostCount` IPs remain; warns if headroom is tight for blue/green rotation).
- Cross-region Log Analytics workspace ingestion and `usgov` / `itar-cui` shared-workspace RBAC/retention boundaries.
- Valid SMB UNC path formatting (two leading backslashes, host name, and share name).

## 3. Understand what stays customer-owned

Reusing existing infrastructure opts out of the landing zone's default guardrails for those resources:

- **Subnets:** NSG rules (east-west isolation and egress allowlists), UDRs/firewall routing, custom DNS servers, and Private DNS zone virtual network links are managed by the owner of the existing VNet.
- **Log Analytics workspace:** Data retention, daily ingestion caps, private link scope, and workspace RBAC (important for `itar-cui`) stay with the workspace owner.
- **Profile share:** Encryption posture, private endpoints, shared-key settings, backups, SMB/NTFS permissions, and Kerberos authentication stay with the share owner.

## 4. Entra-joined hosts vs. Hybrid AD

`avd-landing-zone` keeps session hosts strictly **Entra ID-joined**—it does not add `JsonADDomainExtension` in v1.

- **Hybrid user identities** (synced users with DC line of sight) can still obtain Kerberos tickets from Entra-joined session hosts for on-premises SMB shares or compatible AD DS-authenticated shares when routing and DNS are configured.
- **Azure US Government caveat:** Do not assume Microsoft Entra Kerberos for Azure Files works for all user types in Azure US Government. If you run in `usgov` / `itar-cui` with `existingProfileShareUncPath`, test sign-in, sign-out, and reconnect on a fresh session host before production adoption.
- **When you need domain-joined hosts today:** If a written compliance or legacy-app requirement mandates machine-account Kerberos, ADCS machine certificates, or GPO-only management that Intune cannot cover, evaluate `Azure/avdaccelerator` directly while tracking the reversal criteria in [decision 0050](../decisions/0050-brownfield-hooks-and-entra-joined-hybrid-identity-boundary.md).

## Next steps

Follow these pages after inspecting and planning your deployment.

- Review [avd-current-state](../repos/avd-current-state.md) to run a read-only discovery pass.
- Follow the [lab walkthrough](lab-walkthrough.md) when testing in a disposable lab subscription.
- Read [decision 0050](../decisions/0050-brownfield-hooks-and-entra-joined-hybrid-identity-boundary.md) for the full architectural rationale.
- Read [decision 0051](../decisions/0051-federalavd-alignment-chaining-and-universal-documentation.md) for chaining with `Azure/FederalAVD` (AVD Accelerator v2) and universal `avd-current-state` documentation.
