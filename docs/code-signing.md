# Code signing and release provenance for family scripts

A convention for every active repo in `avd-ops` ([Decision 0008](knowledge/decisions/0008-code-signing.md), superseded in release mechanics by [ADR 0074](knowledge/decisions/0074-finops-sizing-and-placement-engine-for-avd-workbench.md) and [ADR 0084](knowledge/decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)).

## 1. Short answer

- **Active `avd-ops` releases are unsigned, immutable GitHub Releases with `$0/mo` SLSA build-provenance attestations (`actions/attest-build-provenance`).** Neither Cloud Shell, macOS, Linux, nor a local `git clone` checks Authenticode signatures.
- **Verify provenance via GitHub CLI (`gh attestation verify`) and SHA-256 digests.** Active `avd-inspect` and `avd-toolkit` (`standards/v*`, `deploy/v*`, `benchmark/v*`, `workbench/v*`) releases ship immutable zip bundles + SLSA provenance attestations via `.github/workflows/reusable-release.yml`.
- **Optional enterprise Authenticode:** Azure Artifact Signing (~$9.99/mo) is deferred/optional rather than required before shipping. Organizations enforcing `AllSigned` or App Control on managed endpoints should verify the downloaded release attestation and re-sign with their own enterprise code-signing certificate.
- **Do not sign scripts in place inside git.** Appended signature blocks break byte-identical pins and line-ending consistency (section 6).

## 2. Historical audit (2026-10-21) vs. current release posture (ADR 0074 / ADR 0084)

Historical 2026-10-21 baseline before immutable releases and consolidation (when standalone `avd-landing-zone`, `avd-current-state`, `avd-swarm`, and `avd-second-brain` were active):

| Path a script takes | Historical note | Current posture (ADR 0074 / ADR 0084) |
| --- | --- | --- |
| Cloud Shell block: `git clone` / `git pull` | No release tag pins | Commands pin release tags or verified `avd-inspect` / `avd-toolkit` refs |
| `iwr ... \| iex` one-liners | None found in any public repo | Still banned across CI/tests |
| Release assets, tags, attestations | None at 2026-10-21 | Active `avd-inspect` (`v*`) and `avd-toolkit` (`standards/v*`, `deploy/v*`, `benchmark/v*`, `workbench/v*`) releases ship immutable zip bundles + SLSA provenance via `.github/workflows/reusable-release.yml` |
| Authenticode signatures | None | Releases are unsigned; enterprise adopters re-sign locally after verifying SLSA provenance |

## 3. What signing would add, and for whom

Two different promises are often both called "signing":

- **Authenticode** says "a certificate authority checked who the publisher is, and this file has
  not changed since they signed it". Windows checks it, and only Windows.
- **Provenance** (GitHub artifact attestations, Sigstore, SLSA) says "this exact file was built by
  this workflow, from this commit, of this repository". Anyone can check it with `gh`, on any OS.

| Where the script runs | Does anything check a signature? | What helps |
| --- | --- | --- |
| Azure Cloud Shell (PowerShell or Bash prompt) | No. Cloud Shell is Linux; on non-Windows PowerShell the execution policy is `Unrestricted` and can't be changed, and `Get-AuthenticodeSignature` does not exist | A release tag and `gh release verify` (GitHub CLI is preinstalled in Cloud Shell) |
| macOS or Linux, `pwsh` or `bash` | No, same as above | Same |
| Windows, PowerShell 7 or 5.1, default `RemoteSigned`, from `git clone` | No. Git does not add the Mark of the Web, so local files run | Same |
| Windows, `RemoteSigned`, file downloaded in a browser (a zip or a `.ps1`) | Yes. The download carries the Mark of the Web, so an unsigned script is blocked until signed or unblocked | Authenticode |
| Windows, `AllSigned` set by Group Policy | Yes, every script, and the publisher must be trusted: an interactive prompt, or the signing certificate in Trusted Publishers. Both key on the leaf certificate, and Artifact Signing issues a new one every day, so each release is a new publisher to PowerShell | Authenticode plus the release's certificate pushed to Trusted Publishers, or the organization re-signs |
| Windows with App Control for Business (WDAC) or AppLocker script enforcement | Yes. An unsigned script runs in Constrained Language Mode or not at all; a signed one runs in Full Language Mode only if the policy allows that signer or that hash | Authenticode, plus the organization adding a rule (section 5) |
| Intune platform script with "Enforce script signature check" | Yes, the signer must be in Trusted Publishers (same leaf-certificate problem as `AllSigned`; nobody can answer a prompt in system context). Platform scripts must stay under 200 KB | The organization re-signs, or pushes that release's certificate |
| Run Command, image builder step, Automation runbook | No. Azure runs the content it was given | The pinned commit or tag the template was built from |

