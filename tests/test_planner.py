from planner import PLAN_SYSTEM_PROMPT, PLAN_TOOL
from subjects import SUBJECT_ENUM, SUBJECTS, TAG_TOOL


def subjects_schema(tool: dict) -> dict:
    return tool["toolSpec"]["inputSchema"]["json"]["properties"]["subjects"]


def test_planner_tool_allows_0_to_3_subjects():
    schema = subjects_schema(PLAN_TOOL)
    assert PLAN_TOOL["toolSpec"]["name"] == "pick_subjects"
    assert (schema["minItems"], schema["maxItems"]) == (0, 3)


def test_tagger_and_planner_share_the_same_enum_object():
    assert subjects_schema(PLAN_TOOL)["items"]["enum"] is SUBJECT_ENUM
    assert subjects_schema(TAG_TOOL)["items"]["enum"] is SUBJECT_ENUM


def test_planner_prompt_lists_every_subject_and_allows_empty():
    assert all(name in PLAN_SYSTEM_PROMPT for name in SUBJECTS)
    assert "empty list" in PLAN_SYSTEM_PROMPT
