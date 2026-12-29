# Near-$0 Azure static-page hosting starter

Personal project, not for production, provided as is; not affiliated with the author's employer or Microsoft.

Use this starter when you want full Azure + GitHub-only hosting parity (zero third-party runtime services or accounts, [decision 0080](../../docs/knowledge/decisions/0080-adopter-azure-github-only-boundary.md)) or when you run from a **single private GitHub repo (`avd-private`)** on **GitHub Free** ([decision 0026](../../docs/knowledge/decisions/0026-github-free-limits-and-near-zero-azure-hosting.md)). Public docs stay on GitHub Pages by default.

## What is included

- `main.bicep`: Deploys **Azure Static Web Apps (Free tier, $0/month)** in one of the 5 supported Commercial regions (`centralus`, `eastus2`, `westeurope`, `westus2`, `eastasia`).
- `staticwebapp.config.json`: Sets `node:22` API runtime, `trailingSlash: "always"`, strict global security headers (`X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Strict-Transport-Security`, `Permissions-Policy` preserving `display-capture` for Linecheck), ordered route CSPs (`/linecheck/steps` before `/linecheck/*`, `/deploy`, `/customizer`), immutable cache headers for `/linecheck/blobs/*`, and explicit MIME types (`.json`, `.md`, `.woff2`, `.svg`, `.zip`), with zero header-setting rules on `/api/*`.
- `api/`: Optional zero-dependency Node 22 Azure Functions (`/api/echo` and `/api/sink`) for Linecheck Resource Timing and upload checks. Off by default unless `vars.SWA_ENABLE_LINECHECK_API == 'true'`. Uses the Azure Functions 4.x runtime with the file-based Node.js v3 (`function.json`) programming model, which [Microsoft Learn](https://learn.microsoft.com/en-us/azure/azure-functions/functions-reference-node#programming-model) supports on Node.js 22.x (default when `@azure/functions` is omitted from `package.json`) so the API stays zero-dependency with `skip_api_build: true`.
- `deploy-pages-swa.yml`: GitHub Actions workflow template using **Azure OIDC** (`azure/login`), `build-offline-archive.mjs`, and SHA-pinned `Azure/static-web-apps-deploy` without storing a long-lived deployment secret in GitHub.

## Quotas, limits, and cost guards

- **SWA Free tier limits:** 250 MB per environment (500 MB total app storage), 100 GB/month per-subscription outbound egress, 10 Free apps per subscription, and a **30 MB** request size limit.
- **Commercial-only availability:** SWA Free is only available in the 5 Commercial regions listed in `main.bicep`. It is **not** available in Azure US Government; US Government adopters should host static assets via Azure Container Apps or Azure Storage / App Service instead.
- **Optional Linecheck API (`api/`):** Uses the shared Azure Functions Consumption free grant (1,000,000 executions and 400,000 GB-s per month per subscription). `/api/sink` caps uploads at 16 MiB (`MAX_SINK_BYTES`), while SWA enforces a post-buffering 30 MB request limit. Keep `SWA_ENABLE_LINECHECK_API` disabled (`false` or unset) on public-facing apps unless protected by WAF or Azure Front Door rate limiting.
- **Application Insights billing guard:** Enabling Application Insights on an SWA-linked API can incur log ingestion charges beyond free allowances. `api/host.json` disables live metrics, dependency tracking, performance counters, and console logging while keeping adaptive sampling enabled at `20` items/sec (`samplingSettings.isEnabled: true`) with `Warning`/`Error` log thresholds.

## Authentication guidance (Entra ID)

- **Single-tenant Entra ID portals:** Use **Azure Container Apps (Consumption)** with built-in Entra auth ("Easy Auth"), which scales to zero inside the monthly free grant, or **Azure Static Web Apps Standard ($9/month)** with custom `azureActiveDirectory` `openIdIssuer` pinned to `https://login.microsoftonline.com/<TENANT_ID>/v2.0` (preferring managed identity federated identity credentials over client secrets).
- **Do not rely on SWA Free built-in `/.auth/login/aad` for tenant isolation:** SWA Free's built-in Entra route accepts any Microsoft Entra tenant or personal Microsoft account (MSA), and authenticated SWA sessions conflict with `credentials: 'omit'` probes on `/api/echo` and `/api/sink`.

## Deploy directly from Azure Cloud Shell (zero GitHub Actions)

Deploy `site/` directly without consuming any GitHub Actions minutes ([decision 0032](../../docs/knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md)):

```bash
az group create --name rg-avd-ops-pages --location centralus
az deployment group create --resource-group rg-avd-ops-pages --template-file templates/azure-static-pages/main.bicep

node scripts/deploy/build-offline-archive.mjs --out /tmp/deploy-offline --zip site/deploy/federalavd-deploy-offline.zip

swa_name=$(az staticwebapp list --resource-group rg-avd-ops-pages --query "[0].name" -o tsv)
token=$(az staticwebapp secrets list --name "$swa_name" --resource-group rg-avd-ops-pages --query properties.apiKey -o tsv)
export SWA_CLI_DEPLOYMENT_TOKEN="$token"
npx --yes @azure/static-web-apps-cli@2.0.5 deploy ./site --env production
```

Never pass `--deployment-token` on the command line (process listings expose argv); always pass the token through `SWA_CLI_DEPLOYMENT_TOKEN`.

## Optional: deploy via GitHub Actions (Linux + Docker required)

If you opt in to GitHub Actions, copy `deploy-pages-swa.yml` into `.github/workflows/` of `avd-private` and configure Azure OIDC variables (`AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `SWA_NAME`, `SWA_RESOURCE_GROUP`, and optionally `SWA_ENABLE_LINECHECK_API=true`, `AVD_OPS_APP_ORIGIN`, and `AVD_OPS_SITE_ORIGIN`). When `AVD_OPS_APP_ORIGIN` is set, the workflow runs `scripts/site/apply-shell.mjs` and passes it to `build-offline-archive.mjs` so `site/customizer/index.html`, shell navigation links, and the offline deploy archive point at your own host.

- **Runner requirement:** `Azure/static-web-apps-deploy` requires a **Linux** runner with **Docker** (`ubuntu-latest`, default in the template).
- **Trigger safety:** Never add `pull_request` or `pull_request_target` triggers to an OIDC deployment workflow; restrict triggers to trusted `main` pushes and manual `workflow_dispatch`.
