---
name: avd-ops-gh-governance
description: "Audit and harden GitHub repository governance, branch and tag rulesets (ADR 0029), secret scanning and push protection, Dependabot and SBOM sync failures, GitHub Actions workflow hygiene, API rate limits, token scopes, and Windows PowerShell 5.1 safe gh CLI quoting across avd-ops repositories."
argument-hint: "[audit | dependabot | rulesets | runs]"
---

# avd-ops GitHub Governance & Actions Durability

Use this skill to catch and fix recurring GitHub operational failures: Dependabot PRs failing SBOM sync, missing branch/`v*` tag rulesets, unpinned actions, macOS PR-minute burn, rate-limit/scope surprises, and PowerShell `--jq` quoting bugs.

## Modes

### 1. Governance & Actions audit (`audit`)

From the `avd-ops` root (`py -3` on Windows, `python3` on Linux/Cloud Shell):

```powershell
# Offline static workflow & Dependabot audit across local sibling checkouts
py -3 .claude/skills/avd-ops-gh-governance/scripts/gh_org_audit.py --workspace ..

# Add live GitHub API checks (rate limits, settings, rulesets, labels, failing Dependabot PRs)
py -3 .claude/skills/avd-ops-gh-governance/scripts/gh_org_audit.py --workspace .. --online
```

Pass `--repo <name>` (repeatable) to scope to specific repositories.

### 2. Dependabot + SBOM sync remediation (`dependabot`)

Dependabot bumps `.github/workflows/*.yml`, `package-lock.json`, or `requirements*.txt` but never regenerates `sbom.spdx.json`, so `gates / npm, pip & SBOM audits` fails on Dependabot PRs. To remediate cleanly:

1. Apply the bump(s) on a single branch (or check out the Dependabot branch).
2. Run `py -3 ../avd-ops/scripts/ops/sbom.py --root .` and verify with `--check`.
3. Run local tests/hygiene, open or update the PR with `No KB entry: <reason>`, and after merge close any superseded Dependabot PRs with a comment referencing the merged PR.

### 3. Rulesets & repository settings (`rulesets`)

- Keep audits read-only by default; change rulesets, auto-merge, or branch protection **only** on repos the owner explicitly approves.
- Active public repos target: `allow_auto_merge`, `delete_branch_on_merge`, secret scanning + push protection, active default-branch ruleset, `v*` tag protection ruleset (ADR 0029), and labels `no-kb` and `handoff`.
- On **GitHub Free private repos**, rulesets, auto-merge, push protection, and Environment required reviewers are unavailable (ADR 0026).

### 4. Failed Actions run triage & PowerShell-safe `gh` CLI (`runs`)

- Fetch only failed logs once: `gh run view <RUN_ID> --repo avd-ops/<REPO> --log-failed`.
- Rerun only failed jobs: `gh run rerun <RUN_ID> --repo avd-ops/<REPO> --failed`.
- Check API quota before big sweeps: `gh api rate_limit --jq .resources`.
- On Windows PowerShell 5.1, prefer `--json ... | ConvertFrom-Json` over complex `--jq` format strings containing backslashes or quotes (see [gh CLI and governance reference](./references/gh-cli-and-governance.md)).
