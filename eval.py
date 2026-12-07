"""Score every Eval arm over data/eval_questions.jsonl with the provided judges.

Adding an arm = adding one Arm(...) to ARMS. Every arm runs through pipeline.ask(),
so the only differences between arms are the switches below.

Run:  python eval.py            -> prints the arm x metric table, writes eval_results.json
      python eval.py --questions data/eval_questions_levers.jsonl \
                     --out eval_results_levers.json   -> the date / Subject lever set
"""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from config import require_env

require_env()

import judges
from pipeline import ask

ROOT = Path(__file__).parent
QUESTIONS_FILE = ROOT / "data" / "eval_questions.jsonl"
RESULTS_FILE = ROOT / "eval_results.json"
METRICS = ("faithfulness", "context_relevance", "completeness", "refusal_ok")


@dataclass(frozen=True)
class Arm:
    name: str
    filter: bool
    rerank: bool


ARMS = [
    Arm("Baseline", filter=False, rerank=False),
    Arm("Filter", filter=True, rerank=False),
    Arm("Rerank", filter=False, rerank=True),
    Arm("Filter + Rerank", filter=True, rerank=True),
]


def load_questions(path: Path = QUESTIONS_FILE) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def score(question: dict, contexts: list[str], answer: str, refused: bool) -> dict:
    """One question's metrics. Judge scores are used as returned (no binarising);
    null where a metric doesn't apply, so averages skip it."""
    scores = dict.fromkeys(METRICS)
    scores["refusal_ok"] = refused == question["expect_refusal"]
    if not contexts:
        return scores
    q = question["question"]
    scores["faithfulness"] = judges.faithfulness(q, contexts, answer)[0]
    scores["context_relevance"] = judges.context_relevance(q, contexts)[0]
    if question["key_facts"]:
        scores["completeness"] = judges.completeness(q, question["key_facts"], answer)[
            0
        ]
    return scores


def run_question(arm: Arm, question: dict) -> dict:
    # Every arm asks at the question's own role, so access is never the variable.
    role = question["audience"]
    result = ask(
        question["question"],
        role,
        question.get("updated_after"),
        filter=arm.filter,
        rerank=arm.rerank,
    )
    return {
        "id": question["id"],
        "question": question["question"],
        "role": role,
        "answer": result.answer,
        "contexts": result.contexts,
        "sources": result.sources,
        "subjects": result.subjects,
        "refused": result.refused,
        "rerank_failed": result.rerank_failed,
        "expect_refusal": question["expect_refusal"],
        "scores": score(question, result.contexts, result.answer, result.refused),
    }


def run_arm(arm: Arm, questions: list[dict]) -> tuple[dict, list[dict]]:
    """Returns (metric lists in the PRD shape, per-question details)."""
    # pool.map keeps file order, so index i in every metric list is question i.
    with ThreadPoolExecutor(max_workers=4) as pool:
        details = list(pool.map(lambda q: run_question(arm, q), questions))
    metrics = {m: [d["scores"][m] for d in details] for m in METRICS}
    return metrics, details


def average(values: list) -> float | None:
    present = [float(v) for v in values if v is not None]
    return sum(present) / len(present) if present else None


def format_table(arms: dict[str, dict]) -> str:
    """`arms` maps arm name -> {metric: [one value per question]}."""
    header = f"{'arm':<18}" + "".join(f"{m:>19}" for m in METRICS)
    lines = [header, "-" * len(header)]
    for arm_name, metrics in arms.items():
        cells = []
        for m in METRICS:
            avg = average(metrics[m])
            cells.append(f"{'n/a' if avg is None else f'{avg:.2f}':>19}")
        lines.append(f"{arm_name:<18}" + "".join(cells))
    return "\n".join(lines)


def rerank_failure_report(details: dict[str, list[dict]]) -> list[str]:
    """One warning line per arm where the `rank` call failed: those questions were
    scored as Refusals because of a model/Bedrock problem, not the docs."""
    lines = []
    for arm_name, rows in details.items():
        failed = [d["id"] for d in rows if d.get("rerank_failed")]
        if failed:
            lines.append(
                f"WARNING {arm_name}: rerank failed on {len(failed)} question(s), "
                f"scored as Refusals: {', '.join(failed)}"
            )
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description="Score every Eval arm.")
    parser.add_argument("--questions", type=Path, default=QUESTIONS_FILE)
    parser.add_argument("--out", type=Path, default=RESULTS_FILE)
    args = parser.parse_args()

    questions = load_questions(args.questions)
    # results["arms"][arm] is exactly the PRD shape {metric: [...]}; the per-question
    # answers, contexts, Subjects and refusal flags live beside it under "details".
    results = {"arms": {}, "details": {}}
    for arm in ARMS:
        print(f"Running {arm.name} over {len(questions)} questions...")
        results["arms"][arm.name], results["details"][arm.name] = run_arm(
            arm, questions
        )

    print("\n" + format_table(results["arms"]))
    for line in rerank_failure_report(results["details"]):
        print(line)
    args.out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nFull results written to {args.out}")


if __name__ == "__main__":
    main()
