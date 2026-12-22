---
title: "0036. Relax third-party vendor wording and greenfield-only scope for research"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0036-relax-vendor-and-greenfield-stance-for-research.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md
---

# 0036. Relax third-party vendor wording and greenfield-only scope for research

Allow neutral third-party vendor naming across `avd-ops` and authorize specs to generalize `avd-current-state` and `avd-landing-zone` for any Azure VDI or AVD deployment.

## Context and Problem Statement

Banning vendor names on `site/` and restricting tooling to greenfield Entra-ID-only AVD blocks empirical research across real-world Azure VDI estates.

With `avd-ops` pivoted into a full community research project ([Decision 0035](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md)), restricting `avd-ops.dev` (`tests/site.test.mjs`), `avd-assess` (`tests/wording.json`), `avd-current-state`, and `avd-landing-zone` to greenfield, Entra-ID-only native AVD deployments prevents reading, validating, and coexisting with real-world Azure deployments managed by third-party vendors such as Citrix, Nerdio, Omnissa, Login VSI (Login Enterprise), Parallels, and Liquidware. How should `avd-ops` relax the vendor and architecture boundaries without weakening non-affiliation notices, licensing hygiene, or tenant privacy?

## Considered Options

Two options were weighed.

- **Keep vendor names banned outside `docs/thesis/` and keep core repos greenfield Entra-ID-only:** Preserves the original single-opinion boundary, but leaves `avd-current-state` and `avd-landing-zone` unable to inventory, validate, or coexist with hybrid or vendor-managed Azure VDI estates.
- **Relax vendor wording across `avd-ops` immediately and gate code expansion on red-teamed specs:** Lift the site-wide vendor-name ban under strict neutrality and licensing rules now, and specify the `avd-current-state` and `avd-landing-zone` generalizations for adversarial red-team review before changing sibling repo code.

## Decision Outcome

Chosen option: **"Relax vendor wording across `avd-ops` immediately and gate code expansion on red-teamed specs"**.

Why: Research across heterogeneous Azure virtual desktop estates requires naming third-party control planes, benchmarks, and overlay tools accurately in public docs and telemetry, while brownfield, AD DS / Hybrid Entra ID, and vendor-coexistence changes in `avd-current-state` and `avd-landing-zone` carry real teardown, secret-handling, and classification risks that should be red-teamed in spec before implementation.

### 1. Immediate `avd-ops` governance and wording relaxation

