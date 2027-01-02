# Runbook: Set up Azure Artifact Signing for `avd-inspect` (optional Authenticode)

> **Personal project, not for production, as is.** Not affiliated with the author's employer or Microsoft.
> Creating an Azure Artifact Signing account starts a
> **\$9.99/month** Basic SKU meter (not prorated) — run this only when ready to sign a public release.

Step-by-step setup for **Azure Artifact Signing** (formerly Trusted Signing) with keyless GitHub
Actions OIDC for `avd-ops/avd-inspect` (successor to archived `avd-current-state` under
[ADR 0084](../knowledge/decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)).
Implements [Decision 0008](../knowledge/decisions/0008-code-signing.md),
[Decision 0090](../knowledge/decisions/0090-unsigned-attested-release-posture-for-avd-current-state.md), and
[code-signing.md](../code-signing.md).

## Overview: What is scriptable vs. ClickOps

| Phase | Step | Method | Billing |
| --- | --- | --- | --- |
| 0 | Pre-flight check for `Individual` MCA billing scope and `soldTo` formatting | Local `pwsh` + `az` CLI | \$0 (read-only) |
| 1 | Resource group, Artifact Signing account (Basic SKU), Identity Verifier role | Local `pwsh` + `az` CLI | Starts \$9.99/mo Basic SKU meter |
| 2 | Individual Developer identity validation | **Azure Portal only (mandatory ClickOps)** | \$0 (1–20 business days review) |
| 3 | `PublicTrust` certificate profile, Entra OIDC app, Signer RBAC, GitHub repo vars | Local `pwsh` + `az` + `gh` | \$0 extra (5,000 sigs/mo included) |
| 4 | Immutable releases, `refs/tags/v*` tag ruleset, `release` environment | GitHub Settings (or `gh api`) | \$0 |
| 5 | Release verification (Windows Authenticode + Sigstore attestation) | Local `pwsh` / `gh` | \$0 |

> **\$0 unsigned-but-attested option:** Leaving `ARTIFACT_SIGNING_ENABLED` unset (or `false`) skips
> Authenticode signing and starts zero Azure meters while `reusable-release.yml` (called from `avd-inspect`
> and `avd-toolkit` release workflows) still publishes the full release archive, `SHA256SUMS.txt`, and
> GitHub Sigstore build provenance attestations ([ADR 0090](../knowledge/decisions/0090-unsigned-attested-release-posture-for-avd-current-state.md)).

---

## Prerequisites

- A **paid Azure subscription** (free, trial, and sponsored subscriptions are refused for Public Trust validation).
- **Owner** (or Contributor + User Access Administrator) on the target subscription.
- **Individual developer eligibility:** US or Canada resident; the Azure billing account legal name (and potentially city/state) appears as the certificate publisher name.
- Local terminal with **PowerShell 7+**, **Azure CLI (`az`)**, and **GitHub CLI (`gh`)** signed in (`az login` and `gh auth login`).
- Placeholders used below: `<subscription-id>`, `<billing-account-name>`, `<your-portal-login-upn>`, `<identity-validation-id>`, `rg-avdops-signing`, `avdops-sign`, `avdops-public-trust`.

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

## Phase 0 — Pre-flight billing & `soldTo` check (\$0, run BEFORE Phase 1)

Creating a Basic SKU account in Phase 1 starts the **\$9.99/month** non-prorated meter immediately.
Run this read-only check first to confirm the target subscription qualifies for **Individual**
identity validation.

The Azure Portal reads the `2024-04-01` Billing API (`billingAccountType == "Individual"`). Do
**not** rely on the older preview `az billing account list` command alone — it can misreport a
`Business` / `Professional` Microsoft Customer Agreement (MCA) scope (for example, one that also
holds Microsoft 365 Business subscriptions) as `Individual`. If you create an account under a
`Business` scope, Phase 2 fails immediately with:

> *"This subscription cannot be used for individual identity validation as the billing account type associated with it does not indicate ownership by an individual."*

