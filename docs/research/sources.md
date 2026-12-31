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
| ACM (2020), "Artifact Review and Badging - Current (Version 1.1)", `https://www.acm.org/publications/policies/artifact-review-and-badging-current` | external | lead | 6CI9JUFA | |
| Collberg and Proebsting (2016), "Repeatability in computer systems research", Communications of the ACM | external | lead | | |
| Hummer, Rosenberg, Oliveira, and Eilam (2013), "Testing Idempotence for Infrastructure as Code", Middleware '13, `https://doi.org/10.1007/978-3-642-45065-5_19` | external | lead | EK68D3RN | |
| Rahman, Mahdavi-Hezaveh, and Williams (2019), "A systematic mapping study of infrastructure as code research", Information and Software Technology, `https://doi.org/10.1016/j.infsof.2018.12.004` | external | lead (in thesis references; not yet read for this topic) | B3X24NAX | |
| Guerriero, Garriga, Tamburri, and Palomba (2019), "Adoption, Support, and Challenges of Infrastructure-as-Code: Insights from Industry", IEEE ICSME, `https://doi.org/10.1109/ICSME.2019.00092` | external | lead | IQ7APHK9 | |
| Dai, Karve, Koper, and Zeng (2020), "Automatically Detecting Risky Scripts in Infrastructure Code", ACM SoCC '20, `https://doi.org/10.1145/3419111.3421303` | external | lead | T53F53U3 | |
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
| Mankins (1995), "Technology Readiness Levels: A White Paper", NASA Advanced Concepts Office | external | lead | HG2QMFXD | |
| NASA (2016), NASA Systems Engineering Handbook (NASA/SP-2016-6105 Rev 2), `https://ntrs.nasa.gov/search.jsp?R=20170001761` | external | lead | 2VUE5FGV | |
| NASA (2020), Technology Readiness Assessment Best Practices Guide (SP-20205003605), `https://ntrs.nasa.gov/citations/20205003605` | external | lead | SQCSEU9A | |
| ISO 16290:2013, Space systems - Definition of the Technology Readiness Levels (TRLs) and their criteria of assessment, `https://www.iso.org/standard/56064.html` | external | lead | NIVSPME8 | |
| Guyatt et al. (2008), "GRADE: an emerging consensus on rating quality of evidence and strength of recommendations", BMJ, `https://doi.org/10.1136/bmj.39489.470347.AD` | external | lead | VDPJ3DWA | |
| OCEBM Levels of Evidence Working Group (2011), "The 2011 Oxford CEBM Levels of Evidence", `https://www.cebm.ox.ac.uk/resources/levels-of-evidence/` | external | lead | Q8S68F2Q | |
| ACM (2020), "Artifact Review and Badging - Current (Version 1.1)", `https://www.acm.org/publications/policies/artifact-review-and-badging-current` | external | lead | 6CI9JUFA | |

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
| Postel (1980), "DoD Standard Transmission Control Protocol", IETF RFC 761 (robustness principle) | external | lead | | Foundational statement of Postel's law |
| Fowler (2011), "TolerantReader", martinfowler.com, `https://martinfowler.com/bliki/TolerantReader.html` | external | lead | | Schema consumer tolerance for unknown fields and extensions |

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
| [Foundation contracts catalog (C11-C36 at 6e98ab23)](https://github.com/avd-ops/avd-assess/blob/6e98ab2313db8c73d37ec6b049e2726dab0dc131/contracts/README.md) (avd-assess `contracts/README.md`) | family | verified path | | Updated catalog covering C11 through C36 and vendored `PINS.json` rules |
| [Contract validation suite](https://github.com/avd-ops/avd-assess/blob/6e98ab2313db8c73d37ec6b049e2726dab0dc131/tests/check_contracts.py) (avd-assess `tests/check_contracts.py`) | family | verified path | | Offline JSON Schema 2020-12 and golden-example contract test suite |
| [Distribution spec (datapackage.json release bundle)](https://github.com/avd-ops/avd-assess/blob/6e98ab2313db8c73d37ec6b049e2726dab0dc131/docs/distribution-spec.md) (avd-assess `docs/distribution-spec.md`) | family | verified path | | Offline-verifiable bundle manifest (`avd-assess-bundle/v1`) |
| Parnas (1972), "On the Criteria To Be Used in Decomposing Systems into Modules", Communications of the ACM | external | lead | | Information hiding and stable module interfaces |
| Meyer (1992), "Applying 'Design by Contract'", IEEE Computer | external | lead | | Runtime preconditions/postconditions vs. static schema data contracts |
| Szabo (1997), "Formalizing and Securing Relationships on Public Networks", First Monday | external | lead | | Smart contracts as executable state-machine enforcement (terminology contrast) |
| Martin (2003), Agile Software Development: Principles, Patterns, and Practices (Dependency Inversion Principle) | external | lead | | One-way dependency on abstractions rather than concrete implementations |
| Jones (2023), Driving Data Quality with Data Contracts, O'Reilly Media | external | lead | | Modern data contracts between producers and consumers |
| JSON Schema 2020-12 Core and Validation Specifications, `https://json-schema.org/specification` | external | lead | | Primary schema standard implemented by C11-C36 |
| Frictionless Data, Data Package specification, `https://specs.frictionlessdata.io/data-package/` | external | lead | | Upstream standard behind `datapackage.json` (`avd-assess-bundle/v1`) |

## Topic 11

**Tracing a claim to evidence**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis §8 claims to evidence](../thesis/thesis.md#8-claims-to-evidence) | thesis | verified path | | |
| [Research design §1 protocol cards](../thesis/research-design.md) | thesis | verified path | | |
| [Dimension register (ref, obs, gap)](https://github.com/avd-ops/avd-assess/blob/7fdba3933e051f4f69f78c498dc59de5b1ba44b2/dimensions.yaml) (avd-assess `dimensions.yaml`) | family | verified path | | |
| Kelly and Weaver (2004), "The Goal Structuring Notation - A Safety Argument Notation", DSN Workshop on Assurance Cases, `https://www.researchgate.net/publication/228990118_The_goal_structuring_notation-a_safety_argument_notation` | external | lead | A782GP9V | |
| SCSC Assurance Case Working Group (2021), Goal Structuring Notation Community Standard (Version 3), `https://scsc.uk/r1386.pdf` | external | lead | QHMCZWDK | |
| Gotel and Finkelstein (1994), "An analysis of the requirements traceability problem", IEEE ICRE '94, `https://doi.org/10.1109/ICRE.1994.292398` | external | lead | 5QANK264 | |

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
| [T3 execution protocol: governed operational AI and C36 Estate RAG memory pillar](../thesis/T3-protocol.md) | thesis | verified path | | |
| [Thesis §5 oversight rubric](../thesis/thesis.md#5-method-for-t3-the-human-in-the-loop-oversight-rubric) | thesis | verified path | | |
| [Governance](https://github.com/avd-ops/avd-swarm/blob/15dae8101c9bd9510f921d2f89aa43fa713197f4/docs/governance.md) (avd-swarm `docs/governance.md`) | family | verified path | | |
| Parasuraman, Sheridan, and Wickens (2000), "A model for types and levels of human interaction with automation", IEEE Trans. SMC-A, `https://doi.org/10.1109/3468.844354` | external | lead (in thesis references; not yet read for this topic) | IBTT4BGQ | |
| European Union (2024), Regulation (EU) 2024/1689 (Artificial Intelligence Act), Article 14, `https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024R1689` | external | lead (in thesis references; not yet read for this topic) | VC94EAEQ | |
| NIST, Artificial Intelligence Risk Management Framework (AI RMF 1.0), NIST AI 100-1, `https://doi.org/10.6028/NIST.AI.100-1` | external | lead | BX8CHUPW | |
| Microsoft Learn, "Run modes in Azure SRE Agent", `https://learn.microsoft.com/azure/sre-agent/run-modes` (accessed 2026-12-14) | external | lead (in thesis references; not yet read for this topic) | FC6MZ4Q9 | |
| Bainbridge (1983), "Ironies of automation", Automatica, `https://doi.org/10.1016/0005-1098(83)90046-8` | external | lead | Z84NA78M | |
| Lee and See (2004), "Trust in Automation: Designing for Appropriate Reliance", Human Factors, `https://doi.org/10.1518/hfes.46.1.50_30392` | external | lead | 3QBKTIVB | |
| Cleland-Huang, Agrawal, Vierhauser, Murphy, and Prieto (2022), "Extending MAPE-K to support Human-Machine Teaming", SEAMS '22, `https://doi.org/10.1145/3524844.3528054` | external | lead | IUPEUUPS | |
| Cohen (1960), "A Coefficient of Agreement for Nominal Scales", Educational and Psychological Measurement, `https://doi.org/10.1177/001316446002000104` | external | lead | K3U8HNUM | |
| Landis and Koch (1977), "The Measurement of Observer Agreement for Categorical Data", Biometrics, `https://doi.org/10.2307/2529310` | external | lead | PJ249KMJ | |

## Topic 14

**Earning autonomy**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis §5.3 earning and losing autonomy](../thesis/thesis.md#53-earning-and-losing-autonomy) | thesis | verified path | | |
| [Decision 0034: T3 parked](../knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) (avd-ops `docs/knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md`) | family | verified path | | |
| Microsoft Learn, "Run modes in Azure SRE Agent" (review vs autonomous), `https://learn.microsoft.com/azure/sre-agent/run-modes` (accessed 2026-12-14) | external | lead (in thesis references; not yet read for this topic) | FC6MZ4Q9 | |
| Search: sequential testing and the "rule of three" for zero observed failures | external | lead | | |
| Search: progressive delivery and canary promotion criteria | external | lead | | |

## Topic 15

**Self-healing, tested properly**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Research design §1 H1.5 drift injection protocol](../thesis/research-design.md) | thesis | verified path | | |
| [Drift spec](https://github.com/avd-ops/avd-current-state/blob/2f3af4d68730ba925292ff7db775327e30ff5bc4/docs/drift-spec.md) (avd-current-state `docs/drift-spec.md`) | family | verified path | | |
| [Thesis §3 T3 H3.1](../thesis/thesis.md#t3-intelligence-self-healing-and-self-improving-with-a-person-in-the-loop-for-what-matters) | thesis | verified path | | |
| Kephart and Chess (2003), "The vision of autonomic computing", Computer, `https://doi.org/10.1109/MC.2003.1160055` | external | lead (in thesis references; not yet read for this topic) | VMMNN47E | |
| Basiri et al. (2016), "Chaos engineering", IEEE Software | external | lead | | |
| Yang et al. (2025), "Automated Cloud Infrastructure-as-Code Reconciliation with AI Agents", arXiv:2510.20211 preprint, `https://arxiv.org/abs/2510.20211` | external | lead | 7GNN7PSB | |
| Bhagvanthakur (2026), "Demo: tfdrift - A Severity Taxonomy and Risk Classification Framework for Infrastructure Drift Detection", arXiv:2608.18173 preprint, `https://arxiv.org/abs/2608.18173` | external | lead | 6RKN5CST | |
| Search: fault injection experiments and detection recall | external | lead | | |

## Topic 16

**Self-improving without regressing**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Decision 0030: bounded loop](../knowledge/decisions/0030-bounded-rsi-loop.md) (avd-ops `docs/knowledge/decisions/0030-bounded-rsi-loop.md`) | family | verified path | | |
| [Bounded loop spec](../knowledge/concepts/bounded-rsi-spec.md) (avd-ops `docs/knowledge/concepts/bounded-rsi-spec.md`) | family | verified path | | |
| [Fitness contract](../knowledge/concepts/rsi-fitness-contract.md) (avd-ops `docs/knowledge/concepts/rsi-fitness-contract.md`) | family | verified path | | |
| [Decision 0034: parked](../knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) (avd-ops `docs/knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md`) | family | verified path | | |
| Salehie and Tahvildari (2009), "Self-Adaptive Software: Landscape and Research Challenges", ACM TAAS, `https://doi.org/10.1145/1516533.1516538` | external | lead | P4MFEGTF | |
| Calinescu, Ghezzi, Kwiatkowska, and Mirandola (2012), "Self-Adaptive Software Needs Quantitative Verification at Runtime", Communications of the ACM, `https://doi.org/10.1145/2330667.2330686` | external | lead | TMWMMCMS | |
| Weyns et al. (2013), "On Patterns for Decentralized Control in Self-Adaptive Systems", Software Engineering for Self-Adaptive Systems II, `https://doi.org/10.1007/978-3-642-35813-5_4` | external | lead | 9EKHJSPG | |
| Search: hysteresis and cooldowns in autoscaling controllers | external | lead | | |
| Search: Kohavi, Tang and Xu (2020), Trustworthy Online Controlled Experiments | external | lead | | |

## Topic 17

**Governing agents**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [T3 execution protocol: governed operational AI and C36 Estate RAG memory pillar](../thesis/T3-protocol.md) | thesis | verified path | | |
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
| Champike Munasinghe, [colombo-77/Trapman](https://github.com/colombo-77/Trapman/tree/800ce6c856042445723629ff8dd1e4262d0eacf5) (Apache-2.0, commit `800ce6c856042445723629ff8dd1e4262d0eacf5`, checked 2026-12-31) | external | read | | Zero-LLM deterministic honeynet tested against ARTEX; patterns adapted clean-room in ADR 0085 (`scripts/suspect.js` giveaway self-audit, `src/capture.js` keyed-HMAC redaction, `src/seed.js` per-session lures); notes MCP/model-gateway decoys as future direction |

## Topic 19

**Why I am treating a side project like a thesis**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis abstract, §1, §2](../thesis/thesis.md#1-background-and-motivation) | thesis | verified path | | |
| [Research design §1 and §2](../thesis/research-design.md) | thesis | verified path | | |
| Hevner, March, Park, and Ram (2004), "Design Science in Information Systems Research", MIS Quarterly, `https://doi.org/10.2307/25148625` | external | lead (in thesis references; not yet read for this topic) | FC9K5TKR | |
| Peffers, Tuunanen, Rothenberger, and Chatterjee (2007), "A Design Science Research Methodology for Information Systems Research", Journal of Management Information Systems, `https://doi.org/10.2753/MIS0742-1222240302` | external | read | 3FBEF3KE | Notes recorded in Zotero Desktop (2026-12-23) |
| Wieringa (2014), Design Science Methodology for Information Systems and Software Engineering, Springer, `https://doi.org/10.1007/978-3-662-43839-8` | external | lead | 6SHGG3R5 | |
| Nosek, Ebersole, DeHaven, and Mellor (2018), "The Preregistration Revolution", PNAS, `https://doi.org/10.1073/pnas.1708274114` | external | lead | ZVH4FRH9 | |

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

## Topic 25

**A taxonomy of AVD deployment architectures**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Thesis §1, §3 T1-T2, §6, §8, §9](../thesis/thesis.md) | thesis | verified path | | Includes 2026-12-21 post-registration amendment for ADRs 0051-0053 |
| [Research design §7 related work search protocol](../thesis/research-design.md#7-related-work-search-protocol--scoped-wording-boundary) | thesis | verified path | | Includes 2026-12-21 post-registration amendment |
| [Decision 0036: relax vendor and greenfield stance for research](../knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md) | family | verified path | | Neutral technical identification rules |
| [Decision 0051: align with Azure/FederalAVD via contract chaining](../knowledge/decisions/0051-federalavd-alignment-chaining-and-universal-documentation.md) | family | verified path | | |
| [Decision 0052: prioritize avd-benchmark and align with FederalAVD](../knowledge/decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.md) | family | verified path | | |
| [Decision 0053: recenter on measurement, benchmarking, and governed automation](../knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) | family | verified path | | |
| [Deployment landscape catalog (Markdown)](https://github.com/avd-ops/avd-assess/blob/6af9bcb97bcbd2c372175ba243fd42130b7fd76e/benchmarks/deployment-landscape.md) (avd-assess `benchmarks/deployment-landscape.md`) | family | verified path | | 53-entry catalog at commit `6af9bcb9` |
| [Deployment landscape catalog (YAML)](https://github.com/avd-ops/avd-assess/blob/6af9bcb97bcbd2c372175ba243fd42130b7fd76e/benchmarks/deployment-landscape.yaml) (avd-assess `benchmarks/deployment-landscape.yaml`) | family | verified path | | Source YAML for `avd-deployment-landscape/v1` |
| [Companion blog post: AVD Deployment Landscape](https://github.com/avd-ops/avd-ops/blob/6be2a7f95489252a761164cd994e4f87027790c1/docs/blog/2026-12-21-avd-deployment-landscape.md) (avd-ops `docs/blog/2026-12-21-avd-deployment-landscape.md`) | family | verified path | | Published practitioner summary at commit `6be2a7f9` |
| Nickerson, Varshney, and Muntermann (2013), "A method for taxonomy development and its application in information systems", European Journal of Information Systems, `https://doi.org/10.1057/ejis.2012.26` | external | lead | | Core IS taxonomy development method |
| Kundisch, Muntermann, et al. (2022), "An Update for Taxonomy Designers: Methodological Guidance from Information Systems Research", Business & Information Systems Engineering, `https://doi.org/10.1007/s12599-021-00723-x` | external | lead | | Updated taxonomy design and evaluation guidance |
| Hevner, March, Park, and Ram (2004), "Design science in information systems research", MIS Quarterly, `https://doi.org/10.2307/25148625` | external | lead (in thesis references; not yet read for this topic) | | DSR evaluation framing |
| Rahman, Mahdavi-Hezaveh, and Williams (2019), "A systematic mapping study of infrastructure as code research", Information and Software Technology, `https://doi.org/10.1016/j.infsof.2018.12.004` | external | lead (in thesis references; not yet read for this topic) | B3X24NAX | |
| Casalicchio, Iannucci, and Silvestri (2015), "Cloud Desktop Workload: A Characterization Study", IEEE IC2E, `https://doi.org/10.1109/IC2E.2015.25` | external | lead | 2UHX8NZI | Also in thesis §6 domain (a) |
| Magana, Sesma, Morato, and Izal (2019), "Remote access protocols for Desktop-as-a-Service solutions", PLOS ONE, `https://doi.org/10.1371/journal.pone.0207512` | external | lead | KWV7VP89 | Also in thesis §6 domain (a) |
| Nieh, Yang, and Novik (2003), "Measuring Thin-Client Performance Using Slow-Motion Benchmarking", ACM TOCS, `https://doi.org/10.1145/592637.592640` | external | lead | 6ZZ4XU26 | Also in thesis §6 domain (b) |
| Chang, Yang, Lee, Lai, and Kuo (2020), "On Construction and Performance Evaluation of a Virtual Desktop Infrastructure With GPU Accelerated", IEEE Access, `https://doi.org/10.1109/ACCESS.2020.3023924` | external | lead | | |
| Dong, Kinfe, Yu, Liu, Kilper, Williams, and Veeraraghavan (2023), "Towards Enabling Residential Virtual-Desktop Computing", IEEE Transactions on Cloud Computing, `https://doi.org/10.1109/TCC.2021.3113905` | external | lead | | |
| Microsoft Learn, "Azure Virtual Desktop overview", `https://learn.microsoft.com/azure/virtual-desktop/overview` | external | lead | | Record `updated_at` / `git_commit_id` on read |
| Microsoft Learn, "What's new in Azure Virtual Desktop?", `https://learn.microsoft.com/azure/virtual-desktop/whats-new` | external | lead | | 2026 milestones & AVD Classic retirement |
| Microsoft Learn, "Host pool management approaches for Azure Virtual Desktop", `https://learn.microsoft.com/azure/virtual-desktop/host-pool-management-approaches` | external | lead | | Standard vs Session Host Configuration |
| Microsoft Learn, "Azure Virtual Desktop on Azure Local", `https://learn.microsoft.com/azure/virtual-desktop/azure-local-overview` | external | lead | | Distinct from AVD Hybrid; supports multi-session |
| Microsoft Learn, "Azure Virtual Desktop Hybrid Overview", `https://learn.microsoft.com/azure/virtual-desktop/hybrid-overview` | external | lead | | Arc-enabled; no multi-session or autoscale |
| Microsoft Learn, "Deploy Azure Virtual Desktop Hybrid", `https://learn.microsoft.com/azure/virtual-desktop/deploy-azure-virtual-desktop-hybrid` | external | lead | | |
| Microsoft Learn, "Azure Virtual Desktop on Azure Extended Zones", `https://learn.microsoft.com/azure/virtual-desktop/azure-extended-zones` | external | lead | | |
| Microsoft Learn, "Windows Enterprise multi-session FAQ", `https://learn.microsoft.com/azure/virtual-desktop/windows-multisession-faq` | external | lead | | Approved Providers: Citrix and Omnissa |
| Microsoft Learn, "Using Azure Virtual Desktop with Intune (Limitations)", `https://learn.microsoft.com/intune/solutions/azure-virtual-desktop#limitations` | external | lead | | |
| Microsoft Lifecycle, "Azure RemoteApp", `https://learn.microsoft.com/en-us/lifecycle/products/azure-remoteapp` | external | lead | | |
| Microsoft Learn, "Azure Lab Services overview", `https://learn.microsoft.com/azure/lab-services/lab-services-overview` | external | lead | | Scheduled retirement Jun 28, 2027 |
| `Azure/FederalAVD`, `https://github.com/Azure/FederalAVD` | external | lead | | Pin commit SHA when citing |
| `Azure/avdaccelerator#877`, `https://github.com/Azure/avdaccelerator/issues/877` | external | lead | | Six-step v2 engine migration tracker |
| `Azure/FederalAVD#95`, "test: pin Edge, Chrome, and prerequisite baselines in Artifacts.Refresh.Tests.ps1", `https://github.com/Azure/FederalAVD/pull/95` | external | lead | | Merged upstream fix (2026-12-21); example of contributing upstream vs. duplicating IaC |
| Azure Verified Modules (AVM), `https://azure.github.io/Azure-Verified-Modules/` | external | lead | | |
| HP, "HP Anyware End of Life Announcement", `https://anyware.hp.com/hp-anyware-end-of-life` | external | lead | | EOS May 7, 2026; final EOL Oct 31, 2029 |
| Parallels, "KB #129392: Parallels Secure Workspace lifecycle / EOL", `https://kb.parallels.com/en/129392` | external | lead | | New licenses ended Oct 31, 2026; final EOL Nov 30, 2028 |
| Faillissementsdossier, "Cloudalize NV bankruptcy record (2024-02-09)", `https://www.faillissementsdossier.be/faillissement/1790854/cloudalize` | external | lead | | Ghent insolvency record |
| CRN, "NetApp Shuts Down Its Spot PC VDI Business (2023)", `https://www.crn.com/news/cloud/netapp-shuts-down-its-spot-pc-vdi-business` | external | lead | | Secondary trade report; check for primary NetApp notice |
| IGEL, "IGEL acquires Stratodesk (2025-05)", `https://www.igel.com/about-us/press-releases/igel-acquires-stratodesk-expanding-its-customer-base-and-strengthening-its-team-in-secure-endpoint-computing/` | external | lead | | |
| Login VSI, "Login VSI acquires Hydra (2025-05-28)", `https://www.loginvsi.com/company/company-news/login-vsi-acquires-hydra-bringing-cost-efficient-streamlined-avd-management-to-everyone/` | external | lead | | |
| Search: AWS official launch announcements for Amazon WorkSpaces (Nov 2013 / Mar 2014) and AppStream 2.0 (Dec 2016) | external | lead | | Primary vendor sources for historical timeline |
| Search: Citrix WinFrame (1995), Windows NT 4.0 Terminal Server Edition (1998), and Windows Server 2008 R2 RDS (2009) primary documentation | external | lead | | Primary sources for Era 1 timeline |
| Search: Microsoft WVD announcement (Sep 2018), FSLogix acquisition (Nov 2018), and WVD GA (Sep 2019) primary blog/press posts | external | lead | | Primary sources for Era 3 timeline |
| Search: Microsoft Flexible Virtualization Benefit announcement (Oct 2022) and official licensing terms | external | lead | | Primary licensing source for multi-session boundary |

## Topic 26

**Composable AVD design philosophies**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [T4 (v2) manuscript: composable AVD design philosophies](../thesis/T4-dual-track-avd-design.md) | thesis | verified path | | Near-Zero vs. E5 preserved as Instantiation #1 |
| [T4 offline calibration sweep](../thesis/T4-calibration-sweep.md) | thesis | verified path | | Instantiation #1 offline sweep |
| [T6 manuscript: deterministic AVD design interrogation](../thesis/T6-deterministic-avd-design-interrogation.md) | thesis | verified path | | Coherence gate handoff |
| [Decision 0058: dual-track AVD design and research framework](../knowledge/decisions/0058-dual-track-avd-design-and-research-framework.md) | family | verified path | | |
| [Decision 0061: scoped design analysis methodology and constraint engine](../knowledge/decisions/0061-scoped-design-analysis-methodology-and-constraint-engine.md) | family | verified path | | |
| [Decision 0062: deterministic design interrogation engine](../knowledge/decisions/0062-deterministic-design-interrogation-engine.md) | family | verified path | | |
| Kazman, Klein, and Clements (2000), "ATAM: Method for Architecture Evaluation", CMU/SEI-2000-TR-004 | external | lead | | Architecture trade-off evaluation method |
| Bass, Clements, and Kazman (2021), *Software Architecture in Practice* (4th ed.), Addison-Wesley | external | lead | | Quality-attribute trade-offs |
| Microsoft Learn, "Azure Virtual Desktop licensing", `https://learn.microsoft.com/azure/virtual-desktop/licensing` | external | lead | | F1/F3/E3/E5/E7 eligibility |
| Microsoft, "Microsoft 365 Enterprise and Frontline plans (F1, F3, E3, E5, E7)", `https://www.microsoft.com/microsoft-365/enterprise/compare-office-365-plans` | external | lead | | Commercial list pricing and bundles |
| Microsoft Learn, "Global Secure Access known limitations", `https://learn.microsoft.com/entra/global-secure-access/overview-what-is-global-secure-access` | external | lead | | Verify multi-session exclusion anchor on read |
| Microsoft Learn, "Microsoft Sentinel Microsoft 365 E5 data grant", `https://learn.microsoft.com/azure/sentinel/billing-reduce-costs#microsoft-365-e5-e5-security-e5-compliance-and-f5-benefit` | external | lead | | 5 MB/user/day benefit |
| Microsoft Learn, "Microsoft Defender for Cloud pricing and plans", `https://learn.microsoft.com/azure/defender-for-cloud/concept-cloud-security-posture-management` | external | lead | | |

## Topic 27

**De-paywalling AVD migration delivery**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [T5 near-zero AVD migration factory](../thesis/T5-near-zero-avd-migration-factory.md) | thesis | verified path | | |
| [Decision 0063: open-source near-zero AVD migration factory](../knowledge/decisions/0063-open-source-near-zero-avd-migration-factory.md) | family | verified path | | |
| [Thesis §1 and §3 T1-T2](../thesis/thesis.md) | thesis | verified path | | |
| [T4 dual-track AVD design](../thesis/T4-dual-track-avd-design.md) | thesis | verified path | | |
| [Decision 0053: recenter on measurement, benchmarking, and governed automation](../knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) | family | verified path | | |
| [Decision 0058: dual-track AVD design and research framework](../knowledge/decisions/0058-dual-track-avd-design-and-research-framework.md) | family | verified path | | |
| [T5 offline simulation baseline](../thesis/T5-simulation-results.md) | thesis | verified path | | |
| [AVD Migration Playbook](../knowledge/getting-started/migration-playbook.md) | family | verified path | | |
| [ITSM and Change-Gate adapter specification](../knowledge/concepts/itsm-change-gate-adapter.md) | family | verified path | | |
| [Wave Runbook Package templates](https://github.com/avd-ops/avd-ops/blob/88b8c9313b774b98fca89146f735b14dce4834ad/templates/migration-runbooks/README.md) | family | verified path | | |
| [Migration delivery gap mechanics and shared C29 export hardening](https://github.com/avd-ops/avd-ops/blob/88b8c9313b774b98fca89146f735b14dce4834ad/migration-factory/src/avdmf/core/delivery.py) | family | verified path | | |
| [T5 offline validation harness](https://github.com/avd-ops/avd-ops/blob/88b8c9313b774b98fca89146f735b14dce4834ad/migration-factory/src/avdmf/core/t5_simulator.py) | family | verified path | | |
| [Gap: AVD migration delivery seam](https://github.com/avd-ops/avd-assess/blob/494b4eaa08cc81c61909c3577fac0944f7ab8295/gaps/migration-delivery.md) | family | verified path | | |
| Cloud Adoption Framework, "Migration roadmap", `https://learn.microsoft.com/azure/cloud-adoption-framework/migration/roadmap-waves` (updated 2026-12-01) | external | lead | | |
| Cloud Adoption Framework, "Migration execution", `https://learn.microsoft.com/azure/cloud-adoption-framework/migration/execution-cutover` (updated 2026-12-01) | external | lead | | |
| Cloud Adoption Framework, "Assess cloud risks", `https://learn.microsoft.com/azure/cloud-adoption-framework/govern/assess-cloud-risks` (updated 2026-12-01) | external | lead | | |
| Well-Architected Framework, "Safe deployment practices (OE:11)", `https://learn.microsoft.com/azure/well-architected/operational-excellence/safe-deployments` (updated 2026-12-18) | external | lead | | |
| Azure Architecture Center, "Get started with virtual desktop architecture design", `https://learn.microsoft.com/azure/architecture/virtual-desktop/virtual-desktop-get-started` (updated 2026-12-01) | external | lead | | |
| Microsoft Learn, "Windows 365 Enterprise planning guide", `https://learn.microsoft.com/windows-365/enterprise/planning-guide` (updated 2026-02-10) | external | lead | | |
| Microsoft Learn, "Windows 365 operations guide", `https://learn.microsoft.com/windows-365/enterprise/windows-365-operations-guide` (updated 2026-11-23) | external | lead | | |
| Microsoft FastTrack, "Windows 365 and App Assure", `https://learn.microsoft.com/microsoft-365/fasttrack/windows-365-and-app-assure` (updated 2026-08-18) | external | lead | | |
| Microsoft Learn, "About Azure Catalyst (formerly Azure Migrate)", `https://learn.microsoft.com/azure/migrate/migrate-services-overview?view=migrate` (updated 2026-11-24) | external | lead | | |
| Microsoft Learn, "On-demand capacity reservation in Azure", `https://learn.microsoft.com/azure/virtual-machines/capacity-reservation-overview` (updated 2026-11-23) | external | lead | | |
| Sweeney (2002), "k-Anonymity: A Model for Protecting Privacy", International Journal of Uncertainty, Fuzziness and Knowledge-Based Systems, `https://doi.org/10.1142/S0218488502001648` | external | lead | | |
| Machanavajjhala, Kifer, Gehrke, and Venkitasubramaniam (2007), "l-Diversity: Privacy Beyond k-Anonymity", ACM TKDD, `https://doi.org/10.1145/1217299.1217302` | external | lead | | |
| Narayanan and Shmatikov (2008), "Robust De-anonymization of Large Sparse Datasets", IEEE Symposium on Security and Privacy, `https://doi.org/10.1109/SP.2008.33` | external | lead | | |
| Rocher, Hendrickx, and de Montjoye (2019), "Estimating the success of re-identifications in incomplete datasets using generative models", Nature Communications, `https://doi.org/10.1038/s41467-019-10933-3` | external | lead | | |
| Reinertsen (2009), "The Principles of Product Development Flow: Second Generation Lean Product Development", Celeritas Publishing | external | lead | | Cost of Delay lead for H5.3 |
| FinOps Foundation, "FinOps Framework", `https://www.finops.org/framework/` | external | lead | | |
| Hiatt (2006), "ADKAR: A Model for Change in Business, Government and our Community", Prosci Learning Center Publications | external | lead | | |
| Search: AXELOS / PeopleCert, "ITIL 4 Practice Guide: Change Enablement" | external | lead | | |
| Search: AWS Prescriptive Guidance, "Migration Acceleration Program (MAP)" and "Large Migrations to AWS" | external | lead | | |
| Search: primary vendor documentation for Juriba DPC (formerly Dashworks), ReadyWorks / VirtualReady, Access IT Automation / Symphony, and WorkspaceDNA (formerly Rimo3) | external | lead | | Neutral technical identification per decision 0036 |

## Topic 28

**Deterministic AVD design interrogation**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [T6 manuscript: deterministic AVD design interrogation](../thesis/T6-deterministic-avd-design-interrogation.md) | thesis | verified path | | |
| [T6 offline calibration sweep](../thesis/T6-calibration-sweep.md) | thesis | verified path | | |
| [Decision 0058: dual-track AVD design and research framework](../knowledge/decisions/0058-dual-track-avd-design-and-research-framework.md) | family | verified path | | |
| [Decision 0059: formal validation mathematics and reproducibility](../knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md) | family | verified path | | |
| [Decision 0061: scoped design analysis methodology and constraint engine](../knowledge/decisions/0061-scoped-design-analysis-methodology-and-constraint-engine.md) | family | verified path | | |
| [Decision 0062: deterministic design interrogation engine](../knowledge/decisions/0062-deterministic-design-interrogation-engine.md) | family | verified path | | |
| Mittal and Frayman (1989), "Towards a Generic Model of Configuration Tasks", IJCAI | external | lead | | |
| Mittal and Falkenhainer (1990), "Dynamic Constraint Satisfaction Problems", AAAI | external | lead | | |
| Kang et al. (1990), "Feature-Oriented Domain Analysis (FODA) Feasibility Study", CMU/SEI-90-TR-21 | external | lead | | |
| Junker (2004), "QuickXPlain: Preferred Explanations and Relaxations for Over-Constrained Problems", AAAI | external | lead | | |
| Felfernig et al. (2012), "Efficiently Computing Preferred Diagnoses (FastDiag)", Journal of Intelligent Information Systems | external | lead | | |
| Kleene (1952), "Introduction to Metamathematics" (strong three-valued logic K3) | external | lead | | |
| van Lamsweerde (2001), "Goal-Oriented Requirements Engineering: A Guided Tour", RE | external | lead | | |

## Topic 29

**State of application delivery for AVD**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [Decision 0036: relax vendor and greenfield stance for research](../knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md) | family | verified path | | Neutral technical identification rules |
| [Research design §7 related work search protocol](../thesis/research-design.md#7-related-work-search-protocol--scoped-wording-boundary) | thesis | verified path | | |
| Nickerson, Varshney, and Muntermann (2013), "A method for taxonomy development and its application in information systems", European Journal of Information Systems | external | lead | | |
| Kundisch, Muntermann, et al. (2022), "An Update for Taxonomy Designers: Methodological Guidance from Information Systems Research", Business & Information Systems Engineering | external | lead | | |
| Microsoft Learn, "App attach in Azure Virtual Desktop", `https://learn.microsoft.com/azure/virtual-desktop/app-attach-overview` | external | lead | | |
| Microsoft Learn, "Win32 app management in Microsoft Intune", `https://learn.microsoft.com/intune/intune-service/apps/apps-win32-app-management` | external | lead | | |
| Search: primary vendor documentation for Liquidware FlexApp, Numecent Cloudpaging, Omnissa App Volumes, Citrix App Layering, and Nerdio Unified App Management | external | lead | | Neutral technical identification per decision 0036 |

## Topic 30

**Agent-ready yet human-governed operations**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [T3 execution protocol: governed operational AI and C36 Estate RAG memory pillar](../thesis/T3-protocol.md) | thesis | verified path | | |
| [Thesis §5 method for T3: the human-in-the-loop oversight rubric](../thesis/thesis.md#5-method-for-t3-the-human-in-the-loop-oversight-rubric) | thesis | verified path | | |
| [Decision 0003: the family ends at its contracts](../knowledge/decisions/0003-the-family-ends-at-its-contracts.md) | family | verified path | | |
| [Decision 0054: agent readiness for avd-ops sites](../knowledge/decisions/0054-agent-readiness-for-avd-ops-sites.md) | family | verified path | | |
| [Research writing plan](README.md) section 2 and section 3 | family | verified path | | |
| Bainbridge (1983), "Ironies of Automation", Automatica | external | lead | | |
| Parasuraman, Sheridan, and Wickens (2000), "A model for types and levels of human interaction with automation", IEEE Transactions on Systems, Man, and Cybernetics | external | lead | | |
| Kephart and Chess (2003), "The Vision of Autonomic Computing", IEEE Computer | external | lead | | |
| NIST (2023), "Artificial Intelligence Risk Management Framework (AI RMF 1.0)", NIST AI 100-1 | external | lead | | |

## Topic 31

**Empirical AVD performance, right-sizing, and UX-bounded FinOps**

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| [T7 proposed manuscript: empirical AVD performance, right-sizing, and UX-bounded FinOps](../thesis/T7-empirical-performance-and-rightsizing.md) | thesis | verified path | | `status: proposed` (not yet locked) |
| [Decision 0035: unretire avd-benchmark and formalize research boundaries](../knowledge/decisions/0035-unretire-avd-benchmark-and-formalize-research-boundaries.md) | family | verified path | | |
| [Decision 0041: platform-agnostic dual-ended benchmark](../knowledge/decisions/0041-platform-agnostic-dual-ended-benchmark.md) | family | verified path | | |
| [Decision 0052: prioritize avd-benchmark and align with FederalAVD](../knowledge/decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.md) | family | verified path | | |
| [Decision 0059: formal validation mathematics and reproducibility](../knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md) | family | verified path | | |
| [Decision 0060: activate Windows User Digital Twin as an avd-benchmark v2 workload track](../knowledge/decisions/0060-windows-user-digital-twin-workload-track.md) | family | verified path | | |
| [Windows User Digital Twin specification](../user-digital-twin-spec.md) | family | verified path | | Slot 1 MIT-only GHOSTS, standardized reference workloads, C25 v2 watchdog censoring |
| [RPA workload specification](../rpa-workload-spec.md) | family | verified path | | Minimal FlaUI net48 micro-UI timing baseline |
| [avd-benchmark v2 specification](../avd-benchmark-v2-spec.md) | family | verified path | | Dual-ended harness, mock sidecar, four-cloud ExternalAttach |
| Carnegie Mellon University SEI, "GHOSTS: Realistic User Simulation Framework", `https://github.com/cmu-sei/GHOSTS` | external | lead | | MIT-licensed standalone offline workload generator pinned at v9.9.2 (`5f630d87`) |
| Microsoft Learn, "Session host virtual machine sizing guidelines for Azure Virtual Desktop and Remote Desktop Services", `https://learn.microsoft.com/windows-server/remote/remote-desktop-services/session-host-virtual-machine-sizing-guidelines` | external | lead | | Static 6/4/2 u/vCPU baseline |
| Microsoft Learn, "Compare Windows 365 and Azure Virtual Desktop", `https://learn.microsoft.com/windows-365/enterprise/compare-windows-365-azure-virtual-desktop` | external | lead | | Delivery-model crossover inputs |
| Microsoft Learn, "Save costs with Azure Reservations and Azure Savings Plans", `https://learn.microsoft.com/azure/cost-management-billing/reservations/save-compute-costs-reservations` | external | lead | | Commitment pricing baseline |
| Microsoft Learn, "Autoscale for Azure Virtual Desktop session hosts", `https://learn.microsoft.com/azure/virtual-desktop/autoscale-scenarios` | external | lead | | Scheduling & scale-in baseline |
| FinOps Foundation, "FinOps Framework", `https://www.finops.org/framework/` | external | lead | | Unit economics framing |
| Nieh, Yang, and Novik (2003), "Measuring Thin-Client Performance Using Slow-Motion Benchmarking", ACM TOCS, `https://doi.org/10.1145/592637.592640` | external | lead | 6ZZ4XU26 | Foundational remote-display benchmark method |

## Thesis §6 literature leads (research design §7.1)

Verified external leads from the 2026-12-14 structured search under [research-design.md §7.1](../thesis/research-design.md#7-related-work-search-protocol--scoped-wording-boundary) (domains d and e also map to [Topic 01](#topic-01), [Topic 13](#topic-13), [Topic 15](#topic-15), [Topic 16](#topic-16), and [Topic 19](#topic-19) above).

### Domain (a): VDI and cloud-desktop workload modeling and QoE

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| Casalicchio, Iannucci, and Silvestri (2015), "Cloud Desktop Workload: A Characterization Study", IEEE IC2E, `https://doi.org/10.1109/IC2E.2015.25` | external | lead | 2UHX8NZI | |
| Xu, Calyam, Welling, Mohan, Berryman, and Ramnath (2013), "Human-Centric Composite-Quality Modeling and Assessment for Virtual Desktop Clouds", ZTE Communications 11(3) | external | lead | IT8UXW46 | |
| Makarov, Calyam, Sukhov, and Samykin (2014), "Time-based criteria for performance comparison of resource-intensive user tasks in virtual desktops", ICNC, `https://doi.org/10.1109/ICCNC.2014.6785315` | external | lead | WVA2HCKF | |
| Zhang, Fan, Hao, Wu, and Zhang (2022), "CAFE and SOUP: Toward Adaptive VDI Workload Prediction", ACM TIST, `https://doi.org/10.1145/3529536` | external | lead | WZW6HZAZ | |
| Magana, Sesma, Morato, and Izal (2019), "Remote access protocols for Desktop-as-a-Service solutions", PLOS ONE, `https://doi.org/10.1371/journal.pone.0207512` | external | lead | KWV7VP89 | |

### Domain (b): Remote display protocol performance under NAT and WAN constraints

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| Nieh, Yang, and Novik (2003), "Measuring Thin-Client Performance Using Slow-Motion Benchmarking", ACM TOCS, `https://doi.org/10.1145/592637.592640` | external | lead | 6ZZ4XU26 | |
| Baratto, Kim, and Nieh (2005), "THINC: a virtual display architecture for thin-client computing", ACM SOSP '05, `https://doi.org/10.1145/1095809.1095837` | external | lead | ADMGQQGP | |
| Lange, Dinda, and Rossoff (2008), "Experiences with Client-based Speculative Remote Display", USENIX ATC '08, `https://www.usenix.org/conference/usenix-08/experiences-client-based-speculative-remote-display` | external | lead | B8QQBBEP | |
| Xie, Mehrotra, Li, and Hu (2013), "URCP: Universal Rate Control Protocol for Real-Time Communication Applications", Microsoft Research MSR-TR-2013-64, `https://www.microsoft.com/research/publication/urcp-universal-rate-control-protocol-for-real-time-communication-applications/` | external | lead | GS2D662H | |
| IETF RFC 8445, "Interactive Connectivity Establishment (ICE)", `https://www.rfc-editor.org/info/rfc8445` | external | lead | 8EBBWNDH | |
| IETF RFC 8489, "Session Traversal Utilities for NAT (STUN)", `https://www.rfc-editor.org/info/rfc8489` | external | lead | 2V8JMH8U | |
| IETF RFC 8656, "Traversal Using Relays around NAT (TURN)", `https://www.rfc-editor.org/info/rfc8656` | external | lead | FUBDJTE5 | |
| Microsoft Learn, "DS Shortpath for Azure Virtual Desktop", `https://learn.microsoft.com/azure/virtual-desktop/rdp-shortpath` (accessed 2026-12-14) | external | lead | 4E84SQV8 | |
| Microsoft Learn, "Use DS Multipath to improve connection reliability to Azure Virtual Desktop", `https://learn.microsoft.com/azure/virtual-desktop/rdp-multipath` (accessed 2026-12-14) | external | lead | PKSWJF59 | |
| Microsoft Learn, "Configure DS Shortpath for Azure Virtual Desktop", `https://learn.microsoft.com/azure/virtual-desktop/configure-rdp-shortpath` (accessed 2026-12-14) | external | lead | CQT3EXR3 | |
| Microsoft Open Specifications, "[MS-RDPEUDP2]: Remote Desktop Protocol: UDP Transport Extension Version 2", `https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-rdpeudp2/` (accessed 2026-12-14) | external | lead | 7UNMKN68 | |

### Domain (c): Multi-session VM interference, FSLogix/storage I/O, and bin-packing

| Source | Kind | State | Zotero key | Note |
|---|---|---|---|---|
| Wood, Shenoy, Venkataramani, and Yousif (2007), "Black-box and Gray-box Strategies for Virtual Machine Migration", USENIX NSDI '07, `https://www.usenix.org/conference/nsdi-07/black-box-and-gray-box-strategies-virtual-machine-migration` | external | lead | F24EVX2F | |
| Soundararajan and Anderson (2010), "The Impact of Management Operations on the Virtualized Datacenter", ACM ISCA '10, `https://doi.org/10.1145/1815961.1816001` | external | lead | WJ59FNFV | |
| Novakovic, Vasic, Novakovic, Kostic, and Bianchini (2013), "DeepDive: Transparently Identifying and Managing Performance Interference in Virtualized Environments", USENIX ATC '13, `https://www.usenix.org/conference/atc13/technical-sessions/presentation/novakovi%C4%87` | external | lead | FNSTZXVD | |
| Roytman, Kansal, Govindan, Liu, and Nath (2013), "PACMan: Performance Aware Virtual Machine Consolidation", USENIX ICAC '13, `https://www.usenix.org/conference/icac13/technical-sessions/presentation/roytman` | external | lead | UMAIU5J3 | |
| Kwon, Gouk, Lee, Kim, Hwang, and Jung (2020), "DC-Store: Eliminating Noisy Neighbor Containers using Deterministic I/O Performance and Resource Isolation", USENIX FAST '20, `https://www.usenix.org/conference/fast20/presentation/kwon` | external | lead | NC4ZTQKM | |
| Microsoft Learn, "Azure Files guidance for virtual desktop workloads", `https://learn.microsoft.com/azure/storage/files/virtual-desktop-workloads` (accessed 2026-12-14) | external | lead | EN2VTDSN | |
| Microsoft Learn, "User profile management for Azure Virtual Desktop with FSLogix profile containers", `https://learn.microsoft.com/azure/virtual-desktop/fslogix-profile-containers` (accessed 2026-12-14) | external | lead | 86D5TBA5 | |
| Microsoft Learn, "Session host virtual machine sizing guidelines for Azure Virtual Desktop and Remote Desktop Services", `https://learn.microsoft.com/windows-server/remote/remote-desktop-services/session-host-virtual-machine-sizing-guidelines` (accessed 2026-12-14) | external | lead | G2CQJ9X2 | |
