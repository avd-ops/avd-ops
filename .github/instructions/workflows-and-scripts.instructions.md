---
applyTo: ".github/workflows/**,scripts/**,tests/**"
---

# Workflows, Scripts, and Tests Rules

- **GitHub Actions hardening (ADR 0046, `gh_org_audit.py`):**
  - Pin every third-party action and reusable workflow caller to a full 40-character commit SHA with a trailing `# vX.Y.Z` comment (local `./` callers in `avd-ops` stay local).
  - Declare minimal explicit `permissions:` (`permissions: {}` at top level and `contents: read` on jobs unless more is strictly required).
  - Set `persist-credentials: false` on `actions/checkout` unless the job explicitly pushes.
  - Gate `macos-latest` jobs to `workflow_dispatch` or release tag pushes (`startsWith(github.ref, 'refs/tags/')`), never routine PRs.
  - Do not introduce `pull_request_target` without an explicit `dependabot[bot]` actor guard or base-branch-only safe script pattern.
- **Portable stdlib-only Python (Guardrail 6):** Helpers under `scripts/kb/`, `scripts/ops/`, and `.claude/skills/*/scripts/` must use only the Python standard library and run cleanly on both Linux/Cloud Shell (`python3`) and Windows (`py -3`). (Only `scripts/kb/validate.py` and `build.py` may use `scripts/kb/requirements.txt`.)
- **PowerShell help parity:** Any `.ps1` entry point must pass `scripts/ops/Check-PsHelpParity.ps1` (AST parse, header blank line, and `Get-Help -Full` `.PARAMETER` parity).
- **No banned names in tests:** `tests/site.test.mjs` scans every tracked and untracked text file, including `tests/*.test.mjs` and `scripts/**`. Always use synthetic placeholders instead of literal `repos.json` `banned` strings.
- **SBOM and verification:** After workflow or manifest changes, run `python3 scripts/ops/sbom.py --check`, `python3 -m unittest discover -s scripts/ops`, and `python3 -m unittest discover -s scripts/kb` (or `py -3` on Windows). Remember `sbom.py --check` warns on GitHub Actions-only drift and fails closed on missing `sbom.spdx.json` or runtime/IaC manifest drift (ADR 0056).
