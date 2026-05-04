from __future__ import annotations

import re

from polsim.models import ActorState, Event


REASONING_SYSTEM_PROMPT = (
    "You are writing private reasoning for a political simulation actor. "
    "Be direct, specific, and honest. Nobody will read this reasoning except the simulation. "
    "This call is stateless: ignore any prior conversations, prior runs, and prior scenarios. "
    "Use only facts and numbers present in the provided context. "
    "Use the actor name exactly as provided in context. "
    "Do not invent institutions, legal powers, or statistics not explicitly provided."
)

RESPONSE_SYSTEM_PROMPT = (
    "You are responding as the actor inside a political simulation. "
    "Return JSON only. Do not add markdown, code fences, or commentary. "
    "This call is stateless: ignore any prior conversations, prior runs, and prior scenarios. "
    "Use the actor name and facts exactly as provided in context. "
    "Do not introduce numeric values that are absent from context unless you explicitly mark them as estimates."
)


def build_reasoning_prompt(actor: ActorState, event: Event, context: str) -> str:
    allowed_numbers = _extract_allowed_numbers(context)
    return (
        f"{context}\n\n"
        f"Actor: {actor.character_anchor.name}\n"
        f"Situation: {event.type}\n\n"
        "Authoritative constraints:\n"
        f"- You are exactly: {actor.character_anchor.name}\n"
        "- Treat WORLD STATE and CURRENT EVENT as the only factual sources\n"
        "- If a number is not present there, do not assert it as fact\n\n"
        f"Allowed numeric literals from context:\n{allowed_numbers}\n\n"
        "Think through this situation privately and honestly.\n"
        "What do you actually believe is happening?\n"
        "What does it mean for your position, your agenda, and your relationships?\n"
        "What will you do next, and why?\n"
        "Do not soften your assessment.\n"
        "Ground every factual claim in the provided WORLD STATE and CURRENT EVENT blocks."
    )


def build_response_prompt(actor: ActorState, event: Event, context: str, reasoning: str) -> str:
    allowed_numbers = _extract_allowed_numbers(context)
    return (
        f"{context}\n\n"
        f"Private reasoning:\n{reasoning}\n\n"
        f"Now respond as {actor.character_anchor.name} to the event {event.type}.\n"
        "Authoritative constraints:\n"
        f"- You are exactly: {actor.character_anchor.name}\n"
        "- WORLD STATE and CURRENT EVENT are the only factual sources\n"
        "- If you use an out-of-context number, mark it as an estimate\n\n"
        "- relationship_updates must always be present; use {} only if there is truly no relationship change\n"
        "- if your public_action or reasoning mentions a named person or institution, include a relationship update when that action changes trust, rivalry, or rationale\n\n"
        f"Allowed numeric literals from context:\n{allowed_numbers}\n\n"
        "Return a single JSON object with these keys only:\n"
        "{\n"
        '  "public_action": string | null,\n'
        '  "stress_delta": integer,\n'
        '  "loyalty_delta": integer,\n'
        '  "relationship_updates": {"<actor_id>": {"trust_delta": integer, "rivalry_delta": integer, "new_reason": string}},\n'
        '  "agenda_changes": {"add": [], "remove": [], "promote": []},\n'
        '  "emitted_events": []\n'
        "}\n\n"
        "Use plain JSON only. No prose. No fences.\n"
        "If you include any number in public_action, use values already present in context or clearly state it is an estimate."
    )


def _extract_allowed_numbers(context: str) -> str:
    numbers = re.findall(r"-?\d+(?:\.\d+)?", context)
    unique_numbers: list[str] = []
    for num in numbers:
        if num not in unique_numbers:
            unique_numbers.append(num)
    return ", ".join(unique_numbers[:80]) if unique_numbers else "none"