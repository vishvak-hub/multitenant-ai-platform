from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src import config

engine = create_async_engine(config.APP_DATABASE_URL, pool_size=5, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)
