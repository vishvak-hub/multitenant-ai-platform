import asyncio

import bcrypt
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from src import config


async def main():
    engine = create_async_engine(config.DATABASE_URL)
    hashed = bcrypt.hashpw(b"DemoPass123!", bcrypt.gensalt()).decode()
    async with engine.begin() as conn:
        for tenant, email in [
            ("acme", "alice@acme.com"),
            ("globex", "bob@globex.com"),
            ("evalco", "eval@evalco.com"),
        ]:
            tid = await conn.scalar(
                text(
                    "INSERT INTO tenants (name) VALUES (:n) ON CONFLICT (name) "
                    "DO UPDATE SET name = EXCLUDED.name RETURNING id"
                ),
                {"n": tenant},
            )
            await conn.execute(
                text(
                    "INSERT INTO users (tenant_id, email, password_hash, role) "
                    "VALUES (:t, :e, :p, 'admin') ON CONFLICT (email) DO NOTHING"
                ),
                {"t": tid, "e": email, "p": hashed},
            )
            await conn.execute(
                text(
                    "INSERT INTO records (tenant_id, source, external_id) "
                    "VALUES (:t, 'crm', :x) ON CONFLICT DO NOTHING"
                ),
                {"t": tid, "x": f"{tenant}-001"},
            )
    await engine.dispose()
    print("Seeded")


asyncio.run(main())
