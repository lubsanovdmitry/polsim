# polsim/models.py
from __future__ import annotations
from typing import Literal
from pydantic import BaseModel


class CharacterAnchor(BaseModel):
    name: str
    biography: str
    core_trait: Literal["ambitious", "paranoid", "principled", "corrupt", "idealistic"]
    ideological_position: str
    defining_ambition: str
    defining_vulnerability: str
    formative_events: list[str]
    evolution_notes: list[str] = []


class ActorState(BaseModel):
    actor_id: str
    detail_level: Literal["high", "medium", "low"]
    stress: int                            # 0-100
    loyalty: int                           # 0-100
    agenda: list[str]
    character_anchor: CharacterAnchor
    is_hijacked: bool = False

    # Phase 3 — not yet:
    # leader_stability: int
    # internal_cohesion: int
    # relationships: dict[str, Relationship]
    # hot_memory: list[MemoryEntry]
    # warm_memory: str


class Event(BaseModel):
    id: str
    type: str
    domains: list[str]
    severity: int                          # 1-5
    source_actor_id: str | None
    payload: dict
    is_public: bool = True

    # Phase 2 — not yet:
    # propagation_chain_id: str
    # wave: int
    # game_timestamp: GameTimestamp


class StateMutation(BaseModel):
    stress_delta: int = 0
    loyalty_delta: int = 0
    relationship_updates: dict[str, "RelationshipUpdate"] = {}
    agenda_changes: dict = {}


class RelationshipUpdate(BaseModel):
    trust_delta: int = 0
    rivalry_delta: int = 0
    new_reason: str = ""


class ActorResponse(BaseModel):
    actor_id: str
    event_id: str
    private_reasoning: str
    public_action: str | None
    state_mutations: StateMutation
    emitted_events: list[dict] = []       # Phase 2 — typed as list[Event] later
    
class WorldState(BaseModel):
    # Economic
    gdp_growth: float
    inflation: float
    unemployment: float
    state_budget_balance: float
    real_wages_growth: float

    # Political
    approval_rating: int
    parliamentary_confidence: int
    institutional_trust: int

    # Social
    emigration_rate: float
    immigration_rate: float = 0.0
    crime_rate: float
    population_segment_satisfaction: dict[str, int]

    # Phase 2 — not yet:
    # game_timestamp: GameTimestamp