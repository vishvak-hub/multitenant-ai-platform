import asyncio

from fastapi import APIRouter, Depends
from sqlalchemy import text

from src.agents import scoped
from src.auth import current_user
from src.guards import mask_pii
from src.rag import Query
from src.retrieval import services

router = APIRouter()
VECTOR = "CAST(CAST(:v AS text) AS vector)"


@router.post("/rag/similar")
async def similar(body: Query, user=Depends(current_user)):
    embedder = (await asyncio.to_thread(services))[1]
    async with scoped(user["tenant_id"]) as session:
        missing = (
            await session.execute(text("SELECT id, content FROM chunks WHERE embedding IS NULL"))
        ).all()
        if missing:
            vectors = await asyncio.to_thread(
                lambda: list(embedder.passage_embed([m.content for m in missing]))
            )
            for row, vector in zip(missing, vectors):
                await session.execute(
                    text(f"UPDATE chunks SET embedding = {VECTOR} WHERE id = :i"),
                    {"v": str(vector.tolist()), "i": row.id},
                )
        query = next(iter(embedder.query_embed(body.question))).tolist()
        rows = await session.execute(
            text(
                f"SELECT d.filename, c.content, c.embedding <=> {VECTOR} AS distance "
                "FROM chunks c JOIN documents d ON d.id = c.document_id "
                "WHERE :role = ANY(d.allowed_roles) AND d.status = 'done' "
                "ORDER BY distance LIMIT 4"
            ),
            {"v": str(query), "role": user["role"]},
        )
        return [{**r, "content": mask_pii(r["content"])} for r in rows.mappings()]
