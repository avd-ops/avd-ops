# Research writing plan: academic posts on the avd-ops theses

- **Status:** plan 0.1, 2026-12-09. Working document; the maintainer changes it by pull request.
- **Companion files:** [tracker.md](tracker.md) (the topic and post tables) and
  [sources.md](sources.md) (source materials per topic).
- **Serves:** the [research thesis](../thesis/thesis.md) and the
  [pre-registered research design](../thesis/research-design.md).

> Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
> A post written under this plan states what the project has tested and
> what it has not; it never claims more than the evidence in thesis section 8 supports.
>
> **License:** Authored prose in `docs/research/` is licensed under **CC BY-SA 4.0** effective 2026-12-27 ([`LICENSE`](LICENSE)); embedded code snippets, shell commands, and machine-readable data remain MIT ([`../../LICENSE`](../../LICENSE)). Brand marks remain governed by [`../../TRADEMARKS.md`](../../TRADEMARKS.md).

## 1. Purpose

The thesis states three claims (T1 foundation, T2 map, T3 intelligence) and a set of hypotheses
with measures and falsifiers. This plan turns that thesis into a series of public posts written at
an academic standard: each post argues one question, cites its sources, and says plainly where the
evidence stops. The posts are also practice for the thesis itself: a section that cannot be
explained in a post is not ready to defend.

The plan covers 24 starting topics, grouped by thesis. A topic is a question, not a post. One post
may cover several topics, and one topic may need several posts; the two tables in
[tracker.md](tracker.md) keep that mapping.

## 2. The authorship rule

**The maintainer reads, takes notes and writes every post himself before any AI tool edits it.**
This is what makes the posts valid scholarly work: the argument, the reading and the words are the
author's own, and any later AI edit is a separate, recorded, optional stage.

What an AI assistant may do before the `ai-edit` stage:

- Keep the tracker and the source list up to date when asked.
- Suggest reading **leads** (a title, an author, a DOI or a search term). A lead is never a
  citation until the author has read the source himself (section 5).
- Check that a repository path, a link or a DOI resolves.
- Run the public-safety checks in section 7 and report what they find.

What an AI assistant does **not** do before the `ai-edit` stage:

- Write post text, paragraphs, outlines in prose, abstracts or "suggested wording".
- Summarize a source for the author in place of reading it.
- Decide what a post argues or what a result means. A model never decides a verdict, here as in
  the rest of the family.

## 3. Workflow and status vocabulary

Every topic and every post carries one status from this list. Move forward one step at a time; a
step back is fine and worth a note.

| Status | Means | Leaves this step when |
|---|---|---|
| `idea` | The topic is listed; nothing started | The author picks it up |
| `reading` | The author is reading the sources in [sources.md](sources.md) and finding more | The author has read enough to take a position |
| `notes` | The author's own notes exist, one note per source, in his own words (Zotero notes, section 5) | The notes support a thesis statement for the post |
| `drafting` | The author is writing the post | A complete draft exists |
| `own-draft-done` | A complete draft written entirely by the author, committed before any AI edit | The author decides whether to ask for an AI edit |
| `ai-edit` | Optional. An AI tool edits the finished draft under the rules below | The author has reviewed every change |
| `published` | The post is merged and live | (end) |

A post may go straight from `own-draft-done` to `published`; the AI edit is never required.

### The `ai-edit` stage

1. **Freeze the author's draft first.** Commit the draft with a message that starts
   `own-draft:` before any AI tool touches it. That commit is the record of the author's own work.
2. **Limit the scope.** An AI edit may fix grammar, spelling, clarity, consistency, citation
   format, and check facts against the cited sources. It may not add an argument, a claim, a
   source or a section. A suggested new claim goes back to the author as a question.
3. **Keep the edit separate.** AI changes go in their own commit or commits, each message starting
   `ai-edit:` and naming the tool and model. The diff between the `own-draft:` commit and the last
   `ai-edit:` commit is the record of what the AI changed.
4. **The author reviews every change** and keeps, rewrites or reverts it. Changes the author
   rewrites in his own words are committed as `own-revision:`.
