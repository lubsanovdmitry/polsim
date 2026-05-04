from __future__ import annotations

import asyncio

import pytest

from polsim.engine.actor_engine import ActorEngine
from polsim.engine.context_assembler import ContextAssembler
from polsim.engine.prompts import build_reasoning_prompt, build_response_prompt
from polsim.models import ActorState, CharacterAnchor, Event, WorldState
from polsim.repos.memory.actor_repo import InMemoryActorRepo
from polsim.repos.memory.world_state_repo import InMemoryWorldStateRepo


def make_actor() -> ActorState:
    return ActorState(
        actor_id="prime_minister",
        detail_level="high",
        stress=40,
        loyalty=65,
        agenda=["stabilize inflation", "protect coalition discipline"],
        character_anchor=CharacterAnchor(
            name="Prime Minister Elena Markov",
            biography="A pragmatic coalition builder.",
            core_trait="ambitious",
            ideological_position="Confidence comes first.",
            defining_ambition="Stay in office.",
            defining_vulnerability="Fears losing control of prices.",
            formative_events=["Saw a business collapse during a currency shock."],
        ),
    )


def make_world_state() -> WorldState:
    return WorldState(
        gdp_growth=-1.0,
        inflation=100.5,
        unemployment=6.2,
        state_budget_balance=-3.5,
        real_wages_growth=-2.5,
        approval_rating=48,
        parliamentary_confidence=51,
        institutional_trust=60,
        emigration_rate=7.0,
        immigration_rate=4.5,
        crime_rate=3.0,
        population_segment_satisfaction={"workers": 40},
    )


def make_event() -> Event:
    return Event(
        id="evt_inflation_spike",
        type="inflation_spike",
        domains=["economic", "fiscal", "monetary"],
        severity=4,
        source_actor_id=None,
        payload={"headline": "Prices continue rising."},
    )


def test_context_assembler_includes_actor_world_and_event() -> None:
    assembler = ContextAssembler()
    context = assembler.assemble(make_actor(), make_event(), make_world_state())

    assert "ACTOR" in context
    assert "WORLD STATE" in context
    assert "CURRENT EVENT" in context
    assert "Prime Minister Elena Markov" in context


def test_low_detail_context_adds_behavioral_rules() -> None:
    actor = make_actor().model_copy(update={"detail_level": "low", "actor_id": "media_outlet"})
    context = ContextAssembler().assemble(actor, make_event(), make_world_state())

    assert "LOW DETAIL BEHAVIORAL RULES" in context


def test_prompts_include_reasoning_and_json_instructions() -> None:
    actor = make_actor()
    event = make_event()
    context = ContextAssembler().assemble(actor, event, make_world_state())

    reasoning_prompt = build_reasoning_prompt(actor, event, context)
    response_prompt = build_response_prompt(actor, event, context, "private reasoning")

    assert "Think through this situation privately" in reasoning_prompt
    assert "Private reasoning:" in response_prompt
    assert '"public_action": string | null' in response_prompt
    assert '"trust_delta": integer' in response_prompt


def test_actor_engine_parses_response_and_applies_state_mutation(monkeypatch: pytest.MonkeyPatch) -> None:
    actor = make_actor()
    event = make_event()
    world_state = make_world_state()
    actor_repo = InMemoryActorRepo()
    asyncio.run(actor_repo.save(actor))
    world_state_repo = InMemoryWorldStateRepo(world_state)
    engine = ActorEngine(actor_repo, world_state_repo)

    calls: list[tuple[str, str, str]] = []

    async def fake_llm_call(model: str, system: str, user: str) -> str:
        calls.append((model, system, user))
        if len(calls) == 1:
            return "Private note: this is serious."
        return (
            '{"public_action":"We will act immediately.",'
            '"stress_delta":8,'
            '"loyalty_delta":-3,'
            '"relationship_updates":{"finance_minister":{"trust_delta":-2,"rivalry_delta":1,"new_reason":"blocked emergency package"}},'
            '"agenda_changes":{"add":["announce stabilization package"],"remove":["protect coalition discipline"],"promote":["stabilize inflation"]},'
            '"emitted_events":[]}'
        )

    monkeypatch.setattr("polsim.engine.actor_engine.llm_call", fake_llm_call)

    result = asyncio.run(engine.call(actor.actor_id, event))

    assert result.actor_id == actor.actor_id
    assert result.event_id == event.id
    assert result.public_action == "We will act immediately."
    assert result.state_mutations.stress_delta == 8
    assert result.state_mutations.loyalty_delta == -3
    assert result.state_mutations.relationship_updates["finance_minister"].trust_delta == -2
    assert result.state_mutations.relationship_updates["finance_minister"].rivalry_delta == 1
    assert len(calls) == 2

    saved_actor = asyncio.run(actor_repo.get(actor.actor_id))
    assert saved_actor.stress == 48
    assert saved_actor.loyalty == 62
    assert saved_actor.agenda[0] == "stabilize inflation"
    assert "announce stabilization package" in saved_actor.agenda
    assert "protect coalition discipline" not in saved_actor.agenda


