---
name: avd-ops-release-train
description: "Prepare and verify ADR 0029 single-repo SemVer releases and monthly Patch Tuesday + 7 days platform release trains across avd-ops repositories. Use when checking release readiness, promoting CHANGELOG.md, handing off owner-only git tag commands, updating platform-release.json and Makefile refs, or refreshing avd-ops.dev/releases.html."
argument-hint: "[repo name or 'train']"
---

# avd-ops Release Train

Use this skill for both **single-repo SemVer cuts** and the **monthly Patch Tuesday + 7 days platform release train** (3rd Tuesday of each month, ADR 0029).

## Safety Gate

- Releases are triggered by the **owner** through the central **1-click `Actions -> Cut Release` (`cut-release.yml`)** workflow in `avd-ops/avd-ops` (gated on `github.actor == 'nickprignano'`, using the scoped `avd-ops-release` GitHub App token).
- Direct `git tag` pushes on default branches are fallback-only and remain owner-only. Never push a release tag unless the owner explicitly tells you to push that exact tag in the current session.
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
2. **Trigger the central 1-click `Cut Release` dispatcher (preferred).** No rolling release PRs or local `git tag` commands required:

   ```powershell
   # Dry-run preview (default)
   gh workflow run cut-release.yml -R avd-ops/avd-ops -f target=all-changed -f dry_run=true

   # Cut all changed active repos (or pass a single repo name such as avd-assess)
   gh workflow run cut-release.yml -R avd-ops/avd-ops -f target=all-changed -f dry_run=false

   # Cut monthly platform-vYYYY.MM.PATCH release on avd-ops (with or without component repos)
   gh workflow run cut-release.yml -R avd-ops/avd-ops -f target=platform-only -f cut_platform_release=true -f dry_run=false
   ```

   `cut-release.yml` verifies default-branch CI is green, computes SemVer from conventional commits (or CalVer `platform-vYYYY.MM.PATCH` for the monthly train), pushes annotated tags via `avd-ops-release[bot]`, waits for published releases, and opens/updates the single `chore/release-bom` PR (`platform-release.json`, `Makefile`, `releases.html`, `releases-feed.xml`).
3. **Fallback (manual owner-only tags).** If the GitHub App installation or `Protect release tags (v*)` bypass is unavailable for a repo, copy the fallback `git tag -a` block printed by `release_preflight.py` (making sure each tagged commit is on the repo's default branch — `master` for `avd-landing-zone`, `main` for all others).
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
