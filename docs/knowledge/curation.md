---
title: "Keeping the knowledge base current"
summary: "How the KB stays current: the weekly digest, the prior-art check, the feedback loop, the freshness check and family alignment"
topic: curation
status: verified
last_reviewed: 2026-12-22
---

# Keeping the knowledge base current

Four tools keep the KB current without spending time (or LLM tokens) rediscovering things. Two
bring new information in (the weekly digest and the prior-art check), and two check that what's
already here still holds (the feedback loop and the monthly freshness check). A fifth part keeps
this KB aligned with its siblings, and a sixth keeps it pointed at the upstream sources it builds on.

## Weekly digest (`kb-curator`)

[`.github/workflows/kb-curator.yml`](../../.github/workflows/kb-curator.yml) runs every Monday.
It reads [sources.toml](sources.toml), collects anything new from the last 8 days and opens an
issue labelled **kb-digest** with a checklist grouped by source. Each source names the KB page its
findings belong on. Items whose URL is already linked from the KB are left out. If nothing is new,
no issue is opened.

Watched today:

- Sibling KBs' decisions and other changes (see [Staying aligned](#staying-aligned-with-the-family)); `avd-ops` is now the `reference` hub that owns the shared KB machinery after `nickprignano/2ndbrain` was archived

Blog and newsletter feeds come next. Each one is added only once a curator run shows it works, and
people are chosen with the method in [experts.md](experts.md).

