---
title: "0067. Introduce two-tier CAF naming, tagging, and governance bindings (C19 + C37)"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0067-caf-naming-tagging-and-governance-bindings.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0067-caf-naming-tagging-and-governance-bindings.md
---

# 0067. Introduce two-tier CAF naming, tagging, and governance bindings (C19 + C37)

Split CAF Ready and Govern decisions at the privacy boundary: closed-enum facts in C19, a local-only C37 binding (avd-caf-binding/v1), and additive deploy-config/v1 fields.

## Context and Problem Statement

CAF Ready and Govern decisions currently fall between public-safe design interrogation (C19) and local deployment configuration (deploy-config/v1).

- `avd-assess` documents `caf-resource-abbreviations.yaml`, `avd-tagging.yaml`, and `governance.tags-naming` (`proposed:governance.tags`, `facts: []`), plus three proposed `C19` facts in `gaps/governance-scope.md` (`complianceFrameworks`, `auditRetentionDays`, `changeControl`) not yet wired into `intake-v2.schema.json`.
- `Azure/FederalAVD` ships a 7-component CAF-aligned naming engine (`namingConventionConfig`) and `tags` parameters, though parameter placement varies by template (`hostpoolPoc` lacks `namingConvention` and RG overrides; `namingResourceTypeCodes` is top-level on `hostpool` only; `keyVaultNameOverride` is top-level on `sharedServices`, `hostpool`, and `automatedHostPool`).
- `deploy-config/v1` and `scripts/interrogation/compile_deploy_config.py` already require `tenantId` and `approvedSubscriptions` alongside `targetSubscriptionId`, `identifier`, and `virtualMachineNamePrefix`, while naming conventions, custom tags, `requiredTagKeys`, RG overrides, `auditRetentionDays`, and cross-subscription references remain unmodeled and ungated.
- `C19` (`avd-intake/v2`), `avd-design-philosophy/v1`, and `avd-interrogation-bundle/v2` are strictly zero-free-text public-safe contracts so design bundles can be fingerprinted and shared without leaking tenant identifiers.

## Considered Options

Four options were weighed across C19 zero-free-text privacy, org-to-stamp reuse, cross-repo coupling, and deploy-config/v1 backward compatibility.

- **Option A -- Naming and tagging only:** Leaves `platformGovernance`, `resourceGroupStrategy`, `complianceFrameworks`, `auditRetentionDays`, `changeControl`, and multi-subscription splits undocumented.
- **Option B -- Relax `C19` to accept free-text tokens and tags locally:** Breaks `C19`'s zero-free-text guarantee and risks leakage into `estate_rag`, CI logs, or public bundles.
- **Option C -- Place CAF fields only in `avd-ops` `deploy-config`:** Couples org CAF standards to a single deployer wrapper instead of sharing one contract across `avd-ops` and `avd-current-state`.
- **Option D (Chosen) -- Two-tier split (`C19` + local `C37` + additive `deploy-config/v1`):** Preserves `C19` public safety, captures org CAF standards once with stamp layering, and keeps existing `deploy-config/v1` configurations unbroken.

## Decision Outcome

Chosen option: Option D -- two-tier split across public-safe C19, local-only C37 (avd-caf-binding/v1), and eight additive deploy-config/v1 fields.

### 1. Five optional zero-free-text `C19` (`avd-intake/v2`) governance facts

Add five optional top-level properties to `avd-assess/contracts/schemas/intake-v2.schema.json` (`avd-intake/v1` untouched): `platformGovernance`, `resourceGroupStrategy`, `complianceFrameworks` (with `none` standing alone via `anyOf`), `auditRetentionDays` (`0..4383`), and `changeControl`. Omitted or default (`undecided`/`unknown`) values stay out of `askedQuestions` and `gacDeducedVars` so existing `designFingerprint` golden hashes do not change, and `caf-pipeline-only-drift` emits an informational note rather than mutating `activeTensions`.

