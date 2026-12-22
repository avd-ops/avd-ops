---
name: avd-ops-docs
description: Navigate avd-ops documentation, architecture decisions, and repository guides using token-efficient Markdown indexes and companions.
---

# Navigate avd-ops Documentation

Use this skill when answering questions about the `avd-ops` open-source Azure Virtual Desktop toolkit, its repositories, contracts, or architecture decisions.

## Preferred read order

1. Start with `https://avd-ops.dev/llms.txt` to locate the exact page you need.
2. Fetch the Markdown companion (`*.md`) for any docs page instead of parsing the HTML shell (for example, `https://avd-ops.dev/docs/concepts.md` or `https://avd-ops.dev/docs/decisions/index.md`).
3. Use `https://avd-ops.dev/llms-full.txt` when you need broad cross-page context across the entire published knowledge base in one request.
4. For interactive zero-auth demo portals backed by static Contoso sample data, inspect `https://avd-ops.app/llms.txt`.

## Source of truth rules

- `avd-ops.dev` explains and links each repository; each public repository under `https://github.com/avd-ops/` is the source of truth for its own code and implementation lessons.
- Treat pages marked `status: plan` as intended design, not deployed reality, and claims marked `unverified` as unconfirmed.
- Respect the research-only notice: never recommend running these scripts directly against production tenants.
