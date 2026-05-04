# POLSIM — Implementation Specification
## v0.1 — Companion to Design Document v0.2

---

## 0. Document Purpose

This is the technical implementation spec for POLSIM. The design document (GAME_DESIGN.md) is the source of truth for *what* the simulation does. This document specifies *how* to build it — data models, component interfaces, infrastructure, and implementation decisions that don't belong in the design doc.

When these documents conflict, flag it. Don't silently resolve it.

---

## 1. System Architecture Overview

```
┌─────────────────────────────────────────────────────────┐
│                     PLAYER INTERFACE                     │
│          (React frontend — live feed + hijack)           │
└────────────────────────┬────────────────────────────────┘
                         │ HTTP / WebSocket
┌────────────────────────▼────────────────────────────────┐
│                       API SERVER                         │
│              (FastAPI — player-facing routes)             │
└──────┬──────────────────┬───────────────────────────────┘
       │                  │
       │            ┌─────▼──────┐
       │            │   Redis    │  ← event queue, pub/sub,
       │            │            │    hot memory cache
       │            └─────┬──────┘
       │                  │
┌──────▼──────────────────▼───────────────────────────────┐
│                    SIMULATION WORKER                      │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────┐  │
│  │  Sim Clock  │  │ Event Router │  │   GM Engine    │  │
│  └──────┬──────┘  └──────┬───────┘  └────────┬───────┘  │
│         │                │                   │           │
│  ┌──────▼────────────────▼───────────────────▼───────┐  │
│  │               Actor Engine                         │  │
│  │  (Context Assembler → LLM Call → State Mutation)  │  │
│  └───────────────────────────────────────────────────┘  │
└──────────────────────┬──────────────────────────────────┘
                       │
         ┌─────────────┼─────────────┐
    ┌────▼────┐   ┌────▼────┐   ┌────▼────┐
    │Postgres │   │ Qdrant  │   │OpenRouter│
    │ (state) │   │ (cold   │   │ (LLM    │
    │         │   │  mem)   │   │  calls) │
    └─────────┘   └─────────┘   └─────────┘
```

**Two-process architecture**: `api` handles player requests (latency-sensitive). `worker` runs the simulation loop (blocking, CPU/IO intensive). Shared Postgres + Redis.

### 1.5 Project Structure

```
polsim/
├── polsim/
│   ├── __init__.py
│   ├── models.py                  # Pydantic models only. No logic, no imports from this project.
│   ├── config.py                  # Pydantic Settings, reads from .env
│   │
│   ├── engine/                    # Pure simulation logic. Zero infrastructure imports.
│   │   ├── __init__.py
│   │   ├── prompts.py
│   │   ├── actor_engine.py
│   │   ├── context_assembler.py
│   │   ├── event_router.py
│   │   ├── gm_engine.py
│   │   ├── memory_compressor.py
│   │   └── sim_clock.py
│   │
│   ├── repos/
│   │   ├── __init__.py
│   │   ├── base.py                # Abstract interfaces only
│   │   ├── memory/                # Phase 1-2
│   │   │   ├── __init__.py
│   │   │   ├── actor_repo.py
│   │   │   ├── event_queue.py
│   │   │   ├── document_store.py
│   │   │   └── world_state_repo.py
│   │   ├── postgres/              # Phase 3
│   │   │   ├── __init__.py
│   │   │   ├── actor_repo.py
│   │   │   ├── world_state_repo.py
│   │   │   └── migrations/
│   │   ├── redis/                 # Phase 3
│   │   │   ├── __init__.py
│   │   │   └── event_queue.py
│   │   └── qdrant/                # Phase 5
│   │       ├── __init__.py
│   │       └── document_store.py
│   │
│   ├── llm/
│   │   ├── __init__.py
│   │   ├── client.py              # Only file that imports OpenRouter/OpenAI SDK
│   │   └── model_assignments.py
│   │
│   ├── api/                       # Phase 7 — stub until then
│   │   ├── __init__.py
│   │   ├── app.py
│   │   ├── routes.py
│   │   └── websocket.py
│   │
│   └── worker.py                  # Phase 6 entrypoint
│
├── scripts/
│   └── run_phase1.py
│
├── tests/
│   └── engine/
│       └── __init__.py
│
├── docker-compose.yml
├── .env.example
└── requirements.txt
```

**Three rules enforced throughout:**
- `engine/` never imports from `repos/` — repos injected via constructor
- `repos/base.py` is the contract — swapping implementations requires no caller changes
- `llm/client.py` is the only file that knows about OpenRouter

---

## 2. Infrastructure

### 2.1 Docker Services

