---
name: pr-ship
description: "Regenerate, validate offline CI checks, verify kb-capture, and prepare a PR in avd-ops."
agent: agent
argument-hint: "[base ref or PR number]"
---

Follow `.claude/skills/avd-ops-pr-ship/SKILL.md` for target: $input

1. Check branch and worktree status (`git status -sb`). Never commit on `main`.
2. Run `python3 .claude/skills/avd-ops-pr-ship/scripts/pr_preflight.py --fix` (use `py -3` on Windows) to run required generators in topological order and execute matching offline CI checks.
3. Verify `kb-capture` compliance (Decision 0011): update the relevant page under `docs/knowledge/` or include a `No KB entry: <reason>` line in the PR body.
4. Lint the draft PR title and body offline with `pr_preflight.py --skip-tests --pr-title-file ... --pr-body-file ...` before opening the PR (on Windows PowerShell 5.1, use single-quoted here-strings `@' ... '@` and `--body-file`).
5. Report exact verification results and stop for owner review—never merge or enable auto-merge.
