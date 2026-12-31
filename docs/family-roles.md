# Three repositories, clear boundaries

A convention for every repository in the `avd-ops` organization ([ADR 0051](knowledge/decisions/0051-federalavd-alignment-chaining-and-universal-documentation.md), [ADR 0053](knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md), [ADR 0078](knowledge/decisions/0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md), and [ADR 0084](knowledge/decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)): which active repository owns which surface, and which way dependencies are allowed to flow. `Azure/FederalAVD` is the default reference Azure AVD deployer.

## Three active repositories (ADR 0084)

| Repo | Role | What it owns |
|---|---|---|
| [avd-ops](https://github.com/avd-ops/avd-ops) | Front door, KB, CI hub, and client linecheck | Documentation site (`avd-ops.dev`), organizational second-brain KB (`docs/knowledge/` and `brain/`), `/linecheck/` and `/deploy/` browser tools, design system (`site/assets/`), Cloudflare app router (`workers/app-router/`), and centralized reusable workflows (`reusable-hygiene.yml`, `reusable-release.yml`, `reusable-security.yml`). |
| [avd-inspect](https://github.com/avd-ops/avd-inspect) | Standalone read-only collector and `/interrogate/` | Read-only PowerShell discovery across all five control planes (`azure`, `entra`, `intune`, `m365`, `power-platform`), preflight/post-deploy `C21` validation, redacted `C11` facts, and the `/interrogate/` portal (replaces archived `avd-current-state`). |
| [avd-toolkit](https://github.com/avd-ops/avd-toolkit) | Unified toolkit monorepo (`standards/`, `deploy/`, `benchmark/`, `workbench/`, `portals/`) | Assessment methodology and shared contracts (`standards/`, formerly `avd-assess`), MissionLZ + `Azure/FederalAVD` + non-Azure `planes/` deployment orchestration (`deploy/`, formerly `avd-landing-zone`), dual-ended benchmark harness and sandbox runner (`benchmark/`, formerly `avd-benchmark`), governed agents, `remediate/`, and AVD Workbench (`workbench/`, formerly `avd-swarm` and `avd-remediate`), and consolidated portals (`portals/`). |

Prior standalone repositories (`avd-current-state`, `avd-assess`, `avd-benchmark`, `avd-landing-zone`, `avd-swarm`, `avd-remediate`, `avd-linecheck`, `avd-second-brain`, and `avd-hcl`) remain frozen as read-only archived references per [`lifecycle.json`](../lifecycle.json). Optional Liquidware partner tooling lives outside the org in [`nickprignano/lw-automation`](https://github.com/nickprignano/lw-automation).

## The rules

1. **`avd-inspect` stays strictly read-only and self-contained.** It works with no `avd-toolkit` deployment or automation components present; `ReadOnlyGuard.Tests.ps1` enforces explicit `Get-`/`Test-`/`Export-`/`ConvertTo-`/`ConvertFrom-`/`Resolve-`/`Select-` verb allowlists.
2. **Dependencies point down, never up.** Automation and orchestration layers (`avd-toolkit/workbench/`, `avd-ops/brain/`) read redacted contracts from `avd-inspect` and `avd-toolkit/standards/`. Nothing in `avd-inspect` or `avd-toolkit/standards/` fails because an automation agent is absent or disabled.
3. **`avd-toolkit/standards/` is the map and the dictionary, never an Azure runtime tool.** It holds pinned Microsoft Learn references, claim states, observations, gaps, and shared JSON schemas (`C11`, `C19`, `C20`, `C21`, `C25`, `C26`, `C38`) without calling Azure APIs directly.
4. **The family ends at its contracts ([Decision 0003](knowledge/decisions/0003-the-family-ends-at-its-contracts.md)).** Work built outside `avd-ops` reads published contracts at pinned versions; no script, workflow, or test in the active repos depends on external or private repositories.

When deciding whether to build a capability inside `avd-toolkit` or adopt an upstream tool, follow [build or adopt](build-or-adopt.md).
