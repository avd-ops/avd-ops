---
title: "0037. Position Maester as an optional companion and planned custom AVD test pack"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0037-maester-companion-and-custom-test-pack.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0037-maester-companion-and-custom-test-pack.md
---

# 0037. Position Maester as an optional companion and planned custom AVD test pack

Keep Maester (MIT) outside the core runtime loop as a tenant-wide companion, and queue an optional custom AVD test pack behind [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) Half A.

## Context and Problem Statement

Should `avd-ops` embed Maester inside `avd-current-state` or `avd-landing-zone`, ignore it, or integrate it as an optional companion and custom test pack?

[avd-current-state](../repos/avd-current-state.md) collects read-only AVD and five-control-plane evidence (`C11`) and emits redacted security posture (`C34` via `Export-AvdSecurityPosture.ps1`) using Azure Cloud Shell primitives (`PowerShell 7.2+`, `az rest`, `az graph query`), while [avd-assess](../repos/avd-assess.md) maps AVD-specific methodology. [Maester](https://github.com/maester365/maester) is an MIT-licensed (`LICENSE` checked 2026-12-12) test automation framework covering broad Microsoft 365, Entra ID, Intune, Defender, and Azure security baselines (CIS, CISA SCuBA, EIDSCA) plus Conditional Access What-If simulation (`Test-MtConditionalAccessWhatIf`), with a separate commercial SaaS offering (Maester Cloud). How does Maester fit without breaking `avd-current-state`'s minimal Cloud Shell footprint, read-only guards, or redaction boundary?

## Considered Options

Three options were weighed.

- **Embed `Invoke-Maester` inside `avd-current-state` or `avd-landing-zone/planes/security/`:** Pulls `PowerShell 7.4+`, `Microsoft.Graph.Authentication` (`>= 2.27.0`), compiled `lib/Maester.Engine.dll`, broad Graph scopes (`Get-MtGraphScope`), and unredacted object-level findings into the core collector, working against [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) consolidation.
- **Ignore Maester completely:** Avoids external dependencies, but misses an opportunity to point operators to a mature MIT tenant-wide runner and leaves AVD Conditional Access What-If simulation uncovered.
- **Position Maester as an optional companion now and build an optional custom AVD test pack + BYO adapter after Half A:** Preserves zero runtime dependencies in core repos while capturing Maester's strengths cleanly across the contract boundary.

## Decision Outcome

Chosen option: **"Position Maester as an optional companion now and build an optional custom AVD test pack + BYO adapter after Half A"**.

Why: Maester excels at broad M365 and Entra tenant hygiene and Graph Conditional Access What-If simulation, whereas `avd-current-state` and `avd-assess` are built for AVD-specific posture, Cloud Shell zero-install ergonomics, and strictly redacted `C11`/`C34` telemetry with no tenant IDs, UPNs, or policy names.

### 1. Core runtime and licensing boundaries

- **Zero core dependency ([Decision 0003](0003-the-family-ends-at-its-contracts.md), [build-or-adopt.md](https://github.com/avd-ops/avd-ops/blob/main/docs/build-or-adopt.md)):** Neither `avd-current-state` nor `avd-landing-zone` imports, installs, or invokes `Maester`, `Microsoft.Graph.Authentication`, or `Pester` at runtime, preserving `PowerShell 7.2+` Cloud Shell execution ([Decision 0006](0006-run-anywhere.md)) and `rebuild/scope.json` minimal-read guarantees.
- **MIT core only:** Guidance, adapters, and future custom tests target the open-source MIT `maester365/maester` module only, never requiring commercial Maester Cloud services.
- **No raw report ingestion:** Maester reports list affected tenant objects (UPNs, app IDs, policy names, subscription IDs). Raw Maester JSON or HTML output never enters `avd-ops` portals or `avd-second-brain`.

### 2. Complementary guidance and planned post-Half-A deliverables

- **Complementary baseline role:** `avd-assess` keeps focus on AVD and Windows 365 desktop posture (`entra.md`, `intune.md`, `security.md`) and cites Maester for general tenant-wide M365/Entra/Defender baselines (`EIDSCA`, `CISA`, `CIS`) instead of duplicating hundreds of non-AVD tenant checks.
- **Planned custom AVD test pack (after [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) Half A):** Once core Half A deploy, drift, and recovery proofs pass, add an optional standalone custom Maester test pack targeting AVD gaps that static Graph `GET` checks cannot simulate—specifically `Test-MtConditionalAccessWhatIf` verification across AVD (`9cdead84-a844-4324-93f2-b2e6bb768d07`) and Windows Cloud Login app IDs, MFA/authentication strength, compliant-device enforcement, and emergency-access exclusions.
- **Optional redacted BYO adapter (after Half A):** Follow [Decision 0021](0021-euc-score-byo-output-adapter.md)'s zero-bundling BYO provenance pattern so operators who run `Invoke-Maester -OutputJsonFile` locally can optionally map redacted pass/fail summary counts into `C34` (`avd-security-posture/v1`) without shipping Maester inside `avd-current-state`.
- **Sovereign cloud and non-Actions parity:** Both the custom test pack and BYO adapter must support `AzureUSGovernment` / GCC High (`Connect-Maester -Environment USGov -AzureEnvironment AzureUSGovernment` or `-SkipGraphConnect`, [Decision 0013](0013-azure-us-government-and-gcc-high-support.md)) and run standalone without GitHub Actions ([Decision 0032](0032-decouple-adopter-operations-from-github-actions.md)).

### Consequences

- Good, because `avd-current-state` keeps its minimal Cloud Shell footprint, `rebuild/scope.json` read-only guard, and zero-PII redaction pipeline intact.
- Good, because `avd-assess` avoids reinventing broad M365/Entra tenant hygiene checks while gaining a clear post-Half-A path for AVD Conditional Access What-If testing.
- Bad, because operators wanting both AVD posture and full M365 tenant baselines run `avd-current-state` and Maester as two separate commands until the optional BYO adapter lands.

## More Information

Related governance records, prior art, and deferred work tracking.

- Decision criteria and prior-art log: [build-or-adopt.md](https://github.com/avd-ops/avd-ops/blob/main/docs/build-or-adopt.md) and `credits.json` (`prior_art`).
- Technical specification (red-team hardened, gated behind Half A and `C34` `v1.1`): [maester-pack-and-adapter-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/maester-pack-and-adapter-spec.md).
- Deferred execution gate: [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) Half A and [Roadmap](../roadmap.md).
- BYO provenance precedent: [Decision 0021](0021-euc-score-byo-output-adapter.md) (`euc-score-byo`).
- Sovereign cloud and zero-Actions parity: [Decision 0013](0013-azure-us-government-and-gcc-high-support.md) and [Decision 0032](0032-decouple-adopter-operations-from-github-actions.md).
