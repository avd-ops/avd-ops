---
title: "0090. Unsigned, attested release posture for avd-current-state v2.0.0"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0090-unsigned-attested-release-posture-for-avd-current-state.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0090-unsigned-attested-release-posture-for-avd-current-state.md
---

# 0090. Unsigned, attested release posture for avd-current-state v2.0.0

Ship `avd-current-state` v2.0.0 unsigned at `$0/mo` with GitHub build provenance attestation and SHA-256 checksums, keeping Azure Artifact Signing paused behind a paid-service ADR.

## Context and Problem Statement

Should `avd-current-state` v2.0.0 activate paid Azure Artifact Signing now or ship unsigned with free provenance attestation?

*Renumbered from duplicate `0074` to `0090` on 2027-01-02; `0074` remains unified workload assessment.*

[Decision 0008](0008-code-signing.md) chose free attested releases across the family and reserved Azure Artifact Signing (Public Trust, Basic, `$9.99/mo`) only for artifacts enforced by Windows policy. [Decision 0029](0029-platform-release-standard.md) later described `avd-current-state`'s `release-local.yml` as running Azure Artifact Signing on a Windows runner, creating ambiguity about whether v2.0.0 mandates paid signing. Under [Guardrail 5](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md#5-free-and-open-first-paid-services-need-a-decision), recurring paid services require an explicit decision record explaining why free options fall short.

## Considered Options

Three options were weighed for `avd-current-state` v2.0.0.

- **Unsigned `$0/mo` release with attestation and checksums (chosen):** Pinned release tag ZIP URL, `gh attestation verify`, SHA-256 verification, and Windows `Unblock-File`.
- **Activate Azure Artifact Signing (`$9.99/mo`):** Adds an Authenticode signature via OIDC, individual identity validation, daily-rotating leaf certificates, and recurring monthly Azure spend.
- **Unverified raw branch downloads or single-file uploads:** Fails multi-file module imports and gives operators no tamper-evidence guarantee.

## Decision Outcome

Chosen option: "Unsigned `$0/mo` release with attestation and checksums".

Why: `avd-current-state` v2.0.0 runs as an operator-initiated read-only toolkit from local PowerShell or Azure Cloud Shell, where GitHub provenance attestations and SHA-256 checksums verify integrity cross-platform at `$0/mo` without recurring billing or identity-renewal overhead.

- **Distribution and verification flow:** Operators download `avd-current-state-toolkit.zip` from a pinned release tag URL, verify provenance with `gh attestation verify`, verify the `.sha256` checksum asset, and run Windows `Unblock-File` only after verification passes.
- **Release workflow posture:** `release-local.yml` remains free of mandatory Authenticode signing, enforces `main`-ancestry checks, leak-scans release notes, publishes `.sha256` checksums, and attaches `actions/attest-build-provenance`.
- **Paid signing gate:** Azure Artifact Signing remains paused and optional. Activating it requires a new paid-service ADR per [Guardrail 5](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md#5-free-and-open-first-paid-services-need-a-decision).
- **Amendments:** Amends [Decision 0008](0008-code-signing.md) and updates the stale Artifact Signing mandate wording in [Decision 0029](0029-platform-release-standard.md).

### Consequences

- Good, because operators on Windows, macOS, Linux, and Cloud Shell get uniform, zero-cost supply-chain verification with zero stored secrets.
- Good, because the project avoids `$9.99/mo` recurring spend and personal legal-name certificate publishing until policy enforcement actually requires Authenticode.
- Bad, because Windows endpoints enforcing `AllSigned` or App Control / AppLocker script policies must re-sign the verified release internally or wait for a future Authenticode-signed artifact.

## More Information

Revisit triggers and related platform decisions.

Revisit if an organization requests Authenticode-signed toolkit releases, if the family establishes a validated organization publisher identity, or when a standalone endpoint log collector requires App Control EKU pinning.

Related decisions:

- [Decision 0008: Code signing](0008-code-signing.md)
- [Decision 0029: Platform release standard](0029-platform-release-standard.md)
- [Code signing overview](https://github.com/avd-ops/avd-ops/blob/main/docs/code-signing.md)
