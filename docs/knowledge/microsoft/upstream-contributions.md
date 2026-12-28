---
title: "Upstream asks for Microsoft"
summary: "Gaps, API asks and doc fixes we could raise with Microsoft, with evidence"
topic: microsoft
status: verified
last_reviewed: 2026-12-27
---

# Upstream asks for Microsoft

Things only Microsoft can change: gaps in AVD, Azure Files and FSLogix, Entra, Image Builder or Foundry, and docs fixes. The
tables are generated from [upstream.yaml](upstream.yaml). Nothing is raised upstream without the
maintainer's go-ahead, and every entry carries its evidence. An entry for another upstream, such as
a community tool, goes here too and names its target in `note` until the family format has a
`target` field ([decision 0011](https://github.com/avd-ops/avd-second-brain/blob/main/docs/knowledge/decisions/0011-family-format-upstream-sources.md)).

To raise one: draft its text in [drafts/](drafts/README.md), get the draft reviewed in a pull
request, then a person files it under their own account and sets `status: raised` and `link`.

## Feature gaps

<!-- BEGIN GENERATED: feature_gaps (edit the YAML, then run scripts/kb/build.py) -->
| Gap | Evidence | Why it matters | Status |
|---|---|---|---|
| AVM nat-gateway: public IPs default to zones 1-3 even when the NAT Gateway is non-zonal | https://github.com/avd-ops/avd-landing-zone/blob/master/docs/lessons/0001-nat-gateway-pip-zones.md | Deploying to a region without availability zones fails with LocationNotSupportAvailabilityZones unless the caller overrides a nested default it can't see from the parent module | candidate (Verified 2026-12-27 on Azure/bicep-registry-modules avm/res/network/nat-gateway v2.1: main.bicep passes availabilityZone != -1 ? [availabilityZone] : null to public-ip-address:0.12.0 whose default is [1, 2, 3], where Bicep treats null as using the default rather than []) |
| Azure Double: serve ResourceGroups HEAD api-version=2021-04-01 for Azure PowerShell Az.Resources | https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/operations/README.md | New-AzResourceGroup and default Remove-AzResourceGroup in Az.Resources 9.1.0 send pre-flight HEAD with api-version=2021-04-01 and stop on HTTP 501 before reaching PUT or DELETE | [raised](https://github.com/Azure/double/issues/947#issuecomment-8132129165) (Target: Azure/double; reported 2026-12-27) |
| Azure Quick Review (azqr): fix AVD agentUpdate KQL rule 979ff8be and add native vdpool-001..003 rules | https://github.com/avd-ops/avd-assess/blob/main/references/azqr.yaml | APRL hostPools rule 979ff8be flags validation pools and Cloud PC resources and lacks coverage for publicNetworkAccess and DepthFirst pooled maxSessionLimit | [raised](https://github.com/Azure/azqr/issues/1157) (Target: Azure/azqr; proposed 2026-12-27) |
<!-- END GENERATED: feature_gaps -->

## API asks

<!-- BEGIN GENERATED: api_asks (edit the YAML, then run scripts/kb/build.py) -->
| Ask | Evidence | Why it matters | Status |
|---|---|---|---|
| Microsoft Graph's service principal doesn't list every delegated permission it issues | https://github.com/avd-ops/avd-landing-zone/blob/master/docs/lessons/0030-graph-unlisted-delegated-scope.md | Tooling that looks scopes up in oauth2PermissionScopes reports a real delegated permission as missing | candidate (Checked 2026-12-27 against Microsoft Graph permissions docs; still undocumented) |
<!-- END GENERATED: api_asks -->

## Docs and packaging

<!-- BEGIN GENERATED: docs_packaging (edit the YAML, then run scripts/kb/build.py) -->
| Item | Evidence | Suggested fix | Status |
|---|---|---|---|
| Azure Files: say that Entra Kerberos sessions are denied when AES-256-GCM is the only SMB channel encryption | https://github.com/avd-ops/avd-landing-zone/blob/master/docs/lessons/0028-smb-channel-encryption-entra-kerberos.md | A note in the Entra Kerberos and SMB security settings pages | candidate (Checked 2026-12-27 against files-smb-protocol; still no Entra Kerberos AES-256-GCM-only caveat) |
| AVD prerequisites: FSLogix on Entra joined hosts no longer needs hybrid users | https://github.com/avd-ops/avd-assess/blob/main/observations/fslogix-cloud-only-users-work.yaml | Say on both AVD pages that cloud-only and external identities work in the Azure public cloud, and link the Entra Kerberos page | candidate (Checked 2026-12-27 after May 2026 GA; virtual-desktop/prerequisites#fslogix-profile-container and azure-ad-joined-session-hosts#user-profiles still state hybrid accounts are required) |
| Intune Settings Catalog API: document all 7 required child instances for Tenant Restrictions v2 and Edge v83diff DnsOverHttpsMode ID | https://github.com/avd-ops/avd-assess/blob/main/observations/trv2-settings-catalog-required-children.yaml | Document the required 7-child payload shape (including empty strings/arrays for optional fields) and exact Edge v83diff setting ID in Intune Graph configurationPolicies guidance | candidate (Observed 2026-12-23 via Microsoft Graph /beta/deviceManagement/configurationPolicies) |
| Azure Container Apps Easy Auth: document that Return401 blocks CORS OPTIONS preflights unless ingress.corsPolicy is set | https://github.com/avd-ops/avd-assess/blob/main/observations/aca-easy-auth-return401-options-preflight.yaml | Add a CORS preflight note and exact-origin ingress.corsPolicy example to the Container Apps built-in authentication docs | candidate (Observed 2026-12-23 on authConfigs@2024-03-01 with Return401 and tokenStore disabled) |
| Intune Settings Catalog API: document Graph setting IDs for AVD screen capture protection and directional clipboard | https://github.com/avd-ops/avd-assess/blob/main/observations/avd-screen-capture-not-in-builtin-settings-catalog.yaml | Document the exact Graph configurationSettings IDs (for example AVD-specific ADMX setting IDs) alongside the portal picker paths on screen-capture-protection and clipboard-transfer-direction-data-types | candidate (Reconciled 2026-12-27 against Learn docs; re-check Graph /beta/deviceManagement/configurationSettings for AVD-specific ADMX prefixes before raising) |
<!-- END GENERATED: docs_packaging -->
