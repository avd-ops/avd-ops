---
status: proposed
date: 2026-12-17
decision-makers: [owner]
---

# 0042. Native-first IaC before OpenTofu HCL release ports; park avd-hcl

Build and prove each cloud estate in cloud-native IaC first, park `avd-hcl` until core Bicep proofs pass, and target OpenTofu-compatible HCL (`>= 1.11`) when porting for enterprise or multicloud release.

## Context and Problem Statement

Maintaining live dual-engine parity between Bicep and HashiCorp Terraform slows core Azure delivery and adds licensing, state, and two-pass spend friction across single-cloud and hybrid estates.

<!-- more -->

[Decision 0016](0016-terraform-as-enterprise-iac-option.md) and [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) kept `avd-hcl` (Terraform + Packer) active alongside `avd-landing-zone` (Bicep + PowerShell), while [Decision 0015](0015-add-avd-gcp-hybrid-control-plane.md) and `avd-aws` introduced multicloud AVD Hybrid session-host lanes. In practice, `avd-landing-zone` holds the proven live estate, portal, and 55+ real-run lessons, whereas `avd-hcl` remains `pre-beta` with mocked offline tests only. At the provider layer (shared by Terraform and OpenTofu), `azurerm` (`< 5.0` for AVM vs. `5.10`) and `azapi` `sensitive_body` workarounds add complexity for secrets-out-of-state and run commands; at the engine layer, HashiCorp Terraform and Packer carry BSL 1.1 terms rather than an OSI-approved open-source license ([build-or-adopt](../../build-or-adopt.md)). Meanwhile, [Decision 0040](0040-serverless-avd-alz-alert-paging.md) placed the canonical Python alert-paging bundle inside `avd-hcl`, coupling active `avd-landing-zone/planes/platform/` releases to a second IaC repository. How should `avd-ops` sequence native vs. HCL IaC across Azure, AWS, and GCP, and which open HCL engine should release ports target?

## Considered Options

Three options were weighed.

- **Keep `avd-hcl` active with continuous dual-engine Terraform parity:** Preserves Terraform alignment immediately, but doubles implementation and review churn on unproven designs and keeps BSL 1.1 Terraform as the default HCL engine.
- **Retire HCL permanently across all clouds:** Eliminates two-engine maintenance altogether, but closes the door on enterprise multicloud platform teams standardized on HCL pipelines.
- **Native-first execution, park `avd-hcl` until core Azure proofs pass, and port to OpenTofu-compatible HCL (`>= 1.11`) for release (`0042`):** Prove every cloud lane in its native IaC and CLI first (Bicep in `avd-landing-zone` for Azure; cloud-native declarative tooling first for AWS and GCP when unparked), park `avd-hcl` now until core Azure proofs clear, relocate the canonical Decision 0040 Python paging bundle into `avd-landing-zone/planes/platform/`, and standardize release HCL ports on OpenTofu (`>= 1.11`, MPL-2.0) while isolating OpenTofu-only syntax to optional root wrappers.

## Decision Outcome

Chosen option: **"Native-first execution, park `avd-hcl` until core Bicep/native proofs pass, and port to OpenTofu-compatible HCL (`>= 1.11`) for release (`0042`)"**.

<!-- more -->

Why: Proving an architecture once against real cloud runs before translating it to HCL eliminates double-fixing Day-0 ARM, RBAC, and timing bugs across two languages, while targeting OpenTofu (`>= 1.11`, MPL-2.0) keeps the eventual enterprise and multicloud HCL release path open-source and directly usable by Terraform shops.

### 1. Native-first, port-to-HCL-for-release rule (`Azure`, `AWS`, `GCP`)

