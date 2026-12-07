"""Listwise Rerank: score every candidate in ONE forced `rank` tool call."""

import os

from config import require_env

require_env()

from client import bedrock

MODEL_ID = os.environ["BEDROCK_MODEL_ID"]

RANK_TOOL = {
    "toolSpec": {
        "name": "rank",
        "description": "Record a relevance score for every candidate chunk.",
        "inputSchema": {
            "json": {
                "type": "object",
                "additionalProperties": False,
                "required": ["scores"],
                "properties": {
                    "scores": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["index", "score"],
                            "properties": {
                                "index": {
                                    "type": "integer",
                                    "description": "0-based candidate number.",
                                },
                                "score": {
                                    "type": "number",
                                    "minimum": 0.0,
                                    "maximum": 1.0,
                                },
                            },
                        },
                    }
                },
            }
        },
    }
}

RANK_SYSTEM_PROMPT = (
    "You rerank retrieved NovaOps knowledge-base chunks for a QUESTION.\n"
    "Score EVERY candidate from 0.0 to 1.0 by how much it helps answer the question:\n"
    "  1.0 = states facts the answer needs\n"
    "  0.5 = partly useful: related details, or one part of a multi-part question\n"
    "  0.0 = off-topic, or only shares words with the question\n"
    "Judge each chunk on its content, not on how similar its wording is. If the "
    "question has several parts, a chunk that fully answers just one part still "
    "scores high. Return one {index, score} per candidate, using the [n] numbers."
)


class RankError(RuntimeError):
    """The `rank` reply had no usable tool call — a model/Bedrock problem, not a
    judgement that the candidates are irrelevant."""


def rank(question: str, candidates: list[str]) -> list[dict]:
    """One forced `rank` call over all candidates -> [{index, score}, ...].
    Raises RankError if the reply carries no tool call or no score list."""
    numbered = "\n\n".join(f"[{i}] {text}" for i, text in enumerate(candidates))
    resp = bedrock.converse(
        modelId=MODEL_ID,
        system=[{"text": RANK_SYSTEM_PROMPT}],
        messages=[
            {
                "role": "user",
                "content": [
                    {"text": f"QUESTION: {question}\n\nCANDIDATES:\n{numbered}"}
                ],
            }
        ],
        # Forcing the tool gives a parseable score list instead of prose.
        toolConfig={"tools": [RANK_TOOL], "toolChoice": {"tool": {"name": "rank"}}},
        inferenceConfig={"temperature": 0.0},
    )
    for block in resp["output"]["message"]["content"]:
        if "toolUse" in block:
            scores = block["toolUse"]["input"].get("scores")
            if not isinstance(scores, list):
                raise RankError(f"rank tool input has no score list: {scores!r:.200}")
            return scores
    raise RankError(
        f"rank reply had no tool call (stopReason={resp.get('stopReason')})"
    )
