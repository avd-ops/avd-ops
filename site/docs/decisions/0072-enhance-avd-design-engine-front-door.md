---
title: "0072. Enhance the AVD design engine front door across three sequenced waves"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0072-enhance-avd-design-engine-front-door.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0072-enhance-avd-design-engine-front-door.md
---

# 0072. Enhance the AVD design engine front door across three sequenced waves

Adopt 11 operator UX, cost-transparency, lifecycle, and agent-interoperability patterns from permissive open-source prior art across three sequenced waves under one umbrella ADR.

## Context and Problem Statement

The `T6 -> C37 -> T2 -> T1` pipeline gives deterministic interrogation, CAF bindings, and zero-credential `Azure/FederalAVD` deployment, but lacked several front-door operator UX and stakeholder aids.

A 2026-12-27 prior-art survey documented in [design engine front-door prior art](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/sources/design-engine-front-door-prior-art.md) identified five permissively licensed repositories (MIT / Apache-2.0) covering guidance triads, `disables[]` disclosures, one-way door badges, single-CIDR derivation, 5-model non-Windows/AHUB pricing comparisons, metadata-region and Standard HDD retirement advisories, two-job GitHub Actions OIDC deployment, `DEPLOYMENT-GUIDE.md`, brownfield pre-flight, pause/resume lifecycle, and a subordinated stdio MCP wrapper. Unlicensed or all-rights-reserved repositories encountered during discovery were excluded.

## Considered Options

We weighed phasing, contract versioning, pricing sources, subnet derivation, deployment-method hardening, and agent subordination before committing to Wave 1.

- **One umbrella ADR with 3 sequenced waves (chosen):** Wave 1 ships offline UX, schemas, pricing snapshots, and stakeholder artifacts (`avd-assess` -> `avd-current-state` -> `avd-ops` per [decision 0065](0065-cross-repo-interrogation-integration.md)); Wave 2 adds `Az.*`-only live brownfield pre-flight and pause/resume lifecycle helpers; Wave 3 adds a subordinated pure-stdlib stdio MCP server.
- **Promote `deploy-config` to `v2` (chosen):** Required by [decision 0067](0067-caf-naming-tagging-and-governance-bindings.md) because `deploy-config/v1` already carried 63/64 properties (`maxProperties: 64`); backward-compatible `v1` ingest is retained where needed.
- **Additive optional `interrogation-questions/v1` fields (chosen):** Adds `guidance`, `changeImpact`, `postureImpact`, and `disables[]` without breaking `v1` solver outcomes (`packVersion: 1.1.0`).
- **Real Azure Retail Prices API rates on non-Windows/AHUB basis (chosen):** Converts upfront `Reservation` totals via `8760` (1Y) and `26280` (3Y), fetches US Gov RI rates while leaving US Gov Savings Plans `"unavailable"`, keeps `744` hrs/mo strictly for the spend-ceiling gate and `730` hrs/mo for annualized comparison, and leaves omitted standing meters absent fail-closed.
- **Hardened `workflow_dispatch`-only two-job OIDC workflow (chosen):** Separates `avd-plan` (read-only SP) and `avd-deploy-approval` (default-branch Environment gate) with SHA-256 artifact handoff and `Invoke-FederalAvdDeploy.ps1 -Unattended`.

## Decision Outcome

Ship Wave 1 across `avd-assess`, `avd-current-state`, and `avd-ops` while preserving zero-LLM determinism ([0062](0062-deterministic-design-interrogation-engine.md)) and zero-network portals ([0064](0064-federalavd-paste-back-deploy-stepper.md)).

- **Wave 1 (shipped):** `A1-A5`, `B1-B2`, `C1-C2`, and `D1` across `avd-assess` PR #214, `avd-current-state` PR #215, and this `avd-ops` PR.
- **Wave 2 — implemented (offline mock-verified; live Azure validation pending):** `A6` two-tier brownfield subnet pre-flight and `A7` checkpoint-scoped `-Pause` / `-ResumePaused` in `Az.*` PowerShell (zero `az` CLI).
- **Wave 3 (queued):** `E1` subordinated zero-credential stdio MCP server (`avd-design-mcp`) wrapping shared stdlib validation and bundle-emitter helpers.
