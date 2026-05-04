from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import polsim.engine.actor_engine as actor_engine_module
from polsim.config import load_settings
from polsim.models import ActorState, CharacterAnchor, Event, WorldState
from polsim.repos.memory.actor_repo import InMemoryActorRepo
from polsim.repos.memory.world_state_repo import InMemoryWorldStateRepo


ActorEngine = actor_engine_module.ActorEngine


async def main() -> None:
    settings = load_settings()

    actor = ActorState(
        actor_id="prime_minister",
        detail_level="high",
        stress=42,
        loyalty=71,
        agenda=["stabilize the country", "protect order", "rebirth of the power"],
        character_anchor=CharacterAnchor(
            name="Prime Minister Gazon Mistralski",
            biography="Born into poverty and rising throiugh the ranks, Mistralski swore to make the country great again.",
            core_trait="ambitious",
            ideological_position="The state must preserve confidence and power first, even if it means short-term pain.",
            defining_ambition="Remain in office long enough, any means necessary.",
            defining_vulnerability="Fear of losing control.",
            formative_events=[
                "Watched country basically collapse, with \"trators\" coming to power.",
            ],
        ),
    )

    world_state = WorldState(
        gdp_growth=3.8,
        inflation=54.4,
        unemployment=7.9,
        state_budget_balance=-20.2,
        real_wages_growth=-3.1,
        approval_rating=40,
        parliamentary_confidence=30,
        institutional_trust=10,
        emigration_rate=10.3,
        immigration_rate=4.8,
        crime_rate=7.2,
        population_segment_satisfaction={
            "workers": 39,
            "business": 10,
            "pensioners": 80,
        },
    )

    event = Event(
        id="evt_inflation_spike",
        type="inflation_spike",
        domains=["economic", "fiscal", "monetary"],
        severity=4,
        source_actor_id=None,
        payload={
            "cpi_change": 10.2,
            "headline": "Collapse of value of currency. Current PM policy is inadequate.",
            "content":"Experts are voicing their concerns over unbalanced policy of the new PM. Opposition already demands resignation. Population in largely is in panic.",
        },
    )

    actor_repo = InMemoryActorRepo()
    await actor_repo.save(actor)
    world_state_repo = InMemoryWorldStateRepo(world_state)
    engine = ActorEngine(actor_repo, world_state_repo)

    print(
        "INPUT "
        f"actor={actor.character_anchor.name}; "
        f"inflation={world_state.inflation}; "
        f"approval={world_state.approval_rating}; "
        f"parliamentary_confidence={world_state.parliamentary_confidence}; "
        f"cpi_change={event.payload.get('cpi_change')}"
    )

    if not settings.openrouter_api_key:
        async def fake_llm_call(model: str, system: str, user: str) -> str:
            if "Return JSON only" in system:
                return (
                    '{"public_action":"We will cap prices and tighten spending immediately.",'
                    '"stress_delta":6,'
                    '"loyalty_delta":-2,'
                    '"relationship_updates":{},'
                    '"agenda_changes":{"add":["announce emergency inflation package"],"remove":[],"promote":["stabilize inflation"]},'
                    '"emitted_events":[]}'
                )
            return "Private reasoning: the inflation spike threatens both credibility and coalition unity."

        actor_engine_module.llm_call = fake_llm_call

    result = await engine.call(actor.actor_id, event)
    print(json.dumps(result.model_dump(), indent=2))


if __name__ == "__main__":
    asyncio.run(main())