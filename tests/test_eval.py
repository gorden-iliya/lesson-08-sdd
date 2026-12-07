from eval import ARMS, Arm, average, format_table, load_questions, score

EMPLOYEE_Q = {"audience": "employee", "expect_refusal": True, "key_facts": []}
MANAGER_Q = {"audience": "manager", "expect_refusal": False, "key_facts": ["x"]}


def test_average_skips_nulls():
    assert average([1.0, None, 0.5]) == 0.75
    assert average([True, False, None, True]) == 2 / 3
    assert average([None, None]) is None


def test_empty_context_nulls_all_judge_metrics_without_calling_judges():
    scores = score(EMPLOYEE_Q, contexts=[], answer="Not found", refused=True)
    assert scores == {
        "faithfulness": None,
        "context_relevance": None,
        "completeness": None,
        "refusal_ok": True,
    }


def test_refusal_ok_compares_with_expectation():
    assert score(MANAGER_Q, [], "", refused=True)["refusal_ok"] is False
    assert score(EMPLOYEE_Q, [], "", refused=False)["refusal_ok"] is False


def test_arm_configs():
    assert ARMS == [
        Arm("Baseline", filter=False, rerank=False),
        Arm("Filter", filter=True, rerank=False),
        Arm("Rerank", filter=False, rerank=True),
        Arm("Filter + Rerank", filter=True, rerank=True),
    ]


def test_table_has_one_row_per_arm_and_na_for_empty_metric():
    metrics = {
        "faithfulness": [1.0],
        "context_relevance": [0.5],
        "completeness": [None],
        "refusal_ok": [True],
    }
    table = format_table({"Baseline": metrics})
    row = table.splitlines()[2].split()
    assert row == ["Baseline", "1.00", "0.50", "n/a", "1.00"]


def test_question_file_loads_in_order():
    questions = load_questions()
    assert len(questions) == 10
    assert questions[0]["id"] == "SEV_3YR"


def test_lever_questions_exercise_date_and_subjects():
    from datetime import date

    from eval import ROOT, load_questions

    qs = load_questions(ROOT / "data" / "eval_questions_levers.jsonl")
    by_lever = {}
    for q in qs:
        by_lever.setdefault(q["lever"], []).append(q)
        assert q["audience"] in ("employee", "manager")
        assert q["expect_refusal"] or q["key_facts"]
    assert set(by_lever) == {"date", "subjects"}
    for q in by_lever["date"]:
        date.fromisoformat(q["updated_after"])  # yyyy-MM-dd
