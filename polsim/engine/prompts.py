from __future__ import annotations

from polsim.models import ActorState, Event


REASONING_SYSTEM_PROMPT = (
    "You are writing private reasoning for a political simulation actor. "
    "Be direct, specific, and honest. Nobody will read this reasoning except the simulation."
)

RESPONSE_SYSTEM_PROMPT = (
    "You are responding as the actor inside a political simulation. "
    "Return JSON only. Do not add markdown, code fences, or commentary."
)


def build_reasoning_prompt(actor: ActorState, event: Event, context: str) -> str:
    return (
        f"{context}\n\n"
        f"Actor: {actor.character_anchor.name}\n"
        f"Situation: {event.type}\n\n"
        "Think through this situation privately and honestly.\n"
        "What do you actually believe is happening?\n"
        "What does it mean for your position, your agenda, and your relationships?\n"
        "What will you do next, and why?\n"
        "Do not soften your assessment."
    )


def build_response_prompt(actor: ActorState, event: Event, context: str, reasoning: str) -> str:
    return (
        f"{context}\n\n"
        f"Private reasoning:\n{reasoning}\n\n"
        f"Now respond as {actor.character_anchor.name} to the event {event.type}.\n"
        "Return a single JSON object with these keys only:\n"
        "{\n"
        '  "public_action": string | null,\n'
        '  "stress_delta": integer,\n'
        '  "loyalty_delta": integer,\n'
        '  "relationship_updates": object,\n'
        '  "agenda_changes": {"add": [], "remove": [], "promote": []},\n'
        '  "emitted_events": []\n'
        "}\n\n"
        "Use plain JSON only. No prose. No fences."
    )