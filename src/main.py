from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from src import config

app = FastAPI(title="Multi-Tenant AI Operations Platform")


async def check_db() -> str:
    try:
        engine = create_async_engine(config.DATABASE_URL)
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        await engine.dispose()
        return "ok"
    except Exception:
        return "down"


@app.get("/health")
async def health():
    db = await check_db()
    llm = "configured" if config.GROQ_API_KEY else "not_configured"
    return {"status": "ok" if db == "ok" else "degraded", "db": db, "llm": llm}


from fastapi import Depends
from sqlalchemy import select

from src.auth import router, tenant_session
from src.models import Record

app.include_router(router)


@app.get("/records")
async def list_records(session=Depends(tenant_session)):
    rows = (await session.execute(select(Record))).scalars().all()
    return [{"external_id": r.external_id, "data": r.data} for r in rows]


from src.integrations import router as integrations_router

app.include_router(integrations_router)


from src.documents import router as documents_router

app.include_router(documents_router)


from src.rag import router as rag_router

app.include_router(rag_router)


from src.agents import router as agents_router

app.include_router(agents_router)


import time

from src.logging_setup import setup_logging

logger = setup_logging()


@app.middleware("http")
async def log_requests(request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    logger.info("request", extra={"extra_fields": {
        "method": request.method, "path": request.url.path, "status": response.status_code,
        "ms": round((time.perf_counter() - start) * 1000, 1)}})
    return response


from src.sql_tools import router as sql_router
from src.zendesk import router as zendesk_router

app.include_router(sql_router)
app.include_router(zendesk_router)
