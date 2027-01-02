# Script, Encoding, Help, and Report Standards

> Community research project. Use at your own risk. No warranty. Built on my own time for research and learning. Not affiliated with, endorsed by or supported by my employer or Microsoft.

Single source of truth for PowerShell entry-point scripts, tracked text file encoding, generated human-readable reports, and reusable hygiene CI across active `avd-ops` repositories ([Decision 0046](knowledge/decisions/0046-centralized-script-and-report-guardrails.md)).

Per the **Centralize-First Rule**, any hygiene rule, encoding/help/AST guard, report convention, or CI check that applies to two or more repositories in [`repos.json`](../repos.json) lives once in `avd-ops` and is enforced through `.github/workflows/reusable-hygiene.yml` and `scripts/family-check.mjs`—never copy-pasted as repo-local guard tests.

---

## 1. Strict UTF-8 (no mojibake)

Every tracked text file across the repository MUST:

- Decode cleanly as strict UTF-8 (invalid byte sequences fail CI).
- Contain zero Windows-1252 or Latin-1 double-encoded UTF-8 mojibake sequences (em-dash, en-dash, right single quote, left double quote, bullet, ellipsis, middle dot, NBSP, and box-drawing characters `U+2500`–`U+257F` via `\u00e2\u201d`, `\u00e2\u2022`, `\u00e2\u0094`, and `\u00e2\u0095` prefixes).

**Enforced extensions:** `.md`, `.ps1`, `.psm1`, `.psd1`, `.json`, `.js`, `.mjs`, `.html`, `.css`, `.yml`, `.yaml`, `.py`, `.bicep`, `.bicepparam`, `.sh`, `.ts`, `.txt`, `.svg`. Any NUL byte (`\x00`) inside a tracked text file fails closed in both encoding and agent-safety scans.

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

## 6. Agent-safety and hidden-character hygiene

Tracked text files across active repositories MUST stay clean against Trojan Source, invisible character smuggling, and hidden prompt-injection comments aimed at coding agents and reviewers ([ADR 0047](knowledge/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md), [outside-agents.md](outside-agents.md)):

- **No Unicode bidirectional control characters (Trojan Source):** `U+061C`, `U+200E`, `U+200F`, `U+202A`–`U+202E`, and `U+2066`–`U+2069` fail CI.
- **No invisible, zero-width, variation-selector, or Unicode Tag smuggling characters:** `U+00AD`, `U+034F`, `U+200B`–`U+200D`, `U+2060`–`U+2064`, non-leading `U+FEFF` (a leading byte-order mark at byte 0 remains permitted for `.ps1` compatibility), `U+FFF9`–`U+FFFB`, variation selectors (`U+FE00`–`U+FE0F`, `U+E0100`–`U+E01EF`), and Unicode Tag block `U+E0000`–`U+E007F` fail CI.
- **No adversarial prompt-override directives in HTML or Markdown reference-link comments:** `<!-- ... -->` blocks and Markdown reference-link comments (`[label]: # ...` / `[label]: <> ...`) containing high-precision override, approval-bypass, secret-exfiltration, or auto-merge directives fail CI with `file:line` diagnostics. Benign markers (such as `<!-- more -->`) and normal reference links pass untouched.

Checkers construct all character sequences and regex fragments dynamically so they scan themselves cleanly with zero special-case exemptions. `reusable-hygiene.yml` executes `check_hygiene.py` and `Check-PsHelpParity.ps1` from an `avd-ops/avd-ops` checkout (`use-local-tools: false` default, with fail-closed workflow guards rejecting `use-local-tools: true` outside `avd-ops/avd-ops` or on fork PRs and restricting `tools-ref` to a 40-char lowercase commit SHA or `'main'`; callers should pin `tools-ref` to the same SHA used in `uses:`). Pattern-based comment checks intentionally focus on high-precision override directives inside HTML and Markdown reference-link comments across tracked text extensions (`.md`, `.ps1`, `.psm1`, `.psd1`, `.json`, `.js`, `.mjs`, `.html`, `.css`, `.yml`, `.yaml`, `.py`, `.bicep`, `.bicepparam`, `.sh`, `.ts`, `.txt`, `.svg`); code comments (`#`, `//`, `/* */`), visible harness/hook impersonation, worker-to-planner authority laundering, and subtle social-engineering phrasing remain covered by manual PR review ([outside-agents.md](outside-agents.md)).

---

## 7. Pull request title and body hygiene (`--check-pr-text`)

