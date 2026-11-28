# Near-\$0 Azure static-page hosting starter

Personal project, not for production, provided as is; not affiliated with the author's employer or Microsoft.

Use this starter when you run from a **single private GitHub repo (`avd-private`)** on **GitHub Free** (no GitHub Pro+) and need private static web pages ([decision 0026](../../docs/knowledge/decisions/0026-github-free-limits-and-near-zero-azure-hosting.md)). Public docs and demos stay on GitHub Pages by default.

## What is included

- `main.bicep`: Deploys **Azure Static Web Apps (Free tier, \$0/month)** with 100 GB bandwidth and 0.5 GB storage.
- `deploy-pages-swa.yml`: GitHub Actions workflow template using **Azure OIDC** (`azure/login`) to deploy `site/` without storing a long-lived deployment secret in GitHub.

> For portals that require **Entra ID sign-in**, use **Azure Container Apps (Consumption)** with built-in Entra auth ("Easy Auth"), which scales to zero inside the monthly free grant (avoiding Static Web Apps Standard's \$9/month fee).

## Deploy directly from Azure Cloud Shell (zero GitHub Actions)

Deploy `site/` directly without consuming any GitHub Actions minutes ([decision 0032](../../docs/knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md)):

```bash
az group create --name rg-avd-ops-pages --location centralus
az deployment group create --resource-group rg-avd-ops-pages --template-file templates/azure-static-pages/main.bicep

swa_name=$(az staticwebapp list --resource-group rg-avd-ops-pages --query "[0].name" -o tsv)
token=$(az staticwebapp secrets list --name "$swa_name" --resource-group rg-avd-ops-pages --query properties.apiKey -o tsv)
npx --yes @azure/static-web-apps-cli@latest deploy ./site --deployment-token "$token" --env production
```

## Optional: deploy via GitHub Actions (GitHub-hosted or private runners)

If you opt in to GitHub Actions, copy `deploy-pages-swa.yml` into `.github/workflows/` of `avd-private` and configure Azure OIDC variables (`AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `SWA_NAME`, `SWA_RESOURCE_GROUP`). Run it on GitHub-hosted runners (`ubuntu-latest`, default in the template) or switch `runs-on:` to `self-hosted` for private runners.
