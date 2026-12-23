import asyncio
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from src import config

QUERIES = {
    "Chunks by tenant": "SELECT * FROM chunks WHERE tenant_id = 1 AND document_id = 1",
    "Hourly run limit": "SELECT count(*) FROM audit_log WHERE user_id = 1 AND event = 'run'",
    "Pending approvals": "SELECT * FROM pending_actions WHERE tenant_id = 1 AND status = 'pending'",
}


async def main():
    engine = create_async_engine(config.DATABASE_URL)
    out = [
        "# EXPLAIN ANALYZE",
        "Sequential scans are disabled to show index use, because the demo tables are tiny.",
    ]
    async with engine.connect() as conn:
        await conn.execute(text("SET enable_seqscan = off"))
        for title, sql in QUERIES.items():
            plan = await conn.execute(text(f"EXPLAIN ANALYZE {sql}"))
            out += [f"## {title}", "```", sql, *[row[0] for row in plan], "```"]
    await engine.dispose()
    Path("docs/06_explain.md").write_text("\n".join(out) + "\n")


asyncio.run(main())
