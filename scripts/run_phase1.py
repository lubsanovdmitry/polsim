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
        agenda=["stabilize inflation", "protect coalition discipline"],
        character_anchor=CharacterAnchor(
            name="Prime Minister Elena Markov",
            biography="A pragmatic coalition builder who rose through the treasury during a prior crisis.",
            core_trait="ambitious",
            ideological_position="The state must preserve confidence first, even if it means short-term pain.",
            defining_ambition="Remain in office long enough to prove the coalition can govern responsibly.",
            defining_vulnerability="Fear of being remembered as the leader who lost control of prices.",
            formative_events=[
                "Watched a family business collapse during a currency shock.",
                "Learned to treat inflation as a political emergency, not a technical metric.",
            ],
        ),
    )

    world_state = WorldState(
        gdp_growth=0.8,
        inflation=11.4,
        unemployment=6.9,
        state_budget_balance=-4.2,
        real_wages_growth=-3.1,
        approval_rating=46,
        parliamentary_confidence=52,
        institutional_trust=61,
        emigration_rate=7.3,
        immigration_rate=4.8,
        crime_rate=3.2,
        population_segment_satisfaction={
            "workers": 39,
            "business": 44,
            "pensioners": 53,
        },
    )

    event = Event(
        id="evt_inflation_spike",
        type="inflation_spike",
        domains=["economic", "fiscal", "monetary"],
        severity=4,
        source_actor_id=None,
        payload={
            "cpi_change": 3.2,
            "headline": "Consumer prices accelerate for the third month in a row.",
        },
    )

    actor_repo = InMemoryActorRepo()
    await actor_repo.save(actor)
    world_state_repo = InMemoryWorldStateRepo(world_state)
    engine = ActorEngine(actor_repo, world_state_repo)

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