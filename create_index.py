"""Drop and recreate INDEX_NAME with the metadata fields filtering needs.

WARNING: deletes the existing index (including Part 1's metadata-less chunks).
"""

import time

from config import require_env

require_env()

from opensearchpy.exceptions import NotFoundError

from client import EMBED_DIM, INDEX_NAME, opensearch_client

INDEX_BODY = {
    "settings": {"index": {"knn": True}},
    "mappings": {
        "properties": {
            # No "engine": this Serverless collection rejects it and picks the engine itself.
            "embedding": {
                "type": "knn_vector",
                "dimension": EMBED_DIM,
                "method": {"name": "hnsw", "space_type": "l2"},
            },
            "text": {"type": "text"},
            "doc": {"type": "keyword"},
            "chunk_id": {"type": "integer"},
            "corpus": {"type": "keyword"},
            "audience": {"type": "keyword"},
            "subjects": {"type": "keyword"},  # keyword fields accept arrays as-is
            "last_updated": {"type": "date", "format": "yyyy-MM-dd"},
        }
    },
}


TIMEOUT_S = 300
POLL_S = 5


def wait_until(check, what: str) -> None:
    """Poll check() until it's true. Serverless applies index deletes/creates
    asynchronously, so acting on the next step too early races the previous one."""
    deadline = time.time() + TIMEOUT_S
    while True:
        if check():
            print(f"  verified: {what}")
            return
        if time.time() > deadline:
            raise SystemExit(f"Timed out after {TIMEOUT_S}s waiting for: {what}")
        print(f"  waiting for: {what} ...")
        time.sleep(POLL_S)


def is_empty(client) -> bool:
    try:
        return client.count(index=INDEX_NAME)["count"] == 0
    except NotFoundError:
        return False


def main() -> None:
    client = opensearch_client()
    if client.indices.exists(index=INDEX_NAME):
        client.indices.delete(index=INDEX_NAME)
        print(f"Deleting index '{INDEX_NAME}'...")
        wait_until(lambda: not client.indices.exists(index=INDEX_NAME), "index deleted")

    client.indices.create(index=INDEX_NAME, body=INDEX_BODY)
    print(f"Creating index '{INDEX_NAME}'...")
    wait_until(lambda: client.indices.exists(index=INDEX_NAME), "index exists")
    wait_until(lambda: is_empty(client), "index is empty (no previous records)")
    print(f"Index '{INDEX_NAME}' ready.")


if __name__ == "__main__":
    main()
