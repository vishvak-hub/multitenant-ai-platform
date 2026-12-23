import asyncio
import json

from celery import Celery
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from src import config
from src.parsers import parse

celery_app = Celery("platform", broker=config.REDIS_URL)
splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=120)


async def ingest(tenant_id, doc_id, sha, path):
    pieces, error = [], None
    try:
        pieces = [(c, meta) for body, meta in parse(path) for c in splitter.split_text(body)]
        if not pieces:
            error = "No text found"
    except Exception as exc:
        error = str(exc)[:500]
    engine = create_async_engine(config.APP_DATABASE_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.tenant_id', :t, true)"), {"t": str(tenant_id)}
        )
        current = await conn.scalar(
            text("SELECT sha256 FROM documents WHERE id = :d FOR UPDATE"), {"d": doc_id}
        )
        if current == sha:
            await conn.execute(text("DELETE FROM chunks WHERE document_id = :d"), {"d": doc_id})
            for content, meta in pieces:
                await conn.execute(
                    text(
                        "INSERT INTO chunks (tenant_id, document_id, content, meta) "
                        "VALUES (:t, :d, :c, CAST(:m AS jsonb))"
                    ),
                    {"t": tenant_id, "d": doc_id, "c": content, "m": json.dumps(meta)},
                )
            await conn.execute(
                text("UPDATE documents SET status = :s, error = :e WHERE id = :d"),
                {"s": "failed" if error else "done", "e": error, "d": doc_id},
            )
    await engine.dispose()


@celery_app.task
def ingest_task(tenant_id, doc_id, sha, path):
    asyncio.run(ingest(tenant_id, doc_id, sha, path))
