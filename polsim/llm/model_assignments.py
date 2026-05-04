from __future__ import annotations

from polsim.models import ActorState


MODEL_BY_DETAIL_LEVEL: dict[str, str] = {
	"high": "deepseek/deepseek-v4-flash",
	"medium": "mistralai/mistral-medium-3.1",
	"low": "meta-llama/llama-3-8b-instruct",
}


MODEL_BY_ACTOR_ID: dict[str, str] = {
	"prime_minister": MODEL_BY_DETAIL_LEVEL["high"],
	"finance_minister": MODEL_BY_DETAIL_LEVEL["high"],
	"opposition_leader": MODEL_BY_DETAIL_LEVEL["high"],
	"interior_minister": MODEL_BY_DETAIL_LEVEL["medium"],
	"foreign_minister": MODEL_BY_DETAIL_LEVEL["medium"],
	"policy_minister_1": MODEL_BY_DETAIL_LEVEL["medium"],
	"policy_minister_2": MODEL_BY_DETAIL_LEVEL["medium"],
	"kingmaker_leader": MODEL_BY_DETAIL_LEVEL["medium"],
	"central_bank": MODEL_BY_DETAIL_LEVEL["medium"],
	"trade_union": MODEL_BY_DETAIL_LEVEL["medium"],
	"media_outlet": MODEL_BY_DETAIL_LEVEL["low"],
	"business_lobby": MODEL_BY_DETAIL_LEVEL["low"],
	"neighboring_state": MODEL_BY_DETAIL_LEVEL["low"],
}


DEFAULT_MODEL = MODEL_BY_DETAIL_LEVEL["medium"]


def select_model(actor: ActorState) -> str:
	return MODEL_BY_ACTOR_ID.get(actor.actor_id, MODEL_BY_DETAIL_LEVEL[actor.detail_level])
