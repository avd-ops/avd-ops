---
title: "avd-ops"
description: "Open-source measurement, benchmarking, validation, and governed automation for any Azure Virtual Desktop estate."
canonical: https://avd-ops.dev/
---

# avd-ops

> Community research project. Use at your own risk. No warranty. Built on my own time for research and learning. Not affiliated with, endorsed by or supported by my employer or Microsoft. Don't run any of it in production or against tenants that matter. Test in a dedicated lab subscription and tenant first. Provided "as is", without warranty of any kind, under each repo's license. You use it at your own risk and own the Azure charges it incurs. Contributions and forks are welcome and encouraged.

Open-source toolkit for measuring, validating, benchmarking, and safely automating any Azure Virtual Desktop (AVD) estate alongside Azure/FederalAVD or existing infrastructure code.

## Agent discovery

- [LLM documentation index](https://avd-ops.dev/llms.txt)
- [Full published documentation](https://avd-ops.dev/llms-full.txt)
- [Agent Skills discovery index](https://avd-ops.dev/.well-known/agent-skills/index.json)
- [ARD AI Catalog manifest](https://avd-ops.dev/.well-known/ai-catalog.json)
- [XML sitemap](https://avd-ops.dev/sitemap.xml)
- [Public static demo hub (avd-ops.app)](https://avd-ops.app/llms.txt)

## Interactive demos (static Contoso sample data)

- [Demo hub](https://avd-ops.app/) — zero sign-in, zero backend storage, zero Azure spend
- [AVD Workbench](https://workbench.avd-ops.app/)
- [Deploy stepper (Zone A)](https://avd-ops.app/deploy/)
- [Assessment portal (Zone A)](https://avd-ops.app/assess/)
- [Estate status dashboard (Zone A)](https://avd-ops.app/status/)
- [Design interrogation](https://avd-ops.app/interrogate/)
- [Benchmark explorer](https://avd-ops.app/benchmark/)
- [Client network check](https://avd-ops.app/linecheck/)

## Repositories by layer

### Assess and benchmark

Discover any AVD estate, score against pinned standards, and measure live host performance.

- [avd-inspect](https://github.com/avd-ops/avd-inspect) (proven) — Standalone read-only PowerShell collector, validator, and /intake/ portal (Design Intake) (replaces avd-current-state, ADR 0084) | Demo: https://avd-ops.app/intake/ | [Guide](https://avd-ops.dev/family/avd-inspect.html)
- [avd-current-state](https://github.com/avd-ops/avd-current-state) (parked) — Archived read-only stub; standalone read-only collector, validator, and /intake/ portal (Design Intake) moved to avd-ops/avd-inspect (ADR 0084) | Demo: https://avd-ops.app/intake/ | [Guide](https://avd-ops.dev/family/avd-current-state.html)
- [avd-assess](https://github.com/avd-ops/avd-assess) (parked) — Archived read-only stub; standards, methods, and shared contracts moved to avd-ops/avd-toolkit (standards/, ADR 0084) | [Guide](https://avd-ops.dev/family/avd-assess.html)
- [avd-benchmark](https://github.com/avd-ops/avd-benchmark) (parked) — Archived read-only stub; benchmark harness, sandbox runner, and explorer moved to avd-ops/avd-toolkit (benchmark/, ADR 0084) | Demo: https://avd-ops.app/benchmark/ | [Guide](https://avd-ops.dev/family/avd-benchmark.html)

### Remediate and check

Deployment-agnostic remediation workflows and client-side network checks.

- [avd-remediate](https://github.com/avd-ops/avd-remediate) (parked) — Archived read-only; troubleshooting portal, C24 probes, and playbooks folded into avd-toolkit (workbench/remediate/, ADR 0056 & ADR 0084) | [Guide](https://avd-ops.dev/family/avd-remediate.html)
- [avd-linecheck](https://github.com/avd-ops/avd-linecheck) (parked) — Archived read-only; browser network check folded into avd-ops (live at https://avd-ops.app/linecheck/, ADR 0056) | Demo: https://avd-ops.app/linecheck/ | [Guide](https://avd-ops.dev/family/avd-linecheck.html)

### Governed automation

Organizational estate memory and human-gated automation on top.

- [avd-toolkit](https://github.com/avd-ops/avd-toolkit) (proven) — Unified toolkit monorepo: standards/, deploy/, benchmark/, workbench/, and portals/ (ADR 0084) | Demo: https://workbench.avd-ops.app/ | [Guide](https://avd-ops.dev/family/avd-toolkit.html)
- [avd-swarm](https://github.com/avd-ops/avd-swarm) (parked) — Archived read-only stub; governed Desktop DevOps agents and AVD Workbench moved to avd-ops/avd-toolkit (workbench/, ADR 0084) | Demo: https://workbench.avd-ops.app/ | [Guide](https://avd-ops.dev/family/avd-swarm.html)
- [avd-second-brain](https://github.com/avd-ops/avd-second-brain) (parked) — Archived read-only; operational KB and runtime engine folded into avd-ops (docs/knowledge/ and brain/, ADR 0056) | [Guide](https://avd-ops.dev/family/avd-second-brain.html)

### Deployer overlays (maintenance)

Optional non-Azure control-plane overlays alongside Azure/FederalAVD or your existing IaC.

- [avd-landing-zone](https://github.com/avd-ops/avd-landing-zone) (parked) — Archived read-only stub; AI-assisted AVD and Windows 365 landing-zone front door moved to avd-ops/avd-toolkit (deploy/, ADR 0084) | Demo: https://avd-ops.app/deploy/ | [Guide](https://avd-ops.dev/family/avd-landing-zone.html)
- [avd-hcl](https://github.com/avd-ops/avd-hcl) (parked) — Retired read-only HCL IaC reference (no OpenTofu port; adopt Azure/FederalAVD or upstream AVM) | [Guide](https://avd-ops.dev/family/avd-hcl.html)

## Key documentation

- [Repository guides](https://avd-ops.dev/docs/repos/index.md)
- [First principles](https://avd-ops.dev/docs/concepts.md)
- [Architecture decisions](https://avd-ops.dev/docs/decisions/index.md)
- [Lab walkthrough](https://avd-ops.dev/docs/getting-started/lab-walkthrough.md)
- [Cloud Shell conventions](https://avd-ops.dev/docs/getting-started/cloud-shell.md)
- [Security review](https://avd-ops.dev/security.html)
- [Legal notice and trademarks](https://avd-ops.dev/legal.html)
- [Privacy notice](https://avd-ops.dev/privacy.html)
