---
title: "0064. Ship a zero-credential FederalAVD paste-back deployment stepper in avd-ops"
summary: ""
topic: "decisions"
status: "proposed"
canonical: https://avd-ops.dev/docs/decisions/0064-federalavd-paste-back-deploy-stepper.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0064-federalavd-paste-back-deploy-stepper.md
---

# 0064. Ship a zero-credential FederalAVD paste-back deployment stepper in avd-ops

Build a standalone, zero-network `Azure/FederalAVD` paste-back deployment stepper in `avd-ops` (`site/deploy/`) on the shared Portal Engine, then fold it into AVD Workbench (`deploy-blueprint/v1`) in Phase 3.

## Context and Problem Statement

Adopting `Azure/FederalAVD` leaves a multi-stage guided-UX gap that browser-credentialed SaaS portals cannot safely fill.

Under [Decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) (building on [Decision 0051](0051-federalavd-alignment-chaining-and-universal-documentation.md)), `Azure/FederalAVD` is the default reference Azure AVD deployer, `avd-landing-zone` core Bicep is in maintenance mode, and `avd-hcl` is retired read-only. `Azure/FederalAVD` already ships per-module Azure Portal Template Spec forms (`uiFormDefinition.json`), but nothing stitches multi-stage deployments (`networking` → `sharedServices` → host pool), PowerShell preflight and identity steps, standing-meter cost warnings, or post-deploy handoff into `avd-ops` with zero browser credentials. Meanwhile, AVD Workbench's `deploy-blueprint/v1` artifact ([Decision 0055](0055-avd-workbench-single-pane-of-glass.md)) sits behind Workbench Phases 1–2. Where and how should `avd-ops` preserve the zero-credential paste-back deployment stepper for `Azure/FederalAVD` without reviving competing IaC or coupling repositories?

## Considered Options

Three options were weighed.

- **Wait for AVD Workbench Phase 2/3 (`avd-swarm/buddy/`):** Avoids building a standalone page, but leaves `avd-ops.app/deploy/` pointing at the legacy maintenance-mode `avd-landing-zone` portal until Workbench Phase 3 completes.
- **Add a `FederalAVD` mode inside `avd-landing-zone/site/portal/`:** Reuses `portal-core.js` and `report.js` directly, but pushes new active feature work into a repository explicitly placed in maintenance mode ([Decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md)).
- **Ship a standalone `FederalAVD`-first static stepper in `avd-ops` (`site/deploy/`) on the shared Portal Engine, then fold into AVD Workbench (`deploy-blueprint/v1`) in Phase 3:** Delivers guided zero-credential `Azure/FederalAVD` onboarding now with zero runtime repo coupling, reuses `site/assets/engine/` (`pe-v1.2.0`), keeps `avd-landing-zone` strictly in maintenance mode, and shares the inert `.parameters.json` and `federalavd-handoff/v1` contracts with Workbench.

## Decision Outcome

Chosen option: "Ship a standalone `FederalAVD`-first static stepper in `avd-ops` (`site/deploy/`) on the shared Portal Engine, then fold into AVD Workbench (`deploy-blueprint/v1`) in Phase 3".

Why: The paste-back loop ("copy command → run in your own shell → paste structured output back → unlock and parameterize the next step") fits `Azure/FederalAVD`'s regulated audience better than browser-authenticated portals, because it requires **zero browser tokens, zero app registrations, and zero UI write permissions**. Building it as a thin zero-network static app in `avd-ops` keeps `avd-landing-zone` quiet and establishes the exact `federalavd-handoff/v1` contract seam that AVD Workbench, `avd-current-state`, and `avd-benchmark` consume.

1. **Home, routing transition & Workbench fold:** Live in `avd-ops` (`site/deploy/`). In the follow-up implementation PR once `site/deploy/` ships, repoint `https://avd-ops.app/deploy/` (`workers/app-router/src/routes.mjs`) to it while retaining a link to the legacy `avd-landing-zone` portal; `avd-landing-zone` stays strictly in maintenance mode ([Decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md), [Decision 0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md)). Fold the stepper into AVD Workbench (`deploy-blueprint/v1`) at Workbench Phase 3 once parity checks pass.
2. **v1 journey scope (three core paths + post-deploy loop):**
   - **PoC Fast-Path:** `deployments/hostpoolPoc/hostpoolPoc.json` for disposable evaluations.
   - **Standard Host Pool:** `deployments/hostpools/hostpool.json` (Commercial and Azure US Government, new `deployments/networking/networking.json` or existing VNet, optional `deployments/sharedServices/sharedServices.json`, marketplace or existing Compute Gallery image).
   - **Automated Host Pool:** `deployments/automatedHostPools/automatedHostPool.json` (Commercial pooled only).
   - **Deferred to v2:** Image Management, Image Build, Secret/Top Secret air-gapped transfer bundles, and most standalone add-ons.
