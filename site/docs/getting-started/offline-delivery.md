---
title: "Use avd-ops without GitHub access (Phase 1)"
summary: "Run avd-toolkit deploy and avd-inspect on networks blocking GitHub using git bundles, Save-Module, and offline attestation checks."
topic: "getting-started"
status: "partial"
canonical: https://avd-ops.dev/docs/getting-started/offline-delivery.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/getting-started/offline-delivery.md
---

# Use avd-ops without GitHub access (Phase 1)

Run `avd-toolkit` `deploy/` and `avd-inspect` on networks that block GitHub by transferring pinned git bundles, `Az` PowerShell modules, and offline Sigstore attestations.

Community research project, not for production, provided as is; not affiliated with the author's employer or Microsoft. Test in a dedicated lab subscription and tenant.

This Phase 1 walkthrough follows [the offline delivery specification](https://github.com/avd-ops/avd-ops/blob/main/docs/offline-delivery-spec.md) and documents the manual git bundle path that works today without modifying deployment code (checkout check tested on Linux with PowerShell 7.4.6; not yet tested end-to-end on Windows or a full deployment). For the Phase 3 mirror and offline flags (`-OfflineOnly` and `-ApprovedMirrorUrl`), see [Decision 0088](../decisions/0088-keep-origin-check-and-add-approved-mirrors.md).

## Scope boundaries and external endpoints

Phase 1 removes GitHub runtime access on Azure Commercial and Azure Government preview only, while Azure sign-in, ARM, and AVD endpoints stay required.

- **Supported clouds:** Azure Commercial and Azure Government **preview** only (verify exact `deploy/` endpoint behavior in your target subscription before treating Government preview as tested). Azure Government uses `management.usgovcloudapi.net`, `login.microsoftonline.us`, and `*.wvd.azure.us` instead of commercial endpoints. No Azure Government Secret or Top Secret support is claimed; those environments require dedicated cloud profiles, removal of hardcoded `management.azure.com` addresses, and authorized live verification.
- **Azure connectivity stays required:** This workflow removes runtime dependence on `github.com` and PowerShell Gallery, **not** Azure. Microsoft Entra sign-in, Azure Resource Manager (`management.azure.com` or `management.usgovcloudapi.net`), and AVD control-plane endpoints must remain reachable from the deployment host.
- **No `az` or `bicep` CLI dependency:** Core `FederalAvdDeploy.psm1` and `MissionLzDeploy.psm1` deploy compiled `.json` ARM templates through `Az.Resources` with zero `az` or `bicep` CLI calls.
- **Connected-side preparation endpoints:** On the connected staging machine, `git` contacts `github.com`, `Save-Module` contacts `www.powershellgallery.com`, and `gh attestation download` / `gh attestation trusted-root` (`gh >= 2.50`) contact `api.github.com` and Sigstore TUF/Rekor endpoints.
- **Opt-in and ancillary endpoints for transfer reviews:** Call out these optional outbound endpoints when documenting network allowances:
  - `-LivePricing` queries `prices.azure.com` (omit it in disconnected runs to use the shipped static pricing snapshot, and check the snapshot date before approving spend).
  - `avd-inspect/avd_ops_reader.ps1` calls `api.github.com` only when configuring GitHub Actions OIDC (skip that script for local offline collection).
  - Optional FederalAVD add-ons (`avdAlerts` and `updateRouteTableWithM365Routes`) default to `raw.githubusercontent.com` when enabled.

## Connected-side preparation

Stage verified git bundles at the pinned commits, export pinned `Az` modules with `Save-Module`, and fetch release archives with offline attestation bundles.

Reuse your organization's existing transfer gate process (aligned with FederalAVD's `docs/plan/air-gapped-clouds.md`) on a connected staging workstation with PowerShell 7 (`pwsh`) and modern `git` (2.31+ recommended):

