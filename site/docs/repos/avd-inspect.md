---
title: "avd-inspect"
summary: "Standalone read-only PowerShell collector, deployment validator, and /intake/ portal (Design Intake) across all five AVD control planes (ADR 0084)"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/avd-inspect.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/avd-inspect.md
---

# avd-inspect

Standalone read-only PowerShell collector, validator, and `/intake/` portal (Design Intake) across all five AVD control planes ([ADR 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)).

`avd-ops/avd-inspect` replaces `avd-current-state` while preserving a physical repository-level trust boundary: zero shared `GITHUB_TOKEN`, zero Azure OIDC, and zero Actions cache shared with write, spend, or AI subtrees. It owns the standalone **`/intake/`** (**Design Intake**) header tab (permanent `301` redirects from `/interrogate/*`) and upstream **`/assess/`** and **`/status/`** portals, and embeds `profiles.readonly` in every release zip.

The repo is the source of truth: [avd-ops/avd-inspect](https://github.com/avd-ops/avd-inspect). This page says where it fits alongside [avd-toolkit](avd-toolkit.md).

## What it does

It inspects any AVD or Windows 365 estate read-only across Azure, Entra ID, Intune, Microsoft 365, and Power Platform and emits redacted `C11` facts and `C21` reports.

- Runs `avd_current_state_collector.ps1`, `avd_deployment_validator.ps1`, `avd_current_state_facts.ps1`, and companion `Export-Avd*` reporting scripts using an allowlist-enforced `ReadOnlyGuard.Tests.ps1` suite.
- Vendors or digest-pins the minimal `standards/` schema subset from [avd-toolkit](avd-toolkit.md) with zero runtime coupling to `avd-toolkit`.
- Publishes unsigned, SLSA/provenance-attested (`$0/mo`) release zips from a single isolated `--no-cache` job (`gh attestation verify ... --repo avd-ops/avd-inspect --deny-self-hosted-runners`) with `profiles.readonly` disclaimer validation.

## How it fits

Its redacted `C11` snapshots feed [avd-toolkit](avd-toolkit.md) (`workbench/` and `benchmark/`) and validate `deploy/` outcomes without holding any write credentials.

- Replaces [avd-current-state](avd-current-state.md) (archived stub) while keeping the standalone `/intake/` (Design Intake) portal on `avd-ops.app/intake/` (with permanent `301` redirects from `/interrogate/*`) and refusing boot on `*.github.io`.
- Uses the standards, citation graph, and schemas published in `avd-toolkit/standards/` (rendered on [avd-ops.dev/standards/](https://avd-ops.dev/standards/)).

## Read more in the repo

The repository holds the full scripts, Pester tests, and attestation verification commands.

- [README and quick start](https://github.com/avd-ops/avd-inspect/blob/main/README.md)
- [Design Intake portal](https://avd-ops.app/intake/)
- [Assessment portal](https://avd-ops.app/assess/)
- [Estate status dashboard](https://avd-ops.app/status/)
