---
# MADR 4 front matter. status: proposed | accepted | rejected | deprecated | superseded by NNNN
status: proposed
date: YYYY-MM-DD
decision-makers: [maintainers]
---

# NNNN. Short title of the problem and solution

One plain line: what was chosen. It is the page's first screen on avd-ops.dev.

## Context and Problem Statement

The problem in one sentence.

<!-- more -->

What problem or question forced a choice, in two or three sentences, ending in the question.

## Considered Options

How many options were weighed, in one line.

- Option 1
- Option 2

## Decision Outcome

Chosen option: "Option 1".

<!-- more -->

Why: (the deciding reason).

### Consequences

- Good, because ...
- Bad, because ...

## Cutover and Supersession Checklist

When superseding scripts, workflows, or repositories, complete these steps before retiring the legacy path.

- Update `lifecycle.json` (`lifecycle` state, `lifecycle_adr`, `superseded_adr`, `superseded_by`, and `superseded_paths` globs).
- Add explicit `SUPERSEDED` headers and top-of-file maintenance banners to superseded scripts, templates, and `AGENTS.md` / `CLAUDE.md`.
- Disable or switch scheduled cron workflows on maintenance repositories to `workflow_dispatch` only.
- Verify live replacement readiness (RBAC, network reachability, and end-to-end teardown/reaper proofs) before disarming or decommissioning legacy fallback schedules.

## More Information

Optional: links, review notes, when to revisit.
