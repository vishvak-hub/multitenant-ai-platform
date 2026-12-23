import json

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import text

from src import config
from src.agents import scoped
from src.auth import current_user


class NoArgs(BaseModel):
    pass


class LimitArgs(BaseModel):
    limit: int = Field(default=10, ge=1, le=50)


TOOLS = {
    "count_by_source": (
        NoArgs,
        "Record counts per source, ranked",
        """
        WITH totals AS (SELECT source, count(*) AS total FROM records GROUP BY source)
        SELECT source, total, rank() OVER (ORDER BY total DESC) AS position
        FROM totals ORDER BY position""",
    ),
    "latest_records": (
        LimitArgs,
        "Most recently added records",
        """
        SELECT source, external_id, data FROM records ORDER BY id DESC LIMIT :limit""",
    ),
}

router = APIRouter()


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=300)


async def choose_tool(question):
    if not config.GROQ_API_KEY:
        raise HTTPException(503, "GROQ_API_KEY is not set")
    tools = [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": args.model_json_schema(),
            },
        }
        for name, (args, description, _) in TOOLS.items()
    ]
    async with httpx.AsyncClient(timeout=60) as http:
        response = await http.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {config.GROQ_API_KEY}"},
            json={
                "model": config.LLM_MODEL,
                "tools": tools,
                "tool_choice": "required",
                "messages": [{"role": "user", "content": question}],
            },
        )
        response.raise_for_status()
    call = response.json()["choices"][0]["message"]["tool_calls"][0]["function"]
    return call["name"], json.loads(call["arguments"] or "{}")


@router.post("/sql/ask")
async def ask(body: Question, user=Depends(current_user)):
    try:
        name, raw = await choose_tool(body.question)
    except (httpx.HTTPError, KeyError, ValueError):
        raise HTTPException(502, "Tool selection failed")
    if name not in TOOLS:
        raise HTTPException(400, "Unknown tool")
    model, _, sql = TOOLS[name]
    try:
        args = model.model_validate(raw).model_dump()
    except ValidationError:
        raise HTTPException(400, "Invalid tool arguments")
    async with scoped(user["tenant_id"]) as session:
        await session.execute(text("SET TRANSACTION READ ONLY"))
        rows = await session.execute(text(sql), args)
        return {"tool": name, "rows": [dict(r) for r in rows.mappings()]}