### 2. Local-only `C37` (`avd-caf-binding/v1`) and layered `org` + `stamp` merge

Register contract **`C37` (`avd-caf-binding/v1`)** in `avd-assess/contracts/schemas/caf-binding.schema.json` (local-only; never export into `C11`, `C21`, `C36`, or `public-redacted` artifacts) and vendor a hash-locked copy in `avd-ops/site/deploy/` in Phase 2. `C37` stays strictly within `FederalAvdDeploy.psm1`'s `$script:SupportedSchemaKeywords` subset (no `contains`, no `anyOf`; `allOf` + `if`/`then` supported) and uses printable ASCII tag keys matching `ConvertFrom-JsonElementInternal`:

| Section / Rule | Semantics and Fail-Closed Guards |
|---|---|
| `layer` + org lock | `org` requires `tenantId` and `approvedSubscriptions`; `stamp` requires `identifier`, `virtualMachineNamePrefix`, and `targetSubscriptionId`; `stamp.tenantId` mismatch fails closed. |
| Subscription allowlist & RO separation | `stamp.approvedSubscriptions` must be a subset of `org.approvedSubscriptions`; `targetSubscriptionId` must be in `approvedSubscriptions`; `monitoringSubscription`, `privateDnsZonesSubscription`, and `connectivitySubscription` with `readOnlyPlatformSubscription: true` emit into `readOnlyPlatformSubscriptions[]`, and any case-insensitive overlap between `approvedSubscriptions` and `readOnlyPlatformSubscriptions[]` fails closed. |
| `connectivitySubscription` scope | `connectivitySubscriptionId` is dropped from `deploy-config/v1`; `C37.connectivitySubscription` remains strictly the local `C37` source that authorizes `existingVnetResourceId`/`existingSubnetResourceId`'s subscription in `readOnlyPlatformSubscriptions[]` or `approvedSubscriptions`. |
| `naming` + pre-deploy preview | `components` defaults to `["resourceType", "workload", "purpose", "location"]`, enforces `"purpose"` membership, rejects unset `environment`/`customToken1`/`customToken2` tokens when listed, uses canonical `customToken1`/`customToken2`, and projects per-template into `Azure/FederalAVD` with a stdlib name/limit previewer (`--strict-naming` option). |
| `tagging` + case-insensitive keys | `requiredTagKeys` canonicalizes via `casefold()`, rejects case-insensitive duplicates within or across `org`/`stamp` layers, forbids reserved lab tags (`avdops-lab-run`, `teardownDeadlineUtc`, `avdops-lab-subscription`) on both `isLab: true` and `isLab: false`, enforces `<= 45` user tags on lab runs (`<= 50` non-lab), and rejects collisions between `customTags` and `standardTags`. |
| `resourceGroups` + `platformReferences` | `resourceGroups.strategy` mismatches against `C19.resourceGroupStrategy` fail closed; `isLab: true` bans `existing-precreated` and pre-existing RGs; `platformReferences` and `budgetActionGroupId` reject `.`/`..` traversal and verify exact ARM provider/type semantics. |

### 3. Additive `deploy-config/v1` wiring, cost gating, and runtime guards

Add **eight** optional properties to `site/deploy/deploy-config.schema.json` and embedded `$defs.deployConfig` in `site/deploy/deploy-checkpoint.schema.json` (`55 + 8 = 63 <= 64`, raising `maxProperties` from `60` to `64`, with zero additions to `required[]`): `namingConvention`, `tags`, `requiredTagKeys`, `resourceGroupOverrides`, `monitoringSubscriptionId`, `privateDnsZonesSubscriptionId`, `readOnlyPlatformSubscriptions`, and `auditRetentionDays`.

