# Runbook: Set up Azure Artifact Signing for `avd-current-state`

> **Personal project, not for production, as is.** Not affiliated with the author's employer,
> Liquidware, ServiceNow, or Microsoft. Creating an Azure Artifact Signing account starts a
> **\$9.99/month** Basic SKU meter (not prorated) — run this only when ready to sign a public release.

Step-by-step setup for **Azure Artifact Signing** (formerly Trusted Signing) with keyless GitHub
Actions OIDC for `avd-ops/avd-current-state`. Implements
[Decision 0008](../knowledge/decisions/0008-code-signing.md) and
[code-signing.md](../code-signing.md).

## Overview: What is scriptable vs. ClickOps

| Phase | Step | Method | Billing |
| --- | --- | --- | --- |
| 1 | Resource group, Artifact Signing account (Basic SKU), Identity Verifier role | Local `pwsh` + `az` CLI | Starts \$9.99/mo Basic SKU meter |
| 2 | Individual Developer identity validation | **Azure Portal only (mandatory ClickOps)** | \$0 (1–20 business days review) |
| 3 | `PublicTrust` certificate profile, Entra OIDC app, Signer RBAC, GitHub repo vars | Local `pwsh` + `az` + `gh` | \$0 extra (5,000 sigs/mo included) |
| 4 | Immutable releases, `refs/tags/v*` tag ruleset, `release` environment | GitHub Settings (or `gh api`) | \$0 |
| 5 | Release verification (Windows Authenticode + Sigstore attestation) | Local `pwsh` / `gh` | \$0 |

---

## Prerequisites

- A **paid Azure subscription** (free, trial, and sponsored subscriptions are refused for Public Trust validation).
- **Owner** (or Contributor + User Access Administrator) on the target subscription.
- **Individual developer eligibility:** US or Canada resident; the Azure billing account legal name (and potentially city/state) appears as the certificate publisher name.
- Local terminal with **PowerShell 7+**, **Azure CLI (`az`)**, and **GitHub CLI (`gh`)** signed in (`az login` and `gh auth login`).
- Placeholders used below: `<subscription-id>`, `<identity-validation-id>`, `rg-avdops-signing`, `avdops-sign`, `avdops-public-trust`.

### US region-to-endpoint mapping

Use the matching regional endpoint for `ARTIFACT_SIGNING_ENDPOINT`:

| Azure Region | Location Slug | Signing Endpoint |
| --- | --- | --- |
| Central US | `centralus` | `https://cus.codesigning.azure.net` |
| East US | `eastus` | `https://eus.codesigning.azure.net` |
| North Central US | `northcentralus` | `https://ncus.codesigning.azure.net` |
| South Central US | `southcentralus` | `https://scus.codesigning.azure.net` |
| West Central US | `westcentralus` | `https://wcus.codesigning.azure.net` |
| West US | `westus` | `https://wus.codesigning.azure.net` |
| West US 2 | `westus2` | `https://wus2.codesigning.azure.net` |
| West US 3 | `westus3` | `https://wus3.codesigning.azure.net` |

