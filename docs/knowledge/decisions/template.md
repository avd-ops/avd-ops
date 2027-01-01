---
# MADR 4 front matter. status: accepted (owner-approved PR; merge = acceptance) | proposed (unattended/external/parked) | rejected | deprecated | superseded by NNNN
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

## Prior Art and Upstream Validation

Checked official vendor repositories, live protocol/spec versions, and OSS licenses on YYYY-MM-DD before drafting options.

| Source / Repo | License | Checked / Spec | Verdict | Impact on Design |
| :--- | :--- | :--- | :--- | :--- |
| `org/repo` | MIT / Apache-2.0 / Excluded | YYYY-MM-DD | Adopt / Interop / Borrow Pattern / Watch / Exclude | One-line impact |

- **Why build:** One sentence naming the specific gap no active permissive upstream covers.
- **Re-check trigger:** Condition that invalidates this verdict (upstream GA, spec revision, or >30d + scope pivot).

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
