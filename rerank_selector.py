"""`rank` tool output -> which candidates become the final context. Pure."""

THRESHOLD = 0.3
TOP_K = 3
MAX_PER_DOC = 2


def parse_scores(scores: list, n_candidates: int) -> dict[int, float]:
    """{index: score} for the usable entries. Malformed entries (bad, out-of-range
    or duplicate index; non-numeric score) are ignored; the first duplicate wins.
    An empty result from non-empty input means the reply was unusable."""
    best: dict[int, float] = {}
    for entry in scores:
        try:
            index, score = int(entry["index"]), float(entry["score"])
        except (KeyError, TypeError, ValueError):
            continue
        if 0 <= index < n_candidates and index not in best:
            best[index] = score
    return best


def select(
    docs: list[str],
    scores: list[dict],
    threshold: float = THRESHOLD,
    top_k: int = TOP_K,
    max_per_doc: int = MAX_PER_DOC,
) -> list[int]:
    """Indices of the kept candidates, best first.

    `docs[i]` is candidate i's Document; `scores` is the model's [{index, score}].
    Drop scores below the threshold, sort descending, then fill up to top_k taking
    at most max_per_doc per Document (so one Document can't crowd out another that
    the question also needs). Never pads: may return fewer than top_k, or none.
    """
    best = parse_scores(scores, len(docs))

    ranked = sorted(
        (i for i, s in best.items() if s >= threshold),
        key=lambda i: (-best[i], i),  # ties: keep the vector-search order
    )
    kept: list[int] = []
    per_doc: dict[str, int] = {}
    for i in ranked:
        if per_doc.get(docs[i], 0) >= max_per_doc:
            continue
        kept.append(i)
        per_doc[docs[i]] = per_doc.get(docs[i], 0) + 1
        if len(kept) == top_k:
            break
    return kept
