# Research post tracker

Plan and rules: [README.md](README.md). Sources per topic: [sources.md](sources.md).
Statuses: `idea`, `reading`, `notes`, `drafting`, `own-draft-done`, `ai-edit`, `published`.
Gates: `ready`, `framing`, `waits` (README section 4). Dates as `YYYY-MM-DD`.
Thesis sections refer to [thesis.md](../thesis/thesis.md) (`§`) and
[research-design.md](../thesis/research-design.md) (`RD §`).

## Topics

| # | Topic | Prompt | Thesis | Thesis sections | Gate | Covered in posts | Sources | Draft | Status | Started | Finished | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Repeatable, or just scripted? | What would it take for a stranger to reproduce an AVD deployment and get the same measured score? Define reproducibility for infrastructure as code and test it. | T1 | §3 T1 (H1.1, H1.3, H1.4), §7, RD §1, RD §5 | framing | | [S01](sources.md#topic-01) | | idea | | | Results wait on two clean runs (H1.1) and an outside replication (H1.4), both untested |
| 2 | One scale for deploy and assess | Why measuring a greenfield build and an existing estate against the same desired state makes the two comparable. | T1 | Abstract, §3 T1 (H1.3), §4 item 1, RD §4 | ready | | [S02](sources.md#topic-02) | | idea | | | The argument is ready; the H1.3 result (two deployments, one score) is not |
| 3 | Capturing a running estate without disturbing it | The design limits of a read-only collector, and what it can and cannot see. | T1 | §3 T1 (H1.2), §9 external validity, RD §6 | ready | | [S03](sources.md#topic-03) | | idea | | | H1.2 is built offline and partly run; give no capture percentage until it is measured |
| 4 | Same-tenant DR as the free default | Why advanced and active/active DR are different problems, and where recovery time targets honestly come from. | T1 | §3 T1 (H1.6), §8, RD §1 (H1.6) | framing | | [S04](sources.md#topic-04) | | idea | | | H1.6 is untested and the 60 minute target is proposed; no recovery time claims |
| 5 | Cloud Shell as the operator console | What the constraints of a browser-based, ephemeral shell do to the design of operations tooling. | T1 | §1, §7 evaluation environment | ready | | [S05](sources.md#topic-05) | | idea | | | |
| 6 | What "proven" means | A claim ladder from design-conformant to replicated, and why we demoted our own labels to zero. | T1, Meta | §8, §9 "What proven means", RD §8 | ready | | [S06](sources.md#topic-06) | | idea | | | Draws on the observation split and corpus quarantine in avd-assess PR 109 |
| 7 | A map of the upstream AVD world | How to trace every check to a pinned, archived source, and what happens when the source changes. | T2 | §3 T2 (H2.1, H2.3, H2.4), §6 | ready | | [S07](sources.md#topic-07) | | idea | | | H2.1 and H2.4 are enforced and released; H2.3 freshness is not yet reported as a measure |
| 8 | Failing open like Group Policy | Why upstream guidance should advise and never block, and how that shapes trust. | T2 | §3 T2 (H2.5), §3 overall layering, §4 item 3 | ready | | [S08](sources.md#topic-08) | | idea | | | H2.5 is specified, not yet tested with guidance withheld or corrupted |
| 9 | Gold standards | What it takes for a metric to earn gold standing, using the demotion of `rtt-to-region` as the worked example. | T2 | §3 T2 (H2.6), §9 construct validity, RD §8 | ready | | [S09](sources.md#topic-09) | | idea | | | No metric can be gold until a replicated corpus exists; say so |
| 10 | The dictionary problem | Why independent tools need shared, versioned contracts to agree on one fact, with C-numbered contracts as the case study. | T2 | §3 overall layering, §4 item 3, §3 T2 (H2.4) | ready | | [S10](sources.md#topic-10) | | idea | | | |
| 11 | Tracing a claim to evidence | A claims-to-evidence table as a research artifact, and what it exposed in our own project. | T2, Meta | §8, RD §1 | ready | | [S11](sources.md#topic-11) | | idea | | | |
| 12 | Scoring a configuration | Construct validity of a check score: does a higher score predict fewer incidents? | T2 | §9 construct validity, RD §4, §3 T1 (H1.3) | framing | | [S12](sources.md#topic-12) | | idea | | | Construct validity is untested; the sandbox has no incident data. Write the question and the validity plan, not an answer |
| 13 | Where does a human belong in the loop? | The seven-factor rubric and the L0 to L3 levels, with the reasoning for each factor. | T3 | §5.1, §5.2, §5.4, §5.5, RQ4 | ready | | [S13](sources.md#topic-13) | | idea | | | The rubric is proposed only; no inter-rater data yet |
| 14 | Earning autonomy | Promotion by verified successes and instant demotion on one failure, and what N should be. | T3 | §5.3, §3 T3 (H3.4), §10 question 3 | framing | | [S14](sources.md#topic-14) | | idea | | | N is not set and T3 is parked by decision 0034 |
| 15 | Self-healing, tested properly | Injecting drift into a sandbox tenant and measuring detection and recovery. | T3 | §3 T3 (H3.1), §3 T1 (H1.5), RD §1 (H1.5) | waits | | [S15](sources.md#topic-15) | | idea | | | Waits on planted-drift runs (H1.5), then H3.1 after the 0034 gate; the method can be read now |
| 16 | Self-improving without regressing | Safe adaptation loops, hysteresis and cooldowns, and how to show a baseline improves. | T3 | §3 T3 (H3.2), §6 self-adaptive systems | waits | | [S16](sources.md#topic-16) | | idea | | | The bounded loop (decision 0030) is parked by 0034; no runs exist |
| 17 | Governing agents | Gates, outside observers and a kill switch only a human resets, as a safety case. | T3 | §3 T3 (H3.3, H3.5), §5.4 | ready | | [S17](sources.md#topic-17) | | idea | | | Ready as a design argument; the kill switch drill (H3.5) has not run |
| 18 | Tripwires and decoys | Using deception to detect agent misbehavior, and why some decoys stay private. | T3 | §3 T3 (H3.5), §5.4 | ready | | [S18](sources.md#topic-18) | | idea | | | Public level only: the tripwire spec is a design, nothing is built |
| 19 | Why I am treating a side project like a thesis | The motivation, the three theses, and what changes when you pre-register. | Meta | Abstract, §1, §2, RD §1 | ready | P01 | [S19](sources.md#topic-19) | | reading | 2026-12-14 | | | |
| 20 | Red-teaming your own plan | What an adversarial model review found in the project, including the findings that stung. | Meta | §7 adversarial review, RD §8 | ready | | [S20](sources.md#topic-20) | | idea | | | Quote only public red-team reviews and the public changes they caused |
| 21 | Pilots are not replications | A candid look at small-n, single-tenant evidence and the statistics that stop you fooling yourself. | Meta | §9 conclusion validity, RD §2, RD §3 | framing | | [S21](sources.md#topic-21) | | idea | | | The analysis plan is ready; results wait on the Half A runs; the corpus holds 0 traced runs today |
| 22 | Single builder, single tenant | The honest threats to validity of a solo, AI-assisted research effort. | Meta | §9, RD §8 | ready | | [S22](sources.md#topic-22) | | idea | | | |
| 23 | AI as research collaborator | Where the assistant helped, where it overreached, and why a model should never decide a verdict. | Meta | §9 tooling and authorship, RD §8 | ready | | [S23](sources.md#topic-23) | | idea | | | This plan's authorship rule is itself an example |
| 24 | Spending money on evidence | Cost-controlled experiments: estimates first, teardown evidence, and the exact-go rule as research ethics. | Meta | §4 item 5, §7 evaluation environment | ready | | [S24](sources.md#topic-24) | | idea | | | |
| 25 | A taxonomy of AVD deployment architectures | How do active Azure Virtual Desktop deployment approaches partition by control-plane ownership and operational boundary, and why do day-1 deployers still leave estate measurement, benchmarking, and governance unsolved? | T1, T2, Meta | §1, §3 T1-T2, §6, §8, §9, RD §7 | framing | P02 | [S25](sources.md#topic-25) | elsewhere | reading | 2026-12-21 | | Taxonomy and architectural gap argument are ready; cross-tier empirical C25 comparisons remain untested (corpus=0). Held AI draft kept elsewhere as lead material only. |
| 26 | Near-Zero vs. E5: a two-axis methodology for AVD estate design | How should AVD estates be designed and assessed along `licenseTier` (`floor`/`e5`/`e7`) × `infraPosture` (`near-zero`/`enterprise`) over one shared floor, exposing shelfware, standing-meter leaks, and licensing traps? | T4 | T4 §1–§5 | framing | | | | idea | | | `T4` pre-registered `2026-12-22`; `$0` offline `H4.2`/`H4.3` sweep recorded in `T4-calibration-sweep.md` (`FOR <= 5%` calibrated from `15%`; `EAR_E5 >= 80%` confirmed). Awaits `H4.1` evaluator, settled `C17` bills, and `C25` A/B runs. |
| 27 | Deterministic AVD design interrogation | Can AVD architecture alignment and Migration Factory intake be formulated as a zero-LLM Dynamic Constraint Satisfaction Problem (DCSP) with three-valued epistemic blockers, minimal conflict and repair explanations, and explicit cost guards? | candidate | ADRs 0058, 0059, 0061, 0062 (candidate thesis draft) | framing | P03 | [S27](sources.md#topic-27) | elsewhere | reading | 2026-12-22 | | Candidate thesis draft not yet locked in theses.yaml (thesis ID pending). Held AI draft, offline calibration kit, and red-team triage logs kept elsewhere as lead material only; empirical validation remains untested. |

## Posts

Add a row when a post is planned. One post may cover several topics; list them all, and add the
post ID to each topic's "Covered in posts" cell above.

| Post | Working title | Topics | Thesis | Draft | Status | Started | Finished | Published | AI edit record | Notes |
|---|---|---|---|---|---|---|---|---|---|---|
| P01 | Why I am treating a side project like a thesis | 19 | Meta | | reading | 2026-12-14 | | | | Reading packet loaded in Zotero (`avd-ops research/Meta`, tagged `post-01`) |
| P02 | AVD Deployment Landscape: Where We Are Today (scholarly whitepaper) | 25 | T1, T2, Meta | elsewhere | reading | 2026-12-21 | | | | External peer reviewer identified; `own-draft:` via voice/interview scaffolding before `ai-edit:` |
| P03 | Deterministic Design Interrogation for Azure Virtual Desktop (candidate whitepaper) | 27 | candidate | elsewhere | reading | 2026-12-22 | | | | Held AI Rev 3 draft, offline calibration sweep, and Round 1 and Round 3 red-team triage kept elsewhere as lead material only; awaits own-draft: |

"AI edit record" holds the commit range from the `own-draft:` commit to the last `ai-edit:`
commit, or `none`.
