# AGENTS.md — POLSIM

## Source of Truth
- `docs/GAME_DESIGN.md` — what the simulation does. Settled unless explicitly revisited.
- `docs/POLSIM_IMPL_SPEC.md` — how to build it. Data models, interfaces, infrastructure.
- When these conflict, flag it. Do not silently resolve.

## Stack
FastAPI + React, Postgres + Redis + Qdrant, LLM calls via OpenRouter. Two-process: `api` (player-facing) and `worker` (simulation loop). See `POLSIM_IMPL_SPEC.md §1` for the architecture diagram.

## Implementation Phases
Work is sequenced. Do not build ahead of the current phase without flagging it.

1. Single actor call — two-stage generation, state mutation parsing
2. Wave routing — EventRouter + 4 actors, no memory
3. State + hot memory — Postgres, actors remember last 2-3 weeks
4. Warm memory + weekly compression
5. Legal layer — document registry, Qdrant retrieval, Court rulings
6. GM + full event system — procedural table, threshold watchers
7. Player interface — React, WebSocket feed, hijack mechanic

## Hard Rules
- Two-stage generation (private reasoning → structured JSON) is mandatory for high-detail actors. Do not collapse into one call.
- State mutations apply after an entire wave resolves, not during.
- Character anchor is never compressed. Trim other slots first.
- Only one hijack active at a time. Enforced at API layer.
- GM never generates actor responses — only events with no actor origin.
- Court, Central Bank, Electoral Commission are dormant until their specific trigger types fire. Do not widen their subscriptions.

## Out of Scope (flag if requested)
Military, regional/federal structure, tech trees, victory condition, common law precedent, party splits.

## Open Questions (raise, don't resolve)
Actor death/resignation flow · minimum viable constitution · private transcript visibility · neighboring state internal politics · population segment satisfaction update mechanism.