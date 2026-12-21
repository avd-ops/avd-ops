---
status: accepted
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
- **Native-first execution, park `avd-hcl` until core Azure proofs pass, and port to OpenTofu-compatible HCL (`>= 1.11`) for release (`0042`):** Prove every cloud lane in its native non-HCL tooling first (Bicep in `avd-landing-zone` for Azure; stateful cloud-native tooling first for AWS and GCP when unparked), park `avd-hcl` now until core Azure proofs clear, relocate the canonical Decision 0040 Python paging bundle into `avd-landing-zone/planes/platform/`, and standardize release HCL ports on OpenTofu (`>= 1.11`, MPL-2.0) behind red-teamed unpark specs.

## Decision Outcome

Chosen option: **"Native-first execution, park `avd-hcl` until core Bicep/native proofs pass, and port to OpenTofu-compatible HCL (`>= 1.11`) for release (`0042`)"**.

<!-- more -->

Why: Proving an architecture once against real cloud runs before translating it to HCL eliminates double-fixing Day-0 ARM, RBAC, and timing bugs across two languages, while targeting OpenTofu (`>= 1.11`, MPL-2.0) resolves the BSL 1.1 engine license conflict and adds native client-side state encryption without rewriting existing HCL modules.

### 1. Native-first, port-to-HCL-for-release rule (`Azure`, `AWS`, `GCP`)

- **Azure:** `avd-landing-zone` (Bicep + PowerShell) is the sole active Azure/AVD IaC engine during validation. New Azure capabilities are built, tested, and proven in live lab runs there first.
- **AWS and GCP hybrid lanes:** `avd-aws` and `avd-gcp` remain `parked` under [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) and unlisted in `repos.json`. Because GCP Cloud Infrastructure Manager executes Terraform/HCL under the hood, non-HCL native prototyping uses CloudFormation/SAM on AWS and run-ID-tagged `gcloud`/REST deployment scripts backed by pre-create write-ahead manifests in the external run store on GCP. Both lanes require a red-teamed unpark spec before live runs covering: automated TTL/compute-stop and `T+3d` billing audits, cleanup of AWS SAM S3/ECR/Log Groups and NAT/EIP/EBS/AMI/FSx or GCP Cloud NAT static IPs/images/NetApp, Policy-pushed Azure Arc (`CloudDeviceExtension`) meter exclusions/budgets, paired Entra/Arc teardown, [Decision 0015](0015-add-avd-gcp-hybrid-control-plane.md) no-idle-burn defaults (`enable_fslogix_netapp = false`, instance schedules), a numbered `C<N>` contract slot for `avd-aws` alongside `C32` (`avd-gcp-outputs/v1`), and the same 3-clean-run (bounded by max attempts and budget cap) gate before porting to OpenTofu HCL for release.
- **Two-pass spend gate (`AGENTS.md`):** Both the native-first validation pass and any subsequent OpenTofu-port validation pass require separate written cost estimates, automated budget/TTL caps, and explicit owner `go batch <id> $<total>` approval.

### 2. Park `avd-hcl`, break Half A circularity, and set falsifiable gates (amends 0016, 0034, 0036)

- **`avd-hcl` parked:** `avd-hcl` moves to `parked` in `repos.json` (scheduled workflows paused; PR checks, Phases 1–3 modules, `schema/parameters.json`, and offline tests preserved without deletion). [Decision 0024](0024-nested-azure-local-lab.md) (`labs/azure-local-nested/`) stays separate from `avd-landing-zone`, requires a PAYG subscription with `>= 32` Edsv5-family vCPUs in `centralus` for `Standard_E32ds_v5` (or explicit `Standard_E16ds_v5` override) and `~$0.27/hr` residual disk/NAT/IP meter accounting in `go batch`, and either gates `hostPlacement = "azure-local"` live proofs behind `avd-hcl` unpark or moves to encrypted remote state + deadline teardown on OpenTofu first.
- **Rescope Half A to `A0`–`A1`:** Amends [Decision 0036](0036-relax-vendor-and-greenfield-stance-for-research.md) §2 (and `docs/thesis/thesis.md` `H1.1`/`H1.6`/`T1` plus `docs/thesis/research-design.md` §1–§2 `H1.3`/`H1.4` upon acceptance) so Decision 0034 Half A completes at `A0` (standalone control planes) + `A1` (`avd-landing-zone` folded `planes/` + `avd-current-state` + `T1` greenfield proof), moving `A2` (`avd-hcl`) and `avd-hcl` `H1.3`/`H1.4` parity behind the post-unpark gate.
- **Falsifiable unpark & re-park gate:** `avd-hcl` unparks only after: (1) `A0` standalone plane proofs pass, (2) **3 consecutive clean `avd-landing-zone` deploy → `avd-current-state` `C11` drift-check → ordered teardown runs plus `N >= 3` timed `H1.6` recovery drills** pass (bounded by an explicit `go batch` max-attempt and dollar cap) with archived run-store evidence and zero meter leaks, (3) an `avd-hcl` unpark implementation spec clears 3-lens red-team review, and (4) explicit maintainer approval. Upon unparking, `avd-hcl` must prove `H1.2` (55-parameter capture), `C21` score equality (`H1.3`) plus a pre-registered `C11` ephemeral-field allowlist, and `H1.5` (5 planted out-of-band faults). If `>= 2` failed validation runs occur within one fixed-size `go batch` unpark window—with mandatory verified teardown/state cleanup between runs—`avd-hcl` re-parks.