- **Azure:** `avd-landing-zone` (Bicep + PowerShell) is the sole active Azure/AVD IaC engine during validation. New Azure capabilities are built, tested, and proven in live lab runs there first.
- **AWS and GCP hybrid lanes:** `avd-aws` and `avd-gcp` remain `parked` under [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) and unlisted in `repos.json`. When either multicloud lane unparks, it prototypes and proves in **stateful cloud-native tooling** first (CloudFormation/SAM on AWS—avoiding `CDKToolkit` persistent bootstrap S3/KMS/ECR meters unless explicitly reaped on teardown—and Cloud Infrastructure Manager or stack-scoped `gcloud` teardown scripts on GCP), preserving [Decision 0015](0015-add-avd-gcp-hybrid-control-plane.md)'s no-idle-burn defaults (`enable_fslogix_netapp = false`, instance schedules, and cleanup of Cloud Router, Cloud NAT, and golden images) against the shared `C32` (`avd-gcp-outputs/v1`) and future AWS hybrid output contracts before porting to OpenTofu HCL for release.
- **Two-pass spend gate (`AGENTS.md`):** Both the native-first live validation pass and any subsequent OpenTofu-port live validation pass require separate written cost estimates, cloud-side budget alerts, and explicit owner `go batch <id> $<total>` approval.

### 2. Park `avd-hcl`, break Half A circularity, and set a falsifiable unpark gate (amends 0016, 0034, 0036)

- **`avd-hcl` parked:** `avd-hcl` moves to `parked` in `repos.json` (scheduled workflows paused; PR checks, Phases 1–3 modules, `schema/parameters.json`, and offline tests preserved without deletion). Optional [Decision 0024](0024-nested-azure-local-lab.md) (`labs/azure-local-nested/`) stays an isolated lab prerequisite outside `avd-landing-zone`.
- **Rescope Half A to `A0`–`A1`:** Amends [Decision 0036](0036-relax-vendor-and-greenfield-stance-for-research.md) §2 (and `thesis.md` `H1.1` upon acceptance) so Decision 0034 Half A completes at `A0` (standalone control planes) + `A1` (`avd-landing-zone` folded `planes/` + `avd-current-state` + `T1` greenfield proof), moving `A2` (`avd-hcl`) to a **post-unpark gate**.
- **Falsifiable unpark & parity gate:** `avd-hcl` unparks only after: (1) **2 consecutive end-to-end `avd-landing-zone` deploy → `avd-current-state` `C11` drift-check → ordered teardown runs** pass with zero unrecovered meter leaks and archived run-store evidence, and (2) explicit maintainer approval to start the port. Upon unparking, `avd-hcl` must achieve `C11` structural parity with `avd-landing-zone` on a live lab run; if `azurerm`/`azapi` friction stalls Bicep velocity or fails two live validation attempts, `avd-hcl` re-parks.

### 3. OpenTofu `>= 1.11` as the release HCL toolchain (with clean compatibility and teardown rules)

