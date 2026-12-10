"""Background synchronization of transactions to Google Sheets.

DB is the source of truth. Sheets writes happen in background tasks so that the
UI/bot never waits for (or fails because of) the Google API. Failed rows stay
`synced=False` and are re-sent by `export_all` (Settings -> "Sync").
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Coroutine
from typing import Any

from sqlalchemy import select, update

from ..db import get_sessionmaker
from ..models import Transaction, User
from .sheets import get_sheets, tx_to_row

log = logging.getLogger(__name__)
_tasks: set[asyncio.Task] = set()


def _spawn(coro: Coroutine[Any, Any, Any]) -> None:
    task = asyncio.create_task(coro)
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


async def drain() -> None:
    """Wait for all pending sync tasks (tests / graceful shutdown)."""
    while _tasks:
        await asyncio.gather(*list(_tasks), return_exceptions=True)


async def push_transaction(tx_id: int) -> bool:
    sheets = get_sheets()
    if not sheets.enabled:
        return False
    async with get_sessionmaker()() as session:
        tx = await session.get(Transaction, tx_id)
        if tx is None:
            return False
        user = await session.get(User, tx.user_id)
        sheet_id = sheets.target_sheet_id(user) if user else None
        if not sheet_id:
            return False
        try:
            await asyncio.to_thread(sheets.upsert, sheet_id, tx_to_row(tx, user))
        except Exception:
            log.exception("Sheets upsert failed for tx %s", tx_id)
            return False
        tx.synced = True
        await session.commit()
        return True


async def remove_transaction(sheet_id: str, tx_id: int) -> None:
    try:
        await asyncio.to_thread(get_sheets().delete, sheet_id, tx_id)
    except Exception:
        log.exception("Sheets delete failed for tx %s", tx_id)


def schedule_push(tx_id: int) -> None:
    if get_sheets().enabled:
        _spawn(push_transaction(tx_id))


def schedule_remove(user: User, tx_id: int) -> None:
    sheets = get_sheets()
    sheet_id = sheets.target_sheet_id(user) if sheets.enabled else None
    if sheet_id:
        _spawn(remove_transaction(sheet_id, tx_id))


async def export_all(user_id: int) -> int:
    """Append every transaction of the user that is missing in the target sheet."""
    sheets = get_sheets()
    async with get_sessionmaker()() as session:
        user = await session.get(User, user_id)
        sheet_id = sheets.target_sheet_id(user) if user else None
        if not sheet_id:
            return 0
        txs = list(
            await session.scalars(select(Transaction).where(Transaction.user_id == user_id).order_by(Transaction.occurred_at, Transaction.id))
        )
        rows = [tx_to_row(tx, user) for tx in txs]
        added = await asyncio.to_thread(sheets.bulk_append_missing, sheet_id, rows) if rows else 0
        await session.execute(update(Transaction).where(Transaction.user_id == user_id).values(synced=True))
        await session.commit()
        return added
