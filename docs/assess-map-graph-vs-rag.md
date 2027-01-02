# Should the upstream map be a graph or a RAG?

Status: accepted via [Decision 0087](knowledge/decisions/0087-upstream-map-graph-search-and-blog-sot.md) (`2027-01-01`; Phase 1 and Phase 2 fixes merged). Docs only. No Azure spend.

> Community research project. Use at your own risk. No warranty. Not affiliated with, endorsed by, or supported by the author's employer or Microsoft.

**Short answer: keep the graph.** The map (`avd-toolkit/standards/`, formerly `avd-assess`) should stay a set of plain, versioned files with exact links. Search belongs on top of it as an optional way to find things, and we already have that. Nothing new needs to be built to choose this.

**Where the goal stands:** the map is traceable and repeatable today. It is no longer being checked for freshness, and its coverage goal can't be measured as written, because the Microsoft pages that defined it are gone.

Terms used here:

- **Graph:** facts joined by links someone wrote down and reviewed. Following a link gives the same answer every time.
- **RAG (retrieval-augmented generation):** search finds text that looks relevant, then a language model writes an answer from it. The link is a guess, made again for each question.

All counts are from `avd-toolkit` commit [`fb8e558`](https://github.com/avd-ops/avd-toolkit/tree/fb8e5583ebd8b271a4efe1adeef437dcf9ccc2a8/standards), measured on 2027-01-01. Section 6 says how.

## 1. What we have today

The map is YAML and Markdown source files that a script turns into `index.json`, `map.json` and `method.json`. There is no graph database, and it doesn't need one: the whole thing is about 1 MB.

| Part | Count |
|---|---|
| Upstream sources, each pinned to a version | 352 (10 marked deprecated) |
| Claims taken from those sources, in our own words | 1,305 |
| Map rows (one AVD design detail each) | 205 |
| Checks that can run against an estate | 81 |
| Our own observations | 59 |
| Written-down gaps | 55 |

Two search tools already sit beside it:

- `standards/tools/assess_query.py` looks up a claim, row or source by ID, searches by keyword, and can serve an AI agent over MCP. It refuses to answer from a bundle that fails verification.
- `brain/estate_rag/` ([design](../brain/docs/estate-rag-spec.md), contract `C36`) searches the map together with one estate's redacted facts. Its own design rule is that search never changes a check or a result.

So the real choice is which one is the record. Today that is the graph.

## 2. Options

| | A. Graph only | B. Graph as the record, search on top | C. RAG as the record |
|---|---|---|---|
| Same question, same answer | Yes | Yes for links; search can vary by version | Not guaranteed |
| Shows the exact source and version | Yes | Yes | Only if the right text was found |
| Can say "we have no source for this" | Yes, as a written gap | Yes | Poorly: search always returns its nearest match |
| Handles a loosely worded question | Poorly | Yes | Yes |
| Works offline at no cost | Yes | Yes | Needs a model |
| Upkeep | People write the links | Same, plus a test set for search | Less linking, more answer checking |

**Recommendation: B.** It is what the repo already does, so this records the rule rather than starting a build.

### The test: could search rebuild our links?

If a RAG could replace the graph, search should find the same sources our reviewed links point to. We hid the links and asked. Each of the 195 rows that cite a source became a question (its title and what it decides), and search ranked all 1,305 claims.

| Search method | Share of the linked claims found in the top 10 (95% range) | Rows where all links were found in the top 10 |
|---|---|---|
| Keyword (BM25) | 55% (51 to 59) | 36 of 195 |
| Meaning (small embedding model) | 57% (53 to 62) | 42 of 195 |
| Both combined | **61% (57 to 65)** | **43 of 195** |

Search is a good helper: on average the first correct claim is near the top. It is a poor record: it misses about four links in ten. Reading the top 50 results instead still misses 15%.

Limits of this test: our own links are the answer key, so a useful claim nobody linked counts as a miss. One small model was tried, and a larger one should do better. No language model wrote answers, so this measures finding, not answering.

### What outside research says

- Stanford researchers tested commercial legal research tools built on RAG. They still gave wrong or unsupported answers [more than 17% of the time](https://law.stanford.edu/publications/hallucination-free-assessing-the-reliability-of-leading-ai-legal-research-tools). Law, like this map, depends on exact citations.
- A [systematic comparison of RAG and GraphRAG](https://arxiv.org/abs/2502.11371) found that each wins on different tasks. That supports combining them, and does not support "graph always wins".
- Embedding search has a [mathematical ceiling](https://arxiv.org/abs/2508.21038): for a given vector size, some combinations of results can never be returned, whatever the question.

GraphRAG usually means a graph that a model extracts from text. Ours is written and reviewed by people, so those results apply only loosely.

### Rules that follow

1. A check, score or build setting reads the graph by ID. It never reads a search result.
2. An answer found by search cites a `ref:`, `obs:` or `gap:` ID that exists in the pinned map, or says it found nothing.
3. Search may suggest a new link. A person reviews it in a pull request before it counts.
4. Improve the two tools we have. Don't add a third, or a graph database.

## 3. Where we are against the original goal

"The original goal" is read here as thesis T2: [one traceable map of the upstream AVD world](thesis/thesis.md#t2-map-one-traceable-map-of-the-upstream-avd-world), where every check traces to a pinned source.

| Goal | Today | Verdict |
|---|---|---|
| **H2.1** Every row has a source or a stated gap | 202 of 205 directly. The other 3 point to the security method instead. No broken links. | Nearly met |
| **H2.2** All of Microsoft's AVD guidance is accounted for | The goal names the Well-Architected (WAF) and Cloud Adoption Framework (CAF) AVD guidance. Those pages now redirect to general product docs. Against the 130-item AVD review checklist, 124 items are used by a row or a check. | Can't be measured as written |
| **H2.3** Upstream changes noticed within 7 days | The weekly check did not move to `avd-toolkit`. Its last report is from 2026-12-28 and says nothing changed. Run by hand today, it found 2 changed pages. | **Not running** |
| **H2.4** Others can verify it offline | The bundle builds identically twice and its verifier passes. | Met for the bundle; no `avd-toolkit` release yet |
| **H2.5** Missing guidance doesn't break the tools | Parked in the thesis plan. | Not tested here |
| **H2.6** Disagreements with upstream are recorded | 59 observations, 1 a disagreement. 19 come from a real run and none has been repeated. 15 are not tested yet. | Working, thin evidence |

### The full chain is the weak spot

The goal is a path from **AVD detail** to **source** to **check** to **build setting**. Of 205 rows:

- 195 have an upstream source
- 55 name a build setting
- 36 name a check
- **20 have all of them**

Not every row can have a check. 37 need an answer only the operator has, and 10 can't be measured. The fair target is the 75 rows marked as readable from facts we already collect: 28 of those have a check.

## 4. Fixes and improvements

In the order I would do them. None is done in this PR. Items marked "known" were already on the owner's list.

| # | Fix | Why | Done when |
|---|---|---|---|
| 1 | **Turn the weekly upstream check back on** in `avd-toolkit` (known) | Changes are going unseen. | A scheduled run updates [issue #1](https://github.com/avd-ops/avd-toolkit/issues/1) |
| 2 | **Make its test fail when the schedule is missing.** `tests/check_pins_workflow.py` prints PASS and "skipped". | That is how the loss stayed green. | The test fails without the workflow |
| 3 | **Re-read the 2 changed sources:** `avd-service-limits` (6 claims) and `nat-gateway` (1 claim) | Claims may be out of date. | Pins moved in a reviewed PR |
| 4 | **Pick a new yardstick for H2.2** and record it as a dated thesis amendment | All 10 pinned CAF AVD pages redirect. Three of them land on the same page. | A fixed, hashed list of items to cover |
| 5 | **Replace the retired CAF citations in 23 rows.** Each still has another source. | They cite pages a reader can't open. | No row cites a deprecated source |
| 6 | **Point the map at FederalAVD settings** (known: 55 rows) **and include the checks:** 56 of 81 name a landing zone parameter or setting as the fix. | The old template is archived. The upstream check gets a 404 for it. | Every build setting exists in the pinned deployer |
| 7 | **Link the checks we already have.** 33 of 81 aren't named by any row, and 36 rows without a check use a fact that some check already reads. | The cheapest way to grow past 20 full chains. | Every check is named by a row, or says why not |
| 8 | **Save copies of the sources.** 299 have no archived copy. | We can see that a page changed, but may not be able to show what it used to say. | New pins carry an archive link |
| 9 | **Fix the optional search pins.** `brain/estate_rag/tier1/tier1-pins.json` holds filler hashes (`0101...`, `1111...`), and its "semantic" mode is a built-in word-hashing method, not a trained model. | The semantic search is less proven than its name suggests. | Real hashes, or the option is labeled experimental |

Drawing the visual graph would help people explore the map, but it fixes none of these. I would do it after 6 and 7, so the picture has more complete paths to show.

## 5. The math that makes it repeatable

Five ideas. Each has one number we can track per release.

### 5.1 Same input, same output

Treat the build as a function: `map = build(sources, tools)`. It is repeatable if the same sources and tools always give the same bytes, which a hash can prove:

`SHA-256(build 1) = SHA-256(build 2)`

This is the standard [reproducible builds](https://reproducible-builds.org/docs/definition/) test. I deleted the eight built files and rebuilt them three times, changing the hash seed, language setting, time zone and file timestamps. **All three matched the committed files exactly.**

One loose end: CI installs `pyyaml` and `jsonschema` without fixing their versions, so "same tools" isn't pinned yet.

### 5.2 Same page, same claim

The build is repeatable. **The reading isn't proven to be.** A person or a model reads a Microsoft page and decides what it claims, and two readers may differ. This is the biggest untested step.

Measure it by giving two readers the same pages without seeing each other's work, then correct for lucky agreement (Cohen's kappa):

`kappa = (observed agreement - chance agreement) / (1 - chance agreement)`

1 is perfect and 0 is no better than chance. Example: if readers agree on 90% and chance alone gives 60%, kappa is 0.75. That is also the bar the thesis sets for its oversight rubric.

A cheap first trial is 30 existing rows, where a second reader picks the source claim and the check. `standards/evals/sme-replication/` already has a similar packet for scoring an estate.

### 5.3 Coverage

`coverage = items accounted for / items on a fixed list`

"Accounted for" means used by a row or check, or excluded with a written reason. The bottom number must be a saved, hashed list. Otherwise coverage can change because Microsoft moved a page, which is what happened to H2.2.

- Review checklist: `124 / 130 = 95%`. Left over: `C02.02`, `G02.04`, `G02.05`, `G03.02`, `G03.07`, `G05.01`.
- Full chain, readable rows with a check: `28 / 75 = 37%`.

Report these separately. Multiplying or averaging them into one score would hide which part is weak.

### 5.4 Drift

If pages change at a steady rate, the number out of date after `t` days is about:

`stale = N x (1 - e^(-rate x t))`

We saw 2 changes across 299 active Microsoft Learn pages in the 4 days since the last report. At that rate, **about 15 pages would be out of date after 30 days without a check.** Two events is very little data, and it was a holiday week: the plausible range is 2 to 50. A few weeks of reports would narrow it.

The check interval sets how long a change can hide. Weekly means 7 days at worst and 3.5 on average. With no schedule there is no limit.

### 5.5 Trusting a search layer

Track three numbers on a fixed set of questions with known answers:

- **Found:** `correct claims in the top 10 / all correct claims`. Today's best is 61%.
- **Wrong citations:** how often an answer cites something that doesn't support it.
- **Honest "don't know":** how often it stays quiet when the map has no answer.

Two cautions:

**Misses multiply.** If search had to find three links in a row at 61% each, the whole chain would survive about `0.61 x 0.61 x 0.61 = 23%` of the time, if the misses are independent. Stored links don't have this problem.

**Small tests prove little.** With zero errors in `n` questions, the true error rate could still be as high as about `3 / n` (95% confidence; the exact form is `1 - 0.05^(1/n)`).

| Questions with zero errors | True error rate could still be |
|---|---|
| 5 (today's "should find nothing" set in `brain/estate_rag`) | 45% |
| 30 | 10% |
| 300 | 1% |

To claim fewer than 1 in 100 wrong citations, we need about 300 clean questions.

## 6. How this was measured

- **Counts:** read from `index.json`, `map.json` and `method.json`. A row "has a source" if `baseline.claims` holds a `ref:`, "has a check" if `home.checks` isn't empty, and "has a build setting" if `landingZone` isn't empty.
- **Repeat builds:** `scripts/build_index.py` on copies of `standards/`, with PyYAML 6.0.3 on Linux. Not tested on Windows or macOS, or across Python versions.
- **Upstream check:** `scripts/check_pins.py`, run on a copy. It could not check six GitHub sources from this environment, so the GitHub result is partial.
- **Retired pages:** each pinned CAF AVD address and the WAF AVD address were opened and the final address recorded.
- **Search test:** BM25 (`k1` 1.2, `b` 0.75), `BAAI/bge-small-en-v1.5`, and reciprocal rank fusion (constant 60). Question: row `title` plus `decides`. Searched text: source title plus claim. The ranges come from 2,000 resamples of the rows.
- **Repo checks:** the `standards` checks passed, including the bundle check.

## 7. Questions for the owner

1. **Is the rule in section 2 right?** Graph is the record, search only helps people find things. If yes, it can become a short decision record.
2. **What should H2.2 measure now?** I suggest the 130-item AVD review checklist plus the AVD items in Microsoft's reliability library (APRL). Both are versioned on GitHub, so the list can't vanish.
3. **Who could be the second reader** for the 30-row trial in 5.2? A colleague gives stronger evidence than a second AI model.
4. **Should fixes 1 to 3 go first, as one small `avd-toolkit` PR?** I suggest yes.
