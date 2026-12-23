# 0008. Redaction guards catch literal Azure ARM resource-ID templates, and PowerShell 7 `ConvertFrom-Json` breaks ISO-8601 schema validation unless formatted back to strings

- **Area:** Redaction guard / Renderers / PowerShell C14 bridge
- **Found in / fixed by:** PR #16 (`migration-factory`) and historical C14 bridge validation
- **Upstream staging target:** `avd-second-brain` (`docs/knowledge/lessons/`)

## What happened
1. In `src/avdmf/renderers/hci_bicepparam.py`, embedding a literal ARM subscription-and-resource-group path template in generated `.bicepparam` comments or values tripped `assert_no_leaks()` (`RedactionViolationError: Unredacted sensitive pattern (azure_resource_id)`), even when `{sub_id}` was a placeholder (`00000000-0000-0000-0000-000000000000`).
2. In a PowerShell C14 bridge (`ConvertTo-AvdTargetState.ps1`), reading `evidence.currentState` via PowerShell 7 `ConvertFrom-Json` automatically parsed ISO-8601 strings (`collectedAtUtc`, `generatedAt`, `publishedDate`) into `[DateTime]` objects. Re-serializing with `ConvertTo-Json` emitted localized or non-ISO `DateTime` representations that failed `Test-Json -SchemaFile ./contracts/target-state.schema.json` on `format: date-time` and `format: date`.

## Why
1. `AZURE_RESOURCE_ID_RE` intentionally blocks any ARM subscription + resource-group path in rendered outputs or source files to guarantee zero tenant/subscription leakage in binders.
2. PowerShell 7's `ConvertFrom-Json` uses Newtonsoft.Json's default `DateParseHandling.DateTime`, converting ISO-8601 strings into `[System.DateTime]` instances whose default serialization or string conversion may not preserve strict `yyyy-MM-ddTHH:mm:ssZ` or `yyyy-MM-dd` formatting required by JSON Schema Draft 2020-12.

## Fix
1. Kept Azure Local custom location paths free of literal ARM subscription + resource-group substrings in source and used `redact.py`'s allowlisted all-zeros subscription placeholder (`00000000-0000-0000-0000-000000000000`).
2. Added `Format-IsoUtcString` (`ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')`) and `Format-IsoDateString` (`ToUniversalTime().ToString('yyyy-MM-dd')`) helpers in `ConvertTo-AvdTargetState.ps1` before building the C14 `evidence` block.

## Guard
- `tests/test_phase8.py::test_renderers_emit_hci_bicepparam_and_win365_intune_json_and_pass_redaction`
- PowerShell C14 bridge: `tests/TargetState.Tests.ps1` (`Test-Json -Json $json -SchemaFile $schemaPath` with an embedded `evidence.currentState` object)

## Rule
Never embed literal ARM subscription + resource-group paths in renderer templates or fixtures (use the allowlisted all-zero placeholder GUID), and always normalize `[DateTime]` properties back to `yyyy-MM-ddTHH:mm:ssZ` / `yyyy-MM-dd` strings in PowerShell 7 after `ConvertFrom-Json` when targeting JSON Schema `date-time` or `date` fields.
