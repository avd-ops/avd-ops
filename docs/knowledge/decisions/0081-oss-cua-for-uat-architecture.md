---
status: proposed
date: "2026-12-29"
decision-makers:
  - owner
---

# 0081. Adopt a two-lane OSS CUA architecture for Web and AVD Canary UAT

Use lockfile-pinned Playwright for Web UAT and driver-VM Midscene over the AVD Web Client for single-session canary UAT, keeping GHOSTS and FlaUI for load and deterministic baselines.

## Context and Problem Statement

avd-ops needs repeatable functional and visual UAT across web portals and AVD desktops without LLM-per-step load, guest agent bloat, or third-party SaaS model egress.

<!-- more -->

Existing `avd-ops` decisions already cover multi-session load generation ([Decision 0060](0060-windows-user-digital-twin-workload-track.md), `cmu-sei/GHOSTS`), deterministic micro-UI timing ([Decision 0033](0033-open-source-rpa-workload-engine.md), `FlaUI`), and contract-only mutating CUA operations ([Decision 0022](0022-cua-external-executor-plumbing.md), [Decision 0045](0045-noca-external-cua-executor-prior-art.md)). None of those define a unified, assertion-driven **User Acceptance Testing (UAT)** runner that covers both `avd-ops` static portals (`/`, `/deploy/`, `/linecheck/`, `/customizer/`) and end-to-end Windows AVD desktop journeys (with AVD Workbench UAT owned by `avd-swarm`).

A Phase 0 prior-art gate checked `2026-12-29` ([oss-cua-uat-prior-art.md](../sources/oss-cua-uat-prior-art.md), `status: partial`) confirmed active, permissively licensed upstreams cover browser and desktop execution, while flagging a freshness delta on `NVIDIA/NOCA` (`v0.0.1` to `v0.0.2`, published `2026-12-23`, with one open `browser-use-sdk`/`PyMsgBox` notice item). How should `avd-ops` compose these open-source tools for UAT without breaking `$0` public PR CI, clean session hosts, pre-inference credential separation, or [Decision 0080](0080-adopter-azure-github-only-boundary.md)?

## Considered Options

Four options were weighed across guest footprint, license compatibility, air-gap portability, VLM trust boundaries, and CI cost.

<!-- more -->

- **Option 1 — Keep `microsoft/UFO` (`UFO²`) alone in Slot 3 and ad-hoc Playwright for Web:** Leaves Slot 3 dependent on an in-guest Python agent with default `CommandLineExecutor`, public `gradio.live` OmniParser risks, and Session 0 Office COM hang caveats, without a unified YAML assertion runner.
- **Option 2 — In-guest UIA-first (`NVIDIA/NOCA` `computer_controller` or `trycua/cua` `cua-driver` as primary):** Provides native semantic UIA trees and (`NOCA`) fail-closed `IsPassword` redaction, but places Python/Rust agents onto canary session hosts, carries unresolved notice/subpackage checks, and lacks a YAML UAT assertion layer.
- **Option 3 — Adopt SaaS or copyleft/archived CUA runners (`Windows 365 for Agents`, `Playwright Workspaces`, `Skyvern`, `UI-TARS`):** Violates Guardrail 5 (no required paid SaaS in core), MIT license compatibility (`Skyvern` is `AGPL-3.0`), or active-maintenance standards (`UI-TARS` is archived).
- **Option 4 — Unified two-lane architecture (chosen):** Lockfile-pinned `$0` `Playwright` for public commercial Web PR CI plus optional manual/local `Midscene`, and single-session Playwright-driven AVD Web Client (`@midscene/web/playwright`) from the Tier-2 Driver VM with Option B Azure OpenAI (Entra ID + Private Endpoint) as Phase 2 default — deferring native `msrdc.exe` (+ `MsRdpEx` MIT) to Phase 2b, Option A dedicated GPU VLM VM to air-gapped/`ussec`–`usnat`, and `NOCA` `v0.0.2` to Phase 3.

## Decision Outcome

Chosen option: "Two-lane OSS CUA UAT with Playwright for Web, driver-VM Midscene over the AVD Web Client for Phase 2 canary UAT, and Option B Entra+PE VLM default".

<!-- more -->

Why: Permissive upstreams cover core actuation and assertions, so `avd-ops` builds only thin contract-adapter, egress-pinning, Entra-proxy, and allowlist-redaction glue while keeping session hosts clean, public PR CI at `$0`, and VLM traffic inside the adopter trust boundary.