- **Audit retention cost gating (`caf-audit-retention-gate`):** Reject `auditRetentionDays > 31` when `isLab == true`. When `isLab == false` and `auditRetentionDays > 31`, require `estimatedMonthlyIngestionGb > 0` (fail closed or mark estimate incomplete if absent), project interactive (`32..730d`: `estimatedMonthlyIngestionGb * (max(0, min(auditRetentionDays, 730) - 31) / 30.4375)`) and archive (`731..4383d`: `estimatedMonthlyIngestionGb * (max(0, auditRetentionDays - 730) / 30.4375)`) GB-month meters into `usageAssumptions.logAnalyticsExtendedRetentionGb`, and list archive restore/search (`logAnalyticsArchiveRestoreGb`, `logAnalyticsArchiveSearchGb`) as explicit optional `usageAssumptions`.
- **Checkpoint-scoped teardown & RO isolation:** Restrict Step 7 teardown and residual sweeps strictly to actual deployment write-target subscriptions recorded in checkpoint (`targetSubscriptionId` plus any write-target `monitoringSubscriptionId`/`privateDnsZonesSubscriptionId`), gated by deployment-captured resource/RG IDs (`createdResourceGroups`, `capturedResources`, `roleAssignmentIds`, `policyAssignmentIds`, `policyDefinitionIds`) and live ownership-tag checks -- never sweep unrelated subscriptions in `approvedSubscriptions`. `readOnlyPlatformSubscriptions[]` accepts read-only lookups only and refuses writes, tags, workspace caps, and teardown.
- **One-way redaction boundary:** Local compile/deploy components (`compile_deploy_config.py`, `FederalAvdDeploy.psm1`, local `/deploy/` session) read private `C37`/`deploy-config` naming, tag, and RG values in memory to build `knownRedactionTokens[]` for `Build-KnownRedactionList` / `ConvertTo-PublicRedactedText` / `redactForPublicReport`, while public-redacted emitters (`public-redacted` handoffs, `issueUrl()`, `avd-interrogation-bundle/v2`, public reports) receive only scrubbed text and never read, receive, or serialize `C37` fields or `knownRedactionTokens[]` (verified by `Assert-PublicRedactedBytes` and Phase 2 unit tests).
- **Recursive validator parity:** Update Python (`compile_deploy_config.py`'s `validate_deploy_config`) and JS (`tests/deploy-combinatorial.test.mjs`'s `validateSchemaNode`) to recurse through `properties`, `additionalProperties`, `propertyNames`, `maxProperties`, `minLength`, `items.enum`, `$ref`, `allOf`, `if`, `then`, and `else`, matching `FederalAvdDeploy.psm1`.

### 4. Presence-only `governance.tags-naming` evaluation and phased delivery

Close `governance.tags-naming` using integer counts and compliance percentage only (`c11.governance.requiredTagKeysChecked`, `resourcesMissingRequiredTags`, `resourcesTotalForTagging`, `tagCompliancePercent`, plus `asm-required-tags-present` using case-insensitive `OrdinalIgnoreCase` direct-tag key matching, never emitting tag values or key names in public `C11`/`C21`). Sequence delivery across three phases: Phase 1 (this ADR + `avd-assess` `C37`/`C19`/dimensions/gap contracts, complete), Phase 2 (`avd-ops` `compile_deploy_config.py`, `preview_caf_names.py`, schemas, `FederalAvdDeploy.psm1`, and reconciled dual-compiler parity with `ConvertFrom-AvdIntakeToDeployConfig.ps1`, complete), and Phase 3 (`/deploy/` `C37` local-only UI + `pagehide` transient-state wipe complete in `avd-ops`; `avd-current-state` Slice 1 presence-only `c11.governance.*` and `asm-required-tags-present` PR staged behind the upstream `avd-assess` schema/method PR and owner release-cut gate on `cut-release.yml`), keeping `avd-landing-zone` strictly in maintenance mode per [Decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) and [Decision 0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md).

### 5. Built-in Azure Policy governance bindings (`C26`, `C11`, and `C15`, name-only)