| Service | Image | Purpose |
|---|---|---|
| `postgres` | postgres:16 | Primary state store — all actor state, indicators, event log, documents |
| `redis` | redis:7-alpine | Event queue, pub/sub live feed, hot memory cache |
| `qdrant` | qdrant/qdrant | Vector store for cold memory and legal document embeddings |
| `api` | ./api | FastAPI server — player API, WebSocket feed, hijack control |
| `worker` | ./api (alt entrypoint) | Simulation loop — clock, routing, actor calls, GM, compression |
| `frontend` | ./frontend | React app — live feed, digest, hijack panel |

### 2.2 docker-compose.yml

```yaml
version: "3.9"
services:
  postgres:
    image: postgres:16
    volumes:
      - pg_data:/var/lib/postgresql/data
    environment:
      POSTGRES_DB: polsim
      POSTGRES_USER: polsim
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U polsim"]
      interval: 5s
      retries: 5

  redis:
    image: redis:7-alpine
    volumes:
      - redis_data:/data

  qdrant:
    image: qdrant/qdrant
    volumes:
      - qdrant_data:/qdrant/storage
    ports:
      - "6333:6333"   # dev only — remove in prod

  api:
    build:
      context: ./api
    command: uvicorn polsim.api:app --host 0.0.0.0 --port 8000 --reload
    ports:
      - "8000:8000"
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_started
    env_file: .env
    volumes:
      - ./api:/app   # dev hot-reload

  worker:
    build:
      context: ./api
    command: python -m polsim.worker
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_started
    env_file: .env

  frontend:
    build:
      context: ./frontend
    ports:
      - "3000:3000"
    depends_on:
      - api

volumes:
  pg_data:
  redis_data:
  qdrant_data:
```

### 2.3 Environment Variables

```env
# Postgres
POSTGRES_PASSWORD=dev_password
DATABASE_URL=postgresql+asyncpg://polsim:dev_password@postgres:5432/polsim

# Redis
REDIS_URL=redis://redis:6379

# Qdrant
QDRANT_URL=http://qdrant:6333

# OpenRouter
OPENROUTER_API_KEY=sk-or-...
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
```

---

## 3. Data Models

All models use Pydantic `BaseModel`, not dataclasses. This gives free validation, `.model_dump()`, and `.model_validate_json()` — needed for Postgres serialization (Phase 3), Redis (Phase 3), and the WebSocket feed (Phase 7). Fields not needed until later phases are commented out with their phase number — add them when that phase starts.

### 3.1 Actor State

```python
class CharacterAnchor(BaseModel):
    name: str
    biography: str                        # 2-3 sentences
    core_trait: Literal["ambitious", "paranoid", "principled", "corrupt", "idealistic"]
    ideological_position: str            # fully-reasoned worldview, not a label
    defining_ambition: str
    defining_vulnerability: str
    formative_events: list[str]          # 1-2 entries, never changes
    evolution_notes: list[str] = []      # appended periodically


class ActorState(BaseModel):
    actor_id: str
    detail_level: Literal["high", "medium", "low"]
    stress: int                          # 0-100
    loyalty: int                         # 0-100
    agenda: list[str]
    character_anchor: CharacterAnchor
    is_hijacked: bool = False

    # Phase 2
    # relationships: dict[str, Relationship]

    # Phase 3
    # leader_stability: int
    # internal_cohesion: int
    # hot_memory: list[MemoryEntry]
    # warm_memory: str
    # last_called_at: GameTimestamp
    # hijack_player_id: str | None


# Phase 2
# class Relationship(BaseModel):
#     target_actor_id: str
#     trust: int
#     rivalry: int
#     reason: str

# Phase 3
# class MemoryEntry(BaseModel):
#     event_id: str
#     game_timestamp: GameTimestamp
#     summary: str
#     significance: Literal["low", "medium", "high"]
```

### 3.2 Event

```python
class Event(BaseModel):
    id: str
    type: str
    domains: list[str]
    severity: int                         # 1-5
    source_actor_id: str | None
    payload: dict
    is_public: bool = True

    # Phase 2
    # propagation_chain_id: str
    # wave: int
    # game_timestamp: GameTimestamp


class StateMutation(BaseModel):
    stress_delta: int = 0
    loyalty_delta: int = 0
    relationship_updates: dict = {}       # typed properly in Phase 2
    agenda_changes: dict = {}


class ActorResponse(BaseModel):
    actor_id: str
    event_id: str
    private_reasoning: str
    public_action: str | None
    state_mutations: StateMutation
    emitted_events: list[dict] = []      # typed as list[Event] in Phase 2
```

### 3.3 Global Indicators

Single row in Postgres (Phase 3). In-memory singleton for Phase 1-2.

```python
class WorldState(BaseModel):
    # Economic
    gdp_growth: float                    # % annual
    inflation: float                     # % annual
    unemployment: float                  # %
    state_budget_balance: float          # % of GDP, negative = deficit
    real_wages_growth: float

    # Political
    approval_rating: int                 # PM, 0-100
    parliamentary_confidence: int        # 0-100
    institutional_trust: int             # 0-100

    # Social
    emigration_rate: float               # per 1000 annually
    crime_rate: float                    # index
    population_segment_satisfaction: dict[str, int]   # segment_id → 0-100

    # Phase 2
    # game_timestamp: GameTimestamp
```

