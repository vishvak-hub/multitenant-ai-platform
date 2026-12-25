import time

import httpx

from src import config

cache = {"at": 0.0, "value": "down"}


async def check_llm() -> str:
    if not config.GROQ_API_KEY:
        return "not_configured"
    if time.time() - cache["at"] < 60:
        return cache["value"]
    try:
        async with httpx.AsyncClient(timeout=5) as http:
            response = await http.get(
                "https://api.groq.com/openai/v1/models",
                headers={"Authorization": f"Bearer {config.GROQ_API_KEY}"},
            )
        value = "ok" if response.status_code == 200 else "down"
    except httpx.HTTPError:
        value = "down"
    cache.update(at=time.time(), value=value)
    return value
