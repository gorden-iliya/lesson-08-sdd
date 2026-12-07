# PRD — Filtered + Reranked RAG over the NovaOps Knowledge Base

> Vocabulary follows [`CONTEXT.md`](../CONTEXT.md). Terms in **bold** are defined there.

## Problem Statement

NovaOps employees and managers ask HR and management questions ("How much severance do I get?", "How often should I hold 1:1s?"). The answers live across two corpora — the employee handbook (visible to everyone) and the manager playbook (managers only). A plain vector search over both:

- **leaks** manager-only content to employees (an employee asking how to run a performance review gets the playbook's answer);
- **dilutes** the context with off-topic chunks that merely sound similar, lowering answer quality;
- gives no way to scope a search to recently updated content;
- has no measurement showing whether filtering or reranking actually helps, or what each one costs.

## Solution

A RAG pipeline that:

1. Ingests every **Document** into the existing OpenSearch collection as overlapping **Chunks**, each carrying the Document's **Frontmatter** (`audience`, `corpus`, `last_updated`) and its **Subjects** as filterable metadata.
2. At query time, takes a **Query** (question + required **Reader role** + optional **Last updated** cutoff), lets a **Planner** choose Subjects, and filters retrieval by role, Subjects and date.
3. **Reranks** a **Candidate pool** of 10 down to at most 3 chunks (at most 2 per Document), dropping weak candidates.
4. Answers strictly from that context, or returns a **Refusal** when the docs don't contain the answer.
5. Measures four **Eval arms** — **Baseline**, Filter, Rerank, Filter + Rerank — with the three provided LLM judges plus a refusal check, so the contribution of each lever is visible.

## User Stories

### Asking questions

1. As an employee, I want to ask a question in plain language and get an answer grounded in the handbook, so that I don't have to read policy documents end to end.
2. As an employee, I want to be unable to retrieve manager-playbook content, so that confidential management guidance isn't exposed to me.
3. As a manager, I want my searches to cover both the handbook and the manager playbook, so that cross-cutting questions (e.g. severance owed to a report being terminated) are answered from both.
4. As a caller, I want to pass the Reader role explicitly with every Query, so that access is decided by who I am and never guessed from the question text.
5. As a user, I want to optionally restrict a Query to content updated on or after a given date, so that I can focus on recently revised policies.
6. As a user, I want the date cutoff to be inclusive, so that a document updated exactly on that date is included.
7. As a user, I want the system to narrow the search to the relevant topics automatically, so that unrelated documents don't crowd out the answer.
8. As a user, I want the search to still run across all topics when the system can't match my question to any topic, so that an internal classification miss doesn't silently block my search.
9. As a user, I want the answer to use only the retrieved docs, so that I can trust it isn't invented.
10. As a user, I want a clear "not found in the docs" response when the docs don't contain the answer, so that I'm not misled by a confident guess.
11. As a user, I want that response flagged as a refusal, so that downstream tooling can tell an answer from a non-answer.
12. As a user asking an off-topic question (e.g. last quarter's AWS bill), I want a refusal rather than a stretched answer from loosely related chunks.
13. As an employee asking a manager-flavoured question, I want an answer only from content I'm allowed to see (the handbook), or a refusal if it has nothing relevant, so that the access boundary holds even when I ask directly. Manager-playbook content must never reach me.
14. As a user whose question is too vague and lands in the wrong topic, I want an incomplete or refused answer rather than a guess, so that I learn to ask a more focused question.

### Ingesting and tagging

15. As an operator, I want one command to recreate the index with the metadata fields filtering needs, so that the index schema is reproducible.
16. As an operator, I want recreating the index to remove the existing one first, so that stale, metadata-less chunks from Part 1 don't pollute results.
17. As an operator, I want one command to ingest the whole corpus, so that populating the index is a single step.
18. As an operator, I want each Document split into 250-word windows overlapping by 50 words, so that no fact is lost at a chunk boundary.
19. As an operator, I want a tiny trailing window merged into the previous chunk, so that the index doesn't contain fragment chunks.
20. As an operator, I want the Frontmatter stripped from chunk text and stored as metadata instead, so that metadata is filterable and doesn't pollute the embedding.
21. As an operator, I want each chunk's text prefixed with its Document title, so that a mid-document window is still self-describing to the embedder, tagger and judges.
22. As an operator, I want each Document tagged with 1–3 Subjects from a fixed vocabulary of nine, so that tagging and query-time topic selection share one language.
23. As an operator, I want the model forced to return only valid Subject values, so that a typo or invented tag can never enter the index.
24. As an operator, I want every chunk to carry its Document's Subjects, so that topic filters work at chunk level.
25. As an operator, I want Subject tags cached per Document in a JSON file keyed by relative path, so that re-running ingest doesn't re-pay for tagging.
26. As an operator, I want documents already in the cache to be skipped, so that tagging is incremental.
27. As an operator, I want to force a re-tag by deleting cache entries, so that I can refresh tags after changing the vocabulary.
28. As an operator, I want the moonlighting / conflict-of-interest topic described explicitly in the vocabulary, so that side-job questions map to the right Subject.

### Reranking

29. As a user, I want the system to consider 10 candidates and keep only the best 3, so that the answer sees the most relevant context without noise.
29a. As a user asking a question that spans two Documents (e.g. severance owed to a report being terminated), I want at most 2 of the 3 kept chunks to come from any one Document, so that one Document can't crowd out another the answer also needs.
30. As a user, I want candidates scoring below 0.3 discarded even if that leaves fewer than 3 — the per-Document cap never pads with weaker chunks — so that weak context doesn't drag the answer off-topic.
31. As a user, I want a refusal when no candidate survives reranking, so that I'm told the docs don't cover it.
32. As an operator, I want reranking done in a single model call returning a fixed `[{index, score}]` list, so that it's cheap and deterministic to parse.
33. As an operator, I want no retries or query rewriting in reranking, so that behaviour is predictable and the eval measures one clean pass.

### Evaluation

34. As a developer, I want the eval to loop over the shipped question set, so that every arm is scored on identical questions.
35. As a developer, I want four arms (Baseline, Filter, Rerank, Filter + Rerank), so that I can attribute gains to filtering, reranking, or their combination.
36. As a developer, I want every arm — Baseline included — to search at the question's own Reader role with the access filter always on, so that security is never the variable and the comparison isolates Subjects, date and Rerank.
37. As a developer, I want every arm to hand exactly 3 chunks (or fewer, after rerank drops) to the answerer, so that context-size differences don't confound the comparison.
38. As a developer, I want faithfulness, context relevance and completeness scored by the provided judges, so that results are comparable with the reference.
39. As a developer, I want completeness to reveal when reranking cut a chunk holding a required fact, so that over-aggressive reranking is visible.
40. As a developer, I want a `refusal_ok` metric (refused == expected), so that the refusal questions are graded on behaviour, not prose.
41. As a developer, I want results per arm as `{"faithfulness": [], "context_relevance": [], "completeness": [], "refusal_ok": []}` with one entry per question in file order, so that I can line results up with questions.
42. As a developer, I want `null` where a metric doesn't apply (no key facts, or no context), excluded from averages, so that refusals don't distort quality scores.
43. As a developer, I want a printed arm × metric averages table, so that I can read the outcome at a glance.
44. As a developer, I want the full results — including each answer, its context with each chunk's source (`doc`, `chunk_id`, vector score, and rerank score when reranked), chosen Subjects and refusal flag — saved to a JSON file, so that I can inspect individual failures.

### Configuration and operations

45. As a developer, I want the `.env` validated at startup and execution stopped if any required variable is missing, so that nothing runs on guessed credentials or models.
46. As a developer, I want model IDs and region read from the environment, so that switching models or regions needs no code change.
47. As a developer, I want each model call in its own small function, so that swapping the provider touches one place.

## Implementation Decisions

### Modules

- **Subjects module** — owns the Subject vocabulary (nine names + one-line descriptions), the `tag_subjects` Document tagger, and the JSON tag cache. Single source of the Subject enum used by both tagging and planning.
- **Index creation script** — drops and recreates the shared index (`INDEX_NAME` from the provided client).
- **Ingest script** — parses Frontmatter, chunks, resolves Subjects (cache-first), embeds via the provided `embed_text`, bulk-indexes.
- **Pipeline module** — Planner, filter builder, retrieval, Rerank, answerer, Refusal handling; exposes one entry point taking a Query plus switches for filtering and reranking (so the eval can run every arm through the same code).
- **Eval script** — runs the four arms over the question set, scores with the provided judges, prints the table, writes the results file.
- **Provided, not modified** — the OpenSearch/Bedrock client module and the judges module.

Deep, pure modules extracted for isolation and testing:

- **Chunker** — Document text → Frontmatter dict + list of chunk texts (250 words, 50 overlap, stride 200; tail < 50 words merged; title prefix).
- **Filter builder** — (role, Subjects, updated_after) → OpenSearch filter clause.
- **Rerank selector** — `rank` tool output → kept candidates: drop score < 0.3, sort descending, fill up to 3 taking at most 2 per Document; never pads, so it may return fewer than 3 or none.
- **Subject cache** — load / lookup / write keyed by path relative to the data folder.

### Index schema

Fields per chunk: k-NN vector (1024-dim, Titan V2), `text`, `doc` (relative path), `chunk_id`, `corpus` (keyword), `audience` (keyword), `subjects` (keyword array), `last_updated` (date).

### Access and filters

- `employee` → `audience ∈ {all}`; `manager` → `audience ∈ {all, manager}`. Reader role is caller input only.
- The access clause is applied on every Query, whatever the `filter` switch says. The `filter` switch adds only the Subjects and date clauses.
- Subjects filter matches **any** of the chosen Subjects. Empty Planner result → no Subjects filter (role and date filters still apply).
- Date filter: `last_updated ≥ updated_after`, only when the caller supplies it.
- Filters are applied inside the k-NN query (pre-filter), not after retrieval.
- No fallback when the Planner chooses wrong Subjects.

### Model calls (Bedrock Converse, temperature 0, forced tools)

| Tool | Used by | Output | Constraints |
|---|---|---|---|
| `tag_subjects` | Document tagger (ingest) | `{subjects: [enum]}` | 1–3 items from the nine Subjects |
| `pick_subjects` | Planner (per question) | `{subjects: [enum]}` | 0–3 items; empty = no Subject filter |
| `rank` | Rerank (per Query) | `{scores: [{index: int, score: number}]}` | index 0-based into the 10 candidates; score 0.0–1.0 |

The answerer is a plain Converse call instructed to answer only from the provided context.

### Refusal

- Triggered when the final context is empty (answerer not called) or when the answerer replies with the fixed notice (its answer starts with "Not found in the docs").
- The provided `refused()` heuristic is not used for this decision: its phrase list ("cannot answer", "unable to", …) also matches correct answers that quote the docs, e.g. "If you cannot answer these questions, more review is needed".
- Response: a fixed "not found in the docs" notice containing a phrase `refused()` recognises (so graders using `refused()` still detect it), with `refused = True`.

### Eval arms

| Arm | Audience | Subjects | Date | Rerank |
|---|---|---|---|---|
| Baseline | question's role | — | — | — |
| Filter | question's role | Planner | caller | — |
| Rerank | question's role | — | — | yes (10 → ≤3) |
| Filter + Rerank | question's role | Planner | caller | yes (10 → ≤3) |

Non-rerank arms take the top 3 by vector score. Judge scores are used as returned (no binarising). `refusal_ok = (refused == expect_refusal)`. `null` for completeness on questions with no key facts, and for all three judge metrics when the context is empty.

#### Lever questions

The shipped set (`data/eval_questions.jsonl`) has no `updated_after` and few questions where Subjects change the top 3, so the Filter arm's levers are exercised by a separate set, `data/eval_questions_levers.jsonl` (run with `python eval.py --questions data/eval_questions_levers.jsonl --out eval_results_levers.json`). Each row carries `lever` and a `note` explaining why it moves:

| Question | Lever | What it checks |
|---|---|---|
| DATE_SEV_OLD | date | `updated_after` 2025-01-01 excludes `severance.md` (2024-01-29) → Refusal expected |
| DATE_PTO_BOUNDARY | date | `updated_after` 2025-03-07 = `benefits-and-perks.md`'s date → kept (inclusive bound) |
| DATE_PTO_AFTER | date | `updated_after` 2025-03-08 excludes it → Refusal expected |
| SUBJ_FIRST_WEEK | Subjects | unfiltered top 3 pulls in `how-we-work` / `benefits-and-perks`; Subjects keep it to `getting-started` |
| SUBJ_ONBOARD_EQUIP | Subjects | unfiltered top 3 includes a `titles-for-ops` chunk; Subjects replace it |

Baseline and Rerank ignore the date (only `filter` applies it), so they answer the DATE_* Refusal questions — that gap is the date lever's effect. Result at merge: Baseline 0.60 / Filter 1.00 `refusal_ok`; context relevance 0.67 → 1.00; completeness 0.50 → 0.85.

### Configuration

`.env` loaded via `load_dotenv(find_dotenv())`; required: `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`, `BEDROCK_MODEL_ID`, `BEDROCK_EMBEDDING_MODEL_ID`, `OPENSEARCH_COLLECTION`. Missing any → stop with a message; never default.

## Testing Decisions

- Good tests exercise a module's external behaviour through its public interface — inputs in, outputs out — never its internals. They need no network, AWS, or model access.
- Unit tests (pytest) for the four pure modules:
  - **Chunker** — window sizes and overlap; tail merge; Frontmatter parsed and removed from text; title prefix present.
  - **Filter builder** — employee vs manager audience sets; Subjects present vs empty (no clause); date clause only when supplied, inclusive bound.
  - **Rerank selector** — threshold drop at 0.3; top-3 ordering; fewer than 3 survivors; empty result; 2-per-Document cap; no padding; malformed tool entries ignored.
  - **Subject cache** — hit skips tagging; miss writes the entry; keys are relative paths.
- Model-calling functions and the end-to-end pipeline are verified by running the eval against the live collection — no mocks of Bedrock/OpenSearch.
- No prior test art exists in this slate.

## Out of Scope

- Re-provisioning the OpenSearch collection or any AWS infrastructure.
- Modifying the provided client or judges modules.
- Query rewriting, rerank retries, or Planner fallbacks.
- Recency boosting (date is a filter only).
- Caller-supplied Subjects.
- Section-aware chunking.
- Labelled retrieval metrics (Recall@k, MRR) — the provided LLM judges are the measure.
- A UI or API server; scripts are run from the command line.

## Further Notes

- Recreating the index permanently deletes Part 1's `novaops-kb` contents.
- Access is constant across all four arms (each question is asked at its own Reader role), so differences between arms come only from Subjects, date and Rerank — never from what the reader is allowed to see.
- ACCESS_REVIEW (an employee asking how to run a formal performance review) is labelled `expect_refusal: true` in the shipped question set, but the employee handbook really does cover reviews (the February/August cycle, BambooHR, evidence). Answering it from handbook chunks is accepted behaviour (#18): the access boundary is what matters, and no `manager_playbook` chunk reaches an employee in any arm. Its `refusal_ok` miss is expected and keeps every arm at 0.90; the shipped label is left unchanged.
- After building: run index creation, then ingest, then the eval, then the lesson's validate-lab skill.
