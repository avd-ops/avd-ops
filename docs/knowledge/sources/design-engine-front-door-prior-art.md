---
title: "Design engine front-door prior art"
summary: "Verified MIT and Apache-2.0 prior-art repositories informing ADR 0072, plus excluded unlicensed repositories"
topic: assessment
status: verified
last_reviewed: 2026-12-27
sources:
  - "https://github.com/gavquam/aks-architectures"
  - "https://github.com/zhshah/AVD-Solution-Sizer"
  - "https://github.com/travishankins/azure-launchpad"
  - "https://github.com/kimvaddi/azure-landing-zone-scaffolder"
  - "https://github.com/verboompj/SovArchitect"
---

# Design engine front-door prior art

Five permissively licensed repositories supplied conceptual patterns re-authored cleanly for [ADR 0072](../decisions/0072-enhance-avd-design-engine-front-door.md); unlicensed repositories were excluded.

<!-- more -->

See the root `credits.json` and [AI-ready AVD toolkit](../getting-started/ai-ready-toolkit.md) for how these patterns fit the `T6 -> C37 -> T2 -> T1` pipeline. No upstream source code was copied into `avd-ops`, `avd-assess`, or `avd-current-state`.

## Adopted permissive prior art (concepts only)

All five entries carry verified permissive OSI licenses (MIT or Apache-2.0) and are attributed in `credits.json`.

| Repository | License | Patterns adapted conceptually |
|---|---|---|
| `gavquam/aks-architectures` | MIT | Guidance triad, `disables[]` disclosures, one-way door badges, single-CIDR subnet derivation, expensive-component callouts, brownfield pre-flight, pause/resume lifecycle |
| `zhshah/AVD-Solution-Sizer` | MIT | Stakeholder executive summary, 5-model PAYG/SP/RI comparison, Pricing Calculator input sheet, AVD metadata-region and Standard HDD OS disk retirement advisories |
| `travishankins/azure-launchpad` | Apache-2.0 | Interactive vs. GitHub Actions OIDC deployment-method fork, single-sub vs. ALZ 3-sub topology framing |
| `kimvaddi/azure-landing-zone-scaffolder` | MIT | Generated `DEPLOYMENT-GUIDE.md` with PoC to Pilot to Production delta table |
| `verboompj/SovArchitect` | MIT | Subordinated agent wrapper over a deterministic solver state machine (Wave 3) |

## Excluded repositories (not adopted)

Two repositories reviewed during the 2026-12-27 sweep were excluded because they lacked permissive open-source licenses.

- `raandree/AvdFlightDeck` — All Rights Reserved (excluded; no code or patterns adopted).
- `Shabeer1024/deskmedic-avd-agent-src` — no `LICENSE` file (excluded; no code or patterns adopted).
