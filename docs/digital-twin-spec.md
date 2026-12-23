# Digital Twin Specification: State & Simulation Twin, Admin Digital Twin, and Ephemeral Execution Twin

Status: proposed (2026-11-28).

> [!NOTE]
> Personal community research project, not for production, provided "as is" with no warranty, and not affiliated with the author's employer, Liquidware, ServiceNow, or Microsoft.

This specification defines how the **Digital Twin** concept fits across the `avd-ops` toolkit (`avd-current-state`, `avd-assess`, `avd-migrate`, `avd-benchmark`, `avd-remediate`, `avd-security`, `avd-second-brain`, and `avd-swarm`) without violating [family roles](family-roles.md), [never leave the meter running](never-leave-the-meter-running.md), or `avd-swarm`'s contract boundaries.

---

## 1. Core Design: Two Infrastructure Tiers + One Admin Twin

To keep simulation cheap, deterministic, and safe, the digital twin is split into three distinct layers:

1. **Tier A — State & Simulation Twin (100% offline, \$0 Azure spend):**
   - A contract-driven dependency and capacity model built from redacted `C11` (`avd-current-state`), `C14` (`avd-migrate`), `C25` (`avd-benchmark`), `C27` (`avd-assess` / `avd-remediate`), `C34` (`avd-security`), and `C18` (`avd-second-brain`) contracts.
   - Models the AVD/Desktop DevOps graph (`identity → group → host pool → session host → FSLogix storage → VNet / Key Vault / Intune policy`) alongside empirical `C25` performance curves (`multisession-density`, `storage-fslogix-io`, `host-logon-storm`, `control-plane-autoscale`, `bcdr-profile-recovery`).
2. **Tier B — Ephemeral Execution Twin (real Azure, spend-gated):**
   - A short-lived, isolated lab stamp (`avd-sandbox` / `avd-landing-zone` + `avd-benchmark -Mode SandboxBatch`) spun up **only** with explicit `go batch <id> $<total>` approval when static simulation cannot prove an OS, WDOT, Defender, or FSLogix behavior change.
   - Proposed in-session user-workload component: [Windows User Digital Twin Specification](user-digital-twin-spec.md) (`requires-ephemeral-twin`; standalone offline `cmu-sei/GHOSTS` primary plus optional Track 2 LOB replay and Track 3 single-session canary UX spikes, parked behind maintainer review and `go batch <id> $<total>` spend approval).
3. **Admin Digital Twin (private `vault/` only, read-only recommender):**
   - An explicit, inspectable model of operator constraints and decision history anchored to Git-reviewed `C18` lifecycle records ("why this was built and what was rejected"), `C10` action outcomes (approvals, rejections, maintenance windows), and standing safety rules (such as `notDrainedByOthers`).
   * **Hard boundary:** The Admin Digital Twin filters, ranks, and flags anomalies; it **never** acts as an auto-approval proxy.

---

## 2. How Each Repository Connects

