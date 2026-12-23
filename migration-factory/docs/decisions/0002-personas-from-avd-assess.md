# 0002. Personas come from avd-assess; the factory has none of its own

- **Status:** Accepted (Nick, 2026-10-21)
- **Context:** The seed spec (section 8, question 1) left open whether personas, the use case method and its defaults belong to the public standard or to the factory. avd-assess now publishes both the use case method (`methods/use-cases.md`) and a use case library (`use-cases.yaml`, schema `avd-assess-use-cases/v1`) with base personas and overlays.

## Options
1. The factory keeps its own persona list and defaults, private.
2. The factory consumes avd-assess's use case method and library as primitives and keeps none of its own.

## Decision
Option 2. Personas are primitives of the public standard, not engine logic. Owning a second list would let the two drift, would break the "engine, not standard" rule, and would leave something to scrub before this repo could be opened.

## Consequences
- `dependencies.json` (phase 1) pins avd-assess at a commit that includes `use-cases.yaml` (`d2978b6` or later, where the library landed); the factory reads entries by ID and validates the schema version it pinned. A new version is a re-pin with its tests.
- The factory's output for each measured group is a proposed library match (base persona, overlays, evidence), confirmed by a person, plus the pattern and delivery decisions built on it.
- A group that fits no entry is reported as `no library match`; the missing use case is proposed to avd-assess as a public, generic entry with no estate data, and nothing in that proposal names this repo.
- Only an estate's own records (which users fall in which group) stay with the operator, as the factory's pseudonymous working files; they never go into this repo or avd-assess.
