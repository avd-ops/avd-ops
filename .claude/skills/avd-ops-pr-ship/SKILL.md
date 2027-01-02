---
name: avd-ops-pr-ship
description: "Prepare, regenerate, validate, and open pull requests in avd-ops in one pass. Use when editing docs/knowledge, docs/blog, site assets, shell/credits/roadmap/release manifests, scripts, or workflows; running ordered rebuilds, offline CI checks, kb-capture and PR-text hygiene preflights, and watching PR CI checks."
argument-hint: "[base ref or PR number]"
---

# avd-ops PR Ship

Use this skill to avoid multi-turn rebuild, test, `kb-capture`, and PowerShell quoting loops when preparing or verifying an `avd-ops` pull request.

## Procedure

1. **Check branch and worktree isolation.** Run `git status -sb` and `git log origin/main..HEAD --oneline`. Never commit on `main`. If `main` has unrelated uncommitted edits, or if the current feature branch already carries unrelated commits (for example, from a parallel or `/btw` side thread), create an isolated worktree off `origin/main` (for example, `git worktree add ../.worktrees/<slug> -b <branch> origin/main`), copy only your changes there, remove the temp worktree after pushing, and restore the parent worktree cleanly. Before pushing follow-up commits to an existing feature branch, check whether its PR is already `MERGED` -- if merged, cut a fresh branch off `origin/main` and delete the now-unused merged local branch yourself (`git branch -D <old-branch>`) once off it instead of pushing to the old branch name (which resurrects the deleted remote branch).
2. **Draft PR title/body, satisfy `kb-capture`, regenerate, and validate in one pass.**
   - Before running generators, ensure `node_modules` exists in fresh worktrees (`npm ci --prefer-offline` if missing so `build-blog.mjs` succeeds).
   - Satisfy `kb-capture` (Decision 0011): if code or workflow files changed, update the relevant page under `docs/knowledge/` or include a `No KB entry: <reason>` line in the PR body (`no-kb` label optional; in sibling repos without a KB, include `KB: <link>`).
   - On Windows PowerShell 5.1, write pure-ASCII, no-BOM UTF-8 temp files scoped per branch (so concurrent worktree sessions on the same host do not overwrite each other) via a single-quoted here-string (`@' ... '@`) and `[System.IO.File]::WriteAllText(..., [System.Text.UTF8Encoding]::new($false))` (never `@"..."@` with backticks or `Set-Content -Encoding utf8`; use `--` or `:` instead of em dashes or smart quotes).
   - Run `pr_preflight.py` **once** with `--fix`, `--pr-title-file`, and `--pr-body-file` (runs only required generators in topological order per [build dependency map](./references/build-dependency-map.md), executes matching offline CI checks, verifies `kb-capture` and PR-text hygiene, and evaluates `reviewGate` classification):

   ```powershell
   $branchSlug = (([string](git branch --show-current)).Trim() -replace '[^A-Za-z0-9._-]', '_')
   if (-not $branchSlug) { $branchSlug = "detached-$PID" }
   $titleFile = Join-Path $env:TEMP "avd-ops-pr-title-$branchSlug.txt"
   $bodyFile = Join-Path $env:TEMP "avd-ops-pr-body-$branchSlug.md"
   $title = @'
   <PR title>
   '@
   $body = @'
   ## Summary
   - <what changed and why>

   ## Verification
   - `<exact command and result>`

   No KB entry: <reason if docs/knowledge/ was not changed>
   '@
   [System.IO.File]::WriteAllText($titleFile, $title.Trim(), [System.Text.UTF8Encoding]::new($false))
   [System.IO.File]::WriteAllText($bodyFile, $body, [System.Text.UTF8Encoding]::new($false))
   py -3 .claude/skills/avd-ops-pr-ship/scripts/pr_preflight.py --fix --pr-title-file $titleFile --pr-body-file $bodyFile
   ```

