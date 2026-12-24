---
name: avd-ops-lab-workflow
description: Follow the safe read-only-first avd-ops lab workflow across discovery, posture assessment, benchmarking, and human-approved remediation.
---

# avd-ops Lab Workflow

Use this skill when guiding an operator through evaluating or testing `avd-ops` in a dedicated lab subscription and tenant.

## Safety guardrails

- Community research project. Use at your own risk. No warranty. Built on my own time for research and learning. Not affiliated with, endorsed by or supported by my employer or Microsoft. Provided "as is", without warranty of any kind, under each repo's license. You use it at your own risk and own the Azure charges it incurs.
- Never run against production environments or tenants that matter.
- Never request, print, or store tenant IDs, secrets, tokens, or private estate exports in public issues or pull requests.
- Never initiate cloud spend without explicit owner approval of the written cost estimate, and tear down time-billed resources after testing.

## Recommended sequence

1. **Read-only discovery (`avd-current-state`):** Collect redacted `C11` estate facts across Entra, Intune, M365, Azure, and Power Platform.
2. **Standards assessment (`avd-assess`):** Compare facts against pinned, versioned standards and shared contracts (`C11`, `C21`, `C25`, `C26`, `C34`).
3. **Empirical validation (`avd-benchmark`):** Run offline or lab benchmarks and validate `C25` evidence before sizing changes.
4. **Client network check (`avd-linecheck`):** Test user reachability, RTT, jitter, and download throughput in the browser with zero sign-in.
5. **Human-gated remediation (`avd-remediate` / `avd-swarm`):** Review plans before any state change; use `Azure/FederalAVD` or existing IaC as the deployer.

## References

- [Get started](https://avd-ops.dev/docs/repos/index.md)
- [Cloud Shell conventions](https://avd-ops.dev/docs/getting-started/cloud-shell.md)
- [Lab walkthrough](https://avd-ops.dev/docs/getting-started/lab-walkthrough.md)
- [Decision 0053: Recenter on measurement, benchmarking, and governed automation](https://avd-ops.dev/docs/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md)
