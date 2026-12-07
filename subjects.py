"""The Subject vocabulary — the single enum shared by Document tagging (ingest) and
the Planner (query time) — plus the `tag_subjects` Document tagger."""

import os

from config import require_env

require_env()

from client import bedrock

MODEL_ID = os.environ["BEDROCK_MODEL_ID"]
MAX_TAG_WORDS = 3000  # enough to tell what a Document is about; caps cost on long pages

SUBJECTS: dict[str, str] = {
    "pay_and_benefits": "Salary and pay, bonuses, equity, health insurance, retirement / 401(k) match, perks, allowances and reimbursements.",
    "time_off_and_leave": "Vacation / PTO and rollover, holidays, sick days, parental and family leave, FMLA and state leave, sabbaticals.",
    "severance_and_termination": "Severance pay and eligibility, layoffs and role eliminations, terminations, notice periods, final pay and exits.",
    "hiring_and_onboarding": "Recruiting, interviews and hiring decisions, offers, a new hire's first days and onboarding plans.",
    "careers_titles_and_promotions": "Job titles and levels per discipline, career paths and growth expectations, promotion criteria and process.",
    "performance_and_feedback": "Performance reviews and their cycle, giving and receiving feedback, underperformance and correction plans, recognition.",
    "managing_people": "Guidance for managers: 1:1s, coaching, manager standards and habits, boundaries, difficult conversations, leading a team.",
    "devices_security_and_systems": "Work laptops and devices, security and access rules, accounts, and internal tools and systems (e.g. BambooHR, Jira).",
    "company_culture_and_norms": "How NovaOps works: values, rituals, communication and remote-work norms, conduct — including moonlighting, side jobs, outside work and conflicts of interest.",
}
SUBJECT_NAMES = tuple(SUBJECTS)
# The one enum list both tools embed — the same object, so tagger and Planner can't drift.
SUBJECT_ENUM = list(SUBJECT_NAMES)


def subjects_tool(name: str, description: str, min_items: int) -> dict:
    """Converse tool spec whose only field is a Subject list restricted to the enum.
    Shared by `tag_subjects` (1-3 items) and the Planner's `pick_subjects` (0-3)."""
    return {
        "toolSpec": {
            "name": name,
            "description": description,
            "inputSchema": {
                "json": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["subjects"],
                    "properties": {
                        "subjects": {
                            "type": "array",
                            "items": {"type": "string", "enum": SUBJECT_ENUM},
                            "minItems": min_items,
                            "maxItems": 3,
                            "uniqueItems": True,
                        }
                    },
                }
            },
        }
    }


TAG_TOOL = subjects_tool(
    "tag_subjects", "Record the 1-3 Subjects this Document is mainly about.", 1
)

TAG_SYSTEM_PROMPT = (
    "You tag NovaOps knowledge-base Documents with Subjects from a fixed list.\n"
    "Pick the 1-3 Subjects the Document is mainly about — what someone would be "
    "searching for when this Document is the right answer. Prefer fewer; do not add "
    "a Subject for a passing mention.\n\nSubjects:\n"
    + "\n".join(f"- {name}: {desc}" for name, desc in SUBJECTS.items())
)


def clean_subjects(raw, max_items: int = 3) -> list[str]:
    """Keep only valid, unique Subject names, in order, capped at max_items. The tool
    schema already restricts the enum; this guarantees nothing else reaches the index."""
    if not isinstance(raw, list):
        return []
    out = []
    for s in raw:
        if s in SUBJECTS and s not in out:
            out.append(s)
    return out[:max_items]


def call_subjects_tool(tool: dict, system_prompt: str, user_text: str) -> list[str]:
    """One Converse call forced to answer through `tool` -> cleaned Subject list
    (possibly empty)."""
    name = tool["toolSpec"]["name"]
    resp = bedrock.converse(
        modelId=MODEL_ID,
        system=[{"text": system_prompt}],
        messages=[{"role": "user", "content": [{"text": user_text}]}],
        # Forcing the tool means the reply is always structured {subjects: [...]}.
        toolConfig={"tools": [tool], "toolChoice": {"tool": {"name": name}}},
        inferenceConfig={"temperature": 0.0},
    )
    for block in resp["output"]["message"]["content"]:
        if "toolUse" in block:
            return clean_subjects(block["toolUse"]["input"].get("subjects"))
    return []


def tag_subjects(title: str, text: str) -> list[str]:
    """One forced `tag_subjects` call for a whole Document -> 1-3 Subjects."""
    excerpt = " ".join(text.split()[:MAX_TAG_WORDS])
    subjects = call_subjects_tool(
        TAG_TOOL, TAG_SYSTEM_PROMPT, f"TITLE: {title}\n\nDOCUMENT:\n{excerpt}"
    )
    if not subjects:
        raise RuntimeError(f"tag_subjects returned no valid Subject for '{title}'")
    return subjects
