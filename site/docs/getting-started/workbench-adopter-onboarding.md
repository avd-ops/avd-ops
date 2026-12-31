---
title: "Adopt AVD Workbench (.app)"
summary: "Progressive Tier 0, Tier 1, and Tier 2 onboarding guide for running AVD Workbench under avd-toolkit/workbench/ with zero UI write roles."
topic: "getting-started"
status: "verified"
canonical: https://avd-ops.dev/docs/getting-started/workbench-adopter-onboarding.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/getting-started/workbench-adopter-onboarding.md
---

# Adopt AVD Workbench (.app)

Run one codebase (`avd-toolkit/workbench/buddy/`) from a zero-spend browser demo up to a scale-to-zero Azure Container App with Entra Easy Auth and zero write roles in the UI.

This guide implements [decision 0055](../decisions/0055-avd-workbench-single-pane-of-glass.md), [decision 0064](../decisions/0064-federalavd-paste-back-deploy-stepper.md), [decision 0073](../decisions/0073-adaptive-avd-assistant-and-rename.md), and [decision 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md) (**AVD Assistant** — Chief of Staff role, 3 deterministic adaptive stances `brief`/`challenge`/`explain`, and `light` dry wit on routine turns). Every tier keeps mutations out of the browser: read-only inspection stays in the UI, while approved changes run out of band via PowerShell, CLI, or ITSM.

Community research project, not for production, provided as is; not affiliated with the author's employer or Microsoft. Use a dedicated lab subscription and tenant.

## Tier 0: Public demo, Static Web Apps, and offline ZIP ($0)

Try AVD Workbench in any browser at `$0` with zero backend state, or export verified static artifacts for Azure Static Web Apps and local `file://` use.

- **Public demo (Zone B):** Open `https://workbench.avd-ops.app/` for the 3-pane shell (Posture, Plan & Gate, Evidence) backed by static sample data under strict CSP Level 3 (`connect-src 'self'`, `require-trusted-types-for 'script'`, `img-src 'self'`, no root `sw.js`).
- **Deploy stepper (Zone A):** Open `https://avd-ops.app/deploy/` for the zero-network `Azure/FederalAVD` paste-back stepper under `connect-src 'none'`.
- **Assess & Status (Zone A):** Open `https://avd-ops.app/assess/` and `https://avd-ops.app/status/` hosted from [avd-inspect](../repos/avd-inspect.md).
- **Machine-readable manifest:** `https://workbench.avd-ops.app/.well-known/workbench-deploy-manifest.json` declares `tier: 0`, Trust Zones `A+B`, and exact CSP profiles.

Build the verified Static Web Apps bundle (`swa/` with `staticwebapp.config.json` and SHA-256 `deploy-manifest.json`) and classic-script `file://` archive (`federalavd-deploy-offline.zip`) from a checkout of [avd-toolkit](../repos/avd-toolkit.md):

```powershell
if (-not (Test-Path ~/avd-toolkit/.git)) { git clone https://github.com/avd-ops/avd-toolkit.git ~/avd-toolkit }
Set-Location ~/avd-toolkit; git checkout -q main; git pull -q --ff-only
Set-Location ./workbench
python3 buddy/build_artifacts.py --out ~/wb-artifacts --verify
```

Azure Static Web Apps serves `/deploy` and `/deploy/*` (Zone A) ahead of `/*` (Zone B) and excludes static assets and `/api/*` from `navigationFallback`. The offline `.zip` uses classic `<script defer>` tags with zero remote CDNs so it runs directly from `file://`.

## Tier 1: Local desktop Workbench ($0, Python 3.11+)

Run `buddy/server.py` on `127.0.0.1` to inspect your local estate vault and `workbench/remediate/` diagnostics with zero Azure hosting and zero GitHub Actions dependency.

Tier 1 requires Python 3.11+ locally and enforces loopback-only isolation:

- Binds strictly to `127.0.0.1` with a single-use `#fragment` token exchange cleared via `history.replaceState` into an `HttpOnly; SameSite=Strict` cookie.
- Confines local vault reads (`avd-private`) to real paths inside the configured directory.
- Keeps BYO-LLM egress **off by default** (opt-in per session) using an allowlist egress model so only typed Artifact fields marked `llmEgress: allowed` leave your workstation.
- Serves both Zone B (`/`) and Zone A (`/deploy/`) with per-route HTTP CSP headers.

