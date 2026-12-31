---
title: "avd-current-state"
summary: "Archived read-only stub: standalone read-only collector, validator, and /intake/ portal (Design Intake) moved to avd-inspect (ADR 0084)"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/avd-current-state.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/avd-current-state.md
---

# avd-current-state

Archived read-only stub ([ADR 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)): the standalone read-only collector, validator, and `/intake/` (Design Intake) portal now live in [avd-inspect](avd-inspect.md).

The historical [avd-ops/avd-current-state](https://github.com/avd-ops/avd-current-state) repository stays archived read-only so existing release attestations and commit references remain intact. Active development continues in [avd-ops/avd-inspect](https://github.com/avd-ops/avd-inspect).

## What it did

Historically, it collected evidence, checked deployments read-only across selected control planes, and never changed estate resources.

- The collector built portable evidence packages across the five control planes (`azure`, `entra`, `intune`, `m365`, and `power-platform`), degrading gracefully to `unknown` for skipped or unconsented planes.
- The validator ran preflight and post-deployment checks across `-Planes` and wrote pass/fail reports from stage handoff manifests.
- Only `GET`, `Get-`, and `Test-` calls with zero write scopes were allowed, guarded by `ReadOnlyGuard.Tests.ps1` in CI.
- The facts script turned packages into redacted `C11` snapshots and `-StatusReport` offline HTML estate dashboards.

## How it maps to avd-inspect

All active scripts, tests, and Zone A portals (`/intake/`, `/assess/`, `/status/`) moved to [avd-inspect](avd-inspect.md) under ADR 0084.

- `C11` facts and `C21` assessment results feed [avd-toolkit](avd-toolkit.md) (`workbench/`, `standards/`, and `deploy/`) and `avd-ops/brain/`.
- Zone A portals live at `https://avd-ops.app/intake/` (Design Intake; `301` from `/interrogate/*`), `https://avd-ops.app/assess/`, and `https://avd-ops.app/status/` (bare `*.github.io` origins emit no HTTP CSP and refuse portal boot).

## Read more in the repo

Active scripts and portals are maintained in `avd-inspect`; the archived stub preserves historical links.

- [Active repo: avd-ops/avd-inspect](avd-inspect.md)
- [Archived stub README](https://github.com/avd-ops/avd-current-state/blob/main/README.md)
- [Design Intake portal](https://avd-ops.app/intake/)
- [Estate status dashboard](https://avd-ops.app/status/)
- [Assessment portal](https://avd-ops.app/assess/)
