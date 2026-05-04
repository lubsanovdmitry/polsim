from abc import ABC, abstractmethod
from polsim.models import ActorState, Event, WorldState


class ActorRepo(ABC):
    @abstractmethod
    async def get(self, actor_id: str) -> ActorState:
        ...
    
    @abstractmethod
    async def save(self, actor: ActorState) -> None: 
        ...
        
class WorldStateRepo(ABC):
    @abstractmethod
    async def get(self) -> WorldState: 
        ...

    @abstractmethod
    async def save(self, world_state: WorldState) -> None: 
        ...