---
title: "Control-plane modules"
summary: "How the modular control-plane repos (Entra, Intune, M365, Azure, networking, security, and Power Platform) compose behind avd-landing-zone"
topic: "getting-started"
status: "unverified"
canonical: https://avd-ops.dev/docs/getting-started/control-planes.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/getting-started/control-planes.md
---

# Control-plane modules

Deploy and validate individual AVD control planes in a throwaway lab, or let [avd-landing-zone](../repos/avd-landing-zone.md) orchestrate them together from Azure Cloud Shell ([working from Cloud Shell](cloud-shell.md)).

Use the [Lab walkthrough](lab-walkthrough.md) when you want one end-to-end deployment. Open the individual control-plane repos below when you want to inspect, customize, or run a single plane on its own.

## 1. Identity, endpoints, and M365 productivity

Run Entra ID, Intune, and Microsoft 365 Apps baselines before session hosts register.

- **`planes/entra` ([avd-landing-zone](../repos/avd-landing-zone.md)):** Creates security groups, user/admin RBAC assignments, and Conditional Access baselines before hosts register.
- **`planes/intune` ([avd-landing-zone](../repos/avd-landing-zone.md)):** Deploys VDI-tuned Windows 11 settings catalog, Defender AV/ASR/FSLogix exclusions, compliance policies, and platform assignment filters (`avd-multisession`, `avd-personal`).
- **`planes/m365` ([avd-landing-zone](../repos/avd-landing-zone.md)):** Applies Microsoft 365 Apps shared computer activation, OneDrive Known Folder Move, and Teams VDI media optimization policies.

## 2. Azure infrastructure, networking, and security

Deploy the AVD host pool, hub-and-spoke networking, and subscription security controls in Azure.

- **Azure Bicep ([avd-landing-zone](../repos/avd-landing-zone.md)) / Terraform ([avd-hcl](../repos/avd-hcl.md)):** Deploys the AVD control plane (host pool, application groups, workspace, scaling plan, FSLogix storage, and Azure or `azure-local` session hosts).
- **`planes/networking` ([avd-landing-zone](../repos/avd-landing-zone.md)):** Stands up hub-and-spoke VNets, Private DNS zones, Azure Firewall/NVA egress, and private endpoints when deploying into a hub topology.
- **`planes/security` ([avd-landing-zone](../repos/avd-landing-zone.md)):** Configures Microsoft Defender for Cloud, Key Vault posture, and security baselines across the AVD subscription.

## 3. Power Platform governance

Isolate Power Platform connectors and DLP policies for AVD user sessions.

- **`planes/power-platform` ([avd-landing-zone](../repos/avd-landing-zone.md)):** Applies Power Platform DLP policies and environment isolation when VDI users access Power Apps or Power Automate inside AVD sessions.

```powershell
if (-not (Test-Path ~/avd-landing-zone/.git)) { git clone https://github.com/avd-ops/avd-landing-zone.git ~/avd-landing-zone }
Set-Location ~/avd-landing-zone; git checkout -q master; git pull -q --ff-only
Get-ChildItem planes/
```
