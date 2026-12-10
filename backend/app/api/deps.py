from __future__ import annotations

from fastapi import Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..db import get_session
from ..models import User
from ..security import InitDataError, validate_init_data
from ..services.ledger import upsert_user

DEV_USER = {"id": 1, "first_name": "Dev", "username": "dev_user", "language_code": "uz"}


def extract_init_data(request: Request) -> str:
    raw = request.headers.get("X-Telegram-Init-Data", "")
    if not raw:
        auth = request.headers.get("Authorization", "")
        if auth.lower().startswith("tma "):
            raw = auth[4:]
    return raw.strip()


async def current_user(request: Request, session: AsyncSession = Depends(get_session)) -> User:
    """Every /api route depends on this: Telegram initData signature is mandatory."""
    settings = get_settings()
    raw = extract_init_data(request)
    if not raw and settings.dev_mode:
        tg_user = DEV_USER
    else:
        try:
            tg_user = validate_init_data(raw, settings.bot_token, settings.init_data_max_age).user
        except InitDataError as exc:
            raise HTTPException(status_code=401, detail=f"Unauthorized: {exc}") from exc
    return await upsert_user(session, tg_user)
