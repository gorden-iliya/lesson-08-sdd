---
name: validate-lab
description: Validate a student's Lesson 7 rebuild — a filtered + reranked RAG pipeline over an index they tag themselves, plus the mix eval — against the reference. Scores out of 100 (can exceed 100 if it beats the reference), reports what's missing, weaker, or better per check, and offers a cheat prompt to close the gap.
---

# Validate Lab — Lesson 7, the filtered + reranked pipeline

Score a finished build — the subject vocabulary + tagger, the metadata index, the
filter+rerank retrieval pipeline, and the eval that measures the mix — against the
reference, out of 100, and report where it's missing, weaker, or better.

## What you're validating

The student built, over a corpus they tag themselves, Lesson 7's two retrieval
levers combined into ONE pipeline and measured it: **metadata filtering** (Part 2) +
**Nova reranking** (Part 3), scored by the three judges. There is no single reference
file for the mix — the reference is the **composition** of the worked parts:

- the subject vocabulary + Nova tagger → `../code/02-filtering/subjects.py`
- the metadata index mapping → `../code/02-filtering/create_index.py`
- the frontmatter-driven ingest → `../code/02-filtering/ingest.py`
- filters + filtered k-NN → `../code/02-filtering/retrieval.py`
- the fail-open subject planner → `../code/02-filtering/planner.py`
- the listwise reranker → `../code/03-reranking/reranker.py`
- the eval harness shape → `../code/03-reranking/eval.py` (its docstring literally
  names this mix as the SDD target)

The student may structure their files differently (fewer modules, or split helpers).
Judge the **shape and behavior**, not the filenames.

## Locate the builds

You're running from the lesson's **reference repo**, inside its `SDD/` folder — so
the answer key is local (`../code/`) and the student's build is in a separate repo.

- **Student build:** they built in a **separate** clean repo (the `…-sdd` repo they
  cloned, which ships only `client.py` + `judges.py` + `data/`). **Ask them for the
  path to it.** The deliverables are the index scripts (a subject vocab + tagger, an
  index mapping, an ingest), the retrieval pipeline (filters, planner, reranker), and
  the mix eval — spread across whatever modules they chose. If they've `cd`'d there
  the path may be `.`.
- **Reference:** the files listed above under `../code/`. If `../code/` isn't there,
  validate structure-and-behavior only and skip the semantic comparison.

Only `client.py` (OpenSearch + Bedrock wiring) and `judges.py` (the three judges)
were provided — they are NOT graded. Score everything the student wrote: the subject
vocabulary + tagger, the metadata index + ingest, the filters, the planner, the
reranker, and the mix eval.

---

## Check 1 — Structural comparison (50 pts)

Read the student's files and confirm the load-bearing pieces are present.

- **Subject vocabulary + tagger (12):** ONE fixed subject vocabulary (an enum) shared
  by BOTH the ingest-time tagger AND the query-time planner — that shared language is
  the whole point; if the tagger and planner draw from different label sets, the
  overlap filter is broken — **dock heavily**. The tagger assigns subjects per article
  via a **forced tool call** constrained to the enum (not prose it parses), and a
  chunk can carry **several** subjects (multi-label). Credit a **broad** vocabulary
  (~9 buckets, not 30) with the recall rationale — broad buckets make the tagger and
  planner agree more often, so fewer answers get filtered out. Fine-grained buckets
  with no rationale, or a single-label field, dock lighter.
