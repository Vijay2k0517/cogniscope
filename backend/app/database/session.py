from __future__ import annotations

from typing import Any, Dict

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base

from app.core.config import settings

# Detect database type and configure engine accordingly
db_url = settings.DATABASE_URL

# For SQLite, use aiosqlite; for PostgreSQL, use asyncpg
if db_url.startswith("sqlite"):
    # SQLite configuration
    engine = create_async_engine(
        db_url,
        echo=settings.DEBUG,
        future=True,
        connect_args={"check_same_thread": False}  # SQLite specific
    )
else:
    # PostgreSQL configuration
    if "postgresql://" in db_url and "asyncpg" not in db_url:
        db_url = db_url.replace("postgresql://", "postgresql+asyncpg://")

    connect_args: Dict[str, Any] = {}
    if (
        settings.SUPABASE_PROJECT_REF
        and ".pooler.supabase.com" in db_url
    ):
        # Route pooled connections to the correct project on the shared host.
        connect_args["server_settings"] = {
            "options": f"project={settings.SUPABASE_PROJECT_REF}"
        }

    engine_kwargs = {
        "echo": settings.DEBUG,
        "future": True,
        "pool_pre_ping": True,
        "pool_size": 10,
        "max_overflow": 20,
    }
    
    if connect_args:
        engine_kwargs["connect_args"] = connect_args
    
    engine = create_async_engine(db_url, **engine_kwargs)

# Create async session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)

# Base class for models
Base = declarative_base()


async def get_db() -> AsyncSession:
    """
    Dependency function to get database session.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
