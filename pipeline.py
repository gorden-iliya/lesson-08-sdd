"""Query -> context -> grounded answer or Refusal. One entry point, ask(), so the
eval can run every arm through the same code by flipping `filter` / `rerank`.

CLI:  python pipeline.py "How much severance do I get?" --role employee
"""

import argparse
import logging
import os
from dataclasses import dataclass, field

from config import require_env

require_env()

from client import INDEX_NAME, bedrock, embed_text, opensearch_client
from filters import ROLES, build_filter
from planner import pick_subjects
from rerank_selector import parse_scores, select
from reranker import RankError, rank

log = logging.getLogger(__name__)
MODEL_ID = os.environ["BEDROCK_MODEL_ID"]
FINAL_K = 3
CANDIDATE_POOL = 10  # first-stage k when reranking

# Must contain a phrase judges.refused() recognises ("does not contain"), so graders
# that use refused() still see our Refusals.
REFUSAL_PREFIX = "Not found in the docs"
REFUSAL_NOTICE = (
    f"{REFUSAL_PREFIX}: the documentation does not contain an answer to this question."
)


def is_refusal(answer: str) -> bool:
    """Did the model reply with our notice? We don't use judges.refused() here: its
    phrase list ("cannot answer", "unable to", ...) also matches real answers that
    quote the docs, e.g. "If you cannot answer these questions, more review is needed"."""
    return answer.strip().lstrip("*_# ").lower().startswith(REFUSAL_PREFIX.lower())


ANSWER_SYSTEM_PROMPT = (
    "You answer NovaOps employee questions using ONLY the provided CONTEXT.\n"
    "- Use no outside knowledge.\n"
    "- Answer from the CONTEXT, including partial answers. Applying a rule the "
    "CONTEXT states to the asker's situation counts as answering from it.\n"
    "- Include every relevant detail the CONTEXT gives (numbers, conditions, limits), "
    "and say briefly if part of the question is not covered.\n"
    "- Only if the CONTEXT is unrelated to the question, reply with exactly:\n"
    f"  {REFUSAL_NOTICE}"
)


@dataclass
class Answer:
    answer: str
    contexts: list[str]
    subjects: list[str] = field(default_factory=list)
    refused: bool = False
    # sources[i] says where contexts[i] came from: doc, chunk_id, vector_score,
    # and rerank_score when Rerank was on.
    sources: list[dict] = field(default_factory=list)
    # True when the `rank` reply was unusable: the Refusal then reflects a model /
    # Bedrock problem, not "the docs don't cover it".
    rerank_failed: bool = False


_client = None


def _os_client():
    global _client
    if _client is None:
        _client = opensearch_client()
    return _client


def retrieve(question: str, filter_clause: dict, k: int) -> list[dict]:
    """Top-k chunks ({doc, chunk_id, vector_score, text}) by vector score among
    chunks matching filter_clause."""
    body = {
        "size": k,
        "_source": ["doc", "chunk_id", "text"],
        "query": {
            "knn": {
                "embedding": {
                    "vector": embed_text(question),
                    "k": k,
                    # A filter inside the knn clause is applied during the vector
                    # search (pre-filter), so we still get k hits that all match.
                    "filter": filter_clause,
                }
            }
        },
    }
    hits = _os_client().search(index=INDEX_NAME, body=body)["hits"]["hits"]
    return [
        {
            "doc": h["_source"]["doc"],
            "chunk_id": h["_source"]["chunk_id"],
            "vector_score": h["_score"],
            "text": h["_source"]["text"],
        }
        for h in hits
    ]


def generate_answer(question: str, contexts: list[str]) -> str:
    """One Converse call that answers strictly from the given context."""
    context = "\n\n".join(f"[{i + 1}] {c}" for i, c in enumerate(contexts))
    resp = bedrock.converse(
        modelId=MODEL_ID,
        system=[{"text": ANSWER_SYSTEM_PROMPT}],
        messages=[
            {
                "role": "user",
                "content": [{"text": f"CONTEXT:\n{context}\n\nQUESTION: {question}"}],
            }
        ],
        # 800 cut multi-step answers (TERM_STEPS) mid-sentence; a truncated answer
        # scores as incomplete. 2000 leaves headroom without inviting padding.
        inferenceConfig={"temperature": 0.0, "maxTokens": 2000},
    )
    blocks = resp["output"]["message"]["content"]
    return "".join(b.get("text", "") for b in blocks).strip()