1. **Lane 1 — Web & Portal UAT (`avd-ops`; Workbench owned by `avd-swarm`):** Run lockfile-pinned `microsoft/playwright` (`Apache-2.0`, `npm ci --ignore-scripts`, cached Chromium-only, hardened Actions permissions/SHAs, zero OIDC) in **public commercial GitHub Actions** PR CI at `$0` with zero LLM keys or calls. Private companion repos follow [Decision 0026](0026-github-free-limits-and-near-zero-azure-hosting.md) caps (2,000 min/month, 500 MB storage, no Environment required reviewers on Free), and air-gapped `ussec`/`usnat` Playwright requires Phase 3 offline browser staging. Use `playwright-cli` (`CLI+SKILLS`, [Decision 0079](0079-evidence-and-swarm-learn-skills.md)) or `playwright-mcp` for local authoring, and keep `web-infra-dev/midscene` (`MIT`) visual checks strictly opt-in outside PR CI.
2. **Lane 2 — AVD Canary UAT (`avd-benchmark` Slot 3, proposed amendment to [Decision 0060](0060-windows-user-digital-twin-workload-track.md)):** Keep `GHOSTS` (Slot 1) for multi-session load and `FlaUI` (`net48`, Slot 2) for deterministic fallback. In **Phase 2**, run `@midscene/web/playwright` externally on the Tier-2 Driver VM ([Decision 0066](0066-avd-benchmark-sandbox-runner-and-fleet-kit.md)) driving the **AVD Web Client** (locked Chromium viewport, `deviceScaleFactor: 1`) against **1 single canary session** in a dedicated `maxSessionLimit: 1` pool (`GHOSTS` not installed; zero CUA/Node binaries on SUT). Defer native **`msrdc.exe` + `Devolutions/MsRdpEx` (`MIT`)** to **Phase 2b** behind a Per-Monitor-V2 DPI + Smart-Sizing/letterbox calibration fixture and `HWND`/`process_generation` pinning. Gate optional Phase 3 BYO `NVIDIA/NOCA` `computer_controller` (`v0.0.2`, `2026-12-23`, `:8000` over HTTPS + mTLS/token auth + loopback/Driver-only NSG) on closing its open `browser-use-sdk`/`PyMsgBox` notice item and passing RDP qualification; narrow `microsoft/UFO` (`UFO²`, `MIT`) to Office WinCOM with the Session 0 COM hang caveat; keep `trycua/cua` (`MIT` root `LICENSE.md`) watched pending per-subpackage license audit and RDP qualification.
3. **Trust-boundary VLM & strict egress pin (extends [Decision 0080](0080-adopter-azure-github-only-boundary.md) with local/in-VNet air-gap VLM parity):** Set **Option B** (single pinned Azure AI Foundry / Azure OpenAI resource in a pinned region via Microsoft Entra ID + Private Endpoint + in-memory Bearer token proxy, PAYG vision tokens under `maxVlmUsd`, zero PTU) as the Phase 2 Commercial default. Keep **Option A** (single pinned operator local GPU or dedicated ephemeral GPU VLM VM — never overloading `infra/sidecar-vm/` or `infra/driver-vm/`) as the deferred `ussec`/`usnat` / zero-API-billing alternative with offline weight staging. Back pre-flight validation with runtime `defaultOutboundAccess: false` + NSG rules, denying wildcard suffixes, broad RFC1918 ranges, redirects, proxy env vars, IMDS, mapped IPv6, and runtime weight pulls.
4. **Hardened canary, pre-inference separation & crash-safe purge ([Decision 0022](0022-cua-external-executor-plumbing.md)):** Apply `cua-executor-spec.md` §3–§4 canary isolation (disabled redirection, default-deny guest NSG, CA-blocked mailbox-less zero-role test user, SHA-pinned YAML journeys with zero JS eval). Playwright completes Entra/Web Client sign-in over DOM on paused, uncaptured frames; mid-run DOM re-auth redirects abort deterministically, while pixel-only `<canvas>` re-auth detection is explicitly best-effort unless paired with `NOCA`/`FlaUI`. An allowlist-first projector strips `query`/VLM/error prose, splits `rawArtifactSha256` from `redactedArtifactSha256`, and runs Job Object/`D_fire` purge (caches, profiles, dumps, boot diagnostics off) before `Test-AvdBenchmarkResult`.
5. **Additive contract mapping under [Decision 0059](0059-formal-validation-mathematics-and-reproducibility.md) v2 freeze:** Lane 1 emits repo-local Playwright JSON/JUnit. Because `benchmark-result.schema.json` uses `additionalProperties: false` under the v2 freeze, Phase 2 emits `uat-canary` evidence under `euc-benchmark-run/v2` and keeps any `C25 /v3` schema draft out of published v2 contracts until Stage 2.5 lockstep `PINS.json` rollout. Exclude `uat-canary` from both `multisession-density` **and `host-logon-storm`**; mark `N=1` records non-inferential; scope `censoredLowerBound` strictly to a named `stepLatencyMs` sample; and export redacted step indexes/verdicts plus VLM token/budget fields. `avd-swarm` triggers emit `C10` `executor-evidence` under `C9` approval, requester entitlement checks, and `<= 15 s` fail-closed kill-switch polling (`halt-actions`, `halt-agents`, `halt-all`).
6. **Phased spend-gated rollout:** Phase 1 runs at `$0` (public commercial PR CI, manual `Midscene` template, offline egress validator/Entra proxy/redactor, unpublished `C25 /v3` draft). Phase 2 requires `go batch <id> $<total>` with complete `batchWrittenCostEstimate`, bound single-use `approval.json`, real rendered re-auth abort, negative-control journey, repeat consistency check, Log Analytics 15-min flush, `inventoryOutcome: "clean"`, and `T+3d` reconciliation. Phase 2b gates native `msrdc.exe`. Phase 3 proceeds under the active [Decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) closed-loop / `T1` FederalAVD gate.