Pull request titles and bodies frequently pass through shell quoting layers (such as double-quoted Windows PowerShell strings, where backticks become escape characters like `\r`, `\t`, `\a`, `\v`, and `\f`). On `pull_request` events, `reusable-hygiene.yml` runs `check_hygiene.py --check-pr-text` against `github.event.pull_request.title` and `github.event.pull_request.body` to fail closed on:

- **Stray C0/DEL control characters** (`U+0000`–`U+0008`, `U+000B`, `U+000C`, `U+000E`–`U+001F`, `U+007F`) and **bare carriage returns** (`\r` not followed by `\n`).
- **Unicode replacement characters** (`U+FFFD`).
- **Windows-1252 mojibake**, **bidi controls**, **invisible/zero-width characters**, non-leading `U+FEFF`, **Unicode Tag smuggling**, and **variation selector smuggling** (same sets as Sections 1 and 6).
- **Mangled backslash-escaped Markdown** (`\\\lang` code fences and backslash-escaped backticks `` \` ``).

Include `types: [opened, synchronize, reopened, edited]` on `pull_request` in caller workflows so editing a PR title or body re-runs the check. When authoring PR bodies in Windows PowerShell, prefer single-quoted here-strings (`@' ... '@`) or `--body-file`.

Check a draft PR body offline before opening the PR:

```powershell
python3 scripts/ops/check_hygiene.py --root . --no-check-encoding --no-check-agent-safety --pr-body-file pr.md
```

---

## Centralized Enforcement (`reusable-hygiene.yml`)

Repositories consume the checks once via a thin `.github/workflows/hygiene.yml` caller pinned to a full 40-character commit SHA of `avd-ops/avd-ops` (kept fresh weekly by Dependabot `github-actions` updates). No Pester or PSGallery install is required in CI.

### Caller template

```yaml
name: hygiene

# Cross-repo encoding, PowerShell help parity, and report checks via avd-ops (ADR 0046).
on:
  pull_request:
    types: [opened, synchronize, reopened, edited]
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
      check-pr-text: true
      check-ps-help: true
```

### Inputs

| Input | Type | Default | Purpose |
|---|---|---|---|
| `check-encoding` | boolean | `true` | Run strict UTF-8 and Windows-1252 mojibake scan (`scripts/ops/check_hygiene.py`). |
| `check-agent-safety` | boolean | `true` | Run bidi control, invisible/Unicode Tag smuggling, and hidden prompt-injection comment scan (`scripts/ops/check_hygiene.py`). |
| `check-pr-text` | boolean | `true` | Check pull request title and body for stray control chars, bare CR, `U+FFFD`, mojibake, bidi/invisible chars, and mangled code fences (`pull_request` events only). |
| `check-workflows` | boolean | `false` | Run per-job GitHub Actions workflow hygiene checks (`scripts/ops/check_hygiene.py --check-workflows`). |
| `allow-persist-credentials-jobs` | string | `''` | Optional comma- or newline-separated `<workflow_filename>:<job_id>` allowlist for `actions/checkout` `persist-credentials`. |
| `check-ps-help` | boolean | `true` | Run AST parse, header blank-line, and `Get-Help -Full` `.PARAMETER` parity check (`scripts/ops/Check-PsHelpParity.ps1`). |
| `ps-entry-points` | string | `''` | Comma- or newline-separated relative paths or globs. Empty auto-discovers top-level `*.ps1` (excluding `*.Tests.ps1`). |
| `ps-exclude` | string | `''` | Comma- or newline-separated filenames or relative paths to exclude from PowerShell help parity checks. |
| `report-files` | string | `''` | Optional comma- or newline-separated report paths or globs checked for `Report Complete`, UTC timestamp, and provenance fields. |
| `notice-files` | string | `''` | Optional comma- or newline-separated paths or globs checked for the profile notice and retired/wrong-profile phrase bans. |
| `notice-profile` | string | `'any'` | Notice profile enforced on `notice-files` and `report-files`: `'any'` (legacy default), `'lab-only'`, or `'readonly'`. Fails closed if non-`'any'` without targets or when `tools-ref` lacks `--notice-profile`. |
| `sri-files` | string | `''` | Optional comma- or newline-separated HTML file paths or globs whose local stylesheet/script tags must carry strict SHA-384 SRI and `crossorigin="anonymous"`. Fails closed when `tools-ref` lacks `--sri-files`. |
| `skip-paths` | string | `''` | Optional comma- or newline-separated relative path prefixes to skip in encoding/mojibake scans. |
| `tools-ref` | string | `'main'` | Optional `avd-ops/avd-ops` ref used to sparse-checkout `scripts/ops/` checkers. Guarded fail-closed to a 40-char lowercase commit SHA or `'main'` (matching the `uses:` SHA is recommended). |
| `use-local-tools` | boolean | `false` | Set `true` only inside non-fork `avd-ops/avd-ops` workflows; guarded fail-closed to reject non-`avd-ops` repositories and fork PRs. |

### Local verification commands

Run from the root of `avd-ops` (or any repo after copying/checking out the scripts):

```powershell
python3 scripts/ops/check_hygiene.py --root .
pwsh -NoProfile -File scripts/ops/Check-PsHelpParity.ps1 -Root .
```

On Windows, substitute `py -3` if `python3` is not mapped.

### Weekly family drift sweep

`scripts/family-check.mjs` (run weekly by `.github/workflows/family.yml`) checks every repository in `repos.json` for strict UTF-8 and Windows-1252 mojibake, and verifies every active repository (`maturity != "parked"`) calls a 40-character SHA-pinned `avd-ops/avd-ops/.github/workflows/reusable-hygiene.yml`.

---

## 8. Automated public-data leak guard for issues, comments, and PR text (`reusable-issue-guard.yml` & `reusable-pr-text-guard.yml`)

Because public GitHub issues and comments bypass git push protection and preserve edit history, active repositories can opt into two separate least-privilege reusable workflows backed by `scripts/ops/scan_issue_leaks.py` (Python stdlib only; **never echoes matched raw values**):

- `.github/workflows/reusable-issue-guard.yml` (called by `issue-guard.yml` on `issues` and `issue_comment` with `contents: read` and `issues: write`)
  - In `avd-ops/avd-ops`, `issue-guard.yml` sets `use-local-tools: true` on branch-protected default-branch `issues`/`issue_comment` events. External callers of `reusable-issue-guard.yml` fetch the workflow's hardcoded literal 40-char SHA (`tools-ref` is retained and validated for backwards-compatible caller interfaces only; callers pick up scanner updates by bumping the workflow `uses:` SHA).
- `.github/workflows/reusable-pr-text-guard.yml` (called by `pr-text-guard.yml` on `pull_request` with `contents: read` only, keeping fork PRs read-only and avoiding caller/callee permission mismatches)

- **High-severity secrets** (PEM private keys, JWTs, Bearer tokens, Azure SAS `sig=`, `AccountKey=`/`SharedAccessKey=`/`InstrumentationKey=`, GitHub tokens, assigned passwords/API keys): immediately replaces the offending issue or comment body with a safe placeholder, minimizes comments via GraphQL, applies `needs-redaction`, and posts an idempotent category-only warning reminding the author to rotate credentials and ask a maintainer to permanently delete the item.
- **Medium-severity identifiers** (non-placeholder ARM `/subscriptions/<guid>`, standalone GUIDs, `*.onmicrosoft.{com,us}`, sovereign/commercial storage & Key Vault hostnames, emails/UPNs, public IPv4s, workstation user paths): applies `needs-redaction` and posts an idempotent category-only warning (on `pull_request`, fails closed via `--mode pr-text`).
- **Well-known public placeholders stay clean:** `contoso.com`, `example.com`, RFC 1918/5737/CGNAT IPs, `@users.noreply.github.com`, all-zero/synthetic GUIDs, built-in Azure/Graph role IDs, and `<secret>` placeholders pass with zero false positives.

---

## 9. GitHub Actions workflow hygiene (`--check-workflows`)

Repositories opt into per-job GitHub Actions workflow hygiene in `.github/workflows/reusable-hygiene.yml` by setting `check-workflows: true` (default `false` so existing pinned callers keep working until ready). The checker runs from `scripts/ops/check_hygiene.py --check-workflows` using Python's standard library only (no `PyYAML`).

### Supported Workflow YAML Profile v1

Workflow files under `.github/workflows/*.yml` and `.github/workflows/*.yaml` are parsed with strict fail-closed limits (`512 KB` max file size, `2048`-character max expression length, `32` max AST nesting depth):

- **Unsupported constructs fail closed (`parse-error`):** tab indentation on structure lines, YAML anchors (`&name`), aliases (`*name`), merge keys (`<<:`), multi-document streams, or workflows missing top-level `on:` or `jobs:`.
- **Supported syntax:** multiline single- and double-quoted strings, inline `#` comments outside quotes, block scalars (`|` / `>` with optional indent/chomping), multiline `if:` expressions, flow mappings/sequences (`{ ... }` / `[ ... ]`), and `strategy.matrix` (`include` / `exclude`). `run:` block scalar bodies are captured without parsing their shell or script contents as YAML.

### Enforced workflow rules

1. **Rule 1A — Per-job `macos-*` runner gate (`macos-runner-gate`):** On cost-gated triggers (`pull_request`, `pull_request_target`, `workflow_call`, `schedule`, `merge_group`, non-tag `push`, and any other automatic event; only `workflow_dispatch` and tag-only `push` with `tags:`/`tags-ignore:` and no `branches:`/`branches-ignore:`/`paths:`/`paths-ignore:` are exempt), every job resolving a `macos-*` runner token (or an unresolved dynamic `runs-on:` expression) MUST pass a linear recursive-descent boolean AST check on `job.if`:
   - `Or(a, b)` requires **both** branches gated; `And(a, b)` passes if **either** branch is gated; `!` negation (`Not`) and non-gate atoms (`matrix.*`, `always()`, `failure()`, `cancelled()`, bare booleans, `!=`) fail closed.
   - Accepted positive gate predicates are `github.event_name == 'workflow_dispatch'`, `startsWith(github.ref, 'refs/tags/')` (or a narrower `refs/tags/<prefix>`), and `github.ref_type == 'tag'`.
2. **Rule 1B — Prohibited larger-runner labels (`paid-larger-runner`):** Across **all** triggers (including `workflow_dispatch` and tag-only `push`), fail if any job `runs-on:` resolves to a larger-runner label matching `-(4|8|16|32|64)-cores` or `-(large|xlarge|2xlarge)` (case-insensitive).
3. **Rule 2 — 40-char SHA-pinned `uses:` (`unpinned-uses`):** Every job-level and step-level `uses:` must be a local path (`./...`), a digest-pinned container (`docker://...@sha256:<64-hex>`), or `<owner>/<repo>(/<path>)?@<40-char-lowercase-sha>`.
4. **Rule 3 — Explicit least-privilege `permissions:` (`missing-permissions` / `broad-permissions`):** Reject `write-all` and `read-all` anywhere; require top-level `permissions:` or explicit per-job `permissions:` on every job; on multi-job workflows where top-level `permissions:` grants any `: write` scope, require **every** job to declare its own explicit `permissions:`.
5. **Rule 4 — `persist-credentials: false` on `actions/checkout` (`checkout-persist-credentials`):** Every `actions/checkout` step (matched case-insensitively) must set `with.persist-credentials: false`, unless:
   - The job is explicitly allowlisted via `--allow-persist-credentials-jobs` / `allow-persist-credentials-jobs` using exact `<workflow_filename>:<job_id>` entries (bare `<job_id>` and path prefixes are rejected with exit code `2`); or
   - The workflow does **not** trigger on `pull_request` or `pull_request_target`, sets `persist-credentials: true` explicitly, and includes `# hygiene: allow-persist-credentials` on the step's `uses:` or `persist-credentials:` line.

---

## 10. HTML Subresource Integrity (SRI) drift checks (`--sri-files`)

Repositories serving static portal HTML opt into centralized SHA-384 Subresource Integrity verification by passing `sri-files` in `.github/workflows/reusable-hygiene.yml` (default `''`). The check runs via Python stdlib only (`html.parser.HTMLParser`, `hashlib.sha384`, `base64`) in `scripts/ops/check_hygiene.py --sri-files`:

- **Checked tags:** Every local `<link rel="stylesheet" href="...">` and `<script src="...">` tag, plus any `<link rel="preload"|"modulepreload">` that declares `integrity`. Comments and raw text inside `<script>`, `<style>`, and `<textarea>` are ignored. External/special URI prefixes (`http://`, `https://`, `//`, `data:`, `mailto:`, `javascript:`, `blob:`, `#`) are skipped offline.
- **Strict format and CORS requirement:** Requires `integrity` matching `^sha384-[A-Za-z0-9+/]{64}$` (exact 48-byte SHA-384 base64 digest matching the target file bytes) and `crossorigin="anonymous"` (case-insensitive). Duplicate security attributes (`href`, `src`, `rel`, `integrity`, `crossorigin`) and unexpected `integrity` attributes on other tags fail closed.
- **Path confinement and fail-closed bounds:** Rejects root-absolute `/...` paths, `\`, `%`, symlinks, missing files, and paths escaping the repository root. Patterns matching zero HTML files, and matched HTML files containing zero local stylesheet/script tags, fail closed.

Run offline before opening a PR:

```powershell
python3 scripts/ops/check_hygiene.py --root . --no-check-encoding --no-check-agent-safety --sri-files "portals/*/index.html"
```
