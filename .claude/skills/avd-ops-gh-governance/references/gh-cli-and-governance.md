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

# Safe PR body authoring (no-BOM UTF-8; never @"..."@ with backticks or Set-Content -Encoding utf8)
$bodyFile = Join-Path $env:TEMP 'pr-body.md'
$body = @'
## Summary
- Change description with `code` spans preserved.

No KB entry: <reason>.
'@
[System.IO.File]::WriteAllText($bodyFile, $body, [System.Text.UTF8Encoding]::new($false))
gh pr create --title 'chore: example' --body-file $bodyFile

# Safe GraphQL queries/mutations (gh 2.94.0 has no `gh pr view --json reviewThreads`)
# Use -f for strings (never -F on strings that may start with @), -F only for ints/bools,
# and manual $cursor pagination (never combine --paginate with $cursor).
$q = 'mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{id,isResolved}}}'
gh api graphql -f query="$q" -f id=PRRT_example | ConvertFrom-Json
```

## Dependabot + SBOM Sync Root Cause

Repositories with `sbom.spdx.json` and `check-sbom-sync: true` fail Dependabot PRs whenever a dependency or GitHub Action SHA changes, because Dependabot does not execute `scripts/ops/sbom.py`. Remediation:

1. Regenerate: `py -3 ../avd-ops/scripts/ops/sbom.py --root .`
2. Verify: `py -3 ../avd-ops/scripts/ops/sbom.py --root . --check`
3. Include the updated `sbom.spdx.json` in the PR and close any superseded Dependabot PRs after merge.

### Stalled `@dependabot rebase` under strict branch protection

When `strict_required_status_checks_policy: true` and `required_linear_history` are active and `@dependabot rebase` does not trigger promptly:

- Verify PRs are in-repo (`head.repo == base.repo`) and conflict-free (`mergeable == MERGEABLE`), then rebase server-side one PR at a time: `gh pr update-branch <PR> --rebase --repo avd-ops/<REPO>`.
- Do not batch-rebase multiple PRs concurrently; merging the first immediately resets the rest to `BEHIND`.
- Wait with `gh pr checks <PR> --required --watch --fail-fast` (avoids tripping on non-blocking `hygiene` `U+200B` anti-mention failures in Dependabot PR bodies) and confirm ruleset-enforced `CodeQL` plus any relevant container smoke-test jobs pass before merging.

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

## Ruleset `PUT` Safety & Check-Context Contract

- **Repo-level only on GitHub Free orgs:** `orgs/<org>/rulesets` returns HTTP `403`; manage rulesets via `repos/<owner>/<repo>/rulesets/<id>`.
- **GET-first full-object `PUT` (use Python, never PS 5.1 `ConvertTo-Json`):** `PUT` replaces the entire ruleset. PowerShell 5.1's `ConvertTo-Json` defaults to `-Depth 2` (truncating nested `rules[].parameters.required_status_checks`) and unwraps single-element arrays. Always `GET` the live ruleset, mutate only targeted fields in Python (`json.loads`/`json.dumps`), assert invariants (`require_extra_approval_for_unattributed_changes: true`, `bypass_actors: []`, `required_approving_review_count`, and `integration_id: 15368` on every GitHub Actions check) before `gh api -X PUT --input -`, and re-`GET` to verify.
- **Stage checks before thread resolution (and solo-maintainer caveat):** Add required checks (Stage A) separately from `required_review_thread_resolution` (Stage B), and verify surgical rollback (`required_review_thread_resolution: false` while keeping Stage A checks intact). On solo-maintainer repos using async advisory Copilot reviews, keep `required_review_thread_resolution: false` so late comments do not re-lock Merge after CI passes; personal Copilot Code Review toggles (`https://github.com/settings/copilot/features`) have no REST API (`gh api user/copilot/code-review` returns HTTP `404`) and must be changed in the Web UI.
- **Exact required-check context names:** Standalone workflows emit `<job_id>` (for example `gitleaks`, `privacy`); reusable-workflow callers emit `<caller_job> / <callee_job>` (for example `hygiene / ...`, `gates / ...`). Verify against live `gh pr checks` rather than inferring `<workflow> / <job>`.
- **Bot PRs & `on: pull_request` checks:** PRs created with `secrets.GITHUB_TOKEN` do not trigger `on: pull_request` workflows (`gitleaks`, `privacy`, `test`). Mint a GitHub App token (`actions/create-github-app-token`, where existing workflows pass the numeric `RELEASE_APP_ID` secret via `app-id`; migrating to `client-id` requires the GitHub App's distinct Client ID -- never substitute `RELEASE_APP_ID` directly into `client-id`) and ensure bot workflows run all downstream generators tested by `tests/*.test.mjs` (for example `build-blog.mjs` + `build-agent-readiness.mjs`) and stage all generated outputs.

## GitHub Actions Hardening Checklist

- Pin all third-party and cross-repo actions to full 40-character commit SHAs.
- Set `permissions: {}` at workflow top level and grant minimal per-job permissions.
- Set `persist-credentials: false` on `actions/checkout` unless the job pushes commits.
- Gate `macos-latest` matrix jobs to `workflow_dispatch` or release tag pushes (avoid 10× Actions minute burn on PRs).
- Pass untrusted event text (`github.event.*`, `github.head_ref`) via `env:`, never interpolated directly inside `run:`.