```powershell
if (-not (Test-Path ~/avd-toolkit/.git)) { git clone https://github.com/avd-ops/avd-toolkit.git ~/avd-toolkit }
Set-Location ~/avd-toolkit; git checkout -q main; git pull -q --ff-only
Set-Location ./workbench
python3 buddy/server.py
```

For working in PowerShell outside Cloud Shell (where the 20-minute timeout interrupts long local sessions), see [Cloud Shell and its alternatives](shell-options.md). For troubleshooting workflows and the companion S1a spike, see [Stand up remediate and Workbench in a lab](remediate-and-swarm.md).

## Tier 2: Hosted Azure Container Apps (`<= $1.00/mo` idle)

Deploy `templates/buddy/main.bicep` into a disposable lab or private companion environment for zero-install access from any browser with single-tenant Entra ID Easy Auth.

Key cost and security invariants enforced by `templates/buddy/main.bicep` and documented in `avd-toolkit/workbench`'s [`standing-cost-ledger.json`](https://github.com/avd-ops/avd-toolkit/blob/main/workbench/docs/standing-cost-ledger.json):

- **Scale to zero:** Consumption plan, `0.25 vCPU`, `0.5 GiB`, `minReplicas: 0`, `maxReplicas: 2`, `APPINSIGHTS_DISABLED=true`, and ACA add-on meters disabled (`Environment Private Endpoint`, `Planned Maintenance`, `Environment Management`, `Dedicated Plan Management` all `false`).
- **Free-grant caveat:** The monthly ACA Consumption grant (`180,000` vCPU-s, `360,000` GiB-s, `2M` requests) is shared across every Container App in the subscription; modeled post-grant worst-case scanner noise stays under `$1.00/mo` idle.
- **Zero secrets and zero write roles:** Single-tenant `AzureADMyOrg` app registration with `appRoleAssignmentRequired: true`, zero client secrets, User-Assigned Managed Identity federated credential (`buddy-managed-identity`), zero Azure RBAC assignments, and `tokenStore: { enabled: false }`.
- **Session and CSRF isolation:** `/.auth/me` is blocked (`403`), mutations are `POST`-only with exact `Origin` and session-HMAC `X-AVD-CSRF` checks, and `POST /api/logout` clears browser cache and storage.
- **Fail-closed Posture path:** When `AGENT_API_URL` is configured with `BUDDY_SIM_MODE=false`, `GET /api/artifacts/posture` routes strictly through `agent_api` and returns `HTTP 502` (`tier2-posture-unavailable`) on any transport, HTTP, or schema error instead of falling back to sample data.
- **Out-of-band approvals:** No in-app approve or L1 trigger button exists; spend-bearing L2 actions require a written cost estimate, exact `go batch <id> $<total>` confirmation, and bounded teardown.
- **Live Tier 2 verification:** Validated in a disposable Azure Container Apps lab (`templates/buddy/main.bicep` with a digest-pinned `ghcr.io/avd-ops/avd-buddy` image): Easy Auth (`tokenStore.enabled=false`, zero client secrets, `AzureADMyOrg`, `appRoleAssignmentRequired=true`, UAMI federated credential, zero Azure RBAC roles), unauthenticated `401`, blocked `/.auth/me` (`403`), fail-closed `GET /api/artifacts/posture` (`502` `tier2-posture-unavailable` with no sample fallback), per-route Zone A/B HTTP CSP headers, and clean teardown including `CanNotDelete` lock retry.

Pull or deploy only digest-pinned public images from `ghcr.io/avd-ops/avd-buddy`:

```powershell
if (-not (Test-Path ~/avd-toolkit/.git)) { git clone https://github.com/avd-ops/avd-toolkit.git ~/avd-toolkit }
Set-Location ~/avd-toolkit; git checkout -q main; git pull -q --ff-only
Set-Location ./workbench
Get-Content docs/workbench-parity-checklist.md -TotalCount 40
```

