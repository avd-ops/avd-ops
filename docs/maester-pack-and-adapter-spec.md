# Maester Pack (`MP.AVDOPS.*`), Upstream Security Checks, and BYO `C34` Adapter Specification

Status: draft (2026-12-12; red-team hardened; implementation gated behind [Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) Half A and `avd-assess` `C34` `v1.1` under [Decision 0037](knowledge/decisions/0037-maester-companion-and-custom-test-pack.md)).

> Personal project, not for production, as is, not affiliated with the author's employer, Liquidware, ServiceNow or Microsoft.

This specification defines how `avd-ops` integrates [Maester](https://github.com/maester365/maester) (`maester365/maester`, MIT license) **outside** the core `avd-current-state` and `avd-landing-zone` runtime loop across three deliverables:

1. **A standalone `avd-ops` Maester Pack (`packs/maester/`, ID `avd-ops.avd-ca-whatif`, code `AVDOPS`, tests `MP.AVDOPS.1001`–`1004`)** focused strictly on Graph Conditional Access What-If simulation (`Test-MtConditionalAccessWhatIf`) and break-glass validation that static `GET` checks cannot prove.
2. **An optional offline BYO `C34` adapter (`packs/maester/Import-AvdMaesterPosture.ps1`)** emitting `avd-security-posture/v1` (`v1.1` contract with `mode: "external-runner"` and `extensions.externalRunner`) from an operator-supplied `Invoke-Maester -OutputJsonFile` export (`SchemaVersion == "2.1"`).
3. **Selective upstream PRs (`MT.*`)** contributing universal, vendor-neutral AVD and Windows 365 static security checks to `maester365/maester`, completely decoupled from `avd-ops` contracts.

---

## 1. Non-negotiable invariants

1. **Zero core dependency & CI guard ([Decision 0003](knowledge/decisions/0003-the-family-ends-at-its-contracts.md), [Decision 0037](knowledge/decisions/0037-maester-companion-and-custom-test-pack.md)).**
   `avd-current-state`, `avd-landing-zone`, `avd-hcl`, and `avd-assess` never install, import, download, or invoke `Maester`, `Microsoft.Graph.Authentication`, or `Pester` at runtime, preserving PowerShell `7.2+` Cloud Shell execution ([Decision 0006](knowledge/decisions/0006-run-anywhere.md)) and `avd-current-state`'s `rebuild/scope.json` minimal-read surface. Add a `lanes`-style CI grep across `avd-current-state`, `avd-landing-zone`, and `avd-assess` rejecting references to `Maester`, `Invoke-Maester`, or `Install-MtPack` outside docs/adapter boundary notes.
2. **MIT core only & telemetry disabled by default ([build-or-adopt.md](build-or-adopt.md)).**
   Every test, pack manifest, and adapter targets the open-source MIT `maester365/maester` module (`RequiresMaester: ">=3.0 <4.0"`). Commercial Maester Cloud endpoints, tokens, or schemas are never referenced or required. Because Maester's telemetry helper sends a SHA-256 tenant hash, pack metadata, and a legacy analytics event by default—and checks upstream versions—every documented command MUST set `$env:MAESTER_DISABLE_TELEMETRY = '1'` and pass `-DisableTelemetry -SkipVersionCheck`. State plainly that `Uses.Network = []` restricts only the pack's own scripts, not Maester's own egress.
3. **No mutating calls (`GET` + bounded `POST` allowlist).**
   `maester-pack.json` declares `Uses.Network = []` and strictly read-only `Uses.GraphScopes`. No pack test invokes mutating Graph or ARM methods (`New-*`, `Set-*`, `Update-*`, `Remove-*`, `PATCH`, `PUT`, `DELETE`). Allowed requests are limited to Graph `GET` endpoints and Microsoft Graph's read-only Conditional Access evaluation endpoint (`POST /beta/identity/conditionalAccess/evaluate` wrapped by `Test-MtConditionalAccessWhatIf`), noting its `/beta` status and pinning its request/response shape in offline pack unit tests. Pack CI enforces both a Graph-scope allowlist and a Graph-URI allowlist.
4. **Sovereign cloud matrix & cross-cloud guard ([Decision 0013](knowledge/decisions/0013-azure-us-government-and-gcc-high-support.md), [Decision 0032](knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md)).**
   Map `avd-ops` profiles explicitly to Maester environments, declare `Cloud` on every `[MaesterTest(...)]` attribute, and add a pack pre-check verifying `Get-MgContext.Environment` matches the declared profile (returning `Skipped` with `NotSupported` on mismatch):

   | `avd-ops` profile | Microsoft 365 / Entra plane | Maester `-Environment` | Pack `Cloud` support |
   |---|---|---|---|
   | `commercial` | Commercial (`graph.microsoft.com`) | `Global` (default) | Supported |
   | `gcc` (optional) | GCC (`graph.microsoft.com` identity plane) | `Global` / `USGov` per Graph cloud | Supported (`GCC`) |
   | `usgov` | GCC High (`graph.microsoft.us`) | `USGov` | Supported (`GCCHigh`; app IDs inferred identical until Gov-lab confirmed, guarded by `servicePrincipals` lookup) |
   | `dod` (out of `usgov` scope) | DoD | `USGovDoD` | Excluded / `NotSupported` (`virtualEndpoint/userSettings` unsupported in DoD) |

   All packs and adapters run standalone without GitHub Actions.
5. **No input string reaches `C34` output (allowlist + known-names guard).**
   Maester's `-ExcludeAffectedObjects` and `-RedactUserIdentity AllOutputs` switches mask user accounts only, leaving Azure subscription identifiers, policy names, and resource identifiers in detail markdown, skip reasons, and dot-bearing instance `Id` suffixes. Therefore, the BYO adapter MUST copy zero input strings to output: all output text comes from static constants, multi-instance rows group by `ParentId` (`SchemaVersion == '2.1'`) or exact catalog `Id` match, a `knownNames` set collected from the discarded input is checked alongside ported leak patterns before emitting `C34`, and any match aborts cleanly.

---

## 2. Lane A: Standalone Maester Pack (`packs/maester/`)

### 2.1 Home, manifest & supply-chain controls

- **Repository placement (Q1):** Place the pack inside `avd-ops` at `packs/maester/` until [Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) Half A passes, avoiding a sixth active public repository. Note: Maester's `Install-MtPack <owner>/<repo>` expects `maester-pack.json` at repository root; during the pre-spin-out phase, operators run the pack from a cloned `avd-ops` working tree via `Invoke-Maester -Path ./packs/maester`, and spinning out `avd-ops/maester-pack-avd` is revisited only after Half A passes and demand warrants a standalone release repo.
- **Full pack manifest (`packs/maester/maester-pack.json`):**
  - `$schema`: `https://maester.dev/schemas/maester-pack-1.0.json`
  - `Id`: `avd-ops.avd-ca-whatif`, `Guid`: generated stable UUID, `Name`: `AVD and Windows 365 Conditional Access What-If`, `Version`: `0.1.0`, `Publisher`: `avd-ops`, `License`: `MIT`, `Listed`: `false` (avoids unsolicited pack-index listing)
  - `Code`: `AVDOPS`, `RequiresMaester`: `>=3.0 <4.0`, `Suites`: `["tests"]` (`tests/suite.json`)
  - `Uses`:
    - `Services`: `["Graph"]` (zero `Azure` / `Az.Accounts` dependency)
    - `GraphScopes`: `["Policy.Read.All", "Directory.Read.All"]` (`Policy.Read.All` covers Conditional Access policies, `conditionalAccess/evaluate`, and `policies/authenticationStrengthPolicies/{id}`; `Directory.Read.All` covers `servicePrincipals` and user/group lookup—dropping `Application.Read.All`, `CloudPC.Read.All`, and `DeviceManagement*`)
    - `Network`: `[]`, `Modules`: `[]`
  - `Settings`:
    - `AVDOPS.TargetUserIds`: `string[]`, `Kind: Entra.User`, `Sensitive: true` (at least one non-privileged persona per AVD user assignment group)
    - `AVDOPS.BreakGlassIds`: `string[]`, `Sensitive: true` (emergency-access user or group object IDs)
    - `AVDOPS.SimulatedCountry`: `string` (optional 2-letter ISO code), `AVDOPS.SimulatedIpAddress`: `string` (`Sensitive: true`, optional)
- **Authentication & supply-chain pinning:**
  - Pin Maester with `Save-Module Maester -RequiredVersion 3.0.x` and record its package hash in `packs/maester/README.md`.
  - Instruct operators to sign in with `Connect-MgGraph -Scopes "Policy.Read.All","Directory.Read.All"` (and `-Environment USGov` for GCC High) instead of `Connect-Maester` (which requests 27 default scopes), and pass `-SkipGraphConnect` or direct session reuse cleanly. Set `Permission = 'Policy.Read.All, Directory.Read.All'` on every test.
  - Once packaged as immutable attested releases ([Decision 0008](knowledge/decisions/0008-code-signing.md)), install with `Install-MtPack ... -Version x.y.z -AcceptRisk Low` (never `-IncludeRecent`), publish release digests, commit `maester-packs.lock.json`, and run with `-PackLock`.
  - Author native Maester 3.0 `[MaesterTest(...)]` tests (`Test.MP.AVDOPS.<NNNN>.ps1` + `.md`, UTF-8 with BOM on `.ps1` files per `New-MtPack.ps1`).

### 2.2 Narrowed test catalog (`MP.AVDOPS.1001`–`1004`)

Checks `1005`–`1010` from the initial draft are **cut** from `MP.AVDOPS` because `avd-current-state` already collects and scores them statically in `C11` (`localAdminDisabled`, `ssoEnabledOnAllPolicies`, `noPolicyMeansNoncompliant`, platform filters, `hostPublicRdp`, `trustedLaunch`, `entraSso`, and `redirection`), avoiding duplicate `asm-*` verdicts, Intune/CloudPC scopes, and `Az.Accounts`. Universal static checks can still be contributed upstream to `maester365/maester` (Section 4).

| Test ID | `Service` | `License` | Check summary | `avd-assess` check |
|---|---|---|---|---|
| `MP.AVDOPS.1001` | `Graph` | `AAD_PREMIUM` | **AVD Conditional Access What-If matrix:** For each persona in `AVDOPS.TargetUserIds`, evaluate `Test-MtConditionalAccessWhatIf` targeting AVD (`9cdead84-a844-4324-93f2-b2e6bb768d07`) across `ClientAppType` (`browser`, `mobileAppsAndDesktopClients`) × `DevicePlatform` (`windows`, `macOS`, `iOS`, `android`). Passes only if **every** matrix cell is covered by an applying policy meeting the strict MFA rule (Section 2.3). | `asm-entra-ca-avd-mfa` (`fail`/`warn` only) |
| `MP.AVDOPS.1002` | `Graph` | `AAD_PREMIUM` | **Windows Cloud Login SSO What-If parity:** Gated on SSO usage (skips if no Entra-joined AVD host pool or Windows 365 SSO policy is present/configured). Evaluates What-If for Windows Cloud Login (`270efc09-cd0d-444b-a71f-39af4910ec45`) across `browser` and `mobileAppsAndDesktopClients`, requiring MFA on both apps and sign-in frequency on Cloud Login ≥ AVD Gateway. Drops compliant-device checking from `1002`. | `asm-entra-ca-avd-mfa` (`fail`/`warn` only) |
| `MP.AVDOPS.1003` | `Graph` | `AAD_PREMIUM` | **Compliant-device grant check:** Verifies an `enabled`, applying CA policy requires `compliantDevice` (using `operator == 'AND'` or sole control, never `OR`'d with `mfa`) across operator-declared managed platforms for AVD (`9cdead84-...`) and provisioned Windows 365 (`0af06dc6-e4b5-4f28-818e-e78e62d137a5`). Optional `-DeviceInfo @{ isCompliant = $false }` boolean simulation runs only when device-filter rules are present. | `asm-intune-hosts-compliant` (or proposed `avd-assess` check before build) |
| `MP.AVDOPS.1004` | `Graph` | `AAD_PREMIUM` | **Break-glass & guest exclusion verification:** Checks all `enabled` CA policies targeting AVD, Windows Cloud Login, or Windows 365 (plus optional What-If simulation against `AVDOPS.BreakGlassIds`, expecting **minimum two FIDO2 break-glass accounts** per DART `4582026`) to verify every configured emergency-access ID is excluded (`excludeUsers` / `excludeGroups` / `excludeRoles`) and never blocked or MFA-gated; reports `excludeGuestsOrExternalUsers` coverage for external B2B users. | `asm-entra-ca-break-glass-excluded` |

### 2.3 Conditional Access What-If mechanics & verdict ceiling

1. **Strict MFA evaluation rule:** A policy counts as enforcing MFA **only** when `state -eq 'enabled'` AND `policyApplies -eq $true` AND either:
   - `'mfa'` is in `grantControls.builtInControls` with `grantControls.operator -eq 'AND'` (or `'mfa'` is the sole control), OR
   - `grantControls.authenticationStrength` resolves via `GET /policies/authenticationStrengthPolicies/{id}` to `requirementsSatisfied -eq 'mfa'` (with `operator -eq 'AND'` or sole control—never accepting single-factor custom strengths).
   Policies with `state -eq 'enabledForReportingButNotEnforced'` (`reportOnly`), `block`-only without exclusion checks, or `'OR'` combinations allowing bypass without MFA never yield `Passed`.
2. **Location & permission edge cases:**
   - If any applying policy contains `conditions.locations` and `AVDOPS.SimulatedCountry` / `AVDOPS.SimulatedIpAddress` are unset, return `unknown` (`Skipped` / `Investigate` noting unsimulated location conditions) rather than a confident pass.
   - Catch HTTP `403` inside tests and return `Add-MtTestResultDetail -SkippedBecause Custom -SkippedCustomReason 'LimitedPermissions'`; let persistent `429` throttling surface as `Error` (mapped to `unknown` in Section 3).
   - Check `servicePrincipals` for target app IDs before calling What-If; skip cleanly (`NoInstances` / `NotSupported`) when absent.
3. **Verdict ceiling (Q6):** Because What-If proves behavior only for sampled personas (`AVDOPS.TargetUserIds`), `MP.AVDOPS.1001`–`1002` may raise `fail` or `warn` in `C34`, **never `pass`** for tenant-wide `asm-entra-ca-avd-mfa` (`pass` remains owned by `avd-current-state`'s `C11` evaluation).

### 2.4 DART `4582026` CAP & Workload Identity alignment (companion scope)

`MP.AVDOPS.1001`–`1004` stay strictly focused on AVD/Windows 365 Conditional Access What-If. Broad tenant-wide controls from [DART agentic containment and recovery](knowledge/concepts/dart-agentic-containment-recovery.md) map onto Maester's existing built-in baselines (`EIDSCA` / `MT.*` / `CISA` / `CIS`) without duplicating checks into `avd-current-state`:

- **Peacetime baseline (covered by built-in Maester / EIDSCA checks):** Admin strong/phishing-resistant MFA (`CAP 2`), legacy authentication block (`CAP 4`), Sign-in Risk MFA (`CAP 5`), User Risk policy (`CAP 6` — note DART's active-attack override to **Block** high-risk users outright rather than password change/auth strength), Device Code Flow block (`CAP 7`, excluding legitimate meeting-room/appliance identities), security-info registration from named locations (`CAP 9`), Workload Identity CAPs (malicious IoC Named Locations and High SP risk), admin-only application consent, admin SSPR disabled, and M365 SharePoint/OneDrive/Teams/Exchange hardening touchpoints.
- **Active-incident emergency CAPs (do not enable blindly in peacetime):** DART `CAP 8` (block Microsoft Graph utilities by authoritative App ID per DART `4582026` Figure 2) and APT emergency `CAPs A–C` (isolate M365 apps, non-M365 apps, and all workload identities) are disruptive containment controls—keep them pre-staged or report-only, verify break-glass exclusions, and activate only during confirmed intrusions.

---

## 3. Lane B: Contract First (`C34` `v1.1`) & Optional Offline BYO Adapter

### 3.1 Contract change first (`avd-assess` `C34` `v1.1`)

`avd-assess/contracts/schemas/security-posture.schema.json` (`avd-security-posture/v1`) currently sets `"additionalProperties": false` at root, restricts `mode` to `["c11-facts", "self-reported", "offline", "live"]`, and defines no `extensions` object—while `avd-landing-zone/planes/security/contracts/avd-security-posture.schema.json` already diverges on title, `$id`, and root `additionalProperties`. Before any adapter code lands:

1. Open an `avd-assess` PR bumping `C34` (`security-posture.schema.json`) to additive `v1.1`:
   - Add `"external-runner"` to `mode` enum (neutral category token matching `avd-assess` wording rules, rather than naming a vendor/tool in the schema enum).
   - Add an optional closed `extensions.externalRunner` object: `{ kind: "maester-byo", runnerVersion, packId, packCode, exportSha256, inputRedacted: true }` (recording `"maester-byo"` under a Decision `0021`-style `wording.json` exception if required).
2. Re-pin byte-identical schema copies in `avd-current-state` and `avd-landing-zone/planes/security/contracts/`, backed by a SHA-256 parity test.
3. Enforce a precedence rule in `avd-ops` consumers: `c11-facts` and `external-runner` documents remain **separate** `C34` files (never merged), and an `external-runner` result never overrides a `c11-facts` `fail` for the same `assessCheckId`.

### 3.2 Adapter placement, capture command & raw-file rules

- **Location (Q2):** `packs/maester/Import-AvdMaesterPosture.ps1` lives alongside the pack (not in `avd-current-state`). It runs pure offline PowerShell `7.2+` with zero network calls, zero `Az`/`Graph` modules, and zero `Maester` imports.
- **Documented capture command (telemetry & object lists suppressed):**
  `pwsh -NoLogo -Command '$env:MAESTER_DISABLE_TELEMETRY="1"; Invoke-Maester -Path ./packs/maester -ExcludeAffectedObjects -RedactUserIdentity AllOutputs -DisableTelemetry -SkipVersionCheck -NonInteractive -OutputJsonFile ./output/maester-avdops.json'`
- **Raw-file rules:** Raw Maester exports stay strictly in a git-ignored `output/` folder on the operator's machine, are never committed, uploaded, or attached to issues, and are never deleted by `Import-AvdMaesterPosture.ps1` (preserving the operator's copy).

### 3.3 Strict `SchemaVersion 2.1` parser, rollup & leak guard

1. **Input bounds & pinned schema:** Reject files over `25 MB`; require `SchemaVersion -eq '2.1'` and abort on any unknown schema version.
2. **Closed field allowlist:** Read only top-level `CurrentVersion` and `ExecutedAt`, plus `Tests[].{ Id, ParentId, Result, Severity, ResultDetail.TestSkipped }`. Explicitly drop `TenantId`, `TenantName`, `Account`, `MachineName`, `UserName`, `UserDomain`, `Scopes`, `Parameters`, `MaesterConfig`, `ResultDetail.SkippedReason`, `ResultDetail.TestResult`, `AffectedObjects`, and `Title`.
3. **Strict ID matching (no suffix parsing on `Id`):** Group multi-instance rows by `ParentId` when present; otherwise `Id` must equal an exact entry in the adapter's closed catalog (`MP.AVDOPS.1001`–`1004` and explicitly mapped `MT.*`), dropping all unrecognized rows.
4. **Deterministic `Result` rollup:** Map Maester `Tests[].Result` (`Passed`, `Failed`, `Skipped`, `Error`, `Investigate`, `NotRun`):
   - Any `Failed` -> `fail`
   - All `Passed` (with `>= 1` instance and subject to Section 2.3 verdict ceiling) -> `pass` (or `warn` for What-If persona samples)
   - All other combinations (`Skipped`, `NotRun`, `Error`, `Investigate`, empty) -> `unknown` (`Error` never maps to `pass` or `warn`).
5. **Constant outputs & two-layer leak scan:** Every `C34` check field (`id`, `assessCheckId`, `pillar`, `claimRef`, `message`, `remediationHint`) comes from static constants with **zero** instance counts (preventing small-cell fingerprinting). Before discarding the raw JSON, harvest a `knownNames` set from `TenantName`, `Account`, every `Title`, every `Id` instance suffix, and display names inside `ResultDetail`; port `Find-Leak` regexes directly into the adapter (no runtime coupling to `avd_current_state_facts.ps1`) and scan the serialized `C34` JSON against both `knownNames` and regex patterns before creating `-OutputPath`. Document that `exportSha256` links the `C34` document back to the operator's local raw JSON file.

---

## 4. Lane C: Selective Upstream Contributions (`maester365/maester`)

After `MP.AVDOPS.1001`–`1004` pass offline and lab checks, universal AVD and Windows 365 security checks (both What-If checks `1001`, `1002`, `1004` and universal static checks equivalent to `1005`, `1006`, `1008`, `1009`) can be proposed upstream to `maester365/maester` (`MT.*`):

- Follow `avd-second-brain`'s `docs/knowledge/microsoft/upstream-contributions.md` process (drafted and reviewed before the owner submits under their personal GitHub account).
- Follow `maester365/maester`'s `AGENTS.md`, attribute rubric, and `RepositoryLayout.Tests.ps1`: place Azure checks in `tests/maester/azure/`, Entra checks in `tests/maester/entra/`, and Windows 365 checks in `tests/maester/intune/` (since Maester currently has no `windows-365` service/folder, unless upstream adds one to their service registry and unit tests).
- Strip all `avd-ops` check IDs (`asm-*`), contracts, and private notes ([Guardrail 1](guardrails.md#1-nothing-public-identifies-a-real-account-or-project-ci-gitleaks-validatepy)).

---

## 5. Red-team resolution & remaining pre-implementation gates

1. **Contract & schema (`Resolved in spec`):** Added §3.1 (`avd-assess` `C34` `v1.1` `external-runner` mode + `avd-landing-zone` hash sync gate).
2. **PII / suffix leakage & `SchemaVersion 2.1` mapping (`Resolved in spec`):** Enforced constant-only outputs, `ParentId`/closed-catalog matching, harvested `knownNames` + ported leak scanner, and exact `2.1` Result/TestSkipped mapping (§1.5, §3.3).
3. **CA What-If accuracy (`Resolved in spec`):** Added strict MFA (`AND` / `requirementsSatisfied == 'mfa'`), client × platform matrix, SSO gating on `1002`, grant-based rewrite of `1003`, `Sensitive` pack `Settings`, location `unknown` rule, `403` skip handling, and persona verdict ceiling (§2.2–§2.3).
4. **Catalog scope, telemetry, supply chain & cloud parity (`Resolved in spec`):** Cut `1005`–`1010` from `MP.AVDOPS`, mandated `-DisableTelemetry -SkipVersionCheck`, replaced `Connect-Maester` with least-privilege `Connect-MgGraph`, added `Cloud` matrix + pre-check, added Maester lock-file/version pinning, placed pack + adapter in `packs/maester/`, and added core-repo CI guard (§1–§2).
5. **Remaining pre-implementation gates:**
   - Complete [Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) Half A core proof runs (`A0`–`A2`).
   - Land the `avd-assess` `C34` `v1.1` contract PR and re-pin consumers.
   - Verify first-party app IDs (`9cdead84-...`, `270efc09-...`, `0af06dc6-e4b5-4f28-818e-e78e62d137a5`) in a `usgov` (GCC High) lab and prove pack + adapter offline tests before any live run.