3. **Push, open PR, request review (when classified), and watch+triage in one chained command.** Check the diff, commit, and push the branch. Always run `pr_review_gate.py classify --root . --base origin/main` **after** committing (Step 2's pre-commit `pr_preflight.py` runs before `HEAD` moves and will log `review-gate: SKIP` on a fresh branch). Calling `request` immediately after `gh pr create` starts `@copilot` in parallel with CI (non-fatal, public-repo-only, skips drafts/bots/duplicates); pass `--expect-copilot-review` to `triage` when `request` returns `requested` or `skipped_already_requested` so bounded polling bridges GitHub's mid-review window after `copilot_work_started` clears `reviewRequests`:

   ```powershell
   $prUrl = gh pr create --title (Get-Content -LiteralPath $titleFile -Raw) --body-file $bodyFile
   $prNum = [int]($prUrl.Trim().Split('/')[-1])
   $requestReview = (py -3 scripts/ops/pr_review_gate.py classify --root . --base origin/main | ConvertFrom-Json).request_copilot_review
   $expectCopilot = $false
   if ($requestReview) {
     $reqOut = py -3 scripts/ops/pr_review_gate.py request --pr $prNum --repo avd-ops/avd-ops | ConvertFrom-Json
     if ($reqOut.outcome -in @('requested', 'skipped_already_requested')) {
       $expectCopilot = $true
     }
   }
   $triageArgs = @('triage', '--pr', $prNum, '--repo', 'avd-ops/avd-ops', '--watch-checks')
   if ($expectCopilot) { $triageArgs += '--expect-copilot-review' }
   py -3 scripts/ops/pr_review_gate.py @triageArgs
   ```

   Do not poll `gh pr checks` across separate turns.
4. **Merge-Ready Handoff Gate.** Report `mergeStateStatus`, required-checks summary, and unresolved review threads (`Important` / `Unclassified` / `Nit`) independently — never waive deterministic CI failures behind advisory review output, and never assume `BLOCKED` comes solely from open review threads.

   Verify every advisory review claim against live CI checks and source code before editing (Copilot can emit false positives such as `<workflow> / <job>` names for standalone workflows). For valid findings, fix locally, re-run `pr_preflight.py --fix`, commit, push, and resolve the thread. For confirmed false positives or non-actionable nits, reply with concrete evidence and close via the helper (instead of hand-writing PowerShell GraphQL mutations):

   ```powershell
   py -3 scripts/ops/pr_review_gate.py resolve --repo avd-ops/avd-ops --thread-id <PRRT_...> --reply "<evidence-backed reply>"
   ```

   Note that personal GitHub Copilot auto-review settings and `github-advanced-security[bot]` code-scanning reviews can trigger inline threads even when `pr_review_gate.py request` is skipped. Re-run `py -3 scripts/ops/pr_review_gate.py triage --pr $prNum --repo avd-ops/<repo> --no-poll` and check `gh api 'repos/avd-ops/<repo>/code-scanning/alerts?ref=refs/pull/$prNum/merge'` to confirm `copilot_review_pending: false`, `0` unresolved review threads (fix, justify in `.trivyignore.yaml`, or explicitly surface any open GHAS/security alerts), and `mergeStateStatus: CLEAN` before handing off. If `triage` reports `review_pending_timeout: true` or `copilot_review_pending: true`, do not declare the PR merge-ready -- either re-run `triage` with polling enabled until the review lands or explicitly tell the owner that Copilot review is still in flight.

   The advisory `Azure Double Spike` wire check (`azure-double-spike.yml`) moved to `avd-toolkit` alongside the 5 operator deploy scripts (no longer runs in `avd-ops`).

   If a check fails, inspect logs once with `gh run view <RUN_ID> --log-failed`, fix locally, re-run `pr_preflight.py --fix`, commit, and push.

   Before asking the owner to click "Update branch" or merge (and whenever a PR flips back to `BEHIND` under strict branch protection), check `gh pr list --repo avd-ops/<repo> --state open --json number,title,autoMergeRequest` for in-flight auto-merge or Dependabot waves draining into `main`; wait for active merge waves to settle before updating so CI is not repeatedly invalidated.

   If concurrent merges to `main` conflict in generated outputs (`site/blog/feed.xml`, `site/blog/index.html`, `site/docs/*`, `site/sitemap.xml`, `llms.txt`), run `git merge --no-commit --no-ff origin/main`, resolve generated conflicts with `git checkout --theirs -- <generated>` (merging source files normally), re-run `pr_preflight.py --fix` to regenerate cleanly, commit, push, and verify `gh pr view <PR_NUMBER> --json mergeable,mergeStateStatus` reports `CLEAN` after `gh pr checks <PR_NUMBER> --watch --interval 10`.
5. **Stop for owner review.** Only hand off once the PR is green and `CLEAN` (or explicitly blocked on a genuine human decision or unresolvable CI failure). Report the PR URL, exact verification commands and results, and only genuine owner-only follow-ups (PR merge, release tag push, or credential/spend actions). Never merge the PR or enable auto-merge yourself. Do **not** hand routine git worktree or branch cleanup to the owner:
   - **Agent-created temp worktrees** (for example, `../.worktrees/<slug>` created for isolation in Step 1): remove them yourself right after `git push` once clean (`git worktree remove <path>`).
   - **Active session / tool-managed worktrees** (for example, IDE- or agent-managed worktrees): never tell the owner to `git worktree remove` the active session's own worktree on PR handoff. After merge, when switching to a fresh branch off `origin/main`, delete the now-unused merged local branch yourself (`git branch -D <branch>`) once off it; leave bulk pruning of older finished worktrees to agent-driven `sync` (`avd-ops-org-cadence`).
   - **Only when the owner explicitly asks for a manual cleanup snippet** (or a worktree is locked by an external process you cannot clear): check `git worktree list` first, never target the active session's current working directory, and give a self-contained copy-paste block (`Set-Location <main-checkout-path>`, `git pull --ff-only origin main`, `git worktree remove <worktree-path>`, `git branch -D <branch>` -- using `-D` because squash merges are not ancestry merges).
