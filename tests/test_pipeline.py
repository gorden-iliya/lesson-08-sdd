import pytest

from judges import refused
from pipeline import (
    ANSWER_SYSTEM_PROMPT,
    AUDIENCES_BY_ROLE,
    REFUSAL_NOTICE,
    ROLES,
    ask,
    is_refusal,
)


def test_model_reply_with_notice_is_a_refusal():
    assert is_refusal(REFUSAL_NOTICE)
    assert is_refusal(f"  **{REFUSAL_NOTICE}**\n")
    assert is_refusal("not found in the docs.")


def test_answer_quoting_refusal_like_phrases_is_not_a_refusal():
    # judges.refused() flags this real TERM_STEPS answer because of "cannot answer".
    answer = (
        "1. Contact People Operations early.\n"
        "If you cannot answer these questions, more review is needed before termination."
    )
    assert refused(answer)
    assert not is_refusal(answer)


def test_access_by_role():
    assert AUDIENCES_BY_ROLE["employee"] == ["all"]
    assert sorted(AUDIENCES_BY_ROLE["manager"]) == ["all", "manager"]
    assert set(AUDIENCES_BY_ROLE) == set(ROLES)


def test_refusal_notice_is_recognised_by_refused():
    assert refused(REFUSAL_NOTICE)


def test_answerer_is_told_to_reply_with_the_notice():
    assert REFUSAL_NOTICE in ANSWER_SYSTEM_PROMPT


def test_unknown_role_rejected_before_any_call():
    with pytest.raises(ValueError):
        ask("anything", "admin")
