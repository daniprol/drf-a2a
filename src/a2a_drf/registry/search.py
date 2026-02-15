"""Search and ranking helpers for registry discovery."""

from __future__ import annotations

from typing import Any


def lexical_score(agent: dict[str, Any], query: str) -> float:
    """Compute a lightweight lexical score for one query."""
    if not query:
        return 0.0

    q = query.strip().lower()
    if not q:
        return 0.0

    card = agent.get("agent_card_json") or {}
    skills = card.get("skills") or []

    score = 0.0
    score += _weight_contains(agent.get("name"), q, 3.0)
    score += _weight_contains(agent.get("description"), q, 2.0)

    for tag in agent.get("tags") or []:
        score += _weight_contains(tag, q, 1.5)

    for skill in skills:
        if isinstance(skill, dict):
            score += _weight_contains(skill.get("name"), q, 1.4)
            score += _weight_contains(skill.get("description"), q, 1.1)
            for tag in skill.get("tags") or []:
                score += _weight_contains(tag, q, 1.0)

    return score


def merge_scores(
    lexical: dict[str, float],
    vector: dict[str, float],
    lexical_weight: float,
    vector_weight: float,
) -> dict[str, float]:
    """Merge lexical and vector scores with fixed weights."""
    combined: dict[str, float] = {}
    agent_ids = set(lexical.keys()) | set(vector.keys())
    for agent_id in agent_ids:
        combined[agent_id] = (lexical.get(agent_id, 0.0) * lexical_weight) + (
            vector.get(agent_id, 0.0) * vector_weight
        )
    return combined


def _weight_contains(value: Any, query: str, weight: float) -> float:
    if value is None:
        return 0.0
    text = str(value).strip().lower()
    if not text:
        return 0.0
    if text == query:
        return weight * 2.0
    if query in text:
        return weight
    return 0.0
