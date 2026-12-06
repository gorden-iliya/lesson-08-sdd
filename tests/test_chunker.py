from itertools import pairwise

from chunker import chunk_document, frontmatter_errors, window_words
from config import REQUIRED_VARS, missing_vars


def doc(n_words: int, title: str = "Severance") -> str:
    body = " ".join(f"w{i}" for i in range(n_words))
    return (
        "---\nlast_updated: 2024-01-29\ncorpus: handbook\naudience: all\n---\n\n"
        f"# {title}\n\n{body}\n"
    )


def words_of(chunk: str) -> list[str]:
    return chunk.split("\n\n", 1)[1].split()


def test_frontmatter_parsed_and_removed():
    meta, chunks = chunk_document(doc(100))
    assert meta == {
        "last_updated": "2024-01-29",
        "corpus": "handbook",
        "audience": "all",
    }
    assert all("---" not in c and "audience" not in c for c in chunks)


def test_title_prefixed_on_every_chunk():
    _, chunks = chunk_document(doc(1000, title="Benefits and Perks"))
    assert len(chunks) > 1
    assert all(c.startswith("Benefits and Perks\n\n") for c in chunks)
    assert all("# Benefits" not in c for c in chunks)


def test_windows_are_250_words_with_50_overlap():
    _, chunks = chunk_document(doc(700))
    windows = [words_of(c) for c in chunks]
    assert all(len(w) == 250 for w in windows[:-1])
    for prev, nxt in pairwise(windows):
        assert prev[-50:] == nxt[:50]
    assert windows[1][0] == "w200"  # stride 200


def test_every_word_is_covered():
    _, chunks = chunk_document(doc(987))
    covered = {w for c in chunks for w in words_of(c)}
    assert covered == {f"w{i}" for i in range(987)}


def test_tiny_tail_merged_into_previous_chunk():
    # 0-249, 200-449, then only 30 words remain after 449 -> merged: last chunk is 200-479.
    windows = window_words([str(i) for i in range(480)])
    assert len(windows) == 2
    assert windows[-1][0] == "200" and windows[-1][-1] == "479"
    assert len(windows[-1]) == 280


def test_tail_of_50_or_more_gets_its_own_chunk():
    windows = window_words([str(i) for i in range(500)])
    assert len(windows) == 3
    assert windows[-1] == [str(i) for i in range(400, 500)]


def test_short_document_is_one_chunk():
    _, chunks = chunk_document(doc(120))
    assert len(chunks) == 1 and len(words_of(chunks[0])) == 120


VALID = {"last_updated": "2024-01-29", "corpus": "handbook", "audience": "all"}


def test_valid_frontmatter_has_no_errors():
    assert frontmatter_errors(VALID) == []
    assert frontmatter_errors({**VALID, "audience": "manager"}) == []


def test_audience_outside_all_or_manager_rejected():
    for bad in ("employee", "Manager", "everyone"):
        errors = frontmatter_errors({**VALID, "audience": bad})
        assert len(errors) == 1
        assert bad in errors[0]


def test_last_updated_must_be_yyyy_mm_dd():
    for bad in (
        "2024-1-29",
        "29-01-2024",
        "2024/01/29",
        "2024-02-30",
        "2024-01-29T10:00",
    ):
        errors = frontmatter_errors({**VALID, "last_updated": bad})
        assert len(errors) == 1, bad
        assert bad in errors[0]
    assert frontmatter_errors({**VALID, "last_updated": "2024-02-29"}) == []  # leap day


def test_missing_frontmatter_fields_reported():
    meta, _ = chunk_document("# No Frontmatter\n\nsome text")
    errors = frontmatter_errors(meta)
    assert errors == [
        "missing 'corpus'",
        "missing 'audience'",
        "missing 'last_updated'",
    ]


def test_missing_env_vars_reported():
    env = {name: "x" for name in REQUIRED_VARS}
    assert missing_vars(env) == []
    env["AWS_REGION"] = "  "
    del env["OPENSEARCH_COLLECTION"]
    assert missing_vars(env) == ["AWS_REGION", "OPENSEARCH_COLLECTION"]
