---
title: "0088. Keep the origin check and add approved mirrors"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0088-keep-origin-check-and-add-approved-mirrors.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0088-keep-origin-check-and-add-approved-mirrors.md
---

# 0088. Keep the origin check and add approved mirrors

Keep the `origin` remote check in `deploy/` checkout validators and add explicit exact-URL HTTPS mirror support via `-ApprovedMirrorUrl` alongside `-OfflineOnly`.

## Context and Problem Statement

Operators cloning `Azure/FederalAVD` or `Azure/missionlz` from enterprise Git mirrors failed `Test-FederalAvdCheckout` and `Test-MissionLzCheckout` even at the exact pinned commit.

[The offline delivery specification](https://github.com/avd-ops/avd-ops/blob/main/docs/offline-delivery-spec.md) verified that `Test-FederalAvdCheckout` and `Test-MissionLzCheckout` rejected any checkout whose `origin` remote was not `https://github.com/Azure/FederalAVD` or `https://github.com/Azure/missionlz` (with optional `.git`). While Phase 1 documented a temporary workaround resetting `origin` to the GitHub URL after cloning a bundle ([offline delivery walkthrough](../getting-started/offline-delivery.md)), that workaround draws scrutiny in transfer reviews and leaves accidental `git fetch` pointing at `github.com`. At the same time, an `origin` string alone does not prove cryptographic provenance—the pinned 40-character SHA-1 Git commit ID and per-blob Git SHA-1 object ID checks (paired with out-of-band SHA-256 transfer manifests or Sigstore attestations) validate repository contents. Should `deploy/` keep the `origin` remote check or remove it?

## Considered Options

Three options for handling `origin` remote validation across enterprise mirrors and offline deliveries were weighed.

- **Option 1 -- Keep GitHub-only `origin` checks:** Preserves upstream defaults, but forces every air-gapped or mirror-hosted operator into the manual `git remote set-url origin` workaround and blocks native mirror workflows.
- **Option 2 -- Remove the `origin` check completely because pinned commit SHAs and blob hashes prove content:** Simplifies mirror clones, but removes a cheap sanity check that catches mispointed directories, wrong-repository checkouts, or stale local clones before reading or fetching.
- **Option 3 -- Keep the `origin` check and add explicit exact-URL HTTPS approved mirrors alongside `-OfflineOnly` (chosen):** Preserves default GitHub-only behavior when unconfigured, allows an operator to pass an exact HTTPS `-ApprovedMirrorUrl` (including multi-segment GitLab subgroup and Azure DevOps `/_git/` paths), and exposes `-OfflineOnly` so verified local checkouts fail fast without Git network calls.

## Decision Outcome

Chosen option: "Option 3 -- Keep the `origin` check and add explicit exact-URL HTTPS approved mirrors alongside `-OfflineOnly`".

Why: Keeping the `origin` check catches honest checkout mistakes early while explicit exact-URL HTTPS mirror matching and `-OfflineOnly` define the target Phase 3 contract for `avd-toolkit` `deploy/` (`Invoke-FederalAvdDeploy.ps1`, `Invoke-MissionLzDeploy.ps1`, and `Invoke-AvdControlPlanes.ps1`, implemented in the paired Phase 3 `avd-toolkit` PR) without weakening commit SHA pins, blob hash verification, or TLS enforcement.

1. **Exact HTTPS mirror matching (zero wildcards, zero userinfo):** `-ApprovedMirrorUrl` defaults to empty (preserving identical default behavior for GitHub-connected users). When supplied, it accepts only an exact `https://` URL normalized by lowercasing the host, dropping default port `443`, and stripping an optional trailing `.git` suffix—with ordinal path matching, no wildcards, query strings, fragments, dot-segments (literal or percent-encoded), or embedded credentials/userinfo (`user@`, `user:pass@`, `token@`), and with userinfo redacted from thrown error messages. Multi-segment mirror paths such as GitLab nested subgroups and Azure DevOps `/_git/` repositories are supported.
2. **Strict PKI and isolated Git execution:** `Test-FederalAvdCheckout` and `Test-MissionLzCheckout` enforce `http.sslVerify=true` under `GIT_CONFIG_GLOBAL=/dev/null` (Windows `NUL`) and `GIT_CONFIG_NOSYSTEM=1`, set `GIT_NO_REPLACE_OBJECTS=1`, clear config/TLS/redirect env vars (`GIT_CONFIG_COUNT`, `GIT_CONFIG_PARAMETERS`, `GIT_DIR`, `GIT_WORK_TREE`, `GIT_COMMON_DIR`, `GIT_OBJECT_DIRECTORY`, `GIT_ALTERNATE_OBJECT_DIRECTORIES`, `GIT_SSL_NO_VERIFY`, `GIT_SSL_CAPATH`, `GIT_SSL_CERT`, `GIT_SSL_KEY`, `SSL_CERT_FILE`, `SSL_CERT_DIR`), reject repo-local overrides in `.git/config` (including URL-scoped `http.*.extraHeader`, `remote.*.proxy`, `http.*.followRedirects`, `http.*.ssl*`, `include`/`includeIf`, `credential.*`, `core.hooksPath`, `core.fsmonitor`), and support explicit enterprise CA trust passthrough (`GIT_SSL_CAINFO`, with `http.schannelUseSSLCAInfo=true` on Windows SChannel, rather than disabling TLS verification).
3. **Fail-closed `-OfflineOnly` across entry points:** `Invoke-FederalAvdDeploy.ps1` and `Invoke-MissionLzDeploy.ps1` expose `-OfflineOnly` and `-ApprovedMirrorUrl` across every parameter set reaching checkout verification (`Interactive`, `Config`, `Resume`, `-PreflightOnly`, `-WhatIfOnly`), and `Invoke-AvdControlPlanes.ps1` fails fast with the missing folder name (or missing `.git`/unreadable `HEAD`) and pinned commit instead of running `git clone`.

### Consequences

- Good, because honest operator errors (pointing at the wrong local repository or an unapproved mirror) fail immediately with a clear, userinfo-redacted error message before deployment runs.
- Good, because enterprise Git hosts behind internal CAs work over HTTPS with strict TLS verification, and `-OfflineOnly` stops Git network fetches, live pricing lookups, and live egress probes (while Azure ARM remains reachable for live deploys).
- Good, because 40-character SHA-1 commit pins and per-blob Git SHA-1 object ID checks remain untouched and strict (paired with out-of-band SHA-256 manifests for transfer integrity/provenance).
- Bad, because operators using an internal mirror must supply `-ApprovedMirrorUrl` explicitly rather than relying on an automatic wildcard allowlist.

## More Information

Companion specification, Phase 1 walkthrough, and related architectural decisions for offline delivery and adopter hosting boundaries.

- Companion specification: [docs/offline-delivery-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/offline-delivery-spec.md) (Decision D1).
- Phase 1 standalone walkthrough: [Use avd-ops without GitHub access (Phase 1)](../getting-started/offline-delivery.md).
- Related decisions: [0032](0032-decouple-adopter-operations-from-github-actions.md), [0080](0080-adopter-azure-github-only-boundary.md), [0084](0084-consolidate-org-to-three-active-repos-and-archive-vault.md).
