# Build Dependency Map and Offline CI Gates

Quick reference for `.claude/skills/avd-ops-pr-ship/scripts/pr_preflight.py`. When editing source files in `avd-ops`, run generators in the topological order shown below so downstream `--check` gates pass on the first try.

## Source-to-Generator Matrix

| Changed source path | Ordered rebuild commands |
|---|---|
| `docs/knowledge/**`, `scripts/kb/build.py` | `scripts/kb/build.py` -> `scripts/site/build-docs.mjs` -> `scripts/site/build-agent-readiness.mjs` -> `scripts/site/build-llms.mjs` |
| `scripts/site/build-docs.mjs` | `scripts/site/build-docs.mjs` -> `scripts/site/build-agent-readiness.mjs` -> `scripts/site/build-llms.mjs` |
| `docs/blog/**`, `scripts/site/build-blog.mjs` | `scripts/site/build-blog.mjs` -> `scripts/site/build-agent-readiness.mjs` |
| `credits.json`, `scripts/site/build-credits.mjs` | `scripts/site/build-credits.mjs` -> `scripts/site/apply-shell.mjs` |
| `scripts/site/shell.mjs` | `scripts/site/apply-shell.mjs` -> `scripts/site/build-docs.mjs` -> `scripts/site/build-blog.mjs` -> `scripts/site/build-releases.mjs` -> `scripts/site/build-roadmap.mjs` -> `scripts/site/build-agent-readiness.mjs` -> `scripts/site/build-llms.mjs` |
| `platform-release.json`, `site/data/releases.json`, `scripts/site/build-releases.mjs` | `scripts/site/build-releases.mjs` -> `scripts/site/build-agent-readiness.mjs` |
| `roadmap.json`, `scripts/site/build-roadmap.mjs` | `scripts/site/build-roadmap.mjs` -> `scripts/site/build-agent-readiness.mjs` |
| `repos.json` | `scripts/site/build-docs.mjs` -> `scripts/site/build-releases.mjs` -> `scripts/site/build-agent-readiness.mjs` -> `scripts/site/build-llms.mjs` |
| `site/assets/**`, `scripts/site/design-manifest.mjs` | `scripts/site/design-manifest.mjs` -> `scripts/site/build-kit.mjs` |
| `scripts/site/build-kit.mjs` | `scripts/site/build-kit.mjs` |
| `scripts/site/build-agent-readiness.mjs` | `scripts/site/build-agent-readiness.mjs` |
| `brand/**`, `scripts/site/brand_lockups.py` | `scripts/site/brand_lockups.py` |
| `llms.txt`, `scripts/site/build-llms.mjs` | `scripts/site/build-llms.mjs` |
| `workers/app-router/**` | `node --test workers/app-router/test/router.test.mjs` (test only) |

Note: `build-blog.mjs` and `build-releases.mjs` import `marked` from `node_modules/`. Run `npm ci` once per checkout or worktree.

## Offline CI Gate Mapping

| GitHub workflow | What CI checks | Local command |
|---|---|---|
| `ci.yml` | Agent-readiness, `llms.txt`, routes, site and app-router tests | `node scripts/site/build-agent-readiness.mjs --check`, `node scripts/site/build-llms.mjs --check`, `node scripts/site/check-llms-route.mjs`, `node --test "tests/*.test.mjs"`, `node --test workers/app-router/test/router.test.mjs` |
| `kb-validate.yml` | KB schemas, MADR, links, leak patterns, generated KB sync, KB tests | `python3 scripts/kb/build.py --check`, `python3 scripts/kb/validate.py`, `python3 -m unittest discover -s scripts/kb` |
| `kb-capture.yml` | Code changes include a `docs/knowledge/` change or `No KB entry: <reason>` | `python3 scripts/kb/capture_check.py pr --root . --base origin/main` |
| `hygiene.yml` | Strict UTF-8, mojibake, bidi/invisible chars, prompt-injection comments, PR text, PS help parity, notices | `python3 scripts/ops/check_hygiene.py --root .`, `pwsh -NoProfile -File scripts/ops/Check-PsHelpParity.ps1 -Root .` |
| `privacy.yml` | Public repo has no private layer (`notes/`, `outbox/`, `hub.toml`) | `python3 scripts/privacy_check.py --ci --private false --template false` |
| `release-train.yml` | `scripts/ops` unit tests and monthly Patch Tuesday + 7d audit | `python3 -m unittest discover -s scripts/ops` |

## Windows PowerShell 5.1 Conventions

- Use `py -3` instead of `python3` if `python3` is not mapped to Python 3.
- Chain commands with `;` and check `$LASTEXITCODE` (never `&&` or `||`).
- Use single-quoted here-strings (`@' ... '@`) or `--body-file` for `gh pr create` and `gh pr edit` so backticks are never eaten as PowerShell escape sequences.
- Assign subexpressions before Git `..` ranges (`$base = (git merge-base HEAD origin/main).Trim(); git diff --name-only "$base..origin/main"`) because PowerShell 5.1 tokenizes `(...)..ref` separately.
- For `tests/site.test.mjs` safety: never embed `repos.json` `banned` strings anywhere in tracked or untracked text files, including unit-test fixtures.
