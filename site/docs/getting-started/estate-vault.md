---
title: "Stand up and use an estate vault"
summary: "Create a private companion repo, initialize an adopter estate vault from avd-ops/brain, ingest avd-current-state packages, and harvest generalized findings"
topic: "getting-started"
status: "unverified"
canonical: https://avd-ops.dev/docs/getting-started/estate-vault.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/getting-started/estate-vault.md
---

# Stand up and use an estate vault

Keep unredacted environment history, validation snapshots, and runbooks in your own private companion repo while keeping public repos strictly free of tenant data.

This walkthrough connects [avd-current-state](../repos/avd-current-state.md) with the estate vault engine folded from `avd-second-brain` into `avd-ops/brain/` under [decision 0056](../decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.md) (see [avd-second-brain](../repos/avd-second-brain.md) for the consolidation map and [AI-ready AVD toolkit](ai-ready-toolkit.md) for the browser/MCP overview). It uses self-contained Azure Cloud Shell (PowerShell) blocks ([working from Cloud Shell](cloud-shell.md)). For the full four-pillar layout (`routing.yaml`, `recipes/`, `check_vault_health.py`, human-only `inbox/`, and `health-history/`), see [organizational second brain](../concepts/organizational-second-brain.md) and [decision 0049](../decisions/0049-organizational-second-brain-architecture.md).

## 1. Create a private companion repo ($0)

Create one private GitHub repository that you own to hold your estate vault and unredacted run records.

Follow [your private companion repo](https://github.com/avd-ops/avd-ops/blob/main/docs/private-companion-repo.md) to create `avd-private` once with `gh repo create --private`. Never store secrets in it, and never push vault files to a public repo.

## 2. Initialize the estate vault ($0)

Clone `avd-ops` and initialize your private vault directory with `-Init`, which seeds the folder layout and copies shared runbooks from `./brain/knowledge/runbooks/`.

Existing files in your vault are never overwritten by `-Init`.

```powershell
if (-not (Test-Path ~/avd-ops/.git)) { git clone https://github.com/avd-ops/avd-ops.git ~/avd-ops }
Set-Location ~/avd-ops; git checkout -q main; git pull -q --ff-only
./brain/vault/avd_second_brain.ps1 -BrainPath ~/avd-private/vault -Init -KnowledgePath ./brain/knowledge
```

## 3. Ingest `avd-current-state` evidence ($0)

Feed collector or validator evidence packages into the vault so findings link automatically to matching runbooks via `resolves-checks`.

Run `avd-current-state` first, then pass its output folder or ZIP archive to `-PackagePath`.

```powershell
if (-not (Test-Path ~/avd-ops/.git)) { git clone https://github.com/avd-ops/avd-ops.git ~/avd-ops }
Set-Location ~/avd-ops; git checkout -q main; git pull -q --ff-only
./brain/vault/avd_second_brain.ps1 -BrainPath ~/avd-private/vault -PackagePath ~/avd-current-state/output
```

## 4. Search knowledge and propose generalized harvests ($0)

Query the shared knowledge base alongside your private vault, and inspect what can be generalized back to `avd-ops` without leaking tenant data.

`Get-VaultHarvest.ps1` writes nothing and flags lines that look like tenant-specific data so a person can strip them before opening a PR.

```powershell
if (-not (Test-Path ~/avd-ops/.git)) { git clone https://github.com/avd-ops/avd-ops.git ~/avd-ops }
Set-Location ~/avd-ops; git checkout -q main; git pull -q --ff-only
./brain/scripts/Find-BrainKnowledge.ps1 -Query "registration token" -VaultPath ~/avd-private/vault
./brain/scripts/Get-VaultHarvest.ps1 -VaultPath ~/avd-private/vault
```
