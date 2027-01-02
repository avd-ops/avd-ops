# Technical Specification: Two-Lane OSS CUA Architecture for Web and AVD Canary UAT

Status: proposed (`2026-12-29`; architecture spec for [Decision 0081](knowledge/decisions/0081-oss-cua-for-uat-architecture.md)).

> Community research project. Use at your own risk. No warranty. Built on personal time for research and learning; not affiliated with, endorsed by, or supported by the author's employer or Microsoft. Test in a dedicated lab subscription and tenant first. Third-party product names appear for neutral technical identification only ([Decision 0036](knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md)).

This specification defines a unified, two-lane open-source Computer-Use Agent (CUA) architecture for **User Acceptance Testing (UAT)** across [`avd-ops`](knowledge/getting-started/README.md) static web surfaces and [`avd-benchmark`](knowledge/repos/avd-benchmark.md) AVD desktop canary sessions (with AVD Workbench UAT owned by [`avd-swarm`](knowledge/repos/avd-swarm.md)). It extends the family's existing contract-only external-executor boundary ([Decision 0022](knowledge/decisions/0022-cua-external-executor-plumbing.md), [cua-executor-spec.md](cua-executor-spec.md)), proposes an amendment to Slot 3 of the Windows User Digital Twin ([Decision 0060](knowledge/decisions/0060-windows-user-digital-twin-workload-track.md), [user-digital-twin-spec.md](user-digital-twin-spec.md)), aligns with the Tier-2 sandbox runner ([Decision 0066](knowledge/decisions/0066-avd-benchmark-sandbox-runner-and-fleet-kit.md)), and extends [Decision 0080](knowledge/decisions/0080-adopter-azure-github-only-boundary.md) with local/in-VNet air-gap VLM parity.

---

## 1. Purpose, Scope, and Relationship to `GHOSTS`, `FlaUI`, and `cua-executor-spec.md`

Multi-session load testing, deterministic regression testing, and assertion-driven Canary UAT answer three distinct engineering questions and stay separated across distinct slots:

| Surface / Slot | Tool | Core Question | Scale & LLM Cost | Guest Footprint |
| :--- | :--- | :--- | :--- | :--- |
| **Slot 1 (Load & Soak — unchanged)** | [`cmu-sei/GHOSTS`](https://github.com/cmu-sei/GHOSTS) (`v9.9.2`, `5f630d870c1759727d8d20e44ecc7d0e34e9236c`, MIT, [ADR 0060](knowledge/decisions/0060-windows-user-digital-twin-workload-track.md)) | How does the host pool / FSLogix share hold up under 10–50 concurrent users? | 10–50 sessions, `$0` LLM, deterministic | Self-contained `.NET 11` inside every SUT session host |
| **Slot 2 (Deterministic Micro-UI — unchanged)** | [`FlaUI/FlaUI`](https://github.com/FlaUI/FlaUI) (`net48`, `fd7cc64ab01908a0ae4cc7d05e704caa34f98d16`, MIT, [ADR 0033](knowledge/decisions/0033-open-source-rpa-workload-engine.md)) | Did UI Automation step latency or a fixture workflow regress? | Bounded worker sessions, `$0` LLM | Minimal `.NET Framework 4.8` worker |
| **Lane 1 — Web & Portal UAT (new)** | [`microsoft/playwright`](https://github.com/microsoft/playwright) (`Apache-2.0`) + `playwright-cli` / `playwright-mcp` (`Apache-2.0`) + optional manual [`web-infra-dev/midscene`](https://github.com/web-infra-dev/midscene) (`MIT`) | Do `avd-ops` static routes (`/`, `/deploy/`, `/linecheck/`, `/customizer/`, docs smoke) pass end-to-end? AVD Workbench UAT is owned by `avd-swarm`. | PR CI runs `$0` zero-LLM accessibility-tree Playwright on public commercial GitHub Actions ([ADR 0026](knowledge/decisions/0026-github-free-limits-and-near-zero-azure-hosting.md) covers private-repo caps); visual Midscene is manual/local/lab-only | None (CI runner or operator host) |
| **Lane 2 — Slot 3 AVD Desktop & Remote-RDP Canary UAT (proposed ADR 0060 amendment)** | **Phase 2 primary:** Playwright-driven AVD Web Client (`@midscene/web/playwright`, MIT, locked Chromium viewport) from the Tier-2 Driver VM. **Phase 2b (deferred):** native `msrdc.exe` + [`Devolutions/MsRdpEx`](https://github.com/Devolutions/MsRdpEx) (MIT). **Phase 3 optional BYO UIA:** [`NVIDIA/NOCA`](https://github.com/NVIDIA/NOCA) `computer_controller` (`v0.0.2`, Apache-2.0, `:8000`). **Narrowed ref:** [`microsoft/UFO`](https://github.com/microsoft/UFO) (`UFO²`, MIT, Office WinCOM only). | Did a golden image, WDOT profile, Intune policy, or LOB app update break a real user journey visually or functionally? | **1 single canary session only** (`GHOSTS` not installed; never multi-session load); Phase 2 uses Option B Azure OpenAI / AI Foundry (Entra ID + Private Endpoint, PAYG vision tokens under `maxVlmUsd`) | **Zero** on SUT for primary Tier-2 Driver VM lane (Phase 2 & 2b); single canary guest only for optional BYO `NOCA` / `UFO²` |

**Relationship to [cua-executor-spec.md](cua-executor-spec.md):** `cua-executor-spec.md` governs *mutating operational tasks* proposed via `avd-swarm` `C9` when no API exists (API-first invariant). This specification governs *bounded UAT verification* of web portals and single-session AVD canary desktops. Whenever `avd-swarm` triggers a post-change Canary UAT check, it reuses the exact same `C9` human approval, per-requester entitlement checks, layered kill switch (`halt-actions`, `halt-agents`, `halt-all`), and `C10` `executor-evidence` envelope.

---

## 2. Non-Negotiable Invariants

1. **Deterministic-first floor and public commercial `$0` PR CI.** Accessibility-tree `Playwright` (Web) executes at `$0` with zero LLM calls on **public commercial GitHub Actions**; private companion repositories remain subject to [Decision 0026](knowledge/decisions/0026-github-free-limits-and-near-zero-azure-hosting.md) limits (2,000 Actions min/month, 500 MB artifact/package storage, and no GitHub Environment required reviewers on Free plans). Air-gapped `ussec`/`usnat` deterministic Playwright runs require pre-staged offline browser bundles (Phase 3 gate), while `FlaUI` / `GHOSTS` remain the `$0` offline desktop floor. GitHub Actions PR CI **never** stores LLM API keys or invokes paid model calls; visual `Midscene` steps run strictly in manual, local, or spend-gated lab contexts.
2. **Never LLM-per-step for multi-session load ([ADR 0060](knowledge/decisions/0060-windows-user-digital-twin-workload-track.md)).** Vision- or LLM-driven CUA steps run strictly on **1 single canary session** in a dedicated `maxSessionLimit: 1` host pool where `GHOSTS` is **not installed**, and are never emitted into `multisession-density` or `host-logon-storm` corpus series. Runs abort fail-closed if a second session is present.
3. **Extending [Decision 0080](knowledge/decisions/0080-adopter-azure-github-only-boundary.md) with local/in-VNet air-gap VLM parity.** Visual CUA inference routes strictly to either:
   - **Option B (Phase 2 Commercial default):** A **single pinned Azure AI Foundry / Azure OpenAI resource** in a pinned region, authenticated via **Microsoft Entra ID** over a **Private Endpoint** (pay-as-you-go vision tokens under `maxVlmUsd`, zero PTU, zero static API keys), or
   - **Option A (deferred air-gapped `ussec`/`usnat` / zero-API-billing option):** A **single pinned local or in-VNet self-hosted OpenAI-compatible VLM** running on an operator local GPU or an **optional dedicated ephemeral GPU VLM VM** (never co-located on `infra/sidecar-vm/` or `infra/driver-vm/`).
   External third-party SaaS model endpoints, wildcard Azure suffixes, broad RFC1918 ranges, redirects, and unpinned IPs are blocked fail-closed (Section 6.1).
4. **Pre-inference credential separation ([ADR 0022](knowledge/decisions/0022-cua-external-executor-plumbing.md)).** Deterministic Tier-2 driver logic performs AVD and Entra sign-in (and any MFA handling) using Key Vault ephemeral batch test accounts on **paused, uncaptured frames** before any VLM or `Midscene` agent attaches. In Phase 2, Playwright handles Entra ID and AVD Web Client sign-in over DOM prior to attaching `@midscene/web/playwright` to the post-logon desktop canvas.
5. **Allowlist-first export, split hashes, and crash-safe lab purge.** Raw desktop screenshots, HTML replay bundles (`midscene_run/`), browser traces, browser profiles, AVD Web Client tokens, RDP bitmap caches, clipboard contents, crash dumps, VLM caches, and raw UIA/DOM/query text stay strictly inside the lab boundary. Before teardown, an **allowlist-first projector** strips all free text (`Midscene` `query` outputs, VLM reasoning, step descriptions, assert/error prose, stack traces) and emits only counts, timings, closed failure codes, redacted step indexes/verdicts, and numeric token/cost metrics. `rawArtifactSha256` (canonical pre-redaction lab manifest hashed before purge) is kept distinct from `redactedArtifactSha256` (canonical self-excluding digest of the exported JSON summary). Cleanup executes via out-of-process Job Object / `D_fire` teardown (even on crash/`SIGKILL`) before `Test-AvdBenchmarkResult` fail-closed leak scanning approves off-host export.
6. **Zero session-host bloat on the primary Tier-2 Driver VM lane.** Primary Lane 2 execution (Phase 2 Playwright AVD Web Client and Phase 2b native `msrdc.exe`) runs exclusively on the isolated Tier-2 Windows Driver VM ([ADR 0066](knowledge/decisions/0066-avd-benchmark-sandbox-runner-and-fleet-kit.md)). AVD SUT session hosts receive zero Node.js, Python, or CUA agent binaries.
7. **Contract-only production coupling ([ADR 0003](knowledge/decisions/0003-the-family-ends-at-its-contracts.md)).** Production, adopter Cloud Shell tooling, and core family scripts depend on, vendor, or bundle **zero** external CUA runtimes. Automated Lane 1 testing uses `@playwright/test` strictly as a lockfile-pinned CI `devDependency` (`npm ci --ignore-scripts`), and optional Lane 1/2 visual runs import `@midscene/web/playwright` strictly via external opt-in configuration outside Cloud Shell and PR CI.

---

## 3. Prior Art, Pins, and Thin-Glue Breakdown

Checked `2026-12-29` across `org:microsoft`, `org:NVIDIA`, `org:trycua`, `org:web-infra-dev`, `org:Devolutions`, `org:mediar-ai`, `org:browser-use`, `org:browserbase`, `org:simular-ai`, `org:bytedance`, `org:Skyvern-AI`, and Microsoft Learn (`Windows 365 for Agents`, `Playwright Workspaces`). Where GitHub commit timestamps cross midnight UTC (`2026-12-30 UTC`), that is noted explicitly relative to the `2026-12-29` local review date. Surface scope: **OSS CUA for Web/Portal and Windows/AVD Desktop/RDP UAT**. Full catalog and exclusions are recorded in [oss-cua-uat-prior-art.md](knowledge/sources/oss-cua-uat-prior-art.md) (`status: partial`).

| Source / Repo | License (file/API verified) | Pinned Ref / Date (UTC noted) | Verdict | Impact on Design |
| :--- | :--- | :--- | :--- | :--- |
| `microsoft/playwright` | Apache-2.0 | `0b42939eb4c6c2a6920eebefa130c29e52f411a2` (`2026-12-29`) / Node 20+ | Adopt (Lane 1 devDep) | Deterministic `$0` accessibility-tree browser UAT for public commercial PR CI; drives AVD Web Client in Phase 2 |
| `microsoft/playwright-mcp` | Apache-2.0 (`LICENSE`) | `75f4181ec2bb2517c8483f28540f4d7805a589e8` (`2026-12-28`) | Adopt (local authoring) | Local MCP authoring/inspection only; zero runtime bundling |
| `microsoft/playwright-cli` | Apache-2.0 (`LICENSE`) | `030f1f2d2e9462631507ec8a4957d79d5f9ae5c5` (`2026-12-29`) | Adopt (local authoring) | Token-efficient `CLI+SKILLS` authoring aligned with [ADR 0091](knowledge/decisions/0091-evidence-and-swarm-learn-skills.md) |
| `web-infra-dev/midscene` | MIT (`LICENSE`) | `600c58b12d6159e41642f840d03c447331be0838` (checked `2026-12-29`; commit `2026-12-30 UTC`) | Adopt via external opt-in config | Unified YAML/JS `act`/`tap`/`waitFor`/`assert`/`query`, `@midscene/web/playwright` plugin, reverse-order cleanup, `summary.json`, BYO OpenAI-compatible VLM (npm lockfile audit required in Phase 1) |
| `Devolutions/MsRdpEx` | MIT (`LICENSE`) | `c487c4d44e2f2001adf9009880dc91a55fc04ee7` (`references/msrdpex.yaml` in `avd-assess`) | Phase 2b native ref only | Deferred native `msrdc.exe` instrumentation behind Per-Monitor-V2 DPI + Smart-Sizing/letterbox calibration fixture |
| `NVIDIA/NOCA` (`computer_controller` only) | Apache-2.0 | `v0.0.2`, `0807956d52a0da2664259973ceb5d1e9122dd00f` (published `2026-12-23`) | Deferred Phase 3 BYO / Borrow Pattern | Strongest Windows target controller (`IsPassword` fail-closed redaction, Per-Monitor-V2 DPI, `SendInput` cleanup ledger); blocked from Phase 3 reuse until open `browser-use-sdk 3.15.0` / `PyMsgBox 2.0.1` notice item closes and RDP qualification passes |
| `trycua/cua` (`Cua Driver` + `Cua Bench`) | MIT (root `LICENSE.md` verified `2026-12-29`; subpackage audit pending) | `54b84ea064553398976e76751c80341ae617c932` (checked `2026-12-29`; commit `2026-12-30 UTC`) | Watch / Interop | Standalone native GUI+browser MCP driver; pending per-subpackage license audit and Windows RDP/mixed-DPI qualification; ignore paid Cua Cloud SaaS |
| `microsoft/UFO` (`UFO²` `v3.0.10`) | MIT (`LICENSE`) | `e2a03126241c696fdaf9a669a271ca3fca6d9916` (`2026-10-30`) | Narrowed Ref (Office WinCOM only) | Prior Slot 3 pin; strip `CommandLineExecutor` and `gradio.live`; no `IsPassword` redaction; Session 0 COM hang caveat ([user-digital-twin-spec.md](user-digital-twin-spec.md) §7); exclude `UFO³` Galaxy |
| `microsoft/magentic-ui` | MIT | Checked `2026-12-29` (latest push `2026-12-23`) | Borrow Pattern / Watch | HITL oversight reference for small-model browser agents; informs Lane 2 target allowlisting/confirmation rules |
| `mediar-ai/terminator` | MIT | `73a381c0c1c33eda55f2c0ecb1d918bf5ec7561a` (`2026-06-02`) | Watch (slowing) | Existing Slot 2 Track 2 replay reference; ~6 months without push |
| `browser-use/browser-use` | MIT | Checked `2026-12-29` (latest push `2026-12-28`) | Watch (Web only; notice caveat) | Subject to open `browser-use-sdk 3.15.0` / `PyMsgBox 2.0.1` license-conflict notice surfaced by `NVIDIA/NOCA` `v0.0.2`; do not treat as unencumbered until resolved |
| `browserbase/stagehand` | MIT | Checked `2026-12-29` (latest push `2026-12-24`) | Watch (Web only) | Browser SDK; less UAT-assertion-native than Playwright + Midscene |
| `simular-ai/Agent-S` | Apache-2.0 | Checked `2026-12-29` (commit `2026-12-30 UTC`) | Watch | Research desktop agent loop; lacks YAML UAT runner, RDP hardening, or `IsPassword` redaction |
| `jamesstringer90/appsandbox` | MIT | Checked `2026-12-29` (commit `2026-12-30 UTC`) | Watch (local dev only) | Local Win11 GPU-PV utility; not Azure AVD / Cloud Shell / sovereign labs |
| `Windows 365 for Agents` & `Playwright Workspaces` | Proprietary SaaS | Active Microsoft Learn docs | Optional Paid Interop Only | Excluded from near-zero baseline under Guardrail 5 |
| `bytedance/UI-TARS-desktop` & `UI-TARS` | Apache-2.0 | Archived `2026-10-09` | Exclude (Archived) | Upstream archived; do not adopt |
| `Skyvern-AI/skyvern` | AGPL-3.0 | Checked `2026-12-29` (commit `2026-12-30 UTC`) | Exclude (License) | AGPL-3.0 incompatible with MIT `avd-ops` repositories |

**Component-by-component Build-vs-Adopt breakdown:** Rather than re-implementing browser or VLM actuation, `avd-ops` / `avd-benchmark` adopt upstream execution and build only the family-specific safety and contract boundary:

| Component | Owner | Rationale |
| :--- | :--- | :--- |
| Browser automation, DOM locators, Web Client hosting | Upstream (`microsoft/playwright`, Apache-2.0) | Proven cross-platform engine; lockfile-pinned devDependency |
| Vision grounding, YAML journey DSL, `act`/`waitFor`/`assert`, replay | Upstream (`web-infra-dev/midscene`, MIT) | Active multi-surface assertion engine with BYO OpenAI-compatible VLM |
| In-guest UIA / `IsPassword` / `SendInput` ledger (Phase 3 optional) | Upstream (`NVIDIA/NOCA` `computer_controller`, Apache-2.0) | Reused only after open notice closure and RDP qualification |
| Single-target VLM egress validator + runtime NSG/env scrubbing | Build (`avd-benchmark`) | Family-specific fail-closed allowlist and redirect/IMDS/weight-pull denies |
| In-memory Entra Bearer token proxy | Build (`avd-benchmark`) | Bridges MI Entra tokens to OpenAI-compatible `Midscene` without static keys |
| Pre-auth handoff, DOM re-auth interceptor, desktop-ready sentinel | Build (`avd-benchmark`) | Enforces paused-frame credential separation before VLM attachment |
| Allowlist-first `summary.json` projector, split hashes, `D_fire` purge | Build (`avd-benchmark`) | Strips `query`/VLM/error prose prior to `Test-AvdBenchmarkResult` |
| `C9`/`C10` approval, entitlement check, kill-switch poll & `C25` mapping | Build (`avd-swarm` / `avd-benchmark` / `avd-assess`) | Preserves contract-only family governance and spend gating |

**Freshness delta vs. [ADR 0045](knowledge/decisions/0045-noca-external-cua-executor-prior-art.md):** `NVIDIA/NOCA` advanced from `v0.0.1` (`2026-12-18`, `c0b61d3`) to `v0.0.2` (`2026-12-23`, `0807956d52a0da2664259973ceb5d1e9122dd00f`), publishing signed controller manifests, container digest references, and SPDX SBOMs while leaving one open item in `OPEN_SOURCE_CHECKLIST.md` (`browser-use-sdk 3.15.0` permission/copyright notice and `PyMsgBox 2.0.1` license conflict).

---

## 4. Lane 1 Architecture — Web & Portal UAT (`avd-ops`; Workbench owned by `avd-swarm`)

Lane 1 validates static and interactive web surfaces without introducing LLM cost or external API dependencies into pull-request CI. **AVD Workbench UAT is owned explicitly by `avd-swarm`**; `avd-ops` Lane 1 covers only `avd-ops` static routes.

1. **PR CI deterministic suite (`$0` public commercial GitHub Actions, required):**
   - Runs lockfile-pinned `@playwright/test` (`npm ci --ignore-scripts` and the local `./node_modules/.bin/playwright test` binary — never unpinned `npx playwright test`) against a local static preview server for `/`, `/deploy/`, `/linecheck/`, `/customizer/`, and docs navigation smoke checks.
   - **GitHub Actions hardening:** `permissions: { contents: read }`, `persist-credentials: false`, zero `id-token`/OIDC, no `pull_request_target`, 40-char SHA-pinned actions, **cached Chromium-only** install, and traces/screenshots disabled by default (or failure-only strictly offline and redacted, never uploaded containing sensitive state).
   - **Private-repo limits ([ADR 0026](knowledge/decisions/0026-github-free-limits-and-near-zero-azure-hosting.md)):** Private Free repos remain bounded by 2,000 Actions min/month and 500 MB artifact/package storage.
   - **Separate install vs. runtime egress:** The CI browser-binary install/cache step is distinct from the runtime page-under-test outbound-request assertion, which verifies zero unexpected outbound third-party requests from the served pages themselves (reinforcing [ADR 0080](knowledge/decisions/0080-adopter-azure-github-only-boundary.md)).
   - Locates elements strictly by semantic role, label, and accessibility tree; verifies strict CSP headers (zero inline-script/style console errors) and deterministic paste-back script generation checks.
   - Emits repo-local Playwright JSON/JUnit artifacts only (zero `avd-assess` schema churn).
2. **Authoring & exploratory assistance (`CLI+SKILLS`):**
   - Developers and coding agents use `microsoft/playwright-cli` (`CLI+SKILLS` pattern aligned with [ADR 0091](knowledge/decisions/0091-evidence-and-swarm-learn-skills.md)) or `microsoft/playwright-mcp` locally during test authoring.
3. **Optional visual / natural-language assertions (manual, local, or lab-only):**
   - Integrates `PlaywrightAgent` from `@midscene/web/playwright` (`web-infra-dev/midscene`, MIT, audited lockfile) into an **opt-in**, separate test config (`playwright.visual.config.*`) that is **never** invoked by PR CI.
   - Runs strictly against a trust-boundary VLM (Section 6.1) to check visual layout, rendered charts, or cross-browser anomalies DOM assertions miss.

---

## 5. Lane 2 Architecture — AVD Desktop & Remote-RDP Canary UAT (`avd-benchmark` Slot 3)

Lane 2 executes **one single interactive canary session** in a dedicated `maxSessionLimit: 1` host pool (with dedicated assignment filter and `GHOSTS` **not installed**; fail-closed abort if a second session exists) to verify post-image, WDOT, Intune, or LOB application readiness.

### 5.1 Phase 2 Primary Path — Playwright-Driven AVD Web Client (`@midscene/web/playwright`) + Option B VLM

Phase 2 pins **Playwright-driven AVD Web Client** (`@midscene/web/playwright`, locked Chromium viewport with `deviceScaleFactor: 1`) on the Tier-2 Windows Driver VM, paired with **Option B (Azure OpenAI / AI Foundry via Microsoft Entra ID + Private Endpoint)**. This eliminates mixed-DPI/letterbox drift, avoids hooking `msrdc.exe` in Phase 2, reuses the Lane 1 adapter, and avoids dedicated GPU VM quota/startup overhead.

```text
+-----------------------------------+    HTTPS / WSS (AVD Web Client)     +----------------------------+
| Tier-2 Windows Driver VM          | ----------------------------------> | Single Canary AVD Host     |
| (ADR 0066, ephemeral, single-AZ)  |                                     | (maxSessionLimit: 1 pool,  |
|                                   | 1. Playwright DOM auth (paused)     |  GHOSTS NOT installed,     |
| - Playwright Chromium (locked     | 2. Post-logon <canvas> sentinel     |  zero CUA/Node binaries)   |
|   viewport, deviceScaleFactor: 1) | 3. @midscene/web/playwright runs    |                            |
| - In-memory Entra Bearer proxy    |    SHA-pinned YAML journey          | - Hardened canary profile  |
| - Scrubbed env + egress pin       | 4. Job Object / D_fire cleanup      |   (ADR 0022 / cua-exec §3) |
| - Allowlist projector + hash      | <---------------------------------- | - NSG default-deny egress  |
+-----------------------------------+                                     +----------------------------+
              |
              | HTTPS (single pinned PE IP + exact FQDN ONLY; defaultOutboundAccess: false)
              v
+-------------------------------------------------------------------+
| Trust-Boundary VLM Endpoint                                       |
|  - Option B (Phase 2 Commercial default): Single pinned Azure     |
|    OpenAI / AI Foundry resource (Entra ID + Private Endpoint,     |
|    pinned region, PAYG vision tokens under maxVlmUsd, zero PTU)   |
|  - Option A (Deferred air-gapped ussec/usnat): Dedicated          |
|    ephemeral GPU VLM VM or operator local GPU (never sidecar-vm   |
|    or driver-vm) with pre-staged offline weight bundle            |
+-------------------------------------------------------------------+
```

Execution lifecycle and Phase 2 hard requirements:

1. **Canary isolation & principal hardening ([ADR 0022](knowledge/decisions/0022-cua-external-executor-plumbing.md), [cua-executor-spec.md](cua-executor-spec.md) §3–§4):** Disable RDP drive, clipboard, printer, COM, and USB redirection; apply guest NSG default-deny; block `Win+R`, PowerShell, F12 DevTools, `file://`, IMDS (`169.254.169.254`) from the untrusted canary session (while preserving required Azure WireServer `168.63.129.16` traffic for VM agent, fabric health, and Azure VNet / Private DNS resolution), RFC1918 lateral access, file explorer, browser address bar, and consent prompts. Use a **CA-blocked, mailbox-less, app-scoped canary test user** with zero Entra/RBAC/PIM roles and zero Graph write permissions.
2. **Deterministic DOM pre-auth (no VLM attached):** Playwright reads the ephemeral batch test account from Key Vault and completes Entra ID / AVD Web Client sign-in over DOM on **paused, uncaptured frames** inside a scrubbed process environment (`OPENAI_BASE_URL` / `OPENAI_API_KEY` cleared).
3. **Post-logon handoff & re-auth sentinel limits:** Only after Playwright confirms the post-logon desktop `<canvas>` is rendered (and no DOM auth/MFA prompt remains) does `@midscene/web/playwright` attach. Mid-run Entra/Web Client re-auth redirects abort deterministically via Playwright URL/DOM interceptors (never VLM). **In-desktop pixel-only re-auth modals rendered inside the `<canvas>` are explicitly best-effort** without an in-guest agent; any journey where in-desktop re-auth dialogs can appear **must** pair with optional BYO `NOCA` (`IsPassword`) or `FlaUI` fallback.
4. **Bounded, SHA-pinned YAML journey execution:** Journeys load strictly from schema-validated, SHA-pinned repository refs defining an **allowed process/window/origin allowlist** — never PRs, issues, or LLM planner prose — with **arbitrary JS evaluation disabled**. Enforce hard numeric ceilings before every step:
   - `maxSteps`: `25` (default Phase 2 canary ceiling; configurable per journey manifest)
   - `maxRetries`: `1` for idempotent waits/assertions; **`maxRetries = 0`** on non-idempotent UI actions (`act`/`tap`)
   - `maxVlmCalls`: `40`
   - `wallClockCeilingSec`: `600` (10 min active journey cap)
   - Screenshot resolution/downscale cap: `1280x720` (`deviceScaleFactor: 1`)
   - `maxVlmUsd`: explicit dollar cap for Option B (`$1.00` default for a single Phase 2 canary spike)
5. **Allowlist-first projection, split hashes & crash-safe teardown:**
   - Capture canonical pre-redaction lab manifest hash (`rawArtifactSha256`) off-host before purging.
   - Run an **allowlist-first projector** over `summary.json` that drops `query` outputs, VLM thoughts, step descriptions, assert/error prose, and stack traces, exporting only numeric counts, timings, closed failure codes, redacted step index + verdict array, model/DPI metadata, and token/cost totals.
   - Compute `redactedArtifactSha256` canonically (self-excluding digest field or detached envelope hash), verify off-host delivery, and pass fail-closed `Test-AvdBenchmarkResult` scanning (Section 7).
   - Run out-of-process **Job Object / `D_fire`** cleanup (surviving crashes/`SIGKILL`) to purge `midscene_run/`, screenshots, HTML replays, browser profiles, AVD Web Client tokens, `%LOCALAPPDATA%\Microsoft\Terminal Server Client\Cache`, clipboard, OS/browser temp files, crash dumps, and VLM caches. Use an ephemeral OS disk with **boot diagnostics off**. If `ADR 0066` preserve-and-alert retention triggers on export failure, purge lab caches before retaining or enforce a strict TTL cap on the preserved OS disk.
   - Before deleting the Log Analytics workspace, run the **15-minute flush wait** and verify `dailyQuotaGb` cap status (`sandbox-runner-kit-spec.md` §3.5 Step D.3).

### 5.2 Phase 2b (Deferred) — Native `msrdc.exe` + `Devolutions/MsRdpEx` (MIT)

Native `msrdc.exe` testing (for RDP Shortpath/UDP, multi-monitor, or device-redirection checks) is deferred to **Phase 2b** behind:

- Naming the exact `Midscene` Windows desktop capture/input adapter driving `msrdc.exe` (distinct from `@midscene/web/playwright`),
- Supplying a **Per-Monitor-V2 DPI + Smart-Sizing / letterbox coordinate calibration fixture** (blocking native `uat-canary` emission until it passes),
- Pinning `Devolutions/MsRdpEx` (`MIT`, `c487c4d44e2f2001adf9009880dc91a55fc04ee7`) with security review and binary SHA-256 verification before running inside the credential-handling `msrdc.exe` process,
- Enforcing `HWND` + `GetProcessTimes` `process_generation` capture/input pinning, non-admin/kiosk desktop separation on the Driver VM, and immediate abort on focus loss or RDP disconnect, plus an explicit flip-back trigger to the Phase 2 AVD Web Client path.

### 5.3 Option A (Deferred) — Dedicated Ephemeral GPU VLM VM Profile (`ussec`/`usnat` / Zero-API-Billing)

Do **not** overload `infra/sidecar-vm/` (`Standard_B2s`, `customData < 64 KiB`, zero internet/apt) or `infra/driver-vm/` (`C32`-validated SKUs, `S = 0.25 h` startup cap) to co-locate Ollama/vLLM/Foundry Local. Air-gapped `ussec`/`usnat` or zero-API-billing visual UAT requires an optional **dedicated ephemeral GPU VLM VM profile** gated on:

- `Get-AzComputeResourceSku` GPU vCPU quota and zonal availability checks before dispatch,
- Realistic startup budget `S` (or recorded monthly Compute Gallery / ACR / Storage model-cache costs so multi-GB weight pulls never breach `S = 0.25 h`),
- Pre-staged **offline model weight bundles** for `ussec`/`usnat` (zero runtime pulls from Ollama registry or Hugging Face), and
- Snapshot/override pricing plus sovereign Azure OpenAI feature-parity checks (for example, confirming Batch Deployments or vision model SKUs differ in [Azure Government vs. Commercial](https://learn.microsoft.com/azure/ai-foundry/openai/azure-government#azure-openai-features)).

### 5.4 Optional Secondary BYO Path — `NVIDIA/NOCA` `computer_controller` (`v0.0.2`, Phase 3)

Retained strictly for Phase 3 canary journeys requiring **semantic in-guest Windows UIA inspection** or **in-desktop `IsPassword` redaction** where `<canvas>` pixel-only vision is insufficient:

- **Hard prerequisites before Phase 3 enablement** (proposed amendment to [ADR 0045](knowledge/decisions/0045-noca-external-cua-executor-prior-art.md)): (a) upstream closure of the open `browser-use-sdk 3.15.0` / `PyMsgBox 2.0.1` notice item in `OPEN_SOURCE_CHECKLIST.md`, and (b) passing Windows RDP mixed-DPI, lock-screen, and secure-desktop qualification.
- Pin immutable manifest/image digest for `v0.0.2` (`0807956d52a0da2664259973ceb5d1e9122dd00f`, published `2026-12-23`).
- Stage **only** `computer_controller` (`:8000`, `windows_uia` + Win32 `SendInput`, Python 3.12) on the single isolated canary host — omit `terminal_controller` (`:8002`) and `browser_controller` (`:8001`).
- Require **HTTPS** with **mTLS or per-batch token auth** and **loopback or Driver-VM-only NSG restriction** on `:8000` (never bare unauthenticated HTTP).
- Keep the `NOCA` Go/OpenShell CLI outside Cloud Shell and core `avd-ops` tooling.

### 5.5 Narrowed Reference — `microsoft/UFO` (`UFO²`, `v3.0.10`) & Watch List

- **`microsoft/UFO` (`UFO²`):** Retained solely as an optional Office WinCOM canary reference (`WordCOMExecutor`, `ExcelCOMExecutor`, `PowerPointCOMExecutor` FastMCP servers). Strip `CommandLineExecutor`, disable public `gradio.live` OmniParser endpoints, add external credential separation, exclude `UFO³` Galaxy, and note the **Session 0 Office COM (`Word`) hang caveat** documented in [user-digital-twin-spec.md](user-digital-twin-spec.md) §7.
- **`trycua/cua` (`Cua Driver`):** Watched pending per-subpackage license verification (beyond root `LICENSE.md` `MIT` checked `2026-12-29`) and Windows RDP/mixed-DPI qualification. Paid `Cua Cloud` macOS environments remain excluded.
- **Follow-up doc sync:** Update `user-digital-twin-spec.md` §2 (`trycua/cua` root `LICENSE.md` verified) and reconcile `mediar-ai/terminator` status (`ADR 0060` Track 2 lead vs. ~6 months quiet) in a follow-up PR.

---

## 6. Security, Privacy, Egress, RBAC, and Spend Controls

### 6.1 Strict Single-Target VLM Egress Pinning & In-Memory Entra Proxy

Pre-flight URL checks are backed by **runtime enforcement** (`defaultOutboundAccess: false`, Private Endpoint, OS/NSG rules covering Node.js/`Midscene`/`NOCA`, DNS/IP rebinding pin, and scrubbed process environment clearing `OPENAI_BASE_URL`/`OPENAI_API_KEY`):

- **Allow ONLY:**
  - **Option B (Phase 2 default):** One exact operator-pinned Azure AI Foundry / Azure OpenAI **resource FQDN** + tenant-matched Entra audience + **Private Endpoint resource ID and IP** + pinned **Azure region** with documented abuse-monitoring / no-prompt-retention posture. Fail closed on unknown sovereign cloud suffixes.
  - **Option A (deferred air-gapped / local GPU):** One exact loopback URL (`http://127.0.0.1:<port>` or `http://[::1]:<port>`) **or** one exact dedicated GPU VLM VM `https://<pinned-ip>:<port>` with verified TLS SAN.
- **Deny (hard-fail before starting any metered VM AND at runtime):** wildcard suffixes (`*.openai.azure.com`, `*.services.ai.azure.com`), broad RFC1918 ranges, plain HTTP off loopback, URL userinfo (`user:pass@`), **all HTTP redirects** (`_NoRedirectHandler` — prevents Entra Bearer leakage), ambient proxy environment variables (`HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`), IPv4-mapped IPv6 (`::ffff:*`), `0.0.0.0`, link-local (`fe80::/10`), IMDS (`169.254.169.254`), Azure WireServer (`168.63.129.16`, disallowed as a VLM target while remaining distinct for VM-agent/fabric health and DNS outside the VLM allowlist), unpinned IPs, and runtime model-weight pulls (Ollama registry, Hugging Face).
- **In-memory Entra Bearer token proxy:** A local loopback helper on the Driver VM acquires short-lived Managed Identity tokens (`https://cognitiveservices.azure.com/.default` or sovereign equivalent) and injects `Authorization: Bearer <token>` on outbound requests to the single pinned Option B FQDN/IP. Tokens stay strictly in memory and are never written to disk, configs, environment dumps, logs, or `midscene_run/`.

### 6.2 Least-Privilege Identity, RBAC & Re-Auth Bounds

- **Driver VM Managed Identity:** `Key Vault Secrets User` scoped to the **single batch secret/version** + `Cognitive Services OpenAI User` scoped to the **single pinned Azure OpenAI / Foundry resource** (Option B). Zero subscription-wide or resource-group write roles.
- **Ephemeral canary test account:** CA-blocked (no device-code/legacy auth, restricted to test target), mailbox-less, app-scoped, **zero Entra directory roles, zero Azure RBAC/PIM roles, zero Graph write permissions**, assigned strictly to the single canary pool, with explicit TTL/disable and **Key Vault secret purge** on batch teardown.
- **In-VNet local VLM (Option A):** Require bearer/mTLS authentication even inside the private VNet; never bind an unauthenticated OpenAI-compatible port to `0.0.0.0`.
- **Re-auth abort:** Playwright DOM/URL interceptors abort deterministically on mid-run Entra or Web Client re-auth redirects without forwarding frames to the VLM. Pixel-only `<canvas>` re-auth detection is explicitly best-effort; require `NOCA` (`IsPassword`) or `FlaUI` where in-desktop re-auth dialogs can occur.

### 6.3 Prompt-Injection & Visually Spoofed-Pass Defense

Visual desktop content, browser DOM text, and UIA labels are **untrusted data** both at the `avd-swarm` planner boundary and **inside the in-flight `Midscene` loop**:

- Zero raw screenshots, UIA element text, window titles, or desktop prose flow back into `avd-swarm` planner or coordinator context ([cua-executor-spec.md](cua-executor-spec.md) §4).
- Inside the live session, rely on Section 5.1's canary principal/network/redirection sandbox, SHA-pinned YAML journeys (zero JS eval), and target process/window/origin allowlists (drawing on `microsoft/magentic-ui` oversight patterns).
- Because a compromised or buggy UI can render visually spoofed "pass" text to trick a VLM `assert`, Phase 2 requires a **known-broken negative-control journey** (Section 8) and keeps `N=1` canary results non-inferential.

### 6.4 Human Approval, Entitlement Check & Kill Switch (`avd-swarm` Triggers)

Any automated post-change Canary UAT triggered from `avd-swarm` runs as a `C9` `external-executor` plan approved out-of-chat (GitHub Environment required reviewers on public/eligible repos; **interactive local/Cloud Shell approval fallback** on private Free repos per [ADR 0026](knowledge/decisions/0026-github-free-limits-and-near-zero-azure-hosting.md)), enforces [ADR 0022](knowledge/decisions/0022-cua-external-executor-plumbing.md) **per-requester entitlement checks**, and polls `halt-actions`, `halt-agents`, and `halt-all` **at a deterministic cadence (every step boundary / `<= 15 s`) with fail-closed abort if the kill-switch flag is unreachable**.

### 6.5 Complete `batchWrittenCostEstimate`, Single-Use Approval & Ceilings

Every live Lane 2 run requires separate `sutEstimateDigest` and `batchEstimateDigest` records (`ADR 0066`), explicit operator approval (`-SandboxBatchApproval "go batch <id> $<total>"`), and a single-use `approval.json` **cryptographically bound to `batchId`, `endpointDigest`, VM/model SKU, cost ceiling, and expiry** (failing the batch immediately if either compute or VLM spend ceilings are breached).

Required `batchWrittenCostEstimate` meters (per `sandbox-runner-kit-spec.md` §4 fail-closed meter schema plus Option B VLM meters):

- **Runner & supporting meters:** `runnerMaxUsd` (Driver VM + canary SUT host), NAT Gateway, **Private Endpoints** (hourly + per-GB processing), Private DNS Zones, ACR storage and pull transfer, Automation Account overage beyond 500 free min/month, `rg-avdbm-guard` standing storage, Log Analytics ingestion + `0.05 GB/day` cap overrun risk, Key Vault operations, OS/data disks, and **preserve-and-alert standing-disk contingency**.
- **Option B (`azure-entra`) VLM meters:** Vision image input tokens, text input/output tokens, content-filter charges (if applicable in region), and Private Endpoint data processing vs. Azure backbone egress. **PTU (Provisioned Throughput Units) are prohibited** unless separately approved in writing with dedicated cost ceiling.
- **Option A (deferred dedicated GPU VLM VM):** GPU VM hourly rate, OS/data disks, and monthly Compute Gallery/ACR/Storage model-cache charges.

---

## 7. Additive Contract Mapping, `ADR 0059` Freeze & Measurement Validity

Per [Decision 0003](knowledge/decisions/0003-the-family-ends-at-its-contracts.md), this specification adds **no new contract ID** in v1 and reconciles explicitly with the [ADR 0059](knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md) Stage 0 non-breaking v2 freeze (`benchmark-result.schema.json` uses `additionalProperties: false` and closed enums):

| Lane / Producer | Contract Target | Additive Fields / Rules | Separation & Quarantine |
| :--- | :--- | :--- | :--- |
| **Lane 1 Web UAT (`avd-ops`)** | Repo-local Playwright JSON / JUnit report | Standard test pass/fail, duration, CSP/runtime-egress assertions | Stays in CI artifacts; zero `avd-assess` schema churn |
| **Lane 2 AVD Canary UAT (`avd-benchmark`)** | **Phase 2:** emit under existing `euc-benchmark-run/v2` profile conventions (keep Phase 1 `C25 /v3` `uat-canary` draft **out** of published v2 contracts). **Stage 2.5 coordinated `C25 /v3` bump:** formal `uat-canary` / `extensions.uat` schema. | `runner` (`midscene-webclient` \| `midscene-rdp-2b` \| `noca-uia` \| `flaui-fallback`), `experiment.batchId`, `experiment.lifecycleAttestation`, `profile.predicatesSha256`, `endpointDigest`, `allowlistVersion`, `vlmBoundary` (`azure-entra` \| `local-loopback` \| `dedicated-gpu-vnet` \| `none`), `modelId`/digest, quantization, `temperature`/seed, `midsceneVersion`/prompt version, viewport/DPI, `steps` (redacted `[index, verdict, failureCode]` array — zero text), `assertionsTotal`/`Passed`/`Failed`, `vlmInferenceMs` vs `uiStepMs`, `vlmCallsTotal`, `inputTokens`, `outputTokens`, `wallClockSec`, `budgetExceeded`, `stepSuccessRatePct`, `stepTimeoutRatePct`, `egressCheckPassed`, `artifactPurged`, `rawArtifactSha256`, `redactedArtifactSha256`, `inferential: false` (for `N=1`). **`censoredLowerBound`** applies **only** to the named `stepLatencyMs` sample once `n`, `quantileMethod`, and `censoredCount` exist (never flatly to assertion counts). | Strictly quarantined from **both `multisession-density` and `host-logon-storm`** in `corpus.json`; `N=1` canary records are **non-inferential** (ineligible for `agrees`/`disagrees` or `replicated` under `ADR 0059`); `source: estate` stays quarantined offline |
| **Post-change `avd-swarm` UAT triggers** | Existing `C10` `executor-evidence` linked to `C9` plan | Outcome status, scope, timestamps, policy-check verdict, `vlmCallsTotal`, `inputTokens`, `outputTokens`, `wallClockSec`, `budgetExceeded`, `rawArtifactSha256`, `redactedArtifactSha256` | Zero desktop prose forwarded to planner state |

**Fail-closed `Test-AvdBenchmarkResult` leak rules:** Reject exported artifacts containing GUIDs, UPNs/emails, IPv4/IPv6 addresses, UNC paths, tokens/secrets, raw DOM/UIA/`query` text, window titles, or commercial and sovereign storage/Key Vault suffixes (`.core.usgovcloudapi.net`, `.core.microsoft.scloud`, `.core.eaglex.ic.gov`, `.vault.usgovcloudapi.net`, `.vault.microsoft.scloud`, `.vault.eaglex.ic.gov`).

**Lockstep pin coordination:** Keep any Phase 1 `C25 /v3` `uat-canary` draft out of published v2 contracts. Before promoting `C25 /v3` fields in Stage 2.5, update schemas and `PINS.json` in lockstep across `avd-assess`, `avd-benchmark`, `avd-current-state`, and `avd-ops` (following [ADR 0033](knowledge/decisions/0033-open-source-rpa-workload-engine.md) precedent).

---

## 8. Phased Rollout and Verification Matrix

| Phase | Spend Gate | Scope & Deliverables | Proving Check |
| :--- | :--- | :--- | :--- |
| **Phase 1 — Deterministic Web UAT + Offline Guardrails** | `$0` public commercial GitHub Actions / offline ([ADR 0026](knowledge/decisions/0026-github-free-limits-and-near-zero-azure-hosting.md) for private repos) | Lockfile-pinned `@playwright/test` (`npm ci --ignore-scripts` + local binary, cached Chromium-only, hardened Actions permissions/SHAs, zero OIDC) in `avd-ops` (`/`, `/deploy/`, `/linecheck/`, `/customizer/`, docs smoke, CSP + runtime-egress checks); audited opt-in manual visual `Midscene` config template (no PR CI keys); `avd-benchmark` fail-closed VLM egress validator + in-memory Entra proxy unit tests + allowlist-first redactor; **unpublished** `C25 /v3` `uat-canary` draft doc | Local `./node_modules/.bin/playwright test` passes in CI (`$0`, zero unexpected page-egress requests); offline tests reject wildcard/third-party VLM URLs, redirects, proxy env vars, IMDS, weight pulls, and unredacted `query` prose |
| **Phase 2 — Single-Host AVD Web Client Canary Spike (Option B)** | Spend-gated `SandboxBatch` (`go batch <id> $<total>`, bound `approval.json`) | Tier-2 Driver VM running Playwright AVD Web Client (`@midscene/web/playwright`, `deviceScaleFactor: 1`) against 1 dedicated `maxSessionLimit: 1` canary host (`GHOSTS` not installed) using Option B single-pinned Azure OpenAI / Foundry (Entra ID + Private Endpoint, region pin, zero PTU, `maxVlmUsd`); hardened canary principal/NSG; paused-frame DOM auth + **real rendered re-auth abort trigger**; **known-broken negative-control journey**; repeat consistency check (`k/N`); allowlist-projected export + split hashes + Job Object/`D_fire` purge; Log Analytics **15-min flush + `dailyQuotaGb` check** | Negative-control journey fails cleanly; real re-auth trigger aborts without forwarding frames; `Test-AvdBenchmarkResult` passes with zero raw screenshots/text; `inventoryOutcome: "clean"` + zero-orphan check (disks, Private Endpoints, NAT Gateways, Foundry endpoints) + **`T+3d` Cost Management reconciliation** |
| **Phase 2b (Deferred) — Native `msrdc.exe` + `MsRdpEx` (MIT)** | Per-batch `go batch` | Name native `Midscene` desktop adapter; vet and SHA-256-pin `Devolutions/MsRdpEx` (`MIT`); build **Per-Monitor-V2 DPI + Smart-Sizing/letterbox calibration fixture**; enforce `HWND` + `process_generation` pinning, non-admin Driver desktop, and focus-loss/disconnect abort | Calibration fixture passes before emitting native-client `uat-canary` records; flip-back trigger to Phase 2 Web Client verified |
| **Phase 3 — Optional BYO UIA, Swarm, Option A & Sovereign Parity** | Active [ADR 0053](knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) closed-loop / `T1` FederalAVD gate + per-batch `go batch` | Optional `NVIDIA/NOCA` `v0.0.2` (`:8000` HTTPS + mTLS/token + closed `browser-use-sdk`/`PyMsgBox` notice + RDP/mixed-DPI qualification); `avd-swarm` `C9`/`C10` trigger integration (including Workbench UAT ownership, requester entitlement check, kill-switch poll/fail-closed test); Option A dedicated ephemeral GPU VLM VM profile + offline browser/weight staging; sovereign (`usgov`/`ussec`/`usnat`) `[verify in cloud]` checks | Unit/contract tests verify `:8001`/`:8002` omitted, HTTPS+auth enforced on `:8000`, `halt-actions` stops active canary runs (and aborts when unreachable), zero desktop prose reaches planner state, and `ussec`/`usnat` offline bundles pass staging checks |
