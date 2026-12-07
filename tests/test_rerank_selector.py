from rerank_selector import select
from reranker import RANK_TOOL

# Ten candidates from four Documents, in vector-search order.
DOCS = ["sev", "sev", "sev", "sev", "term", "conv", "term", "term", "term", "sev"]


def scores(*pairs):
    return [{"index": i, "score": s} for i, s in pairs]


def test_threshold_drops_scores_below_0_3():
    kept = select(DOCS, scores((0, 0.9), (4, 0.3), (5, 0.29)))
    assert kept == [0, 4]  # 0.3 is kept (>=), 0.29 is dropped


def test_top_3_best_first():
    kept = select(DOCS, scores((5, 0.4), (4, 0.95), (0, 0.6), (6, 0.7)))
    assert kept == [4, 6, 0]


def test_fewer_than_3_survivors():
    assert select(DOCS, scores((0, 0.8), (1, 0.1), (2, 0.2))) == [0]


def test_nothing_survives():
    assert select(DOCS, scores((0, 0.1), (1, 0.29))) == []
    assert select(DOCS, []) == []
    assert select([], []) == []


def test_at_most_2_per_document():
    # XSRC_SEV_TERM shape: severance chunks score highest, but a third one is
    # skipped for the lower-scoring playbook chunk.
    kept = select(DOCS, scores((0, 0.95), (1, 0.9), (2, 0.85), (4, 0.6)))
    assert kept == [0, 1, 4]


def test_no_padding_when_only_one_document_survives():
    kept = select(DOCS, scores((0, 0.9), (1, 0.8), (2, 0.7), (3, 0.6), (4, 0.2)))
    assert kept == [0, 1]


def test_malformed_entries_ignored():
    raw = [
        {"index": 99, "score": 1.0},  # out of range
        {"index": -1, "score": 1.0},
        {"index": "x", "score": 1.0},
        {"score": 1.0},
        {"index": 0, "score": "high"},
        {"index": 1, "score": 0.8},
        {"index": 1, "score": 0.1},  # duplicate: first wins
    ]
    assert select(DOCS, raw) == [1]


def test_ties_keep_vector_order():
    assert select(DOCS, scores((5, 0.5), (4, 0.5), (0, 0.5))) == [0, 4, 5]


def test_rank_tool_returns_index_score_list():
    item = RANK_TOOL["toolSpec"]["inputSchema"]["json"]["properties"]["scores"]["items"]
    assert RANK_TOOL["toolSpec"]["name"] == "rank"
    assert item["properties"]["index"]["type"] == "integer"
    assert (
        item["properties"]["score"]["minimum"],
        item["properties"]["score"]["maximum"],
    ) == (0.0, 1.0)


# --- parse_scores and failure handling ----------------------------------------


def test_parse_scores_keeps_usable_entries_only():
    from rerank_selector import parse_scores

    raw = [
        {"index": 0, "score": 0.9},
        {"index": 9, "score": 1},
        {"index": 0, "score": 0.1},
    ]
    assert parse_scores(raw, 3) == {0: 0.9}
    assert parse_scores(["junk", {"index": "a"}], 3) == {}


POOL = [{"doc": d, "chunk_id": i, "text": f"t{i}"} for i, d in enumerate(DOCS)]


def test_rank_error_is_flagged_not_silent(caplog):
    from pipeline import rerank_pool
    from reranker import RankError

    def broken(question, texts):
        raise RankError("rank reply had no tool call")

    chunks, failed = rerank_pool("q", POOL, rank_fn=broken)
    assert (chunks, failed) == ([], True)
    assert "Rerank failed" in caplog.text


def test_unusable_scores_are_flagged(caplog):
    from pipeline import rerank_pool

    chunks, failed = rerank_pool("q", POOL, rank_fn=lambda q, t: [{"oops": 1}])
    assert (chunks, failed) == ([], True)
    assert "no usable scores" in caplog.text


def test_all_low_scores_are_a_real_refusal_not_a_failure():
    from pipeline import rerank_pool

    low = [{"index": i, "score": 0.0} for i in range(len(POOL))]
    assert rerank_pool("q", POOL, rank_fn=lambda q, t: low) == ([], False)


def test_kept_chunks_carry_their_rerank_score():
    from pipeline import rerank_pool

    chunks, failed = rerank_pool(
        "q",
        POOL,
        rank_fn=lambda q, t: [{"index": 4, "score": 0.9}, {"index": 0, "score": 0.5}],
    )
    assert not failed
    assert [(c["doc"], c["chunk_id"], c["rerank_score"]) for c in chunks] == [
        ("term", 4, 0.9),
        ("sev", 0, 0.5),
    ]


def test_eval_reports_rerank_failures():
    from eval import rerank_failure_report

    details = {
        "Baseline": [{"id": "A", "rerank_failed": False}],
        "Rerank": [
            {"id": "A", "rerank_failed": True},
            {"id": "B", "rerank_failed": False},
        ],
    }
    assert rerank_failure_report(details) == [
        "WARNING Rerank: rerank failed on 1 question(s), scored as Refusals: A"
    ]