Working a digest: tick the items worth adding (a `→ docs/knowledge/<page>.md` at the end of an
item's line sends it to another page than its source's), then label the issue **kb-accepted**.
[kb-feedback](#feedback-loop-kb-feedback) adds each ticked item to its page under "From the
digest", marked unverified (a verified page goes back to partial), and opens a pull request that
closes the digest. Before merging, turn
each link into what matters (facts, versions, fixes; not a link dump) with a primary source, and
drop its marker. Or write it up by hand in your own PR with `Closes #<digest>`.

A new digest closes the older open ones nobody ticked anything in or commented on, with a link to
the new one, so unworked digests don't pile up. A digest with ticks stays open until it's accepted
or closed by hand. Commit sources leave out merge commits and dependency bumps. A feed or API that
answers 5xx gets one retry after a short wait before it counts as failed for that run.

To watch something else, add a `[[source]]` table to [sources.toml](sources.toml). Supported
kinds: `github_releases`, `github_commits` (optionally limited to one `path`), `github_issues`,
`github_org_repos`, `github_user_repos`, `github_search`, `feed`
(RSS/Atom, with optional `keywords`) and `zendesk`. Run it locally with:

```bash
GITHUB_TOKEN=$(gh auth token) python3 scripts/kb/curate.py --since-days 30
```

A source that fails (rate limit, site down) is listed at the bottom of the digest and doesn't
stop the others.

## Prior-art check (`kb-prior-art`)

Before building something new, check whether it's already solved:

```bash
GITHUB_TOKEN=$(gh auth token) python3 scripts/kb/prior_art.py "prompt caching"
```

or run **Actions > kb-prior-art** with the topic. It searches, in order: this KB, each sibling KB
in [family.yaml](family.yaml), GitHub repositories, Python and TypeScript code, and issues and pull
requests. If something useful turns up, record it on the relevant topic page, so the next person
doesn't search again.

The digest and prior-art scripts use only the Python standard library (3.11+).

## Feedback loop (`kb-feedback`)

Real results flow back into the KB through three issue forms, and the weekly digest:

- **Knowledge base feedback:** what worked, broke, went out of date or is missing, for one page
  (label `kb-feedback`).
- **Known error:** an error, its cause and fix, for the [troubleshooting catalog](troubleshooting/README.md)
  (label `kb-known-error`).
- **Suggest an expert to follow:** a nomination for the [experts study](experts.md) (label `kb-source`).
- **A weekly digest** with ticked items (label `kb-digest`, see [above](#weekly-digest-kb-curator)).

Each form has a required public-safe tick box. A maintainer reviews the issue and, if it's useful
and public-safe, labels it **kb-accepted**.
[`.github/workflows/kb-feedback.yml`](../../.github/workflows/kb-feedback.yml) then appends it to
[field-reports.yaml](field-reports.yaml), [known-errors.yaml](troubleshooting/known-errors.yaml) or
[experts.yaml](experts.yaml), regenerates and validates the KB, and opens a pull request that closes
the issue. If the form is incomplete or fails validation, the workflow comments on the issue instead.

The label is the safety gate: issue text from anyone is only parsed as data, never executed, the PR
still goes through review, and gitleaks and the KB checks run on it. Two one-time settings matter:

- Run **Actions > kb-freshness** once so the `kb-*` labels exist (issue forms only apply labels
  that already exist).
- Turn on **Settings > Actions > General > Allow GitHub Actions to create and approve pull
  requests**. Without it, the workflow pushes the branch and asks you to open the PR.

Pull requests opened by the workflow's own token don't start other workflows. The job runs the KB
checks itself; close and reopen the PR to run the full CI before merging.

## Freshness check (`kb-freshness`)

[`.github/workflows/kb-freshness.yml`](../../.github/workflows/kb-freshness.yml) runs on the 1st
of each month and keeps one open issue labelled **kb-freshness** listing:

- pages reported broken or outdated in field reports that aren't marked `resolved` yet
- pages whose `last_reviewed` is more than 90 days old (pages with status `plan` are skipped)
- pages with status `unverified` or `partial`, with the number of claims still marked *unverified*
- known errors whose fix is still unverified
- experts due for re-scoring, with each tracked expert's digest yield (counted only over digests
  opened since the expert was last scored, so a new KB or a new expert isn't flagged before any
  digest could list them)
- sibling KBs on a different family format version, or whose `family.yaml` can't be read

When the check comes back clean it closes the open issue instead of leaving it for next month.
Work it by re-checking each item against a primary source or a real run, then updating the page's
text, `last_reviewed` and `status`. Run it locally with `python3 scripts/kb/freshness.py --family`.

## Staying aligned with the family

[family.yaml](family.yaml) lists every KB in the family, this one included (`self: true`): its
repo, KB path, role, focus, what it's the source of truth for (`owns`) and the family format version.
A sibling without a `repo` isn't linked yet. `build.py` turns the file into the
"Related knowledge bases" table in the [KB README](README.md#related-knowledge-bases) and a section
in `llms.txt`. The schema and the family code in `scripts/kb/` are the same in every KB.

- **Watch each other.** Each set-up sibling gets two `github_commits` sources in
  [sources.toml](sources.toml): one with `path` set to its decisions folder, and one with `path` set
  to its KB folder. `validate.py` fails if either is missing for a sibling with a `repo`. A private sibling can't be read with
  the built-in token; its sources stay in and start working once the repo is public.
- **Link instead of copying.** When a fact belongs to a sibling's topic, link to their page. When we
  learn something they need, open an issue or PR on their repo with the evidence. If two KBs
  disagree, the one closer to the topic is the source of truth, and the other links to it.
- **Share the format, not the content.** The schemas, scripts, checks, workflows and guardrails stay
  the same in every KB. To change them, write a proposed decision titled "Family format: ..." in
  one KB, open the same change in the others, and bump `format_version` in every `family.yaml` once
  all of them have merged. The freshness check flags a sibling whose version differs.
- **Cross-project decisions.** A decision that affects more than one project is recorded in each
  affected KB, and each copy says "Also recorded in ..." with links.

## Upstream: link out, check against, give back

This KB is not a second copy of anyone's documentation. Vendor docs and product or SDK repos are
upstream, the sources of truth for what a product is documented to do; the rules are in the
[family spec](../2ndbrain/SPEC.md#5-upstream-sources), section 5. The upstream set is the docs
sites this KB's topics build on plus the repos watched in [sources.toml](sources.toml).

- **Link out.** A topic page links the upstream page each fact builds on and adds only what
  upstream doesn't say. Upstream wins on what a product is documented to do; a real run wins on
  what it did, and when they disagree the page keeps both links and the gap becomes an upstream ask.
- **Check against it.** When the weekly digest shows an upstream change that touches a page,
  re-check the page and update `last_reviewed`. A page is `verified` only when its claims about
  documented behavior link the source they were checked against. Format version 2 proposes an
  `upstream:` front matter list that the monthly freshness check compares with each source's own
  last-changed date.
- **Give back.** When a run shows a gap or a docs error, add an entry to the KB's `upstream.yaml`,
  draft the text for review in a PR, and have a person file it under their own account and record
  the link. No agent opens an issue or PR outside the family's own repos, and nothing from a real
  account or the private layer goes upstream.

## Capture check (`kb-capture`)

Code that changes without a KB entry loses what was learned, so two checks ask for one
(family decision 0011, in the [family spec](../2ndbrain/SPEC.md#3-keeping-a-kb-current)). Both use only git and
[`scripts/kb/capture_check.py`](../../scripts/kb/capture_check.py):

- **Session-end hook.** [`.claude/settings.json`](../../.claude/settings.json) (Claude Code) and [`.github/hooks/avd-ops.json`](../../.github/hooks/avd-ops.json) (GitHub Copilot) run it when a
  session ends (`capture_check.py` accepts both `session_id` and `sessionId`). If files outside `docs/knowledge/` changed and nothing inside it did, it asks once
  for the lesson, or for one line saying why there's none. `capture_hook` in [kb.toml](kb.toml)
  sets it to `block`, `warn` (a reminder only) or `off`.
- **PR check.** [`.github/workflows/kb-capture.yml`](../../.github/workflows/kb-capture.yml) calls
  the centralized [`.github/workflows/reusable-kb-capture.yml`](../../.github/workflows/reusable-kb-capture.yml)
  workflow (decision 0046) and fails a pull request that changes code without changing
  `docs/knowledge/`, unless its body has a `No KB entry: <reason>` line (the `no-kb` label is
  optional). Requiring both a manual `no-kb` label and the body line caused routine CI failures on
  PRs that already included `No KB entry:`, so the body line alone now satisfies the bypass; if it
  still fails, the error prints the exact `gh pr edit` command. `scripts/family-check.mjs` flags
  active sibling repos that still carry a legacy copy instead of a SHA-pinned caller. It reruns
  when the label or body changes. PRs from the family's automation are exempt.
- **A repo without its own KB** puts `capture_hook` and `kb_repos` in `.claude/kb-capture.toml`
  and passes with a `KB: <link>` line to the lesson in one of those KB repos.

Paths in `capture_ignore` (`site/**` and `sbom.spdx.json` in [`kb.toml`](kb.toml), plus
`llms.txt` and lockfiles by default) don't count as code.

## Checks on every change (`kb-validate`)

[`.github/workflows/kb-validate.yml`](../../.github/workflows/kb-validate.yml) runs on pull
requests that touch the KB. It runs `validate.py` (front matter and YAML against the
[schemas](schema/page.schema.json), MADR sections, duplicate ids, KB paths the data references,
links and anchors, email and public-IP patterns, and the family checks), checks the generated
tables and `llms.txt` are up to date (`build.py --check`), and runs the KB scripts' unit tests.
Secrets are caught by gitleaks in [`secrets.yml`](../../.github/workflows/secrets.yml), on every PR.

For published site artifacts, [`tests/site.test.mjs`](../../tests/site.test.mjs) scans all text
files under `site/` (`.html`, `.css`, `.js`, `.json`, `.txt`) rather than only HTML pages—non-HTML
outputs like `site/llms.txt` (generated from [family.yaml](family.yaml)) otherwise bypass HTML-only
checks. Third-party vendor and product references are gated with word boundaries against an explicit
`APPROVED_NAMES` allowlist covering upstream sources of truth, adopted OSS tools in
[`credits.json`](../../credits.json), and approved toolset or BYO vendors.

When adding generated site pages or automated digests (such as [`scripts/site/build-blog.mjs`](../../scripts/site/build-blog.mjs) and [`scripts/site/draft-blog.mjs`](../../scripts/site/draft-blog.mjs)):

- **Keep npm-dependent builders out of `pages.yml`.** [`.github/workflows/pages.yml`](../../.github/workflows/pages.yml) deploys `site/` without running `npm ci`, so scripts that import packages like `marked` belong in PR builds and `--check` tests rather than the Pages deploy job.
- **Escape generated YAML frontmatter with `JSON.stringify`.** Replacing quotes with `\"` alone triggers CodeQL's incomplete string escaping alert because backslashes are left unescaped; `JSON.stringify` produces a valid, escaped double-quoted YAML scalar.
- **Use synthetic placeholders in sanitizer tests.** [`tests/site.test.mjs`](../../tests/site.test.mjs) scans all tracked and untracked text files (including `tests/*.test.mjs`) for `repos.json` banned terms, so sanitizer unit tests must never embed literal banned strings.
- **Credit writers, reviewers, and helpers in blog front matter.** Supported flat fields are `writtenBy` (string or array), `writtenRole`, `author`, `authorUrl`, `role` (or `reviewedRole`), `assistedBy` (array), and `byline` (full override). Stories default to `Gemini` researching and writing with `Nick Prignano` proposing, editing, and reviewing; automated digests default to `avd-ops auto-blog` with `Nick Prignano` reviewing. Bylines render in the post header and Atom feed `<author>` elements only.
- **Keep automated digest windows contiguous.** `scripts/site/draft-blog.mjs` derives its default start date as the day after the latest published digest in `docs/blog/` through yesterday UTC (falling back to 7 days only when none exist), and [`.github/workflows/blog-digest.yml`](../../.github/workflows/blog-digest.yml) delegates default range calculation to the script. `tests/blog.test.mjs` enforces non-overlapping weekly digests and strict contiguity from `2026-11-19` onward so delayed or missed runs never create gaps or duplicate days.

## Maintainer workflow skills

Recurring release-cadence and PR workflows are packaged under `.claude/skills/` (using the `SKILL.md` + `references/` + stdlib-only `scripts/` layout inspired by MIT-licensed `Azure/FederalAVD`), registered for Antigravity discovery through [`.agents/skills.json`](../../.agents/skills.json), and natively discovered by GitHub Copilot so Claude Code, Antigravity, and Copilot share one source of truth:

- **`avd-ops-pr-ship`** (`pr_preflight.py`): detects changed files against `origin/main`, runs required generators in topological order (`kb/build.py` -> `build-docs.mjs` -> `build-agent-readiness.mjs` -> `build-llms.mjs`), executes matching offline CI checks, and validates PR text hygiene and `kb-capture` before opening a PR.
- **`avd-ops-release-train`** (`release_preflight.py`): inspects `CHANGELOG.md`, `Makefile` pins, and specialized repo gates (ADR 0029), and emits owner-only `git tag`/`git push` commands without pushing tags itself.
- **`avd-ops-family-sync`** (`audit_family_pins.py`): audits 40-char SHA pins and matching `tools-ref` inputs on centralized reusable workflows (ADR 0046), L0 `PINS.json`/`*.lock.json` lag via `pin_graph.py`, and `Makefile` vs `platform-release.json` drift.
- **`avd-ops-org-cadence`** (`cadence_snapshot.py`): combines local sibling checkout health with optional online `org_sweep.py` scorecards, tracking-issue triage, batched multi-PR checks, weekly blog digest steps, and safe `--ff-only` post-merge syncs.
- **`avd-ops-wsl-runner`** (`runner_doctor.py`): diagnoses and hardens private-repo-only WSL2 self-hosted GitHub Actions runners (enforcing the private-repo boundary, detecting Windows Admin Protection distro-visibility warnings, checking `systemd` / `_work/` disk / toolchains, and switching `AVD_RUNNER`).
- **`avd-ops-gh-governance`** (`gh_org_audit.py`): audits Dependabot/SBOM sync, unpinned actions, macOS PR runner burn, repo settings, branch/`v*` tag rulesets (ADR 0029), required labels, API rate limits, and Windows PowerShell 5.1 safe `gh` CLI patterns.
- **`avd-ops-blog-fact-check`**: pre-publish fact-checking (API specs vs. provider pins, Learn contradiction pairs, sovereign-cloud boundaries, SHA-pinned upstream inventories, `lifecycle.json` and `avd-assess` parity), multi-model review triage ledgers, series-wide sweeps, PR splitting, and the 3-tier post-publication corrections policy for `docs/blog/`.

Tests in [`scripts/ops/test_workflow_skills.py`](../../scripts/ops/test_workflow_skills.py) verify skill frontmatter, relative links, topological rebuild plans, workflow pin checks, and local checkout inspection using synthetic fixtures.

## GitHub Copilot integration

GitHub Copilot uses native repo-wide and scoped instructions, custom agents, prompts, hooks, and setup steps alongside the shared `.claude/skills/` library.

- **Instructions:** [`.github/copilot-instructions.md`](../../.github/copilot-instructions.md) provides repository-wide guardrails and validation commands, while `.github/instructions/*.instructions.md` scopes rules to `docs/knowledge/` and `docs/blog/`, `site/` and assets, `.github/workflows/` and scripts, and advisory-only code review (`excludeAgent: "coding-agent"`).
- **Custom agents and prompts:** `.github/agents/` defines `avd-ops-reviewer` (strictly read-only `["read", "search"]`), `avd-ops-kb-curator`, and `avd-ops-family-ops`; `.github/prompts/` adds `/pr-ship`, `/review-pr`, and `/kb-entry`.
- **Environment setup:** [`.github/workflows/copilot-setup-steps.yml`](../../.github/workflows/copilot-setup-steps.yml) pre-installs Node.js 22 (`npm ci`) and Python 3.12 (`scripts/kb/requirements.txt`) using SHA-pinned actions and `contents: read` so Copilot Coding Agent can run offline checks cleanly.
- **Lifecycle hooks:** [`.github/hooks/avd-ops.json`](../../.github/hooks/avd-ops.json) mirrors `.claude/settings.json` with cross-platform `bash` and `powershell` commands for `sessionStart` (`handoffs.py session-start`) and `sessionEnd` (`capture_check.py hook`).
- **Verification:** `CopilotIntegrationTests` in [`scripts/ops/test_workflow_skills.py`](../../scripts/ops/test_workflow_skills.py) checks frontmatter, read-only reviewer tool restrictions, hook schema and script paths, `copilot-setup-steps.yml` static hardening, and `pr_preflight.py` trigger detection.
