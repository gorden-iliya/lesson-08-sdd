"""Parse, chunk, embed and bulk-index every Document under data/ into INDEX_NAME."""

import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from config import require_env

require_env()

from opensearchpy import helpers

from chunker import chunk_document, frontmatter_errors, parse_frontmatter, split_title
from client import INDEX_NAME, embed_text, opensearch_client
from subject_cache import cache_key, load_cache, resolve_subjects, save_cache
from subjects import clean_subjects, tag_subjects

ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"
SUBJECT_CACHE_FILE = ROOT / "subject_tags.json"


def load_documents() -> list[tuple[Path, str, dict]]:
    """(path, text, Frontmatter) for every Document; exits listing every invalid one
    before any tagging or embedding is paid for."""
    docs, problems = [], []
    for path in sorted(DATA_DIR.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        meta, _ = parse_frontmatter(text)
        errors = frontmatter_errors(meta)
        if errors:
            problems.append(f"  {cache_key(path, DATA_DIR)}: {'; '.join(errors)}")
        docs.append((path, text, meta))
    if problems:
        raise SystemExit(
            "Invalid Frontmatter — nothing ingested:\n" + "\n".join(problems)
        )
    return docs


def resolve_all_subjects(docs) -> dict[str, list[str]]:
    cache = load_cache(SUBJECT_CACHE_FILE)
    subjects_by_doc, tagged = {}, 0
    for path, text, _ in docs:
        key = cache_key(path, DATA_DIR)
        title, content = split_title(parse_frontmatter(text)[1])
        subjects, hit = resolve_subjects(
            key, cache, lambda t=title, c=content: tag_subjects(t, c), clean_subjects
        )
        if not hit:
            tagged += 1
            save_cache(SUBJECT_CACHE_FILE, cache)  # keep progress if a later call fails
            print(f"  tagged {key}: {subjects}")
        subjects_by_doc[key] = subjects
    print(f"Subjects: {len(docs) - tagged} from cache, {tagged} newly tagged.")
    return subjects_by_doc


def build_chunks(docs, subjects_by_doc) -> list[dict]:
    records = []
    for path, text, meta in docs:
        key = cache_key(path, DATA_DIR)
        _, chunks = chunk_document(text)
        for i, chunk in enumerate(chunks):
            records.append(
                {
                    "text": chunk,
                    "doc": key,
                    "chunk_id": i,
                    "corpus": meta["corpus"],
                    "audience": meta["audience"],
                    "subjects": subjects_by_doc[key],
                    "last_updated": meta["last_updated"],
                }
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
    docs = load_documents()
    client = opensearch_client()
    existing = client.count(index=INDEX_NAME)["count"]
    if existing:
        raise SystemExit(
            f"Index '{INDEX_NAME}' already holds {existing} chunks — ingesting again "
            "would duplicate them. Run create_index.py first."
        )

    records = build_chunks(docs, resolve_all_subjects(docs))
    print(f"Chunked {len(docs)} Documents into {len(records)} chunks; embedding...")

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
