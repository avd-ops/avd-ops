# Security policy

avd-ops is a community research project, not for production, provided as is, and not affiliated with the author's employer or Microsoft. There is no support agreement and no response time, but reports are welcome and read.

## Reporting a vulnerability

- **Privately, please.** Use **Report a vulnerability** on this repository's Security tab (GitHub private vulnerability reporting). If that button isn't there, open an issue titled "Security contact request" with no details, and a private channel will be arranged.
- **Never put secrets, tenant, subscription or object IDs, names or estate data in a report or an issue.** Issues are public.
- Say what is affected (a page, a script), how it can be misused, and how to reproduce it.

## What is in scope here

This repo holds the static site at `avd-ops.dev`, the Cloudflare edge router (`workers/app-router/`), static data builders and pricing/drift helpers (`scripts/deploy/`), and the scripts/reusable workflows that build and check the family; it has no Azure access (operator deploy scripts and `azure-double-spike.yml` live in `avd-toolkit`). A flaw in a repo that runs against Azure belongs to that repo (`avd-inspect` or `avd-toolkit`). The [security review page](https://avd-ops.dev/security.html), rendered from `avd-toolkit` (`standards/`) security review map, says which repo does what. For the unified three-plane threat model covering maintainers, adopters, and AVD tooling-to-estate seams (including agentic threats), see [`docs/ecosystem-threat-model.md`](docs/ecosystem-threat-model.md) and its [published overview](https://avd-ops.dev/docs/concepts/ecosystem-threat-model.html).