### Consequences

- Good, because one lockfile-pinned MIT/Apache-2.0 stack (`Playwright` + `@midscene/web/playwright`) spans Web and Phase 2 AVD Web Client canary UAT with zero session-host bloat and `$0` public PR CI.
- Good, because `GHOSTS` multi-session load stays unpolluted, and single-target egress pinning, Entra+PE Option B defaults, hardened canary isolation, and allowlist-first redaction protect credentials and sovereign boundaries.
- Good, because honoring the `ADR 0059` v2 freeze prevents premature cross-repo `C25` schema breakage while a live Phase 2 spike proves measurement validity.
- Bad, because Lane 2 introduces variable and standing cloud meters — Option B vision/text tokens, content-filter charges, Private Endpoint hourly/per-GB processing, Private DNS Zones, and Log Analytics ingestion (or deferred Option A dedicated GPU VLM VM, disks, and model-cache storage) — plus `N=1` runs are non-inferential.
- Bad, because Web Client runs over TCP/WebSocket (deferring native `msrdc.exe` Shortpath/multi-mon checks to Phase 2b), `<canvas>` pixel-only re-auth detection is best-effort without `NOCA`/`FlaUI`, and Stage 2.5 `C25 /v3` promotion requires lockstep `PINS.json` updates across four repos.

## More Information

Full architecture, egress pinning, cost meters, phased rollout, and verified prior-art sources for the two-lane OSS CUA UAT track.

<!-- more -->

- Full technical specification: [docs/oss-cua-uat-spec.md](../../oss-cua-uat-spec.md).
- Verified prior-art and license catalog (`status: partial`): [oss-cua-uat-prior-art.md](../sources/oss-cua-uat-prior-art.md).
- Proposed amendments declared here:
  - Amends [Decision 0045](0045-noca-external-cua-executor-prior-art.md) (tracks `NVIDIA/NOCA` `v0.0.2` published `2026-12-23` while keeping notice closure and RDP/mixed-DPI qualification mandatory prior to Phase 3 reuse).
  - Amends [Decision 0060](0060-windows-user-digital-twin-workload-track.md) (upgrades Slot 3 primary from in-guest `UFO²` to Tier-2 Driver VM `@midscene/web/playwright` over the AVD Web Client, with native `msrdc.exe` in Phase 2b; follow-up sync owed for `user-digital-twin-spec.md` §2 `trycua/cua` root license and §7 Session 0 Office COM hang / `terminator` status).
- Extends [Decision 0080](0080-adopter-azure-github-only-boundary.md) with local/in-VNet air-gap VLM parity.
- Related specifications: [cua-executor-spec.md](../../cua-executor-spec.md), [user-digital-twin-spec.md](../../user-digital-twin-spec.md), and [rpa-workload-spec.md](../../rpa-workload-spec.md).
- Related decisions: [0003](0003-the-family-ends-at-its-contracts.md), [0022](0022-cua-external-executor-plumbing.md), [0026](0026-github-free-limits-and-near-zero-azure-hosting.md), [0033](0033-open-source-rpa-workload-engine.md), [0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md), [0059](0059-formal-validation-mathematics-and-reproducibility.md), [0066](0066-avd-benchmark-sandbox-runner-and-fleet-kit.md), and [0079](0079-evidence-and-swarm-learn-skills.md).
