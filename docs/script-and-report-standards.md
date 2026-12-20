# Script, Encoding, Help, and Report Standards

> Community research project. Use at your own risk. No warranty. Personal project, not for production, as is, not affiliated with the author's employer, Liquidware, ServiceNow or Microsoft.

Single source of truth for PowerShell entry-point scripts, tracked text file encoding, generated human-readable reports, and reusable hygiene CI across active `avd-ops` repositories ([Decision 0046](knowledge/decisions/0046-centralized-script-and-report-guardrails.md)).

Per the **Centralize-First Rule**, any hygiene rule, encoding/help/AST guard, report convention, or CI check that applies to two or more repositories in [`repos.json`](../repos.json) lives once in `avd-ops` and is enforced through `.github/workflows/reusable-hygiene.yml` and `scripts/family-check.mjs`—never copy-pasted as repo-local guard tests.

---

## 1. Strict UTF-8 (no mojibake)

Every tracked text file across the repository MUST:

- Decode cleanly as strict UTF-8 (invalid byte sequences fail CI).
- Contain zero Windows-1252 double-encoded UTF-8 mojibake sequences (em-dash, en-dash, right single quote, left double quote, bullet, ellipsis, middle dot, and NBSP).

**Enforced extensions:** `.md`, `.ps1`, `.psm1`, `.psd1`, `.json`, `.js`, `.mjs`, `.html`, `.css`, `.yml`, `.yaml`, `.py`, `.bicep`, `.bicepparam`. Binary files containing NUL bytes (`\x00`) are skipped.

Checkers construct mojibake markers from Unicode code points (`\uXXXX` / `String.fromCharCode`) so they never match their own source code.

---

## 2. Comment-based help parity (`Get-Help -Full`)

Every user-facing PowerShell entry-point script MUST satisfy all five checks:

1. **Zero AST parse errors** under `[System.Management.Automation.Language.Parser]::ParseFile`.
2. **Blank-line separation before `<# ... #>`:** leave at least one blank line between any leading `#` notice or `#requires` line and the opening `<#` block. Without a blank line, PowerShell's help engine ignores the comment-based help block and `Get-Help` falls back to raw syntax.
3. **Non-empty `.SYNOPSIS`:** must be present and must not be PowerShell's fallback syntax string.
4. **Complete `.PARAMETER` coverage:** every parameter declared in the script's top-level `param(...)` block has a matching `.PARAMETER <Name>` entry with a non-empty description.
5. **Zero orphaned `.PARAMETER` entries:** every `.PARAMETER <Name>` in the script header matches a real parameter in `param(...)`.

---

## 3. Standard report provenance footer and empty-section rendering

Every generated human-readable report (`summary.md`, `summary.html`, `-StatusReport`, and similar operator-facing outputs) MUST end with a structured provenance footer containing:

- Script version or commit SHA
- Start UTC and end UTC timestamps (ISO-8601 `Z`)
- Elapsed duration
- PowerShell edition and version (`$PSVersionTable.PSEdition` / `$PSVersionTable.PSVersion`)
- Execution host (`CloudShell` vs `Local`)
- Key module versions (for example, `Az.*` summary)
- Warning count
- Explicit `Report Complete` trailer line at the end of the report

When a dataset has zero matching items, render clear empty-state copy (for example, *"No items found in scope."*) rather than an empty or broken table.

---

## 4. Opt-in `-Log` transcript hygiene

Scripts that support execution transcripts expose an opt-in `-Log` switch that:

- Writes the PowerShell transcript **inside `-OutputPath`** (never in the script directory or repository root).
- Calls `Stop-Transcript` inside a `finally` block so transcripts close cleanly on normal exit, error, or cancellation.
- Never prints secrets, tokens, or raw credentials into the transcript.

---

## 5. Graceful degradation and synthetic redacted sample outputs

- **Partial-RBAC and missing-module degradation:** Missing optional modules, partial RBAC (for example, `Reader` without `Desktop Virtualization Reader`), or unconsented Microsoft Graph planes MUST emit explicit `SKIP` or `unknown` rows with clear remediation guidance—zero unhandled red-wall console errors.
- **Committed synthetic redacted samples:** User-facing reporters commit 100% synthetic, redacted sample outputs (for example, `examples/sample-summary.html` and `examples/sample-status-report.html`) checked by leak guards so reviewers can inspect rendered layout and print-to-PDF behavior without touching a live subscription.

---

## Centralized Enforcement (`reusable-hygiene.yml`)

Repositories consume the checks once via a thin `.github/workflows/hygiene.yml` caller pinned to a full 40-character commit SHA of `avd-ops/avd-ops` (kept fresh weekly by Dependabot `github-actions` updates). No Pester or PSGallery install is required in CI.

### Caller template

```yaml
name: hygiene

# Cross-repo encoding, PowerShell help parity, and report checks via avd-ops (ADR 0046).
on:
  pull_request:
  push:
    branches: [main]
  workflow_dispatch:

permissions: {}

jobs:
  hygiene:
    uses: avd-ops/avd-ops/.github/workflows/reusable-hygiene.yml@<40-char-sha> # main
    permissions:
      contents: read
    with:
      check-encoding: true
      check-ps-help: true
```

### Inputs

| Input | Type | Default | Purpose |
|---|---|---|---|
| `check-encoding` | boolean | `true` | Run strict UTF-8 and Windows-1252 mojibake scan (`scripts/ops/check_hygiene.py`). |
| `check-ps-help` | boolean | `true` | Run AST parse, header blank-line, and `Get-Help -Full` `.PARAMETER` parity check (`scripts/ops/Check-PsHelpParity.ps1`). |
| `ps-entry-points` | string | `''` | Comma- or newline-separated relative paths or globs. Empty auto-discovers top-level `*.ps1` (excluding `*.Tests.ps1`). |
| `ps-exclude` | string | `''` | Comma- or newline-separated filenames or relative paths to exclude from PowerShell help parity checks. |
| `report-files` | string | `''` | Optional comma- or newline-separated report paths or globs checked for `Report Complete`, UTC timestamp, and provenance fields. |
| `notice-files` | string | `''` | Optional comma- or newline-separated paths or globs checked for the community research notice. |
| `skip-paths` | string | `''` | Optional comma- or newline-separated relative path prefixes to skip in encoding/mojibake scans. |
| `tools-ref` | string | `'main'` | Optional `avd-ops/avd-ops` ref used to sparse-checkout `scripts/ops/` checkers when not present locally. |

### Local verification commands

Run from the root of `avd-ops` (or any repo after copying/checking out the scripts):

```powershell
python3 scripts/ops/check_hygiene.py --root .
pwsh -NoProfile -File scripts/ops/Check-PsHelpParity.ps1 -Root .
```

On Windows, substitute `py -3` if `python3` is not mapped.

### Weekly family drift sweep

`scripts/family-check.mjs` (run weekly by `.github/workflows/family.yml`) checks every repository in `repos.json` for strict UTF-8 and Windows-1252 mojibake, and verifies every active repository (`maturity != "parked"`) calls a 40-character SHA-pinned `avd-ops/avd-ops/.github/workflows/reusable-hygiene.yml`.