| Repository | Role in the Digital Twin | What It Supplies / Consumes |
|---|---|---|
| **`avd-current-state`** | **Sensor & Sync Layer** | Supplies raw topology (`rebuild/rebuild-map.json`), redacted `C11` facts (`avd_current_state_facts.ps1`), `C21` readiness checks, and scheduled drift deltas (`avd_current_state_drift.ps1`) so the twin stays anchored to live Azure state. |
| **`avd-assess`** | **Standards & Empirical Corpus** | Supplies `C15` fact register IDs, experience gates, and the public `C25` benchmark corpus. |
| **`avd-migrate`** | **Design-Time Twin ("What-If" Before Deploy)** | Replays 28-day `C27` measured usage against proposed `C14` (`tp-01`) target states and `C25` curves before `avd-landing-zone` deploys, forecasting logon-storm `p95` times, idle host hours, and `BasicTenantToTenant` cutover dependencies. |
| **`avd-benchmark`** | **Physics Engine & Calibration Loop** | Supplies empirical `C25` measurements that calibrate the State Twin; consumes minimal target specs from the twin when spinning up an Ephemeral Execution Twin (`-Mode SandboxBatch`, plus proposed in-session workloads in [user-digital-twin-spec.md](user-digital-twin-spec.md)). |
| **`avd-remediate`** | **Counterfactual Triage & Rollback Baseline** | Tests Path A / Path B (`C24`) / Path C (`avd-swarm`) remediations against the State Twin before proposing, checking `avd-second-brain` calibration envelopes (`logon p95 <= 30s`, `RTT p95 <= 100ms`) and providing a clean baseline for `<<<AVDREM-STATE ...>>>`. |
| **`avd-security`** | **Blast-Radius & Attack-Path Graph** | Feeds `C34` posture state into the twin graph to identify toxic lateral-movement paths (identity → host pool → FSLogix SMB → VNet/Key Vault) and support surgical containment. |
| **`avd-second-brain`** | **Memory & Admin Twin Store** | Holds `C18` lifecycle records, `C25` RAID logs, and private `vault/` Admin Twin preferences; passes cited `C11`/`C12` evidence named by `C15` fact register IDs upward. |
| **`avd-swarm`** | **Pre-Flight Simulator & Post-Action Verifier** | Uses the twin for pre-approval blast-radius diffs, consistent specialist fan-out snapshots, and post-action expected-vs-actual `C10` verification. Respects `avd-swarm` boundary rules: consumes facts via `avd-second-brain` (`C11`+`C15`), never raw `avd-current-state` packages or `C14` manifests directly, and re-reads live targets before any write. |

---

## 3. Security & Insider-Threat Use Cases

* **Valid-credential anomaly detection:** Pairing `avd_current_state_drift.ps1` with the Admin Digital Twin flags out-of-character admin changes (e.g., portal edits outside GitOps PRs, `avd-local-admin-change.kql` / `avd-tsclient-exfiltration.kql` shifts, or off-hours pool changes lacking a `C18` / `C25` RAID record).
* **Lateral-movement reachability:** Modeling the identity-to-storage-to-network graph answers which pools, FSLogix shares, or subnets a compromised account or session host can reach.
* **Limit:** Periodic `C11` twins do **not** replace real-time EDR/SIEM (Microsoft Sentinel, Defender for Endpoint/Cloud, Entra ID Protection) for fast in-session east-west pivoting.

---

## 4. Red Team & Invariants

| Threat / Failure Mode | Required Mitigation |
|---|---|
| **Stale or poisoned `C11` hiding real risk** | Enforce freshness TTLs (7 days for `C11`, 90 days for forensic `C12`); mark stale simulations `low-confidence`; always resolve live targets before any write. |
| **Admin Twin "boiling-the-frog" poisoning** | Anchor the Admin Twin strictly to Git-reviewed `C18` decisions and signed `C10` approval logs—never unsupervised behavioral learning that could normalize an insider's gradual drift. |
| **Tenant/PII leak into public contracts** | Public twin math and curves use redacted `C11`/`C25`/`C27` only; unredacted topology and Admin Twin data remain strictly inside the adopter's private `vault/`, enforced by fail-closed leak scanners. |
| **False confidence from offline simulation** | Explicitly tag every check as `provable-in-state-twin` vs. `requires-ephemeral-twin` (`SandboxBatch`). |
| **Twin output treated as auto-approval** | Twin outputs are advisory before/after impact diffs only; human approval in the `approve` environment and action preconditions remain mandatory. |

---

## 5. Build Phases

1. **Phase 1 (Offline State & Simulation Twin prototype — implemented in `scripts/digital_twin/`):** Pure offline module consuming redacted `C11` + `C25` + `C27` fixtures to compute deterministic host-drain impact and `tp-01` logon-storm envelope checks, with zero Azure spend, fail-closed redaction, and 7-day `C11` TTL enforcement. See [concepts/digital-twin.md](knowledge/concepts/digital-twin.md) and [decision 0031](knowledge/decisions/0031-digital-twin-architecture.md).
2. **Phase 2 (Design-time & Triage integration):** Wire twin checks into `avd-migrate` what-if previews and `avd-remediate` counterfactual validation.
3. **Phase 3 (Swarm & Security integration — after `avd-swarm` spec §9a step 3):** Expose twin blast-radius diffs to `avd-swarm` specialists, `C34` attack-path queries, and private `vault/` Admin Twin filtering.
