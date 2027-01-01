# Optional private GitHub Actions runner (Azure Container Apps Jobs)

Community research project. Use at your own risk. No warranty. Not affiliated with the author's employer or Microsoft.

> **Optional:** `avd-ops` defaults to **non-GitHub-Actions** operation ([decision 0032](../../docs/knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md)). Deploy this template only if you opt in to GitHub Actions and want private, scale-to-zero runners inside your Azure tenant instead of GitHub-hosted runners.

## What is included

- `main.bicep`: Deploys an **Azure Container Apps Job** (`triggerType: Event`, `minExecutions: 0`) on the **Consumption** plan (`$0/month` idle) using the KEDA `github-runner` scaler and a **User-Assigned Managed Identity** (`AZURE_CLIENT_ID`).
- `replicaRetryLimit: 0`: Failed runs never auto-retry.
- `maxExecutions: 4` (default; range `1`--`10`): Supports concurrent matrix jobs without throttling.
- **One job per repository** (`githubRepos`), all in one environment and sharing one identity. A personal account can only register runners per repository, so each repository gets its own job.
- **Its own startup script.** The official `ghcr.io/actions/actions-runner` image has no entrypoint that registers a runner, so the job runs a short script: it gets a one-hour registration token with the PAT, removes the PAT from the environment so workflow steps can't read it, registers as `--ephemeral` and runs one job.
- **Optional custom image.** Pass `runnerImage` to use any custom pre-baked runner image containing your workflow CLIs and PowerShell modules instead of the minimal `ghcr.io/actions/actions-runner:latest` base image, avoiding runtime package installs.
- **Optional template parameters.** Tune `runnerImage`, `maxExecutions`, `replicaTimeoutSeconds` (`300`--`7200`, default `1800`), `noDefaultLabels` (when `true`, passes `--no-default-labels` to `config.sh` and `noDefaultLabels: 'true'` to KEDA so only explicit custom `runnerLabels` match), and `tags` (object applied to all resources, for example `{ standing: 'true' }`).
- **PAT from Key Vault (preferred).** With `githubPatKeyVaultSecretUri` and `keyVaultName`, the managed identity gets *Key Vault Secrets User* on the vault and the jobs read the PAT from there. The token never passes through the deployment.

## Cost and GitHub tier notes

- **Azure cost:** `$0/month` when idle. Bills only while a job replica is running (within/above the monthly Azure Container Apps Consumption free grant).
- **GitHub tier:** Private runners avoid GitHub-hosted Actions minute billing, but `environment:` required reviewers on private repos still require **GitHub Pro+** ([decision 0026](../../docs/knowledge/decisions/0026-github-free-limits-and-near-zero-azure-hosting.md)).

## Deploy from Azure Cloud Shell

Create a fine-grained GitHub PAT scoped strictly to the private repositories the runner serves with:

- **Actions:** `Read-only` (required by the KEDA `github-runner` scaler to poll queued jobs)
- **Administration:** `Read and write` (required to request ephemeral runner registration tokens)
- **Metadata:** `Read-only` (required by GitHub for repository-scoped tokens)
- **Contents:** `Read-only` (only needed if a repo-discovery script scans `.github/workflows/`)

Keep runners off public repositories: a pull request from anyone could run code on them. When workflows authenticate to Azure with GitHub OIDC (`azure/login`), keep the runner's user-assigned managed identity limited to *Key Vault Secrets User* on the runner Key Vault (zero subscription or tenant write roles). Restrict `Microsoft.App/jobs/start/action` on the Container Apps job to the owner, because job-start execution overrides can inspect job secrets.

**Preferred: PAT in Key Vault.** Store the PAT once in a Key Vault in the runner's resource group (RBAC permission model), then deploy with the secret's URI. The PAT is read from a hidden prompt and never appears in a command line.

```powershell
$rg = 'rg-avd-ops-runner'
$kv = '<key-vault-name>'
$owner = '<github-owner>'
$repos = @('avd-private')
az group create --name $rg --location centralus | Out-Null
az keyvault create --name $kv --resource-group $rg --enable-rbac-authorization true | Out-Null
$me = az ad signed-in-user show --query id -o tsv
az role assignment create --assignee $me --role 'Key Vault Secrets Officer' --scope (az keyvault show --name $kv --query id -o tsv) | Out-Null
$pat = Read-Host -Prompt 'GitHub PAT (Actions R, Administration R/W, Metadata R)' -AsSecureString
Set-AzKeyVaultSecret -VaultName $kv -Name 'github-runner-pat' -SecretValue $pat | Out-Null
$uri = az keyvault secret show --vault-name $kv --name 'github-runner-pat' --query id -o tsv
az deployment group create `
  --resource-group $rg `
  --template-file templates/github-private-runner/main.bicep `
  --parameters githubOwner=$owner githubRepos="$($repos | ConvertTo-Json -AsArray -Compress)" `
               githubPatKeyVaultSecretUri=$uri keyVaultName=$kv
```

A new role assignment can take a few minutes to apply. If the first deployment fails to read the Key Vault secret, run the deployment command again.

**Simpler: PAT as a deployment parameter.** The PAT is stored as a Container Apps secret instead of in Key Vault.

```powershell
$rg = 'rg-avd-ops-runner'
$owner = '<github-owner>'
$pat = Read-Host -Prompt 'GitHub PAT (Actions R, Administration R/W, Metadata R)' -AsSecureString
az group create --name $rg --location centralus | Out-Null
az deployment group create `
  --resource-group $rg `
  --template-file templates/github-private-runner/main.bicep `
  --parameters githubOwner=$owner githubRepo='avd-private' githubPat=([Net.NetworkCredential]::new('', $pat).Password)
```

Assign least-privilege Azure RBAC (for example, `Reader` on your target subscription) to the output `managedIdentityPrincipalId` so workflows can sign in with `az login --identity --username $env:AZURE_CLIENT_ID`.

## Wire optional workflows to the private runner

Set the repository variable `AVD_RUNNER` to `self-hosted` (or `avd-private`) in `avd-private`, or set `runs-on:` directly in your optional workflow:

```yaml
runs-on: ${{ vars.AVD_RUNNER || 'ubuntu-latest' }}
```
