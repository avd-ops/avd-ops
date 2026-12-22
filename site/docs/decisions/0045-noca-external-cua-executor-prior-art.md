---
title: "0045. Treat NVIDIA NOCA as parked external CUA executor prior art and future CUA-on-AVD research"
summary: ""
topic: "decisions"
status: "proposed"
canonical: https://avd-ops.dev/docs/decisions/0045-noca-external-cua-executor-prior-art.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0045-noca-external-cua-executor-prior-art.md
---

# 0045. Treat NVIDIA NOCA as parked external CUA executor prior art and future CUA-on-AVD research

Position NVIDIA/NOCA as parked external CUA executor prior art and a separate future CUA-on-AVD research track, without adopting its runtime into core tooling.

## Context and Problem Statement

How should avd-ops evaluate NVIDIA/NOCA (Apache-2.0, v0.0.1) across avd-swarm, avd-benchmark, and core operator tooling?

[NVIDIA Open Computer Agent (NOCA)](https://github.com/NVIDIA/NOCA) (Apache-2.0, `v0.0.1` released 2026-12-16, reviewed at commit `c0b61d3`) packages standalone target controllers (`computer_controller`, `browser_controller`, `terminal_controller`), an OpenShell-sandboxed Python agent with Lite mode, and a Go CLI with a credential-isolating Model Router. At the same time, [avd-swarm](../repos/avd-swarm.md) is parked under [decision 0034](0034-consolidate-control-planes-and-park-layers.md), [decision 0022](0022-cua-external-executor-plumbing.md) defines a contract-only external CUA executor boundary, and [decision 0041](0041-platform-agnostic-dual-ended-benchmark.md) excludes VLM/LLM agent loops from deterministic [avd-benchmark](../repos/avd-benchmark.md) v2 timing paths. Should the public repos adopt NOCA directly, ignore it, or record it as parked external prior art while borrowing targeted Windows hardening patterns?

## Considered Options

Three options were weighed.

- **Adopt NOCA directly across `avd-swarm` and `avd-benchmark`:** Pulls in Go CLI, Docker, OpenShell, `cosign`, `systemd --user`, and Python 3.12 runtime dependencies that conflict with Cloud Shell parity ([decision 0006](0006-run-anywhere.md)), near-zero `.NET Framework 4.8` guest footprints ([decision 0033](0033-open-source-rpa-workload-engine.md)), and deterministic benchmark timing ([decision 0041](0041-platform-agnostic-dual-ended-benchmark.md)).
- **Ignore NOCA completely:** Loses a well-engineered, permissive-license reference for standalone Windows UIA/`SendInput` isolation and a future CUA-on-AVD workload research target.
- **Treat NOCA as parked external CUA executor prior art and future CUA-on-AVD research:** Keep it outside the public repos under [decision 0003](0003-the-family-ends-at-its-contracts.md) and [decision 0022](0022-cua-external-executor-plumbing.md), borrow four Windows UIA/`SendInput` hardening patterns into `avd-benchmark` Phase 2, capture local evaluation lessons, and park it behind [decision 0034](0034-consolidate-control-planes-and-park-layers.md).

## Decision Outcome

Chosen option: "Treat NVIDIA/NOCA as parked external CUA executor prior art and future CUA-on-AVD research".

Why: NOCA aligns cleanly with the BYO `external-executor` seam ([decision 0022](0022-cua-external-executor-plumbing.md)) and future research on hosting live computer-use agents on AVD pools, but its controls are narrower than `avd-swarm`'s core gate (mirroring [decision 0043](0043-foundry-is-an-optional-host-for-avd-swarm-agents.md)) and its CLI/OpenShell stack cannot sit inside Cloud Shell or deterministic `avd-benchmark` timing loops.

- **External-executor boundary (`decision 0022`):** Keep NOCA outside every public repo. A BYO wrapper can deploy only `computer_controller` (`:8000`) and omit `terminal_controller` (`:8002`) and `browser_controller` (`:8001`) to honor the isolated host pool baseline.
- **Separate future CUA-on-AVD research angle:** Keep any future evaluation of how AVD host pools and GPU SKUs run live CUA agents separate from deterministic `avd-benchmark` v2 timing scenarios (`gpu-remoting-ux`, `knowledge-worker-multiapp`).
- **Four borrowed Windows hardening patterns (`avd-benchmark` Phase 2):** Cross-pollinate design patterns only into the `.NET Framework 4.8` worker/driver ([decision 0033](0033-open-source-rpa-workload-engine.md), [decision 0041](0041-platform-agnostic-dual-ended-benchmark.md)): (1) HWND plus `GetProcessTimes` `process_generation` identity against PID reuse; (2) owner-bound `SendInput` held-key/button cleanup ledger on timeout or cancellation; (3) strict Per-Monitor-V2 DPI verification before geometry/beacon reads; and (4) fail-closed `IsPassword` / protected-field exclusion in UIA telemetry.
- **Mandatory wrapper controls:** NOCA's NeMo Guardrails integration inspects text user input only (not screenshots, tool arguments, tool results, or model output); audit traces and screenshots can still capture private content; `avd-swarm`'s out-of-chat `C9` approval and layered kill switch (`halt-actions`, `halt-agents`, `halt-all`) sit above `noca task stop`; and the CLI requires Linux/macOS or WSL2 + Docker + OpenShell (not Cloud Shell).

### Lessons learned from local Windows evaluation (`v0.0.1`, commit `c0b61d3`)

Non-mutating evaluation ran in an isolated scratch directory on a native Windows host (zero cloud spend, no mutating input sent, no personal display metrics recorded):

- **Windows path-length limit during checkout:** A full shallow clone hit the Windows 260-character path limit inside `third_party/licenses/python/...`. Sparse checkout of `controllers/` with `core.longpaths=true` bypassed it cleanly.
- **Standalone Python 3.12 controller installs cleanly:** `uv venv --python 3.12` and `uv pip install -r computer_controller/requirements.txt` installed all 25 packages in ~15 seconds (including `comtypes`, `google-re2`, `rfc8785`, `pillow`, `fastapi`, `pydantic`, `uvicorn`, and `pyautogui` even though the Windows visual adapter does not use PyAutoGUI fallback).
- **Windows unit tests pass standalone:** `test_windows_visual_adapter` passed 39/39 tests (0.282s) and `test_windows_uia_semantic_provider` passed 52/52 tests (0.872s). Running full `unittest discover` with only runtime dependencies reported 721 tests (714 passed, 1 skipped, 6 errors caused solely by missing test-only packages: `yaml`, `hypothesis`, `jsonschema`, and `httpx`).
- **Non-mutating qualification probe passed:** `python -m computer_controller.scripts.qualify_windows_visual_adapter` exited `0` (`status: "passed"`, `dpi_awareness: "per_monitor_v2"`, `mutating_input_exercised: false`) with `capture_ready`, `geometry_ready`, `preflight_ready`, `roots_ready`, and `sendinput_ready` all `true`, PNG and JPEG captures decoded with `cursor_composition_confirmed: true`, and root enumeration succeeding. Notably, desktop capture reports `display_scale: 1.0` (physical-pixel mosaic) even on scaled displays.
- **CLI/OpenShell host gap confirmed:** This native Windows host had no WSL2 distro or Docker Engine installed, empirically confirming the Go CLI + OpenShell + `cosign` + `systemd --user` stack is unsuitable for core Cloud Shell or native-Windows operator paths.
- **Untested / open upstream items:** Real Windows/AVD VM qualification for mixed-DPI, RDP lock/disconnect, and secure-desktop transitions was not run (requires a disposable sandbox VM behind `go batch`), and NOCA's `OPEN_SOURCE_CHECKLIST.md` still lists open Windows controller binary inventory, legal/license cleanup, and release-validation items.

### Parking and revisit criteria

Parked in place under [decision 0034](0034-consolidate-control-planes-and-park-layers.md) and [decision 0035](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md). Revisit only when all three hold:

- Core Half A proof runs pass and `avd-swarm` unfreezes (or a post-Half-A CUA-on-AVD research track is explicitly approved).
- NOCA closes its `v0.0.1` `OPEN_SOURCE_CHECKLIST.md` items (binary inventories, license/source-delivery review, and public release validation).
- Windows/RDP VM qualification passes across mixed-DPI, lock/disconnect, and secure-desktop transitions in a disposable, priced sandbox batch.

### Consequences

- Good, because `avd-ops` captures real Windows evaluation data and four durable UIA/`SendInput` hardening patterns without adding Python, Docker, or OpenShell dependencies to core repos.
- Good, because future CUA-on-AVD workload research stays cleanly separated from deterministic `avd-benchmark` v2 latency benchmarks.
- Bad, because live RDP lock/disconnect and mixed-DPI behavior of NOCA's `computer_controller` remain unverified until a post-Half-A sandbox batch runs.
- Neutral, because no public repo fetches, embeds, or depends on `NVIDIA/NOCA`, and NOCA remains parked until the revisit criteria clear.

## More Information

Related decisions, specifications, and empirical evaluation notes.

- Full external-executor plumbing and NOCA summary: [docs/cua-executor-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/cua-executor-spec.md).
- Benchmark v2 prior-art table and Phase 2 hardening deliverables: [docs/avd-benchmark-v2-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/avd-benchmark-v2-spec.md).
- Related decisions: [decision 0003](0003-the-family-ends-at-its-contracts.md) (contract boundary), [decision 0006](0006-run-anywhere.md) (run-anywhere / Cloud Shell), [decision 0022](0022-cua-external-executor-plumbing.md) (CUA external-executor plumbing), [decision 0033](0033-open-source-rpa-workload-engine.md) (`net48` FlaUI engine), [decision 0034](0034-consolidate-control-planes-and-park-layers.md) (parking gate), [decision 0035](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md) (research boundaries), [decision 0041](0041-platform-agnostic-dual-ended-benchmark.md) (`avd-benchmark` v2), and [decision 0043](0043-foundry-is-an-optional-host-for-avd-swarm-agents.md) (optional-host control precedent).
- Upstream repository (reference only, neutral technical identification per [decision 0036](0036-relax-vendor-and-greenfield-stance-for-research.md)): [NVIDIA/NOCA](https://github.com/NVIDIA/NOCA).
