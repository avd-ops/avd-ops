# Optional private GitHub Actions runner (Azure Container Apps Jobs)

Community research project. Use at your own risk. No warranty. Not affiliated with the author's employer or Microsoft.

> **Optional:** `avd-ops` defaults to **non-GitHub-Actions** operation ([decision 0032](../../docs/knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md)). Deploy this template only if you opt in to GitHub Actions and want private, scale-to-zero runners inside your Azure tenant instead of GitHub-hosted runners.

## What is included

- `main.bicep`: Deploys an **Azure Container Apps Job** (`triggerType: Event`, `minExecutions: 0`) on the **Consumption** plan (`$0/month` idle) using the KEDA `github-runner` scaler and a **User-Assigned Managed Identity** (used to read the Key Vault secret; omitted from workflow jobs by default).
- `replicaRetryLimit: 0`: Failed runs never auto-retry.
- `maxExecutions: 4` (default; range `0`--`10`): Supports concurrent matrix jobs without throttling; set to `0` to pause new executions.
- **One job per repository** (`githubRepos`), all in one environment and sharing one identity. A personal account can only register runners per repository, so each repository gets its own job.
- **Two authentication modes (`authMode`).** Defaults to `pat` (fine-grained PAT) for backward compatibility, and supports `githubApp` (GitHub App ID, Installation ID, and RSA PEM private key). Both modes share a single Container Apps secret name (`github-auth`) for clean in-place migration and rollback.
- **Its own startup script.** The official `ghcr.io/actions/actions-runner` image has no entrypoint that registers a runner, so the job runs a hardened startup script: in `pat` mode it uses the PAT directly; in `githubApp` mode it signs a short-lived RS256 JWT (`iat = now - 30`, `exp = now + 120`), exchanges that JWT for an installation token attenuated to `administration: write` (or `organization_self_hosted_runners: write`), and exchanges that token for a one-hour runner registration token. In both modes it removes auth secrets (and, unless `exposeManagedIdentityToJobs` is `true`, managed-identity environment variables) before running the runner, registers as `--ephemeral`, and runs one job.
- **Optional custom image.** Pass `runnerImage` (optionally pinned by digest, `image@sha256:...`) to use a custom pre-baked runner image containing your workflow CLIs and PowerShell modules instead of the minimal `ghcr.io/actions/actions-runner:latest` base image. `githubApp` mode requires `openssl` in the image.
- **Optional template parameters.** Tune `authMode` (`pat` or `githubApp`), `pollingIntervalSeconds` (`15`--`300`, default `30`), `logAnalyticsDailyQuotaGb` (default `'0.5'`), `exposeManagedIdentityToJobs` (default `false`), `runnerImage`, `maxExecutions`, `replicaTimeoutSeconds` (`300`--`7200`, default `1800`), `noDefaultLabels` (when `true`, passes `--no-default-labels` to `config.sh` and `noDefaultLabels: 'true'` to KEDA so only explicit custom `runnerLabels` match), and `tags` (object applied to all resources, for example `{ standing: 'true' }`).
- **Secret from Key Vault (preferred).** With `githubPatKeyVaultSecretUri` (or `githubAppKeyKeyVaultSecretUri` in `githubApp` mode) and `keyVaultName`, the managed identity gets *Key Vault Secrets User* scoped to that individual secret, and the jobs read a **versionless** secret URI (`https://<vault>.vault.azure.net/secrets/<name>`). The credential never passes through the deployment.

## Cost, rate-limit, and GitHub tier notes

- **Azure cost:** Container Apps Jobs cost `$0/month` when idle and bill only while a job replica is running (within/above the monthly Consumption free grant). Companion meters to track:
  - **Log Analytics:** `$2.76/GB` (`centralus` pay-as-you-go rate) above the billing-account 5 GB/month free grant. `logAnalyticsDailyQuotaGb` defaults to `'0.5'` (`~15 GB/month` if saturated, or up to `~$27.60/month` over the 5 GB grant); ingestion stops for the rest of the day once the daily cap is hit.
  - **Key Vault:** `$0.03` per 10,000 secret operations.
- **GitHub API rate limits:** Standard GitHub App installations and PATs share a `5,000 req/hr` baseline (`+50/hr` per repository above 20 for Apps, capped at `12,500/hr`; `15,000/hr` is GitHub Enterprise Cloud only). At the default `pollingIntervalSeconds = 30`, KEDA performs `120 polls/hr` (`~240 req/hr` at 2 API calls/poll without ETag caching) per idle repository against the shared `installationID` or PAT bucket. Increase `pollingIntervalSeconds` (up to `300`) when serving many repositories.
- **GitHub tier:** Private runners avoid GitHub-hosted Actions minute billing, but `environment:` required reviewers on private repos still require **GitHub Pro+** ([decision 0026](../../docs/knowledge/decisions/0026-github-free-limits-and-near-zero-azure-hosting.md)).
- **Best-fit comparison:** See [Private GitHub Actions runner options](../../docs/knowledge/getting-started/runner-options.md) for the cost and technical comparison against GitHub-hosted runners, ACI, Azure VMs, GCP free tier, and local hardware.

## Security hardening

- **Private repositories only:** Never register a runner on a public repository; a pull request from anyone could execute code on it.
- **Least-privilege permissions:**
  - `repo` scope: **Actions** `Read-only`, **Administration** `Read and write`, **Metadata** `Read-only` (add **Contents** `Read-only` only when a discovery script scans `.github/workflows/`).
  - `org` scope: **Organization > Self-hosted runners** `Read and write`, plus **Actions** `Read-only` and **Metadata** `Read-only` across org repositories for KEDA scaling.
  - Never grant **Contents: Read and write**, **Secrets: Read and write**, or **Workflows: Read and write** to the runner credential.
