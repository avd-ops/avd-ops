---
title: "Learning-capture skills prior art"
summary: "Verified permissive prior-art repositories and protocol specs informing ADR 0079, plus excluded unlicensed candidates"
topic: agents
status: verified
last_reviewed: 2026-12-29
sources:
  - "https://github.com/agentskills/agentskills"
  - "https://github.com/modelcontextprotocol/modelcontextprotocol"
  - "https://github.com/nickprignano/2ndbrain"
  - "https://github.com/microsoft/skills"
  - "https://github.com/microsoft/azure-skills"
  - "https://github.com/microsoft/SkillOpt"
  - "https://github.com/github/awesome-copilot"
  - "https://github.com/anthropics/claude-plugins-official"
---

# Learning-capture skills prior art

Verified permissive prior-art repositories and specifications informing [ADR 0079](../decisions/0079-evidence-and-swarm-learn-skills.md), plus excluded unlicensed items.

<!-- more -->

See the root `credits.json`, [docs/learn-skills-spec.md](../../learn-skills-spec.md), and [AI agents in the AVD repos](../agents/README.md) for how these standards fit the evidence and operational learning lanes. No upstream source code was copied into `avd-ops`, `avd-assess`, `avd-benchmark`, or `avd-swarm`.

## Adopted and referenced permissive prior art

All entries below carry verified permissive OSI licenses or serve as public protocol specifications, with zero code copied.

| Repository / Spec | License | Freshness / Spec | Verdict | Impact on Design |
|---|---|---|---|---|
| `agentskills/agentskills` (`agentskills.io`) | Apache-2.0 | `2026-11-04` | Adopt | Standard directory layout (`SKILL.md`, `scripts/`, `references/`) and YAML frontmatter portable across coding agents |
| `modelcontextprotocol/modelcontextprotocol` | Standard spec reference | `2026-07-28` (`2025-11-25`/`2025-06-18` legacy) | Interop | Wire contract for `avd-swarm-mcp`'s 9th read-only `learn` MCP Prompt |
| `nickprignano/2ndbrain` | Apache-2.0 | Adopted in `credits.json` | Adopt | Existing KB format, `scripts/kb/` validators, and `kb-capture` hooks reused for public KB lessons |
| `microsoft/skills` & `microsoft/azure-skills` | MIT | `2026-12-28` / `2026-12-29` | Reference / Interop | Official Azure SDK/scenario skills; lack `C25` quarantine and `protected-paths.yml` governance |
| `microsoft/SkillOpt` | MIT | `2026-12-29` | Watch / Borrow Pattern | Trajectory-driven text-space optimizer; automated self-modification excluded under ADR 0039/0053 |
| `github/awesome-copilot` & `anthropics/claude-plugins-official` | MIT / Apache-2.0 | `2026-12-29` / `2026-12-25` | Borrow Pattern | Repo-hosted `.claude/skills/` packaging and cross-harness discovery conventions |

## Excluded repositories (not adopted)

One candidate reviewed during the 2026-12-29 sweep was excluded because it lacked a permissive open-source license.

- `rohitg00/pro-workflow` — no `LICENSE` file (excluded; no code, text, or patterns adopted).