3. **Inline PowerShell wrapper + sentinel state line + raw fallback:** Preserve zero runtime repository coupling ([Decision 0003](0003-the-family-ends-at-its-contracts.md)) and zero helper-script downloads. Each copied command wraps standard `Azure/FederalAVD` / `Az` calls with a short inline PowerShell footer printing `<<<AVDOPS-STATE {json} AVDOPS-STATE>>>` (parsed by `site/assets/engine/statelines.js`), with raw ARM/PowerShell error text fallback when a command fails before the footer executes. Normalize upstream output key differences (such as `hostpools/hostpool.json`'s `hostResouceGroupId` typo vs. `hostpoolPoc.json`'s `hostResourceGroupId` and `automatedHostPool.json`'s `sessionHostResourceGroupId`).
4. **Curated UI + inert ARM `.parameters.json` + pinned schema snapshot:** Emit inert ARM JSON `.parameters.json` files validated against a strict per-contract schema (rejecting leading `[` ARM expressions, `$schema` overrides, `reference.keyVault`, and never `.bicepparam`, matching [Decision 0055](0055-avd-workbench-single-pane-of-glass.md)). Never collect or emit `secureString` secrets—such as `hostpoolPoc.json`'s required `virtualMachineAdminUserName` and `virtualMachineAdminPassword`—in browser UI or parameter files; generated commands prompt interactively (`Read-Host -AsSecureString`) or reference Key Vault in the operator's own shell. Maintain a build-time `federalavd-schema-snapshot.json` extracted from a pinned `Azure/FederalAVD` release/commit and verified offline by a drift-check script.
5. **Zero-network privacy (`connect-src 'none'`) + downloadable offline bundle:** Reuse `site/assets/engine/` (`core.js`, `blocks.js`, `runin.js`, `statelines.js`, `redact.js`) **without `probe.js`**, deferring latency and reachability probes to `/linecheck/`. Enforce CSP Level 3 `connect-src 'none'`, paste-time `maskSecrets`, and `redact.js` issue reports. Display a clear warning banner on `avd-ops.app/deploy/` advising operators not to paste production IDs on a public host, and ship a downloadable offline single-folder/HTML bundle for `file://` or `127.0.0.1` real runs.
6. **Local `pwsh 7` (`Az` module) default + Cloud Shell toggle + safety guardrails:** Default to local PowerShell 7 (`Az` module, aligning with [Decision 0044](0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md) and `Azure/FederalAVD`'s helper scripts) with a Cloud Shell toggle carrying an explicit 20-minute timeout warning on full deploys. Include a pre-deploy standing-meter cost estimate (NAT Gateway, `100 GiB` Premium Files minimum, Private Endpoints, Azure NetApp Files, CMK-HSM from pinned retail snapshots) and always emit a matching lab teardown command block.
7. **Closed-loop `avd-ops` contract seams:** Usable standalone from scratch with zero prior files, while supporting optional Step 1 JSON import (`avd-assess` [Decision 0062](0062-deterministic-design-interrogation-engine.md) interrogation bundle / `C19` intake or `C11` brownfield facts) and terminal export of `federalavd-handoff/v1` JSON plus tailored next-step blocks for optional `avd-landing-zone/planes/` overlays, `avd-current-state` baseline documentation, and `avd-benchmark` `ExternalAttach`.

### Consequences

- Good, because `Azure/FederalAVD` adopters gain a guided multi-stage workflow with zero browser credentials, zero app registrations, and zero network egress from pasted output.
- Good, because building `site/deploy/` in `avd-ops` keeps `avd-landing-zone` strictly in maintenance mode and preserves zero external-repo runtime coupling ([Decision 0003](0003-the-family-ends-at-its-contracts.md)).
- Good, because inert `.parameters.json`, secret exclusion, pinned schema snapshots, and `federalavd-handoff/v1` carry forward cleanly into AVD Workbench `deploy-blueprint/v1` ([Decision 0055](0055-avd-workbench-single-pane-of-glass.md)).
- Bad, because upstream `Azure/FederalAVD` parameter changes require periodic snapshot refreshes and drift-check review until AVD Accelerator v2 stabilizes.
- Bad, because inline PowerShell wrapper footers make copied command blocks slightly longer than bare `New-AzResourceGroupDeployment` calls (mitigated by clean formatting and raw-error fallback).

## More Information

Companion technical specification, shared engine reference, and related decisions.

- Companion specification: [docs/federalavd-deploy-stepper-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/federalavd-deploy-stepper-spec.md).
- Shared Portal Engine specification: [docs/portal-engine-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/portal-engine-spec.md).
- Related decisions: [0003](0003-the-family-ends-at-its-contracts.md), [0013](0013-azure-us-government-and-gcc-high-support.md), [0018](0018-split-project-site-and-public-demo-domains.md), [0044](0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md), [0051](0051-federalavd-alignment-chaining-and-universal-documentation.md), [0052](0052-prioritize-avd-benchmark-and-align-with-federalavd.md), [0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md), [0055](0055-avd-workbench-single-pane-of-glass.md), [0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md), and [0062](0062-deterministic-design-interrogation-engine.md).
- Upstream reference deployer: [Azure/FederalAVD](https://github.com/Azure/FederalAVD).
- Status: `proposed` (`2026-12-23`). Review or red-team before implementing `site/deploy/`.
