import time

from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from src import (
    agents,
    auth,
    config,
    documents,
    integrations,
    pgsearch,
    rag,
    records,
    sql_tools,
    zendesk,
)
from src.llm_health import check_llm
from src.logging_setup import setup_logging

app = FastAPI(title="Multi-Tenant AI Operations Platform")
logger = setup_logging()
for module in (auth, records, integrations, documents, rag, pgsearch, agents, sql_tools, zendesk):
    app.include_router(module.router)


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
    llm = await check_llm()
    return {"status": "ok" if db == "ok" and llm != "down" else "degraded", "db": db, "llm": llm}


@app.middleware("http")
async def log_requests(request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    logger.info(
        "request",
        extra={
            "extra_fields": {
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "ms": round((time.perf_counter() - start) * 1000, 1),
            }
        },
    )
    return response
