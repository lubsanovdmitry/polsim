from __future__ import annotations

import json

import httpx

from polsim.config import load_settings


async def llm_call(model: str, system: str, user: str) -> str:
    settings = load_settings()
    if not settings.openrouter_api_key:
        raise RuntimeError("OPENROUTER_API_KEY is required for llm_call")

    payload = {
        "model": model,
        "temperature": 0.8,
        "top_p": 0.8,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }

    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "Content-Type": "application/json",
        "X-Title": settings.openrouter_app_name,
    }
    if settings.openrouter_site_url:
        headers["HTTP-Referer"] = settings.openrouter_site_url

    async with httpx.AsyncClient(base_url=settings.openrouter_base_url, timeout=settings.openrouter_timeout_seconds) as client:
        response = await client.post("/chat/completions", content=json.dumps(payload), headers=headers)
        response.raise_for_status()
        data = response.json()

    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError("OpenRouter response did not include any choices")

    message = choices[0].get("message") or {}
    content = message.get("content")
    if content is None:
        raise RuntimeError("OpenRouter response did not include message content")

    return str(content).strip()
    
