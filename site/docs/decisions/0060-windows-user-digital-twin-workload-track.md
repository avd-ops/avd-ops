---
title: "0060. Activate Windows User Digital Twin as an avd-benchmark v2 workload track"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0060-windows-user-digital-twin-workload-track.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0060-windows-user-digital-twin-workload-track.md
---

# 0060. Activate Windows User Digital Twin as an avd-benchmark v2 workload track

Activate the three-slot, deterministic-first Windows User Digital Twin under `avd-benchmark` v2 (Decisions 0052 and 0053) while keeping Decision 0031 deprecated.

## Context and Problem Statement

Multi-session density and FSLogix soak testing need realistic Windows workloads without proprietary DLLs, LLM-per-step load, or unfreezing Decision 0031.

Broad Digital Twin integration ([decision 0031](0031-digital-twin-architecture.md)) remains `deprecated` and parked under [decision 0034](0034-consolidate-control-planes-and-park-layers.md) (retained in [decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) §4). Meanwhile, `avd-benchmark` v2 and `Azure/FederalAVD` alignment are active priority tracks ([decision 0052](0052-prioritize-avd-benchmark-and-align-with-federalavd.md)) that need realistic, offline-capable, multi-session Windows user workloads across Commercial, Government, Secret, and Top Secret clouds. How should `avd-ops` activate and bound the Windows User Digital Twin architecture?

## Considered Options

Three options were weighed.

- **Keep User Digital Twin parked behind Decision 0031:** Avoids new scope, but delays realistic multi-session density and FSLogix soak calibration until the broader Tier A State Twin and Admin Twin unfreeze.
- **Drive multi-session load with an LLM-per-step computer-use agent:** Unsuitable due to token cost, stochastic latency corrupting `User Input Delay per Session`, and egress constraints in air-gapped (`ussec`/`usnat`) labs.
- **Activate a three-slot, deterministic-first Windows User Digital Twin under `avd-benchmark` v2 while keeping Decision 0031 deprecated:** Isolates realistic offline load generation inside `avd-benchmark`, separates optional replay and single-session canary UX tracks, enforces strict MIT-only defaults and spend gates, and leaves Decision 0031 untouched.

## Decision Outcome

Chosen option: **"Activate a three-slot, deterministic-first Windows User Digital Twin under `avd-benchmark` v2 while keeping Decision 0031 deprecated"**.

Why: It delivers reproducible, air-gap-safe, multi-session Windows workloads with zero LLM cost per action, zero vendored proprietary binaries, and explicit spend and privacy boundaries aligned with Decisions 0052 and 0053.

1. **Governance and spend boundary:** [Decision 0031](0031-digital-twin-architecture.md) remains `status: deprecated`. The Windows User Digital Twin executes as an active `avd-benchmark` v2 workload track, and every live cloud run remains gated by `-SandboxBatchApproval "go batch <id> $<total>"` and hash-bound `approval.json` ceilings.
2. **Three-slot architecture (no monolith, never LLM-per-step for load):**
   - **Slot 1 (Primary):** `cmu-sei/GHOSTS` (`Ghosts.Client.Universal`, pinned `5f630d87` / `v9.9.2`, MIT) in standalone offline mode only (no PostgreSQL, Docker, or API server). `Ghosts.Client.Lite` is skipped.
   - **Slot 2 (Optional Track 2):** Record-once deterministic LOB replay led by `mediar-ai/terminator` (MIT, AI only on recovery), with `FlaUI/FlaUI` `net48` as the minimal air-gap fallback and `OpenAdaptAI/OpenAdapt` (MIT) as an opt-in spike.
   - **Slot 3 (Optional Track 3):** `microsoft/UFO` (`UFO2`, `v3.0.10`, MIT) strictly as an opt-in single-session canary UX smoke test applying [cua-executor-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/cua-executor-spec.md) §5 wrapper controls (no `CommandLineExecutor`, no public `gradio.live`, no raw screenshots leaving the lab).
