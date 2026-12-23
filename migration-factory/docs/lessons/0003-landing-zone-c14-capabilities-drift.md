# 0003. `avd-landing-zone`'s `target-state-capabilities.json` lags `bicep/main.bicep` on multi-pool, Personal, RemoteApp, and HubPeered support

- **Area:** C14 / Landing zone
- **Found in / fixed by:** PR #4, PR #5
- **Upstream staging target:** `avd-landing-zone` (`contracts/target-state-capabilities.json` and `scripts/ops/ConvertFrom-AvdTargetState.ps1`) and `avd-second-brain` (Contract C14)

## What happened
While designing the target-state renderer for `avd-migration-factory`, inspecting `avd-landing-zone` showed that `bicep/main.bicep` now deploys multiple workspaces, `Pooled` and `Personal` host pools, `Desktop` and `RemoteApp` application groups, `HubPeered` networking, and AVD Private Link. However, `avd-landing-zone/contracts/target-state-capabilities.json` and `scripts/ops/ConvertFrom-AvdTargetState.ps1` still declare:
- `hostPoolsPerLandingZone: 1`
- `hostPoolTypes: ["Pooled"]`
- `appGroups: ["Desktop"]`
- `network: ["Standalone"]`
- `maxHosts: 200`, `maxSessions: 1000`

## Why
`bicep/main.bicep` and the deployment portal were expanded to multi-workspace, multi-pool, Personal, RemoteApp, and HubPeered topologies after `target-state-capabilities.json` and `ConvertFrom-AvdTargetState.ps1` were written, and no test in `avd-landing-zone` checks that `target-state-capabilities.json` stays aligned with `bicep/main.bicep`'s parameter surface.

## Fix
To keep `avd-migration-factory` private without touching `avd-landing-zone`, we incubated `contracts/incubating/target-state-v1.1.schema.json` (`stamps[]`, multi-pool, `Pooled` + `Personal`, `Desktop` + `RemoteApp`, `Standalone` + `HubPeered`) and a direct `.bicepparam` renderer inside `avd-migration-factory` (decision 0003).

## Guard
`tests/test_phase1.py::TestPhase1::test_all_schemas_are_valid_draft_2020_12` validates `target-state-v1.1.schema.json`. When promoted upstream to `avd-landing-zone`, add a template test comparing `target-state-capabilities.json` against `bicep/main.bicep`'s allowed parameter values.

## Rule
When a deployment template's parameter capabilities expand, update its published capability contract (`target-state-capabilities.json`) and manifest reader in the same PR, guarded by a test that compares the two.
