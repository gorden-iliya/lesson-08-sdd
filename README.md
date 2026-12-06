# Lesson 7 — RAG Advanced · Spec-Driven Build (SDD)

The build-it-yourself half of Lesson 7. You've studied the worked lab in
[`../code/`](../code/) — Part 2's **filtering** and Part 3's **reranking**. Now
**combine both levers** into one retrieval pipeline — over an index you tag
yourself — and measure the mix, driving a coding agent with `PROMPT.md`, then score
yourself with the `validate-lab` skill.

## How it works

You build in a **fresh clone of the build slate** so your agent starts from a
focused slate. Only the **OpenSearch/Bedrock wiring** (`client.py`) and the **three
eval judges** (`judges.py`) are provided — the metadata index, the subject
vocabulary + tagger, the filter+rerank pipeline, and its eval are all yours to
write. No answer key, no rubric to game. You clone **just** the standalone
`lesson-07-rag-advanced-sdd` repo (§1) — the reference answer lives in a
*different* repo, so it isn't even downloaded. This `SDD/` folder (in the
reference repo) holds the **task** (`PROMPT.md`) and the **validator**
(`validate-lab/`).

## 1. Get a clean build workspace

Clone **just the build slate** into a fresh folder — also sent via WhatsApp /
Google Drive:

```bash
git clone <git path>
cd lesson-07-rag-advanced-sdd
# create a working .env here before the next line
source setup.sh                  # venv + deps + Bedrock smoke test
mv CLAUDE.md-example CLAUDE.md   # activate the build conventions your agent reads
```

> The slate ships only the wiring (`client.py`) + the judges (`judges.py`) +
> `data/` + conventions — **not** the metadata index scripts, the subject
> vocabulary, the pipeline, the answer, or the rubric, and no `.env.example`.
> **Bring your own `.env`** (the same one you used for the rest of this lesson). It
> needs `AWS_ACCESS_KEY_ID` + `AWS_SECRET_ACCESS_KEY`, `AWS_REGION` (your
> collection's region), `BEDROCK_MODEL_ID` (`us.amazon.nova-2-lite-v1:0`),
> `BEDROCK_EMBEDDING_MODEL_ID` (`amazon.titan-embed-text-v2:0`), and
> `OPENSEARCH_COLLECTION` — your live collection from Part 1, which must be up (the
> endpoint resolves from its name). You provisioned that collection in Part 1
> (full steps in the reference repo:
> [`code/01-opensearch-setup/00-aws-setup.md`](../code/01-opensearch-setup/00-aws-setup.md));
> here you build a fresh **metadata** index inside it.
>
> **On Windows?** Run these from Git Bash (easiest via VS Code's integrated terminal).

## 2. Build, then populate, then measure

Hand your agent the task — **`PROMPT.md` in this `SDD/` folder** (open it and paste
it, or point your agent at it). It's a *partial* spec; the load-bearing decisions
are yours (the `▢ YOU DECIDE` block — the subject vocabulary is the big one).

Your build produces its own index scripts, its pipeline, and its eval. Once they
exist, populate the index and run the eval — names are whatever your agent chose;
the reference uses:

```bash
python create_index.py   # the metadata index (audience / subjects / last_updated)
python ingest.py         # parse frontmatter, tag subjects (Nova), embed + index (~1 min)
python eval.py           # baseline vs the filter+rerank mix, scored by the 3 judges
```

## 3. Validate

Back here in this lesson's `SDD/` folder, invoke the **validate-lab** skill. It
asks for the path to your build folder, then scores your pipeline against the
reference (the subject taxonomy + tagger, Part 2's filters + planner, and Part 3's
reranker) out of 100 — naming what's missing, weaker, or better per check, with a
cheat prompt if you're out of time.
