# Hypercare and BAU Handoff: {{WAVE_ID}}

> **Personal project, research only, not for production, no warranty.**
> Not affiliated with, endorsed by, or supported by the author's employer, Liquidware, ServiceNow, or Microsoft.
> Adapted from Microsoft CAF Stabilization and Operational Handoff and the Windows 365 Operations Guide (`daily-ops-ownership`).

## 1. Hypercare ownership and cadence

| Field | Value |
|---|---|
| Estate / Engagement | `{{ESTATE_ID}}` / `{{ENGAGEMENT_ID}}` |
| Wave / Ring | `{{WAVE_ID}}` / `{{RING}}` (`{{USER_COUNT}}` users) |
| Target Pool / Stamp | `{{TARGET_POOL_ID}}` (`{{STAMP_ID}}`) |
| Source Pool (Preserved) | `{{SOURCE_POOL_ID}}` |
| Hypercare Window | `{{HYPERCARE_WINDOW}}` |
| Named Daily Ops Owners (min. 2) | {{DAILY_OPS_OWNERS}} |
| Service Desk Contact | {{HELPDESK_CONTACT}} |
| Change Ticket Reference | `{{CHANGE_TICKET_ID}}` |

Review monitoring insights, alerts, service health notifications, and Message Center changes daily during hypercare, then transition to the recurring daily-to-annual operational cadence.

## 2. Day-1 service-desk cheat sheet

| Symptom | First check | Escalation trigger |
|---|---|---|
| Slow connect, lag, or drops | Ask user to run {{LINECHECK_URL}} and check RTT/jitter/proxy notes | Multiple users on same region/stamp, or packet loss/gateway timeout |
| Temporary profile or profile attach error | Confirm session host FSLogix status and check for stale lock on target share | More than one user hitting attach error or storage auth failure |
| Sign-in or MFA/Conditional Access loop | Check Entra sign-in logs for policy block on AVD client/host app | Systemic CA block affecting wave cohort |
| App missing or fails to launch | Verify user group assignment on `{{TARGET_POOL_ID}}` and app packaging status | Core wave-critical app blocked after assignment check |
| Host unhealthy or unreachable | Check session host registration and drain state; do not delete source hosts | Capacity drop below minimum active host count |

## 3. Infrastructure parity (`C30` verify report)

Keep infrastructure parity strictly separate from service-owner BAU acceptance below.

- **Expected contract:** `avd-verify-report/v1` (`C30`)
- **Current status:** `{{C30_VERIFY_STATUS}}`
- **Command:** `py -3 -m avdmf.cli verify --engagement <dir> --wave <n>`
- **Drift-vs-prediction check:** If Wave `N+1` is held, record separately whether the variance came from (a) a failed sizing prediction, (b) changed workload/image conditions, or (c) client network conditions.
- **Identity and policy parity check:** Confirm Conditional Access, Intune/GPO policy, drive/printer mapping, and OneDrive KFM parity (metrics that CPU and RTT alone do not detect).

## 4. Partial-wave stragglers and zombie dual-access revocation

Model realistic user states rather than binary pass/fail (`not-scheduled`, `deferred`, `attempted`, `partial`, `accepted`, `rolled-back`, `unresolved`).

| Check | Status | Notes |
|---|---|---|
| Deferred or partial users assigned to follow-up wave | [ ] Pending | Carry stragglers forward explicitly |
| Unresolved incidents linked in ITSM / RAID tool | [ ] Pending | Reference `{{CHANGE_TICKET_ID}}` |
| Legacy access revoked for `accepted` users | [ ] Pending | Prevent silent dual-access cost |
| Zero-session inactivity verified over full business cycle | [ ] Pending | Required before running `{{DECOMMISSION_SCRIPT}}` |
| Source backup / final snapshot confirmed | [ ] Pending | Never delete the last copy |

## 5. Service-owner BAU acceptance sign-off

No universal synthetic exit score replaces accountable human ownership. Record sign-off below only after both infrastructure parity (`C30`) and day-to-day operational readiness are satisfied.

| Acceptance criterion | Owner role | Decision | Date (UTC) |
|---|---|---|---|
| `C30` infrastructure parity reviewed (pass or accepted variance) | Technical Lead | Pending | TBD |
| Hypercare open Sev-1 / Sev-2 defects cleared | Support Lead | Pending | TBD |
| Daily ops owners trained and alert routing verified | Operations Lead | Pending | TBD |
| Dual-access revocation and source retirement gate documented | FinOps / Change Owner | Pending | TBD |
| Formal transition to BAU operations accepted | Service Owner | Pending | TBD |
