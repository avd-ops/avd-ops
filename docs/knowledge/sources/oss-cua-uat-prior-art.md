---
title: "OSS CUA for UAT prior art"
summary: "Reviewed permissive prior-art repositories and docs informing proposed ADR 0081, plus excluded copyleft and archived candidates"
topic: agents
status: partial
last_reviewed: 2026-12-29
sources:
  - "https://github.com/microsoft/playwright"
  - "https://github.com/microsoft/playwright-mcp"
  - "https://github.com/microsoft/playwright-cli"
  - "https://github.com/web-infra-dev/midscene"
  - "https://github.com/Devolutions/MsRdpEx"
  - "https://github.com/NVIDIA/NOCA"
  - "https://github.com/trycua/cua"
  - "https://github.com/microsoft/UFO"
  - "https://github.com/microsoft/magentic-ui"
  - "https://github.com/mediar-ai/terminator"
  - "https://github.com/browser-use/browser-use"
  - "https://github.com/browserbase/stagehand"
  - "https://github.com/simular-ai/Agent-S"
  - "https://github.com/jamesstringer90/appsandbox"
  - "https://learn.microsoft.com/windows-365/agents/mcp-tool-overview"
  - "https://learn.microsoft.com/azure/app-testing/playwright-workspaces/overview-what-is-microsoft-playwright-workspaces"
---

# OSS CUA for UAT prior art

Reviewed permissive prior-art repositories and official docs informing proposed ADR 0081, plus excluded copyleft, archived, and paid SaaS candidates.

<!-- more -->

Status is `partial` because `trycua/cua` per-subpackage license verification and `NVIDIA/NOCA` `v0.0.2`'s open `browser-use-sdk 3.15.0` / `PyMsgBox 2.0.1` notice item remain open. See the root `credits.json`, [docs/oss-cua-uat-spec.md](../../oss-cua-uat-spec.md), and proposed [Decision 0081](../decisions/0081-oss-cua-for-uat-architecture.md) for how these candidates fit Lane 1 (Web/Portal UAT) and Lane 2 (single-session AVD Canary UAT). No upstream source code is copied or bundled into `avd-ops`, `avd-benchmark`, or `avd-assess`.

## Reviewed permissive prior art

Candidates below were checked on 2026-12-29 against repository license files and GitHub metadata (UTC commit dates noted where midnight crossed into 2026-12-30 UTC); zero source code is copied.