- **Engine & module boundary:** Release HCL ports target **OpenTofu (`>= 1.11`, MPL-2.0)**, which supports `ephemeral` resources, write-only attributes (`sensitive_body`), `mock_provider` tests (`tofu test`), and native client-side state encryption. Reusable modules under `modules/*` forbid OpenTofu-only syntax and validate under both `tofu validate` and `terraform validate` (`>= 1.11`) in CI when `avd-hcl` unparks; OpenTofu-only blocks (such as `encryption {}`) live strictly in **optional root/backend wrapper templates**.
- **State-backend meters & key-loss teardown fallback:** Any OpenTofu root enabling client-side state encryption must configure a `fallback` key block, Key Vault soft-delete/purge protection rules, standing backend/KMS fee tracking under [Never leave the meter running](../../never-leave-the-meter-running.md), and an out-of-band resource-group/tag-based teardown fallback independent of state decryption.
- **Browser-first execution ([Guardrail 6](../../guardrails.md#6-works-from-a-browser)):** Because `tofu` is not preinstalled in Azure Cloud Shell, `avd-hcl` runs OpenTofu primarily via CI OIDC workflows within [Decision 0026](0026-github-free-limits-and-near-zero-azure-hosting.md) free limits; any optional Cloud Shell wrapper must install a pinned, SHA-256-verified binary ([Decision 0008](0008-code-signing.md)) ephemerally per session in `/tmp` (no persistent 5 GB Azure Files share) with PowerShell/Bash parity ([Decision 0006](0006-run-anywhere.md)) under a documented Guardrail 6 exception.
- **Image builds (Packer vs. Azure Image Builder):** Because HashiCorp Packer remains BSL 1.1 with no OpenTofu equivalent, image pipelines prefer cloud-native builders (Azure Image Builder in `avd-landing-zone`) unless an adopter opts into Packer. Switching `avd-hcl` off Packer requires verified parity for WDOT, `Evergreen`, `VcRedist`, and post-Sysprep checks, plus AIB teardown guarantees (`Microsoft.VirtualMachineImages/imageTemplates` deletion, `IT_*` staging RG cleanup verification, Compute Gallery version pruning under `-KeepRunning`, and concurrent build-VM vCPU headroom in preflight).

### 4. Relocate canonical Decision 0040 Python paging bundle (amends 0040)

- **Single source of truth in `avd-landing-zone`:** Move ownership of the canonical Python Flex Consumption alert-paging bundle out of `avd-hcl` (`modules/alert-paging/python`) into `avd-landing-zone/planes/platform/` (under a scoped toolchain-lane exception in [First principles](../concepts/README.md#toolchain-lanes)), retiring or self-pinning `paging-python-pin.json` and removing `avd-hcl`'s duplicate copy so active releases never depend on a parked repository.
- **Cost & teardown carryover:** `avd-landing-zone/planes/platform/` retains all [Decision 0040](0040-serverless-avd-alz-alert-paging.md) guardrails (`$0–$2/mo` LRS idle envelope, `$10/mo` staging Log Analytics budget cap, `-KeepRunning <until>`, and Step 1–6 ordered teardown including `diagnosticSettings` removal, staging LA `--force` purge, and `az keyvault purge`). Unparking `avd-hcl` validates Terraform/OpenTofu parity against Proving Checks without repeating paid staging soak spend unless `paging_core` changes.

### Consequences

- Good, because active engineering focuses on one proven native engine per cloud before paying any HCL porting cost or two-pass spend.
- Good, because the release HCL path adopts an OSI-approved MPL-2.0 engine (`OpenTofu >= 1.11`) while isolating optional `encryption {}` blocks outside shared modules.
- Good, because existing `avd-hcl` modules, tests, and schema remain preserved in git, and `avd-landing-zone/planes/platform/` loses its dependency on a parked repo.
- Bad, because enterprise HCL adopters wait for `avd-hcl` to unpark after `A0`–`A1` live Bicep proofs clear, and AIB/state-backend teardown requires explicit staging-RG and out-of-band cleanup guards.

### Acceptance sync checklist (follow-up PRs once accepted)

- Update `repos.json` (`avd-hcl` `"maturity": "parked"`), `platform-release.json`, `roadmap.json`, and [Roadmap](../roadmap/README.md).
- Update [Decision 0036](0036-relax-vendor-and-greenfield-stance-for-research.md) §2, `docs/thesis/thesis.md` (`H1.1`), [First principles](../concepts/README.md#toolchain-lanes), [avd-landing-zone](../repos/avd-landing-zone.md), and [serverless-alert-paging-spec.md](../concepts/serverless-alert-paging-spec.md).
- Relocate `modules/alert-paging/python/` to `avd-landing-zone/planes/platform/`, update `paging-python-pin.json`, and add the parked notice / pause scheduled CI in `avd-hcl`.

## More Information

Amends and links across the decision log:

<!-- more -->

- Amends [Decision 0016](0016-terraform-as-enterprise-iac-option.md) (parks the HCL lane behind live Bicep proofs and shifts the HCL release target to OpenTofu `>= 1.11`).
- Amends [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) (moves `avd-hcl` into the `parked` set until Half A `A0`–`A1` proofs clear).
- Amends [Decision 0036](0036-relax-vendor-and-greenfield-stance-for-research.md) §2 (scopes Half A to `A0`–`A1`, moving `A2` `avd-hcl` post-unpark).
- Amends [Decision 0040](0040-serverless-avd-alz-alert-paging.md) (relocates canonical Python alert-paging bundle ownership to `avd-landing-zone/planes/platform/`).
- Applies native-first-then-OpenTofu-port sequencing to [Decision 0015](0015-add-avd-gcp-hybrid-control-plane.md) (`avd-gcp`) and `avd-aws` when multicloud lanes unpark.
- Open-source adoption criteria: [Build or adopt](../../build-or-adopt.md).