5. **Disclose it.** A published post that went through this stage ends with one line, for
   example: "Written by the author; copy-edited with AI assistance after the author's own draft.
   The edit history is in the pull request." Record the commit range in the post table.
6. **Promote from `elsewhere` without losing the diff.** When a draft is written privately before
   opening a public pull request, commit the frozen `own-draft:` snapshot first on the public pull
   request branch, then commit any `ai-edit:` and `own-revision:` passes separately on top of it.
   That way the public pull request preserves the authorship diff without exposing early scratch
   history.

## 4. Mapping posts to the theses

| Group | Thesis | Topics | Thesis sections |
|---|---|---|---|
| Foundation | T1: deploy and assess on one scale | 1 to 6 | [3 (T1)](../thesis/thesis.md#t1-foundation-deploy-and-assess-on-one-scale), 7, 8, 9; research design 1, 4, 5 |
| Map | T2: one traceable map of the upstream AVD world | 7 to 12 | [3 (T2)](../thesis/thesis.md#t2-map-one-traceable-map-of-the-upstream-avd-world), 6, 8, 9; research design 1, 4, 8 |
| Intelligence | T3: self-healing and self-improving, with a person in the loop for what matters | 13 to 18 | [3 (T3)](../thesis/thesis.md#t3-intelligence-self-healing-and-self-improving-with-a-person-in-the-loop-for-what-matters), [5](../thesis/thesis.md#5-method-for-t3-the-human-in-the-loop-oversight-rubric), 8 |
| Meta | The research itself | 19 to 24 | Abstract, 1, 2, [7](../thesis/thesis.md#7-research-method), [9](../thesis/thesis.md#9-threats-to-validity); research design 2, 3, 8 |

The tracker gives the exact sections per topic.

### Evidence gates

A post may only claim what the evidence supports today. Each topic in the tracker carries a gate:

- **ready:** the topic is about a design, a method or a process that exists and can be read in
  the public repositories. The post can argue it fully.
- **framing:** the question and the design can be written now, but the result cannot. The post
  must say the hypothesis is untested and name the run that would test it.
- **waits:** the topic is about a result that does not exist yet. Read and take notes now; draft
  after the evidence lands.

The gates follow thesis section 8 and the order of operations behind the research design: the
offline work (provenance, statistics, registry, design, privacy, scoring) comes first, then the
repeated proof-gate runs (Half A), then replication by someone else, then the controlled trials
(Half B). T3 is parked by
[decision 0034](../knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md), so T3
posts that need results wait for that gate to open. Update a gate in the tracker when thesis
section 8 changes.

## 5. Sources and credit (Zotero)

Sources are tracked in **Zotero**: the free desktop app with its browser connector, synced through
a free Zotero account, with the iOS app for reading on the iPad. It exports to BibTeX or CSL JSON
when a post or the thesis needs a reference list.

### Setup

1. Create one top-level collection, `avd-ops research`, with four sub-collections: `T1`, `T2`,
   `T3` and `Meta`. File each item under every thesis it serves.
2. Tag each item with the topics and posts it serves: `topic-07`, `post-03`. Two more tags carry
   its state: `lead` (not yet read by the author) and `read` (read, notes written).
3. For stable citation keys, the free Better BibTeX plugin for the desktop app is a common choice
   (a key like `hevner2004design`). Without it, use the Zotero item key. Whichever is used goes in
   the `Zotero key` column of [sources.md](sources.md).
4. Turn on automatic snapshots for web pages, so every web source keeps a copy as it was read.
5. For items that still have no PDF after Zotero's "Find Full Text", attach open-access PDFs
   or browser snapshots manually (or use a local PDF-attachment helper kept elsewhere),
   skipping paywalled sites and checking a dry run before uploading.

### Rules

- **Capture first.** Add a source to Zotero when it is found, before reading it, tagged `lead`.
- **Cite the primary source.** Cite the paper, the standard or the documentation page itself, not
  a blog post or a summary about it. If only a secondary source was read, cite that and say so.
- **Notes in the author's own words,** one Zotero note per source: what it claims, what evidence
  it gives, and how it bears on the topic. No pasted passages beyond short quotations marked as
  such, with a page or section.
- **Web sources carry an access date and a snapshot.** Microsoft Learn pages also carry the
  page's `updated_at` date or `git_commit_id` where shown, the same pin the avd-assess map uses.
- **Repository sources are pinned.** Cite a file in the family's repositories at a commit
  (`.../blob/<commit>/<path>`), never at a branch, so the citation keeps meaning what it meant.
- **AI-found leads stay unverified** until the author has read the source. A lead is tagged
  `lead` in Zotero and marked `lead` in [sources.md](sources.md); it becomes a citation only when
  the author changes it to `read`.
- **Our own results cite the run record.** A claim from a sandbox run cites its run record
  (contract C17 in avd-assess) and, where one exists, its benchmark result (C25), not a chat, a
  screenshot or a memory of the run. No run record, no claim.
- **Credit what shaped the work,** including the family's own decisions, lessons and red-team
  reviews where they are public, and the tools used to edit (section 3).

## 6. Where drafts and posts live

- **Pre-registration and public index:** the thesis and protocol in `docs/thesis/`, this plan,
  [tracker.md](tracker.md), and [sources.md](sources.md) stay in this repository as the public
  single source of truth.
- **Drafts:** short drafts may live on a branch `research/post-NN-short-name` in this repository,
  at `docs/research/drafts/NN-short-name.md` with a draft pull request, where the branch history is
  the authorship record (section 3). Longer drafts, voice or interview notes, external peer review,
  and pre-redaction analysis may live `elsewhere` (a private drafting workspace, left unnamed here
  and recorded as `elsewhere` in the tracker) and promote into this repository on a release cadence
  via a pull request that preserves the `own-draft:` to `ai-edit:` commit sequence (section 3) and
  clears section 7. Records from real estates (`source: estate`) stay strictly offline and
  maintainer-only per [research-design.md](../thesis/research-design.md) section 6 and are never
  placed in a workspace shared with outside reviewers.
- **Published posts:** `docs/blog/YYYY-MM-DD-short-name.md`, which renders to the avd-ops.dev blog
  with the rest of the site. The site's rules and tests apply to anything published there.
- **The tracker** lives in [tracker.md](tracker.md): plain Markdown tables, editable in the GitHub
  web editor on an iPad. A spreadsheet format was considered and left out: links in Markdown stay
  clickable, and one file is easier to keep current than two.

## 7. Public-safety checklist

Run this before a draft becomes `own-draft-done`, and again before `published`.

- [ ] No tenant, subscription, object or client IDs, domains (other than the project's own),
      IP addresses, emails, secrets, or host and user names.
- [ ] No employer, customer or tenant names, and nothing from a real estate or an engagement.
- [ ] Nothing from a private repository, private notes, a private run vault or the potentially
      paid roadmap. Quote only public red-team findings, decisions and lessons.
- [ ] No project named in the `banned` list of [repos.json](../../repos.json).
- [ ] Third-party vendor or product names appear neutrally and factually (decision 0036) with no
      endorsement, SLA, or affiliation implied.
- [ ] Every result names its run record and every claim its source; nothing is called proven
      unless thesis section 8 says it ran with evidence kept.
- [ ] Topic 18 (tripwires and decoys) stays at the level of the public tripwire spec; no decoy
      that is meant to stay private is described.
- [ ] American English, no em dashes, plain words.
- [ ] `node --test "tests/*.test.mjs"` passes after the post is added.

## 8. Cadence

A suggestion for the maintainer to change: **one post every two weeks**, reading for the next
post while drafting the current one. Start with the topics marked `ready`, because their sources
exist today; take the `framing` and `waits` topics as the runs land. A possible first run,
quickest first: 19, 6, 11, 23, 24, 20, then 9, 10, 7, 8, 5, 3. Review the order at the end of each
post.

## 9. Keeping this plan current

- Change a status, a date or a post mapping directly in [tracker.md](tracker.md).
- Add a source to [sources.md](sources.md) when it enters Zotero, with its key and a one-line note.
- When thesis section 8 changes, recheck the evidence gates in the tracker.
- New topics get the next number; retired topics stay in the table with a note, so the numbering
  never moves.
