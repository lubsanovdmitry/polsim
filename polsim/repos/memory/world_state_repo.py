from __future__ import annotations

from polsim.models import WorldState
from polsim.repos.base import WorldStateRepo


class InMemoryWorldStateRepo(WorldStateRepo):
    def __init__(self, world_state: WorldState | None = None):
        if world_state is None:
            raise ValueError("world_state must be provided for the in-memory repo")
        self.world_state = world_state

    async def get(self) -> WorldState:
        return self.world_state

    async def save(self, world_state: WorldState) -> None:
        self.world_state = world_state
