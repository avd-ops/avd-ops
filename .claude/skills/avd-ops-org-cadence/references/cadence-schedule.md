# Scheduled Cadence and Batch Commands

## Automated GitHub Workflows in `avd-ops`

| Workflow | Schedule (UTC) | Purpose |
|---|---|---|
| `pages.yml` | Daily `17 6 * * *` | Refreshes issues, roadmap, research, releases, metrics, agent-readiness, and deploys `site/` |
| `org-sweep.yml` | Scheduled | Runs `scripts/ops/org_sweep.py` and opens/deduplicates `org-sweep` tracking issue |
| `family.yml` | Weekly Mon `23 6 * * 1` | Runs `scripts/family-check.mjs` across all `repos.json` default branches |
| `kb-curator.yml` | Weekly Mon | Runs `scripts/kb/curate.py` and opens `kb-digest` issue |
| `blog-digest.yml` | Weekly Fri `0 13 * * 5` | Drafts `docs/blog/YYYY-MM-DD-weekly-digest.md`, rebuilds blog, opens PR |
| `kb-freshness.yml` | Monthly 1st | Audits stale pages, unverified items, and family format drift (`kb-freshness` issue) |
| `release-train.yml` | 3rd Tue `0 13 * * 2` | Patch Tuesday + 7d readiness check (`scripts/ops/release_train.py`) |

## Batched Multi-PR Check Watch (Windows PowerShell 5.1)

Check multiple PRs in a single shell call instead of spending one turn per PR:

```powershell
$prs = @(
  @('avd-ops/avd-ops', 331),
  @('avd-ops/avd-current-state', 172)
)
foreach ($item in $prs) {
  Write-Host "=== $($item[0]) #$($item[1]) ==="
  gh pr checks $item[1] --repo $item[0]
}
```

Watch one active PR until completion:

```powershell
gh pr checks <NUMBER> --repo avd-ops/<REPO> --watch --interval 10
```

## Batched Post-Merge Local Fast-Forward (Windows PowerShell 5.1)

Fast-forward clean sibling checkouts without clobbering uncommitted work:

```powershell
$repos = (Get-Content repos.json -Raw | ConvertFrom-Json).repos
foreach ($r in $repos) {
  $dir = Join-Path ".." $r.name
  if (-not (Test-Path (Join-Path $dir ".git"))) { continue }
  $trackedDirty = git -C $dir status --porcelain --untracked-files=no
  if ($trackedDirty) {
    Write-Host "SKIP (tracked edits): $($r.name)"
    continue
  }
  $untracked = git -C $dir status --porcelain | Where-Object { $_ -like '?? *' }
  if ($untracked) {
    Write-Host "NOTE (untracked): $($r.name) -> $($untracked -join ', ')"
  }
  $branch = if ($r.branch) { $r.branch } else { "main" }
  Write-Host "SYNC: $($r.name) ($branch)"
  git -C $dir fetch origin $branch
  if ($LASTEXITCODE -eq 0) {
    git -C $dir merge --ff-only "origin/$branch"
  }
}
```

## POSIX Equivalent

```bash
for dir in ../*/; do
  [ -d "$dir/.git" ] || continue
  if [ -n "$(git -C "$dir" status --porcelain --untracked-files=no)" ]; then
    echo "SKIP (tracked edits): $dir"
    continue
  fi
  untracked="$(git -C "$dir" status --porcelain | grep '^?? ' || true)"
  if [ -n "$untracked" ]; then
    echo "NOTE (untracked): $dir -> $untracked"
  fi
  echo "SYNC: $dir"
  git -C "$dir" pull --ff-only
done
```