`avd-assess` maps 40 `Azure/azure-policy` built-in AVD policy definitions and initiatives (`35` definitions + `5` initiatives) into `C26` (`contracts/cloud-environments.json` `policyBuiltIns`), `C11` (`c11.policy.builtInDefinitions`), and the `C15` fact register across Commercial and US Government / Mission scopes ([Azure US Government and GCC High](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/landing-zone/usgov-and-gcc-high.md)): `11` `Desktop Virtualization` definitions (Private Link, Private Endpoints, Private DNS zones, and `publicNetworkAccess` `Audit`/`Deny`/`Modify`/`DINE`; `usgov` availability should be verified in the target environment), `15` `Monitoring` Diagnostic Settings `DINE` definitions, `3` `Azure Government/Monitoring` Log Analytics `DINE` definitions, `3` `Mission` definitions (Mission Platform scopes only) + `3` `Azure Government/Mission` definitions (including `AVDConfigRDPProps_Audit`, `AVDRestrictExternalPEHP_Audit`, and `AVDRestrictExternalPEWS_Audit`), and `5` built-in initiatives (`Enable allLogs category group resource logging for supported resources to Event Hub`, `Enable allLogs category group resource logging for supported resources to Log Analytics`, `Enable allLogs category group resource logging for supported resources to storage`, `[Preview]: Enforce Encryption-in-Use across Azure Services`, and `Sovereignty Baseline - Confidential Policies`). All built-ins are cited strictly by official `displayName` or definition name (never by GUID), and `caf-binding.schema.json` and `deploy-config.schema.json` (`maxProperties: 80`) remain untouched by this policy mapping.

## Consequences

Adopters define org CAF rules once, preview Azure limits before spend, and verify tag presence post-deploy while preserving C19 safety and deploy-config compatibility.

- **Good:** `C19`, `avd-design-philosophy/v1`, and `avd-interrogation-bundle/v2` remain strictly zero-free-text and safe to fingerprint or share.
- **Good:** Existing `deploy-config/v1` configurations remain valid with zero changes while `maxProperties` moves cleanly from `60` to `64` (`55 + 8 = 63`).
- **Good:** Checkpoint-scoped Step 7 teardown, disjoint write vs. read-only subscription allowlists, pre-created RG lab bans, one-way redaction tokens, and reserved lab-tag protection close over-deletion, leakage, and stranded-meter risks.
- **Bad:** Adds one new foundation contract (`C37`) plus pinned `Azure/FederalAVD` naming snapshots and a stdlib name previewer that must track upstream `internal.bicep` rules.
- **Bad:** Per-template differences in `Azure/FederalAVD` require explicit projection and warn/fail-closed rules for unsupported parameters (such as `hostpoolPoc`).

## Falsifiers and Revisit Triggers

Concrete upstream schema, property-cap, and evaluation conditions that trigger revising C37, deploy-config/v1, or presence-only tag checks.

- Revisit `C37` if upstream `Azure/FederalAVD` replaces `namingConventionConfig` with a breaking schema incompatible with the 7 canonical components.
- Promote `deploy-config/v1` to `v2` if property count reaches `64` or any CAF field becomes mandatory for non-lab deployments.
- Revisit presence-only `governance.tags-naming` if adopters require approved-value regex matching locally (still emitting pass/fail integer counts only in public `C21`).

## More Information

Related architecture decisions covering contracts, design interrogation, the FederalAVD deploy stepper, and maintenance-mode repository boundaries.

- Foundational contract boundary: [0003](0003-the-family-ends-at-its-contracts.md).
- Maintenance-mode and repo-consolidation decisions: [0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) and [0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md).
- Interrogation and deploy-stepper decisions: [0062](0062-deterministic-design-interrogation-engine.md), [0064](0064-federalavd-paste-back-deploy-stepper.md), [0065](0065-cross-repo-interrogation-integration.md), and [0066](0066-avd-benchmark-sandbox-runner-and-fleet-kit.md).
