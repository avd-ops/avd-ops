# 0002. Pinned contract SHA-256 verification fails across Windows and Linux unless normalized to LF

- **Area:** Contract pins / CI
- **Found in / fixed by:** PR #5
- **Upstream staging target:** `avd-second-brain` and `avd-assess` pin/bundle verifiers

## What happened
`python3 -m avdmf.cli check-pins` passed locally on Windows in PR #5, but the first Ubuntu GitHub Actions run (`check.yml`) failed with SHA-256 mismatches across all 16 pinned files in `dependencies.json`.

## Why
On Windows with `core.autocrlf=true`, `shutil.copyfile()` copied working-tree files with `CRLF` (`\r\n`) line endings and recorded their `CRLF` SHA-256 hashes in `dependencies.json`. When GitHub Actions checked out the repository on `ubuntu-latest`, Git checked out those text files with `LF` (`\n`) line endings, changing their raw byte hashes.

## Fix
Added `.gitattributes` (`* text=auto eol=lf`), wrote pinned files with `LF` bytes, and normalized line endings (`read_bytes().replace(b"\r\n", b"\n")`) inside `check_pinned_dependencies()` in `src/avdmf/core/contracts.py`.

## Guard
`.github/workflows/check.yml` runs `python3 -m avdmf.cli check-pins` on `ubuntu-latest`, and `tests/test_phase1.py::TestPhase1::test_pinned_dependencies_match_sha256` runs locally.

## Rule
Always add `.gitattributes` (`* text=auto eol=lf`) from the first code commit and normalize `\r\n` to `\n` before hashing text contracts so pin verification is deterministic across Windows and Linux.