def ask(
    question: str,
    role: str,
    updated_after: str | None = None,
    *,
    filter: bool = False,
    rerank: bool = False,
) -> Answer:
    if role not in ROLES:  # checked before any model call is paid for
        raise ValueError(f"role must be one of {ROLES}, got {role!r}")
    # The access clause is always on. `filter` adds the Planner's Subjects (an
    # empty pick adds no Subject clause) and the caller's date.
    subjects = pick_subjects(question) if filter else []
    clause = build_filter(role, subjects, updated_after if filter else None)
    rerank_failed = False
    if rerank:
        pool = retrieve(question, clause, CANDIDATE_POOL)
        chunks, rerank_failed = rerank_pool(question, pool)
    else:
        chunks = retrieve(question, clause, FINAL_K)
    contexts = [c["text"] for c in chunks]
    sources = [{k: v for k, v in c.items() if k != "text"} for c in chunks]
    # Empty context (nothing retrieved, or nothing survived Rerank) -> Refusal
    # without calling the answerer.
    if not contexts:
        return Answer(REFUSAL_NOTICE, [], subjects, True, sources, rerank_failed)

    text = generate_answer(question, contexts)
    refused = is_refusal(text)
    answer = REFUSAL_NOTICE if refused else text
    return Answer(answer, contexts, subjects, refused, sources, rerank_failed)


def rerank_pool(
    question: str, pool: list[dict], rank_fn=rank
) -> tuple[list[dict], bool]:
    """Retrieve wide, rerank narrow: one listwise `rank` call over the Candidate
    pool, keep <= 3 that score >= 0.3 (max 2 per Document). No retries.

    Returns (kept chunks with rerank_score, failed). An unusable reply keeps
    nothing (-> safe Refusal) but is logged and flagged, so a Bedrock/model problem
    doesn't pass silently as "not in the docs". `rank_fn` is injectable so this
    handling can be tested offline."""
    if not pool:
        return [], False
    try:
        scores = rank_fn(question, [c["text"] for c in pool])
    except RankError as e:
        log.warning("Rerank failed for %r: %s", question[:80], e)
        return [], True
    parsed = parse_scores(scores, len(pool))
    if not parsed:
        log.warning(
            "Rerank failed for %r: no usable scores in %r", question[:80], scores
        )
        return [], True
    if len(parsed) < len(pool):
        log.warning("Rerank scored only %d of %d candidates", len(parsed), len(pool))
    kept = select([c["doc"] for c in pool], scores)
    return [{**pool[i], "rerank_score": parsed[i]} for i in kept], False


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask the NovaOps knowledge base.")
    parser.add_argument("question")
    parser.add_argument("--role", required=True, choices=ROLES)
    parser.add_argument(
        "--updated-after", help="yyyy-MM-dd, inclusive (applied with --filter)"
    )
    parser.add_argument(
        "--filter", action="store_true", help="apply Subject + date filters"
    )
    parser.add_argument("--rerank", action="store_true", help="rerank 10 -> <= 3")
    parser.add_argument("--show-context", action="store_true")
    args = parser.parse_args()
    if args.updated_after and not args.filter:
        parser.error("--updated-after needs --filter")

    result = ask(
        args.question,
        args.role,
        args.updated_after,
        filter=args.filter,
        rerank=args.rerank,
    )
    print(f"refused: {result.refused}\n\n{result.answer}")
    if args.show_context:
        for i, (c, src) in enumerate(zip(result.contexts, result.sources), 1):
            print(f"\n--- context {i}: {src} ---\n{c[:400]}...")


if __name__ == "__main__":
    main()
