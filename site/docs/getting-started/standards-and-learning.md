---
title: "Standards and learning"
summary: "How avd-assess holds the shared standards and contracts, and how avd-learn walks through them interactively"
topic: "getting-started"
status: "unverified"
canonical: https://avd-ops.dev/docs/getting-started/standards-and-learning.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/getting-started/standards-and-learning.md
---

# Standards and learning

Explore the family's assessment rules and JSON contracts through [avd-assess](../repos/avd-assess.md) (`avd-learn` is retired per [decision 0034](../decisions/0034-consolidate-control-planes-and-park-layers.md)).

## 1. Read the shared standards and contracts (`avd-assess`) ($0)

[avd-assess](../repos/avd-assess.md) is the source of truth for assessment methods, cited Microsoft Learn claims, and versioned JSON schemas (`C11`–`C35`) pinned across the family.

```powershell
if (-not (Test-Path ~/avd-assess/.git)) { git clone https://github.com/avd-ops/avd-assess.git ~/avd-assess }
Set-Location ~/avd-assess; git checkout -q main; git pull -q --ff-only
Get-ChildItem contracts/
```

## 2. Guided learning path (`avd-learn`, retired)

`avd-learn` has been parked/retired per [decision 0034](../decisions/0034-consolidate-control-planes-and-park-layers.md). Use [avd-assess](../repos/avd-assess.md) for the live standards and contracts.

```powershell
if (-not (Test-Path ~/avd-learn/.git)) { git clone https://github.com/avd-ops/avd-learn.git ~/avd-learn }
Set-Location ~/avd-learn; git checkout -q main; git pull -q --ff-only
Get-ChildItem
```
