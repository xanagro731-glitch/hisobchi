from __future__ import annotations

import asyncio
import contextlib
import hmac
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api.routes import router as api_router
from .config import get_settings
from .db import dispose_db, init_db
from .services import sync

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("hisobchi")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    await init_db()
    if settings.dev_mode:
        log.warning("DEV_MODE is ON - requests without initData are accepted as a dev user. NEVER use in production!")

    bot = dp = polling_task = None
    if settings.bot_mode != "off" and settings.bot_token:
        from .bot.setup import configure_bot, create_bot, create_dispatcher

        bot, dp = create_bot(), create_dispatcher()
        try:
            await configure_bot(bot)
        except Exception:
            log.exception("Bot configuration failed (check BOT_TOKEN / network)")
        if settings.bot_mode == "polling" or not settings.resolved_webhook_url:
            try:
                await bot.delete_webhook(drop_pending_updates=False)
                polling_task = asyncio.create_task(dp.start_polling(bot, handle_signals=False))
                log.info("Bot started in polling mode")
            except Exception:
                log.exception("Failed to start bot polling")
        else:
            url = settings.resolved_webhook_url
            try:
                await bot.set_webhook(url, secret_token=settings.webhook_secret or None, drop_pending_updates=False)
                log.info("Bot webhook set -> %s", url)
            except Exception:
                log.exception("Failed to set Telegram webhook -> %s", url)
    elif settings.bot_mode != "off":
        log.warning("BOT_TOKEN is empty - Telegram bot is disabled")

    app.state.bot, app.state.dp = bot, dp
    try:
        yield
    finally:
        if polling_task is not None:
            with contextlib.suppress(Exception):
                await dp.stop_polling()
            polling_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await polling_task
        if bot is not None:
            await bot.session.close()
        await sync.drain()
        await dispose_db()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Hisobchi Mini App API", version="1.0.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_list or ["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router, prefix="/api")

    @app.post("/tg/webhook", include_in_schema=False)
    async def telegram_webhook(request: Request) -> dict:
        from aiogram.types import Update

        bot, dp = request.app.state.bot, request.app.state.dp
        if bot is None or get_settings().bot_mode != "webhook":
            raise HTTPException(404)
        secret = get_settings().webhook_secret
        got = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if secret and not hmac.compare_digest(secret, got):
            raise HTTPException(403)
        update = Update.model_validate(await request.json(), context={"bot": bot})
        await dp.feed_update(bot, update)
        return {"ok": True}

    dist = Path(settings.frontend_dist)
    if (dist / "index.html").exists():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    else:
        log.info("Frontend build not found at %s (run `npm run build` in frontend/)", dist)
    return app


app = create_app()