| Repository / Spec | License | Pinned Ref / Date | Verdict (ADR 0081 proposed) | Impact on Design |
| :--- | :--- | :--- | :--- | :--- |
| [`microsoft/playwright`](https://github.com/microsoft/playwright) | Apache-2.0 | `0b42939eb4c6c2a6920eebefa130c29e52f411a2` (`2026-12-29`) | Adopt (Lane 1 devDep) | Lockfile-pinned `$0` accessibility-tree browser UAT in public commercial PR CI; drives AVD Web Client in Phase 2 |
| [`microsoft/playwright-mcp`](https://github.com/microsoft/playwright-mcp) | Apache-2.0 (`LICENSE`) | `75f4181ec2bb2517c8483f28540f4d7805a589e8` (`2026-12-28`) | Adopt (local authoring) | Local MCP authoring/inspection only; zero runtime bundling |
| [`microsoft/playwright-cli`](https://github.com/microsoft/playwright-cli) | Apache-2.0 (`LICENSE`) | `030f1f2d2e9462631507ec8a4957d79d5f9ae5c5` (`2026-12-29`) | Adopt (local authoring) | Token-efficient `CLI+SKILLS` authoring aligned with ADR 0079 |
| [`web-infra-dev/midscene`](https://github.com/web-infra-dev/midscene) | MIT (`LICENSE`) | `600c58b12d6159e41642f840d03c447331be0838` (checked `2026-12-29`; commit `2026-12-30 UTC`) | Adopt via external opt-in config | Unified YAML/JS `act`/`tap`/`waitFor`/`assert`/`query`, `@midscene/web/playwright` plugin, reverse-order cleanup, `summary.json`, BYO OpenAI-compatible VLM (npm lockfile audit required in Phase 1) |
| [`Devolutions/MsRdpEx`](https://github.com/Devolutions/MsRdpEx) | MIT (`LICENSE`) | `c487c4d44e2f2001adf9009880dc91a55fc04ee7` (`references/msrdpex.yaml`) | Phase 2b native ref only | Deferred native `msrdc.exe` client reference gated on DPI/letterbox calibration fixture and SHA-256 verification |
| [`NVIDIA/NOCA`](https://github.com/NVIDIA/NOCA) (`computer_controller` only) | Apache-2.0 | `v0.0.2`, `0807956d52a0da2664259973ceb5d1e9122dd00f` (published `2026-12-23`) | Deferred Phase 3 BYO / Borrow Pattern | Strongest Windows target controller (`IsPassword` redaction, Per-Monitor-V2 DPI, `SendInput` cleanup ledger); blocked from Phase 3 reuse until open `browser-use-sdk 3.15.0` / `PyMsgBox 2.0.1` notice item closes and RDP qualification passes |
| [`trycua/cua`](https://github.com/trycua/cua) (`Cua Driver` + `Cua Bench`) | MIT (root `LICENSE.md`; subpackages pending) | `54b84ea064553398976e76751c80341ae617c932` (checked `2026-12-29`; commit `2026-12-30 UTC`) | Watch / Interop | Standalone native GUI+browser MCP driver; pending per-subpackage license audit and Windows RDP/mixed-DPI qualification |
| [`microsoft/UFO`](https://github.com/microsoft/UFO) (`UFO²` `v3.0.10`) | MIT (`LICENSE`) | `e2a03126241c696fdaf9a669a271ca3fca6d9916` (`2026-10-30`) | Narrowed Ref (Office WinCOM) | Prior ADR 0060 Slot 3 pin; strip `CommandLineExecutor` and `gradio.live`; Session 0 Office COM hang caveat; exclude `UFO³` Galaxy |
| [`microsoft/magentic-ui`](https://github.com/microsoft/magentic-ui) | MIT | Checked `2026-12-29` (push `2026-12-23`) | Borrow Pattern / Watch | HITL oversight reference for small-model browser agents; lacks RDP/desktop UAT runner |
| [`mediar-ai/terminator`](https://github.com/mediar-ai/terminator) | MIT | `73a381c0c1c33eda55f2c0ecb1d918bf5ec7561a` (`2026-06-02`) | Watch (slowing) | Existing ADR 0060 Slot 2 Track 2 replay reference; ~6 months quiet |
| [`browser-use/browser-use`](https://github.com/browser-use/browser-use) | MIT | Checked `2026-12-29` (push `2026-12-28`) | Watch (Web only; notice caveat) | Subject to open `browser-use-sdk 3.15.0` / `PyMsgBox 2.0.1` license-conflict notice surfaced by `NVIDIA/NOCA` `v0.0.2`; do not treat as unencumbered until resolved |
| [`browserbase/stagehand`](https://github.com/browserbase/stagehand) | MIT | Checked `2026-12-29` (push `2026-12-24`) | Watch (Web only) | Browser SDK; less UAT-assertion-native than Playwright + Midscene |
| [`simular-ai/Agent-S`](https://github.com/simular-ai/Agent-S) | Apache-2.0 | Checked `2026-12-29` (commit `2026-12-30 UTC`) | Watch | Research desktop agent loop; lacks YAML UAT runner, RDP hardening, or `IsPassword` redaction |
| [`jamesstringer90/appsandbox`](https://github.com/jamesstringer90/appsandbox) | MIT | Checked `2026-12-29` (commit `2026-12-30 UTC`) | Watch (local dev only) | Local sandbox utility; not Azure AVD / Cloud Shell / sovereign labs |

## Paid optional interop references

Proprietary cloud runners stay outside the near-zero core baseline under Guardrail 5 and ADR 0080.

- **`Windows 365 for Agents` (`Computer-Do` MCP):** Official Microsoft managed agent Cloud PCs (optional paid interop only; not required by any free repo).
- **`Azure App Testing — Playwright Workspaces`:** Official Microsoft managed cloud browser runner (optional paid interop only; Lane 1 runs lockfile-pinned OSS Playwright at `$0` in public commercial GitHub Actions).

## Excluded repositories (not adopted)

Two reviewed candidates are excluded from adoption due to incompatible licensing or archived upstream status.

- **`bytedance/UI-TARS-desktop` & `bytedance/UI-TARS`** (`Apache-2.0`) — archived upstream on `2026-10-09`; do not adopt.
- **`Skyvern-AI/skyvern`** (`AGPL-3.0`) — copyleft license incompatible with MIT `avd-ops` repositories; no code or patterns adopted.
