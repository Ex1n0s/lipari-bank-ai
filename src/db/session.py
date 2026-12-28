# src/db/session.py — l'engine, la fabbrica delle sessioni, e la sessione per richiesta
import asyncio
import logging
from collections.abc import AsyncIterator

from sqlalchemy import NullPool, text
from sqlalchemy.exc import DBAPIError, OperationalError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from src.config import settings
from src.exceptions import DatabaseUnavailableError

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


engine = create_async_engine(
    settings.database_url,  # postgresql+asyncpg://...
    echo=settings.debug,  # l'SQL generato nel log, in sviluppo
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


sonda = create_async_engine(settings.database_url, poolclass=NullPool)


async def database_risponde() -> bool:
    try:
        async with asyncio.timeout(3), sonda.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except (OSError, SQLAlchemyError):
        return False
    return True


async def get_db() -> AsyncIterator[AsyncSession]:
    try:
        async with AsyncSessionLocal() as session:
            yield session
    except (OSError, DBAPIError) as e:
        caduta = isinstance(e, OSError | OperationalError) or e.connection_invalidated
        if not caduta:
            raise
        logger.exception("database_non_raggiungibile")
        raise DatabaseUnavailableError() from e