### 3.4 Document Registry

```python
class LegalDocument(BaseModel):
    id: str
    title: str
    doc_type: Literal["constitution", "organic_law", "statute", "executive_order",
                      "treaty", "convention"]
    amendment_difficulty: str
    content: str
    domains: list[str]
    enacted_at: GameTimestamp
    supersedes: list[str] = []
    is_active: bool = True
    chunk_ids: list[str] = []            # Qdrant chunk references — Phase 5
```

### 3.5 Game Timestamp

```python
class GameTimestamp(BaseModel):
    week: int
    day: int                             # 1-7

    def to_str(self) -> str:
        return f"W{self.week}D{self.day}"
```

---

## 4. Component Specifications

### 4.0 Phase 1 Component Interfaces and Data Flow

```
scripts/run_phase1.py
│
│  creates hardcoded ActorState, Event, WorldState
│  wires repos and engine
│
└──► ActorEngine.call(actor_id, event)
          │
          ├──► ActorRepo.get(actor_id) → ActorState
          ├──► WorldStateRepo.get() → WorldState
          │
          ├──► ContextAssembler.assemble(actor, event, world_state) → str
          │
          ├──► llm_call(reasoning_prompt) → str             [Stage 1]
          ├──► llm_call(response_prompt + reasoning) → str  [Stage 2]
          │
          └──► parse JSON → ActorResponse
```

**`llm/client.py`**
```python
async def llm_call(model: str, system: str, user: str) -> str
# Returns raw string. Knows nothing about actors or events.
```

**`engine/prompts.py`**
```python
def build_reasoning_prompt(actor: ActorState, event: Event, context: str) -> str
def build_response_prompt(actor: ActorState, event: Event, context: str, reasoning: str) -> str
# Pure functions. No LLM calls. String in, string out.
```

**`engine/context_assembler.py`**
```python
class ContextAssembler:
    def assemble(self, actor: ActorState, event: Event, world_state: WorldState) -> str
# Formats state into context string. No LLM calls. No repo calls. Pure formatting.
```

**`engine/actor_engine.py`**
```python
class ActorEngine:
    def __init__(self, actor_repo: ActorRepo, world_state_repo: WorldStateRepo)
    async def call(self, actor_id: str, event: Event) -> ActorResponse
# Orchestrates: fetch → assemble → llm x2 → parse.
```

**`repos/base.py`**
```python
class ActorRepo(ABC):
    async def get(self, actor_id: str) -> ActorState: ...
    async def save(self, actor: ActorState) -> None: ...

class WorldStateRepo(ABC):
    async def get(self) -> WorldState: ...
    async def save(self, world_state: WorldState) -> None: ...

# class EventQueue(ABC): ...      Phase 2
# class DocumentStore(ABC): ...   Phase 5
```

`models.py` is the shape of data moving between all of these. No logic beyond Pydantic's built-ins.

---

### 4.1 Context Assembler

