# GitHub CLI & Repository Governance Reference

Operational durability guide for `avd-ops` repositories (ADR 0026, ADR 0029, ADR 0038, ADR 0046).

## Windows PowerShell 5.1 Safe `gh` CLI Patterns

Avoid complex `--jq` interpolation strings (`"\(.state)"`) in Windows PowerShell 5.1 — PowerShell's native argument quoting strips backslashes and breaks `jq`. Prefer `--json` piped to `ConvertFrom-Json`:

```powershell
# Safe multi-field inspection
$pr = gh pr view 123 --repo avd-ops/avd-ops --json state,mergeable,mergedAt | ConvertFrom-Json
"$($pr.state) mergeable=$($pr.mergeable) mergedAt=$($pr.mergedAt)"

# Safe rate-limit check
(gh api rate_limit | ConvertFrom-Json).resources | Select-Object core, graphql

# Safe PR body authoring (never @"..."@ with backticks)
$bodyFile = Join-Path $env:TEMP 'pr-body.md'
@'
## Summary
- Change description with `code` spans preserved.

No KB entry: <reason>.
'@ | Set-Content -LiteralPath $bodyFile -Encoding utf8
gh pr create --title 'chore: example' --body-file $bodyFile
```

## Dependabot + SBOM Sync Root Cause

Repositories with `sbom.spdx.json` and `check-sbom-sync: true` fail Dependabot PRs whenever a dependency or GitHub Action SHA changes, because Dependabot does not execute `scripts/ops/sbom.py`. Remediation:

1. Regenerate: `py -3 ../avd-ops/scripts/ops/sbom.py --root .`
2. Verify: `py -3 ../avd-ops/scripts/ops/sbom.py --root . --check`
3. Include the updated `sbom.spdx.json` in the PR and close any superseded Dependabot PRs after merge.

## Repository Governance Baseline

| Control | Public active repo target | GitHub Free private repo (ADR 0026) |
|---|---|---|
| `allow_auto_merge` | Enabled (if desired by owner) | Unavailable |
| `delete_branch_on_merge` | Enabled | Available |
| Default-branch ruleset | Active PR + status checks | Unavailable |
| Tag ruleset (`v*`) | Owner-only tag push/delete protection (ADR 0029) | Unavailable |
| Secret scanning + push protection | Enabled | Unavailable on personal Free |
| Required labels | `no-kb`, `handoff` | Available |
| `.github/dependabot.yml` | Present (weekly Actions/deps updates) | Present |

## GitHub Actions Hardening Checklist

- Pin all third-party and cross-repo actions to full 40-character commit SHAs.
- Set `permissions: {}` at workflow top level and grant minimal per-job permissions.
- Set `persist-credentials: false` on `actions/checkout` unless the job pushes commits.
- Gate `macos-latest` matrix jobs to `workflow_dispatch` or release tag pushes (avoid 10× Actions minute burn on PRs).
- Pass untrusted event text (`github.event.*`, `github.head_ref`) via `env:`, never interpolated directly inside `run:`.
