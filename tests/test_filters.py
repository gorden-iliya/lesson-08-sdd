import pytest

from filters import AUDIENCES_BY_ROLE, ROLES, build_filter


def clauses(f: dict) -> list[dict]:
    return f["bool"]["filter"]


def clause_for(f: dict, field: str) -> dict | None:
    for c in clauses(f):
        for kind in ("terms", "range"):
            if field in c.get(kind, {}):
                return c
    return None


def test_employee_sees_only_all():
    assert clause_for(build_filter("employee"), "audience") == {
        "terms": {"audience": ["all"]}
    }


def test_manager_sees_all_and_manager():
    assert clause_for(build_filter("manager"), "audience") == {
        "terms": {"audience": ["all", "manager"]}
    }
    assert set(AUDIENCES_BY_ROLE) == set(ROLES)


def test_unknown_role_rejected():
    with pytest.raises(ValueError):
        build_filter("admin")


def test_role_only_gives_a_single_access_clause():
    assert clauses(build_filter("employee")) == [{"terms": {"audience": ["all"]}}]


def test_subjects_match_any_when_present():
    f = build_filter("employee", ["pay_and_benefits", "time_off_and_leave"])
    assert clause_for(f, "subjects") == {
        "terms": {"subjects": ["pay_and_benefits", "time_off_and_leave"]}
    }


def test_empty_subjects_add_no_clause():
    for empty in ([], ()):
        f = build_filter("manager", empty)
        assert clause_for(f, "subjects") is None
        assert len(clauses(f)) == 1


def test_date_clause_only_when_supplied_and_inclusive():
    assert clause_for(build_filter("employee"), "last_updated") is None
    f = build_filter("employee", updated_after="2025-01-01")
    assert clause_for(f, "last_updated") == {
        "range": {"last_updated": {"gte": "2025-01-01"}}  # gte = inclusive
    }


def test_bad_date_rejected():
    for bad in ("2025-1-1", "01/01/2025", "2025-02-30"):
        with pytest.raises(ValueError):
            build_filter("employee", updated_after=bad)


def test_all_three_clauses_combine_in_one_bool():
    f = build_filter("employee", ["severance_and_termination"], "2024-01-01")
    assert len(clauses(f)) == 3
    for field in ("audience", "subjects", "last_updated"):
        assert clause_for(f, field) is not None
