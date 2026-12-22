---
title: "0001. Adopt the 2ndbrain knowledge base format, version 1"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0001-adopt-the-2ndbrain-format.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0001-adopt-the-2ndbrain-format.md
---

# 0001. Adopt the 2ndbrain knowledge base format, version 1

Use the shared 2ndbrain format for this knowledge base, because its checks are already built and need no AI tokens.

## Context and Problem Statement

Where should this project keep what it learns and decides?

This project needs a place for what it learns and decides, readable by people, tools and AI agents,
that stays current without manual sweeps. Should it use the shared 2ndbrain format, or its own?

## Considered Options

Three options were weighed.

- Adopt the 2ndbrain format (version 1) from the 2ndbrain template
- A format of its own
- No in-repo knowledge base; keep notes elsewhere

## Decision Outcome

Chosen option: "Adopt the 2ndbrain format".

Why: its checks, digest and freshness loops are
already built and tested, it uses no LLM tokens or API keys to run, and other KBs in the same
format can watch and link to this one.

### Consequences

- Good, because knowledge changes in the same PR as the code it describes.
- Good, because format changes arrive through the template and are adopted by PR.
- Neutral, because topics and data are this project's own; only the format is shared.

## More Information

Links, open questions and what changed later.

The system is specified in [the 2ndbrain spec](https://github.com/avd-ops/avd-ops/blob/main/docs/2ndbrain/SPEC.md).
