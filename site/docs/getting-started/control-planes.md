---
title: "Control-plane modules"
summary: "How the modular control-plane overlays (Entra, Intune, M365, networking, security, and Power Platform) compose inside avd-toolkit/deploy/"
topic: "getting-started"
status: "unverified"
canonical: https://avd-ops.dev/docs/getting-started/control-planes.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/getting-started/control-planes.md
---

# Control-plane modules

Deploy and validate individual non-Azure AVD control-plane overlays inside [avd-toolkit (`deploy/planes/`)](../repos/avd-toolkit.md) from Azure Cloud Shell ([working from Cloud Shell](cloud-shell.md)).

Use the [Lab walkthrough](lab-walkthrough.md) when you want one end-to-end deployment. Open the individual `deploy/planes/` overlays below when you want to inspect, customize, or run a single control plane alongside `Azure/missionlz` and `Azure/FederalAVD`.

## 1. Identity, endpoints, and M365 productivity

Run Entra ID, Intune, and Microsoft 365 Apps baselines before session hosts register.

- **`deploy/planes/entra` ([avd-toolkit](../repos/avd-toolkit.md)):** Creates security groups, user/admin RBAC assignments, and Conditional Access baselines before hosts register.
- **`deploy/planes/intune` ([avd-toolkit](../repos/avd-toolkit.md)):** Deploys VDI-tuned Windows 11 settings catalog, Defender AV/ASR/FSLogix exclusions, compliance policies, and platform assignment filters (`avd-multisession`, `avd-personal`).
- **`deploy/planes/m365` ([avd-toolkit](../repos/avd-toolkit.md)):** Applies Microsoft 365 Apps shared computer activation, OneDrive Known Folder Move, and Teams VDI media optimization policies.

## 2. Azure infrastructure, networking, and security

Compose upstream Azure IaC with minimal networking and subscription security overlays.

- **Upstream Azure IaC (`Azure/missionlz` + `Azure/FederalAVD`) / Terraform ([avd-hcl](../repos/avd-hcl.md), retired):** Orchestrated via [avd-toolkit (`deploy/`)](../repos/avd-toolkit.md) without competing Azure AVD templates.
- **`deploy/planes/networking` ([avd-toolkit](../repos/avd-toolkit.md)):** Stands up minimal `anc-mini` hub-and-spoke VNets, Private DNS zones, and private endpoints when needed (`networkOwner: anc-mini`).
- **`deploy/planes/security` ([avd-toolkit](../repos/avd-toolkit.md)):** Configures Microsoft Defender for Cloud, Key Vault posture, and deterministic L1 containment baselines ([decision 0047](../decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md)).

## 3. Power Platform governance

Isolate Power Platform connectors and DLP policies for AVD user sessions.

- **`deploy/planes/power-platform` ([avd-toolkit](../repos/avd-toolkit.md)):** Applies Power Platform DLP policies and environment isolation when VDI users access Power Apps or Power Automate inside AVD sessions.

```powershell
if (-not (Test-Path ~/avd-toolkit/.git)) { git clone https://github.com/avd-ops/avd-toolkit.git ~/avd-toolkit }
Set-Location ~/avd-toolkit; git checkout -q main; git pull -q --ff-only
Set-Location ./deploy
Get-ChildItem planes/
```