**Input**: `actor_id`, `event`, `world_state`
**Output**: Assembled prompt string (≤ token budget for actor's detail level)
**No LLM calls** — pure retrieval and assembly.

```python
class ContextAssembler:
    
    TOKEN_BUDGETS = {
        "high":   4000,
        "medium": 2400,
        "low":    800,
    }
    
    SLOT_ALLOCATIONS = {
        "high": {
            "character_anchor":     200,
            "world_indicators":     150,
            "warm_memory":          1200,
            "relationships":        600,
            "legal_chunks":         400,   # scales to 800 for legal-domain events
            "hot_memory":           800,
            "current_event":        200,
            "reserved_reasoning":   450,   # output space
        },
        "medium": {
            "character_anchor":     200,
            "world_indicators":     100,
            "warm_memory":          600,
            "relationships":        400,
            "legal_chunks":         300,
            "hot_memory":           600,
            "current_event":        200,
        },
        "low": {
            "world_indicators":     100,
            "current_event":        200,
            "behavioral_rules":     500,
        }
    }
    
    async def assemble(
        self,
        actor: ActorState,
        event: Event,
        world_state: WorldState,
    ) -> str:
        budget = self.TOKEN_BUDGETS[actor.detail_level]
        slots = self.SLOT_ALLOCATIONS[actor.detail_level]
        
        blocks = []
        
        if actor.detail_level != "low":
            blocks.append(self._render_character_anchor(actor.character_anchor))
            blocks.append(self._render_indicators(world_state, slots["world_indicators"]))
            blocks.append(self._render_warm_memory(actor.warm_memory))
            blocks.append(self._render_relationships(actor.relationships, slots["relationships"]))
            blocks.append(await self._retrieve_legal_chunks(event, slots["legal_chunks"]))
            blocks.append(self._render_hot_memory(actor.hot_memory))
        else:
            blocks.append(self._render_behavioral_rules(actor))
            blocks.append(self._render_indicators(world_state, slots["world_indicators"]))
        
        blocks.append(self._render_event(event))
        
        return "\n\n---\n\n".join(filter(None, blocks))
    
    def _render_relationships(self, relationships: dict, token_budget: int) -> str:
        # Sort by abs(trust - 50) + rivalry — most dramatic relationships first
        # Truncate to budget. Reason strings are never truncated — scores are.
        ...
    
    async def _retrieve_legal_chunks(self, event: Event, token_budget: int) -> str:
        # If no legal domain tags → return empty
        # Query Qdrant with event payload as query text + domain filter
        # Return top chunks up to budget
        # Scale budget to 800 if event.domains intersects ["constitutional", "legal", "court"]
        ...
```

**Legal chunk budget scaling rule**: Default 300-400 tokens. If event domains include `constitutional`, `legal`, `court`, or actor has trait `principled` or `legalistic`, scale to 800 tokens.

**Relationship rendering priority**: Sort relationships by `abs(trust - 50) + rivalry` descending. The most extreme relationships (deep trust, deep rivalry) inject first. Neutral relationships drop off if budget is tight.

---

### 4.2 Event Router

**Input**: `Event`
**Output**: `WavePlan` — ordered list of waves, each a list of `(actor_id, relevance_reason)`
**No LLM calls.**

```python
ACTOR_SUBSCRIPTIONS: dict[str, list[str]] = {
    "prime_minister":       ["parliamentary", "fiscal", "foreign", "security",
                             "crisis", "scandal", "constitutional"],
    "finance_minister":     ["fiscal", "economic", "budget", "trade", "monetary"],
    "interior_minister":    ["security", "civil_order", "crime", "border", "protest"],
    "foreign_minister":     ["foreign", "treaty", "international"],
    "policy_minister_1":    [],  # domain set at generation time
    "policy_minister_2":    [],
    "opposition_leader":    ["parliamentary", "fiscal", "foreign", "security",
                             "scandal", "constitutional"],
    "kingmaker_leader":     ["parliamentary", "constitutional"],
    "supreme_court":        ["constitutional_challenge"],
    "central_bank":         ["monetary", "inflation", "economic", "fiscal"],
    "electoral_commission": ["election", "campaign_finance", "fraud_allegation",
                             "margin_dispute"],
    "trade_union":          ["labor", "wages", "employment", "fiscal", "strike"],
    "business_lobby":       ["fiscal", "regulatory", "trade", "economic"],
    "media_outlet":         ["scandal", "parliamentary", "crisis", "election",
                             "constitutional"],
    "neighboring_state":    ["foreign", "treaty", "trade"],
    "intl_body":            ["economic", "fiscal", "monetary"],
}

MAX_WAVE_DEPTH = 3
MAX_ACTORS_PER_WAVE = 5

class EventRouter:
    
    def plan_waves(self, event: Event, propagation_chain: PropagationChain) -> WavePlan:
        wave_0_actors = self._subscription_match(event)
        wave_0_actors += self._direct_address_match(event)
        wave_0_actors = self._deduplicate(wave_0_actors)
        wave_0_actors = self._apply_dormancy_rules(wave_0_actors, event)
        wave_0_actors = self._cycle_check(wave_0_actors, propagation_chain)
        
        return WavePlan(waves=[wave_0_actors])
        # Subsequent waves appended as responses arrive
    
    def extend_plan(
        self,
        plan: WavePlan,
        responses: list[ActorResponse],
        propagation_chain: PropagationChain,
    ) -> WavePlan:
        if len(plan.waves) >= MAX_WAVE_DEPTH:
            return plan
        
        next_wave_actors = []
        for response in responses:
            # Named mentions in public_action
            next_wave_actors += self._extract_named_mentions(response)
            # New events emitted by this response get re-routed independently
            for emitted_event in response.emitted_events:
                self._enqueue_new_event(emitted_event)
        
        next_wave_actors = self._cycle_check(next_wave_actors, propagation_chain)
        if next_wave_actors:
            plan.waves.append(next_wave_actors)
        
        return plan
    
    def _apply_dormancy_rules(self, actors: list[str], event: Event) -> list[str]:
        # Supreme Court: only activates on constitutional_challenge domain
        # Central Bank: only activates on monetary/economic/inflation domains
        # Electoral Commission: only activates on specific trigger types
        ...
    
    def _cycle_check(
        self,
        actors: list[str],
        chain: PropagationChain,
    ) -> list[str]:
        # Remove any actor that already appears in this propagation chain
        return [a for a in actors if a not in chain.actor_ids]
```

**Dormancy rules** (from design section 4.3): Institutional actors are inactive unless specifically triggered. Their subscription lists are narrow by design. The Court does not subscribe to "fiscal" even though fiscal law could theoretically be unconstitutional — a challenge filing is required first, which creates a `constitutional_challenge` event.

---

### 4.3 Actor Engine

**Input**: `actor_id`, `event`, `context_string`
**Output**: `ActorResponse`
**Makes LLM calls.** Implements two-stage generation for high-detail actors.

```python
class ActorEngine:
    
    async def call(
        self,
        actor: ActorState,
        event: Event,
        context: str,
    ) -> ActorResponse:
        if actor.is_hijacked:
            return await self._await_player_input(actor, event, context)
        
        if actor.detail_level == "high":
            return await self._two_stage_call(actor, event, context)
        else:
            return await self._single_stage_call(actor, event, context)
    
    async def _two_stage_call(
        self,
        actor: ActorState,
        event: Event,
        context: str,
    ) -> ActorResponse:
        # Stage 1: private reasoning
        reasoning_prompt = self._build_reasoning_prompt(actor, event, context)
        reasoning = await self._llm_call(
            actor_id=actor.actor_id,
            prompt=reasoning_prompt,
            response_format="text",
        )
        
        # Stage 2: structured response given the reasoning
        response_prompt = self._build_response_prompt(actor, event, context, reasoning)
        structured = await self._llm_call(
            actor_id=actor.actor_id,
            prompt=response_prompt,
            response_format="json",
        )
        
        return self._parse_response(actor, event, reasoning, structured)
    
    async def _llm_call(
        self,
        actor_id: str,
        prompt: str,
        response_format: str,
    ) -> str:
        model = MODEL_ASSIGNMENTS[actor_id]
        # OpenRouter-compatible call
        ...
    
    def _build_reasoning_prompt(
        self,
        actor: ActorState,
        event: Event,
        context: str,
    ) -> str:
        return f"""{context}

You are {actor.character_anchor.name}.

Think through this situation privately and honestly. Nobody will read this.
What do you actually think about what just happened?
What does this mean for your position and agenda?
What are you going to do about it, and why?
Be specific. Be honest with yourself even if you would not be honest publicly.
Do not soften your assessment. Do not seek consensus.
"""
    
    def _build_response_prompt(
        self,
        actor: ActorState,
        event: Event,
        context: str,
        reasoning: str,
    ) -> str:
        return f"""{context}

Your private assessment:
{reasoning}

Now respond to this situation as {actor.character_anchor.name}.

Respond in JSON with this structure:
{{
  "public_action": "What you actually say or do publicly. Null if you take no public action.",
  "stress_delta": <integer -20 to +20>,
  "loyalty_delta": <integer -10 to +10>,
  "relationship_updates": {{
    "<actor_id>": {{
      "trust_delta": <integer>,
      "rivalry_delta": <integer>,
      "new_reason": "<updated reason string — what specifically changed and why>"
    }}
  }},
  "agenda_changes": {{
    "add": ["<new agenda item>"],
    "remove": ["<completed or abandoned item>"],
    "promote": ["<item to move up in priority>"]
  }},
  "emitted_events": [
    {{
      "type": "<event_type>",
      "domains": ["<domain>"],
      "severity": <1-5>,
      "payload": {{}}
    }}
  ]
}}

You do not seek consensus. You do not soften your position to avoid conflict.
When you disagree you say so clearly. When you see an opportunity you take it.
"""
```

---

### 4.4 Model Assignment

```python
MODEL_ASSIGNMENTS: dict[str, str] = {
    # High detail — complex reasoning, relationship tracking
    "prime_minister":       "anthropic/claude-sonnet-4-5",
    "finance_minister":     "anthropic/claude-sonnet-4-5",
    "opposition_leader":    "anthropic/claude-sonnet-4-5",
    "gm":                   "google/gemini-pro-1.5",       # different flavor for GM

    # Medium detail
    "interior_minister":    "anthropic/claude-haiku-3-5",
    "foreign_minister":     "anthropic/claude-haiku-3-5",
    "policy_minister_1":    "anthropic/claude-haiku-3-5",
    "policy_minister_2":    "anthropic/claude-haiku-3-5",
    "kingmaker_leader":     "anthropic/claude-haiku-3-5",
    "central_bank":         "anthropic/claude-haiku-3-5",
    "trade_union":          "anthropic/claude-haiku-3-5",

    # Low detail — behavioral rules dominant, model is texture only
    "media_outlet":         "meta-llama/llama-3-8b-instruct",
    "business_lobby":       "meta-llama/llama-3-8b-instruct",
    "neighboring_state":    "meta-llama/llama-3-8b-instruct",
}

# Note: different models have different failure modes on LLM diplomatic-hedging.
# Anti-PC prompt techniques (design doc section 13) must be tuned per model family,
# not just per actor. Gemini needs stricter conflict-permission language than Claude.
# Llama can over-correct toward confrontation. Track drift in simulation logs.
```

---

### 4.5 GM Engine

**Runs once per game week.** Has god's-eye view context. No faction, no agenda.

```python
GM_SYSTEM_PROMPT = """
You are the Game Master of a political simulation. You are a force of nature — not a player.
You have no stake in any outcome. Your only question is: is this simulation generating
interesting, realistic, and coherent political drama?

You control only events with no actor origin — economic shocks, natural events,
geopolitical shifts, information surfacing from the past. You do NOT control actor responses.

You are VERY reluctant to generate high-severity events. The simulation should mostly
run on its own. You intervene only when things have genuinely stalled.

You will NEVER generate events that push toward constitutional referendums unless
the conditions are genuinely extraordinary and have been building for many weeks.

Respond with either:
- null (do nothing — the simulation is generating its own activity)
- A single event object (JSON) — only what the world throws at actors, not what actors do
"""

class GMEngine:
    
    async def evaluate(
        self,
        world_state: WorldState,
        recent_event_log: list[Event],
        actor_stress_summary: dict[str, int],
        weeks_since_last_gm_event: int,
    ) -> Event | None:
        
        # Hard constraints enforced before LLM call
        if weeks_since_last_gm_event < 1:
            return None  # Never two GM events in the same week
        
        context = self._build_gm_context(
            world_state, recent_event_log, actor_stress_summary
        )
        
        result = await llm_call(
            model=MODEL_ASSIGNMENTS["gm"],
            system=GM_SYSTEM_PROMPT,
            user=context,
            response_format="json_or_null",
        )
        
        if result is None:
            return None
        
        # Hard filter: reject constitutional referendum triggers
        if "constitutional_referendum" in result.get("type", ""):
            return None
        
        # Hard filter: severity cap
        if result.get("severity", 0) > 3 and weeks_since_last_gm_event < 3:
            result["severity"] = 3
        
        return Event(**result, source_actor_id=None)
    
    def _build_gm_context(self, ...) -> str:
        # Current indicators
        # Last 2 weeks of events (compressed)
        # Actor stress levels
        # GM personality flavor (randomly assigned at session start)
        # How long since last significant event
        ...
```

**GM personality** (from design doc 6.2): Randomly assigned at session start — economic stress GM, scandal GM, foreign pressure GM. Injected as a single sentence into the GM system prompt: *"Your dramatic instinct leans toward economic pressure — when you do inject events, they tend to have fiscal or monetary roots."*

---

### 4.6 Memory Compressor

**Runs at week boundary.** Compresses hot memory → warm memory summary. Scheduled job in worker.

```python
COMPRESSION_PROMPT = """
You are writing a compressed strategic memory summary for {name}.

This summary will be injected into {name}'s context every time they are called.
It must be dense with what matters strategically, not a log of events.

Compress the following events from {name}'s perspective into a summary of
approximately {target_tokens} tokens. Write in past tense, first person implied.

Focus on:
- What {name}'s current strategic position is
- What changed and why it matters
- What commitments, deals, or obligations now exist
- What unresolved dangers or opportunities are live
- How key relationships have shifted and why
- What {name} has learned that they didn't know before

Do NOT:
- List events chronologically
- Summarize things that had no lasting consequence
- Write neutrally — this is {name}'s perspective, colored by their personality

Events to compress:
{hot_memory_entries}

Existing warm summary to merge with (if present):
{existing_warm_summary}
"""

TARGET_TOKENS = {
    "high": 1200,
    "medium": 600,
    "low": 0,   # low-detail actors don't get warm memory
}

class MemoryCompressor:
    
    async def compress_actor(self, actor: ActorState) -> str:
        if actor.detail_level == "low":
            return ""
        
        target = TARGET_TOKENS[actor.detail_level]
        
        new_entries = [
            e for e in actor.hot_memory
            if e.game_timestamp.week == current_week - 1
        ]
        
        if not new_entries:
            return actor.warm_memory  # nothing to compress
        
        result = await llm_call(
            model="anthropic/claude-haiku-3-5",  # Compression doesn't need a powerful model
            prompt=COMPRESSION_PROMPT.format(
                name=actor.character_anchor.name,
                target_tokens=target,
                hot_memory_entries=self._format_entries(new_entries),
                existing_warm_summary=actor.warm_memory,
            )
        )
        
        return result
    
    async def push_cold(self, actor: ActorState):
        # When warm memory exceeds 2x target, embed oldest entries into Qdrant
        # and truncate warm memory
        ...
```

**Critical**: Compression is from the actor's perspective, not neutral. The compression model should know the actor's personality and produce a biased summary. An ambitious Finance Minister's compression emphasizes power dynamics. A principled one emphasizes commitments and obligations.

---

### 4.7 Simulation Clock

**The outer loop.** Runs in the worker process. Manages game time and all scheduled events.

```python
class SimulationClock:
    
    REAL_SECONDS_PER_GAME_DAY = 10  # configurable — player speed slider
    
    async def run(self):
        while True:
            await self._advance_day()
            await asyncio.sleep(self.REAL_SECONDS_PER_GAME_DAY)
    
    async def _advance_day(self):
        self.timestamp.day += 1
        if self.timestamp.day > 7:
            self.timestamp.day = 1
            self.timestamp.week += 1
            await self._week_boundary()
        
        # Procedural event roll (Layer 1)
        procedural_event = self._roll_procedural_event()
        if procedural_event:
            await event_queue.enqueue(procedural_event)
        
        # Threshold watcher check (civil society activation)
        await self._check_thresholds()
        
        # Scheduled event check (elections, budget season, etc.)
        await self._check_calendar()
    
    async def _week_boundary(self):
        # GM evaluation
        gm_event = await gm_engine.evaluate(...)
        if gm_event:
            await event_queue.enqueue(gm_event)
        
        # Memory compression for all actors
        await memory_compressor.compress_all_actors()
        
        # Weekly digest generation
        digest = await self._generate_digest()
        await redis.publish("player:digest", digest)
        
        # Publish week boundary to player feed
        await redis.publish("player:feed", {"type": "week_boundary", "week": self.timestamp.week})
    
    async def _check_thresholds(self):
        world = await world_state_repo.get()
        for actor_id, condition_fn in THRESHOLD_WATCHERS.items():
            if condition_fn(world):
                await self._maybe_activate_civil_society(actor_id, world)
    
    def _roll_procedural_event(self) -> Event | None:
        # Weighted probability table
        # Weights update based on current indicators
        # e.g., high unemployment → higher weight for labor unrest events
        ...


THRESHOLD_WATCHERS = {
    "trade_union": lambda w: w.unemployment > 12 or w.real_wages_growth < -2.0,
    "business_lobby": lambda w: w.gdp_growth < -1.0 or w.inflation > 8.0,
}
```

---

### 4.8 Event Queue (Redis)

Simple FIFO queue. Events processed sequentially to avoid state consistency issues across simultaneous waves.

```python
EVENT_QUEUE_KEY = "polsim:event_queue"
PLAYER_FEED_CHANNEL = "polsim:player_feed"

class EventQueue:
    async def enqueue(self, event: Event):
        await redis.rpush(EVENT_QUEUE_KEY, event.model_dump_json())
    
    async def dequeue(self) -> Event | None:
        raw = await redis.lpop(EVENT_QUEUE_KEY)
        return Event.model_validate_json(raw) if raw else None
    
    async def publish_to_player(self, entry: FeedEntry):
        await redis.publish(PLAYER_FEED_CHANNEL, entry.model_dump_json())
```

**State consistency policy**: Actor responses within a wave run in parallel (asyncio.gather). State mutations are applied after all responses in a wave resolve, not during. Last-write-wins for conflicting relationship updates within the same wave — acceptable given the low probability of genuine conflicts at POLSIM's scale.

---

## 5. Hijack Mechanic

```python
class HijackController:
    
    async def hijack(self, actor_id: str, player_id: str):
        actor = await actor_repo.get(actor_id)
        actor.is_hijacked = True
        actor.hijack_player_id = player_id
        await actor_repo.save(actor)
        
        # Send player the actor's current full context (information asymmetry payoff)
        context = await context_assembler.assemble_hijack_view(actor)
        await websocket_manager.send(player_id, {"type": "hijack_granted", "context": context})
    
    async def release(self, actor_id: str):
        actor = await actor_repo.get(actor_id)
        actor.is_hijacked = False
        actor.hijack_player_id = None
        
        # Write residue into actor's hot memory
        residue = MemoryEntry(
            event_id="hijack_residue",
            game_timestamp=current_timestamp(),
            summary="An external force spoke through you. The words felt like yours but weren't entirely. Others may have noticed something different in your manner.",
            significance="medium",
        )
        actor.hot_memory.append(residue)
        await actor_repo.save(actor)
    
    async def submit_player_action(
        self,
        actor_id: str,
        player_id: str,
        action: str,
    ) -> ActorResponse:
        # Treat player input as the actor's public_action
        # No LLM call — player IS the actor
        # Still emit through normal response pipeline (state mutations, routing, etc.)
        return ActorResponse(
            actor_id=actor_id,
            public_action=action,
            private_reasoning="[player controlled]",
            emitted_events=[],
            state_mutations=StateMutation(),  # player doesn't get auto state mutations
        )
```

**Constraint**: Only one active hijack at a time (design doc 14.3). Enforced at API layer.

---

## 6. Player API

### 6.1 REST Endpoints

```
GET  /simulation/state          → current indicators + game timestamp
GET  /actors                    → list of all actors with public state
GET  /actors/{actor_id}         → full actor state (public fields only unless hijacked)
GET  /events?limit=50&from=W3D1 → event log (public events only)
GET  /documents                 → legal document registry
GET  /documents/{doc_id}        → full document text
GET  /digest/latest             → most recent weekly digest

POST /hijack/{actor_id}         → request hijack
POST /hijack/{actor_id}/action  → submit action while hijacked
POST /hijack/{actor_id}/release → release actor
POST /simulation/pause          → freeze sim clock
POST /simulation/resume         → resume sim clock
POST /simulation/speed          → body: {days_per_second: float}

POST /gm/inject                 → player injects event via GM panel
                                   body: {type, domains, severity, payload}
```

### 6.2 WebSocket Feed

```
WS /feed

Messages pushed from server:
{type: "event", event: Event, public_action: string}
{type: "week_boundary", week: int}
{type: "digest", content: string}
{type: "hijack_context", actor_id: string, context: string}
{type: "actor_state_update", actor_id: string, diff: dict}
```

---

## 7. Event Type Registry

Partial list — extended as simulation develops.

| Type | Domains | Typical Severity | Source |
|---|---|---|---|
| `bill_introduced` | parliamentary + bill domain | 2 | actor |
| `bill_passed` | parliamentary + bill domain | 3 | system |
| `bill_failed` | parliamentary | 2 | system |
| `cabinet_meeting` | parliamentary | 1 | scheduled |
| `constitutional_challenge_filed` | constitutional | 3 | actor |
| `scandal_surfaced` | scandal | 3-4 | GM / actor |
| `economic_shock` | economic, fiscal | 3-4 | GM |
| `leadership_challenge` | parliamentary | 4 | system trigger |
| `election_called` | election, parliamentary | 4 | scheduled / trigger |
| `protest_emerged` | civil_order, security | 3 | threshold |
| `strike_called` | labor, economic | 3 | threshold / actor |
| `mp_defection` | parliamentary | 2-3 | system trigger |
| `minister_leak` | scandal, parliamentary | 3 | actor |
| `diplomatic_incident` | foreign | 2-3 | neighboring_state |
| `court_ruling` | constitutional | 4 | supreme_court |
| `rate_decision` | monetary, economic | 3 | central_bank |
| `weekly_digest` | — | — | system |

---

## 8. Propagation Chain

Tracks actor history within a single event cascade. Used for cycle detection.

```python
@dataclass
class PropagationChain:
    id: str                              # uuid, set at event origin
    origin_event_id: str
    actor_ids: list[str]                 # ordered, appended as each actor responds
    wave_count: int
    
    def add_actor(self, actor_id: str) -> "PropagationChain":
        return PropagationChain(
            id=self.id,
            origin_event_id=self.origin_event_id,
            actor_ids=self.actor_ids + [actor_id],
            wave_count=self.wave_count,
        )
    
    def has_actor(self, actor_id: str) -> bool:
        return actor_id in self.actor_ids
```

---

## 9. Open Implementation Questions

These are unresolved from a technical perspective. Design questions are tracked in the design doc.

| Question | Impact | Notes |
|---|---|---|
| How are population segment satisfactions updated? | Society pressure system | Needs a policy effect table — which policies move which segments by how much |
| How does the procedural event probability table work in detail? | Background noise quality | Weights, categories, interaction with indicators |
| What is the minimum initial document set (constitution + statutes)? | Legal layer | Design doc open question — needs authoring |
| Private transcript visibility rules | Player information | Design doc: "should players read all private transcripts?" — unresolved |
| Actor death / forced resignation flow | Sim continuity | Design doc open question |
| How does neighboring state internal politics affect its behavior? | External pressure | Design doc open question |

---

## 10. Implementation Phases

| Phase | Scope | Done When |
|---|---|---|
| **1 — Core call** | Single actor responds to a hardcoded event. Two-stage generation. State mutation parsed. | A PM can respond coherently to "inflation spike" with a private reasoning + structured output |
| **2 — Wave routing** | Event router + 4 actors (PM, Finance, Opposition, Kingmaker). No memory yet. | A budget bill introduction cascades through wave 1 and wave 2 with visible actor responses |
| **3 — State + hot memory** | Postgres state store. Event log. Hot memory injected into calls. Actors remember last 2-3 weeks. | Actor responses reference prior events correctly |
| **4 — Warm memory + compression** | Weekly compression job. Warm memory injected. Cold memory / Qdrant can wait. | Actors remain coherent across 10+ game weeks |
| **5 — Legal layer** | Document registry. Retrieval by domain. Court can be triggered and reason from statute. | A constitutional challenge can be filed, routed, and ruled on |
| **6 — GM + full event system** | GM engine. Procedural event table. Threshold watchers. Full indicator tracking. | Simulation runs unattended for a game month with coherent drama |
| **7 — Player interface** | Frontend. WebSocket feed. Hijack mechanic. Weekly digest. | Player can watch, pause, hijack, and release |

---

*Spec status: Active. Companion to GAME_DESIGN.md v0.2.*
*Last updated: session 3 of ongoing design conversations.*