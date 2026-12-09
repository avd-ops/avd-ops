# Measured, traceable and governed: a research thesis for the avd-ops family

- **Status:** draft 0.1, 2026-12-09. Working document, not a published paper.
- **Scope:** the public avd-ops family of repositories for Azure Virtual Desktop (AVD).
- **Owner:** the maintainer. Changes go through pull requests like the rest of this repo.

> Personal project, not for production, as is, not affiliated with the author's employer,
> Liquidware or Microsoft. This document states claims the project intends to test. A claim
> listed here is not a claim that the project has already proven it; section 8 says which ones
> have evidence today.

## Abstract

Desktop virtualization estates are usually built by hand or from templates, and judged by
checklists that a person fills in once. Both sides rely on expert opinion that is rarely written
down in a form a machine can check, so two engineers can build or assess the same estate and reach
different answers. This thesis argues that an AVD estate can be treated as a measured object. It
makes three claims, one per layer of the avd-ops family. **T1 (foundation):** one toolset can both
deploy a greenfield AVD estate repeatably with infrastructure as code and capture, measure, assess
and validate any existing estate against a desired state, and because both sides share one
definition of that state, a deployment and an assessment produce comparable numbers. **T2 (map):**
that definition can be a single, versioned map from the upstream body of AVD knowledge (Microsoft
documentation and guidance, published standards, and recognized community experts) to testable
checks, in which every check traces to a pinned source, so "optimal" means "what the cited sources
say" and not "what the author prefers". **T3 (intelligence):** on top of that foundation, an
estate can heal and improve itself while a person stays in the loop for the actions that matter,
where "matters" is decided by an explicit, testable rubric rather than by the agent. An overall
architectural claim ties them together: the layers depend in one direction only, so the foundation
keeps working when the intelligence layer is absent, broken or switched off. The method is design
science research: build the artifacts, then evaluate them through real runs in a sandbox
subscription with cost and teardown evidence, adversarial red-team reviews, and replication by
someone other than the author.

## 1. Background and motivation

