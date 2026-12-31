---
title: "avd-second-brain"
summary: "Archived read-only: Desktop DevOps intelligence and runtime engine folded into avd-ops/brain/ and docs/knowledge/ (ADR 0056, ADR 0084)"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/avd-second-brain.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/avd-second-brain.md
---

# avd-second-brain

Archived read-only ([ADR 0056](../decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.md), [ADR 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)): Desktop DevOps intelligence and estate memory now live in `avd-ops` (`brain/` and `docs/knowledge/`).

One memory across the cloud desktop lifecycle: what each estate looked like across Azure Virtual Desktop, Windows 365 Cloud PCs, and Microsoft Intune, what broke, what was learned, and why each rule and policy is what it is ([decision 0012](../decisions/0012-desktop-devops-for-avd-win365-and-intune.md)).

Under **Decision 0056 (Fold 2)** and **Decision 0084**:

- Operational KB topic pages and `troubleshooting/known-errors.yaml` live directly in `avd-ops/docs/knowledge/`.
- The runtime engine (`knowledge/`, `sources/`, `vault/`, `estate_rag/`, `concierge/`, `contracts/`, `build/`, `scripts/`, `docs/`, and `tests/`) lives under `avd-ops/brain/`, validated by `.github/workflows/brain-validate.yml`.
- Sibling `.claude/kb-capture.toml` configs and `reusable-docs-check.yml` target `avd-ops/avd-ops`, and the standalone repository is archived in `avd-archive`.

## What it does

A Desktop DevOps knowledge base, private vaults for each estate, and the contracts every repo uses.

- Generalized Desktop DevOps facts: workload placement rules, Intune policy-as-code and assignment filter rules, app catalog, sizing calibration, and shared runbooks (`avd-ops/brain/knowledge/runbooks/`).
- Private estate vaults keep one adopter's estate in that adopter's own private repo; tenant data never enters public repos.
- The contract registry (`C9`, `C10`, `C11`, `C14`, `C15`, `C18`, `C19`, `C35`) and `FOUNDATION-PINS.json` validate boundaries across AVD, Windows 365, and Intune.

## How it fits

It supplies cited estate memory for `avd-toolkit/workbench/` and reads redacted facts from `avd-inspect`.

- Supplies cited `C11` and `C12` evidence to [avd-toolkit](avd-toolkit.md) (`workbench/`), while never holding a write credential ([decision 0012](../decisions/0012-desktop-devops-for-avd-win365-and-intune.md)).
- Reads redacted facts from [avd-inspect](avd-inspect.md) and standards from `avd-toolkit/standards/`.

## Read more in the repo

Active runtime code and KB files live in `avd-ops/brain/` and `avd-ops/docs/knowledge/`.

- [avd-ops Brain runtime](https://github.com/avd-ops/avd-ops/tree/main/brain)
- [Knowledge base index](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/README.md)
- [Archive snapshot in avd-archive](https://github.com/avd-ops/avd-archive)
