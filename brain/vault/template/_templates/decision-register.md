---
type: decision
id: ADR-NNNN
status: proposed        # proposed | accepted | superseded | rejected
date: YYYY-MM-DD
provenance: declared
source: interrogation-decision-register
deciders: []
environments: []        # e.g. [sub-avd-prod]
design-fingerprint:     # sha256:... from C19 / C21 interrogation.designFingerprint
rule-set-sha256:        # sha256:... from interrogation-pack / C21 interrogation.ruleSetSha256
tags: [interrogation, declared]
---

# Interrogation Decision Register (`decisions/ADR-NNNN-interrogation.md`)

> File human-reviewed interrogation decision registers strictly under `decisions/` as `decisions/ADR-NNNN-interrogation.md`, **never** under `facts/`.
> Keep `provenance: declared` and `source: interrogation-decision-register` in front-matter so human design intent is never confused with `observed` C11 telemetry.
> The C36 `estate_rag` indexer captures interrogation outcomes exclusively through enriched `C21` (`avd-assessment/v2`) and explicitly rejects raw `interrogation-bundle.json`, `avd-interrogation-session/v1` (raw session files containing local cryptographic salt), `intake.json`, and raw `decision-register.md`.

## Interrogation provenance

- **Rule set SHA-256:** `sha256:...`
- **Design fingerprint:** `sha256:...`
- **Status:** `unsupported-environment | blocked | incomplete | aligned-with-blockers | aligned`

## Confirmed design choices

| Scope | Variable | Choice | Source | Confirmed |
|---|---|---|---|---|
| `est-...` | | | `human` | `true` |

## Open blockers and waivers

- **Unresolved questions / epistemic blockers:** List any `unknown` or `undecided` items that require follow-up before deployment.
- **Waivers (informational until signed):** Redacted interrogation exports omit `approvedOn` and `approverRole` and remain inactive until formally approved.
