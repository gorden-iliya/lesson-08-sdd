"""Query -> context -> grounded answer or Refusal. One entry point, ask(), so the
eval can run every arm through the same code by flipping `filter` / `rerank`.

CLI:  python pipeline.py "How much severance do I get?" --role employee
"""

import argparse
import os
from dataclasses import dataclass, field

from config import require_env

require_env()

from client import INDEX_NAME, bedrock, embed_text, opensearch_client
from filters import ROLES, build_filter
from planner import pick_subjects

MODEL_ID = os.environ["BEDROCK_MODEL_ID"]
FINAL_K = 3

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


_client = None


def _os_client():
    global _client
    if _client is None:
        _client = opensearch_client()
    return _client


def retrieve(question: str, filter_clause: dict, k: int) -> list[str]:
    """Top-k chunk texts by vector score among chunks matching filter_clause."""
    body = {
        "size": k,
        "_source": ["text"],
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
    return [h["_source"]["text"] for h in hits]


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
        inferenceConfig={"temperature": 0.0, "maxTokens": 800},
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
    if rerank:
        raise NotImplementedError("rerank arrives in #8")

    # The access clause is always on. `filter` adds the Planner's Subjects (an
    # empty pick adds no Subject clause) and the caller's date.
    subjects = pick_subjects(question) if filter else []
    clause = build_filter(role, subjects, updated_after if filter else None)
    contexts = retrieve(question, clause, FINAL_K)
    if not contexts:
        return Answer(REFUSAL_NOTICE, contexts, subjects, refused=True)

    text = generate_answer(question, contexts)
    if is_refusal(text):
        return Answer(REFUSAL_NOTICE, contexts, subjects, refused=True)
    return Answer(text, contexts, subjects)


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
    parser.add_argument("--show-context", action="store_true")
    args = parser.parse_args()
    if args.updated_after and not args.filter:
        parser.error("--updated-after needs --filter")

    result = ask(args.question, args.role, args.updated_after, filter=args.filter)
    print(f"refused: {result.refused}\n\n{result.answer}")
    if args.show_context:
        for i, c in enumerate(result.contexts, 1):
            print(f"\n--- context {i} ---\n{c[:400]}...")


if __name__ == "__main__":
    main()
