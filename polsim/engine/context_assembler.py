from __future__ import annotations

from polsim.models import ActorState, Event, WorldState


class ContextAssembler:
    def assemble(
        self,
        actor: ActorState,
        event: Event,
        world_state: WorldState,
    ) -> str:
        blocks = [
            self._render_actor(actor),
            self._render_world_state(world_state),
            self._render_event(event),
        ]

        if actor.detail_level == "low":
            blocks.insert(1, self._render_low_detail_rules())

        return "\n\n---\n\n".join(block for block in blocks if block)

    def _render_actor(self, actor: ActorState) -> str:
        anchor = actor.character_anchor
        agenda = "\n".join(f"- {item}" for item in actor.agenda) if actor.agenda else "- none"
        formative_events = "\n".join(f"- {item}" for item in anchor.formative_events) if anchor.formative_events else "- none"
        return (
            f"ACTOR\n"
            f"id: {actor.actor_id}\n"
            f"name: {anchor.name}\n"
            f"detail_level: {actor.detail_level}\n"
            f"stress: {actor.stress}\n"
            f"loyalty: {actor.loyalty}\n"
            f"core_trait: {anchor.core_trait}\n"
            f"biography: {anchor.biography}\n"
            f"ideological_position: {anchor.ideological_position}\n"
            f"defining_ambition: {anchor.defining_ambition}\n"
            f"defining_vulnerability: {anchor.defining_vulnerability}\n"
            f"formative_events:\n{formative_events}\n"
            f"agenda:\n{agenda}"
        )

    def _render_world_state(self, world_state: WorldState) -> str:
        satisfaction_lines = "\n".join(
            f"- {segment}: {value}" for segment, value in world_state.population_segment_satisfaction.items()
        ) or "- none"
        return (
            "WORLD STATE\n"
            f"gdp_growth: {world_state.gdp_growth}\n"
            f"inflation: {world_state.inflation}\n"
            f"unemployment: {world_state.unemployment}\n"
            f"state_budget_balance: {world_state.state_budget_balance}\n"
            f"real_wages_growth: {world_state.real_wages_growth}\n"
            f"approval_rating: {world_state.approval_rating}\n"
            f"parliamentary_confidence: {world_state.parliamentary_confidence}\n"
            f"institutional_trust: {world_state.institutional_trust}\n"
            f"emigration_rate: {world_state.emigration_rate}\n"
            f"immigration_rate: {world_state.immigration_rate}\n"
            f"crime_rate: {world_state.crime_rate}\n"
            f"population_segment_satisfaction:\n{satisfaction_lines}"
        )

    def _render_event(self, event: Event) -> str:
        payload_lines = "\n".join(f"- {key}: {value}" for key, value in event.payload.items()) or "- none"
        source_actor = event.source_actor_id or "none"
        return (
            "CURRENT EVENT\n"
            f"id: {event.id}\n"
            f"type: {event.type}\n"
            f"domains: {', '.join(event.domains) or 'none'}\n"
            f"severity: {event.severity}\n"
            f"source_actor_id: {source_actor}\n"
            f"is_public: {event.is_public}\n"
            f"payload:\n{payload_lines}"
        )

    def _render_low_detail_rules(self) -> str:
        return (
            "LOW DETAIL BEHAVIORAL RULES\n"
            "- Focus on immediate practical consequences.\n"
            "- Avoid deep internal reflection.\n"
            "- Respond in broad institutional or behavioral terms."
        )