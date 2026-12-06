"""Startup check for the .env — every script calls require_env() before touching AWS."""

import os

from dotenv import find_dotenv, load_dotenv

REQUIRED_VARS = (
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY",
    "AWS_REGION",
    "BEDROCK_MODEL_ID",
    "BEDROCK_EMBEDDING_MODEL_ID",
    "OPENSEARCH_COLLECTION",
)


def missing_vars(environ=os.environ) -> list[str]:
    return [name for name in REQUIRED_VARS if not environ.get(name, "").strip()]


def require_env() -> None:
    """Load .env and exit if any required var is missing. Never defaults a value —
    client.py has fallbacks for region/embedding model, so this must run first."""
    load_dotenv(find_dotenv())
    missing = missing_vars()
    if missing:
        raise SystemExit(
            "Missing required .env variables: "
            + ", ".join(missing)
            + "\nAdd them to .env (the one used for the rest of this lesson) and re-run."
        )