Execution policy is not a security boundary (Microsoft says so); App Control is. Organizations whose policy enforces `AllSigned` or App Control for Business on managed endpoints verify the SLSA build-provenance attestation on the downloaded `avd-inspect` / `avd-toolkit` bundle and re-sign with their own enterprise CA (section 5).

## 4. Options

Family rules applied: open source or Microsoft platform only, keyless where possible, no secret
in any repo, and the owner pays for anything that bills.

| Option | Kind | Keyless from Actions | Cost | verdict |
| --- | --- | --- | --- | --- |
| **GitHub immutable releases** (tag locked to a commit, assets can't change, release attestation) | Provenance | Yes, nothing to manage | $0 | **Adopted** |
| **GitHub artifact attestations** (`actions/attest-build-provenance`, Sigstore public-good instance for public repos, SLSA build provenance) | Provenance | Yes, the workflow's OIDC token | $0 for public repos | **Adopted** (`reusable-release.yml`) |
| **Azure Artifact Signing** (formerly Trusted Signing; Microsoft-managed keys in an HSM, certificates renewed daily and valid 72 hours, a durable per-profile EKU) | Authenticode, publicly trusted | Yes: `azure/login` with a federated credential, then Microsoft's signing action | Basic $9.99 a month | **Deferred / optional** (`ADR 0074` unsigned attested posture; adopters re-sign locally if required) |
| Sigstore `cosign sign-blob` on its own | Provenance | Yes | $0 | Not needed: GitHub attestations wrap the same Sigstore service |
| SignPath Foundation (free for OSI-licensed projects) | Authenticode | Yes | $0 | Prior art only |
| Organization validation (OV) certificate from a commercial CA | Authenticode | Possible via cloud HSM | ~$150–300/yr + HSM | Reject |
| minisign or GPG signatures | Detached signature | No: long-lived private key | $0 | Reject |
| Self-signed / enterprise CA re-signing | Authenticode | n/a | $0 | **Recommended for adopter `AllSigned` / App Control orgs** |

## 5. Standard release & verification flow

### 5.1 Active repositories (`avd-inspect`, `avd-toolkit`) ($0)

1. **Immutable releases + tag rulesets (`v*`, `<component>/v*`):** Protected by ADR 0029 tag rulesets and `reusable-release.yml`.
2. **Release verification from Cloud Shell or local `pwsh`:**

```bash
gh auth status >/dev/null 2>&1 || gh auth login
gh release verify vX.Y.Z -R avd-ops/avd-inspect
```

3. **Unsigned attested zips:** All active release zips ship unsigned with SLSA provenance (`actions/attest-build-provenance`) and SHA-256 checksums; no Authenticode signatures are committed to git.

### 5.2 The log bundle collector (`avd-inspect`): attested and optionally enterprise-signed

The client log bundle collector lives in [`avd-inspect`](https://github.com/avd-ops/avd-inspect) and ships as an unsigned, immutable release zip with `$0/mo` SLSA build-provenance attestations (`actions/attest-build-provenance`) via `reusable-release.yml` (ADR 0074/0084):

```bash
gh attestation verify ./avd-inspect-<version>.zip -R avd-ops/avd-inspect --signer-workflow avd-ops/avd-inspect/.github/workflows/release.yml --source-ref refs/tags/vX.Y.Z
```

Helpdesks deploying to endpoints under `AllSigned` or App Control for Business can verify the SLSA provenance first and then:
- **re-sign with their own enterprise code-signing certificate** (recommended for `AllSigned` and Intune signature enforcement); or
- deploy an explicit App Control hash rule for that release.

For optional future Azure Artifact Signing setup ($9.99/mo, deferred), see [artifact-signing-setup.md](runbooks/artifact-signing-setup.md).

### 5.3 What a person can verify offline

| Check | Offline? |
| --- | --- |
| Authenticode on Windows | The chain and timestamp, yes. Revocation needs the network or a cached list |
| Artifact attestation | Yes, after fetching two files while online: `gh attestation download <file> -R <repo>` and `gh attestation trusted-root > trusted_root.jsonl`, then `gh attestation verify <file> -R <repo> --signer-workflow <owner>/<repo>/.github/workflows/<workflow>.yml --source-ref refs/tags/<tag> --bundle <bundle> --custom-trusted-root trusted_root.jsonl` (`gh >= 2.50`; `avd-toolkit` `release.yml` pins `--signer-workflow avd-ops/avd-toolkit/.github/workflows/release.yml --predicate-type https://slsa.dev/provenance/v1`). The trusted root is good until Sigstore rotates keys, a few times a year, and a revoked key is unknown offline until the root is fetched again |
| A SHA-256 hash | Yes, but a hash published on the same site as the file proves nothing if that site is compromised; it is a convenience, not evidence |

## 6. Things that break if done carelessly

- **Signing changes the file.** The signature block is appended to the script, so a signed copy
  never matches a pinned SHA-256 or a byte-identical vendored copy. Sign release assets only.
- **Line endings.** Authenticode covers the exact bytes. A Windows checkout with
  `core.autocrlf` turns a signed LF file into an invalid CRLF one. Another reason to sign only
  release assets.
- **No timestamp, no signature after three days.** Artifact Signing certificates last 72 hours;
  an untimestamped signature stops validating when the certificate expires.
- **Modules and Constrained Language Mode.** A signed script that imports an unsigned module
  crosses a trust boundary and the import is refused under App Control; the log bundle ships as
  one file for this reason.
- **The publisher name is a legal name.** For an individual, Artifact Signing takes the legal name
  and address from the Azure billing account (type Individual) and puts the validated name in
  every certificate; a custom name is not allowed. The subject may also carry city and state; check
  the profile's subject before signing anything public. Free, trial and sponsored subscriptions
  are refused. Identity validation must be renewed (Microsoft quotes 1 to 20 business days for the
  review), and if it lapses, signing stops.
- **Signing does not fix SmartScreen at once.** A new publisher builds reputation over weeks; EV
  certificates no longer skip that.
- **The Windows root list.** Microsoft says Artifact Signing's code-signing CAs are leaving the
  cross-vendor CA database and the Trusted Root Program but stay on the Windows platform trust
  list. Windows is the only place the signature is checked, so this does not change the plan, but
  a locked-down device that never updates its root list needs the root deployed (section 5.2).

## 7. Cost

| Item | Monthly | When |
| --- | --- | --- |
| Immutable releases, attestations, Actions on public repos (Windows runner included) | $0 | Now |
| Artifact Signing, Basic (optional future Authenticode) | $9.99/mo when enabled | Deferred under ADR 0074/0084 unsigned SLSA-attested posture |
| Anything else (OV certificate, HSM, Premium tier at $99.99) | Not planned | |

If Azure Artifact Signing is ever enabled later, the account lives in the owner's own subscription and bills for a whole month from the day it is created. Delete the account when nothing is being signed; existing signatures stay valid.

## 8. Operational checks & optional owner path

1. Keep immutable releases and ADR 0029 tag rulesets active on `avd-ops`, `avd-inspect`, and `avd-toolkit`.
2. Ship release zips via `avd-ops/avd-ops/.github/workflows/reusable-release.yml` with `$0/mo` SLSA provenance attestations.
3. If an enterprise Authenticode signature is explicitly requested later, follow [runbooks/artifact-signing-setup.md](runbooks/artifact-signing-setup.md) in `avd-inspect` with an OIDC `release` environment.

## 9. Open questions (settled in ADR 0074 / ADR 0084)

- **Unsigned SLSA-attested posture (`$0/mo`):** Settled in [ADR 0074](knowledge/decisions/0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md) and [ADR 0084](knowledge/decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md). Active `avd-inspect` and `avd-toolkit` releases ship immutable zips with SLSA attestations; helpdesks under `AllSigned` or Intune enforcement verify provenance and re-sign with their own enterprise certificate.
- **Private repositories:** GitHub artifact attestations on Free/Pro/Team plans cover public repositories only; private companion repositories (`avd-private`) rely on tag rulesets and immutable releases.

## 10. Review

Red-teamed before initial acceptance (`2026-10-21`) and updated (`2026-12-31`) to reflect ADR 0074/0084 unsigned SLSA-attested releases across `avd-inspect` and `avd-toolkit`.

## 11. Sources

Microsoft Learn: Artifact Signing overview, certificate management, trust models, signing integrations, FAQ; code-signing options for Windows app developers; SmartScreen reputation; App Control script enforcement; Intune platform scripts; `about_Execution_Policies`, `Set-ExecutionPolicy`, `Get-AuthenticodeSignature`, `about_Language_Modes`; Azure Cloud Shell features. GitHub Docs: artifact attestations, verifying attestations offline, immutable releases. Family: [ADR 0029](knowledge/decisions/0029-platform-release-standard.md), [ADR 0074](knowledge/decisions/0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md), [ADR 0084](knowledge/decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md).
