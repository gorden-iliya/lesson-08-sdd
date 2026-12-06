<!-- ──────────────────────────────────────────────────────────────────────────
  HOW TO USE THIS FILE  (for you, the student — NOT part of the prompt)

  Everything inside these <!-- ... --> comments is for you. Your editor greys
  them out, so what's left in plain text is the prompt itself.

  The plain text below is a STUB, not a spec. It names WHAT to build; the HOW —
  which filters, the subject vocabulary, how reranking scores candidates, what
  your eval compares — is the exercise, and so are the TRADE-OFFS behind each
  choice. Don't hand this to your agent as-is: fold in your own decisions first,
  and say WHY (what each one buys and what it costs). A blank where a decision
  should be is a wrong answer.

  Setup:
  - Rename CLAUDE.md-example -> CLAUDE.md so your agent reads the conventions.
  - Only TWO files are provided — client.py (OpenSearch + Bedrock wiring) and
    judges.py (the eval judges) — plus the data/. Everything else is yours.
  - Your Part 1 collection is already up; you are NOT re-provisioning AWS. You
    ARE rebuilding the index INSIDE it, this time with the metadata fields
    filtering needs. Bring the same `.env`.
  - When it runs: populate the index, run your eval, then invoke validate-lab to
    score it against the reference.
─────────────────────────────────────────────────────────────────────────── -->

# Build: a filtered + reranked RAG pipeline, and measure the mix

Build a RAG pipeline over the NovaOps corpus in `data/` that **filters** retrieval on
document metadata AND **reranks** what survives, then **measures** the combination
against a plain (no filter, no rerank) baseline over the shipped question set
(`data/eval_questions.jsonl`).

Import and build on these two — don't rewrite them:

- `client.py` — OpenSearch + Bedrock wiring: the client, `embed_text()`, shared constants.
- `judges.py` — the eval judges. Score your answers with them.
