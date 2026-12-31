---
title: "Near-zero security posture and detection validation"
summary: "Operator runbook, AVD threat coverage matrix, incremental-cost and sovereign capability tables, preflight checklist, and external tool decay rules"
topic: "getting-started"
status: "verified"
canonical: https://avd-ops.dev/docs/getting-started/near-zero-security-validation.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/getting-started/near-zero-security-validation.md
---

# Near-zero security posture and detection validation

Establish repeatable AVD security posture assurance and gated sandbox detection validation at near-zero incremental cost. Not a penetration test or compliance attestation.

Community research project, not for production, provided as is; not affiliated with the author's employer or Microsoft. Test in a dedicated lab subscription (and a dedicated lab tenant for identity or Tenant Root drills). Contributions, corrections, and forks are welcome on [GitHub](https://github.com/avd-ops/avd-ops).

The normative source-of-truth references, gap definition, and methodology step live in [avd-toolkit (`standards/`)](../repos/avd-toolkit.md) (`gaps/safe-near-zero-security-validation.md` and `methods/security.md` step 14). For threat starting points and active defense design, see [defensive minimalism and LASR](../concepts/defensive-minimalism-lasr.md), [DART agentic containment and recovery](../concepts/dart-agentic-containment-recovery.md), and [Decision 0047](../decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md).

## Incremental cost and entitlement taxonomy

"Near-zero" means **near-zero incremental expenditure**, not zero total licensing or operating cost.

Classify every tool and assessed capability using one of five states so missing entitlements never masquerade as free coverage:

- **Included:** Already covered by the customer's existing Microsoft entitlements.
- **Free:** No additional paid license required.
- **Metered:** Usage can produce incremental Azure charges (compute, Log Analytics ingestion, storage, or graph DB hosting).
- **Conditional:** Depends on environment or existing licensing (such as Entra ID P1 or P2 for Conditional Access, What-If, and risk policies).
- **Paid-only:** Unavailable under the near-zero baseline assumptions.

