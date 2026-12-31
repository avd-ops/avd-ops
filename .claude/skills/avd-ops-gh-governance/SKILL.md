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
- Active public repos target: `allow_auto_merge`, `delete_branch_on_merge`, secret scanning + push protection, active default-branch ruleset (including `required_review_thread_resolution: true` and a `code_scanning` rule with `security_alerts_threshold: "high_or_higher"` / `alerts_threshold: "errors"`), `v*` tag protection ruleset (ADR 0029), and labels `no-kb` and `handoff`.
- On **GitHub Free private repos**, rulesets, auto-merge, push protection, and Environment required reviewers are unavailable (ADR 0026).
- On **GitHub Free orgs**, org-level rulesets (`orgs/<org>/rulesets`) return HTTP `403`. Apply repo-level ruleset `PUT`s strictly from a live `GET` baseline, preserving `require_extra_approval_for_unattributed_changes: true`, `bypass_actors: []`, and `integration_id: 15368` on Actions checks (see reference).

### 4. Failed Actions run triage & PowerShell-safe `gh` CLI (`runs`)

- Fetch only failed logs once: `gh run view <RUN_ID> --repo avd-ops/<REPO> --log-failed`.
- Rerun only failed jobs: `gh run rerun <RUN_ID> --repo avd-ops/<REPO> --failed`.
- Check API quota before big sweeps: `gh api rate_limit --jq .resources`.
- On Windows PowerShell 5.1, prefer `--json ... | ConvertFrom-Json` over complex `--jq` format strings containing backslashes or quotes (see [gh CLI and governance reference](./references/gh-cli-and-governance.md)).
- Note `gh pr checks` returns exit code `8` when checks are pending (not failed), and `gh pr view` has no `reviewThreads` field on `gh 2.94.0` (use `gh api graphql` with `-f` for strings and `-F` only for ints/bools).
- For conflict-free in-repo Dependabot PRs stuck `BEHIND` after `@dependabot rebase` under `strict_required_status_checks_policy`, use `gh pr update-branch <PR> --rebase` one PR at a time (see [gh CLI and governance reference](./references/gh-cli-and-governance.md)).
