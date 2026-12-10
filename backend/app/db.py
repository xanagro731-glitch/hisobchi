from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from .config import get_settings


class Base(DeclarativeBase):
    pass


_engine: AsyncEngine | None = None
_sessionmaker: async_sessionmaker[AsyncSession] | None = None


def normalize_database_url(url: str) -> tuple[str, dict[str, Any]]:
    """Convert standard postgres:// or postgresql:// URLs (Neon, Render, Supabase)
    into SQLAlchemy asyncpg URLs and translate sslmode query flags."""
    url = url.strip()
    # Clean common copy-paste wrappers from Neon (.env snippet or psql command)
    for wrapper in ("DATABASE_URL=", "POSTGRES_URL=", "psql "):
        if url.startswith(wrapper):
            url = url[len(wrapper) :].strip()
    # If multi-line .env block was pasted, pick the first postgres URL line
    if "\n" in url:
        for line in url.splitlines():
            line = line.strip()
            if "postgres" in line and not line.startswith("#"):
                url = line.split("=", 1)[-1].strip() if line.upper().startswith(("DATABASE_URL", "POSTGRES")) else line
                break
    url = url.strip().strip("'\"").strip()
    for prefix in ("postgres://", "postgresql://", "postgresql+psycopg2://", "postgresql+psycopg://"):
        if url.startswith(prefix):
            url = "postgresql+asyncpg://" + url[len(prefix) :]
            break
    connect_args: dict[str, Any] = {}
    if url.startswith("postgresql+asyncpg://"):
        parts = urlsplit(url)
        query = dict(parse_qsl(parts.query, keep_blank_values=True))
        sslmode = query.pop("sslmode", None)
        query.pop("channel_binding", None)  # unsupported by asyncpg
        if sslmode and sslmode != "disable":
            connect_args["ssl"] = "require"
        url = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))
    return url, connect_args


def _ensure_sqlite_dir(url: str) -> None:
    prefix = "sqlite+aiosqlite:///"
    if url.startswith(prefix):
        path = url[len(prefix) :]
        if path and path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)


def get_engine() -> AsyncEngine:
    global _engine
    if _engine is None:
        url, connect_args = normalize_database_url(get_settings().database_url)
        _ensure_sqlite_dir(url)
        kwargs: dict[str, Any] = {"future": True}
        if connect_args:
            kwargs["connect_args"] = connect_args
        if url.startswith("postgresql+asyncpg://"):
            kwargs["pool_pre_ping"] = True
            kwargs["pool_recycle"] = 300
        _engine = create_async_engine(url, **kwargs)
    return _engine


def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    global _sessionmaker
    if _sessionmaker is None:
        _sessionmaker = async_sessionmaker(get_engine(), expire_on_commit=False)
    return _sessionmaker


async def init_db() -> None:
    from . import models  # noqa: F401  (register tables)

    async with get_engine().begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def dispose_db() -> None:
    global _engine, _sessionmaker
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _sessionmaker = None


async def get_session() -> AsyncIterator[AsyncSession]:
    async with get_sessionmaker()() as session:
        yield session
