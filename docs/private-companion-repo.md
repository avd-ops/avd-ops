# Your private companion repo

The family's repos are public. Everything specific to *your* single Azure tenant—run journals,
teardown evidence, exported logs, your second brain's estate vault, private IaC parameters, and
`avd-toolkit/workbench/` workflows—belongs in **one private repository** that you own (`avd-private`). You do
not need separate private repos or private forks for each tool in the family.

## One private repo layout

Keep all tenant-specific state in one private repository under separate folders:

- **`runs/`**: the run journal, hash manifest, teardown evidence, and compressed logs exported
  before cleanup ([never delete the last copy](never-delete-the-last-copy.md)).
- **`vault/`**: your second brain's estate vault, built with `Initialize-AvdPrivateRepo.ps1` and
  `avd-ops/brain/` (`vault/avd_second_brain.ps1`):
  - `environments/<env>/` (`README.md`, `timeline.md`, `findings.md`, `daily-health.md`,
    `health-history/`, `snapshots/`, `drift/`), `decisions/`, `runbooks/`, `lessons/`, `glossary.md`
  - `inbox/` — **human-only** quick-capture queue (automated daily health archives go to
    `environments/<env>/health-history/YYYY-MM-DD.md`, never `inbox/`)
  - `routing.yaml`, `recipes/`, and `scripts/check_vault_health.py` — deterministic routing,
    composable reasoning recipes, and stdlib-only vault hygiene checks ([decision 0049](knowledge/decisions/0049-organizational-second-brain-architecture.md))
  - `facts/`, `.brain/`, and future `lifecycle/` (`C18`) and `raid/` (`C36`, reserved)
- **`config/`**: tenant-specific `*.bicepparam`, `*.tfvars`, and Intune policy-as-code exports.
- **`workbench/`** (formerly `swarm/`): `avd-toolkit/workbench/` governance config and runbooks.
- **`.github/workflows/` (optional, omitted by default):** All core `avd-ops` operations default to **non-GitHub-Actions** paths (Azure Cloud Shell, local `pwsh`, Azure Automation / Container Apps Jobs, and interactive or ITSM Change-Gates per [decision 0032](knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md)). Pass `-IncludeWorkflows` to `Initialize-AvdPrivateRepo.ps1` only if you opt in to GitHub Actions—either with GitHub-hosted runners (`ubuntu-latest`) or with private/self-hosted runners ([private runner template](https://github.com/avd-ops/avd-ops/blob/main/templates/github-private-runner/README.md)).

Never put secrets in it. Public repos and issues only ever get redacted output.

## Free GitHub account limits

This repo is designed to stay within **GitHub Free** limits, with two platform boundaries called
out up front:

- **File sizes:** keep files under 50 MiB in Git and up to 2 GiB as release assets. Anything
  larger stays in the run store in your Azure subscription.
- **Actions minutes & storage:** GitHub Free gives **2,000 Actions minutes/month** and **500 MB**
  of artifact/package storage across private repos. To ensure billing or usage caps never break
  your tenant operations, runbooks, approvals, and private page deployments default to
  **zero-Actions** paths (Azure Cloud Shell, local `pwsh`, Azure Automation / Container Apps Jobs,
  and ITSM/interactive gates per [decision 0032](knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md)).
  If you opt in to Actions and outgrow included minutes, see
  [private runner options](knowledge/getting-started/runner-options.md) and the
  [private runner template](https://github.com/avd-ops/avd-ops/blob/main/templates/github-private-runner/README.md).
- **No Environment required reviewers on Free private repos:** Deployment protection rules
  (required reviewers, wait timers) on private repos require **GitHub Pro, Team, or Enterprise**.
  On GitHub Free, `environment:` jobs in `approve.yml` or `deploy.yml` will not pause for human
  approval—use interactive Cloud Shell scripts for human-in-the-loop writes, or upgrade to Pro+.
- **No GitHub Pages on Free private repos:** Private GitHub Pages sites also require GitHub Pro+.
  Default to the public `avd-ops.dev` / `avd-ops.app` sites, or deploy private web pages to near-\$0
  Azure hosting (Azure Static Web Apps Free, Azure Storage `$web`, or Container Apps Consumption
  with built-in Entra auth) per
  [decision 0026](knowledge/decisions/0026-github-free-limits-and-near-zero-azure-hosting.md).

## Create it once

Run the bootstrap script from Azure Cloud Shell (or PowerShell 7+ locally) with the GitHub CLI
signed in to your account. It creates `avd-private` (or verifies an existing repo is private) and
scaffolds `runs/`, `vault/`, `config/`, `swarm/`, `.gitignore`, and `README.md` (pass
`-IncludeWorkflows` if you want `.github/workflows/`):

```powershell
if (-not (Test-Path ~/avd-ops/.git)) { git clone https://github.com/avd-ops/avd-ops.git ~/avd-ops }
Set-Location ~/avd-ops; git checkout -q main; git pull -q --ff-only
gh auth status || gh auth login
./scripts/ops/Initialize-AvdPrivateRepo.ps1 -RepoName avd-private -WhatIf
./scripts/ops/Initialize-AvdPrivateRepo.ps1 -RepoName avd-private
```

Pick any name. Scripts that write to it read its visibility first and refuse a repo that isn't
private.
