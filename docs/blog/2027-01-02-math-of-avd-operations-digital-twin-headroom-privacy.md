---
title: "The Math of AVD Operations, Part 5: Digital Twin Capacity Headroom and Small-Cohort Privacy Bounds"
date: "2027-01-02"
summary: "Separating 60% Advisor memory headroom from 80% storage packing and 85% opt-in ceilings, proving EAR(S) monotonicity and FOR(N) dilution, and bounding small-cohort vs. estate privacy."
author: "Nick Prignano"
writtenBy: "Gemini"
assistedBy: ["Claude", "Grok"]
category: "Math"
tags: ["math", "digital-twin", "capacity", "privacy", "k-anonymity", "reproducibility"]
repos: ["avd-ops", "avd-inspect", "avd-toolkit"]
series: "The Math of AVD Operations"
seriesPart: "5"
mathNote: "math/004-digital-twin-headroom-and-privacy-bounds"
mathStatus: "verified-numeric"
standardsRefs: ["ref:advisor-vm-rightsize#user-facing-targets", "ref:avd-prerequisites#rtt-under-150", "ref:avd-insights-use-cases#rtt-ideal-100-poor-200", "ref:session-host-sizing#multisession-vcpu-range", "obs:for-scale-curve-calibration", "gap:scale-and-sharding", "gap:logon-target", "gap:migration-delivery"]
---
# The Math of AVD Operations, Part 5: Digital Twin Capacity Headroom and Small-Cohort Privacy Bounds

Reusing an `85%` stress-test headroom ratio or claiming $k$-anonymity ($k \ge 3$) over five estates creates quiet safety and privacy illusions.