1. **Bundle `Azure/FederalAVD` at the exact pinned commit:**
   - Pinned 40-character SHA-1 commit: `83fd7b29e25311a0761f48c06b45209946de55cf` (`83fd7b2`).
   - **Version gap:** The pinned commit can trail upstream `Azure/FederalAVD` `main`. Even if your internal mirror already carries a newer FederalAVD release, you must bring the exact pinned commit `83fd7b29e25311a0761f48c06b45209946de55cf`.
   - Clone (`git clone --depth 1 https://github.com/Azure/FederalAVD.git ./FederalAVD`), fetch the exact commit if needed (`git -C ./FederalAVD fetch --depth 1 origin 83fd7b29e25311a0761f48c06b45209946de55cf`), create a local branch (`git -C ./FederalAVD branch pinned 83fd7b29e25311a0761f48c06b45209946de55cf`), and create a bundle (`git -C ./FederalAVD bundle create ../federalavd-pinned.bundle pinned`).
   - **Verify before transfer:** Older Git builds or `--depth 1` repositories can record shallow prerequisites in a bundle that fail on clone. Run `git -C ./FederalAVD bundle verify ../federalavd-pinned.bundle` and test-clone into a fresh temp directory on the staging host; if prerequisites are reported, create a full-history bundle (about 126 MB for FederalAVD) or deepen the clone until `bundle verify` reports zero missing prerequisites.
2. **Bundle `Azure/missionlz` at the exact pinned commit (when deploying platform/hub landing zones):**
   - Pinned 40-character SHA-1 commit: `31545b31b8ba08c6acc35e2114f68864917c5e38` (`31545b3`).
   - Clone (`git clone --depth 1 https://github.com/Azure/missionlz.git ./missionlz`), fetch `31545b31b8ba08c6acc35e2114f68864917c5e38` (`git -C ./missionlz fetch --depth 1 origin 31545b31b8ba08c6acc35e2114f68864917c5e38`), branch it locally as `pinned` (`git -C ./missionlz branch pinned 31545b31b8ba08c6acc35e2114f68864917c5e38`), create `git -C ./missionlz bundle create ../missionlz-pinned.bundle pinned`, and run the same `bundle verify` + test-clone check.
   - Note: `git archive` source-tree ZIPs help human review if a DLP gate rejects `.bundle` packfiles, but `deploy/` currently requires a real `.git` directory.
3. **Export pinned `Az` PowerShell modules with `Save-Module`:**
   - Pass explicit `-RequiredVersion <version>` matching your approved baseline when running `Save-Module -Name <Module> -RequiredVersion <version> -Path .\az-modules -Repository PSGallery`.
   - **`avd-toolkit/deploy/`:** `Az.Accounts`, `Az.Resources`, `Az.Compute`, `Az.MarketplaceOrdering`, `Az.Network`, `Az.PrivateDns`, `Az.KeyVault`, `Az.DesktopVirtualization`, `Az.OperationalInsights`, `Az.RecoveryServices`, `Az.DataProtection`, and `Az.NetAppFiles`.
   - **`avd-inspect` (`avd_deployment_validator.ps1`):** Required: `Az.Accounts`, `Az.Resources`, `Az.Compute`, `Az.Network`, `Az.Storage`, `Az.DesktopVirtualization`. Optional: `Az.OperationalInsights`, `Az.Monitor`, `Az.RecoveryServices`.
   - On Windows, verify Microsoft's Authenticode signatures (`Get-AuthenticodeSignature`) on saved module files before transfer or internal re-signing.
4. **Stage `avd-inspect` and `avd-toolkit` releases:**
   - Download the immutable `avd-inspect` (`v*`) and `avd-toolkit` (`deploy/v*`, `standards/v*`) release ZIP archives at your chosen exact tag versions (or create verified git bundles of both repositories at those exact release tags) alongside their SHA-256 checksums.
5. **Download Sigstore offline verification artifacts (`gh >= 2.50`):**
   - Fetch the attestation bundle for each release archive via `gh attestation download <file> -R avd-ops/<repo>`.
   - Export the Sigstore trusted root as UTF-8 **without BOM** (`gh attestation trusted-root | Set-Content -Path trusted_root.jsonl -Encoding utf8NoBOM` in PowerShell 7, or `gh attestation trusted-root > trusted_root.jsonl` in Bash). Avoid `>` redirection in Windows PowerShell 5.1, which writes UTF-16 and breaks JSONL parsing.
6. **Generate a SHA-256 manifest and record the manifest hash out-of-band:**
   - Compute SHA-256 digests for every staged file into `manifest.sha256` using `Get-FileHash -Algorithm SHA256` (Windows/PowerShell) or `sha256sum` (Linux), and record the exact format and the SHA-256 hash of `manifest.sha256` itself in your change ticket or out-of-band transfer log.

## Offline release attestation verification

Verify `avd-inspect` and `avd-toolkit` release archives offline with `gh attestation verify` and a pre-fetched Sigstore trusted root, then re-sign if policy requires.

