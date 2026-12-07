"""The Planner: reads a question and picks the Subjects to search within.

Fails OPEN: an empty pick means "don't narrow by Subject" (the filter builder then
adds no Subject clause), never "match nothing". No fallback if it picks wrong.
"""

from subjects import SUBJECTS, call_subjects_tool, subjects_tool

PLAN_TOOL = subjects_tool(
    "pick_subjects",
    "Record the 0-3 Subjects whose Documents could answer the question.",
    0,
)

# Recall-biased on purpose: a missing Subject hides the answer, an extra one only
# widens the search a little.
PLAN_SYSTEM_PROMPT = (
    "You route NovaOps employee and manager questions to knowledge-base Subjects.\n"
    "Pick every Subject whose Documents could plausibly contain the answer (up to 3), "
    "most likely first. When a question spans topics (e.g. severance owed to a report "
    "being terminated), include each.\n"
    "Return an empty list if no Subject fits (e.g. the question is not about NovaOps "
    "policies, people or ways of working).\n\nSubjects:\n"
    + "\n".join(f"- {name}: {desc}" for name, desc in SUBJECTS.items())
)


def pick_subjects(question: str) -> list[str]:
    """One forced `pick_subjects` call -> 0-3 Subjects."""
    return call_subjects_tool(PLAN_TOOL, PLAN_SYSTEM_PROMPT, f"QUESTION: {question}")
