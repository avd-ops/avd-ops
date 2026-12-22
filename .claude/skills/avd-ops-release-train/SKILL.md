---
name: avd-ops-release-train
description: "Prepare and verify ADR 0029 single-repo SemVer releases and monthly Patch Tuesday + 7 days platform release trains across avd-ops repositories. Use when checking release readiness, promoting CHANGELOG.md, handing off owner-only git tag commands, updating platform-release.json and Makefile refs, or refreshing avd-ops.dev/releases.html."
argument-hint: "[repo name or 'train']"
---

# avd-ops Release Train

Use this skill for both **single-repo SemVer cuts** and the **monthly Patch Tuesday + 7 days platform release train** (3rd Tuesday of each month, ADR 0029).

## Safety Gate

- Tags on default branches are **owner-only**. Never push a release tag unless the owner explicitly tells you to push that exact tag in the current session. Always emit copy-paste `git tag -a` and `git push origin <tag>` commands for review.
- Do not modify `platform-release.json` until the underlying GitHub Releases are actually published (non-draft).

## Procedure

1. **Run release preflight.** From the `avd-ops` root (`py -3` on Windows, `python3` on Linux/Cloud Shell):

   ```powershell
   # Offline check against local sibling checkouts and platform-release.json
   py -3 .claude/skills/avd-ops-release-train/scripts/release_preflight.py --workspace ..

   # Online check against GitHub Releases (uses GITHUB_TOKEN / GH_TOKEN if set)
   py -3 .claude/skills/avd-ops-release-train/scripts/release_preflight.py --workspace .. --online
   ```

   Pass `--repo <name>` (repeatable) for a single-repo cut.
2. **Check specialized gates.** Read [repo release matrix](./references/repo-release-matrix.md) before cutting any repo with custom release requirements (`avd-assess`, `avd-current-state`, `avd-swarm`, `avd-landing-zone`, `avd-ops`, or parked `avd-hcl`).
3. **Prepare CHANGELOG promotion PR (when needed).** Promote `## Unreleased` entries to `## [X.Y.Z] - YYYY-MM-DD` (Keep a Changelog 1.1.0). Keep pre-release work under `## Unreleased`. Validate and open the PR with `avd-ops-pr-ship`, then wait for owner merge and green default-branch CI.
4. **Hand off owner-only tag commands.** Copy the exact `git tag -a` and `git push origin <tag>` block printed by `release_preflight.py` (making sure each tagged commit is on the repo's default branch — `master` for `avd-landing-zone`, `main` for all others).
5. **Verify published releases.** After the owner pushes the tag and the release workflow finishes:

   ```powershell
   gh release view <tag> -R avd-ops/<repo> --json tagName,isDraft,isPrerelease,assets,url
   ```

   Confirm `isDraft` is `false`, `.sha256` checksums are attached (when assets exist), and provenance attestation succeeded (where enabled).
6. **Refresh platform BOM and `avd-ops.dev/releases.html` via PR.**
   - Update `platform-release.json`:

     ```powershell
     py -3 scripts/ops/release_train.py --repos-file repos.json --manifest platform-release.json --force --write-manifest
     ```

     For a monthly train cut, also update `platformVersion` (`YYYY.MM.0` or `.PATCH`) and `releasedAt`.
   - Update `Makefile` (`LZ_REF`, `CS_REF`, `ASSESS_REF`) if any of those three repos cut a new tag.
   - Refresh the release snapshot and site page:

     ```powershell
     node scripts/site/fetch-releases.mjs
     node scripts/site/build-releases.mjs
     ```

   - Finish with `avd-ops-pr-ship` (`pr_preflight.py --fix`) and open the BOM update PR.
