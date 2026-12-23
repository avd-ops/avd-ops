# Rollout Communications Templates: {{WAVE_ID}}

> **Personal project, research only, not for production, no warranty.**
> Not affiliated with, endorsed by, or supported by the author's employer, Liquidware, ServiceNow, or Microsoft.
> Adapted from the Microsoft Windows 365 Enterprise Planning Guide three-phase communications pattern (`kickoff`, `pilot`, `onboarding`) plus deferral and rollback notices. Send and track delivery in your existing M365/Teams/Email or ITSM tool.

## Wave context

- **Wave / Ring:** `{{WAVE_ID}}` / `{{RING}}` (`{{USER_COUNT}}` users)
- **Target Pool / Stamp:** `{{TARGET_POOL_ID}}` (`{{STAMP_ID}}`)
- **Planned Cutover Window (UTC):** `{{CUTOVER_WINDOW_UTC}}`
- **Client Network Self-Check (`$0`):** {{LINECHECK_URL}}
- **Help Desk Contact:** {{HELPDESK_CONTACT}}
- **Change Ticket Reference:** `{{CHANGE_TICKET_ID}}`

---

## Phase 1: Kickoff notice (T-21 days)

**Subject:** Upcoming workspace transition to Azure Virtual Desktop ({{WAVE_ID}})

Hello,

Your team is scheduled to move from your current desktop environment to Azure Virtual Desktop as part of **{{WAVE_ID}}** (planned cutover window: **{{CUTOVER_WINDOW_UTC}}**).

**What is changing:**
- You will access your Windows desktop and applications through the new Azure Virtual Desktop workspace.
- Your existing desktop remains available until cutover is completed and confirmed.

**What we need you to do now (2 minutes):**
1. Open the self-service client network check from the location and network you normally use: {{LINECHECK_URL}}
2. Save the summary result only if requested by the migration team or service desk.

**Questions or scheduling conflicts:** Contact {{HELPDESK_CONTACT}} and reference `{{CHANGE_TICKET_ID}}`.

---

## Phase 2: Pilot / readiness check-in (T-7 days)

**Subject:** One week to cutover: prepare for Azure Virtual Desktop ({{WAVE_ID}})

Hello,

We are one week away from **{{WAVE_ID}}** cutover (**{{CUTOVER_WINDOW_UTC}}**).

**Checklist before cutover:**
- Confirm you have completed the quick network check: {{LINECHECK_URL}}
- Ensure key work files are saved in approved cloud locations (such as OneDrive) and close unused local sessions before the window.
- If you expect travel, critical deadlines, or a required legacy app blocker during **{{CUTOVER_WINDOW_UTC}}**, notify {{HELPDESK_CONTACT}} immediately to request a deferral to a later wave.

Thank you for helping keep the transition smooth.

---

## Phase 3: Onboarding / cutover day (T-2 days / Day-0)

**Subject:** Ready to sign in: Azure Virtual Desktop ({{WAVE_ID}})

Hello,

Your new Azure Virtual Desktop workspace (**{{TARGET_POOL_ID}}**) is scheduled for cutover during **{{CUTOVER_WINDOW_UTC}}**.

**How to connect after the window:**
1. Open Windows App (or the approved Azure Virtual Desktop web client).
2. Sign in with your normal organizational credentials and complete MFA.
3. Launch your assigned desktop in `{{TARGET_POOL_ID}}` and confirm your core applications open normally.

**If something does not look right:**
- Re-run the client network check: {{LINECHECK_URL}}
- Contact {{HELPDESK_CONTACT}} and quote `{{WAVE_ID}}` / `{{CHANGE_TICKET_ID}}`.

---

## Stabilization check-in (T+3 days)

**Subject:** Quick check-in on your new Azure Virtual Desktop ({{WAVE_ID}})

Hello,

It has been three days since **{{WAVE_ID}}** moved to Azure Virtual Desktop. Please reply to {{HELPDESK_CONTACT}} if you are experiencing:
- Slow sign-in, session freezes, or unexpected disconnections
- Missing applications, printers, mapped drives, or files
- Audio, video, or Teams redirection issues

Your feedback confirms wave health before we retire the legacy workspace.

---

## Deferral notice (send if a user or wave is postponed)

**Subject:** Schedule update: Azure Virtual Desktop move deferred ({{WAVE_ID}})

Hello,

Your transition originally scheduled for **{{CUTOVER_WINDOW_UTC}}** (`{{WAVE_ID}}`) has been deferred so we can resolve a readiness item before moving you.

- **Current action required:** None. Continue using your existing desktop environment as normal.
- **Next update:** We will share your revised wave date once readiness checks pass.
- **Reference:** `{{CHANGE_TICKET_ID}}` | Support: {{HELPDESK_CONTACT}}

---

## Rollback notice (send only if cutover is reverted)

**Subject:** Action needed: returning to your previous desktop ({{WAVE_ID}})

Hello,

During **{{WAVE_ID}}** cutover, we detected an issue and are reverting access to your previous desktop environment while we investigate.

- **What to do:** Sign back in to your previous desktop (`{{SOURCE_POOL_ID}}`). If you saved files during the target session, follow guidance from {{HELPDESK_CONTACT}} before editing them in both locations.
- **Next update:** We will notify you with root cause and the rescheduled cutover window.
- **Reference:** `{{CHANGE_TICKET_ID}}` | Support: {{HELPDESK_CONTACT}}
