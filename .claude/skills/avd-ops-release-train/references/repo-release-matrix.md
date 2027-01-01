# Repository Release Matrix (ADR 0029 / ADR 0084)

The 3 active public repositories listed in `repos.json` follow SemVer tagging (or CalVer `platform-v*` for the monthly BOM) on `main`, leak-scanned release notes, and immutable GitHub Releases. Archived pre-ADR-0084 repositories are read-only stubs and do not cut new releases.

## Cadence

- **Monthly platform release train:** Patch Tuesday + 7 days (3rd Tuesday of the month, day 15–21), audited by `.github/workflows/release-train.yml` (`scripts/ops/release_train.py`).
- **Platform BOM tag:** `platform-vYYYY.MM.PATCH` recorded in `platform-release.json`.
- **Pre-release tags:** `-alpha.N`, `-beta.N`, `-rc.N` trigger `--prerelease` in `reusable-release.yml`; `platform-release.json` stays pinned to stable `/releases/latest` tags.
- **Out-of-band fixes:** Urgent security or regression fixes ship as `.PATCH` releases. Never delete or re-tag once a tag wrote a Sigstore/Rekor entry.

## Active Repository Matrix (ADR 0084)

| Repo / Target | Default branch | Tag prefix | Release workflow | Specialized gate / note |
|---|---|---|---|---|
| `avd-inspect` | `main` | `v` | `release-inspect.yml` | Verifies `VERSION == ${TAG#v}`, 6 required `main` checks, leak scan, 4 assets (`.zip`, `.ps1`, 2 `.sha256`) + Sigstore attestation |
| `avd-toolkit:standards` | `main` | `standards/v` | component release workflow | V2 component tag prefix (`standards/`) |
| `avd-toolkit:deploy` | `main` | `deploy/v` | component release workflow | V2 component tag prefix (`deploy/`); check `Makefile` `LZ_REF` |
| `avd-toolkit:benchmark` | `main` | `benchmark/v` | component release workflow | V2 component tag prefix (`benchmark/`) |
| `avd-toolkit:workbench` | `main` | `workbench/v` | component release workflow | V2 component tag prefix (`workbench/`) |
| `avd-ops` | `main` | `platform-v`, `ds-v`, `pe-v` | `release-platform.yml` / component tags | Monthly CalVer BOM (`platform-vYYYY.MM.PATCH`, notes only, `assets: []`) or design/portal component tags |

## Keep a Changelog Promotion Format

Move bullets from `## Unreleased` into a dated release heading right before tagging:

```markdown
## [Unreleased]

## [1.2.0] - 2026-12-15
### Added
- ...
```

## Makefile Pins

`Makefile` carries three consumer-facing ref pins updated by `cut_release.py --sync-makefile` alongside `platform-release.json`:

- `LZ_REF` -> `avd-toolkit:deploy`
- `CS_REF` -> `avd-inspect`
- `ASSESS_REF` -> `avd-toolkit:standards`