- **Neutral vendor naming allowed everywhere in `avd-ops`:** Amends [Decision 0035](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md) §2 by lifting the `site/` ban on third-party vendor and product names (including Citrix, Nerdio, Omnissa, Login VSI / Login Enterprise, Parallels, Goliath, and released Liquidware tools) across `avd-ops.dev`, `docs/knowledge/`, `docs/research/`, `docs/blog/`, `credits.json`, and `tests/site.test.mjs`. Unpublished vendor roadmap products remain excluded until GA documentation exists.
- **Non-affiliation, neutrality, and licensing rules remain intact:** Every page keeps the community research and non-affiliation notice (`not affiliated with, endorsed by or supported by my employer, Liquidware, ServiceNow or Microsoft`) plus a general third-party trademark disclaimer (`Third-party product names and trademarks belong to their respective owners and appear for neutral technical identification only`), names no endorsement or SLA for any vendor (`tests/site.test.mjs`), bundles no proprietary binaries or license keys, and respects [Guardrail 4](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md#4-respect-licenses-unlicensed-code-is-reference-only) (unlicensed code stays reference-only).
- **Private repo exclusions and `docs/thesis/` boundary stay unchanged:** Private repository names listed in [repos.json](https://github.com/avd-ops/avd-ops/blob/main/repos.json) (`banned`) remain forbidden across all tracked files, and `docs/thesis/` stays unpublished outside `site/`.

### 2. Staged path for `avd-current-state`, `avd-landing-zone`, and `avd-assess`

- **Gated behind Decision `0034` Half A and red-team resolution:** Sibling repositories (`avd-current-state`, `avd-landing-zone`, and `avd-assess`) are not modified for brownfield or multi-vendor expansion until:
  1. Core [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) Half A (`A0` standalone control planes → `A1` folded `planes/`, with `A2` `avd-hcl` deferred post-unpark per [Decision 0042](0042-native-first-iac-park-avd-hcl-opentofu-port.md)) and `T1` greenfield proof gates ([thesis.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/thesis.md)) pass with evidence kept, preserving the frozen 55-parameter `H1.2` manifest (`rebuild/lz-parameters.json`).
  2. Both specifications below incorporate all adversarial red-team fixes and receive explicit maintainer approval.
- **`avd-current-state` generalization:** Specified in [any-estate current-state spec](https://github.com/avd-ops/avd-ops/blob/main/docs/any-estate-current-state-spec.md) to read any AVD or Azure VDI deployment (`Microsoft.DesktopVirtualization/*` host pools plus Tier B VDI VM clusters, AD DS / Hybrid Entra ID / Entra ID join models, brownfield egress, and read-only ARM/Graph vendor fingerprinting via official Marketplace/extension signatures) while enforcing the `Decision 0035` small-cell privacy floor (`clusterHostsBand` >= `"3-9"`).
- **`avd-landing-zone` vs. `avd-hcl` partition:** Specified in [brownfield and multi-vendor landing-zone spec](https://github.com/avd-ops/avd-ops/blob/main/docs/brownfield-and-multi-vendor-landing-zone-spec.md) to support safe `brownfield-attach` (mandating Azure Deployment Stacks with `--action-on-unmanage detachAll` and `denyWriteAndDelete`), optional AD DS / Hybrid Entra ID join (`adds` disallowed in `greenfield` without separate domain infrastructure in `avd-hcl`), and `foundation-only` overlay outputs—keeping full enterprise AD DS / brownfield HCL compositions in `avd-hcl` (parked until post-Half-A unpark targeting `OpenTofu >= 1.11` under [Decision 0042](0042-native-first-iac-park-avd-hcl-opentofu-port.md)) and leaving external vendor orchestrators outside the family boundary ([Decision 0003](0003-the-family-ends-at-its-contracts.md)).

### Consequences

- Good, because `avd-ops` docs, credits, blog digests, and research specifications can discuss released Azure VDI and AVD ecosystems openly and neutrally.
- Good, because brownfield and multi-vendor expansion waits cleanly behind Half A proof runs (`Decision 0034`) and red-teamed contracts without invalidating `T1` / `H1.2` baseline parity.
- Bad, because `avd-assess` (`tests/wording.json`) and `avd-landing-zone` (`docs/out-of-scope.md`) still carry legacy wording bans until their follow-up PRs land after Half A.

## More Information

Related decisions and specifications:

- Amends the `site/` wording ban in [Decision 0035: Un-retire avd-benchmark and formalize research boundaries](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md).
- Preserves [Decision 0034: Consolidate control planes, keep Terraform as the enterprise IaC path, and park premature layers](0034-consolidate-control-planes-and-park-layers.md) Half A proof-gate ordering (`A0`–`A1`), as amended by [Decision 0042](0042-native-first-iac-park-avd-hcl-opentofu-port.md).
- Preserves [Decision 0003: The family ends at its contracts](0003-the-family-ends-at-its-contracts.md) (no runtime dependencies or links to external vendor automation repositories).
- Amends the greenfield Entra-only assumption noted in [Decision 0020: Frontend Microsoft AVD LZA via an optional C14-to-bicepparam starter export](0020-lza-bicepparam-starter-export.md) once post-Half-A specs land, and preserves [Decision 0021: Allow EUC Score as a named BYO output-adapter provenance](0021-euc-score-byo-output-adapter.md).
- Hardened specifications gated behind Decision `0034` Half A: [Any-estate current-state specification](https://github.com/avd-ops/avd-ops/blob/main/docs/any-estate-current-state-spec.md) and [Brownfield and multi-vendor landing-zone specification](https://github.com/avd-ops/avd-ops/blob/main/docs/brownfield-and-multi-vendor-landing-zone-spec.md).
- Amended by [Decision 0042](0042-native-first-iac-park-avd-hcl-opentofu-port.md): Half A in §2 completes at `A0`–`A1`, moving `A2` (`avd-hcl`) and `H1.3`/`H1.4` `avd-hcl` parity post-unpark.
