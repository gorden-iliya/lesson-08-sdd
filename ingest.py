"""Parse, chunk, embed and bulk-index every Document under data/ into INDEX_NAME."""

import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from config import require_env

require_env()

from opensearchpy import helpers

from chunker import chunk_document, frontmatter_errors
from client import INDEX_NAME, embed_text, opensearch_client

DATA_DIR = Path(__file__).parent / "data"


def build_chunks() -> list[dict]:
    records, problems = [], []
    for path in sorted(DATA_DIR.rglob("*.md")):
        rel = path.relative_to(DATA_DIR).as_posix()
        meta, chunks = chunk_document(path.read_text(encoding="utf-8"))
        errors = frontmatter_errors(meta)
        if errors:
            problems.append(f"  {rel}: {'; '.join(errors)}")
            continue
        for i, text in enumerate(chunks):
            records.append(
                {
                    "text": text,
                    "doc": rel,
                    "chunk_id": i,
                    "corpus": meta["corpus"],
                    "audience": meta["audience"],
                    "subjects": [],  # filled by Subject tagging (issue #5)
                    "last_updated": meta["last_updated"],
                }
            )
    # Report every bad Document at once, and before paying for any embeddings.
    if problems:
        raise SystemExit(
            "Invalid Frontmatter — nothing ingested:\n" + "\n".join(problems)
        )
    return records


def wait_for_count(client, expected: int, timeout: int = 180) -> int:
    # Serverless has no refresh API; new docs become searchable after a short delay.
    deadline = time.time() + timeout
    count = 0
    while time.time() < deadline:
        count = client.count(index=INDEX_NAME)["count"]
        if count >= expected:
            break
        time.sleep(10)
    return count


def main() -> None:
    records = build_chunks()
    client = opensearch_client()
    existing = client.count(index=INDEX_NAME)["count"]
    if existing:
        raise SystemExit(
            f"Index '{INDEX_NAME}' already holds {existing} chunks — ingesting again "
            "would duplicate them. Run create_index.py first."
        )

    docs = len({r["doc"] for r in records})
    print(f"Chunked {docs} Documents into {len(records)} chunks; embedding...")

    with ThreadPoolExecutor(max_workers=8) as pool:
        vectors = list(pool.map(lambda r: embed_text(r["text"]), records))
    for record, vector in zip(records, vectors):
        record["embedding"] = vector

    # No _id: vector-search collections in OpenSearch Serverless reject custom document IDs.
    actions = ({"_index": INDEX_NAME, "_source": r} for r in records)
    ok, errors = helpers.bulk(client, actions, chunk_size=100, raise_on_error=False)
    if errors:
        raise SystemExit(
            f"Bulk indexing failed for {len(errors)} chunks; first: {errors[0]}"
        )
    print(f"Indexed {ok} chunks; waiting for them to become searchable...")

    count = wait_for_count(client, len(records))
    status = "OK" if count == len(records) else "MISMATCH"
    print(f"Index count {count} / expected {len(records)} — {status}")
    if count != len(records):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