| Component | Class | License | Cost state | Notes |
|---|---|---|---|---|
| `avd-inspect` | Core (read-only) | MIT | `Free` | AVD control-plane collector producing redacted `C11` and `C34` reports. |
| `PSRule for Azure` | Core (shift-left IaC) | MIT | `Free` | Runs in CI on `avd-toolkit/deploy/` templates before deployment. |
| Azure Resource Graph & Azure Policy audit | Core (native) | Azure platform | `Included` / `Free` | Audit evaluation is free; remediation or Machine Configuration can be `Metered`. |
| Defender for Cloud -- Foundational CSPM | Core (native) | Azure platform | `Free` | GA in Commercial and Azure Government; MCSB recommendations and Secure Score only (**raises no threat alerts**). |
| [Prowler](https://github.com/prowler-cloud/prowler) | Class A (optional) | Apache-2.0 | `Free` | Non-AVD Azure substrate checks only (no Desktop Virtualization checks). |
| [Maester](https://github.com/maester365/maester) | Class A (optional) | MIT (core) | `Free` / `Conditional` | Entra ID and Conditional Access What-If require Entra ID P1/P2; Maester Cloud is separate commercial SaaS ([Decision 0037](../decisions/0037-maester-companion-and-custom-test-pack.md)). |
| [CISA ScubaGear](https://github.com/cisagov/ScubaGear) | Class A (optional) | CC0-1.0 | `Free` / `Conditional` | Optional only when CISA SCuBA baseline alignment is explicitly required. |
| [AzureHound](https://github.com/SpecterOps/AzureHound) + [BloodHound CE](https://github.com/SpecterOps/BloodHound) | Class A (opt-in analyst lane) | GPL-3.0-or-later CLI / Apache-2.0 UI | `Free` / `Metered` | External CLI only (never embedded in MIT repos); hosting graph DB and Postgres adds local or `Metered` compute/storage. |
| [Stratus Red Team](https://github.com/DataDog/stratus-red-team) | Class B (gated sandbox) | Apache-2.0 | `Free` / `Metered` | Ephemeral sandbox resources and funded detection stack incur metered spend; Commercial Azure SDK defaults only. |
| [Atomic Red Team](https://github.com/redcanaryco/atomic-red-team) | Class B (gated sandbox) | MIT | `Free` / `Metered` | Ephemeral sandbox session host and Log Analytics/Defender telemetry incur metered spend. |
| Defender CSPM / Defender for Servers / Sentinel | Outside baseline | Commercial Microsoft plan | `Paid-only` / `Metered` | Optional funded add-ons; never required for baseline posture assurance. |

## AVD threat coverage matrix

Map each AVD threat surface to its actual evidence and residual gap so posture checks are never mistaken for penetration testing.

| Threat / Surface | Control | Tool(s) | Evidence | Residual gap (not proven) |
|---|---|---|---|---|
| AVD control-plane and host-pool posture | Trusted Launch, Encryption at Host, Private Link, RDP properties, diagnostics | `avd-inspect` (`C11`/`C34`) + `PSRule for Azure` (pre-deploy) | Redacted `C11`/`C34` snapshot and CI pass | Inside-OS host drift not visible to control-plane `GET` calls. |
| Azure subscription substrate | IAM, Key Vault, Storage, Network, Policy, Recovery, Defender plans | Foundational CSPM (`Free`) + optional `Prowler` | Secure Score, MCSB recommendations, local JSON | Overlapping recommendations if both run; no continuous agentless VM disk CVE or secrets scanning without paid Defender CSPM. |
| Entra ID, Conditional Access, break-glass, and M365 baselines | MFA, break-glass exclusions, legacy auth blocks, SCuBA baselines | `avd-inspect` (static Graph `GET`) + optional `Maester` OR `ScubaGear` | Redacted `C11` + local report (pick one authoritative Entra owner) | `Conditional` on Entra ID P1/P2; What-If proves sampled personas only. |
| Entra ID and Azure RBAC privilege-escalation paths | Shortest-path role and app-ownership review | Opt-in `AzureHound` + `BloodHound CE` (external CLI) | Local analyst graph queries | Cloud-only (hybrid AD paths require on-premises collectors outside scope); raw graph DB is a crown-jewel local artifact. |
| Control-plane threat detection readiness | Bastion links, VM Run Command, Storage SAS/disk export, Tenant Root RBAC, Entra app backdoors | Gated Class B `Stratus Red Team` (Commercial sandbox; **dedicated sandbox tenant** for Entra/Tenant Root techniques) | Activity Log correlated by `x-ms-client-request-id` + funded SIEM/Defender alerts | `Unsupported` in `usgov`; Foundational CSPM raises no alerts; Commercial drills do not prove Government detections. |
| Session-host guest telemetry and Gap D canary lures | Windows Events `4663`, `4688`, `4104`, and in-session SACL/XPath lures | Gated Class B `Atomic Red Team` (isolated sandbox host only) | Windows Security/PowerShell events and DCR/AMA ingestion | Validates telemetry forwarding only, not multi-step adversary chaining. |
| Unassessed AVD exploitation surfaces | Explicitly outside near-zero automated tooling | None (`Not Assessed`) | None | RDP/session escapes, clipboard/drive redirection pivots, running-host local admin sprawl, FSLogix NTFS ACL and profile-container theft, Entra Kerberos/storage-key abuse, hybrid AD lateral movement, and chained misconfigurations (require dedicated host audits or an independent human penetration test per `PV-7`). |

## Evidence completeness rules

The biggest false-confidence risk is producing a reassuring report from incomplete evidence.

- Never collapse missing permissions, missing entitlements (such as Entra ID P1/P2), unsupported APIs, collection errors, stale evidence, or excluded scope into zero findings.
- Do not divide passed checks by determinate checks to publish an inflated pass percentage that hides unassessed or indeterminate requirements.
- Report determinate versus indeterminate coverage explicitly alongside every `Not Assessed` surface from the coverage matrix above.
- Defer any `C34` external-runner ingestion adapter until at least one manual operator run demonstrates the real output fields worth ingesting.

## Sovereign cloud capability matrix

Keep **Azure Commercial**, **Azure Government**, **Microsoft 365 GCC High**, and **DoD** distinct. Upstream endpoint selectors are not evidence of parity.

Capability states: `Documented` (upstream claims support), `Verified` (confirmed in that environment and version), `Partial` (known limitations), `Unsupported` (excluded by authoritative source), `Unknown` (insufficient evidence).

| Tool / Capability | Azure Commercial | Azure Government | M365 GCC High | DoD | Notes |
|---|---|---|---|---|---|
| `avd-inspect` | `Verified` | `Documented` | `Documented` | `Unknown` | Core C11/C26 cloud-profile mapping; Gov live verification tracked separately. |
| Defender Foundational CSPM | `Verified` | `Documented` | N/A (Azure plane) | `Unknown` | GA in Commercial and Azure Government per Microsoft support matrix; posture only. |
| Defender CSPM Attack Path Analysis | `Documented` | `Unsupported` | N/A (Azure plane) | `Unsupported` | Unavailable in Azure Government; do not infer parity from Commercial results. |
| `Prowler` (`AzureUSGovernment`) | `Verified` | `Documented` | N/A (Azure plane) | `Unknown` | Commercial `v5.55.0` lab-verified (`0` AVD checks); endpoint selector exists upstream for Gov. |
| `Maester` (`USGov`) | `Verified` | N/A (Graph plane) | `Documented` | `Unknown` | Commercial `v3.0.0` lab-verified (telemetry disabled, minimal Graph scopes); GCC High not yet lab-verified. |
| `CISA ScubaGear` | `Documented` | N/A (Graph plane) | `Documented` | `Documented` | Optional only when SCuBA alignment is required; not yet lab-verified here. |
| `AzureHound` (`usgovl4` / `usgovl5`) | `Documented` | `Documented` | `Documented` | `Documented` | Opt-in external analyst lane; functional sovereign coverage not yet lab-verified. |
| `Stratus Red Team` | `Documented` | `Unsupported` | `Unsupported` | `Unsupported` | Provider uses Commercial Azure SDK defaults; **no Gov control-plane emulation**. |
| `Atomic Red Team` (guest OS) | `Documented` | `Documented` | N/A (host OS) | `Documented` | Cloud-agnostic host tests inside isolated sandbox VMs only. |

Azure Government currently gets posture checks plus isolated sandbox host telemetry, with **no control-plane detection emulation**. Commercial sandbox drills never prove Government detection effectiveness.

## Operator preflight checklist

Read-only does **not** mean production-safe. Production eligibility belongs to an approved, versioned execution profile, not a tool name.

1. **Microsoft Rules of Engagement:** Confirm scope complies with the [Microsoft Cloud Unified Penetration Testing Rules of Engagement](https://www.microsoft.com/msrc/pentest-rules-of-engagement) and [Azure penetration testing guidance](https://learn.microsoft.com/azure/security/fundamentals/pen-testing): no DoS/DDoS without Microsoft-approved simulation partners, no excessive-traffic fuzzing, no third-party credentials, and stop immediately to report to MSRC if you hit a Microsoft platform vulnerability.
2. **Scoped roles and app consent:** Request time-bounded, least-privilege read-only roles (`Reader`, `Desktop Virtualization Reader`, minimal Graph read scopes). Record and revoke any Entra app registration consent created for an assessment.
3. **SOC and canary deconfliction:** Notify SOC and Defender administrators before running `Prowler`, `Maester`, `ScubaGear`, or `AzureHound` -- broad enumerators resemble attacker reconnaissance and can trigger alerts or ARM/Graph `429` throttling. Treat `avd-security-canary=true` as metadata, not an enforceable boundary on third-party tools; verify exclusions explicitly and record excluded canaries as reduced assessed scope.
4. **Data boundary and CUI handling:** `.gitignore` is not a confidentiality boundary. Minimize collection and persistence; run sovereign (`usgov` or GCC High) collection only on boundary-compliant, disk-encrypted hosts with defined retention and disposal. Disable upstream telemetry where supported (for Maester, set `$env:MAESTER_DISABLE_TELEMETRY = '1'` and pass `-DisableTelemetry -SkipVersionCheck`). Never paste raw unredacted exports into LLMs, issues, or public repos.
5. **Class B sandbox gate (only when running detection drills):** Require a **dedicated sandbox tenant** -- never a shared-tenant subscription -- for any Entra ID or Tenant Root RBAC technique. Name the funded detection stack under test, complete the pre-queue planning card in [sandbox batches](../concepts/sandbox-batches.md#0-plan-the-validation-run-before-queueing), obtain a written cost estimate and owner approval (`go batch <id> $<total>`) before metered deployment, and verify Terraform teardown, resource-group deletion, and zero lingering meters immediately after detonation.
6. **Host runtime caveats:** `Prowler 5.55.0` returns exit code `3` when `FAIL` findings exist (expected, not a crash) and hits Windows `MAX_PATH` under deep Python cache paths when `LongPathsEnabled=0` (use a short virtual environment or enable Windows long paths). `Maester 3.0.0` no longer requires `Install-MaesterTests` (built-in tests run from any folder); on hosts with `Pester 6.x` installed, import `Pester 5.x` before `Maester`.

## Start with the core read-only check ($0)

Review the pinned methodology and gap record from [avd-toolkit (`standards/`)](../repos/avd-toolkit.md) before selecting any optional external companion, then run [avd-inspect](../repos/avd-inspect.md) for your redacted `C11` and `C34` snapshot.

```powershell
if (-not (Test-Path ~/avd-toolkit/.git)) { git clone https://github.com/avd-ops/avd-toolkit.git ~/avd-toolkit }
Set-Location ~/avd-toolkit; git checkout -q main; git pull -q --ff-only
Set-Location ./standards
Get-Content gaps/safe-near-zero-security-validation.md
```

## External tool intake and decay policy

Every external companion referenced here requires an owner, a pinned commit in [avd-toolkit (`standards/`)](../repos/avd-toolkit.md), a last-verified date per cloud environment, and an automatic removal trigger.

| Tool | Class and status | License | `standards/` reference | Last verified (Commercial / Gov) | Owner | Removal trigger |
|---|---|---|---|---|---|---|
| `Prowler` | Class A -- optional | Apache-2.0 | `prowler-azure` | `Verified` (`v5.55.0`, 2026-12-22) / Gov not lab-verified | Repo maintainer | Unmaintained > 12 months, incompatible license change, unresolved auth/API break > 90 days, or superseded by native free capability. |
| `Maester` | Class A -- optional | MIT (core) | `maester` | `Verified` (`v3.0.0`, 2026-12-22) / GCC High not lab-verified | Repo maintainer | Same decay trigger, or default telemetry/scope becomes non-disableable. |
| `CISA ScubaGear` | Class A -- optional | CC0-1.0 | `scubagear` | `Documented` (pin read 2026-12-22) / not lab-verified | Repo maintainer | Same decay trigger, or SCuBA baseline superseded. |
| `AzureHound` + `BloodHound CE` | Class A -- opt-in analyst | GPL-3.0-or-later CLI / Apache-2.0 UI | `azurehound` | `Documented` (pin read 2026-12-22) / not lab-verified | Repo maintainer | Same decay trigger, or redistribution/license risk changes. |
| `Stratus Red Team` | Class B -- gated Commercial sandbox | Apache-2.0 | `stratus-red-team` | `Documented` (pin read 2026-12-22) / `Unsupported` | Repo maintainer | Same decay trigger, or loss of correlation-ID / cleanup guarantees. |
| `Atomic Red Team` | Class B -- gated sandbox host | MIT | `atomic-red-team` | `Documented` (pin read 2026-12-22) / `Documented` | Repo maintainer | Same decay trigger, or technique cleanup stops restoring baseline state. |

## Explicit limits of near-zero tooling

State these limits plainly wherever this runbook is shared so stakeholders never mistake posture tooling for full penetration testing or compliance attestation.

- Free read-only control-plane tools do not replace continuous agentless VM disk CVE and secrets scanning (paid Defender CSPM or commercial CNAPP; the near-zero alternative is scheduled guest-side image and OS scanning).
- Automated tools (free or paid) do not replace an independent human third-party penetration test when formal compliance attestation requires one (`ref:mcsb-posture-vulnerability-management#PV-7`).
- Excluded or superseded prior art (`ROADtools`, `ScoutSuite`, `Stormspotter`, `MicroBurst`, `PowerZure`, `AADInternals`, `Nuclei`, `OWASP ZAP`) is tracked in [build-or-adopt](https://github.com/avd-ops/avd-ops/blob/main/docs/build-or-adopt.md) and `avd-toolkit/standards/`.
