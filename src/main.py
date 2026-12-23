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