## What stays separate (7-point Workbench Fold Gate)

Under [decision 0055](../decisions/0055-avd-workbench-single-pane-of-glass.md) and [decision 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md), Zone B runs on `workbench.avd-ops.app` while Zone A portals stay on `avd-ops.app`.

| Tool or portal | Current route | Status | Reason |
|---|---|---|---|
| **Posture, Plan & Gate, Evidence** | `https://workbench.avd-ops.app/` (Zone B) | In core | Isolated Zone B origin for zero-write 3-pane Workbench shell |
| **Deploy** (`Azure/FederalAVD` stepper) | `https://avd-ops.app/deploy/` (Zone A) | Zone A static stepper ([decision 0064](../decisions/0064-federalavd-paste-back-deploy-stepper.md)) | Preserves `connect-src 'none'` and classic-script offline `.zip` |
| **Assess & Status** (`avd-inspect`) | `https://avd-ops.app/assess/`, `https://avd-ops.app/status/` (Zone A) | Zone A static portals ([decision 0055](../decisions/0055-avd-workbench-single-pane-of-glass.md)) | Hybrid Split: static Zone A portals in `avd-inspect`; live `Posture` in Zone B |
| **Intake** (`avd-inspect`, Design Intake) | `https://avd-ops.app/intake/` (`301` from `/interrogate/*`) | Separate (header tab, Gate blocked) | Surfaced in top switcher while [decision 0065](../decisions/0065-cross-repo-interrogation-integration.md) stays `proposed` |
| **Benchmark** (`avd-toolkit/benchmark/`) | `https://avd-ops.app/benchmark/` | Separate (permanent) | Heavy empirical corpus explorer outside the lightweight shell budget |
| **Linecheck** (`avd-ops`) | `https://avd-ops.app/linecheck/` | Separate (permanent) | Browser RTT probe requiring distinct `connect-src` reachability |
| **Customizer** (`avd-ops`) | `https://avd-ops.app/customizer/` (and static `customizer/index.html`) | Separate (permanent) | Generate-and-download theme exporter with CSP-safe CSSOM live preview on adopter origins ([decision 0080](../decisions/0080-adopter-azure-github-only-boundary.md)) |

## Adopter Azure and GitHub-only hosting parity

Under [decision 0080](../decisions/0080-adopter-azure-github-only-boundary.md), adopters never require Cloudflare or any third-party runtime account to self-host `avd-ops` portals or the optional Linecheck probe.

- **Azure Static Web Apps (`templates/azure-static-pages/`):** Deploy `site/` via `deploy-pages-swa.yml` and `staticwebapp.config.json` for full HTTP security headers (`frame-ancestors 'none'`, per-route CSPs, `connect-src 'none'` on `/deploy`, and `Permissions-Policy` keeping `display-capture` for Linecheck). Set repository variable `SWA_ENABLE_LINECHECK_API=true` only if you want the optional Node 22 SWA managed Function probe (`templates/azure-static-pages/api/`) deployed behind WAF or private routing.
- **Single-tenant Entra ID authentication:** Use Tier 2 Azure Container Apps Easy Auth (`templates/buddy/main.bicep`) or SWA Standard (`$9/mo`) with a custom `azureActiveDirectory` `openIdIssuer` pinned to your `<TENANT_ID>`. SWA Free built-in `/.auth/login/aad` accepts any Microsoft tenant or MSA and conflicts with `credentials: 'omit'` probes.
- **Standalone `/customizer/` and self-hosted origins:** `site/customizer/index.html` runs completely statically on any Azure SWA or GitHub Pages host while `site/assets/theme.js` uses CSP-safe CSSOM updates (`setProperty`) on non-`avd-ops.dev` origins. Set `AVD_OPS_SITE_ORIGIN` and `AVD_OPS_APP_ORIGIN` (validated HTTPS origins via `scripts/site/origin.mjs`) before running site or offline-archive builds so canonical, switcher, and `/deploy/` -> `/linecheck/` links point to your own deployment.

See [Get started](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/getting-started/README.md) for other repo entry points, and [avd-toolkit](../repos/avd-toolkit.md) for governance and release specs.