*(Source: [Microsoft Learn — Quickstart: Set up Artifact Signing](https://learn.microsoft.com/azure/artifact-signing/quickstart))*

---

## Phase 1 — Create account and assign verifier role (local `pwsh`)

> **Spend gate:** Creating the Basic SKU account starts billing **\$9.99/month** immediately.

```powershell
$SubscriptionId = "<subscription-id>"
$Location       = "northcentralus"     # or eastus, centralus, westus2, etc.
$ResourceGroup  = "rg-avdops-signing"
$AccountName    = "avdops-sign"        # globally unique; must not start with "one"

az account set --subscription $SubscriptionId
az extension add --name artifact-signing --upgrade
az provider register --namespace "Microsoft.CodeSigning" --wait

az group create --name $ResourceGroup --location $Location
az artifact-signing create `
  --name $AccountName `
  --location $Location `
  --resource-group $ResourceGroup `
  --sku Basic

$AccountId = az artifact-signing show `
  --name $AccountName `
  --resource-group $ResourceGroup `
  --query id -o tsv

$CallerObjectId = az ad signed-in-user show --query id -o tsv
az role assignment create `
  --assignee-object-id $CallerObjectId `
  --assignee-principal-type User `
  --role "Artifact Signing Identity Verifier" `
  --scope $AccountId
```

---

## Phase 2 — Individual identity validation (Azure Portal only)

Microsoft requires identity proofing to be submitted through the Azure Portal:

1. Open the [Azure Portal](https://portal.azure.com/) and navigate to **Artifact Signing Accounts** → `$AccountName`.
2. Confirm you have the **Artifact Signing Identity Verifier** role (assigned in Phase 1).
3. Open **Identity validations** → **New identity** → **Individual**.
4. Complete the identity-proofing form (legal name and address must match your Azure billing account).
5. Wait until validation status changes to **Completed** (Microsoft quotes **1 to 20 business days**).
6. Copy the **Identity Validation ID** (`<identity-validation-id>`) for Phase 3.

---

## Phase 3 — Certificate profile, Entra OIDC, and GitHub repo variables (local `pwsh`)

Run this **after** Phase 2 reaches **Completed**:

```powershell
$SubscriptionId       = "<subscription-id>"
$ResourceGroup        = "rg-avdops-signing"
$AccountName          = "avdops-sign"
$ProfileName          = "avdops-public-trust"
$SigningEndpoint      = "https://ncus.codesigning.azure.net"   # match Phase 1 region
$IdentityValidationId = "<identity-validation-id>"
$Repo                 = "avd-ops/avd-current-state"
$EnvironmentName      = "release"

az account set --subscription $SubscriptionId

# 1. Create the Public Trust certificate profile (omit --include-street to keep street out of subject)
az artifact-signing certificate-profile create `
  --resource-group $ResourceGroup `
  --account-name $AccountName `
  --name $ProfileName `
  --profile-type PublicTrust `
  --identity-validation-id $IdentityValidationId

$ProfileId = az artifact-signing certificate-profile show `
  --resource-group $ResourceGroup `
  --account-name $AccountName `
  --name $ProfileName `
  --query id -o tsv

# 2. Create an Entra app + service principal with zero secrets (OIDC only)
$AppId = az ad app create --display-name "gha-avd-current-state-signing" --query appId -o tsv
az ad sp create --id $AppId | Out-Null
$SpObjectId = az ad sp show --id $AppId --query id -o tsv
$TenantId   = az account show --query tenantId -o tsv

# 3. Restrict federated credential strictly to the protected release environment
$FedCred = @{
  name        = "avd-current-state-release"
  issuer      = "https://token.actions.githubusercontent.com"
  subject     = "repo:${Repo}:environment:${EnvironmentName}"
  description = "Keyless OIDC signing for avd-current-state release environment"
  audiences   = @("api://AzureADTokenExchange")
} | ConvertTo-Json -Compress
$FedCredFile = [System.IO.Path]::GetTempFileName()
try {
  [System.IO.File]::WriteAllText($FedCredFile, $FedCred, (New-Object System.Text.UTF8Encoding($false)))
  az ad app federated-credential create --id $AppId --parameters "@$FedCredFile"
} finally {
  Remove-Item -LiteralPath $FedCredFile -Force -ErrorAction SilentlyContinue
}

# 4. Grant least-privilege Signer role scoped ONLY to the single certificate profile
az role assignment create `
  --assignee-object-id $SpObjectId `
  --assignee-principal-type ServicePrincipal `
  --role "Artifact Signing Certificate Profile Signer" `
  --scope $ProfileId

# 5. Populate the 6 GitHub repository variables read by release-local.yml
gh variable set AZURE_TENANT_ID           --repo $Repo --body $TenantId
gh variable set AZURE_CLIENT_ID           --repo $Repo --body $AppId
gh variable set ARTIFACT_SIGNING_ENDPOINT --repo $Repo --body $SigningEndpoint
gh variable set ARTIFACT_SIGNING_ACCOUNT  --repo $Repo --body $AccountName
gh variable set ARTIFACT_SIGNING_PROFILE  --repo $Repo --body $ProfileName
gh variable set ARTIFACT_SIGNING_ENABLED  --repo $Repo --body "true"
```

> **Optional dry run before Public Trust:** To test the GitHub Actions workflow before identity
> validation completes, create a separate `PublicTrustTest` profile (no identity validation needed;
> not publicly trusted) and point `ARTIFACT_SIGNING_PROFILE` at it temporarily.

---

## Phase 4 — GitHub release protections (\$0, do before first `v*` tag)

1. Enable **Immutable releases** in GitHub (`Settings` → `General` → `Releases` → **Immutable releases**), either on `avd-ops/avd-current-state` or org-wide. Releases published *before* enabling remain mutable.
2. Add a **tag ruleset** protecting `refs/tags/v*` from **update** and **delete** (`Settings` → `Rules` → `Rulesets`).
3. Configure the **`release` environment** (`Settings` → `Environments` → `release`):
   - Limit deployment tags to `v*`.
   - Enable required reviewers (self-check gate when solo-maintaining).

---

## Phase 5 — Verify a signed release

On Windows (Authenticode + RFC-3161 timestamp):

```powershell
Get-AuthenticodeSignature .\avd_current_state_local.ps1 |
  Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate
```

On any OS (Sigstore build provenance via GitHub CLI):

```bash
gh release verify v0.1.0 -R avd-ops/avd-current-state
gh attestation verify ./avd_current_state_local.ps1 -R avd-ops/avd-current-state
```

### Important operational caveats

- **Never commit signed scripts into git.** Signing modifies file bytes and breaks pinned hashes and `core.autocrlf` checkouts. Sign release assets only.
- **Timestamping is mandatory.** Artifact Signing leaf certificates rotate daily and expire after 72 hours; `release-local.yml` timestamps every signature with `http://timestamp.acs.microsoft.com` (SHA-256).
- **`RemoteSigned` vs. `AllSigned` / App Control:** Public Trust + timestamp works immediately under `RemoteSigned` and SmartScreen reputation. App Control for Business (WDAC) can pin the certificate profile's durable EKU. Strict `AllSigned` and Intune script signature checks key on the daily leaf certificate, so enterprises using them should re-sign with their own internal CA after verifying our release attestation.
- **Cost stop / cleanup:** The Basic SKU bills **\$9.99/month** for the full billing month from creation. Delete the Artifact Signing account if you stop cutting signed releases — already-published timestamped signatures remain valid.