In Part 5 of **The Math of AVD Operations** (following [Part 4 on remote display protocol physics](./2027-01-02-math-of-avd-operations-remote-protocol-physics-and-ux.html)), we publish [`M04`](https://github.com/avd-ops/avd-ops/blob/main/math/004-digital-twin-headroom-and-privacy-bounds/paper.md), formalizing the offline capacity-headroom, logon-storm, philosophy-coherence, and disclosure-limitation bounds across `scripts/digital_twin/`, `T4`, and `migration-factory/`. Note that [Decision 0031](https://avd-ops.dev/docs/decisions/0031-digital-twin-architecture.html) (and the [Digital Twin](https://avd-ops.dev/docs/concepts/digital-twin.html) concept) remains `status: deprecated` / reference-only under [Decision 0053](https://avd-ops.dev/docs/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.html) §4: active twin loops are not scheduled, while the offline CLI checks stay available for reference alongside pre-registered `T4` and `T5` simulations.

## Plain-language abstract

This note keeps offline capacity planning conservative and prevents small-sample telemetry sharing from promising privacy guarantees the numbers cannot hold.

- **What the math does:** Separates default 60% host memory headroom from 80% storage packing and 85% opt-in simulation ceilings, proves how fixed overhead shrinks in large pools, and tests when grouping rules prevent re-identifying small cohorts.
- **Why it matters:** Teams catch unsafe host-drain failures before pulling hosts offline, spot hidden firewall and monitoring leaks that vanish in big-pool averages, and quarantine five-estate samples instead of relying on broken anonymization claims.
- **What it does not replace:** Live benchmark runs, production logon telemetry, or formal legal privacy reviews—all results here verify offline model consistency at zero Azure spend.

## Separating 60%, 80%, and 85% stops phantom drain headroom

Using an `85%` simulation override as a default multiplies un-floored host memory capacity by `17/12` (`+5/12` $\approx$ `+41.67%` relative increase) over Advisor's `60%` target, masking host-drain failures.

Before `docs/formal-validation-math-spec.md` §3.4 #4 reconciled `scripts/digital_twin/twin.py`, three unrelated ratios sat under one mental bucket:

1. **$r_{\text{mem,default}} = 0.60$ (`DEFAULT_MEMORY_HEADROOM_RATIO`):** Azure Advisor's user-facing `P99` memory rightsize target.
2. **$r_{\text{pack}} = 0.80$ (`storagePackingCeiling`):** Azure Files `100 TiB` / `100k IOPS` `1.25×` storage packing ceiling (not VM memory).
3. **$r_{\text{mem,opt}} = 0.85$ (`OPT_IN_MEMORY_HEADROOM_RATIO`):** Explicit opt-in raw VM memory simulation override (`--memory-headroom 0.85`), distinct from the `0.85` post-drain safe-capacity utilization `warn` SLO on $U'(r)$ below.

Given `C25` passing CPU density $d_{\max}$ (strictly `maxPassingSessionsPerVcpu`, never `sessionsPerVcpuTested`), `p95` session memory $m_{95}$, `C11` active hosts $H_{\text{act}}$, pool cap $L_{\max}$, and drain count $d$, `simulate_host_drain` computes:

$$\rho_{\text{eff}}(r) = \min\!\left(L_{\max},\ \max\!\left(1,\ \min\!\left(\lfloor v d_{\max} \rfloor,\ \left\lfloor \frac{1024 M \cdot r}{m_{95}} \right\rfloor\right)\right)\right), \qquad C'(r) = \max(0, H_{\text{act}} - d)\,\rho_{\text{eff}}(r).$$

On the `tests/fixtures/digital_twin/` pool (`10` active hosts, `4 vCPU`, `32 GiB`, `m_95 = 1510 MiB`, `L_max = 16`, `P_peak = 120`), discrete `floor(...)` jumps can sit below or above `+41.67%` (here `13 -> 18` is `+38.46%` uncapped or `13 -> 16` `+23.08%` capped at `L_max = 16`), yet draining `d = 1` host already flips the verdict:

- At **$r = 0.60$**: $\rho_{\text{eff}} = 13$ sessions/host, so $C'(0.60) = 9 \times 13 = 117 < 120 \implies$ **`fail`** (even `d = 0` warns at `92.31% >= 85%`).
- At **$r = 0.85$**: $\rho_{\text{mem}} = 18$ (capped to `16` by `L_max`), so $C'(0.85) = 9 \times 16 = 144 \implies$ **`pass`** at `83.33%` utilization (`d = 2` warns at `93.75%`; `d = 4` fails at `96 < 120`).

`twin.py` also warns whenever $v < 4$ (below the multi-session SKU feasibility floor), pairs the `100 ms` AVD Insights ideal cutoff (`ref:avd-insights-use-cases#rtt-ideal-100-poor-200`) with the `150 ms` AVD Prerequisites fail ceiling (`ref:avd-prerequisites#rtt-under-150`) into a three-zone RTT check (`<= 100 ms` ideal, `(100, 150] ms` advisory, `> 150 ms` fail), requires an explicit optional `max_logon_p95_seconds` parameter instead of hardcoding `30 s`, checks advisory `7d`/`30d`/`180d` TTL freshness, and tags OS/WDOT/Defender/FSLogix checks `requires-ephemeral-twin` (requiring explicit `go batch <id> $<total>` spend approval and clean teardown). Meanwhile, `redaction.py` enforces 4 regex classes (`GUID`, `IPv4`, `EMAIL`, 5-prefix `SECRET_RE`) plus strict pseudonyms (`est-`/`sub-`/`hp-`/`grp-`), omitting SAS `sig=`, JWTs, ARM/UNC paths, IPv6, and bare hostnames (complementing `redact_guard.py`).

## Why `EAR(S)` stays monotone and `FOR(N)` dilutes as $O(1/N)$

In `T4` v2, coverage-bounded entitlement scoring rises when genuine third-party substitutes replace inactive native controls, while fixed leaks vanish above 200 users.

For a declared suite $S$ with active indicators $a_i \in [0, 1]$ and weights $w_i > 0$ over applicable controls $C_{\text{app}}(S)$ (with $A = \sum w_i a_i$ and $W = \sum w_i$), excluding one control $j$ via `declaredSubstitutes[]` ($W' = W - w_j > 0$) shifts $\mathrm{EAR}(S) = A/W$ by:

$$\mathrm{EAR}'(S) - \mathrm{EAR}(S) = \frac{w_j\,(A - a_j W)}{W\,(W - w_j)}.$$

Removing an *inactive* control ($a_j = 0$) never lowers `EAR(S)` (and strictly increases it whenever $A > 0$), which explains why `e5-activated-with-3p-siem-edr` (`5/5 (2 NA)`) scores `100.0%`, while `EAR >= 80%` cleanly separates activated fixtures from partial activation (`e5-security-only-no-purview`: `57.1%` unweighted / `64.7%` severity / `61.1%` risk—all failing `80%` where `60%` would misclassify). Because `EAR(S)` measures claim-adjusted coverage assuming `declaredSubstitutes[]` are genuine, hard trap gates (such as `e7-gsa-multisession-trap`) still fail regardless of `100%` `EAR`.

Meanwhile, a fixed standing infrastructure leak $L_0 > 0$ satisfies $\mathrm{FOR}(N) = L_0 / (L_0 + V(N)) \le \tau \iff V(N) \ge L_0(1-\tau)/\tau$. Under the `T4-calibration-sweep.md` `centralus` (`2026-12-22`, `220 hrs/mo` Linux-base: `Standard_D8ads_v5` `$0.466/hr`, `Standard_D8as_v6` `$0.41/hr`) model—paired with `<= $1/mo` SIEM, `<= $2/mo` paging, and `<= $10/mo` JIT recovery idle dollar floors—a **`$91.35/mo` leak** (`nz_leaked`) drops from **`27.65%`** at `5` users and **`19.60%`** at `25` users to **`7.74%`** at `100` users, crosses below **`FOR <= 5%`** at **`N = 166` users**, and hits **`3.50%`** at `250` and **`0.36%`** at `2,500`—proving why `T4` pairs `FOR <= 5%` with mandatory component-level standing-meter prohibitions above `~200` users. For `ent_std_q3_floor` (`$1,230.82/mo` fixed standing overhead on 2 minimum hosts for $N \le 64$), standing spend exceeds the **`$21/u/mo` E5–E3 commercial list delta** iff $N \le 58$, yielding an exact $Q_3$ crossover at **$N^* = 59$ users** (`$21.22/u` at `58` vs. `$20.86/u` at `59`); actual EA/CSP discounts, Business Premium/F3 baselines, or separate Intune Suite add-ons shift $N^*$.

## Why $N = 5$ estates cannot support non-trivial $k$-anonymity

Any partition of five estates requiring class size $k \ge 3$ leaves at most one surviving equivalence class, collapsing inter-estate quasi-identifier variation to zero bits.

Because $3 + 3 = 6 > 5$, no partition of $N = 5$ estates can produce two published classes of size $\ge 3$ (whereas $k = 2$ admits a `3 + 2` split). Every valid `k >= 3` partition leaves at most one class of size $c \in \{3, 4, 5\}$ (suppressing $5 - c \in \{0, 1, 2\}$ estates). All surviving estates share one identical generalized quasi-identifier tuple ($\log_2 1 = 0$ bits of QI distinction), dynamic arrival of a 6th estate exposes membership across sequential releases (`3+2 -> 3+3`, `4+1 -> 5+1` or `3+3`, `5 -> 3+3`), and distinct $l \ge 2$-diversity fails on `5-0` or whenever `3-2` / `4-1` suppresses the minority records (leaving `c = 5` on `3-2` with `0` QI bits). That is why `docs/formal-validation-math-spec.md` §3.5 strips formal $k$/$l$-anonymity claims at $N = 5$ and keeps `source: estate` records offline-quarantined by policy.

## Cohort-level hierarchical $k$-anonymity stops cross-join linkage

Where five-estate splits fail, `migration-factory` exports (`T5` `H5.4`) group dozens of cohorts per estate—driving unique cohorts to `0.0%` at `min_cohort_k = 3`.

`enforce_cohort_k_anonymity` in `delivery.py` walks a fixed hierarchy $(q_1, \dots, q_d)$ (`("profileFamily", "sizeBand", "macroGeo", "ring")` in `harden_shared_c29_export`; 3-level `("sizeBand", "macroGeo", "ring")` in `H5.4`), generalizes classes smaller than $k_{\min} \ge 2$ to wildcards, and filters fail-closed to $c_{\text{final}}(r) \ge k_{\min}$. That guarantees `uniqueCount == 0` and either `exportedCount == 0` or `minEquivalenceClassSize >= min_k` for every input—with three operational caveats: greedy field-by-field generalization is order-sensitive across $(q_1, \dots, q_d)$, `harden_shared_c29_export` emits `inputWaves`, `suppressedUnderMinUsers`, and `suppressedForKAnonymity` directly inside `privacyReport` (requiring count omission on public shared exports so `suppressedForKAnonymity == 1` cannot be differenced), and callers must project away non-QI fields (`constraints`, `waiverCount`) and rotate per-export `export_salt`. Across the 20-estate `H5.4` cross-join simulation (`465` cohorts with `userCount >= 10`):

| Export regime | Cohorts exported | Unique rate | Min eq. class $k$ | Cohort export retention |
|---|---:|---:|---:|---:|
| Baseline (`k_users >= 10` size-band only) | `465` | `99.14%` | `1` | `100.0%` |
| Mild coarsening (drop rare apps $< 3$, bi-weekly, `10-100`/`100+`) | `465` | `83.87%` | `1` | `100.0%` |
| **Hardened (`stripped + min_cohort_k = 3`)** | **`452`** (`62` gen., `13` supp.) | **`0.0%`** | **`3`** | **`97.20%`** |

Note that `97.20%` (`452/465`) measures exported cohort retention rather than QI attribute fidelity (`62` exported cohorts were generalized).

## Reproduce the checks

`verify.py` runs fully offline using pure Python 3.10+ stdlib; cloning the repo and installing `pyyaml`/`jsonschema` for `build_math.py --check` require network access:

```powershell
if (-not (Test-Path ~/avd-ops)) { git clone https://github.com/avd-ops/avd-ops.git ~/avd-ops }
Set-Location ~/avd-ops; git checkout -q main; git pull -q --ff-only
python3 -I math/004-digital-twin-headroom-and-privacy-bounds/verify.py
python3 -m pip install -q -r scripts/kb/requirements.txt
python3 scripts/math/build_math.py --check
```

Read the full proofs, `T4`/`T5` calibration tables, and audit notes in [`paper.md`](https://github.com/avd-ops/avd-ops/blob/main/math/004-digital-twin-headroom-and-privacy-bounds/paper.md), browse the collection index in [`math/CONTENTS.md`](https://github.com/avd-ops/avd-ops/blob/main/math/CONTENTS.md), and watch for the open problems next in the series (`O01`: stochastic logon-storm queueing bounds; `O02`: canary-lure detection bounds).
