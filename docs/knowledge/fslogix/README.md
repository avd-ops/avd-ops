---
title: "FSLogix profiles"
summary: "FSLogix profile containers on Azure Files with Entra Kerberos: share setup, SMB settings, permissions and what breaks"
topic: fslogix
status: verified
last_reviewed: 2026-12-27
---

# FSLogix profiles

FSLogix profile containers on Azure Files with Entra Kerberos, for Entra ID-joined session hosts and cloud-only users. Each rule below came from a real run of [avd-landing-zone](https://github.com/avd-ops/avd-landing-zone) and links the lesson that holds the detail. The exact errors are in [known errors](../troubleshooting/README.md).

## SMB settings

- The SMB settings themselves (protocol versions, authentication methods, Kerberos ticket encryption, channel encryption) are documented in [SMB file shares in Azure Files](https://learn.microsoft.com/azure/storage/files/files-smb-protocol); setting up Entra Kerberos is in [Enable Microsoft Entra Kerberos authentication](https://learn.microsoft.com/azure/storage/files/storage-files-identity-auth-hybrid-identities-enable). What follows is what those pages don't say.
- Azure Files denies Entra Kerberos sessions when AES-256-GCM is the only SMB channel encryption: the ticket is valid but SMB session setup returns access denied. The Entra Kerberos page says you can pick whichever channel encryption fits (checked 2026-10-19); our run disagrees, and it's an [upstream ask](../microsoft/upstream-contributions.md#docs-and-packaging). Allow `AES-128-GCM;AES-256-GCM;`, keep CCM off and Kerberos only ([lesson 0028](https://github.com/avd-ops/avd-landing-zone/blob/master/docs/lessons/0028-smb-channel-encryption-entra-kerberos.md)). Fixed in avd-landing-zone PR #45 and checked with a real profile load on 2026-10-18.
- Before shipping a change to an SMB setting on an Entra Kerberos share, sign in as a real cloud-only user. When the ticket is good and session setup is denied, change the share's SMB settings one at a time before looking at identity ([lesson 0028](https://github.com/avd-ops/avd-landing-zone/blob/master/docs/lessons/0028-smb-channel-encryption-entra-kerberos.md)).

## Share permissions

- Set the profile share's root ACL through the Azure Files REST API with OAuth, from a session host ([avd-landing-zone decision 0005](https://github.com/avd-ops/avd-landing-zone/blob/master/docs/decisions/0005-ntfs-via-rest.md)).
- Those requests need `x-ms-date`, and the root of a new share has no ACL yet, so it returns no permission key. Treat a missing key as the default ACL that still needs setting ([lesson 0011](https://github.com/avd-ops/avd-landing-zone/blob/master/docs/lessons/0011-azure-files-rest.md)).
- Capture the full REST error (status, `x-ms-error-code`, body and which step) from the first version of any host-side call ([lesson 0011](https://github.com/avd-ops/avd-landing-zone/blob/master/docs/lessons/0011-azure-files-rest.md), [lesson 0012](https://github.com/avd-ops/avd-landing-zone/blob/master/docs/lessons/0012-diagnose-first.md)).

## Backup and recovery

Checked against Microsoft Learn on 2026-10-20 ([Azure Files backup support matrix](https://learn.microsoft.com/azure/backup/azure-file-share-support-matrix), [FSLogix BCDR options](https://learn.microsoft.com/fslogix/concepts-container-recovery-business-continuity)).

- Azure Backup's snapshot tier keeps recovery points as share snapshots, which go with the share: a permanently deleted share loses them. The vaulted tier is the offsite copy; it supports SSD (premium) shares, is available in North Central US with Cross Region Restore, and sends only the day's last scheduled snapshot to the vault.
- Azure Backup for Azure Files and storage account keys: two Microsoft pages differ. *Back up Azure Files* asks for key access **or** public network access disabled; the support matrix asks for key access on the vaulted tier. A backup refused for lack of keys fails with `UserErrorStorageKeyBasedAuthenticationNotPermitted`. The landing zone keeps keys off (its share is private-endpoint only) for the snapshot tier and turns them on only with `profileBackupTier = 'Vaulted'`; SMB stays Kerberos-only, so a key can't mount the share. The snapshot tier with keys off is *unverified* until a real run's backup status says so; the post-deployment preflight reports it as `profile-backup` ([recovery spec U1, section 6.1](https://github.com/avd-ops/avd-landing-zone/blob/master/build/specs/recovery-spec.md)).
- With Cloud Cache across two regions, list the local share first in each region's `CCDLocations`, and never let a user hold sessions in both pools: the profile lock fails the second sign-in.
- Microsoft's own advice is to keep business data out of the profile (OneDrive, SharePoint); after a failover, a profile can come back damaged.
- A second copy of a profile share in any region (not only the paired one) can come from Azure Storage Mover's Azure Files-to-Azure Files copy, in preview since October 2026: sign up per subscription, portal only (no PowerShell or CLI yet), SSD provisioned v2 shares on both sides in the same Entra tenant, the whole share only, a share snapshot on the source for each run, and the Storage Mover resource in one of six regions. It promises no RPO: the recovery point is the end of the last successful run, and the target must stay read-only between runs because nothing resolves conflicts. Checked on Learn 2026-10-28 ([Azure Files-to-Azure Files copy](https://learn.microsoft.com/azure/storage-mover/azure-files-to-azure-files-copy)); from digest #15.

## Azure Local (`hostPlacement: "azure-local"`)

- When a host pool runs with `hostPlacement: "azure-local"` (Decision 0023), FSLogix profile containers use a bring-your-own on-premises SMB share (`localSmbProfilePath`, either a clustered file server on the Azure Local instance or an external SMB share on the same network).
- Never recommend migrating `azure-local` profile containers to Azure Files / Azure NetApp Files, and never recommend adding Azure IaaS VMs (`Microsoft.Compute/virtualMachines`) to an `azure-local` host pool (strict host-pool separation; mixed pools fail `network.azure-local.no-mixed-pools`). Azure-VM-only checks score as `not-applicable` (`reason: "azure-local-host"`).

## Provisioned v2 tier selection (H7.3 pilot)

Use `PremiumV2_LRS` (SSD) rather than `StandardV2_LRS` (HDD) for pooled FSLogix containers; HDD stays RTT-bound at QD=1 but hits a 6.7x-12.2x latency cliff under concurrent I/O (pilot N=1/tier).

- **QD=1 4 KiB random SMB 3.1.1 comparison (`100 GiB` over VNet Service Endpoint, `Standard_D2as_v6`, `n=6`):** Single-stream reads remain RTT-bound on both tiers (`StandardV2_LRS` HDD `563.1` IOPS / `1.777 ms` p50, `2.565 ms` p95 vs `PremiumV2_LRS` SSD `538.75` IOPS / `1.859 ms` p50, `2.021 ms` p95), whereas HDD writes incur commit overhead (`321.75` IOPS / `3.108 ms` p50, `5.031 ms` p95 vs `445.55` IOPS / `2.244 ms` p50, `3.240 ms` p95: `-28%` write IOPS, `+38.5%` p50 and `+55.3%` p95 write latency).
- **`StandardV2_LRS` multi-stream saturation ramp (`100 GiB`, `1020` provisioned IOPS / `62 MiB/s`, `n=3` trials/QD):** Latency climbs from `2.43 / 3.26 ms` (`411.5 R / 307.3 W` IOPS) at `QD=1` to `16.22 / 23.35 ms` (`986.7 R / 685.1 W`, `6.7x-7.2x`) at `QD=16` and `27.98 / 39.71 ms` (`1143.9 R / 805.9 W`, `11.5x-12.2x`) at `QD=32`, confirming HDD saturation cliffs under concurrent logon-storm I/O despite low `QD=1` read latency.
- **Pricing vs. empirical standing:** Offline `centralus` modeling ([T7 crossover sweep](../../thesis/T7-crossover-sweep.md)) using Learn-verified Provisioned v2 baselines (SSD flat `3,000 IOPS` / `100 MiB/s` free; HDD `0` free with `500 IOPS` / `60 MiB/s` floors and `5x` guardrails) shows `PremiumV2_LRS` SSD is lowest-cost across `100-1,024 GiB` (`$12.34` vs. `$30.12/mo` at `100 GiB`), while `StandardV2_LRS` HDD is lowest-cost at `2,048-4,096 GiB` (`$338.04-$704.03/mo`, with `4,096 GiB` elevated to `7,286 GiB` by the `5x` IOPS guardrail). Together with the empirical `H7.3` pilot ([T7](../../thesis/T7-empirical-performance-and-rightsizing.md)), `PremiumV2_LRS` remains the pooled FSLogix default until replicated (`N >= 5`) multi-host concurrency runs exist. Evidence: [avd-assess#203](https://github.com/avd-ops/avd-assess/pull/203), [avd-assess#206](https://github.com/avd-ops/avd-assess/pull/206), and [avd-assess#210](https://github.com/avd-ops/avd-assess/pull/210).
