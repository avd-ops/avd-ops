---
title: "avd-second-brain"
summary: "On top, Desktop DevOps intelligence: the knowledge base, contract registry and fact register across AVD, Windows 365 and Intune"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/avd-second-brain.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/avd-second-brain.md
---

# avd-second-brain

Unparked under [decision 0053](../decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) and being folded into `avd-ops` under [decision 0056](../decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.md): Desktop DevOps intelligence, contracts, and estate memory across AVD, Windows 365, and Intune.

One memory across the cloud desktop lifecycle: what each estate looked like across Azure Virtual Desktop, Windows 365 Cloud PCs and Microsoft Intune, what broke, what was learned, and why each rule and policy is what it is ([decision 0012](../decisions/0012-desktop-devops-for-avd-win365-and-intune.md)).

Under **Decision 0056 (Fold 2 Step 2C-1)**, `avd-second-brain`'s operational KB topic pages (`landing-zone`, `identity`, `fslogix`, `images`, `assessment`, `operations`, `agents`, `cost`, `microsoft`) and merged `troubleshooting/known-errors.yaml` catalog now live directly in `avd-ops/docs/knowledge/`. The `brain/` runtime engine (`knowledge/`, `vault/`, `estate_rag/`, `scripts/`) remains in [avd-ops/avd-second-brain](https://github.com/avd-ops/avd-second-brain) pending Step 2C-2.

## What it does

A Desktop DevOps knowledge base, private vaults for each estate, and the contracts every repo uses.

- A knowledge base of generalized Desktop DevOps facts: workload placement rules (pooled AVD vs. personal AVD vs. Windows 365 Enterprise vs. Frontline), Intune policy-as-code and assignment filter rules, app catalog, sizing calibration and shared runbooks.
- Estate vaults keep one adopter's estate in that adopter's own private repo. Tenant data never comes back here.
- The contract registry and fact register (`C9`, `C10`, `C11`, `C14`, `C15`, `C18`, `C19`, `C35` `avd-fitness-outcome/v1`) that every repo boundary uses across AVD, Windows 365 and Intune.
- `contracts/FOUNDATION-PINS.json` pins `avd-assess v4.7.0` (`avd-second-brain#236`), aligning `C20` (`clouds` subset rule, `anchor`, rolling `pin-status.json`), `C26` (3-state capabilities + `c26-bindings.json`), `C9` (fail-closed `plan.cloud` and 3-state `C26` write-gates), and the `C7`/`C8` closed public export contract for SOT drift/gap signals.
- Operational runbooks and known-error records, including cross-tenant MCA subscription creation and billing transfer guidance (`avd-second-brain` KB).
- Per [decision 0053](../decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) (amending [decision 0034](../decisions/0034-consolidate-control-planes-and-park-layers.md)), `avd-second-brain` is unparked to reconcile the organizational second brain ([decision 0049](../decisions/0049-organizational-second-brain-architecture.md)) into one canonical layout across `avd-second-brain`, `avd-ops`, and `avd-assess`.
- A docs consistency check every repo calls. Each repo's page lives here on avd-ops; the brain's old generated handbook is retired.

## How it fits

It thinks for avd-swarm and reads from the foundation repos across all five control planes.

- Thinks for [avd-swarm](avd-swarm.md), which acts; the brain never holds a write credential ([decision 0012](../decisions/0012-desktop-devops-for-avd-win365-and-intune.md)).
- Reads facts from [avd-current-state](avd-current-state.md) and lessons from [avd-landing-zone](avd-landing-zone.md) and [avd-intune](avd-landing-zone.md).

## Read more in the repo

The repo has the full detail. Start here:

- [README](https://github.com/avd-ops/avd-second-brain/blob/main/README.md)
- [Architecture](https://github.com/avd-ops/avd-second-brain/blob/main/docs/architecture.md)
- [Contracts](https://github.com/avd-ops/avd-second-brain/blob/main/docs/contracts.md)
- [Knowledge base](https://github.com/avd-ops/avd-second-brain/blob/main/docs/knowledge/README.md)
