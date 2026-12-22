---
name: avd-ops-family-sync
description: "Audit and synchronize cross-repo pins across the avd-ops repositories. Use when updating 40-character SHA pins for reusable workflows (reusable-hygiene.yml, reusable-kb-capture.yml, reusable-release.yml, reusable-security.yml), matching tools-ref inputs, bumping PINS.json/FOUNDATION-PINS.json or *.lock.json manifests, checking Makefile vs platform-release.json drift, or running scripts/family-check.mjs."
argument-hint: "[upstream repo or workflow name]"
---

# avd-ops Family Sync

Use this skill to keep centralized reusable workflows, L0 contract pins, and consumer refs aligned across all active repositories in `repos.json` (ADR 0046).

## Cross-Repo Lane Gate

- Always present the ordered consumer PR wave to the owner and confirm go before modifying sibling repositories (`AGENTS.md`).

## Procedure

1. **Fast-forward clean local checkouts first.** Before auditing, run the `avd-ops-org-cadence` sync loop so stale local sibling checkouts do not report already-merged drift.
2. **Run the unified pin and workflow audit.** From the `avd-ops` root (`py -3` on Windows, `python3` on Linux/Cloud Shell):

   ```powershell
   py -3 .claude/skills/avd-ops-family-sync/scripts/audit_family_pins.py --workspace ..
   ```

   This emits one report covering:
   - Reusable workflow SHA pins (`reusable-hygiene.yml`, `reusable-kb-capture.yml`, `reusable-release.yml`, `reusable-security.yml`), including unpinned `@main` refs and `tools-ref:` mismatches (content-aware: pins that already contain the latest commit touching the workflow and its owned scripts report `in-sync`).
   - L0 `PINS.json`, `FOUNDATION-PINS.json`, and `site/assets/*.lock.json` lag plus co-change sets (via `scripts/kb/pin_graph.py`).
   - `Makefile` (`LZ_REF`, `CS_REF`, `ASSESS_REF`) drift against `platform-release.json`.
3. **Run the family hygiene sweep.** Check README brand line, notice, `## How it connects`, strict UTF-8 / no mojibake, and banned strings across local checkouts:

   ```powershell
   node scripts/family-check.mjs --dir ..
   ```

4. **Review inventory and confirm PR wave.** Read [pin and workflow inventory](./references/pin-and-workflow-inventory.md) and confirm the ordered list of consumer repositories with the owner before opening sibling PRs.
5. **Update consumers in topological order.** Update upstream repositories (`avd-ops`, `avd-assess`) first, then downstream consumers:
   - Bump **both** `uses: avd-ops/avd-ops/.github/workflows/reusable-*.yml@<40-char-sha>` and its matching `tools-ref: '<40-char-sha>'` input in the same file when present.
   - Regenerate `sbom.spdx.json` (`python3 ../avd-ops/scripts/ops/sbom.py --root .`) whenever editing `.github/workflows/*.yml` in a repo that tracks `sbom.spdx.json`.
   - Update `PINS.json`, `FOUNDATION-PINS.json`, or `*.lock.json` manifests using the upstream commit SHA and release tag.
   - Run the consumer repo's local checks and open a PR with a `No KB entry: <reason>` line (or KB entry / `KB: <link>`).
6. **Confirm zero remaining drift.** After consumer PRs merge and local checkouts fast-forward:

   ```powershell
   py -3 .claude/skills/avd-ops-family-sync/scripts/audit_family_pins.py --workspace .. --fail-on-drift
   ```