As documented in [code signing and release provenance](https://github.com/avd-ops/avd-ops/blob/main/docs/code-signing.md) (section 5.3):

1. **Check integrity against your out-of-band manifest digest:** Verify `manifest.sha256` matches the hash recorded out-of-band before trusting any checksum line inside it.
2. **Verify SLSA build provenance offline (`gh >= 2.50`):**
   - Run `gh attestation verify <file> -R avd-ops/<repo> --signer-workflow avd-ops/<repo>/.github/workflows/<workflow>.yml --source-ref refs/tags/<tag> --bundle <bundle> --custom-trusted-root trusted_root.jsonl --deny-self-hosted-runners`.
   - For `avd-toolkit` deploy releases (`deploy/vX.Y.Z`), pass `-R avd-ops/avd-toolkit --signer-workflow avd-ops/avd-toolkit/.github/workflows/release-deploy.yml --source-ref refs/tags/deploy/vX.Y.Z --bundle <bundle> --custom-trusted-root trusted_root.jsonl --deny-self-hosted-runners --predicate-type https://slsa.dev/provenance/v1` (or `release-standards.yml` with `refs/tags/standards/vX.Y.Z` for standards releases); for `avd-inspect` releases (`vX.Y.Z`), pass `-R avd-ops/avd-inspect --signer-workflow avd-ops/avd-inspect/.github/workflows/release-inspect.yml --source-ref refs/tags/vX.Y.Z --bundle <bundle> --custom-trusted-root trusted_root.jsonl --deny-self-hosted-runners --predicate-type https://slsa.dev/provenance/v1`.
   - **Automated bundle builder & verifier (Phase 4 — available once avd-toolkit Phase 4 merges):** On connected staging hosts, `avd-toolkit/deploy/scripts/deploy/New-AvdOfflineDeliveryBundle.ps1` stages the pinned git bundles, `Az` modules from `deploy/contracts/az-modules.json`, release archives, optional `portal/federalavd-deploy-offline.zip`, and optional Sigstore verification files into one bundle directory with `manifest.sha256.json`; after transfer, verify `manifest.sha256.json` out-of-band with built-in `Get-FileHash`/`sha256sum` before running `Test-AvdOfflineDeliveryBundle.ps1` (which verifies every byte, file size, and optional offline SLSA attestation fail-closed prior to any enterprise `AllSigned` re-signing).
   - **Freshness caveat:** `trusted_root.jsonl` remains valid until Sigstore rotates keys (a few times per year), and a newly revoked key is not known offline until a fresh `trusted_root.jsonl` is transferred.
3. **Enterprise `AllSigned` / App Control re-signing:** Because active `avd-ops` releases ship unsigned with SLSA provenance (`$0/mo`), endpoints enforcing PowerShell `AllSigned` or App Control for Business require re-signing verified release ZIP contents and verified `Save-Module` outputs with your internal enterprise code-signing certificate before execution. Re-signing appends a signature block and changes file bytes, so SLSA attestation digests apply to the **original downloaded archive prior to re-signing**, not the re-signed copy.

## Offline-side import and verification

Clone the transferred bundles locally, verify pinned commits, apply the temporary `origin` workaround for pre-Phase-3 scripts, and verify checkout and `-EstimateOnly`.

On the offline workstation or jump host (with PowerShell 7 and `git` installed):

1. **Install saved `Az` modules locally:** Copy `az-modules` into a directory on `$env:PSModulePath` (for example `$HOME/Documents/PowerShell/Modules` on Windows or `~/.local/share/powershell/Modules` on Linux) and confirm `Get-Module -ListAvailable Az.Accounts, Az.Resources` succeeds.
2. **Unpack the git bundles:**
   - Run `git clone ./federalavd-pinned.bundle ./FederalAVD` and verify `git -C ./FederalAVD rev-parse HEAD` outputs `83fd7b29e25311a0761f48c06b45209946de55cf`.
   - Run `git clone ./missionlz-pinned.bundle ./missionlz` and verify `git -C ./missionlz rev-parse HEAD` outputs `31545b31b8ba08c6acc35e2114f68864917c5e38`.
3. **Apply the temporary pre-phase-3 `origin` workaround (only before Phase 3 merges):**
   - Run `git -C ./FederalAVD remote set-url origin https://github.com/Azure/FederalAVD.git` (and `git -C ./missionlz remote set-url origin https://github.com/Azure/missionlz.git` if deploying Mission Landing Zone).
   - Clear upstream tracking (`git -C ./FederalAVD branch --unset-upstream` if set) and avoid running `git fetch` on a jump host with cached `credential.helper` tokens or `url.*.insteadOf` rules.
   - Treat this strictly as a **temporary pre-phase-3 workaround** until Phase 3 (`-OfflineOnly` and `-ApprovedMirrorUrl`) is merged per [Decision 0088](../decisions/0088-keep-origin-check-and-add-approved-mirrors.md).
4. **Verify `deploy/` checkout and `-EstimateOnly` with zero Azure spend:**
   - Run all commands below from `avd-toolkit/deploy` (`Set-Location ./deploy`):
   - **Pre-Phase-3 released scripts:** `Import-Module ./scripts/deploy/FederalAvdDeploy.psm1 -Force; Test-FederalAvdCheckout -FederalAvdPath ../FederalAVD` (and `Import-Module ./scripts/deploy/MissionLzDeploy.psm1 -Force; Test-MissionLzCheckout -MissionLzPath ../missionlz` if applicable). Both verify the pinned 40-character SHA-1 commit, clean status, and per-blob Git SHA-1 object IDs without fetching when `HEAD` already matches.
   - **After Phase 3 merges:** Add `-OfflineOnly` (and `-ApprovedMirrorUrl <exact-https-mirror-url>` instead of the temporary `origin` workaround) so checkout verification fails fast with zero Git network calls even on a mismatched SHA.
   - Run `./scripts/deploy/Invoke-FederalAvdDeploy.ps1 -ConfigFile <path-to-deploy-config.json> -FederalAvdPath ../FederalAVD -EstimateOnly` (and/or `./scripts/deploy/Invoke-MissionLzDeploy.ps1 -ConfigFile <path-to-mlz-config.json> -MissionLzPath ../missionlz -EstimateOnly`), omitting `-LivePricing` so cost estimation reads the shipped static pricing snapshot.
5. **Run `avd-inspect` without PowerShell Gallery access:**
   - Copy the verified `avd-inspect` release into your working directory. Standards are vendored inside `avd-inspect`, and collector/validator/facts scripts make zero PSGallery calls as long as `-AutoInstallModules` is omitted. Collection still requires Azure ARM connectivity, and raw output packages can contain subscription IDs, hostnames, IPs, and identity metadata—treat them accordingly across domain boundaries.

## Transfer-review caveats

Document all three Phase 1 transfer-review caveats explicitly before requesting cross-domain or security approval.

| Caveat | Risk in transfer review | Required mitigation |
|---|---|---|
| **Temporary `origin` URL workaround** | Setting `origin` to `https://github.com/Azure/FederalAVD.git` (and `https://github.com/Azure/missionlz.git`) looks like an external GitHub reference during inspection, and an accidental `git fetch` attempts to reach `github.com` (potentially exposing cached credentials on partially isolated jump hosts). | Label it explicitly as a **temporary pre-phase-3 workaround** in transfer notes, unset upstream tracking, verify HEAD matches the pinned commit before calling `deploy/`, and adopt Phase 3 `-OfflineOnly` + `-ApprovedMirrorUrl` ([Decision 0088](../decisions/0088-keep-origin-check-and-add-approved-mirrors.md)). |
| **Opaque binary `.bundle` packfiles** | Cross-domain, DLP, and AV gateways frequently reject binary git `.bundle` packfiles because they cannot inspect compressed pack objects like plain source trees or ZIPs. | Prefer verified shallow bundles over full history (`126 MB` for FederalAVD) to minimize review scope, test-clone before transfer, or plan for an enterprise Git mirror once Phase 3 `-ApprovedMirrorUrl` is merged. |
| **Integrity vs. provenance and `AllSigned`** | Echoing FederalAVD's `air-gapped-clouds.md` rule: a SHA-256 manifest transferred beside the files proves **integrity only, not provenance**—an attacker modifying files in transit can rewrite an adjacent manifest. | Record the manifest SHA-256 out-of-band or transfer Sigstore attestation bundles plus `trusted_root.jsonl` ([code signing](https://github.com/avd-ops/avd-ops/blob/main/docs/code-signing.md) section 5.3), verify Microsoft signatures on `Save-Module` outputs before re-signing, and re-sign release ZIPs and `Save-Module` outputs with your enterprise certificate under `AllSigned` / App Control (noting SLSA digests apply prior to re-signing). |
