---
title: "Standards and learning"
summary: "How avd-toolkit (standards/) holds the shared AVD assessment standards and JSON contracts, with avd-learn retired"
topic: "getting-started"
status: "unverified"
canonical: https://avd-ops.dev/docs/getting-started/standards-and-learning.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/getting-started/standards-and-learning.md
---

# Standards and learning

Explore the family's assessment rules and JSON contracts through [avd-toolkit (`standards/`)](../repos/avd-toolkit.md) and the [AVD Reference Atlas](https://avd-ops.dev/standards/) (`avd-learn` is retired per [decision 0034](../decisions/0034-consolidate-control-planes-and-park-layers.md)).

## 1. Read the shared standards and contracts (`avd-toolkit/standards/`) ($0)

[avd-toolkit (`standards/`)](../repos/avd-toolkit.md) is the source of truth for assessment methods, cited Microsoft Learn claims, and versioned JSON schemas (`C11`–`C38`) pinned across the family.

```powershell
if (-not (Test-Path ~/avd-toolkit/.git)) { git clone https://github.com/avd-ops/avd-toolkit.git ~/avd-toolkit }
Set-Location ~/avd-toolkit; git checkout -q main; git pull -q --ff-only
Set-Location ./standards
Get-ChildItem contracts/
```

## 2. Guided learning path (`avd-learn`, retired)

`avd-learn` is archived read-only inside `avd-archive` ([decision 0034](../decisions/0034-consolidate-control-planes-and-park-layers.md), [decision 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)). Browse the live standards and contracts at [avd-ops.dev/standards/](https://avd-ops.dev/standards/) or in [avd-toolkit (`standards/`)](../repos/avd-toolkit.md).
