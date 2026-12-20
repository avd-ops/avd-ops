---
id: stand-up-adopter-vault
intent: Bootstrap or upgrade an adopter private companion repo with the four-pillar vault layout
position_files:
  - docs/organizational-second-brain-spec.md
  - docs/private-companion-repo.md
  - docs/knowledge/decisions/0049-organizational-second-brain-architecture.md
  - docs/knowledge/getting-started/estate-vault.md
gateway_checks:
  - scripts/ops/Initialize-AvdPrivateRepo.ps1
  - tests/Initialize-AvdPrivateRepo.Tests.ps1
exit_criteria:
  - Target GitHub repository is verified private (never public)
  - Vault contains routing.yaml, recipes/, scripts/check_vault_health.py, and human-only inbox/
  - No secrets, keys, or raw credentials are staged for commit
---

# Recipe: Stand up an adopter `avd-private` vault

## Steps

1. Read [private-companion-repo.md](../../private-companion-repo.md) and confirm the target repository is private.
2. Run `./scripts/ops/Initialize-AvdPrivateRepo.ps1 -RepoName avd-private -WhatIf` first, then run without `-WhatIf`.
3. Verify the scaffolded vault layout includes `routing.yaml`, `recipes/`, `scripts/check_vault_health.py`, `inbox/` (human-only), `decisions/`, `runbooks/`, `lessons/`, and `environments/`.
4. Run `python3 <vault>/scripts/check_vault_health.py` to confirm zero broken links, zero automated files in `inbox/`, and valid routing targets.
5. For ongoing runs, store automated daily health archives in `environments/<env>/health-history/YYYY-MM-DD.md` and emit snapshot deltas under `environments/<env>/drift/`.
