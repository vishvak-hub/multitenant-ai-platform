import asyncio
from pathlib import Path
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text

from src import config
from src.auth import current_user
from src.db import SessionLocal
from src.guards import mask_pii
from src.retrieval import rank

router = APIRouter()
PROMPT = (Path(__file__).parent.parent / "prompts" / "rag_v1.txt").read_text()


class Query(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    variant: Literal["vector", "hybrid", "hybrid_rerank"] = "hybrid_rerank"


class Answer(BaseModel):
    answer: str
    sources: list[int]


async def ask_llm(question, chunks) -> Answer:
    if not config.GROQ_API_KEY:
        raise HTTPException(503, "GROQ_API_KEY is not set")
    context = "\n".join(f'<chunk id="{c["id"]}">{mask_pii(c["content"])}</chunk>' for c in chunks)
    payload = {
        "model": config.LLM_MODEL,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": f"{context}\n\nQuestion: {mask_pii(question)}"},
        ],
    }
    async with httpx.AsyncClient(timeout=60) as http:
        for _ in range(3):
            response = await http.post(
                "https://api.groq.com/openai/v1/chat/completions",
                json=payload,
                headers={"Authorization": f"Bearer {config.GROQ_API_KEY}"},
            )
            response.raise_for_status()
            try:
                return Answer.model_validate_json(
                    response.json()["choices"][0]["message"]["content"]
                )
            except ValueError:
                continue
    raise HTTPException(502, "Model did not return valid JSON")


@router.post("/rag/query")
async def rag_query(query: Query, user=Depends(current_user)):
    async with SessionLocal() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(user["tenant_id"])}
        )
        result = await session.execute(
            text(
                "SELECT c.id, c.content, d.filename FROM chunks c "
                "JOIN documents d ON d.id = c.document_id "
                "WHERE :role = ANY(d.allowed_roles) AND d.status = 'done'"
            ),
            {"role": user["role"]},
        )
        rows = [dict(r) for r in result.mappings()]
    if not rows:
        return {"answer": "I do not know.", "sources": [], "contexts": []}
    top = await asyncio.to_thread(rank, query.question, user["tenant_id"], rows, query.variant)
    try:
        reply = await ask_llm(query.question, top)
    except httpx.HTTPError:
        raise HTTPException(502, "LLM request failed")
    return {
        "answer": mask_pii(reply.answer),
        "sources": sorted({c["filename"] for c in top if c["id"] in reply.sources}),
        "contexts": [mask_pii(c["content"]) for c in top],
    }
