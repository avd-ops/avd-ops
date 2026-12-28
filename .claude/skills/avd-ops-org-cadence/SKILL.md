---
name: avd-ops-org-cadence
description: "Run recurring daily, weekly, and monthly avd-ops operational cadence tasks in minimal turns. Use for org-wide PR and CI sweeps, batched multi-PR check watching, Dependabot and failure triage, weekly blog digest drafting, KB/handoff/release-train tracking issue triage, and post-merge local repo fast-forwarding."
argument-hint: "[sweep | blog | triage | sync]"
---

# avd-ops Org Cadence

Use this skill to bundle repetitive multi-repo checks, triage, weekly blog digest work, and post-merge sync into single-command passes.

## Modes

### 1. Org snapshot (`sweep`)

Run one unified snapshot covering local sibling checkout health, open tracking issues (`handoff`, `kb-digest`, `kb-freshness`, `org-sweep`, `release-train`), and (with `--online`) the full `org_sweep.py` PR/CI scorecard:

```powershell
# Offline local checkout status only
py -3 .claude/skills/avd-ops-org-cadence/scripts/cadence_snapshot.py --workspace ..

# Full local + GitHub PR/CI + tracking issues snapshot
py -3 .claude/skills/avd-ops-org-cadence/scripts/cadence_snapshot.py --workspace .. --online
```

- Before proposing edits or asking the owner about any repo in a plan/backlog, verify its state in `lifecycle.json`, `repos.json`, and live `isArchived` — skip archived repos automatically.

### 2. Batched PR checks and failure triage (`triage`)

Never poll `gh pr checks` one PR per turn. Use the single-command multi-PR batch snippets in [cadence schedule](./references/cadence-schedule.md). When a check fails, pull only failed logs once with `gh run view <RUN_ID> --log-failed`.

### 3. Weekly blog digest (`blog`)

1. Draft from recent org activity (defaults to last 7 days):

   ```powershell
   node scripts/site/draft-blog.mjs --since <YYYY-MM-DD> --until <YYYY-MM-DD>
   ```

2. Review and edit the generated draft under `docs/blog/` (public-safe wording, neutral vendor references per Decision 0036).
3. Rebuild and ship via `avd-ops-pr-ship`:

   ```powershell
   node scripts/site/build-blog.mjs
   py -3 .claude/skills/avd-ops-pr-ship/scripts/pr_preflight.py --fix
   ```

### 4. Owner-approved merge and local sync (`sync`)

- Merge **only** pull requests explicitly named by the owner (for example, `merge 331`). Never enable auto-merge yourself.
- After merges land, fast-forward clean local checkouts across `repos.json` in one loop (see [cadence schedule](./references/cadence-schedule.md)); skip any repo with local uncommitted edits and report it clearly.
- After squash-merging feature PRs, confirm `git -C <worktree> status -s` is empty before running `git worktree remove` (pass `--force` only if a gitignored test artifact like `testResults.xml` blocks removal), run `git worktree prune`, and delete the local merged branches.
