---
title: "avd-hcl"
summary: "Retired read-only HCL IaC reference (archived in avd-archive; adopt Azure/FederalAVD or upstream Azure Verified Modules)"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/avd-hcl.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/avd-hcl.md
---

# avd-hcl

Retired read-only HCL IaC reference with no OpenTofu port planned ([decision 0053](../decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md), [decision 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)); adopt `Azure/FederalAVD` or upstream AVM.

Historically, Terraform offered enterprise platform teams multi-provider dependency graphs, explicit state diffs, and HCL policy-as-code tooling (former decision 0016, superseded by [decision 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)). That work is archived read-only under `avd-hcl/` in `avd-archive`.

## What it does

It preserves historical Terraform and Packer reference modules for the platform, FSLogix storage, Key Vault, monitoring, AVD control plane, session hosts, and Compute Gallery.

- Used Packer with Windows Desktop Optimization Tool (WDOT) and optional EUCPilots `Evergreen` and `VcRedist` steps for golden image builds.
- Kept secrets out of Terraform state using ephemeral reads and write-only attributes.
- Supported pooled or personal Entra-joined host pools, autoscale, Start VM on Connect, and blue/green host rotation.

## How it fits

It preserves the historical Terraform and Packer counterpart to `avd-toolkit/deploy/`.

- Under [decision 0053](../decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) (amending [decision 0042](../decisions/0042-native-first-iac-park-avd-hcl-opentofu-port.md)) and [decision 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md), `avd-hcl` is retired read-only with no OpenTofu port planned and consolidated into `avd-archive`.
- For new greenfield Azure deployments, adopt [Azure/FederalAVD](https://github.com/Azure/FederalAVD); for enterprise HCL estates, use upstream Azure Verified Modules (AVM).
- Any deployed AVD estate can still be checked by [avd-inspect](avd-inspect.md) and aligned with `avd-toolkit/standards/`.

## Read more in the repo

Historical modules and git history are preserved in the archive vault.

- [Archive vault: avd-ops/avd-archive](https://github.com/avd-ops/avd-archive)
- [Active repo: avd-ops/avd-toolkit (`deploy/`)](avd-toolkit.md)
