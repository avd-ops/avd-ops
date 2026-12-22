---
title: "Benchmark with avd-benchmark and check client networks (avd-migrate retired)"
summary: "Run offline or lab benchmarks with avd-benchmark (avd-ops.app/benchmark/) and collect client network verdicts with avd-linecheck; avd-migrate is retired per decision 0034"
topic: "getting-started"
status: "unverified"
canonical: https://avd-ops.dev/docs/getting-started/migrate-and-benchmark.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/getting-started/migrate-and-benchmark.md
---

# Benchmark with avd-benchmark and check client networks (avd-migrate retired)

Validate host performance with `avd-benchmark` and measure end-user network paths with `avd-linecheck`; `avd-migrate` (`migrate.avd-ops.dev`) is retired under [decision 0034](../decisions/0034-consolidate-control-planes-and-park-layers.md).

> [!NOTE]
> Per [decision 0034](../decisions/0034-consolidate-control-planes-and-park-layers.md), `avd-migrate` is retired and `.bicepparam` rendering lives in `avd-landing-zone`. Under accepted [decision 0035](../decisions/0035-unretire-avd-benchmark-and-formalize-research-boundaries.md), [decision 0041](../decisions/0041-platform-agnostic-dual-ended-benchmark.md), [decision 0052](../decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.md), and [decision 0053](../decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md), `avd-benchmark` v2 runs correlated dual-ended benchmarks (`ExternalAttach` against `Azure/FederalAVD` or any lab pool, fail-closed `-Mode OfflineFixture` guard, and Commercial/US Gov/Secret/Top Secret offline parity) at [avd-ops.app/benchmark/](https://avd-ops.app/benchmark/).

Both active tools can be tried at `$0` using offline fixtures or read-only browser checks ([working from Cloud Shell](cloud-shell.md)).

## 1. Starter `.bicepparam` generation (`avd-migrate` retired) ($0)

`avd-migrate` is archived read-only and [migrate.avd-ops.dev](https://migrate.avd-ops.dev) is retired; use `avd-landing-zone` directly to render starter `.bicepparam` files from `C14` manifests.

Check help in `avd-landing-zone` before editing parameters for a real lab deployment:

```powershell
if (-not (Test-Path ~/avd-landing-zone/.git)) { git clone https://github.com/avd-ops/avd-landing-zone.git ~/avd-landing-zone }
Set-Location ~/avd-landing-zone; git checkout -q master; git pull -q --ff-only
Get-Help ./scripts/ConvertFrom-AvdTargetState.ps1 -Detailed
```

## 2. Run an offline or lab benchmark with `avd-benchmark` ($0 offline)

Run Tier 1 synthetic benchmarks to emit redacted `C25` (`avd-benchmark-result/v1`) evidence locally or in a lab.

Supported profiles include `storage-fslogix-io`, `host-logon-storm`, `multisession-density`, `rpa-ui-responsiveness`, `control-plane-autoscale`, and `bcdr-profile-recovery`; explore them at [avd-ops.app/benchmark/](https://avd-ops.app/benchmark/). `-Mode OfflineFixture` runs at `$0` with no cloud calls; never run active synthetic load profiles against production session hosts, and use `-SandboxBatchApproval` for any costed lab batch ([avd-benchmark README](https://github.com/avd-ops/avd-benchmark#readme)).

```powershell
if (-not (Test-Path ~/avd-benchmark/.git)) { git clone https://github.com/avd-ops/avd-benchmark.git ~/avd-benchmark }
Set-Location ~/avd-benchmark; git checkout -q main; git pull -q --ff-only
pwsh -NoLogo -File ./Invoke-AvdBenchmark.ps1 -ProfileId multisession-density -WorkloadClass medium -VmSku Standard_E4s_v5 -Mode OfflineFixture -OutputPath ./out
```

## 3. Check end-user client networks with `avd-linecheck` ($0)

Have a user open the static browser check to measure regional RTT, jitter, download sufficiency, and proxy/tunnel caveats without sign-in or keys.

Open [avd-ops.app/linecheck/](https://avd-ops.app/linecheck/), run the one-button check, and share the redacted export bundle with `avd-remediate` or your helpdesk ([avd-linecheck](../repos/avd-linecheck.md)).