def test_actor_engine_raises_on_bad_json(monkeypatch: pytest.MonkeyPatch) -> None:
    actor = make_actor()
    event = make_event()
    actor_repo = InMemoryActorRepo()
    asyncio.run(actor_repo.save(actor))
    engine = ActorEngine(actor_repo, InMemoryWorldStateRepo(make_world_state()))

    async def fake_llm_call(model: str, system: str, user: str) -> str:
        return "not json"

    monkeypatch.setattr("polsim.engine.actor_engine.llm_call", fake_llm_call)

    with pytest.raises(ValueError):
        asyncio.run(engine.call(actor.actor_id, event))


def test_actor_engine_normalizes_loose_relationship_updates(monkeypatch: pytest.MonkeyPatch) -> None:
    actor = make_actor()
    event = make_event()
    actor_repo = InMemoryActorRepo()
    asyncio.run(actor_repo.save(actor))
    engine = ActorEngine(actor_repo, InMemoryWorldStateRepo(make_world_state()))

    async def fake_llm_call(model: str, system: str, user: str) -> str:
        if "Return JSON only" in system:
            return (
                '{"public_action":"Statement.",'
                '"stress_delta":1,'
                '"loyalty_delta":0,'
                '"relationship_updates":{"central_bank_governor":"demand_rate_hike","opposition":-3},'
                '"agenda_changes":{"add":[],"remove":[],"promote":[]},'
                '"emitted_events":[]}'
            )
        return "private"

    monkeypatch.setattr("polsim.engine.actor_engine.llm_call", fake_llm_call)

    result = asyncio.run(engine.call(actor.actor_id, event))
    cb_update = result.state_mutations.relationship_updates["central_bank_governor"]
    opposition_update = result.state_mutations.relationship_updates["opposition"]

    assert cb_update.trust_delta == 0
    assert cb_update.rivalry_delta == 0
    assert cb_update.new_reason == "demand_rate_hike"
    assert opposition_update.trust_delta == -3
    assert opposition_update.rivalry_delta == 0


def test_actor_engine_infers_relationship_updates_when_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    actor = make_actor()
    event = make_event()
    actor_repo = InMemoryActorRepo()
    asyncio.run(actor_repo.save(actor))
    engine = ActorEngine(actor_repo, InMemoryWorldStateRepo(make_world_state()))

    async def fake_llm_call(model: str, system: str, user: str) -> str:
        if "Return JSON only" in system:
            return (
                '{"public_action":"I will sack the finance minister and convene a national address.",'
                '"stress_delta":4,'
                '"loyalty_delta":1,'
                '"relationship_updates":{},'
                '"agenda_changes":{"add":[],"remove":[],"promote":[]},'
                '"emitted_events":[]}'
            )
        return "private reasoning mentioning the finance minister"

    monkeypatch.setattr("polsim.engine.actor_engine.llm_call", fake_llm_call)

    result = asyncio.run(engine.call(actor.actor_id, event))
    assert "finance_minister" in result.state_mutations.relationship_updates
    assert result.state_mutations.relationship_updates["finance_minister"].new_reason