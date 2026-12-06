"""(Reader role, Subjects, updated_after) -> one OpenSearch filter clause. Pure."""

from chunker import is_iso_date

ROLES = ("employee", "manager")
# Access fails closed: an employee only ever sees `all` chunks.
AUDIENCES_BY_ROLE = {"employee": ["all"], "manager": ["all", "manager"]}


def build_filter(
    role: str, subjects: list[str] | tuple = (), updated_after: str | None = None
) -> dict:
    """Access clause always; Subjects clause (match ANY) only if Subjects were chosen
    — an empty list means "don't narrow by Subject", never "match nothing"; date
    clause (inclusive) only if the caller supplied a date."""
    if role not in AUDIENCES_BY_ROLE:
        raise ValueError(f"role must be one of {ROLES}, got {role!r}")
    clauses = [{"terms": {"audience": AUDIENCES_BY_ROLE[role]}}]
    if subjects:
        clauses.append({"terms": {"subjects": list(subjects)}})
    if updated_after is not None:
        if not is_iso_date(updated_after):
            raise ValueError(f"updated_after must be yyyy-MM-dd, got {updated_after!r}")
        clauses.append({"range": {"last_updated": {"gte": updated_after}}})
    return {"bool": {"filter": clauses}}
