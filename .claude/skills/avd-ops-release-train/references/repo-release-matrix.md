# Repository Release Matrix (ADR 0029)

Every active public repository listed in `repos.json` follows SemVer tagging on its default branch, leak-scanned release notes, and draft-then-publish immutable GitHub Releases.

## Cadence

- **Monthly platform release train:** Patch Tuesday + 7 days (3rd Tuesday of the month, day 15–21), audited by `.github/workflows/release-train.yml` (`scripts/ops/release_train.py`).
- **Platform BOM tag:** `platform-vYYYY.MM.PATCH` recorded in `platform-release.json`.
- **Pre-release tags:** `-alpha.N`, `-beta.N`, `-rc.N` trigger `--prerelease` in `reusable-release.yml`; `platform-release.json` stays pinned to stable `/releases/latest` tags.
- **Out-of-band fixes:** Urgent security or regression fixes ship as `.PATCH` releases.

## Per-Repository Matrix

| Repo | Default branch | Tag prefix | Maturity | Release workflow | Specialized gate / note |
|---|---|---|---|---|---|
| `avd-current-state` | `main` | `v` | proven | `release-local.yml` | Windows runner for Azure Artifact Signing of `avd_current_state_local.ps1`; keep `main`-ancestry and leak scan |
| `avd-assess` | `main` | `v` | pre-beta | `release.yml` | Strict 3-part SemVer (no `-rc` suffix); run `python3 scripts/bundle/build_bundle.py --check --ref HEAD`, schema diff, and dual Python/PS verifiers |
| `avd-benchmark` | `main` | `v` | pre-beta | `reusable-release.yml` | Standard SemVer release |
| `avd-landing-zone` | `master` | `v` | proven | `reusable-release.yml` | Default branch is `master` (not `main`); verify `Makefile` `LZ_REF` when tagging |
| `avd-hcl` | `main` | `v` | parked | none required | Retired read-only reference; do not cut routine train releases |
| `avd-swarm` | `main` | `v` | pre-beta | `release.yml` (standalone) | W1 workflow guard requires `contents: write`-only (no `id-token: write`, SHA-pinned actions) |
| `avd-second-brain` | `main` | `v` | pre-beta | `reusable-release.yml` | Standard SemVer release |
| `avd-remediate` | `main` | `v` | pre-beta | `reusable-release.yml` | Standard SemVer release |
| `avd-linecheck` | `main` | `v` | pre-beta | `reusable-release.yml` | Standard SemVer release |
| `avd-ops` | `main` | `ds-v`, `pe-v` | pre-beta | component tags | Multi-artifact component prefixes (`ds-v*` design system, `pe-v*` portal engine); `platform-v*` for monthly BOM |

## Keep a Changelog Promotion Format

Move bullets from `## Unreleased` into a dated release heading right before tagging:

```markdown
## [Unreleased]

## [1.2.0] - 2026-12-15
### Added
- ...
```

## Makefile Pins

`Makefile` carries three consumer-facing ref pins checked alongside `platform-release.json`:

- `LZ_REF` -> `avd-landing-zone`
- `CS_REF` -> `avd-current-state`
- `ASSESS_REF` -> `avd-assess`
