"""Document text -> Frontmatter dict + chunk texts. Pure: no I/O, no network."""

import re
from datetime import datetime

DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")

WINDOW = 250
OVERLAP = 50
STRIDE = WINDOW - OVERLAP
MIN_TAIL = 50


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Split a leading `---` block of `key: value` lines from the body."""
    lines = text.lstrip("﻿").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    for end in range(1, len(lines)):
        if lines[end].strip() == "---":
            meta = {}
            for line in lines[1:end]:
                key, sep, value = line.partition(":")
                if sep:
                    meta[key.strip()] = value.strip()
            return meta, "\n".join(lines[end + 1 :])
    return {}, text


REQUIRED_FIELDS = ("corpus", "audience", "last_updated")
AUDIENCES = ("all", "manager")


def frontmatter_errors(meta: dict[str, str]) -> list[str]:
    """Problems that must block ingest: a missing field, an audience outside
    {all, manager} (it would slip past the role filter), or a last_updated that
    isn't a real yyyy-MM-dd date (the index's date field would reject it)."""
    errors = [f"missing '{f}'" for f in REQUIRED_FIELDS if not meta.get(f)]
    audience = meta.get("audience")
    if audience and audience not in AUDIENCES:
        errors.append(f"audience '{audience}' is not one of {list(AUDIENCES)}")
    last_updated = meta.get("last_updated")
    if last_updated and not is_iso_date(last_updated):
        errors.append(f"last_updated '{last_updated}' is not a valid yyyy-MM-dd date")
    return errors


def is_iso_date(value: str) -> bool:
    # The regex enforces zero-padding (strptime alone accepts 2024-1-5);
    # strptime then rejects impossible dates like 2024-02-30.
    if not DATE_RE.fullmatch(value):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def split_title(body: str) -> tuple[str, str]:
    """Pull out the first `# ` heading as the title; the rest is the content."""
    lines = body.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("# "):
            return line[2:].strip(), "\n".join(lines[:i] + lines[i + 1 :])
    return "", body


def window_words(words: list[str]) -> list[list[str]]:
    """250-word windows, stride 200 (50 overlap). If fewer than 50 words would be
    left after a window, they are merged into it instead of forming a fragment chunk."""
    windows = []
    start = 0
    while start < len(words):
        end = start + WINDOW
        if len(words) - end < MIN_TAIL:
            windows.append(words[start:])
            break
        windows.append(words[start:end])
        start += STRIDE
    return windows


def chunk_document(text: str) -> tuple[dict[str, str], list[str]]:
    meta, body = parse_frontmatter(text)
    title, content = split_title(body)
    prefix = f"{title}\n\n" if title else ""
    chunks = [prefix + " ".join(w) for w in window_words(content.split())]
    return meta, chunks
