from polsim.repos.base import ActorRepo
from polsim.models import ActorState

class InMemoryActorRepo(ActorRepo):
    def __init__(self):
        self.dict = dict()
    
    async def get(self, actor_id: str) -> ActorState:
        return self.dict[actor_id]
        
    async def save(self, actor: ActorState) -> None: 
        self.dict[actor.actor_id] = actor
        
    