---
title: "Private GitHub Actions runner options"
summary: "When GitHub-hosted Actions minutes fit a private companion repo, and how Azure Container Apps Jobs compare with ACI, VMs, free-tier clouds, and local hardware"
topic: getting-started
status: verified
last_reviewed: 2027-01-01
sources:
  - https://learn.microsoft.com/azure/container-apps/billing
  - https://learn.microsoft.com/azure/container-apps/jobs
  - https://learn.microsoft.com/azure/container-apps/tutorial-ci-cd-runners-jobs
  - https://docs.github.com/en/billing/concepts/product-billing/github-actions
  - https://docs.github.com/en/actions/hosting-your-own-runners/managing-self-hosted-runners/about-self-hosted-runners
  - https://cloud.google.com/free/docs/free-cloud-features
---

# Private GitHub Actions runner options

`avd-ops` needs zero GitHub Actions by default. When you opt in on a private companion repo, start with GitHub-hosted minutes and move heavy repos to Azure Container Apps Jobs.

<!-- more -->

Most adopters never need a self-hosted runner: [decision 0032](../decisions/0032-decouple-adopter-operations-from-github-actions.md) keeps all core `avd-ops` operations decoupled from GitHub Actions, and public repos already get standard GitHub-hosted runners free. This page compares runner hosts only for an optional **private** companion repository (`avd-private`) running PowerShell, Azure CLI, and multi-cloud workflows.

