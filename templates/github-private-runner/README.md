# Optional private GitHub Actions runner (Azure Container Apps Jobs)

Personal project, not for production, provided as is; not affiliated with the author's employer or Microsoft.

> **Optional:** `avd-ops` defaults to **non-GitHub-Actions** operation ([decision 0032](../../docs/knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md)). Deploy this template only if you opt in to GitHub Actions and want private, scale-to-zero runners inside your Azure tenant instead of GitHub-hosted runners.

## What is included

- `main.bicep`: Deploys an **Azure Container Apps Job** (`triggerType: Event`, `minExecutions: 0`) on the **Consumption** plan (`$0/month` idle) using the KEDA `github-runner` scaler and a **User-Assigned Managed Identity** (`AZURE_CLIENT_ID`).
- `replicaRetryLimit: 0`: Failed runs never auto-retry.

## Cost and GitHub tier notes

- **Azure cost:** `$0/month` when idle. Bills only while a job replica is running (within/above the monthly Azure Container Apps Consumption free grant).
- **GitHub tier:** Private runners avoid GitHub-hosted Actions minute billing, but `environment:` required reviewers on private repos still require **GitHub Pro+** ([decision 0026](../../docs/knowledge/decisions/0026-github-free-limits-and-near-zero-azure-hosting.md)).

## Deploy from Azure Cloud Shell

Create a fine-grained GitHub PAT with **Administration (Read and write)** on your private repo (`avd-private`) and pass it securely at deploy time (never commit it):

```powershell
$rg = 'rg-avd-ops-runner'
$owner = '<github-owner>'
$repo = 'avd-private'
$pat = Read-Host -Prompt 'GitHub PAT (Administration R/W)' -AsSecureString

az group create --name $rg --location centralus | Out-Null
az deployment group create `
  --resource-group $rg `
  --template-file templates/github-private-runner/main.bicep `
  --parameters githubOwner=$owner githubRepo=$repo githubPat=([Net.NetworkCredential]::new('', $pat).Password)
```

Assign least-privilege Azure RBAC (for example, `Reader` on your target subscription) to the output `managedIdentityPrincipalId` so workflows can sign in with `az login --identity --username $env:AZURE_CLIENT_ID`.

## Wire optional workflows to the private runner

Set the repository variable `AVD_RUNNER` to `self-hosted` (or `avd-private`) in `avd-private`, or set `runs-on:` directly in your optional workflow:

```yaml
runs-on: ${{ vars.AVD_RUNNER || 'ubuntu-latest' }}
```