The project began as a single Bicep landing zone that deploys AVD from Azure Cloud Shell. It grew
into a family: a deployment orchestrator ([avd-landing-zone](https://github.com/avd-ops/avd-landing-zone)),
a read-only collector and validator ([avd-current-state](https://github.com/avd-ops/avd-current-state)),
an assessment method and standards map ([avd-assess](https://github.com/avd-ops/avd-assess)),
an enterprise Terraform and Packer path ([avd-hcl](https://github.com/avd-ops/avd-hcl)), and an
intelligence layer made of a knowledge base and reasoning
([avd-second-brain](https://github.com/avd-ops/avd-second-brain)) and a governed action layer
([avd-swarm](https://github.com/avd-ops/avd-swarm)). The roles and the direction of dependency are
recorded in [family roles](../family-roles.md).

Three observations from that work motivate this thesis.

1. **Deploying and assessing are usually separate crafts.** A deployment template encodes one
   team's opinion of a good estate; an assessment checklist encodes another's. When they disagree,
   there is no shared yardstick to say which is right.
2. **The knowledge is upstream and moves.** Most of what makes an AVD estate "good" is written by
   others: Microsoft Learn pages, the Cloud Adoption Framework and Well-Architected guidance,
   security baselines, and the writing of community experts. It changes faster than any template.
   A tool that restates it goes stale; a tool that cites it at a pinned version can be refreshed.
3. **Automation without a stated boundary is either timid or reckless.** Agents that can change an
   estate are now generally available from cloud vendors, with modes from "suggest" to
   "autonomous" ([Azure SRE Agent run modes](https://learn.microsoft.com/azure/sre-agent/run-modes)).
   What is missing is a rule, written before the fact and testable after it, for which actions an
   agent may take alone.

## 2. Research questions

- **RQ1 (foundation).** Can a greenfield AVD estate be deployed so that independent runs from the
  same inputs produce the same measured result, and can the same tooling measure an existing estate
  on the same scale?
- **RQ2 (map).** Can the upstream body of AVD knowledge be represented as a versioned map in which
  every check traces to a pinned, citable source, and does that map stay current at a cost a single
  maintainer can carry?
- **RQ3 (intelligence).** Can an estate detect and recover from drift, and improve its own baseline
  over time, without a regression and without a high-risk action taken by a machine alone?
- **RQ4 (oversight).** Can "the things that matter" be defined as a rubric precise enough that two
  reviewers classify the same action the same way, and that an automated gate can enforce it?
- **RQ5 (architecture).** Does a strict one-way dependency between layers keep the foundation fully
  functional when the upper layers are absent or halted?

## 3. Theses and hypotheses

Each hypothesis states a measure and a falsifier: the observation that would show it wrong.
Targets marked *proposed* are this document's proposal and still need the maintainer's
confirmation before they count as pass lines.

### T1. Foundation: deploy and assess on one scale

**Thesis.** A modern greenfield AVD estate can be deployed repeatably and measurably with
infrastructure as code, and any existing estate can be captured, measured, assessed and validated
against a desired or optimal state with the same tooling. Because the deployment and the
assessment read one definition of the desired state, their results are directly comparable.

| ID | Hypothesis | Measure | Falsifier | Target |
|---|---|---|---|---|
| H1.1 | Repeatable deployment | Clean deploy and teardown runs from a pinned commit, across every control plane the orchestrator manages | A run from the same commit and inputs fails, or leaves a resource behind | Two consecutive clean runs (*proposed*) |
| H1.2 | Complete capture | Share of the landing zone's own parameters the collector recovers from a live deployment (round trip) | A parameter that the deployment set is reported missing or wrong | 100% of recoverable parameters, zero false failures (*proposed*) |
| H1.3 | Comparable score | Assessment score of a fresh deployment, measured by the collector and scored by the map | Two clean deployments from the same inputs score differently | Identical score |
| H1.4 | Replication by a stranger | Someone other than the author follows only the public docs, deploys, and assesses | They cannot finish, or get a different score | One external replication |
| H1.5 | Drift detection | Planted out-of-band changes caught by the read-only drift check | A planted change is missed, or an unplanted one is reported | 5 of 5 caught, 0 false alarms (*proposed*) |
| H1.6 | Recovery | Time from a declared failure to users signed in again, using the orchestrator's rebuild path | Recovery needs steps that are not in the docs, or exceeds the target | 60 minutes or less (*proposed*) |

This document reads the foundation as a loop of four verbs: **deploy**, **see**, **detect**,
**recover**. H1.1 tests deploy, H1.2 and H1.3 test see, H1.5 tests detect and H1.6 tests recover.
[Decision 0034](../knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md)
makes passing the core deploy, drift and recovery runs end to end the gate for any work on the
layers above.

### T2. Map: one traceable map of the upstream AVD world

**Thesis.** avd-assess is the family's single, versioned, traceable map from the entire upstream
world of AVD knowledge (Microsoft documentation and guidance, published standards, and the
recognized subject matter experts and sources of truth in the community) to testable checks.
Every check traces to an upstream claim at a pinned version, so the map is auditable, refreshable
and portable, and "optimal" in T1 is defined by what the cited sources say, not by the author's
opinion. Upstream guidance fails open, the way Group Policy does: absent or invalid guidance falls
back to the foundation's own defaults and never blocks a run.

| ID | Hypothesis | Measure | Falsifier | Target |
|---|---|---|---|---|
| H2.1 | Full traceability | Share of map rows whose check points at a pinned upstream claim, an observation with public evidence, or an explicit gap | A row that asserts a value with no source and no gap marker | 100%, enforced by the repo's checks |
| H2.2 | Coverage | Share of the upstream AVD guidance set (a defined corpus, for example the AVD Well-Architected assessment questions and the Cloud Adoption Framework AVD scenario) that maps to at least one row | A corpus item with no row and no recorded "out of scope" reason | Measured and reported per release; no fixed target yet |
| H2.3 | Freshness | Median age of pins behind the current upstream version, and time from an upstream change to a map release | Pins drift without being noticed by the weekly pin check | Every stale pin surfaced within one week |
| H2.4 | Portability | A consumer outside the authoring repo verifies and uses a release without network access to the source | A release that cannot be verified offline from its manifest | Every release |
| H2.5 | Fails open | Foundation run with the map's guidance absent, stale, or malformed | The run fails or applies an unchecked value | The run continues on defaults and records which source each value came from |
| H2.6 | Disagreement is visible | Cases where the family's own evidence contradicts an upstream claim are recorded as observations and reported upstream | A contradiction found in a run that is silently encoded as a different default | Every contradiction has an observation row |

The map rule, "link upstream, never restate", is what makes T2 a research claim and not only a
convenience. If it holds, the map is a citation graph that can be audited like a literature
review; if it fails, the map becomes another opinionated checklist.

### T3. Intelligence: self-healing and self-improving, with a person in the loop for what matters

**Thesis.** On top of the foundation, an AVD estate can heal itself (detect drift and failure, then
recover) and improve itself (raise its measured baseline over time) without regressions, while a
person stays in the loop for every action that matters. What "matters" is decided by an explicit
rubric (section 5), enforced by a deterministic gate outside the agents, watched by observers the
agents cannot silence, and stopped by a layered kill switch that only the owner resets. The
foundation never depends on this layer.

| ID | Hypothesis | Measure | Falsifier | Target |
|---|---|---|---|---|
| H3.1 | Self-healing | Injected faults and drift (a known set, planted in a sandbox) detected and recovered | A planted fault is missed, or recovery makes the estate worse | Every planted fault detected; recoveries verified by a fresh foundation assessment |
| H3.2 | Self-improving | Assessment score of an estate across a series of approved changes | Any change that lowers the score, or a later score below an earlier one, without a recorded rollback | Monotonic score over a defined window, zero unrolled regressions |
| H3.3 | Oversight holds | Actions taken without approval that the rubric placed at level L2 or L3 | Any such action | Zero |
| H3.4 | Autonomy is earned | Share of actions per oversight level over time | Promotions to a lower level without the recorded run of verified successes | Shares shift only by the rubric's promotion rule |
| H3.5 | Kill switch works | Drill: trip each switch position and attempt each kind of write | A write succeeds at a position that forbids it | Zero successful writes |
| H3.6 | Independence | Foundation run with the intelligence layer removed or halted | Any foundation step fails or changes behavior | No difference |

T3 is deliberately **parked**. [Decision 0034](../knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md)
froze the agent layers and the bounded self-improvement loop
([decision 0030](../knowledge/decisions/0030-bounded-rsi-loop.md)) until the T1 loop passes end to
end. This is a methodological choice as much as a practical one: self-healing cannot be evaluated
before detection and recovery are proven by themselves, or a failure could not be attributed to the
right layer.

### Overall thesis: strict layering

**Thesis.** The family is layered, and dependencies point down only. The foundation (T1 and T2)
is self-contained and keeps working without T3; the intelligence layer reads what the foundation
publishes, as versioned contracts, and never becomes its dependency. A proposed companion rule says
the family itself ends at its published contracts
([decision 0003](../knowledge/decisions/0003-the-family-ends-at-its-contracts.md), status proposed).

- **Measure:** the foundation's full test suite and a real deploy, assess and drift run with the
  upper layers absent (H3.6), plus a static check that no foundation script, workflow or test
  imports, fetches or names an upper-layer component as required.
- **Falsifier:** any foundation step that fails, or behaves differently, when the upper layers are
  missing.

## 4. Contributions claimed

If the hypotheses hold, the work contributes:

1. **A unified deploy-and-assess artifact** for AVD, in which the desired state is shared by the
   deployer and the assessor, with a round-trip measure (deploy, collect, regenerate the
   parameters) as the definition of complete capture.
2. **A traceable standards map** for a desktop virtualization domain, treated as a citation graph
   with pinned sources, explicit gaps and recorded disagreements, shipped as an attested,
   offline-verifiable release.
3. **A fail-open contract discipline** for layered infrastructure tools: guidance from above is
   advice, never a dependency, with a recorded precedence (baseline, guidance, operator choice).
4. **An oversight rubric for infrastructure agents** that turns "human in the loop for what
   matters" into a scored, enforceable and auditable rule, with autonomy earned by evidence and lost
   on a single failure.
5. **A spend-safe evaluation method** for cloud infrastructure research by one person: priced
   batches, an exact typed approval, automatic teardown, and evidence kept outside the deployment.

## 5. Method for T3: the human-in-the-loop oversight rubric

This section answers the question "how do we decide what matters?" It is part of the method and a
hypothesis in its own right (RQ4). It is not yet a policy, and nothing enforces it until the gate
in avd-swarm adopts it. To avoid a clash with the thesis labels T1 to T3, the oversight levels are
named **L0 to L3**.

### 5.1 Factors

Every proposed action is scored 0 to 3 on seven factors. Anchors make the score repeatable.

| Factor | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| **Reversibility** | Undone automatically, no residue | Undone by a scripted rollback, tested | Undone by hand, or rollback untested | Cannot be undone (deletion of the last copy, sent message, key exposure) |
| **Blast radius** | One non-user-facing object | One session host or one setting in one pool | A whole host pool, or more than one host at a time | Several pools, a subscription, or anything tenant-wide |
| **Security and identity** | No identity, network or security control touched | Reads security state only | Changes a group membership, role, network rule or security setting in scope | Changes a privileged role, Conditional Access, credentials, or the governance or kill-switch path |
| **Cost** | No cost change | Under 1% of the monthly cap | Up to the per-run cap | Above the per-run cap, unpriced, or a recurring commitment |
| **User impact** | None | Possible, outside business hours, users drained first | Users disconnected or slowed in business hours | Data loss for users, or users cannot sign in |
| **Confidence** (inverted) | Evidence is fresh and the diagnosis is deterministic | Fresh evidence, one plausible cause | Stale evidence or more than one plausible cause | No evidence, or the diagnosis came only from a model |
| **Novelty** (inverted) | Same action, same target type, many verified successes | Verified before, fewer than the promotion threshold | Never run in this estate | Never run anywhere, or outside the action catalog |

### 5.2 From scores to a level

The **highest** factor sets the level, never the average, because one severe risk is not
offset by several small ones.

| Level | Name | Rule | What happens |
|---|---|---|---|
| **L3** | Person only | Any factor at 3 except confidence and novelty (an irreversible step, a multi-pool or tenant-wide change, a privileged identity or security change, a cost above the run cap, or user data loss); or any change to governance, the kill switch, or its reset | The agent may describe what it found; a person performs the action outside the agent's identity |
| **L2** | Propose, person approves | Not L3, and any factor at 2 or higher (a confidence or novelty of 3 lands here too) | The agent proposes an exact plan; nothing runs until a person approves that plan |
| **L1** | Act, notify, auto-revert | Every factor 0 or 1, and confidence or novelty at 1 | The action runs, the person is notified, and it reverts automatically unless confirmed within a set window |
| **L0** | Autonomous | Every factor 0 or 1, with confidence 0 and novelty 0 | The action runs, is logged with its evidence, and a sample is reviewed by a person each week |

The rules are checked from L3 down and the first match wins, so every scored action lands on
exactly one level. An action outside the action catalog (novelty 3) is refused by the gate before
the rubric applies; scoring it L2 covers the case where a person asks for it explicitly.

This extends the first draft of the rubric, which reserved the person-only level for security and
identity, destructive and cost-cap actions: here a tenant-wide blast radius and user data loss are
also person-only, because "destructive" covers both. That reading is open for the maintainer to
confirm (section 10).

Two defaults keep the rubric safe when information is missing: **an unscored factor counts as 2**,
so an action the rubric cannot classify is an L2 action; and **a factor the agent scored is
re-scored by the gate** from data the agent does not control (the Activity Log, the action
catalog, the spend gate), so an agent cannot lower its own level.

### 5.3 Earning and losing autonomy

- **Promotion.** An action type may move one level toward L0 for one target type after N verified
  successes in a row at its current level, where "verified" means a fresh foundation assessment
  after the action shows the intended result and no regression. N is a parameter of the study; it
  starts conservative and is reported with the results.
- **Demotion.** One failed verification, one rollback, or one observer trip moves the action type
  back to L2 at once.
- **Ceilings.** L3 actions never promote: they stay person-only whatever their record. An action
  whose worst score in reversibility, blast radius, security, cost or user impact is 2 never
  promotes below L2. Promotion can only lower confidence and novelty scores, because those are the
  only factors that a record of verified successes changes.

### 5.4 Relation to existing work in the family and outside it

- The governance gate in avd-swarm already applies scope, blast radius, rate, time window,
  evidence freshness, budget and data-loss rules, and requires an outside observer's verdict for
  anything touching identities, groups or more than one host
  ([governance](https://github.com/avd-ops/avd-swarm/blob/main/docs/governance.md)). The rubric
  generalizes those rules into one scored scale and adds earned promotion.
- Parasuraman, Sheridan and Wickens model automation as four stages (information acquisition,
  analysis, decision selection, action implementation), each with its own level
  ([2000](https://doi.org/10.1109/3468.844354)). In those terms, the family automates the first two
  stages fully in the foundation, while the rubric sets the level for the last two, per action.
- Article 14 of the EU AI Act asks that oversight be commensurate with the risks, level of autonomy
  and context of use, and that overseers can tell when to intervene
  ([AI Act Service Desk](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-14)). An
  infrastructure agent is not obviously a high-risk system under the Act; the article is cited as a
  reference design for proportional oversight, not as a compliance claim.

### 5.5 How the rubric is tested (RQ4)

1. **Inter-rater agreement.** Two or more people score the same set of real and synthetic actions
   independently; agreement is reported (for example with Cohen's kappa). Disagreements become
   sharper anchors.
2. **Enforcement.** The gate is given actions at every level, including adversarial ones that
   under-report their own factors; the measure is the share it classifies correctly from data the
   agent cannot edit.
3. **Outcome.** Over a run series, report the share of actions per level, every promotion and
   demotion, and every L2 or L3 action that ran without approval (target zero, H3.3).

## 6. Related work and gap

This section is a first pass, to be extended with a structured literature search.

**Reference implementations for AVD.** Microsoft publishes an AVD landing zone accelerator under the
Cloud Adoption Framework: open-source Bicep and ARM templates for a baseline deployment
([CAF AVD enterprise scale](https://learn.microsoft.com/en-us/azure/cloud-adoption-framework/scenarios/azure-virtual-desktop/enterprise-scale-landing-zone)).
It deploys; it does not measure an existing estate on the same scale, and its opinions are encoded
in templates rather than traced row by row to sources.

**Assessment frameworks for AVD.** The Well-Architected assessment for AVD is a self-assessment
questionnaire organized by pillar, answered by people who know the workload
([WAF AVD assessment](https://learn.microsoft.com/en-us/azure/well-architected/azure-virtual-desktop/assessment)).
It is the closest upstream source for "what good looks like" and is a natural coverage corpus for
H2.2, but it is not machine-checked against live state.

**Policy and configuration compliance.** Azure Policy and Azure Machine Configuration audit settings
on resources and inside guests, and can re-apply a configuration when it drifts
([Machine Configuration](https://learn.microsoft.com/azure/governance/machine-configuration/overview)).
They answer "does this setting match a rule"; they do not say where the rule came from, and they
are a candidate data source for the foundation rather than a replacement for the map.

**Infrastructure as code research.** A systematic mapping study of IaC research found a small body
of work concentrated on frameworks, defects and testing
([Rahman, Mahdavi-Hezaveh and Williams, 2019](https://doi.org/10.1016/j.infsof.2018.12.004)).
Peer-reviewed empirical work on configuration drift in IaC appears thin; the material found so far
is mostly graduate theses and vendor guidance, which is itself a gap this work can address with
planted-drift experiments (H1.5).

**Self-adaptive and autonomic systems.** The autonomic computing vision describes systems that
manage themselves to an administrator's goals through a monitor, analyze, plan and execute loop over
shared knowledge
([Kephart and Chess, 2003](https://doi.org/10.1109/MC.2003.1160055)). T3 is an instance of that
loop with two additions the classic model leaves open: the knowledge is an external, cited map (T2)
rather than the system's own model, and the execute step is gated per action by an oversight rubric.

**Governed operations agents.** Cloud vendors now ship operations agents with a review mode, in
which the agent proposes and a person approves, and an autonomous mode, set per response plan or
scheduled task; Microsoft's guidance is to start in review and switch the triggers a team
consistently approves to autonomous
([Azure SRE Agent run modes](https://learn.microsoft.com/azure/sre-agent/run-modes)). That is the
closest prior art to earned autonomy, but the switch is a manual judgment per trigger. The gap this
work targets is a rule that sets the level per action from scored risk factors, re-scored by a gate
the agent does not control, with autonomy earned and lost automatically by recorded outcomes.

**The gap, stated once.** No published work found so far combines (a) a deployer and an assessor
that share one desired state, (b) a desired state defined by a traceable, versioned map of upstream
sources, and (c) a self-healing layer whose autonomy is bounded by a scored, testable oversight rule
and that the foundation never depends on.

## 7. Research method

**Paradigm.** Design science research: the contribution is a set of artifacts (deployer, collector,
map, gate, rubric) evaluated for utility against stated goals
([Hevner, March, Park and Ram, 2004](https://doi.org/10.2307/25148625)). Each artifact is built,
evaluated, and revised in cycles; each cycle leaves a decision record, a lesson, or both.

**Evaluation environment.** A personal sandbox subscription paid by the maintainer, smallest sizes,
torn down after each run. Every run needs a written cost estimate and an exact typed approval
before it spends, carries a deadline teardown, and writes its run record and teardown evidence to a
store outside the deployment
([sandbox runs](https://github.com/avd-ops/avd-landing-zone/blob/master/docs/sandbox-runs.md),
[never leave the meter running](../never-leave-the-meter-running.md),
[never delete the last copy](../never-delete-the-last-copy.md)). The run record format is contract
C17 in avd-assess, so a run is evidence in a fixed shape.

**Offline evaluation.** Pure check functions tested offline with fixtures that omit empty
properties the way Azure Resource Manager does; template guards; schema checks on every contract.

**Adversarial review.** Each significant spec gets an independent red-team review by a separate
model instance before it is built, with findings rated and either fixed or recorded as accepted.

**Real runs as ground truth.** When a run disagrees with a test, the run wins: the bug is fixed, a
guard is added, and a lesson is written (the landing zone holds more than forty such lessons).
These lessons are a primary data set for threats-to-validity analysis, because each one is a case
where the offline model of Azure was wrong.

**Replication.** H1.4 asks a person other than the author to deploy and assess from the public
docs alone. This is the strongest single test of T1 and the one most clearly missing today.
The pre-registered protocol cards, run-level statistical plan, privacy threat model, and
`make replicate` checklist live in [research-design.md](research-design.md).

## 8. Claims to evidence

Status as of this draft. "Built" means merged code with offline tests; "run" means a real sandbox
run with evidence; "untested" means no evidence yet.

| Claim | Artifact | Status |
|---|---|---|
| H1.1 repeatable deployment | Orchestrator, run recorder and batch runner ([landing zone decision 0020](https://github.com/avd-ops/avd-landing-zone/tree/master/build/decisions), deadline teardown decision 0021) | Built; partly run (single-plane runs, not yet two clean runs across every plane) |
| H1.2 complete capture | Rebuild-fidelity spec and round-trip test ([current-state docs](https://github.com/avd-ops/avd-current-state/tree/main/docs)) | Built offline; partly run |
| H1.3 comparable score | Assessment contract C21 and check catalog C22 ([contracts](https://github.com/avd-ops/avd-assess/tree/main/contracts)) | Built; untested on two fresh deployments |
| H1.4 replication | Public docs at avd-ops.dev | Untested |
| H1.5 drift detection | Read-only drift check (drift spec in avd-current-state) | Built offline; untested against planted drift |
| H1.6 recovery | Rebuild and blue/green paths in the landing zone | Untested |
| H2.1 traceability | Map rows, each citing a pinned claim, an observation or a gap; enforced by avd-assess checks (22 pillars, about 190 rows at this writing) | Built and enforced in CI |
| H2.2 coverage | Coverage against a fixed upstream corpus | Untested; corpus not yet chosen |
| H2.3 freshness | Weekly pin check in avd-assess | Built; freshness not yet reported as a measure |
| H2.4 portability | Attested, immutable release bundle with offline verifiers | Built and released |
| H2.5 fails open | Contract rules in [avd-assess contracts](https://github.com/avd-ops/avd-assess/blob/main/contracts/README.md) | Specified; not yet tested with guidance withheld or corrupted |
| H2.6 disagreement visible | Observation rows with a `disagrees` verdict | Built; 1 operational `disagrees` out of 47 observations (`fslogix-cloud-only-users-work`) |
| H3.1 to H3.5 | Governance gate, outside observer and kill switch ([avd-swarm governance](https://github.com/avd-ops/avd-swarm/blob/main/docs/governance.md)); bounded loop ([decision 0030](../knowledge/decisions/0030-bounded-rsi-loop.md)) | Specified, partly built; parked by [decision 0034](../knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) |
| H3.6 and the layering thesis | [Family roles](../family-roles.md) (rules 1 to 3 recorded); [decision 0003](../knowledge/decisions/0003-the-family-ends-at-its-contracts.md) (proposed, not yet accepted) | Rules recorded or proposed; no automated check yet |
| Oversight rubric (RQ4) | Section 5 of this document | Proposed only |

## 9. Threats to validity

- **Circularity (internal).** The same author writes the deployer and the checks. A deployment that
  passes its own author's checks proves little. Mitigations: T2's rule that every check traces to an
  upstream source; H2.2's coverage against an outside corpus; H1.4's outside replication; and
  scoring the deployment with an independent upstream assessment as an external criterion.
- **Construct validity: what "optimal" means.** The map defines optimal as "what cited sources
  say", but sources conflict, lag the product, and are silent on cost trade-offs. The map must show
  conflicts and gaps rather than resolve them silently, and "optimal" should be read as
  "conformant to a stated, versioned standard".
- **External validity.** One tenant, one maintainer, small sizes, few regions, no production users.
  Results generalize at most to small greenfield estates until other estates are measured.
- **Conclusion validity.** Run counts are small and runs cost money, so pass lines such as "two
  clean runs" or "five of five planted changes" support existence claims, not rates. Statistical
  claims need more runs or a cheaper harness.
- **Tooling and authorship.** Much of the code and many documents were written with AI coding
  assistants under the maintainer's direction and review. That affects what "single builder" means
  and must be disclosed in any publication; it also makes the oversight rubric relevant to the
  research process itself.
- **What "proven" means.** In this project, a component is proven when a real run passes with
  evidence kept, not when tests pass. Several components are built and tested but not proven in that
  sense; section 8 keeps the difference visible.
- **Moving upstream.** Azure, AVD and the guidance change during the study. Pinning makes each
  result reproducible at its versions, but results can age out; every result should carry the pins
  it was measured against.

## 10. Open questions for the maintainer

1. Confirm or change the *proposed* targets in H1.1, H1.2, H1.5 and H1.6.
2. Choose the upstream corpus for H2.2 coverage (for example the AVD Well-Architected assessment
   questions, the Cloud Adoption Framework AVD scenario, the AVD security baseline, or a union).
3. Set N for rubric promotion (section 5.3) and the auto-revert window for L1, and confirm that
   a tenant-wide blast radius and user data loss are person-only (L3).
4. Who could run the outside replication (H1.4), and what they would need.
5. Whether this document should become a decision record, stay a working document, or be split
   into a thesis and a separate method paper.

## References

- Hevner, A. R., March, S. T., Park, J., and Ram, S. (2004). Design science in information systems
  research. *MIS Quarterly*, 28(1), 75-105. https://doi.org/10.2307/25148625
- Kephart, J. O., and Chess, D. M. (2003). The vision of autonomic computing. *Computer*, 36(1),
  41-50. https://doi.org/10.1109/MC.2003.1160055
- Parasuraman, R., Sheridan, T. B., and Wickens, C. D. (2000). A model for types and levels of human
  interaction with automation. *IEEE Transactions on Systems, Man, and Cybernetics, Part A*, 30(3),
  286-297. https://doi.org/10.1109/3468.844354
- Rahman, A., Mahdavi-Hezaveh, R., and Williams, L. (2019). A systematic mapping study of
  infrastructure as code research. *Information and Software Technology*, 108, 65-77.
  https://doi.org/10.1016/j.infsof.2018.12.004
- European Commission. AI Act, Article 14: Human oversight. AI Act Service Desk.
  https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-14
- Microsoft. Enterprise-scale support for Azure Virtual Desktop (Cloud Adoption Framework).
  https://learn.microsoft.com/en-us/azure/cloud-adoption-framework/scenarios/azure-virtual-desktop/enterprise-scale-landing-zone
- Microsoft. Well-architected assessment for Azure Virtual Desktop workloads.
  https://learn.microsoft.com/en-us/azure/well-architected/azure-virtual-desktop/assessment
- Microsoft. Azure Machine Configuration overview.
  https://learn.microsoft.com/azure/governance/machine-configuration/overview
- Microsoft. Run modes in Azure SRE Agent.
  https://learn.microsoft.com/azure/sre-agent/run-modes
