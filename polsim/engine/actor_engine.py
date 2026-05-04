from __future__ import annotations

import json
from typing import Any

from polsim.engine.context_assembler import ContextAssembler
from polsim.engine.prompts import (
    RESPONSE_SYSTEM_PROMPT,
    REASONING_SYSTEM_PROMPT,
    build_reasoning_prompt,
    build_response_prompt,
)
from polsim.llm.client import llm_call
from polsim.llm.model_assignments import DEFAULT_MODEL, select_model
from polsim.models import ActorResponse, ActorState, Event, RelationshipUpdate, StateMutation
from polsim.repos.base import ActorRepo, WorldStateRepo


class ActorEngine:
    def __init__(self, actor_repo: ActorRepo, world_state_repo: WorldStateRepo):
        self.actor_repo = actor_repo
        self.world_state_repo = world_state_repo
        self.context_assembler = ContextAssembler()

    async def call(
        self,
        actor_id: str,
        event: Event,
    ) -> ActorResponse:
        actor = await self.actor_repo.get(actor_id)
        world_state = await self.world_state_repo.get()
        context = self.context_assembler.assemble(actor, event, world_state)
        model = select_model(actor) or DEFAULT_MODEL

        reasoning_prompt = build_reasoning_prompt(actor, event, context)
        reasoning = await llm_call(model=model, system=REASONING_SYSTEM_PROMPT, user=reasoning_prompt)

        response_prompt = build_response_prompt(actor, event, context, reasoning)
        structured_response = await llm_call(model=model, system=RESPONSE_SYSTEM_PROMPT, user=response_prompt)

        response = self._parse_response(actor, event, reasoning, structured_response)
        self._apply_state_mutation(actor, response.state_mutations)
        await self.actor_repo.save(actor)
        return response

    def _parse_response(
        self,
        actor: ActorState,
        event: Event,
        reasoning: str,
        raw_response: str,
    ) -> ActorResponse:
        response_text = f"{reasoning}\n{raw_response}"
        payload = self._extract_json_object(raw_response)
        state_mutations = StateMutation.model_validate(
            {
                "stress_delta": payload.get("stress_delta", 0),
                "loyalty_delta": payload.get("loyalty_delta", 0),
                "relationship_updates": self._normalize_relationship_updates(
                    payload.get("relationship_updates", {}),
                    response_text,
                ),
                "agenda_changes": payload.get("agenda_changes", {}),
            }
        )

        return ActorResponse(
            actor_id=actor.actor_id,
            event_id=event.id,
            private_reasoning=reasoning,
            public_action=payload.get("public_action"),
            state_mutations=state_mutations,
            emitted_events=payload.get("emitted_events", []),
        )

    def _extract_json_object(self, raw_response: str) -> dict[str, Any]:
        candidate = raw_response.strip()
        if candidate.startswith("```"):
            candidate = candidate.strip("`")
            candidate = candidate.removeprefix("json").strip()

        start_index = candidate.find("{")
        end_index = candidate.rfind("}")
        if start_index == -1 or end_index == -1 or end_index <= start_index:
            raise ValueError(f"LLM response did not contain a JSON object: {raw_response!r}")

        try:
            return json.loads(candidate[start_index : end_index + 1])
        except json.JSONDecodeError as exc:
            raise ValueError(f"Failed to parse JSON response: {raw_response!r}") from exc

    def _apply_state_mutation(self, actor: ActorState, mutation: StateMutation) -> None:
        actor.stress = self._clamp(actor.stress + mutation.stress_delta, 0, 100)
        actor.loyalty = self._clamp(actor.loyalty + mutation.loyalty_delta, 0, 100)
        self._apply_agenda_changes(actor, mutation.agenda_changes)

    def _normalize_relationship_updates(self, raw_updates: Any, response_text: str = "") -> dict[str, RelationshipUpdate]:
        if not isinstance(raw_updates, dict):
            raw_updates = {}

        normalized: dict[str, RelationshipUpdate] = {}
        for actor_id, raw_value in raw_updates.items():
            if not isinstance(actor_id, str):
                continue

            if isinstance(raw_value, dict):
                trust_delta = self._to_int(raw_value.get("trust_delta", 0))
                rivalry_delta = self._to_int(raw_value.get("rivalry_delta", 0))
                new_reason = str(raw_value.get("new_reason", "")).strip()
                normalized[actor_id] = RelationshipUpdate(
                    trust_delta=trust_delta,
                    rivalry_delta=rivalry_delta,
                    new_reason=new_reason,
                )
                continue

            if isinstance(raw_value, (int, float)):
                normalized[actor_id] = RelationshipUpdate(
                    trust_delta=int(raw_value),
                    rivalry_delta=0,
                    new_reason="normalized from scalar relationship update",
                )
                continue

            if isinstance(raw_value, str):
                normalized[actor_id] = RelationshipUpdate(
                    trust_delta=0,
                    rivalry_delta=0,
                    new_reason=raw_value.strip(),
                )

        if not normalized and response_text:
            normalized.update(self._infer_relationship_updates_from_text(response_text))

        return normalized

    def _infer_relationship_updates_from_text(self, text: str) -> dict[str, RelationshipUpdate]:
        lowered = text.lower()
        inferred: dict[str, RelationshipUpdate] = {}

        mention_map: list[tuple[str, str, str]] = [
            ("finance minister", "finance_minister", "mentioned in response as a direct decision target"),
            ("central bank governor", "central_bank_governor", "mentioned in response as a policy target"),
            ("central bank", "central_bank_governor", "mentioned in response as a policy target"),
            ("opposition", "opposition_leaders", "mentioned in response as a political target"),
            ("coalition", "coalition_partners", "mentioned in response as part of coalition management"),
            ("workers", "workers", "mentioned in response as an affected constituency"),
            ("pensioners", "pensioners", "mentioned in response as an affected constituency"),
            ("business", "business", "mentioned in response as an affected constituency"),
        ]

        for needle, actor_id, reason in mention_map:
            if needle in lowered and actor_id not in inferred:
                inferred[actor_id] = RelationshipUpdate(
                    trust_delta=0,
                    rivalry_delta=0,
                    new_reason=reason,
                )

        return inferred

    def _apply_agenda_changes(self, actor: ActorState, agenda_changes: dict[str, Any]) -> None:
        for item in agenda_changes.get("remove", []):
            if item in actor.agenda:
                actor.agenda.remove(item)

        for item in reversed(agenda_changes.get("promote", [])):
            if item in actor.agenda:
                actor.agenda.remove(item)
            actor.agenda.insert(0, item)

        for item in agenda_changes.get("add", []):
            if item not in actor.agenda:
                actor.agenda.append(item)

    def _clamp(self, value: int, lower: int, upper: int) -> int:
        return max(lower, min(upper, value))

    def _to_int(self, value: Any) -> int:
        if isinstance(value, bool):
            return int(value)
        if isinstance(value, (int, float)):
            return int(value)
        if isinstance(value, str):
            try:
                return int(float(value))
            except ValueError:
                return 0
        return 0