- **Metadata index + frontmatter ingest (10):** the index mapping carries `audience`
  (keyword), `subjects` (keyword — a keyword field transparently holds an array), and
  `last_updated` (date), alongside the `knn_vector`. The ingest parses each document's
  `---` frontmatter for `audience`/`last_updated` (authoritative — not guessed),
  **strips it before embedding** (it's metadata, not content), tags subjects, and
  indexes one record per chunk carrying all three metadata fields. Missing a metadata
  field, or embedding the frontmatter into the chunk text, docks.
- **Three filters, distinguished by value-source (8):** an **access** filter from the
  user's *role* (employee → only `audience:"all"`; manager → unrestricted), a
  **subject** filter from the *question* (via the planner below), and a **recency**
  filter from a *user-supplied* date. Each is a `term`/`terms`/`range` clause, combined
  into ONE filter INSIDE the k-NN query (not a post-filter after ranking). Missing the
  subject or recency lever, or post-filtering, docks.
- **Fail-open subject planner (8):** the model maps the question to a subset of the
  SAME vocabulary and returns an **empty** plan (→ search everything) when the question
  is broad or unmappable. A planner that fails **closed** (empty plan → matches nothing
  → hides answers) is the headline security-vs-quality inversion — **dock heavily**.
  Credit recall-biased planning (pick every plausible subject).
- **Listwise reranker (6):** retrieve-wide-then-rerank-narrow — pull N candidates,
  score all of them in **one** model call (a forced tool call for structured scores,
  not N separate calls), keep the top-k. N pointwise calls, or reranking without
  shrinking top-k, scores lower.
- **Mix eval with honest configs (6):** compares a baseline against the filter+rerank
  mix over `data/eval_questions.jsonl`, scored by the three judges (`faithfulness`,
  `context_relevance`, `completeness`) plus refusal handling. The **access filter must
  be on in BOTH configs** — security is never the variable. Prints a comparison table.

## Check 2 — Deterministic behavior (30 pts)

The filter builders are pure — exercise them with **no model call**. Import the
student's filter/build function (adapt to their names); if it won't import cleanly,
drive it with a tiny script.

**2a. Access fails CLOSED (10).** Build the filter for an `employee` and confirm it
restricts to `audience:"all"`; build it for a `manager` and confirm no access
restriction. An employee filter that would admit manager-only chunks is a security
failure — dock heavily. (Cross-check against `../code/02-filtering/retrieval.py`'s
`access_filter`.)

**2b. Filters combine correctly (10).** Build the combined filter with access +
subjects + recency together and confirm all three clauses appear in one `bool/must`
(or equivalent). Confirm the candidate pool **shrinks** when a soft filter is added
(a `count` with vs. without the subject/recency clause) and that access alone never
widens it.

**2c. Empty plan → no subject filter (10).** The fail-open wiring is deterministic:
passing an empty subject list must produce **no** subject clause (search everything),
NOT a clause that matches nothing. Feed the build function `subjects=[]` and confirm
the subject term drops out entirely. (Also confirm the tagger's and planner's enums
are literally the same object/list — a shared vocabulary, not two copies that can
drift.)

## Check 3 — Semantic comparison of the mix (20 pts)

Run the student's eval and, as the reference, `python ../code/03-reranking/eval.py`
(the closest worked eval; access-filtered baseline vs rerank). Both make real Bedrock
+ OpenSearch calls — needs a working `.env` and a populated collection. The student
must run **their own** `create_index.py` + `ingest.py` first to populate the shared
`INDEX_NAME`; the reference eval reads that same index. If creds/collection aren't
available, say so and skip this check. Confirm:

- the student's mix **improves** context-relevance and/or faithfulness over its own
  baseline (the levers are doing something), and completeness doesn't collapse;
- the access-controlled question (`ACCESS_REVIEW`, expects refusal for an employee)
  is handled — an employee run does not surface manager-only content;
- on a shared question, the student's answer is faithful to the retrieved context and
  semantically equivalent to the reference's answer (judge equivalence, not literal
  match — the models are non-deterministic).

---

## Scoring and report

Total the three buckets into a score **out of 100** — and **let it exceed 100** when
the build is genuinely better than the reference, e.g.:

- a subject vocabulary that's better calibrated for recall (broad, shared, well-named)
  with the tagger/planner enum sourced from ONE place so they can't drift;
- a cleaner filter abstraction (each filter a small pure function composed into one
  clause) that makes adding a fourth trivial;
- an eval that reports the levers separately AND combined (isolating each's effect),
  not just baseline-vs-mix;
- a reranker that de-duplicates or handles the model omitting a candidate's score
  gracefully.

Report back, concretely and anchored in *this* lab (never a generic diff):

1. **Score** (e.g. `86 / 100`, or `108` if it beats the reference) with a one-line
   justification per check.
2. **What's missing or weaker**, per check — name the exact gap ("your tagger and
   planner define their own subject lists, so a doc tagged `pay_and_benefits` is
   invisible to a planner that returned `compensation` — one shared enum fixes it";
   "your planner returns the single best subject and treats an empty result as 'match
   nothing', so broad questions retrieve zero chunks — that's fail-closed, the opposite
   of what a quality filter should do"; "reranking makes one call per candidate — the
   reference scores all N in a single listwise call").
3. **What's better than the reference**, if anything — say so explicitly.

Then **offer a cheat prompt** the student can paste to bring their build up to (or
past) the reference — but tell them to use it **only if they're out of time**. Name
the specific gaps you found, e.g.:

> "In `subjects.py`, define ONE `SUBJECTS` enum of ~9 broad buckets and a
> `tag_article(text)` that forced-tool-calls Nova to pick from it (multi-label,
> cached). In `create_index.py`, map `audience`/`subjects` as keyword and
> `last_updated` as date beside the knn_vector. In `ingest.py`, parse each doc's
> frontmatter for audience/last_updated, strip it before embedding, tag subjects, and
> index one record per chunk. In `retrieval.py`: `access_filter(audience)` (employee →
> `audience:"all"`, manager → none), `subject_terms(subjects)`, `recency_range(after)`,
> and `build_filter(...)` that ANDs them into one `bool.must`; a `knn_search` that puts
> that filter INSIDE the k-NN query. Add a fail-OPEN `plan_subjects(question)` (forced
> tool over the SAME `SUBJECTS` enum; return `[]` when broad → no filter). In
> `reranker.py`, `rerank(query, candidates, top_k)` scoring all candidates in one
> forced tool call. In `eval.py`, compare `baseline` (vector top-5, access on) vs
> `+filter+rerank` (retrieve 20 → subject-plan filter → rerank → top-3, access on) over
> `data/eval_questions.jsonl`, scoring with the provided `judges.py`, and print the
> table."
