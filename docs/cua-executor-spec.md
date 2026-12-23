# CUA and External-Executor Plumbing Specification

Status: proposed (2026-11-16, [decision 0022](knowledge/decisions/0022-cua-external-executor-plumbing.md)).

`avd-swarm` and `avd-second-brain` are API-first: whenever an Azure ARM, Microsoft Graph, Intune policy-as-code, or `avd-landing-zone` Bicep/PowerShell path exists, agents use it. When a Desktop DevOps task has no API (legacy line-of-business consoles, portal-only settings, or interactive verification), `avd-swarm` needs a governed way to hand off a bounded task to an **external CUA executor** running against an isolated desktop and record the outcome in `avd-second-brain`.

This specification defines the public plumbing across `avd-ops`, `avd-landing-zone`, `avd-swarm`, and `avd-second-brain` while keeping external broker, policy-engine, and host-agent implementations outside the family per [decision 0003](knowledge/decisions/0003-the-family-ends-at-its-contracts.md).

---

## 1. Boundaries and Non-Goals

1. **API-first invariant.** CUA execution is a fallback for UI-only tasks, never a replacement for ARM, Graph, Bicep, or PowerShell automation.
2. **Contract boundary (`0003`).** Public repositories define only the generic extension points: isolated host pool infrastructure, the `external-executor` (`cua`) plan hook, kill-switch semantics, and the redacted `executor-evidence` record. No public repo depends on, fetches, or embeds an external CUA broker, UI-action policy engine, or host input service.
3. **No secrets or standing privilege.** Public contracts and plans never carry credentials, tenant/subscription GUIDs, or raw desktop screenshots.

---

## 2. Adopt from Microsoft vs. Build in the AVD Family

Per [build or adopt](build-or-adopt.md), the AVD family adopts Microsoft's identity and agent-desktop primitives as they ship and focuses engineering effort on the cross-plane governance and AVD-specific gaps Microsoft does not provide:

| Capability | Owner | Role |
|---|---|---|
| **Agent identity & auth logs** | Microsoft (adopt) | Entra Agent ID (`Agent ID user`, `agentType` in `SigninLogs`, Conditional Access for agents) |
| **Managed agent desktops (PAYGO)** | Microsoft (adopt) | Windows 365 for Agents (stateless PAYGO Cloud PCs, `mcp_W365ComputerUse`, Intune agent baselines) |
| **Endpoint security & DLP** | Microsoft (adopt) | Defender for Endpoint (ASR, EDR, device isolation), WDAC/App Control, Purview Endpoint DLP |
| **Same-tenant human + CUA split** | AVD family (build) | Humans on AVD (`avd-landing-zone`), CUAs on Windows 365 for Agents (PAYGO) by default—or on `avd-landing-zone` **isolated host pools** when custom VNet, image, or sovereign-cloud control is required |
| **Out-of-chat human approval** | `avd-swarm` (build) | Declarative `C9` plan approved in a GitHub Environment with no standing write credential and a pre-execution re-read |
| **Cross-plane kill switch** | `avd-swarm` (build) | Single `halt-actions` / `halt-agents` / `halt-all` switch stopping agents, API writes, and external CUA executors together |
| **Cross-lane & rogue-CUA detection** | `avd-swarm` (build) | KQL / watchdog correlation across `SigninLogs`, `WVDConnections`, MDE synthetic-input signals, and approved `C9` plans |
| **Decision-linked evidence** | `avd-second-brain` (build) | Redacted, hashed `executor-evidence` (`C10`) linked to `C18` lifecycle decisions |

---

## 3. Plumbing by Layer

