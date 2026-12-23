import asyncio

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

from src import config


def run(connection):
    context.configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()


async def main():
    engine = create_async_engine(config.DATABASE_URL)
    async with engine.connect() as conn:
        await conn.run_sync(run)
    await engine.dispose()


asyncio.run(main())
