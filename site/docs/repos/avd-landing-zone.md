---
title: "avd-landing-zone"
summary: "Archived read-only stub: AI-assisted AVD and Windows 365 landing-zone front door moved to avd-toolkit (deploy/, ADR 0084)"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/avd-landing-zone.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/avd-landing-zone.md
---

# avd-landing-zone

Archived read-only stub ([ADR 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)): the AI-assisted AVD and Windows 365 landing-zone front door now lives in [avd-toolkit](avd-toolkit.md) (`deploy/`).

The historical [avd-ops/avd-landing-zone](https://github.com/avd-ops/avd-landing-zone) repository stays archived read-only to preserve historical pins and references. Active `deploy/` orchestration (`deploy/v*` tags, `Azure/missionlz`, `Azure/FederalAVD`, and `planes/`) continues in [avd-ops/avd-toolkit](https://github.com/avd-ops/avd-toolkit).

## What it did

Historically, it hosted the landing-zone front door composing `Azure/missionlz`, `Azure/FederalAVD`, and non-Azure `planes/` overlays.

- Chained Hub/Platform deployments (`Azure/missionlz` via `C37`, [decision 0077](../decisions/0077-missionlz-platform-landing-zone-and-c37-chaining.md)) and AVD spoke deployments (`Azure/FederalAVD` via `deploy-config/v2`, [decision 0051](../decisions/0051-federalavd-alignment-chaining-and-universal-documentation.md)).
- Hosted non-Azure control-plane overlays (`planes/entra/`, `planes/intune/`, `planes/m365/`, `planes/security/`, `planes/platform/`, `planes/power-platform/`, and `planes/networking/`), enforced three fail-closed cloud profiles (`commercial`, `w365-gcc`, `usgov-gcch`), and packaged read-only agent skills.

## How it maps to avd-toolkit

All active `deploy/` orchestration, CLI harnesses, and `planes/` overlays now live in `avd-toolkit/deploy/` on `main`, with `https://avd-ops.app/deploy/` as the sole hosted browser stepper.

- Consumes canonical schemas in `avd-toolkit/standards/` and dated pricing snapshots in `avd-ops` ([decision 0074](../decisions/0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md)).
- Pairs with read-only [avd-inspect](avd-inspect.md) (`C11`/`C21`) and brownfield attachment hooks ([decision 0036](../decisions/0036-relax-vendor-and-greenfield-stance-for-research.md), [decision 0050](../decisions/0050-brownfield-hooks-and-entra-joined-hybrid-identity-boundary.md)).
- Preserves `https://avd-ops.app/deploy/` ([decision 0064](../decisions/0064-federalavd-paste-back-deploy-stepper.md), [decision 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)) as the hosted browser stepper and `avd-toolkit/benchmark/` for sandbox runners ([decision 0066](../decisions/0066-avd-benchmark-sandbox-runner-and-fleet-kit.md)).

## Read more in the repo

Active deploy code lives in `avd-toolkit/deploy/`; the archived stub preserves the Wave 1 rollback tag and historical refs.

- [Active repo: avd-ops/avd-toolkit (`deploy/`)](avd-toolkit.md)
- [Reframe specification](https://github.com/avd-ops/avd-ops/blob/main/docs/avd-landing-zone-reframe-spec.md)
- [Archived stub README](https://github.com/avd-ops/avd-landing-zone/blob/master/README.md)
- [Hosted deployment stepper](https://avd-ops.app/deploy/)
