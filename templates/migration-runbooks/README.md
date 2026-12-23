# Wave Runbook Package Templates

Personal project, not for production, as is. Not affiliated with, endorsed by, or supported by the author's employer, Liquidware, ServiceNow, or Microsoft.

Zero-PII, pure-ASCII starter templates implementing the **Wave Runbook Package** pattern from [ADR 0063](../../docs/knowledge/decisions/0063-open-source-near-zero-avd-migration-factory.md) and the [AVD Migration Playbook](../../docs/knowledge/getting-started/migration-playbook.md).

Rather than rebuilding SaaS email, ITSM, or RAID control planes, these templates adapt Microsoft's free starting points (Cloud Adoption Framework, Well-Architected Safe Deployment Practices, Windows 365 Planning and Operations Guides, and ITIL 4 change practices) into four portable files rendered per wave for tools organizations already own.

## Files in this package

| Template file | Rendered per-wave filename | Purpose |
|---|---|---|
| `wave-mop.md` | `wave-mop.md` | Cutover Runbook (MOP) with preconditions, smoke tests, first-target-write PONR, and rollback triggers |
| `cab-change-package.md` | `cab-change-package.md` | Human-readable Go/No-Go CAB summary referencing the existing ITSM ticket and manifest SHA-256 |
| `cab-change-package.template.json` | `cab-change-package.json` | Canonical zero-PII Go/No-Go evidence packet aligned with the 5+2 ITSM Change-Gate adapter |
| `rollout-communications.md` | `rollout-communications.md` | Three-phase end-user communications (`kickoff`, `pilot`, `onboarding`, `T+3d`, plus deferral and rollback) with `avd-linecheck` link |
| `hypercare-bau-handoff.md` | `hypercare-bau-handoff.md` | Hypercare brief, Day-1 service-desk cheat sheet, `C30` infra parity summary, straggler/dual-access checklist, and service-owner BAU sign-off |

## Two ways to use these templates

1. **Standalone copy-paste (`$0`, zero tooling):** Copy the files into your wave folder, search/replace every `{{TOKEN}}` with wave values, and attach `cab-change-package.json` to your existing ITSM change ticket (GitHub Issues, Jira Service Management, Power Platform Approvals, ServiceNow, or a local review log).
2. **Layer B local rendering (`migration-factory/`):** Run `avdmf bind` or `avdmf runbooks` to render every wave's package locally into `<output>/runbooks/<wave-id>/` from an approved `C14` manifest and `avd-wave-plan/v1` plan:

```powershell
# Standalone runbook rendering (no Bicep parameter generation)
Set-Location ./migration-factory
$env:PYTHONPATH = "src"
py -3 -m avdmf.cli runbooks `
  --engagement ./run/engagement `
  --vault ./run/vault `
  --output ./run/bound
```

## Optional local vault metadata (`vault.json`)

Layer B reads optional local operational metadata from `vault.operations` so human contact strings and wave schedules stay outside Layer A:

```json
{
  "operations": {
    "helpdeskContact": "<service-desk-contact>",
    "dailyOpsOwners": "<owner-role-1>, <owner-role-2>",
    "linecheckUrl": "https://avd-ops.app/linecheck/",
    "itsmProvider": "github-native",
    "waveSchedules": {
      "wave-00": {
        "cutoverWindowUtc": "2027-01-16T02:00:00Z/2027-01-16T06:00:00Z",
        "changeTicketId": "CHG-000100",
        "hypercareWindow": "T+0 to T+5 business days"
      }
    }
  }
}
```

## Layer A vs. Layer B privacy boundary

- **`cab-change-package.json` is strictly Layer A safe (zero PII):** Never place tenant IDs, subscription IDs, emails, UPNs, IP addresses, UNC paths, or user/host names inside it. The Layer B renderer runs a fail-closed redaction guard before writing `cab-change-package.json`.
- **Operational Markdown files live in Layer B (local operator workspace):** Local service-desk contacts, named owner roles, and change-ticket IDs belong in your private workspace or ITSM system, never in a public repository.
- **Keep general RAID ledgers in existing tools:** Use Azure DevOps, GitHub Issues, Jira, or your existing risk register structured with Microsoft CAF risk fields rather than maintaining a competing ledger here.