3. **Trimmed MIT-only self-contained packaging:** Ship a trimmed MIT-only self-contained `win-x64` build profile (`.NET 11`, compiling out proprietary `Redemption*.dll` and freeware `AutoItX` by default). Operator-staged BYO Redemption is permitted strictly as an external lab override and is never vendored or redistributed in public repos or default bundles.
4. **Least-privilege guest ACL, role-split scratch, and watchdog:**
   - Grant read-only `ReadAndExecute` for `BUILTIN\Users` (with optional `-SessionUserGroup`) on `%ProgramFiles%\AvdBenchmark` while keeping `Administrators` and `SYSTEM` write locks.
   - Store harness configs, logs, and `stop.txt` in per-SID subfolders under `%SystemDrive%\AvdBmTmp` (outside FSLogix VHDX containers); write simulated user documents/caches under `%LOCALAPPDATA%\AvdBenchmarkTwin` only when FSLogix profile soak is enabled, purged cleanly on `-Action Uninstall`.
   - Wrap `ghosts.exe` with an out-of-job supervisor enforcing closed `stdin`, wall-clock/step timeouts, and `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` to prevent fatal-error `Console.ReadLine()` hangs.
5. **Additive `C25` mapping:** Emit User Digital Twin runs into existing `multisession-density` and `host-logon-storm` profiles distinguished by `extensions.generator.kind: "user-twin"` plus `profile.manifestCommit` (matching `euc-score-byo`). Keep `source: estate` quarantined offline and restricted to the canonical 7 quasi-identifiers ([decision 0035](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md) §2).
6. **Phased rollout:**
   - **Phase 1 ($0 Azure spend):** Offline `application.json`/`timeline.json` schemas and templates, MIT-only manifest checks, `Install-AvdBenchmarkGuest.ps1` ACL/uninstall delta, and `Console.ReadLine()` watchdog contract tests in `avd-benchmark`.
   - **Phase 2a (spend-gated single-host spike):** Core MIT-only non-browser handlers (`Word`/`Excel`/`PowerShell`/`Clicks`), `.NET 11` self-contained execution, `SessionId` isolation, `stop.txt` shutdown, and `-Action Uninstall`.
   - **Phase 2b (spend-gated browser pre-flight):** Pre-staged `msedgedriver.exe` and `BrowserEdge` targeting the VNet-local mock sidecar.
   - **Phase 3:** `FederalAVD` air-gapped offline bundle integration and optional Track 2/3 spikes.

### Consequences

- Good, because multi-session density and FSLogix soak testing gain realistic deterministic Windows workloads with zero LLM cost per action and zero proprietary DLL redistribution.
- Good, because standalone offline configuration, `ReadAndExecute` binary ACLs, role-split scratch, and closed-`stdin` watchdogs harden unattended lab runs across all four clouds.
- Good, because `avd-benchmark` can advance immediately without unfreezing Decision 0031's broader Tier A State Twin or Admin Twin scope.
- Bad, because self-contained `.NET 11` publishing and pre-staged air-gapped `msedgedriver.exe` binaries increase offline bundle size and version-maintenance effort.

## More Information

Related decisions, specifications, and repositories:

- [Windows User Digital Twin specification](https://github.com/avd-ops/avd-ops/blob/main/docs/user-digital-twin-spec.md)
- [Digital Twin specification](https://github.com/avd-ops/avd-ops/blob/main/docs/digital-twin-spec.md) and [decision 0031](0031-digital-twin-architecture.md) (remains `deprecated`)
- [Decision 0034](0034-consolidate-control-planes-and-park-layers.md), [decision 0035](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md), [decision 0036](0036-relax-vendor-and-greenfield-stance-for-research.md), and [decision 0041](0041-platform-agnostic-dual-ended-benchmark.md)
- [Decision 0052](0052-prioritize-avd-benchmark-and-align-with-federalavd.md) and [decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md)
- [avd-benchmark v2 specification](https://github.com/avd-ops/avd-ops/blob/main/docs/avd-benchmark-v2-spec.md), [rpa-workload-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/rpa-workload-spec.md), and [avd-benchmark repository overview](../repos/avd-benchmark.md)