```powershell
$SubscriptionId = "<subscription-id>"

az rest --method get `
  --uri "https://management.azure.com/subscriptions/$SubscriptionId/providers/Microsoft.Billing/billingProperty/default?api-version=2024-04-01" `
  --query "{billingAccountType:properties.billingAccountType, billingAccountSubType:properties.billingAccountSubType, agreementType:properties.billingAccountAgreementType, subscriptionBillingType:properties.subscriptionBillingType, billingAccountId:properties.billingAccountId}" `
  -o json
```

Confirm:

- `billingAccountType` is `"Individual"` (not `"Business"`).
- `agreementType` is `"MicrosoftCustomerAgreement"`.
- `subscriptionBillingType` is `"Paid"`.

Next, inspect the `soldTo` record on that billing account (replace `<billing-account-name>` with the
final segment after `/billingAccounts/` in `billingAccountId`):

```powershell
$BillingAccountName = "<billing-account-name>"

az rest --method get `
  --uri "https://management.azure.com/providers/Microsoft.Billing/billingAccounts/${BillingAccountName}?api-version=2024-04-01" `
  --query "{accountType:properties.accountType, accountSubType:properties.accountSubType, soldTo:properties.soldTo}" `
  -o json
```

Verify every `soldTo` field before Phase 2:

- **`firstName` / `lastName`** match your government-issued photo ID verbatim (no nicknames).
- **State / `region`** uses uppercase 2-letter format (for example, `WA`, not `wa`).
- **`postalCode`** has no hyphen (5-digit or 9-digit format, per Microsoft's Artifact Signing FAQ).

If you have multiple billing scopes with the same display name in the Azure Portal, double-check
the `<billing-account-name>` ID before editing. When the Portal auto-lowercases the state or keeps a
ZIP+4 hyphen, update it directly via Azure CLI (signed in as your billing-owner account):

```powershell
az billing account update `
  --name "<billing-account-name>" `
  --sold-to first-name="<exact-legal-first-name>" last-name="<exact-legal-last-name>" `
  address-line1="<street-address>" city="<city>" region="<STATE>" `
  country="US" postal-code="<5-or-9-digits-no-hyphen>"
```

*(If CLI validation requires an ISO-3 country code in your region, use `country="USA"`.)*

---

## Phase 1 — Create account and assign verifier role (local `pwsh`)

> **Spend gate:** Creating the Basic SKU account starts billing **\$9.99/month** immediately. Only
> run this after Phase 0 confirms `billingAccountType: "Individual"`.

Assign **Artifact Signing Identity Verifier** to the **Azure Portal login that also has access to
the `Individual` billing scope** (if your CLI login differs from your billing-owner login, set
`$PortalUserUpn` to the billing-owner login).

```powershell
$SubscriptionId = "<subscription-id>"
$Location       = "northcentralus"     # or eastus, centralus, westus2, etc.
$ResourceGroup  = "rg-avdops-signing"
$AccountName    = "avdops-sign"        # globally unique; must not start with "one"
$PortalUserUpn  = "<your-portal-login-upn>"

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

$PortalUserObjectId = az ad user show --id $PortalUserUpn --query id -o tsv
az role assignment create `
  --assignee-object-id $PortalUserObjectId `
  --assignee-principal-type User `
  --role "Artifact Signing Identity Verifier" `
  --scope $AccountId
```

---

## Phase 2 — Individual identity validation (Azure Portal only)

Microsoft requires identity proofing to be submitted through the Azure Portal:

1. Sign in to the [Azure Portal](https://portal.azure.com/) as `$PortalUserUpn` and navigate to
   **Artifact Signing Accounts** → `$AccountName`.
2. Confirm you have the **Artifact Signing Identity Verifier** role (assigned in Phase 1).
3. Open **Identity validations**.
4. Switch the **`Organization`** dropdown to **`Individual`** **first**, then select
   **`+ New identity`** → **`Public`**. *(Clicking **New identity** before switching the dropdown
   opens the Organization validation form, which asks for D-U-N-S, website, and business emails.)*
5. Complete the **New individual validation** form:

| Form field | What to select / verify | Appears on public certificate? |
| --- | --- | --- |
| **Billing account** | Select the `Individual` billing account verified in Phase 0. | No |
| **First Name** / **Last Name** | Auto-populated (read-only) from the billing account. Must match your government-issued photo ID verbatim. | **Yes** (`CN`) |
| **Primary Email** | Email address that receives the verification link. You must sign in with this **exact same email** when opening the link (otherwise you get `"You don't have permission to access this page"`). | **No** |
| **Street address** | Auto-populated (read-only) from `soldTo`. Must match your government ID (or a recent utility bill / bank statement). | **No** (excluded by default) |
| **City**, **State/province**, **Country/region** | Auto-populated (read-only) from `soldTo`. Must match your ID/proof of address. | **Yes** (`L`, `S`, `C`) |
| **Postal code** | Auto-populated (read-only) from `soldTo`. | **No** (excluded unless `--include-postal-code` is passed) |

6. Verify the **Certificate subject preview** box on the right, then select **Create**.
7. Complete the AU10TIX + Microsoft Authenticator Verified ID flow:
   - Status starts as **In Progress**, then changes to **Action Required**.
   - Select your name in the **Identity validations** table; in the right-hand blade, click the
     link under **"Please complete your verification here"**.
   - Sign in with the exact **Primary Email** entered on the form, then select **Get verified here
     through our trusted ID-verifiers** (redirects to **AU10TIX**).
   - Enter that same email → enter the emailed PIN → enter your phone number → **Start** → scan
     the QR code on your phone (keep the desktop browser tab open and disable any phone VPN).
   - Capture your government-issued photo ID on a flat surface (no flash, no glare, all four
     corners visible) and complete the Face Check selfie.
   - Tap **Open Authenticator** (requires the latest **Microsoft Authenticator** app) → scan the
     QR code on your desktop browser → **Add** the Verified ID card.
   - Scan the final **Present your Verified ID** QR code → choose **Verifiable Credential** →
     **Share**.
   - The desktop browser shows **Verification Successful**; within a few minutes (Microsoft quotes
     up to **1–20 business days** if manual review is triggered), the Azure Portal status changes
     to **Completed**.
8. Select your name in **Identity validations** and copy the **Identity validation Id** GUID
   (`<identity-validation-id>`) for Phase 3.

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
$Repo                 = "avd-ops/avd-inspect"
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
$AppId = az ad app create --display-name "gha-avd-inspect-signing" --query appId -o tsv
az ad sp create --id $AppId | Out-Null
$SpObjectId = az ad sp show --id $AppId --query id -o tsv
$TenantId   = az account show --query tenantId -o tsv

# 3. Restrict federated credential strictly to the protected release environment
$FedCred = @{
  name        = "avd-inspect-release"
  issuer      = "https://token.actions.githubusercontent.com"
  subject     = "repo:${Repo}:environment:${EnvironmentName}"
  description = "Keyless OIDC signing for avd-inspect release environment"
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

# 5. Populate the 6 GitHub repository variables if enabling optional signing in the release workflow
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

1. Enable **Immutable releases** in GitHub (`Settings` → `General` → `Releases` → **Immutable releases**), either on `avd-ops/avd-inspect` (and `avd-ops/avd-toolkit`) or org-wide. Releases published *before* enabling remain mutable.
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
gh release verify vX.Y.Z -R avd-ops/avd-inspect
gh attestation verify ./avd-inspect-<version>.zip -R avd-ops/avd-inspect
```

### Important operational caveats

- **Never commit signed scripts into git.** Signing modifies file bytes and breaks pinned hashes and `core.autocrlf` checkouts. Sign release assets only.
- **Timestamping is mandatory.** Artifact Signing leaf certificates rotate daily and expire after 72 hours; any optional signing workflow must timestamp every signature with `http://timestamp.acs.microsoft.com` (SHA-256).
- **`RemoteSigned` vs. `AllSigned` / App Control:** Public Trust + timestamp works immediately under `RemoteSigned` and SmartScreen reputation. App Control for Business (WDAC) can pin the certificate profile's durable EKU. Strict `AllSigned` and Intune script signature checks key on the daily leaf certificate, so enterprises using them should re-sign with their own internal CA after verifying our release attestation.
- **Cost stop / cleanup:** The Basic SKU bills **\$9.99/month** for the full billing month from creation. **Identity validation is scoped to the subscription**, so deleting the Artifact Signing account between releases stops the monthly meter while keeping previously timestamped signatures valid and preserving the subscription-level identity validation for future release months.
