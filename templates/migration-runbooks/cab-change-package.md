# CAB Change Package: {{WAVE_ID}}

> **Personal project, research only, not for production, no warranty.**
> Not affiliated with, endorsed by, or supported by the author's employer, Liquidware, ServiceNow, or Microsoft.
> Human-readable summary accompanying `cab-change-package.json` for your existing ITSM change ticket (5+2 Change-Gate adapter).

## 1. Change summary

| Field | Value |
|---|---|
| Estate / Engagement | `{{ESTATE_ID}}` / `{{ENGAGEMENT_ID}}` |
| Wave / Ring | `{{WAVE_ID}}` / `{{RING}}` |
| Scope | `{{USER_COUNT}}` users moving `{{SOURCE_POOL_ID}}` -> `{{TARGET_POOL_ID}}` (`{{STAMP_ID}}`) |
| Strategy / Profile Path | `{{MIGRATION_STRATEGY}}` / `{{PROFILE_PATH}}` |
| Signed Manifest SHA-256 | `{{MANIFEST_SHA256}}` |
| ITSM Provider / Ticket ID | `{{ITSM_PROVIDER}}` / `{{CHANGE_TICKET_ID}}` |
| Proposed Window (UTC) | `{{CUTOVER_WINDOW_UTC}}` |
| Canonical Evidence JSON | `cab-change-package.json` (`avd-cab-change-package/v1`) |

## 2. Readiness and risk posture

- **Four-Factor Constraints:** `{{CONSTRAINTS_SUMMARY}}`
- **Capacity State:** Verify `capacity-validated` before CAB approval (quota approval alone does not guarantee regional SKU availability).
- **Pre-Check Link:** `{{LINECHECK_URL}}`
- **Dual-Gate Approval:** Both the ITSM Change-Gate (`isInChangeWindow("{{CHANGE_TICKET_ID}}")`) and the out-of-band operator execution gate must approve; neither can bypass the other.

### Active expiring waivers

{{WAIVERS_SECTION}}

### Solver warnings carried into CAB review

{{WARNINGS_SECTION}}

## 3. Backout and Point of No Return (PONR)

- **PONR Policy:** {{PONR_POLICY}}
- **Rollback Script:** `{{ROLLBACK_SCRIPT}}`
- **Data Protection:** Source pool `{{SOURCE_POOL_ID}}` and source profile containers remain preserved during cutover and hypercare. Decommissioning requires separate verification (`C30`), access revocation, and a full business cycle of zero-session inactivity.

## 4. Verification and PIR closure

- Post-cutover verification emits `C30` (`avd-verify-report/v1`) separating sizing-prediction errors from workload, image, or network drift.
- Post-Implementation Review (PIR) writes the structured outcome back to `{{CHANGE_TICKET_ID}}` via `recordOutcome(id, payload)`.
- Service-owner BAU acceptance is recorded separately from infrastructure parity in `hypercare-bau-handoff.md`.

## 5. Approval checklist

| Role | Decision | Date (UTC) | Reference |
|---|---|---|---|
| Change Owner | Pending | `{{CUTOVER_WINDOW_UTC}}` | `{{CHANGE_TICKET_ID}}` |
| Technical Lead (Manifest Sign-off) | Signed SHA-256 | See `manifest.approval.json` | `{{MANIFEST_SHA256}}` |
| Service Owner (BAU Acceptance) | Pending post-wave | Post-hypercare | `hypercare-bau-handoff.md` |
