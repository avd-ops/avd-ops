# Cutover Runbook (MOP): {{WAVE_ID}}

> **Personal project, research only, not for production, no warranty.**
> Not affiliated with, endorsed by, or supported by the author's employer, Liquidware, ServiceNow, or Microsoft.
> Adapted from Microsoft CAF Migration Execution, Well-Architected Safe Deployment Practices (SDP), and Windows 365 Operations Guide runbook patterns.

## 1. Wave metadata

| Field | Value |
|---|---|
| Estate / Engagement | `{{ESTATE_ID}}` / `{{ENGAGEMENT_ID}}` |
| Wave / Ring | `{{WAVE_ID}}` / `{{RING}}` |
| Stamp / Target Pool | `{{STAMP_ID}}` / `{{TARGET_POOL_ID}}` |
| Source Pool | `{{SOURCE_POOL_ID}}` |
| User Count | `{{USER_COUNT}}` |
| Profile Path | `{{PROFILE_PATH}}` |
| Migration Strategy | `{{MIGRATION_STRATEGY}}` |
| Signed Manifest SHA-256 | `{{MANIFEST_SHA256}}` |
| ITSM Provider / Change Ticket | `{{ITSM_PROVIDER}}` / `{{CHANGE_TICKET_ID}}` |
| Cutover Window (UTC) | `{{CUTOVER_WINDOW_UTC}}` |
| Client Network Pre-Check | `{{LINECHECK_URL}}` |

## 2. Machine-checked preconditions (Go / No-Go gate)

Do not begin cutover until every line below passes or has an approved, non-expired waiver.

- [ ] **Readiness Gate:** Decision gate status is `ready` or explicitly accepted with mitigations for `{{WAVE_ID}}`.
- [ ] **Manifest Integrity:** Target manifest SHA-256 matches `{{MANIFEST_SHA256}}` and `manifest.approval.json` is recorded.
- [ ] **Three-State Capacity Assurance:** Target stamp `{{STAMP_ID}}` is at `capacity-validated` (not merely `quota-granted`). Re-check regional physical SKU availability near cutover day to avoid `AllocationFailed` errors. Do not commit Reservations or Savings Plans until capacity is validated and utilization stabilizes.
- [ ] **App Readiness & Unclassified Default:** In-scope applications have confirmed disposition, packaging complete, and non-expired UAT sign-off. Never infer `ready` for unclassified apps from silence.
- [ ] **Constraint Modes:** `{{CONSTRAINTS_SUMMARY}}`.
- [ ] **Change Window TOCTOU:** Confirm `isInChangeWindow("{{CHANGE_TICKET_ID}}")` returns `true` immediately before execution.
- [ ] **User Pre-Check Link Sent:** Cohort received the client network self-check (`{{LINECHECK_URL}}`) ahead of cutover.

### Active waivers

{{WAIVERS_SECTION}}

### Active solver warnings

{{WARNINGS_SECTION}}

## 3. Execution sequence (Prestage -> Cutover -> Smoke Tests)

### Stage A: Prestage (before change window)

1. Confirm target stamp `{{STAMP_ID}}` (`{{TARGET_POOL_ID}}`) health and session host availability.
2. Execute the reviewed prestage script with `-WhatIf` first, then run inside the approved prep window:
   - Script: `{{PRESTAGE_SCRIPT}}`
3. Verify profile share quota, RBAC/Entra Kerberos alignment (if applicable), and initial seed completion.
4. Keep source pool `{{SOURCE_POOL_ID}}` active and unchanged during prestage.

### Stage B: Cutover (inside approved window `{{CUTOVER_WINDOW_UTC}}`)

1. Re-verify change ticket `{{CHANGE_TICKET_ID}}` is approved and inside the maintenance window.
2. Record the **Point of No Return (PONR)** start timestamp before any target profile write occurs (see Section 4).
3. Drain source pool `{{SOURCE_POOL_ID}}` (`allowNewSession = false`) while preserving source hosts and containers intact for rollback.
4. Run final delta sync (if stateful profile path) and switch target group assignment using:
   - Script: `{{CUTOVER_SCRIPT}}`
5. **Never delete the last copy** of source hosts, source shares, or source profile containers during cutover.

### Stage C: Target smoke tests (before declaring cutover complete)

Execute with a designated test identity and record pass/fail evidence in `{{CHANGE_TICKET_ID}}`:

- [ ] **Sign-in and broker:** User authenticates cleanly (Entra ID / Conditional Access / MFA) and reaches `{{TARGET_POOL_ID}}`.
- [ ] **Profile mount:** FSLogix profile / Cloud PC hydration succeeds without temporary profile fallback or lock error.
- [ ] **Critical applications:** Top wave-critical applications launch and access expected backend endpoints.
- [ ] **Network and transport:** Client RTT, jitter, and RDP Shortpath / gateway fallback match `{{LINECHECK_URL}}` expectations.
- [ ] **Identity and policy parity:** Drive mappings, printers, OneDrive KFM, Intune/GPO policies, and clipboard/redirection rules match the approved baseline.

## 4. Point of No Return (PONR) and stateful profile rollback

**Active PONR policy for `{{PROFILE_PATH}}`:** {{PONR_POLICY}}

- **Pre-PONR rollback (before first target profile write):** Re-enable sessions on `{{SOURCE_POOL_ID}}` and remove the target application group assignment on `{{TARGET_POOL_ID}}`. No user data reconciliation is required.
- **Post-PONR rollback (after first target profile write on stateful paths):**
  1. **Fence writes first:** Immediately block new sessions on `{{TARGET_POOL_ID}}` and drain active target sessions so both source and target cannot accept concurrent writes.
  2. **Select authoritative profile:** Declare which container (source vs. target) is authoritative for each affected cohort.
  3. **Reconcile deltas:** Run documented file/mailbox/app-state reconciliation before re-opening sessions on `{{SOURCE_POOL_ID}}`.
  4. **Data-loss sign-off:** Obtain explicit Service Owner approval documenting any RPO / unsynced-delta loss before switch-back.

## 5. Stop conditions and backout triggers

Trigger immediate halt and evaluate rollback via `{{ROLLBACK_SCRIPT}}` if any of the following occurs:

- Target smoke-test sign-in failure affects more than the wave tolerance threshold or hits a systemic Entra/Conditional Access block.
- Temporary profile fallback or FSLogix attach errors occur across multiple pilot/wave users.
- Regional VM allocation failure (`AllocationFailed`) prevents reaching minimum active host capacity.
- Critical application launch fails with no verified workaround during the change window.
- Unresolved security or data-boundary defect discovered during smoke testing.

## 6. Post-cutover handoff and closure

1. Leave source pool `{{SOURCE_POOL_ID}}` drained (read-only/preserved) through the hypercare watch window.
2. Run `C30` parity verification (`avdmf verify --engagement <dir> --wave <n>`) to distinguish failed sizing predictions from changed workload, image, or network conditions before releasing Wave `N+1`.
3. Update `hypercare-bau-handoff.md` and `cab-change-package.json` (`recordOutcome` on `{{ITSM_PROVIDER}}`).
4. Gate source decommissioning (`{{DECOMMISSION_SCRIPT}}`) on access revocation and measured zero-session inactivity over a full business cycle.
