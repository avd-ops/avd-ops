# 0001. `json.dumps()` doubles backslashes in UNC paths, so redaction regexes must match both raw and escaped forms

- **Area:** Redaction guard
- **Found in / fixed by:** PR #5
- **Upstream staging target:** `avd-second-brain` (`Test-KbLeaks.ps1`) and `avd-current-state` (`avd_current_state_facts.ps1` / `Facts.Tests.ps1`)

## What happened
During Phase 1 unit testing (`test_redaction_guard_catches_leaks_and_banned_words`), passing a dict containing a raw Windows UNC share path (`<backslash><backslash><server><backslash><share>`) to `assert_clean_payload()` did not raise `RedactionViolationError`.

## Why
`assert_clean_payload()` serializes non-string objects with `json.dumps(payload)` before scanning the resulting string. `json.dumps()` escapes every literal backslash (`\`) as `\\`, doubling the leading and separating backslashes in a UNC path (four leading backslashes and two separating backslashes). A UNC regex that matches only a single separator backslash fails on the JSON-escaped string because the separator between host and share has two backslashes (`\\`), not one.

## Fix
Updated `UNC_PATH_RE` in `src/avdmf/core/redact_guard.py` to `r"(?:\\\\){1,2}[A-Za-z0-9._-]+(?:\\){1,2}[A-Za-z0-9$._-]+"` so both raw text and JSON-escaped strings match.

## Guard
`tests/test_phase1.py::TestPhase1::test_redaction_guard_catches_leaks_and_banned_words` passes a dict containing a UNC path through `assert_clean_payload()` and asserts `RedactionViolationError`.

## Rule
Any leak-check regex that looks for backslash-delimited paths (UNC shares, Windows paths, domain\user) and runs over JSON-serialized text must match both single (`\`) and JSON-doubled (`\\`) backslashes.
