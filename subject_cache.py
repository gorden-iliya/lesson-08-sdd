"""Subject tags cached per Document in a JSON file keyed by path relative to the data
folder, so re-running ingest doesn't re-pay for tagging. Delete an entry (or the
file) to force a re-tag. Pure apart from reading/writing that one file."""

import json
from collections.abc import Callable
from pathlib import Path


def cache_key(path: Path, data_dir: Path) -> str:
    return path.relative_to(data_dir).as_posix()


def load_cache(cache_file: Path) -> dict[str, list[str]]:
    if not cache_file.exists():
        return {}
    return json.loads(cache_file.read_text(encoding="utf-8"))


def save_cache(cache_file: Path, cache: dict[str, list[str]]) -> None:
    cache_file.write_text(
        json.dumps(dict(sorted(cache.items())), indent=2) + "\n", encoding="utf-8"
    )


def resolve_subjects(
    key: str,
    cache: dict[str, list[str]],
    tag: Callable[[], list[str]],
    validate: Callable[[object], list[str]],
) -> tuple[list[str], bool]:
    """Cache-first: return (subjects, was_hit). On a miss, call tag() and store the
    result in `cache` (the caller saves it).

    A cached entry counts as a hit only if validate() returns it unchanged. A
    hand-edited typo or a Subject renamed since tagging makes it a miss and the
    Document is re-tagged, so the cache can never put an invalid Subject in the
    index (and isn't silently trimmed to the still-valid part)."""
    entry = cache.get(key)
    if entry and validate(entry) == entry:
        return entry, True
    cache[key] = tag()
    return cache[key], False
