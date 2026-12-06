import pytest

from judges import refused
from pipeline import ANSWER_SYSTEM_PROMPT, REFUSAL_NOTICE, ask


def test_refusal_notice_is_recognised_by_refused():
    assert refused(REFUSAL_NOTICE)


def test_answerer_is_told_to_reply_with_the_notice():
    assert REFUSAL_NOTICE in ANSWER_SYSTEM_PROMPT


def test_unknown_role_rejected_before_any_call():
    with pytest.raises(ValueError):
        ask("anything", "admin")