| Layer | Repo(s) | Public Plumbing | Standalone Invariant |
|---|---|---|---|
| **Foundation** | `avd-landing-zone`, `avd-azure`, `avd-intune` | **Isolated host pool** flavor: single-session ephemeral AVD host pool, hardened image baseline (restricted shells, no clipboard/drive/USB redirection), per-task egress allowlist fragment, and Log Analytics diagnostics | Deploys and validates with zero dependency on `avd-swarm`, `avd-second-brain`, or any CUA executor |
| **Execution** | `avd-swarm` | **`external-executor` (`cua`) plan type** in the `C9` proposal path: declares target isolated host pool, bounded task intent, token/time budget, and rollback/cleanup step; gated by human approval in a GitHub Environment and the layered kill switch | `avd-swarm` CI, evals, and core write path run and pass with no external executor registered |
| **Intelligence** | `avd-second-brain` | **`executor-evidence` record** extending `C10` execution outcomes and `C18` lifecycle history with task status, target scope, timestamps, and artifact hashes | Brain builds and validates without any external executor present |

---

## 4. Governance and Safety Invariants

Every CUA task proposed through `avd-swarm` must satisfy the same controls as any other write action:

1. **Human approval outside chat.** A CUA plan (`external-executor`) is proposed via `C9` and executes only after a person approves that exact plan in a GitHub Environment. There is no autonomous or "confirm in chat" execution.
2. **Layered kill switch.** An external executor reading `avd-swarm` contracts must honor all three halt levels (`halt-actions`, `halt-agents`, `halt-all`). At `halt-actions` or above, no new CUA task may start and active tasks must stop cleanly.
3. **Single-session ephemeral isolation.** CUA tasks target single-session hosts only (never shared multi-session pools with human users) and reimage or deallocate at task end ([never leave the meter running](never-leave-the-meter-running.md)).
4. **Redacted evidence only.** Evidence returned to `avd-second-brain` (`executor-evidence`) records structured status, step counts, policy-check results, and SHA-256 hashes of external artifacts—never raw screenshots, keystrokes, PII, tenant identifiers, or **raw UIA element text, window titles, or desktop prose** passed to the `avd-swarm` planner/coordinator (preventing a compromised desktop from laundering fake platform, egress-proxy, or halt notices into planner state). Kill-switch and budget reads remain strictly deterministic outside desktop captures.
5. **Data-loss guard.** Any CUA task that reprovisions or deletes a session host or Cloud PC obeys [never delete the last copy](never-delete-the-last-copy.md).

---

## 5. Self-Hosted External Executor Prior Art (Parked)