- **Isolate managed identity from jobs:** `exposeManagedIdentityToJobs` defaults to `false`, omitting `AZURE_CLIENT_ID` and unsetting `IDENTITY_ENDPOINT`, `IDENTITY_HEADER`, `MSI_ENDPOINT`, `MSI_SECRET`, and `AZURE_CLIENT_ID` before running the runner. Authenticate workflow Azure steps with GitHub OIDC (`azure/login`). Keep *Key Vault Secrets User* scoped to the runner secret only (zero subscription or tenant write roles).
- **Restrict Azure job actions:** Limit both `Microsoft.App/jobs/start/action` and `Microsoft.App/jobs/listSecrets/action` on the Container Apps job to the owner, because execution overrides or secret listing can expose job secrets.
- **Avoid inline private keys:** `githubAppPrivateKey` is provided only as a non-Key-Vault fallback; prefer Key Vault so PEM keys never appear on a CLI command line.
- **Pin runner images (optional):** Pass `runnerImage` as `image@sha256:...` for immutable supply-chain pinning.

## Deploy from Azure Cloud Shell

### Option A: Fine-grained PAT (default `authMode = 'pat'`)

Create a fine-grained GitHub PAT scoped strictly to the private repositories the runner serves with **Actions** (`Read-only`), **Administration** (`Read and write`), and **Metadata** (`Read-only`). Add **Contents** (`Read-only`) only if a discovery script scans `.github/workflows/`.

**Preferred: PAT in Key Vault.** Store the PAT once in a Key Vault in the runner's resource group (RBAC permission model), then deploy with the secret's **versionless** URI. The PAT is read from a hidden prompt and never appears on a command line.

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
$uri = "https://$kv.vault.azure.net/secrets/github-runner-pat"
az deployment group create `
  --resource-group $rg `
  --template-file templates/github-private-runner/main.bicep `
  --parameters githubOwner=$owner githubRepos="$($repos | ConvertTo-Json -AsArray -Compress)" `
               githubPatKeyVaultSecretUri=$uri keyVaultName=$kv
```

A new role assignment can take a few minutes to apply. If the first deployment fails to read the Key Vault secret, run the deployment command again.

**Simpler: PAT as a deployment parameter (not recommended for shared environments).** The PAT is stored as a Container Apps secret instead of in Key Vault and appears on the `az` CLI command line and in deployment parameter context; prefer Key Vault for both PAT and GitHub App credentials.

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

For sovereign clouds (Azure Government, China), replace `https://$kv.vault.azure.net` with the cloud-specific vault host returned by `az keyvault show --name $kv --resource-group $rg --query properties.vaultUri -o tsv`.

### Option B: GitHub App (`authMode = 'githubApp'`)

Create a private GitHub App installed only on the repositories the runner serves, with the least-privilege permissions listed under [Security hardening](#security-hardening). Generate an RSA private key (`.pem`), then upload it to Key Vault as a **raw multiline UTF-8 PEM** secret:

- Do **not** base64-encode the PEM file a second time.
- Do **not** escape newlines as literal `\n`.
- Do **not** add a UTF-8 BOM or a passphrase (`ENCRYPTED PRIVATE KEY`).

```powershell
$rg = 'rg-avd-ops-runner'
$kv = '<key-vault-name>'
$owner = '<github-owner>'
$repos = @('avd-private')
$appId = '<numeric-app-id>'
$installationId = '<numeric-installation-id>'
az keyvault secret set --vault-name $kv --name 'github-runner-app-key' --file ./app.pem --encoding utf-8 -o none
$uri = "https://$kv.vault.azure.net/secrets/github-runner-app-key"
az deployment group create `
  --resource-group $rg `
  --template-file templates/github-private-runner/main.bicep `
  --parameters authMode='githubApp' githubOwner=$owner githubRepos="$($repos | ConvertTo-Json -AsArray -Compress)" `
               githubAppId=$appId githubAppInstallationId=$installationId `
               githubAppKeyKeyVaultSecretUri=$uri keyVaultName=$kv
```

Delete any temporary `.pem` copy after uploading (especially in Azure Cloud Shell `~/clouddrive`). See the [GitHub App authentication docs](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-json-web-token-jwt-for-a-github-app) and [Azure Container Apps Jobs docs](https://learn.microsoft.com/en-us/azure/container-apps/jobs) for upstream details.

## Operations and recovery

- **Test with one canary repo first.** Deploy and run a single repository job before rolling out across additional repositories.
- **Retry-loop recovery:** If a misconfigured credential causes KEDA to trigger failing executions repeatedly, set `maxExecutions` to `0` to pause new replicas immediately. Note that `maxExecutions=0` does not stop KEDA API polling: cancel the queued GitHub Actions workflow run (or delete the job) while fixing the secret or permissions.
- **App uninstalls leave jobs behind:** Uninstalling a GitHub App from a repository does not automatically delete the corresponding Azure Container Apps job. Delete orphaned jobs with `az containerapp job delete -n <job-name> -g <resource-group> --yes` or re-run your registration script to detect them.
- **Legacy PAT cleanup:** When migrating from `pat` to `githubApp`, revoke the old PAT after confirming GitHub App jobs run cleanly.
- **Managed identity opt-in:** Only set `exposeManagedIdentityToJobs=true` if workflows explicitly require `az login --identity --username $env:AZURE_CLIENT_ID`; then assign least-privilege Azure RBAC (for example, `Reader`) to output `managedIdentityPrincipalId`.

## Wire optional workflows to the private runner

Set the repository variable `AVD_RUNNER` to `self-hosted` (or `avd-private`) in `avd-private`, or set `runs-on:` directly in your optional workflow:

```yaml
runs-on: ${{ vars.AVD_RUNNER || 'ubuntu-latest' }}
```
