---
title: "0044. Use a local terminal for sustained dev work while keeping Cloud Shell as the adopter UX target"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md
---

# 0044. Use a local terminal for sustained dev work while keeping Cloud Shell as the adopter UX target

Run maintainer dev and sustained attended runs in a local terminal (`pwsh 7`), keeping Azure Cloud Shell as the adopter UX target.

## Context and Problem Statement

Azure Cloud Shell's 20-minute inactivity timeout disrupts sustained development and multi-hour attended validation runs, yet adopters still expect a zero-install browser experience.

[Guardrail 6](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md#6-works-from-a-browser) and [Decision 0006](0006-run-anywhere.md) establish Azure Cloud Shell as the browser-first onboarding path for adopters: no local installs, works from a tablet, and stand-alone paste-once command blocks. However, Azure Cloud Shell enforces a non-configurable 20-minute inactivity timeout that tears down interactive sessions mid-deployment, mid-soak, or during iterative debugging. Running sustained development work and multi-hour attended runs directly inside Cloud Shell causes repeated disconnects, lost session context, and wasted retry cycles. How should maintainer workflows avoid Cloud Shell's 20-minute timeout without weakening the adopter experience?

## Considered Options

Three options were weighed.

- **Keep Cloud Shell for both adopters and maintainer dev work:** Preserves continuous dogfooding, but loses hours to 20-minute session resets during multi-hour deployments, proving soaks, and iterative debugging.
- **Drop Cloud Shell optimization entirely and require local installs for everyone:** Removes Cloud Shell constraints, but breaks [Guardrail 6](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md#6-works-from-a-browser) and raises onboarding friction for adopters.
- **Local terminal for maintainer dev and sustained attended runs; Cloud Shell stays the adopter UX target:** Separates the maintainer's daily development loop from the adopter's onboarding experience.

## Decision Outcome

Chosen option: "Local terminal for maintainer dev and sustained attended runs; Cloud Shell stays the adopter UX target".

Why: separating the maintainer execution environment from the adopter UX target removes Cloud Shell's 20-minute idle interruption from daily engineering and multi-hour runs while preserving browser-first onboarding for adopters.

- **Maintainer development and sustained interactive runs default to a local terminal (`pwsh 7` / local shell):** Iterative development, debugging, deployments, and multi-hour attended validation or proving runs execute in a local terminal (`pwsh 7`, `az`, `git`, `bicep`, `terraform`, `gh`) without a 20-minute idle cutoff. Assistants and operator notes targeting maintainer development or attended runs emit local-terminal commands by default rather than Cloud Shell instructions.
- **Adopter UX remains Cloud Shell-first:** Public onboarding docs, walkthroughs, deployment portals, and one-off copy-paste blocks continue to optimize for Azure Cloud Shell: stand-alone paste blocks (`avd-landing-zone` lesson 0015), PowerShell/Bash shell-neutral parity ([Decision 0006](0006-run-anywhere.md)), and zero required local installs ([Guardrail 6](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md#6-works-from-a-browser)).
- **Targeted Cloud Shell parity verification:** Cloud Shell compatibility is checked through targeted UX and parity smoke tests (short paste ergonomics, device-code sign-in, and portal walkthrough checks) alongside CI's multi-OS matrix, rather than by forcing daily development into Cloud Shell.

### Consequences

- Good, because sustained development, iterative debugging, and multi-hour attended runs no longer fail or stall on Cloud Shell's 20-minute inactivity timeout.
- Good, because adopters keep a zero-install, browser-first Cloud Shell onboarding path with stand-alone paste-once command blocks.
- Good, because maintainer workflows and coding assistants stop defaulting dev and attended-run commands to Cloud Shell.
- Bad, because maintainers must run periodic targeted Cloud Shell parity checks so Cloud Shell-only quirks (such as `ACC_CLOUD` device-code sign-in or ephemeral filesystem limits) do not regress unnoticed.

## More Information

Scope and related standards.

- Clarifies [Decision 0006](0006-run-anywhere.md) (keeps one cross-platform script implementation callable from both shells, while assigning daily maintainer dev work to a local terminal).
- Clarifies [Guardrail 6](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md#6-works-from-a-browser) (keeps browser/Cloud Shell support mandatory for adopter-facing steps, without requiring maintainers to perform sustained dev work inside Cloud Shell).
- Related convention: [Run anywhere](https://github.com/avd-ops/avd-ops/blob/main/docs/run-anywhere.md).
- Revisit if Azure Cloud Shell removes or extends its non-configurable 20-minute inactivity timeout.