> **Private repositories only:** Never register a self-hosted runner on a public repository, where an untrusted pull request could execute arbitrary code on the runner ([GitHub self-hosted runners](https://docs.github.com/en/actions/hosting-your-own-runners/managing-self-hosted-runners/about-self-hosted-runners)).

Prices and limits below reflect US retail pricing in `centralus` and published vendor tiers checked on `2027-01-01`. Follow the linked primary sources before relying on a number.

## When GitHub-hosted runners are enough

Low-volume private repos fit comfortably inside GitHub's included monthly compute credit on standard 2-core Linux runners, with zero runner infrastructure to maintain.

<!-- more -->

GitHub allocates monthly private-repository compute as a dollar credit against standard runner rates, rounding each individual job up to the nearest whole minute ([GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)):

- **GitHub Free:** `$12/month` credit (about `2,000 minutes/month` on standard 2-core Linux `ubuntu-latest`).
- **GitHub Pro or Team:** `$18/month` credit (about `3,000 minutes/month` on standard 2-core Linux `ubuntu-latest`).
- **Overage rate:** `$0.006/minute` on standard 2-core Linux (`ubuntu-latest`), billed per whole job minute.

Keep low-volume private repos on GitHub-hosted `ubuntu-latest`. Consider a self-hosted runner only when a single heavy scheduled or batch private repo threatens to exhaust the shared monthly allowance for your other private repos ([decision 0026](../decisions/0026-github-free-limits-and-near-zero-azure-hosting.md)).

## Compare the options

At or below `3,000 minutes/month`, Azure Container Apps Jobs match local hardware at `$0/month` while staying ephemeral, 24x7, and zero-maintenance.

<!-- more -->

Estimates below compare two monthly workload bands for a `1 vCPU / 2 GiB` Linux runner profile (standard `avd-ops` companion workflows): steady-state (`<= 3,000 min/mo`, 50 hr) and heavy burst (`~8,000 min/mo`, 133.3 hr).

| Option | `<= 3,000 min/mo` | `~8,000 min/mo` burst | Runtime & ops model |
|---|---:|---:|---|
| GitHub-hosted `ubuntu-latest` | `$0` *(within Pro; Free covers `2,000 min`)* | `~$30+/mo` *(`$0.006/min`, rounded up/job)* | Ephemeral, 24x7, zero maintenance |
| Azure Container Apps Job (Consumption, `1 vCPU / 2 GiB`) | **`$0/mo`** *(within free grant)* | **`~$9.00/mo`** *(`$0.0018/min` overage)* | Ephemeral, 24x7, auto-scales matrix jobs, zero OS patching |
| Azure Container Instances (`1 vCPU / 2 GiB`, Spot / Standard) | `$0.89` / `$2.96/mo` *(no free grant)* | `$2.37` / `$7.90/mo` | Ephemeral, **no KEDA scaler** (custom webhook needed), Spot evicts |
| Always-on Azure Linux VM (`Standard_B1s`, `1 vCPU / 1 GiB`) | `~$11.50+/mo` *(`$9.13` compute + disk)* | `~$11.50+/mo` | Persistent, tight 1 GiB RAM, serializes jobs, you patch OS |
| GCP Always Free `e2-micro` (`us-central1`, `1 GiB` RAM) | `$0` compute *(see gotchas)* | `$0` compute *(see gotchas)* | Persistent, burstable 0.25 vCPU, swap/OOM risk, `1 GB/mo` egress cap |
| Local PC / WSL2 | `$0/mo` | `$0/mo` | Persistent, fast start, **pauses when laptop sleeps** |
| Home mini-PC or Raspberry Pi (`4-8 GB` RAM + SSD) | `~$0.50-$1/mo` *(power, if owned)* | `~$0.50-$1/mo` *(power, if owned)* | Persistent, 24x7, OS patching, home power/ISP single point of failure |

Key meter notes:

- **Azure Container Apps Jobs:** Each subscription receives a monthly Consumption free grant of `180,000 vCPU-seconds` and `360,000 GiB-seconds` (`3,000 min/mo` at `1 vCPU / 2 GiB`), then bills `$0.000024/vCPU-s` plus `$0.000003/GiB-s` (`$0.0018/min` at `1 vCPU / 2 GiB`) ([ACA billing](https://learn.microsoft.com/azure/container-apps/billing)). Track companion meters: Key Vault (`$0.03` per 10,000 operations) and Log Analytics (`$0` inside the billing-account `5 GB/mo` free grant; `$2.76/GB` above in `centralus`, capped with `logAnalyticsDailyQuotaGb = '0.5'`).
- **Azure Container Instances (`centralus`):** Spot bills `$0.01458/vCPU-hr` + `$0.001599/GiB-hr` (`$0.01778/hr` for `1 vCPU / 2 GiB`); Standard bills `$0.0486/vCPU-hr` + `$0.00533/GiB-hr` (`$0.05926/hr`). Unlike ACA Jobs, ACI has no built-in KEDA `github-runner` scaler, so scale-to-zero requires building and hosting your own webhook dispatcher.
- **Azure VMs (`centralus`):** `Standard_B1s` bills `$0.0125/hr` (`~$9.13/mo`) plus OS disk. Smaller `Standard_B1ls` (`0.5 GiB` RAM) risks out-of-memory kills when running `.NET` `actions/runner`, PowerShell 7, and Azure CLI together.
- **GCP Always Free `e2-micro`:** Compute is free only in `us-central1`, `us-west1`, or `us-east1` with `<= 30 GB` of `pd-standard` disk (default `pd-balanced` bills) and `1 GB/mo` outbound North America egress ([GCP Free Tier](https://cloud.google.com/free/docs/free-cloud-features)). Standard external IPv4 addresses can bill `$0.005/hr` (`~$3.65/mo`) outside free-tier coverage, and removing the IP breaks GitHub access without Cloud NAT.
- **Raspberry Pi vs. x64 mini-PC:** Buying a Pi 5 + PSU + case + SSD costs `~$100-$130` upfront (11-14 months of ACA even at a heavy `$9/mo` burst pace) and introduces `arm64`-vs-`x64` package friction. A spare `x64` mini-PC avoids `arm64` mismatches and SD-card wear.

## Why Azure Container Apps Jobs win technically

For PowerShell and multi-cloud `avd-ops` workflows, Container Apps Jobs deliver cleaner isolation, parallel scaling, and higher reliability than a single persistent box.

<!-- more -->

Think of a persistent machine (laptop, Raspberry Pi, or small VM) as one workbench in a garage, and a Container Apps Job as a brand-new, self-cleaning workbench that appears on demand inside Azure ([ACA Jobs](https://learn.microsoft.com/azure/container-apps/jobs), [GitHub runner tutorial](https://learn.microsoft.com/azure/container-apps/tutorial-ci-cd-runners-jobs)):

1. **Clean environment per job (ephemeral):** Every replica starts from your pinned container image, registers with `--ephemeral`, runs **one** job, and is discarded. Leftover temp files, stale logins, or broken caches never leak into the next run.
2. **Parallel scaling for matrix jobs:** Multi-cloud workflows (`azure`, `aws`, `gcp`) fan out as concurrent replicas (up to `maxExecutions`, default `4`) and scale back to `0` when idle. One tiny VM or Pi serializes matrix legs and lets long batch jobs block scheduled sweepers.
3. **Cloud reliability for cost safety nets:** Scheduled sweeper workflows that catch forgotten billing VMs keep running even when a laptop sleeps or home internet/power drops.
4. **Zero OS or hardware maintenance:** Azure patches the underlying host. Updating PowerShell modules or CLIs means rebuilding one container image instead of babysitting a host OS or replacing worn SD cards.
5. **One operational plane:** Running in the same Azure subscription and region (for example, `centralus`) keeps Key Vault secrets, secret-scoped managed-identity RBAC, tags, Log Analytics caps, and Cost Management budgets inside the same plane you already monitor.

Trade-offs to plan for:

- **Cold start (~30-60 seconds):** Because jobs scale from zero, each run waits for KEDA polling (default `30s`) plus container startup, versus ~2 seconds on an always-on local runner.
- **No Docker-in-Docker and template timeout range:** Container Apps Jobs do not support Docker-in-Docker builds (use GitHub-hosted public CI or ACR Tasks for image builds). The `templates/github-private-runner/main.bicep` template constrains `replicaTimeoutSeconds` to `300-7200s` (2 hours max, default `1800s`).

## What we recommend

Stay zero-Actions or GitHub-hosted by default, adopt Azure Container Apps Jobs when a heavy private repo outgrows GitHub's included minutes, and keep local hardware only as a fallback.

<!-- more -->

1. **Default: zero Actions or GitHub-hosted `ubuntu-latest`.** Most `avd-ops` operations need no GitHub Actions ([decision 0032](../decisions/0032-decouple-adopter-operations-from-github-actions.md)). Keep low-volume private repos on GitHub-hosted runners inside your Free or Pro monthly credit.
2. **Heavy private companion repo: Azure Container Apps Jobs.** Deploy the optional [github-private-runner template](../../../templates/github-private-runner/README.md) with GitHub App or fine-grained PAT auth stored in Key Vault. Trim noisy scheduled workflows first so steady-state runtime stays inside the `$0/month` Consumption free grant.
3. **Fallback or sustained `> 3,000 min/mo`: local WSL2 or spare x64 box.** Use local WSL2 during active development or an already-owned x64 mini-PC only if sustained usage stays well above ACA's free grant and you accept persistent-runner maintenance and home-network availability risk. Avoid `e2-micro`-class `1 GiB` VMs for PowerShell + Azure CLI runner workloads.
