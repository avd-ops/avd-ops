# Source materials per topic

Reading lists for the topics in [tracker.md](tracker.md), under the rules in [README.md](README.md) section 5.

- **verified path:** the file exists at the linked commit (checked 2026-12-09). Repository links are pinned at a commit; cite them that way.
- **lead:** a suggestion to find and read. Not a citation. It becomes one only after the author reads it, adds it to Zotero and changes the state to `read`. Titles, authors and years of leads are unverified.
- **lead (in thesis references; not yet read for this topic):** cited in the thesis, but still to be read by the author for this topic.
- **Zotero key** and **Note** are for the author: the key from Zotero and a short note in his own words.

Add rows freely. Keep one table per topic so a source that serves two topics appears in both.

## Topic 01

**Repeatable, or just scripted?**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis §3 T1, H1.1, H1.3, H1.4](../thesis/thesis.md#t1-foundation-deploy-and-assess-on-one-scale) | thesis | verified path | | |
| [Research design §1 protocol cards and §5 replication checklist](../thesis/research-design.md) | thesis | verified path | | |
| [Deploy guide](https://github.com/avd-ops/avd-landing-zone/blob/e089ce24452d9ca59e9091bab05b2d46c4718184/docs/deploy.md) (avd-landing-zone `docs/deploy.md`) | family | verified path | | |
| [Sandbox runs](https://github.com/avd-ops/avd-landing-zone/blob/e089ce24452d9ca59e9091bab05b2d46c4718184/docs/sandbox-runs.md) (avd-landing-zone `docs/sandbox-runs.md`) | family | verified path | | |
| [Decision 0020: sandbox runs in the package](https://github.com/avd-ops/avd-landing-zone/blob/e089ce24452d9ca59e9091bab05b2d46c4718184/build/decisions/0020-sandbox-runs-in-the-package.md) (avd-landing-zone `build/decisions/0020-sandbox-runs-in-the-package.md`) | family | verified path | | |
| [Lesson 0020: hermetic harness](https://github.com/avd-ops/avd-landing-zone/blob/e089ce24452d9ca59e9091bab05b2d46c4718184/build/lessons/0020-hermetic-harness.md) (avd-landing-zone `build/lessons/0020-hermetic-harness.md`) | family | verified path | | |
| Search: reproducibility vs repeatability vs replicability (ACM artifact badging terms) | external | lead | | |
| Collberg and Proebsting (2016), "Repeatability in computer systems research", Communications of the ACM | external | lead | | |
| Hummer et al. (2013), "Testing idempotence for infrastructure as code", Middleware | external | lead | | |
| Search: Kief Morris, Infrastructure as Code (O'Reilly), on reproducible environments | external | lead | | |

## Topic 02

**One scale for deploy and assess**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis abstract and §4 contribution 1](../thesis/thesis.md) | thesis | verified path | | |
| [Research design §4 construct validity plan for C21 scoring](../thesis/research-design.md) | thesis | verified path | | |
| [Assessment spec](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/docs/assess-spec.md) (avd-assess `docs/assess-spec.md`) | family | verified path | | |
| [C21 assessment schema](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/contracts/schemas/assessment.schema.json) (avd-assess `contracts/schemas/assessment.schema.json`) | family | verified path | | |
| [Checks spec](https://github.com/avd-ops/avd-current-state/blob/2f3af4d68730ba925292ff7db775327e30ff5bc4/docs/checks-spec.md) (avd-current-state `docs/checks-spec.md`) | family | verified path | | |
| [Rebuild fidelity spec (round trip)](https://github.com/avd-ops/avd-current-state/blob/2f3af4d68730ba925292ff7db775327e30ff5bc4/docs/rebuild-fidelity-spec.md) (avd-current-state `docs/rebuild-fidelity-spec.md`) | family | verified path | | |
| [Family roles](../family-roles.md) (avd-ops `docs/family-roles.md`) | family | verified path | | |
| Search: desired state configuration and convergence (for example Burgess on CFEngine and promise theory) | external | lead | | |
| Search: Microsoft Learn, Well-Architected assessment for AVD (the external criterion named in the thesis) | external | lead | | |

## Topic 03

**Capturing a running estate without disturbing it**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis §3 T1 H1.2 and §9 external validity](../thesis/thesis.md#9-threats-to-validity) | thesis | verified path | | |
| [Research design §6 privacy threat model](../thesis/research-design.md) | thesis | verified path | | |
| [Local collector spec](https://github.com/avd-ops/avd-current-state/blob/2f3af4d68730ba925292ff7db775327e30ff5bc4/docs/local-collector-spec.md) (avd-current-state `docs/local-collector-spec.md`) | family | verified path | | |
| [Rebuild fidelity spec](https://github.com/avd-ops/avd-current-state/blob/2f3af4d68730ba925292ff7db775327e30ff5bc4/docs/rebuild-fidelity-spec.md) (avd-current-state `docs/rebuild-fidelity-spec.md`) | family | verified path | | |
| [Threat model](https://github.com/avd-ops/avd-current-state/blob/2f3af4d68730ba925292ff7db775327e30ff5bc4/docs/threat-model.md) (avd-current-state `docs/threat-model.md`) | family | verified path | | |
| [Reader identity (read-only app)](https://github.com/avd-ops/avd-current-state/blob/2f3af4d68730ba925292ff7db775327e30ff5bc4/docs/reader-identity.md) (avd-current-state `docs/reader-identity.md`) | family | verified path | | |
| [Lesson 0021: ARM omits empty properties](https://github.com/avd-ops/avd-landing-zone/blob/e089ce24452d9ca59e9091bab05b2d46c4718184/build/lessons/0021-arm-omits-empty-properties.md) (avd-landing-zone `build/lessons/0021-arm-omits-empty-properties.md`) | family | verified path | | |
| Search: observer effect in monitoring and measurement; passive vs active measurement | external | lead | | |
| Search: Azure Resource Graph and Azure Resource Manager read limits and throttling (Microsoft Learn) | external | lead | | |

## Topic 04

**Same-tenant DR as the free default**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis §3 T1 H1.6 and §8](../thesis/thesis.md#8-claims-to-evidence) | thesis | verified path | | |
| [Recovery spec](https://github.com/avd-ops/avd-landing-zone/blob/e089ce24452d9ca59e9091bab05b2d46c4718184/build/specs/recovery-spec.md) (avd-landing-zone `build/specs/recovery-spec.md`) | family | verified path | | |
| [Observation: recovery tiers not yet tested](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/observations/recovery-tiers-not-yet-tested.yaml) (avd-assess `observations/recovery-tiers-not-yet-tested.yaml`) | family | verified path | | |
| [Recovery (swarm side)](https://github.com/avd-ops/avd-swarm/blob/15dae8101c9bd9510f921d2f89aa43fa713197f4/docs/recovery.md) (avd-swarm `docs/recovery.md`) | family | verified path | | |
| [Swarm decision 0006: recovery tests and failover](https://github.com/avd-ops/avd-swarm/blob/15dae8101c9bd9510f921d2f89aa43fa713197f4/docs/decisions/0006-recovery-tests-and-failover.md) (avd-swarm `docs/decisions/0006-recovery-tests-and-failover.md`) | family | verified path | | |
| [Brain decision 0019: recovery runs through the swarm](https://github.com/avd-ops/avd-second-brain/blob/4ef89194e3dbab87347251f2c18f26466e699a02/docs/knowledge/decisions/0019-recovery-runs-through-the-swarm.md) (avd-second-brain `docs/knowledge/decisions/0019-recovery-runs-through-the-swarm.md`) | family | verified path | | |
| Search: Microsoft Learn, AVD business continuity and disaster recovery concepts | external | lead | | |
| Search: RTO and RPO definitions (for example ISO 22301 or NIST SP 800-34) | external | lead | | |

## Topic 05

**Cloud Shell as the operator console**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis §1 and §7 evaluation environment](../thesis/thesis.md#7-research-method) | thesis | verified path | | |
| [Cloud Shell conventions](../knowledge/getting-started/cloud-shell.md) (avd-ops `docs/knowledge/getting-started/cloud-shell.md`) | family | verified path | | |
| [Shell options](../knowledge/getting-started/shell-options.md) (avd-ops `docs/knowledge/getting-started/shell-options.md`) | family | verified path | | |
| [Decision 0006: run anywhere](../knowledge/decisions/0006-run-anywhere.md) (avd-ops `docs/knowledge/decisions/0006-run-anywhere.md`) | family | verified path | | |
| [Run anywhere](../run-anywhere.md) (avd-ops `docs/run-anywhere.md`) | family | verified path | | |
| [Lesson 0015: Cloud Shell ergonomics](https://github.com/avd-ops/avd-landing-zone/blob/e089ce24452d9ca59e9091bab05b2d46c4718184/build/lessons/0015-cloud-shell-ergonomics.md) (avd-landing-zone `build/lessons/0015-cloud-shell-ergonomics.md`) | family | verified path | | |
| Search: Microsoft Learn, Azure Cloud Shell overview and session limits | external | lead | | |
| Search: ephemeral and immutable infrastructure for operators; runbook design | external | lead | | |

## Topic 06

**What "proven" means**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis §8 claims to evidence and §9 "What proven means"](../thesis/thesis.md#8-claims-to-evidence) | thesis | verified path | | |
| [Research design §8 threats and audit trail](../thesis/research-design.md) | thesis | verified path | | |
| [Gold standards gap and standing rules](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/gaps/gold-standards.md) (avd-assess `gaps/gold-standards.md`) | family | verified path | | |
| [Evidence intake](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/evidence/README.md) (avd-assess `evidence/README.md`) | family | verified path | | |
| [avd-assess PR 109](https://github.com/avd-ops/avd-assess/pull/109): observation epistemology split, unproven C25 files quarantined | family | verified path | | |
| [Roadmap maturity labels (proven, pre-beta, design)](../knowledge/roadmap/README.md) (avd-ops `docs/knowledge/roadmap/README.md`) | family | verified path | | |
| Search: technology readiness levels (NASA TRL) as a claim ladder | external | lead | | |
| Search: levels of evidence (evidence-based medicine evidence hierarchy) | external | lead | | |

## Topic 07

**A map of the upstream AVD world**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis §3 T2, H2.1, H2.3, H2.4](../thesis/thesis.md#t2-map-one-traceable-map-of-the-upstream-avd-world) | thesis | verified path | | |
| [Dimension register (the map rows)](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/dimensions.yaml) (avd-assess `dimensions.yaml`) | family | verified path | | |
| [Pillars](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/pillars.yaml) (avd-assess `pillars.yaml`) | family | verified path | | |
| [Weekly pin check](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/scripts/check_pins.py) (avd-assess `scripts/check_pins.py`) | family | verified path | | |
| [Distribution spec (attested release bundle)](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/docs/distribution-spec.md) (avd-assess `docs/distribution-spec.md`) | family | verified path | | |
| [Method check (traceability in CI)](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/tests/check_method.py) (avd-assess `tests/check_method.py`) | family | verified path | | |
| [Brain decision 0011: upstream sources](https://github.com/avd-ops/avd-second-brain/blob/4ef89194e3dbab87347251f2c18f26466e699a02/docs/knowledge/decisions/0011-family-format-upstream-sources.md) (avd-second-brain `docs/knowledge/decisions/0011-family-format-upstream-sources.md`) | family | verified path | | |
| Klein et al. (2014), "Scholarly context not found: one in five articles suffers from reference rot", PLOS ONE | external | lead | | |
| Search: Software Heritage archive and Internet Archive for pinning software and web sources | external | lead | | |

## Topic 08

**Failing open like Group Policy**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis §3 T2 H2.5 and overall layering thesis](../thesis/thesis.md#overall-thesis-strict-layering) | thesis | verified path | | |
| [Contract rules (upstream input fails open)](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/contracts/README.md) (avd-assess `contracts/README.md`) | family | verified path | | |
| [Decision 0003: the family ends at its contracts (proposed)](../knowledge/decisions/0003-the-family-ends-at-its-contracts.md) (avd-ops `docs/knowledge/decisions/0003-the-family-ends-at-its-contracts.md`) | family | verified path | | |
| [Family roles](../family-roles.md) (avd-ops `docs/family-roles.md`) | family | verified path | | |
| Search: Microsoft Learn, Group Policy processing and precedence (local, site, domain, OU) | external | lead | | |
| Search: fail-open vs fail-closed in safety and security engineering | external | lead | | |

## Topic 09

**Gold standards**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis §3 T2 H2.6 and §9 construct validity](../thesis/thesis.md#9-threats-to-validity) | thesis | verified path | | |
| [Gold-standard registry (`rtt-to-region` entry and its history)](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/gold-standards.yaml) (avd-assess `gold-standards.yaml`) | family | verified path | | |
| [Gold standards gap and rules](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/gaps/gold-standards.md) (avd-assess `gaps/gold-standards.md`) | family | verified path | | |
| [Observation: region latency from the user](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/observations/region-latency-from-the-user.yaml) (avd-assess `observations/region-latency-from-the-user.yaml`) | family | verified path | | |
| [avd-assess PR 109](https://github.com/avd-ops/avd-assess/pull/109): the demotion | family | verified path | | |
| Search: reference standard and gold standard in diagnostic accuracy research (for example the STARD guidelines) | external | lead | | |

## Topic 10

**The dictionary problem**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Contracts and their rules](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/contracts/README.md) (avd-assess `contracts/README.md`) | family | verified path | | |
| [C15 fact register](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/contracts/fact-register.json) (avd-assess `contracts/fact-register.json`) | family | verified path | | |
| [Brain decision 0005: one schema registry and fact register](https://github.com/avd-ops/avd-second-brain/blob/4ef89194e3dbab87347251f2c18f26466e699a02/docs/knowledge/decisions/0005-one-schema-registry-and-fact-register.md) (avd-second-brain `docs/knowledge/decisions/0005-one-schema-registry-and-fact-register.md`) | family | verified path | | |
| [Brain decision 0021: foundation contracts live in avd-assess](https://github.com/avd-ops/avd-second-brain/blob/4ef89194e3dbab87347251f2c18f26466e699a02/docs/knowledge/decisions/0021-foundation-contracts-live-in-avd-assess.md) (avd-second-brain `docs/knowledge/decisions/0021-foundation-contracts-live-in-avd-assess.md`) | family | verified path | | |
| [Decision 0003: the family ends at its contracts (proposed)](../knowledge/decisions/0003-the-family-ends-at-its-contracts.md) (avd-ops `docs/knowledge/decisions/0003-the-family-ends-at-its-contracts.md`) | family | verified path | | |
| Search: consumer-driven contracts (Ian Robinson, 2006) and contract testing | external | lead | | |
| Semantic Versioning 2.0.0 specification (semver.org) | external | lead | | |
| Search: JSON Schema specification and schema evolution | external | lead | | |

## Topic 11

**Tracing a claim to evidence**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis §8 claims to evidence](../thesis/thesis.md#8-claims-to-evidence) | thesis | verified path | | |
| [Research design §1 protocol cards](../thesis/research-design.md) | thesis | verified path | | |
| [Dimension register (ref, obs, gap)](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/dimensions.yaml) (avd-assess `dimensions.yaml`) | family | verified path | | |
| Search: assurance cases and Goal Structuring Notation (Kelly and Weaver, 2004) | external | lead | | |
| Search: requirements traceability matrices in software engineering | external | lead | | |

## Topic 12

**Scoring a configuration**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Research design §4 construct validity plan for C21 scoring](../thesis/research-design.md) | thesis | verified path | | |
| [Thesis §9 construct validity](../thesis/thesis.md#9-threats-to-validity) | thesis | verified path | | |
| [Method (checks and severities)](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/method.json) (avd-assess `method.json`) | family | verified path | | |
| [Scoring check (every pillar can score below 0.50)](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/tests/check_scoring.py) (avd-assess `tests/check_scoring.py`) | family | verified path | | |
| [C21 assessment schema](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/contracts/schemas/assessment.schema.json) (avd-assess `contracts/schemas/assessment.schema.json`) | family | verified path | | |
| Cronbach and Meehl (1955), "Construct validity in psychological tests", Psychological Bulletin | external | lead | | |
| Search: security metrics validity, does a configuration score predict incidents | external | lead | | |

## Topic 13

**Where does a human belong in the loop?**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis §5 oversight rubric](../thesis/thesis.md#5-method-for-t3-the-human-in-the-loop-oversight-rubric) | thesis | verified path | | |
| [Governance](https://github.com/avd-ops/avd-swarm/blob/15dae8101c9bd9510f921d2f89aa43fa713197f4/docs/governance.md) (avd-swarm `docs/governance.md`) | family | verified path | | |
| Parasuraman, Sheridan and Wickens (2000), types and levels of human interaction with automation | external | lead (in thesis references; not yet read for this topic) | | |
| EU AI Act, Article 14, human oversight | external | lead (in thesis references; not yet read for this topic) | | |
| Microsoft Learn, Azure SRE Agent run modes | external | lead (in thesis references; not yet read for this topic) | | |
| Bainbridge (1983), "Ironies of automation", Automatica | external | lead | | |
| Lee and See (2004), "Trust in automation: designing for appropriate reliance", Human Factors | external | lead | | |
| Search: Cohen's kappa and inter-rater agreement (for RQ4) | external | lead | | |

## Topic 14

**Earning autonomy**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis §5.3 earning and losing autonomy](../thesis/thesis.md#53-earning-and-losing-autonomy) | thesis | verified path | | |
| [Decision 0034: T3 parked](../knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) (avd-ops `docs/knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md`) | family | verified path | | |
| Microsoft Learn, Azure SRE Agent run modes (review vs autonomous) | external | lead (in thesis references; not yet read for this topic) | | |
| Search: sequential testing and the "rule of three" for zero observed failures | external | lead | | |
| Search: progressive delivery and canary promotion criteria | external | lead | | |

## Topic 15

**Self-healing, tested properly**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Research design §1 H1.5 drift injection protocol](../thesis/research-design.md) | thesis | verified path | | |
| [Drift spec](https://github.com/avd-ops/avd-current-state/blob/2f3af4d68730ba925292ff7db775327e30ff5bc4/docs/drift-spec.md) (avd-current-state `docs/drift-spec.md`) | family | verified path | | |
| [Thesis §3 T3 H3.1](../thesis/thesis.md#t3-intelligence-self-healing-and-self-improving-with-a-person-in-the-loop-for-what-matters) | thesis | verified path | | |
| Kephart and Chess (2003), "The vision of autonomic computing" | external | lead (in thesis references; not yet read for this topic) | | |
| Basiri et al. (2016), "Chaos engineering", IEEE Software | external | lead | | |
| Search: fault injection experiments and detection recall | external | lead | | |

## Topic 16

**Self-improving without regressing**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Decision 0030: bounded loop](../knowledge/decisions/0030-bounded-rsi-loop.md) (avd-ops `docs/knowledge/decisions/0030-bounded-rsi-loop.md`) | family | verified path | | |
| [Bounded loop spec](../knowledge/concepts/bounded-rsi-spec.md) (avd-ops `docs/knowledge/concepts/bounded-rsi-spec.md`) | family | verified path | | |
| [Fitness contract](../knowledge/concepts/rsi-fitness-contract.md) (avd-ops `docs/knowledge/concepts/rsi-fitness-contract.md`) | family | verified path | | |
| [Decision 0034: parked](../knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) (avd-ops `docs/knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md`) | family | verified path | | |
| Salehie and Tahvildari (2009), "Self-adaptive software: landscape and research challenges", ACM TAAS | external | lead | | |
| Search: hysteresis and cooldowns in autoscaling controllers | external | lead | | |
| Search: Kohavi, Tang and Xu (2020), Trustworthy Online Controlled Experiments | external | lead | | |

## Topic 17

**Governing agents**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Governance (gate, observers, kill switch)](https://github.com/avd-ops/avd-swarm/blob/15dae8101c9bd9510f921d2f89aa43fa713197f4/docs/governance.md) (avd-swarm `docs/governance.md`) | family | verified path | | |
| [Outside observer spec](https://github.com/avd-ops/avd-swarm/blob/15dae8101c9bd9510f921d2f89aa43fa713197f4/docs/outside-observer-spec.md) (avd-swarm `docs/outside-observer-spec.md`) | family | verified path | | |
| [Swarm decision 0002: governance and kill switch](https://github.com/avd-ops/avd-swarm/blob/15dae8101c9bd9510f921d2f89aa43fa713197f4/docs/decisions/0002-governance-and-kill-switch.md) (avd-swarm `docs/decisions/0002-governance-and-kill-switch.md`) | family | verified path | | |
| [Swarm decision 0007: every plan says why](https://github.com/avd-ops/avd-swarm/blob/15dae8101c9bd9510f921d2f89aa43fa713197f4/docs/decisions/0007-every-plan-says-why.md) (avd-swarm `docs/decisions/0007-every-plan-says-why.md`) | family | verified path | | |
| [Brain decision 0003: the brain thinks, the swarm acts](https://github.com/avd-ops/avd-second-brain/blob/4ef89194e3dbab87347251f2c18f26466e699a02/docs/knowledge/decisions/0003-brain-thinks-swarm-acts.md) (avd-second-brain `docs/knowledge/decisions/0003-brain-thinks-swarm-acts.md`) | family | verified path | | |
| Search: safety cases for autonomous systems (GSN, UK MoD Def Stan 00-56) | external | lead | | |
| Amodei et al. (2016), "Concrete problems in AI safety", arXiv | external | lead | | |

## Topic 18

**Tripwires and decoys**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Tripwire kit spec (public level)](https://github.com/avd-ops/avd-swarm/blob/15dae8101c9bd9510f921d2f89aa43fa713197f4/docs/tripwires.md) (avd-swarm `docs/tripwires.md`) | family | verified path | | |
| [Governance §2 observers and kill switch](https://github.com/avd-ops/avd-swarm/blob/15dae8101c9bd9510f921d2f89aa43fa713197f4/docs/governance.md) (avd-swarm `docs/governance.md`) | family | verified path | | |
| Spitzner (2003), honeytokens, and the honeypot literature | external | lead | | |
| Search: deception for insider and agent detection | external | lead | | |

## Topic 19

**Why I am treating a side project like a thesis**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis abstract, §1, §2](../thesis/thesis.md#1-background-and-motivation) | thesis | verified path | | |
| [Research design §1 and §2](../thesis/research-design.md) | thesis | verified path | | |
| Hevner, March, Park and Ram (2004), design science in information systems research | external | lead (in thesis references; not yet read for this topic) | | |
| Nosek et al. (2018), "The preregistration revolution", PNAS | external | lead | | |

## Topic 20

**Red-teaming your own plan**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis §7 adversarial review](../thesis/thesis.md#7-research-method) | thesis | verified path | | |
| [Swarm red team](https://github.com/avd-ops/avd-swarm/blob/15dae8101c9bd9510f921d2f89aa43fa713197f4/docs/redteam.md) (avd-swarm `docs/redteam.md`) | family | verified path | | |
| [Swarm v1 review](https://github.com/avd-ops/avd-swarm/blob/15dae8101c9bd9510f921d2f89aa43fa713197f4/docs/v1-review.md) (avd-swarm `docs/v1-review.md`) | family | verified path | | |
| [Research design (its changes answer a red-team review)](../thesis/research-design.md) | thesis | verified path | | |
| Klein (2007), "Performing a project premortem", Harvard Business Review | external | lead | | |
| Search: red teaming in security and in AI evaluation | external | lead | | |

## Topic 21

**Pilots are not replications**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Research design §2 and §3 statistical analysis plan](../thesis/research-design.md) | thesis | verified path | | |
| [Thesis §9 conclusion validity](../thesis/thesis.md#9-threats-to-validity) | thesis | verified path | | |
| [Benchmark corpus (0 traced runs at this commit)](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/benchmarks/corpus.json) (avd-assess `benchmarks/corpus.json`) | family | verified path | | |
| [Corpus aggregator](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/scripts/build_benchmarks.py) (avd-assess `scripts/build_benchmarks.py`) | family | verified path | | |
| Button et al. (2013), "Power failure", Nature Reviews Neuroscience | external | lead | | |
| Ioannidis (2005), "Why most published research findings are false", PLOS Medicine | external | lead | | |
| Search: pseudoreplication (Hurlbert, 1984, Ecological Monographs) | external | lead | | |

## Topic 22

**Single builder, single tenant**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis §9 threats to validity](../thesis/thesis.md#9-threats-to-validity) | thesis | verified path | | |
| [Research design §8](../thesis/research-design.md) | thesis | verified path | | |
| Wohlin et al., Experimentation in Software Engineering (threats to validity chapter) | external | lead | | |
| Shadish, Cook and Campbell (2002), Experimental and Quasi-Experimental Designs | external | lead | | |

## Topic 23

**AI as research collaborator**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis §9 tooling and authorship](../thesis/thesis.md#9-threats-to-validity) | thesis | verified path | | |
| [Research design §8 AI-assisted authorship audit trail](../thesis/research-design.md) | thesis | verified path | | |
| [Rule 1: a model may draft, never decide](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/gaps/gold-standards.md) (avd-assess `gaps/gold-standards.md`) | family | verified path | | |
| [Brain decision 0010: model selection](https://github.com/avd-ops/avd-second-brain/blob/4ef89194e3dbab87347251f2c18f26466e699a02/docs/knowledge/decisions/0010-family-model-selection-convention.md) (avd-second-brain `docs/knowledge/decisions/0010-family-model-selection-convention.md`) | family | verified path | | |
| [Research writing plan](README.md) section 2, the authorship rule | family | verified path | | |
| Search: publisher and journal policies on AI-assisted writing and disclosure (for example COPE) | external | lead | | |

## Topic 24

**Spending money on evidence**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis §4 contribution 5 and §7 evaluation environment](../thesis/thesis.md#7-research-method) | thesis | verified path | | |
| [Sandbox runs](https://github.com/avd-ops/avd-landing-zone/blob/e089ce24452d9ca59e9091bab05b2d46c4718184/docs/sandbox-runs.md) (avd-landing-zone `docs/sandbox-runs.md`) | family | verified path | | |
| [Decision 0021: deadline teardown](https://github.com/avd-ops/avd-landing-zone/blob/e089ce24452d9ca59e9091bab05b2d46c4718184/build/decisions/0021-deadline-teardown.md) (avd-landing-zone `build/decisions/0021-deadline-teardown.md`) | family | verified path | | |
| [Lesson 0036: teardown needs no second block](https://github.com/avd-ops/avd-landing-zone/blob/e089ce24452d9ca59e9091bab05b2d46c4718184/build/lessons/0036-teardown-needs-no-second-block.md) (avd-landing-zone `build/lessons/0036-teardown-needs-no-second-block.md`) | family | verified path | | |
| [Never leave the meter running](../never-leave-the-meter-running.md) (avd-ops `docs/never-leave-the-meter-running.md`) | family | verified path | | |
| [Never delete the last copy](../never-delete-the-last-copy.md) (avd-ops `docs/never-delete-the-last-copy.md`) | family | verified path | | |
| [Sandbox batches](../knowledge/concepts/sandbox-batches.md) (avd-ops `docs/knowledge/concepts/sandbox-batches.md`) | family | verified path | | |
| [Brain decision 0026: runs check and clean before they spend](https://github.com/avd-ops/avd-second-brain/blob/4ef89194e3dbab87347251f2c18f26466e699a02/docs/knowledge/decisions/0026-runs-check-and-clean-before-they-spend.md) (avd-second-brain `docs/knowledge/decisions/0026-runs-check-and-clean-before-they-spend.md`) | family | verified path | | |
| Search: FinOps Foundation framework, cost of cloud experiments | external | lead | | |
