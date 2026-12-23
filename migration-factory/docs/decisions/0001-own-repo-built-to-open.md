# 0001. Private repository; single-pool plumbing graduated to `avd-ops` and Multicloud Rapid Migration Factory moved to private control plane

- **Status:** Superseded by `avd-ops` [ADR 0063](../../../docs/knowledge/decisions/0063-open-source-near-zero-avd-migration-factory.md) (2026-12-23; originally proposed 2026-10-21)
- **Context:** Originally created as a standalone private repository so that contracts and baseline plumbing could be incubated cleanly before graduating to `avd-ops`. On 2026-11-11, public contracts (`C27`–`C30`), standards (`gaps/migration-readiness.md`, `gaps/scale-and-sharding.md`), and native AVD Insights collection (`Export-AvdInsightsUsage.ps1`) graduated to `avd-ops/avd-assess`, `avd-ops/avd-current-state`, and `avd-ops/brain/`. On 2026-12-23 ([ADR 0063](../../../docs/knowledge/decisions/0063-open-source-near-zero-avd-migration-factory.md)), the full Layer A/B engine was open-sourced under MIT and folded into `avd-ops/migration-factory/`.

## Options
1. A folder in the existing private repo that holds the owner's other private work.
2. Its own private repo.

## Decision
Option 2. A dependency pin fetches a whole repo, so a folder there would hand anything that pins it unrelated confidential planning; that repo has no license; and opening a folder later means rewriting a shared history. Its own repo, private from the first commit with no private dependencies and synthetic fixtures only, opens with a license change and a visibility change.

## Consequences
- The factory reads only published contracts from the public repos, pinned by commit.
- Applications built on this method pin it instead of copying it; the earlier copy of this spec elsewhere becomes a pointer in a linked change.
- Measured input for estates not yet on AVD comes from a producer outside this repo through the published measured-usage contract.
