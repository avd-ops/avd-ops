# Reusable Workflows and L0 Pin Inventory

Reference for `.claude/skills/avd-ops-family-sync/scripts/audit_family_pins.py` (ADR 0046).

## Centralized Reusable Workflows

Active repositories (`maturity != "parked"` in `repos.json`) consume these workflows via full 40-character lowercase commit SHA pins pointing at `avd-ops/avd-ops`:

| Workflow | Purpose | `tools-ref` guard |
|---|---|---|
| `reusable-hygiene.yml` | Strict UTF-8, mojibake, bidi/invisible chars, prompt-injection comments, PR text hygiene, PS help parity, notices | Optional `tools-ref` must be a 40-char lowercase SHA or `'main'`; match it to the `uses:` SHA |
| `reusable-kb-capture.yml` | Knowledge-capture PR gate (`docs/knowledge/` change, `KB: <link>`, or `No KB entry: <reason>`) | Optional `tools-ref` must be a 40-char lowercase SHA or `'main'`; match it to the `uses:` SHA |
| `reusable-release.yml` | SemVer tag verification, default-branch ancestry, `.sha256`, provenance attestation, leak-scanned release notes | No `tools-ref` input |
| `reusable-security.yml` | Shared CI security checks | Check caller workflow inputs |

`avd-ops/avd-ops` calls local paths (`./.github/workflows/reusable-*.yml`) and is exempt from self-SHA pinning. `avd-hcl` is `parked` and exempt from routine workflow bumps.

## L0 Pin Manifest Paths

`scripts/kb/pin_graph.py` scans these manifests in every public repository checkout:

- `PINS.json`
- `assess/PINS.json`
- `contracts/PINS.json`
- `contracts/FOUNDATION-PINS.json`
- `checks/PINS.json`
- `site/assets/*.lock.json`

## Makefile Consumer Refs

`Makefile` pins three deployed/assessed ref defaults alongside `platform-release.json`:

- `LZ_REF` -> `avd-landing-zone`
- `CS_REF` -> `avd-current-state`
- `ASSESS_REF` -> `avd-assess`

## Operational Rules

- **Content-aware freshness:** `audit_family_pins.py` marks a 40-char pinned SHA `in-sync` when it matches `origin/main` or is a descendant of the last commit touching that reusable workflow and its owned scripts (`check_hygiene.py`, `Check-PsHelpParity.ps1`, `capture_check.py`, `sbom.py`), avoiding false drift after unrelated docs/site PRs.
- **SBOM regeneration:** Any workflow edit in a repository that tracks `sbom.spdx.json` requires running `python3 ../avd-ops/scripts/ops/sbom.py --root .` (and `--check`) before committing, or `gates / npm, pip & SBOM audits` fails CI.

## Note on Dependabot

Weekly Dependabot `github-actions` updates bump `uses: ...@<sha>`, but may not automatically update a sibling `tools-ref: '<sha>'` input in the same workflow file. `audit_family_pins.py` flags those as `tools-ref-mismatch`.
