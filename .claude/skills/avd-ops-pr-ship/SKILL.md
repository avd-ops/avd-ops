---
name: avd-ops-pr-ship
description: "Prepare, regenerate, validate, and open pull requests in avd-ops in one pass. Use when editing docs/knowledge, docs/blog, site assets, shell/credits/roadmap/release manifests, scripts, or workflows; running ordered rebuilds, offline CI checks, kb-capture and PR-text hygiene preflights, and watching PR CI checks."
argument-hint: "[base ref or PR number]"
---

# avd-ops PR Ship

Use this skill to avoid multi-turn rebuild, test, `kb-capture`, and PowerShell quoting loops when preparing or verifying an `avd-ops` pull request.

## Procedure

1. **Check branch and worktree isolation.** Run `git status -sb` and `git log origin/main..HEAD --oneline`. Never commit on `main`. If `main` has unrelated uncommitted edits, or if the current feature branch already carries unrelated commits (for example, from a parallel or `/btw` side thread), create an isolated worktree off `origin/main` (for example, `git worktree add ../.worktrees/<slug> -b <branch> origin/main`), copy only your changes there, remove the temp worktree after pushing, and restore the parent worktree cleanly. Before pushing follow-up commits to an existing feature branch, check whether its PR is already `MERGED` — if merged, cut a fresh branch off `origin/main` instead of pushing to the old branch name (which resurrects the deleted remote branch).
2. **Regenerate and validate in one pass.** Run the bundled preflight helper from the repository root (`py -3` on Windows, `python3` on Linux/Cloud Shell):

   ```powershell
   py -3 .claude/skills/avd-ops-pr-ship/scripts/pr_preflight.py --fix
   ```

   Fresh git worktrees do not inherit `node_modules`: if `node_modules` is missing, run `npm ci --prefer-offline` first so `build-blog.mjs` (`marked`) succeeds. It detects changed files against `origin/main`, runs only the required generators in topological order (see [build dependency map](./references/build-dependency-map.md)), executes the matching offline CI checks (`check_hygiene.py`, `privacy_check.py`, KB checks, `scripts/ops` unit tests, agent-readiness/llms checks, `node --test`, and `Check-PsHelpParity.ps1` when `.ps1` files changed), and checks the `kb-capture` rule locally.
3. **Satisfy `kb-capture` (Decision 0011) before opening the PR.**
   - If code or workflow files changed, either update the relevant page under `docs/knowledge/` or include a `No KB entry: <reason>` line in the PR body (the `no-kb` label is optional; in sibling repos without a KB, include `KB: <link>`).
   - Never open a PR without one of those three.
4. **Author and lint PR title and body safely.** On Windows PowerShell 5.1, never pass backtick-heavy text in double-quoted strings (`"..."` or `@"..."@`), and avoid `Set-Content -Encoding utf8` (which writes a UTF-8 BOM). Write no-BOM UTF-8 temp files using a single-quoted here-string (`@' ... '@`) and `[System.IO.File]::WriteAllText(..., [System.Text.UTF8Encoding]::new($false))`, keeping PR titles and bodies pure ASCII (use `--` or `:` instead of em dashes or smart quotes so publish-hygiene passes on the first try), then lint them offline before calling `gh pr create`:

   ```powershell
   $titleFile = Join-Path $env:TEMP "avd-ops-pr-title.txt"
   $bodyFile = Join-Path $env:TEMP "avd-ops-pr-body.md"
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
   py -3 .claude/skills/avd-ops-pr-ship/scripts/pr_preflight.py --skip-tests --pr-title-file $titleFile --pr-body-file $bodyFile
   ```

   Check the diff and push the branch, then open the PR with `--body-file`:

   ```powershell
   gh pr create --title (Get-Content -LiteralPath $titleFile -Raw) --body-file $bodyFile
   ```

   If `pr_preflight.py` (`reviewGate.request_copilot_review`) or `py -3 scripts/ops/pr_review_gate.py classify --root . --base origin/main` returned `true` on `avd-ops/avd-ops`, request an advisory `@copilot` review (non-fatal, public-repo-only, skips drafts/bots/duplicates):

   ```powershell
   py -3 scripts/ops/pr_review_gate.py request --pr <PR_NUMBER> --repo avd-ops/avd-ops
   ```

5. **Watch CI and triage advisory review threads in one pass.** Do not poll `gh pr checks` across separate turns. Use the bounded `triage --watch-checks` wrapper (or `gh pr checks <PR_NUMBER> --watch --interval 10` when no `@copilot` review is pending):

   ```powershell
   py -3 scripts/ops/pr_review_gate.py triage --pr <PR_NUMBER> --repo avd-ops/avd-ops --watch-checks
   ```

   Report `mergeStateStatus`, required-checks summary, and unresolved review threads (`Important` / `Unclassified` / `Nit`) independently—never waive deterministic CI failures behind advisory review output, and never assume `BLOCKED` comes solely from open review threads.

   Verify every advisory review claim against live CI checks and source code before editing (Copilot can emit false positives such as `<workflow> / <job>` names for standalone workflows). For valid findings, push the fix and resolve the thread; for confirmed false positives under `required_review_thread_resolution: true`, reply with concrete evidence and resolve via GraphQL `addPullRequestReviewThreadReply` + `resolveReviewThread`. Note that personal GitHub Copilot auto-review settings can trigger reviews even when `pr_review_gate.py request` is skipped.

   PRs touching `scripts/deploy/FederalAvdDeploy.psm1`, `scripts/deploy/probe-contract.json`, `site/deploy/*.json`, `tests/deploy/fixtures/deploy-checkpoint.valid.json`, `tests/azure-double/**`, or `.github/workflows/azure-double-spike.yml` automatically run the advisory `Azure Double Spike` wire check alongside `deploy-pester`.

   If a check fails, inspect logs once with `gh run view <RUN_ID> --log-failed`, fix locally, re-run `pr_preflight.py --fix`, commit, and push.

   If concurrent merges to `main` conflict in generated outputs (`site/blog/feed.xml`, `site/blog/index.html`, `site/docs/*`, `site/sitemap.xml`, `llms.txt`), run `git merge --no-commit --no-ff origin/main`, resolve generated conflicts with `git checkout --theirs -- <generated>` (merging source files normally), re-run `pr_preflight.py --fix` to regenerate cleanly, commit, push, and verify `gh pr view <PR_NUMBER> --json mergeable,mergeStateStatus` reports `CLEAN` after `gh pr checks <PR_NUMBER> --watch --interval 10`.
6. **Stop for owner review.** Report the PR URL, exact verification commands and results, and any owner-only follow-ups (merge, tag push, or worktree cleanup). Never merge the PR or enable auto-merge yourself.