[NVIDIA Open Computer Agent (NOCA)](https://github.com/NVIDIA/NOCA) (`Apache-2.0`, `v0.0.1`, pinned at commit `c0b61d3`) is tracked neutrally ([decision 0036](knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md)) as a **parked, self-hosted BYO `external-executor` prior-art candidate** alongside Microsoft's `Windows 365 for Agents` — never as a dependency of any public repo ([decision 0003](knowledge/decisions/0003-the-family-ends-at-its-contracts.md), [decision 0045](knowledge/decisions/0045-noca-external-cua-executor-prior-art.md)).

- **Decoupled architecture fit:** NOCA splits into three standalone HTTPS target controllers (`computer_controller` on `:8000` with `windows_uia` and Win32 `SendInput`, `browser_controller` on `:8001`, and `terminal_controller` on `:8002`), an OpenShell-sandboxed Python agent (`ghcr.io/nvidia/noca`), and a Go CLI with a host-side Model Router that keeps provider API keys out of the sandbox. Running **only** `computer_controller` (`:8000`) and omitting `terminal_controller` / `browser_controller` honors section 4's isolated host pool baseline (no local shell or browser DevTools). NOCA's **Lite mode** provides deterministic direct HTTP control without model calls.
- **Mandatory wrapper controls any external adapter must supply:**
  - *Guardrails gap:* NOCA's optional NeMo Guardrails integration inspects **text user input only** — not screenshots, tool arguments, tool results, or model output.
  - *Screenshot and audit privacy:* While `windows_uia` redacts `IsPassword` fields fail-closed, NOCA's audit traces and screenshots can still capture private content; section 4's out-of-band login/MFA on paused frames and fail-closed redaction before `C10` `executor-evidence` export remain mandatory.
  - *Approval and kill-switch supremacy:* `avd-swarm`'s out-of-chat `C9` approval and layered kill switch (`halt-actions`, `halt-agents`, `halt-all`) sit above NOCA's local `noca task stop` and interactive approvals.
  - *Operator host boundary:* The NOCA Go CLI requires Linux/macOS (or WSL2 on Windows) plus Docker, OpenShell, `cosign`, and `systemd --user` / `launchd` — incompatible with Azure Cloud Shell ([decision 0006](knowledge/decisions/0006-run-anywhere.md)).
- **Parking gate:** Parked under [decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) until `avd-swarm` unfreezes (or a post-Half-A CUA-on-AVD research track opens) and NOCA closes its `v0.0.1` open-source checklist and Windows/RDP VM qualification (mixed-DPI, lock/disconnect, and secure-desktop transitions).

### Microsoft UFO² (`microsoft/UFO`, `v3.0.10`, MIT)

[Microsoft UFO](https://github.com/microsoft/UFO) (`MIT`, `v3.0.10`, released 2026-09-22) is tracked neutrally ([decision 0036](knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md)) as a second **parked, self-hosted BYO `external-executor` prior-art candidate** and future CUA-on-AVD research baseline — never as a dependency of any public repo ([decision 0003](knowledge/decisions/0003-the-family-ends-at-its-contracts.md), [decision 0045](knowledge/decisions/0045-noca-external-cua-executor-prior-art.md)).

- **Strengths and seam fit:** Mature native-Windows LTS runtime (`UFO²`, arXiv `2504.14603`; no WSL2, Docker, or OpenShell host dependency) combining hybrid GUI detection (UIA + OmniParser) with native WinCOM actions (`WordCOMExecutor`, `ExcelCOMExecutor`, `PowerPointCOMExecutor`, `PDFReaderExecutor`) exposed through local FastMCP servers (`ufo/client/mcp/local_servers/ui_mcp_server.py` and `*_wincom_mcp_server.py`), plus speculative multi-action batching to reduce VLM call volume. Wrapping only the standalone UI and WinCOM FastMCP servers (with shell execution removed) behind a default-deny MCP gateway is a cleaner seam than running UFO's full agent loop.
- **Mandatory wrapper and isolation caveats:**
  - *Advisory confirmation gate:* `DISCLAIMER.md` explicitly states that `SAFE_GUARD` relies on the model marking actions as `CONFIRM` and is not an independent sensitivity classifier or sandbox.
  - *Default tool and endpoint exposure:* Default `config/ufo/mcp.yaml` attaches `CommandLineExecutor` to both `HostAgent` and `AppAgent` (must be stripped to preserve section 4's isolated host pool baseline), and default `config/ufo/system.yaml` sets `OMNIPARSER.ENDPOINT` to a public `gradio.live` URL.
  - *Screenshot privacy and OS hardening gaps:* Raw desktop screenshots are sent to the configured model API with no fail-closed `IsPassword` UIA redaction or out-of-band credential separation; Picture-in-Picture virtual desktop isolation remains marked "coming soon."
  - *Out of scope — `UFO³` Galaxy:* Dynamic LLM-rewritten cross-device DAGs over WebSocket AIP (`UFO³` Galaxy, arXiv `2511.11332`) are out of scope because runtime graph rewriting conflicts with out-of-band SHA-256-pinned `C9` approvals and fail-closed kill switches.
- **Parking gate:** Same parking gate as NOCA above ([decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md), [decision 0045](knowledge/decisions/0045-noca-external-cua-executor-prior-art.md)).

---

## 6. Rollout Sequence

1. **`avd-ops` (this spec + ADR `0022`):** Establishes the public boundary and naming (`isolated host pool`, `external-executor`, `executor-evidence`).
2. **`avd-landing-zone`:** Adds the standalone isolated host pool flavor and image-baseline parameters, tested independently via Cloud Shell and Pester/Bicep checks.
3. **`avd-second-brain` and `avd-swarm` (together):** Add the `executor-evidence` schema extension (`C10`) and the `external-executor` (`cua`) plan type in `avd-swarm`'s gate and action catalog, keeping all existing core tests green with no external executor attached.