### 3. OpenTofu `>= 1.11` as the release HCL toolchain (gated by pre-unpark spec)

- **Engine, provider reality, & module boundary:** Release HCL ports target **OpenTofu (`>= 1.11`, MPL-2.0)**, which supports `ephemeral` resources, write-only attributes (`sensitive_body`), `mock_provider` tests (`tofu test`), and native client-side state encryption (while sharing `azurerm`/`azapi` provider semantics with Terraform). Reusable `modules/*` forbid OpenTofu-only syntax so enterprise Terraform (`>= 1.11`) consumers can reuse them, verified automatically in `avd-hcl` CI by a non-BSL static HCL-subset lint check alongside `tofu validate`, `tofu test`, and `tflint` (dropping any mandatory BSL 1.1 `terraform validate` CI dependency per [build-or-adopt](../../build-or-adopt.md)).
- **State `encryption {}` & multi-scope teardown contract:** All non-ephemeral/remote-state root entrypoints mandate `encryption {}` with Standard Key Vault software recovery keys in `fallback` (excluding paid HSM keys unless separately approved, and forbidding static/committed passphrases), Storage Lifecycle Management rules expiring noncurrent blob versions, standing backend/vault budget ledgers under [Never leave the meter running](../../never-leave-the-meter-running.md), and preflight checks for Azure Policy Purge Protection plus state-before-key deletion order (exempting disposable lab backends from Purge Protection or using run-store-tracked run-ID suffixes so `az keyvault purge` succeeds). When state decryption fails or `apply` times out, teardown runs an `avd-hcl`-specific ordered multi-scope cleanup driven by an unencrypted pre-apply resource ledger in the external run store (with safe state-lease unlock checks and deadline teardown): exporting `-TeardownLogs Keep` artifacts first, isolating state storage from RG teardown, canceling active AIB builds, deleting VMs/Private Endpoints/Firewall/Bastion/NAT/Public IPs/VNets/Azure Files and recorded AIB staging RGs before RG deletion, and removing `diagnosticSettings`/MG/Policy/Entra objects before Budgets/alert groups.
- **Browser-first & OIDC execution ([Decision 0032](0032-decouple-adopter-operations-from-github-actions.md), [Guardrail 6](../../guardrails.md#6-works-from-a-browser)):** Interactive ephemeral Cloud Shell (`No storage account required`) or local `pwsh`/`bash` remains the required default execution path; any Cloud Shell helper is governed as an explicit Guardrail 6 exception with PowerShell/Bash parity ([Decision 0006](0006-run-anywhere.md)), per-session temp-directory staging verified against an in-repo pinned OpenTofu release tag + SHA-256 digest (and pinned Cosign `--certificate-identity`/`--certificate-oidc-issuer` if Cosign is used, distinct from [Decision 0008](0008-code-signing.md) `avd-ops` artifact attestation), and remote state binding before `apply`. Optional CI OIDC workflows require public repos or GitHub Pro+/Enterprise `environment:` required reviewers ([Decision 0026](0026-github-free-limits-and-near-zero-azure-hosting.md)), deployment-branch/PR `sub` restrictions, and separate read-only `plan`, routine `apply`, and isolated high-privilege MG/Policy/Entra/purge cleanup identities.
- **Image builds (Packer vs. Azure Image Builder):** Because HashiCorp Packer remains BSL 1.1 with no OpenTofu equivalent, image pipelines prefer Azure Image Builder in `avd-landing-zone` unless an adopter opts into Packer. Switching `avd-hcl` off Packer requires verified parity for release/commit-and-SHA-256-pinned `WDOT`, `Evergreen`, `VcRedist`, and post-Sysprep checks, plus AIB lifecycle guards: cancel active builds before deleting `Microsoft.VirtualMachineImages/imageTemplates`, enforce an explicit `buildTimeoutInMinutes` ceiling and build-VM vCPU cap in preflight, include staging/Gallery/VNet-injection meters in `go batch` estimates, delete only recorded `stagingResourceGroup` / run-ID-tagged staging RGs (never a global `IT_*` prefix), and classify pinned-script Gallery image versions/replicas as reproducible run resources deleted by default on normal teardown per [Never delete the last copy](../../never-delete-the-last-copy.md) (restricting `-KeepRunning <until>` strictly to capped opt-in retention).

### 4. Relocate canonical Decision 0040 Python paging bundle (amends 0040)

- **Single source of truth in `avd-landing-zone`:** Move ownership of the canonical Python Flex Consumption alert-paging bundle out of `avd-hcl` (`modules/alert-paging/python`) into `avd-landing-zone/planes/platform/` (under a scoped toolchain-lane exception in [First principles](../concepts/README.md#toolchain-lanes)). Retire `paging-python-pin.json` inside `avd-landing-zone`, decouple/update `avd-hcl` offline tests before removing its duplicate `python/` copy, and—when `avd-hcl` unparks—consume `avd-landing-zone`'s released bundle via a reverse SHA-256 release pin (`Contracts, not shared code`).
- **Cost & teardown carryover:** `avd-landing-zone/planes/platform/` retains all [Decision 0040](0040-serverless-avd-alz-alert-paging.md) guardrails (`$0–$2/mo` LRS idle envelope, `$10/mo` staging Log Analytics budget cap, `-KeepRunning <until>`, and Step 1–6 ordered teardown). When `avd-hcl` unparks, `modules/alert-paging` either remains scoped out of the initial AVD core unpark or executes the full `0040` Proving Checks (`1b`–`5`, including Check 4 cost-formula inputs) under its own `go batch` staging budget.

### Consequences

- Good, because active engineering focuses on one proven native engine per cloud before paying any HCL porting cost or two-pass spend.
- Good, because the release HCL path moves to an OSI-approved MPL-2.0 engine (`OpenTofu >= 1.11`) with zero BSL CI dependency and isolated compatibility boundaries.
- Good, because existing `avd-hcl` modules, tests, and schema remain preserved in git, and `avd-landing-zone/planes/platform/` loses its dependency on a parked repo.
- Bad, because enterprise HCL adopters wait for `avd-hcl` to unpark after `A0`–`A1` live Bicep proofs clear, and unparking requires a full red-teamed spec covering AIB, OpenTofu state encryption/teardown, and Cloud Shell staging.

### Acceptance sync checklist (follow-up PRs)

- **Completed in the `avd-ops` acceptance PR:** Updated `repos.json` (`avd-hcl` `"maturity": "parked"`), `platform-release.json`, `roadmap.json`, `site/data/metrics.json`, [Roadmap](../roadmap/README.md), [Decision 0036](0036-relax-vendor-and-greenfield-stance-for-research.md) §2, `docs/thesis/thesis.md` (`H1.1`/`H1.6`/`T1`), `docs/thesis/research-design.md` (§1–§2 `H1.3`/`H1.4`), [First principles](../concepts/README.md#toolchain-lanes), [avd-landing-zone](../repos/avd-landing-zone.md), [avd-hcl](../repos/avd-hcl.md), [serverless-alert-paging-spec.md](../concepts/serverless-alert-paging-spec.md), and regenerated KB/site outputs.
- **Sibling-repo follow-up PRs (`avd-landing-zone` and `avd-hcl`):** Relocate `modules/alert-paging/python/` to `avd-landing-zone/planes/platform/`, retire `paging-python-pin.json`, decouple `avd-hcl` offline tests before removing the duplicate `python/` copy, add the parked notice, and pause scheduled CI in `avd-hcl`.

## More Information

Amends and links across the decision log (for pending `proposed` records `0015`, `0016`, and `0040`, accepting `0042` folds their updated lane, OpenTofu, and bundle-ownership terms into the active baseline):

<!-- more -->

- Amends [Decision 0016](0016-terraform-as-enterprise-iac-option.md) (parks the HCL lane behind live Bicep proofs and shifts the HCL release target to OpenTofu `>= 1.11`).
- Amends [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) (moves `avd-hcl` into the `parked` set until Half A `A0`–`A1` proofs clear).
- Amends [Decision 0036](0036-relax-vendor-and-greenfield-stance-for-research.md) §2 (scopes Half A to `A0`–`A1`, moving `A2` `avd-hcl` and `H1.3`/`H1.4` parity post-unpark).
- Amends [Decision 0040](0040-serverless-avd-alz-alert-paging.md) (relocates canonical Python alert-paging bundle ownership to `avd-landing-zone/planes/platform/`).
- Applies native-first-then-OpenTofu-port sequencing to [Decision 0015](0015-add-avd-gcp-hybrid-control-plane.md) (`avd-gcp`) and `avd-aws` when multicloud lanes unpark.
- Clarifies [Decision 0024](0024-nested-azure-local-lab.md) (`labs/azure-local-nested/`) Edsv5 vCPU quota, residual meter, and OpenTofu transition rules.
- Open-source adoption criteria: [Build or adopt](../../build-or-adopt.md).
- Amended by [Decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md): retires `avd-hcl` read-only with no OpenTofu port planned and adopts `Azure/FederalAVD` as the default reference Azure AVD deployer.
