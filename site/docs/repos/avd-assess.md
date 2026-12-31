---
title: "avd-assess"
summary: "Archived read-only stub: AVD standards, citation graph, and shared contracts moved to avd-toolkit (standards/, ADR 0084)"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/avd-assess.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/avd-assess.md
---

# avd-assess

Archived read-only stub ([ADR 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)): the standards library, citation graph, and shared contracts now live in [avd-toolkit](avd-toolkit.md) (`standards/`).

The historical [avd-ops/avd-assess](https://github.com/avd-ops/avd-assess) repository stays archived read-only to preserve historical pins and attestations. Active standards, methods, `C25`/`C26` contracts, and `C38` threat register updates ship in [avd-ops/avd-toolkit](https://github.com/avd-ops/avd-toolkit) under `standards/` (`standards/v*` tags).

## What it did

Historically, it maintained zero-Azure assessment methods, pinned source citations, and contract schemas.

- Core and control-plane methods across Azure, Entra ID, Intune, Microsoft 365, and Power Platform, citing pinned published sources (`ref:`), observations (`obs:`), or documented gaps (`gap:`).
- Hosted the `C25` (`avd-benchmark-result/v1`) corpus, `C26` 3-state cloud capability bindings, `routing.yaml` public organizational second brain ([concept](../concepts/organizational-second-brain.md)), and the `avd-ops` security review map rendered on [avd-ops.dev/standards/](https://avd-ops.dev/standards/) and [avd-ops.dev/security.html](https://avd-ops.dev/security.html).

## How it maps to avd-toolkit

All standards, schemas, citation tools, and contracts now live in `avd-toolkit/standards/`, released independently via `standards/v*` tags.

- [avd-inspect](avd-inspect.md) vendors or digest-pins the minimal `standards/` schema subset with zero runtime coupling.
- `avd-toolkit` (`deploy/`, `benchmark/`, and `workbench/`) consumes `standards/` internally without cross-repo pin ceremony.
- `avd-ops` renders the Reference Atlas on [avd-ops.dev/standards/](https://avd-ops.dev/standards/) and security map on [avd-ops.dev/security.html](https://avd-ops.dev/security.html) from the pinned `avd-toolkit` commit.

## Read more in the repo

Active standards files live in `avd-toolkit/standards/`; the archived stub preserves historical pins.

- [Active repo: avd-ops/avd-toolkit (`standards/`)](avd-toolkit.md)
- [Archived stub README](https://github.com/avd-ops/avd-assess/blob/main/README.md)
- [SOT verification specification](https://github.com/avd-ops/avd-ops/blob/main/docs/sot-claim-verification-spec.md)
- [Proposed validation math standard: Decision 0059](../decisions/0059-formal-validation-mathematics-and-reproducibility.md)
