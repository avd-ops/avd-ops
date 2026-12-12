# Maester Pack (`MP.AVDOPS.*`), Upstream Security Checks, and BYO `C34` Adapter Specification

Status: draft (2026-12-12; awaiting adversarial red-team review; implementation gated behind [Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) Half A under [Decision 0037](knowledge/decisions/0037-maester-companion-and-custom-test-pack.md)).

> Personal project, not for production, as is, not affiliated with the author's employer, Liquidware, ServiceNow or Microsoft.

This specification defines how `avd-ops` integrates [Maester](https://github.com/maester365/maester) (`maester365/maester`, MIT license) **outside** the core `avd-current-state` and `avd-landing-zone` runtime loop.

It covers three deliverables:

1. **A standalone `avd-ops` Maester Pack (`avd-ops.avd-security`, code `AVDOPS`, test prefix `MP.AVDOPS.*`)** covering AVD, Windows 365, and Intune VDI security posture—including Graph Conditional Access What-If simulation (`Test-MtConditionalAccessWhatIf`).
2. **An optional offline BYO `C34` posture adapter (`Import-AvdMaesterPosture.ps1`)** that converts an operator-supplied `Invoke-Maester -OutputJsonFile` export into strictly redacted `avd-security-posture/v1` summaries with zero `Maester` runtime dependency.
3. **Selective upstream PRs (`MT.*`)** contributing universal, vendor-neutral AVD and Windows 365 security checks to `maester365/maester`, where zero AVD or `virtualEndpoint` checks currently exist.

---

## 1. Non-negotiable invariants

1. **Zero core dependency ([Decision 0003](knowledge/decisions/0003-the-family-ends-at-its-contracts.md), [Decision 0037](knowledge/decisions/0037-maester-companion-and-custom-test-pack.md)).**
   `avd-current-state`, `avd-landing-zone`, `avd-hcl`, and `avd-assess` never install, import, download, or invoke `Maester`, `Microsoft.Graph.Authentication`, or `Pester` at runtime, preserving PowerShell `7.2+` Cloud Shell execution ([Decision 0006](knowledge/decisions/0006-run-anywhere.md)) and `avd-current-state`'s `rebuild/scope.json` minimal-read surface.
2. **MIT core only; zero commercial SaaS coupling ([build-or-adopt.md](build-or-adopt.md)).**
   Every test, pack manifest, and adapter targets the open-source MIT `maester365/maester` module (`RequiresMaester: ">=3.0"`). Commercial Maester Cloud endpoints, tokens, or schemas are never referenced or required.
3. **Strict read-only scopes and zero remote fetches (`Network: []`).**
   `maester-pack.json` declares `Uses.Network = []` and strictly read-only `Uses.GraphScopes`. No test invokes `New-*`, `Set-*`, `Update-*`, `Remove-*`, or mutating Graph/ARM calls (only `GET`, Resource Graph `SELECT`/`PROJECT`, and Graph's read-only Conditional Access evaluation endpoint wrapped by `Test-MtConditionalAccessWhatIf`).
4. **Sovereign cloud (`usgov`) and zero-Actions parity ([Decision 0013](knowledge/decisions/0013-azure-us-government-and-gcc-high-support.md), [Decision 0032](knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md)).**
   Pack tests resolve first-party service principals dynamically (`servicePrincipals` by `appId` with graceful skip when absent in a tenant or sovereign cloud) and rely on Maester's active `Connect-Maester -Environment USGov -AzureEnvironment AzureUSGovernment` context rather than hardcoding `.com` URIs or requiring GitHub Actions.
5. **Allowlist-only `C34` redaction boundary.**
   Maester's built-in `-ExcludeAffectedObjects` and `-RedactUserIdentity AllOutputs` switches mask user accounts only; Azure subscription identifiers, policy names, and resource paths still appear in per-check detail text and instance titles. The BYO adapter MUST parse only an explicit field allowlist, drop all rich detail and tenant properties, collapse multi-instance outcomes into estate-level aggregates, and run `avd-current-state`'s regex leak scanner so any matching identifier aborts output.

---

## 2. Lane A: Standalone Maester Pack (`avd-ops.avd-security`)

### 2.1 Packaging & repository placement (post-Half A)

Publish the pack as a dedicated MIT repository (`avd-ops/maester-pack-avd`, outside the core `avd-current-state` / `avd-landing-zone` runtime) scaffolded with Maester 3.0's `New-MtPack` conventions:

- **Pack manifest (`maester-pack.json`):**
  - `$schema`: `https://maester.dev/schemas/maester-pack-1.0.json`
  - `Id`: `avd-ops.avd-security`
  - `Code`: `AVDOPS` (test IDs: `MP.AVDOPS.1001`–`MP.AVDOPS.1010`)
  - `License`: `MIT`
  - `RequiresMaester`: `>=3.0`
  - `Suites`: `["tests"]` (`tests/suite.json` with `Id: "AVDOPS.AvSecurity"`, `Name: "AVD and Windows 365 Security"`)
  - `Uses`:
    - `Services`: `["Graph", "Azure"]`
    - `GraphScopes`: `["Policy.Read.All", "Application.Read.All", "Directory.Read.All", "DeviceManagementConfiguration.Read.All", "DeviceManagementManagedDevices.Read.All", "CloudPC.Read.All"]`
    - `Network`: `[]`
    - `Modules`: `[]`
- **File format & encoding:** Native Maester 3.0 `[MaesterTest(...)]` tests (`Test.MP.AVDOPS.<NNNN>.ps1` + `Test.MP.AVDOPS.<NNNN>.md`, UTF-8 with BOM on `.ps1` files per `New-MtPack.ps1`). Native `[MaesterTest]` is chosen over Pester so tests run via `Invoke-Maester -Pack AVDOPS -SkipBuiltIn`, use Maester's built-in `Service` and `License` gating (cleanly skipping on Entra Free labs without raising errors), and translate directly to upstream `tests/maester/` PRs.
- **Supply-chain pinning:** Releases use immutable version tags (`v0.x.y`) with checksums / release attestations ([Decision 0008](knowledge/decisions/0008-code-signing.md)); docs instruct operators to inspect `maester-pack.json` and pin releases rather than blindly pulling mutable branches.

### 2.2 Test catalog (`MP.AVDOPS.*`)

Scope is strictly **security posture** across AVD, Windows 365, and Intune VDI configuration. Non-security operations (FSLogix capacity/latency, autoscale/FinOps, Insights RTT, deployment manifest diffs) remain exclusively in `avd-current-state` and `avd-assess`.

| Test ID | `Service` | `License` | Check summary | `avd-assess` check | Upstream `MT.*`? |
|---|---|---|---|---|---|
| `MP.AVDOPS.1001` | `Graph` | `AAD_PREMIUM` | Conditional Access What-If (`Test-MtConditionalAccessWhatIf`): non-exempt AVD user (`-IncludeApplications '9cdead84-a844-4324-93f2-b2e6bb768d07'`, `ClientAppType: 'mobileAppsAndDesktopClients'`) requires enforced MFA or auth strength | `asm-entra-ca-avd-mfa` | Yes |
| `MP.AVDOPS.1002` | `Graph` | `AAD_PREMIUM` | Conditional Access What-If: Windows Cloud Login first-party app enforces consistent MFA / compliant-device posture matching AVD Gateway (`9cdead84-...`) | `asm-entra-ca-avd-mfa` | Yes |
| `MP.AVDOPS.1003` | `Graph` | `AAD_PREMIUM` | Conditional Access What-If: simulated non-compliant Windows device (`-DevicePlatform 'windows' -DeviceInfo @{ isCompliant = 'false' }`) does not bypass AVD or Windows 365 access when compliance CA is expected | `asm-entra-ca-avd-compliant-device` | Pack-first |
| `MP.AVDOPS.1004` | `Graph` | `AAD_PREMIUM` | All enabled CA policies targeting AVD, Windows Cloud Login, or Windows 365 exclude at least one break-glass account/group (`excludeUsers` / `excludeGroups` non-empty) | `asm-entra-ca-break-glass-excluded` | Yes |
| `MP.AVDOPS.1005` | `Graph` | `None` | Windows 365 `virtualEndpoint/userSettings` policies disable local administrator (`localAdminEnabled == false`) | `asm-win365-no-local-admin` | Yes |
| `MP.AVDOPS.1006` | `Graph` | `None` | Windows 365 `virtualEndpoint/provisioningPolicies` enable Entra Single Sign-On (`enableSingleSignOn == true`) | `asm-win365-sso-enabled` | Yes |
| `MP.AVDOPS.1007` | `Graph` | `None` | Intune tenant `deviceManagement/settings` sets `secureByDefault == true` and platform filters separate `ServerRdsh` / `Cloud PC` from unfiltered `All Devices` assignments | `asm-intune-secure-by-default`, `asm-intune-assignment-filters-separate-platforms` | Pack-only |
| `MP.AVDOPS.1008` | `Azure` | `None` | AVD session host VMs (`Invoke-MtAzureResourceGraphRequest`) have zero attached Public IP addresses (`networkInterfaces` -> `publicIPAddress`) | `asm-network-no-host-public-ip` | Yes |
| `MP.AVDOPS.1009` | `Azure` | `None` | AVD session host VMs use Trusted Launch (`securityProfile.securityType == 'TrustedLaunch'` with `secureBootEnabled` and `vTpmEnabled`) | `asm-hosts-trusted-launch` | Yes |
| `MP.AVDOPS.1010` | `Azure` | `None` | AVD host pools set Entra SSO (`enablerdsaadauth:i:1` when Entra-joined) and disable unsafe RDP device redirection (`drivestoredirect:s:0`, `redirectclipboard:i:0`, `usbdevicestoredirect:s:0`) in `customRdpProperty` | `asm-entra-sso-enabled`, `asm-drive-usb-redirection-off` | Pack-only |

### 2.3 Conditional Access What-If mechanics (`MP.AVDOPS.1001`–`1003`)

Inspection of `Test-MtConditionalAccessWhatIf.ps1` reveals three operational constraints the pack MUST enforce:

1. **Explicit target user parameter (`TestSettings`):** `Test-MtConditionalAccessWhatIf` requires a mandatory `-UserId` GUID. Tests MUST NEVER guess a tenant user, hardcode a domain, or pick an arbitrary directory account (which may be a break-glass account, service account, or guest). Instead, `MP.AVDOPS.1001`–`1003` accept `[string]$TargetUserId` (GUID) via `maester-config.json` `TestSettings` (for a dedicated non-privileged AVD test persona) and skip cleanly with `Add-MtTestResultDetail -SkippedBecause Custom` when `$TargetUserId` is unset or invalid.
2. **Strict `enabled` vs `reportOnly` filtering:** `Test-MtConditionalAccessWhatIf` returns applied policies **including `enabledForReportingButNotEnforced` (report-only) and `disabled`**. Tests MUST verify `policyApplies -eq $true` AND `state -eq 'enabled'` before counting a policy as enforcing MFA or device compliance—report-only policies MUST NOT yield a false `Pass`.
3. **App-ID resolution guard:** Before calling What-If, each test resolves the Microsoft first-party service principals (AVD, Windows Cloud Login, Windows 365 per pinned `avd-assess` reference) via `servicePrincipals`. If the target principal is not provisioned in the tenant (e.g., Windows 365 not licensed or `Microsoft.DesktopVirtualization` not registered), the test skips cleanly rather than flagging a false failure.

---

## 3. Lane B: Optional Redacted BYO `C34` Adapter (`Import-AvdMaesterPosture.ps1`)

Following [Decision 0021](knowledge/decisions/0021-euc-score-byo-output-adapter.md)'s zero-bundling BYO provenance pattern:

- **Invocation & isolation:** Operators run Maester on their own workstation or runner (`PowerShell 7.4+`) exporting JSON via `-OutputJsonFile`, then pass that file offline to `Import-AvdMaesterPosture.ps1 -MaesterJsonPath <path> -OutputPath <path>`. The adapter is a pure offline `PowerShell 7.2+` JSON transform with zero network access, zero Graph/Az modules, and zero `Maester` imports.
- **Input allowlist & bounds:** Reject files larger than 25 MB. Read only top-level version/timestamp metadata and per-check `Id` (matching `^(MP\.AVDOPS|MT|EIDSCA|CISA|CIS)\.[A-Za-z0-9._-]+$`, stripping any trailing instance suffix), `Result`, `Severity`, and `SkippedBecause` reason code. Ignore all detail text, object arrays, parameters, and tenant metadata.
- **Estate rollup & `C34` emission:** Collapse multi-instance checks into one estate-level outcome (`fail` if any instance failed, `warn` if mixed/skipped, `pass` when all ran and passed), map recognized checks to `avd-assess` check IDs and `claimRef`s, and run the regex leak scanner before emitting `avd-security-posture/v1` (`mode: "maester-byo"`, `extensions.maesterByo: { maesterVersion, packId, packCode, exportSha256, inputRedacted: true }`).

---

## 4. Lane C: Selective Upstream Contributions (`maester365/maester`)

After the `MP.AVDOPS.*` Pack passes offline tests and lab validation, cherry-pick universally applicable security checks (`MP.AVDOPS.1001`, `1002`, `1004`, `1005`, `1006`, `1008`, `1009`) for upstream PRs to `maester365/maester` (`tests/maester/entra/`, `tests/maester/intune/`, `tests/maester/azure/`).

- Submit under the maintainer's personal GitHub account per `credits.json` conventions.
- Omit `avd-ops`-specific check IDs (`asm-*`) and contract references so upstream tests match Maester's attribute rubric and repository layout tests.
- Keep upstream PR descriptions and test fixtures strictly public-safe per [guardrails.md](guardrails.md).

---

## 5. Red-team checklist (for adversarial review before build)

Before moving from `draft` to implementation after Half A, reviewers should attack this spec on six axes:

1. **Data leakage (`C34` BYO adapter):** Can any Maester JSON field carry subscription identifiers, tenant domains, policy names, or user principal names past the field filter and regex guard?
2. **Conditional Access What-If false passes & blast radius:** Does `MP.AVDOPS.1001`–`1003` handle `enabledForReportingButNotEnforced`, excluded user groups, guest users, legacy client app types (`browser` vs `mobileAppsAndDesktopClients`), and Entra Free (`AAD_PREMIUM` missing) without false `Pass` verdicts or Graph throttling?
3. **Supply-chain & pack execution safety:** What prevents a compromised upstream pack update or unpinned `Install-MtPack` call from running unreviewed PowerShell on an operator workstation?
4. **Sovereign cloud (`usgov`) divergence:** Do the first-party app principals and `Test-MtConditionalAccessWhatIf` behave identically on `graph.microsoft.us`, and do tests skip cleanly when unsupported?
5. **Scope & read-only boundary (`avd-current-state` vs Pack):** Could `Uses.GraphScopes` trigger admin-consent fatigue, or could future `avd-current-state` PRs accidentally couple to `Maester`?
6. **License & commercial neutrality:** Does anything imply commercial Maester Cloud dependency or violate [Decision 0036](knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md) / [build-or-adopt.md](build-or-adopt.md)?

---

## 6. Post-Half-A implementation & verification sequence

1. Complete [Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) Half A core proof runs (`A0`–`A2`).
2. Perform red-team review on this spec and update it with any resolved issues prior to implementation.
3. Create `avd-ops/maester-pack-avd` using `New-MtPack`, add `MP.AVDOPS.1001` through `MP.AVDOPS.1010`, and run offline checks with mocked Graph, Resource Graph, and Conditional Access What-If test cases.
4. Build `Import-AvdMaesterPosture.ps1` with negative leak checks and `avd-security-posture/v1` schema validation.
5. Verify against a lab tenant, record redacted evidence, and open selected `MT.*` PRs upstream in `maester365/maester`.
