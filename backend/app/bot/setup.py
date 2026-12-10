from __future__ import annotations

import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, MenuButtonWebApp, WebAppInfo

from ..config import get_settings
from .handlers import router
from .texts import t

log = logging.getLogger(__name__)


def create_bot() -> Bot | None:
    token = get_settings().bot_token
    if not token:
        return None
    return Bot(token=token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))


def create_dispatcher() -> Dispatcher:
    dp = Dispatcher()
    dp.include_router(router)
    return dp


async def configure_bot(bot: Bot) -> None:
    """Commands per language + the chat Menu Button that opens the Mini App."""
    settings = get_settings()
    for lang in ("uz", "ru", "en"):
        commands = [
            BotCommand(command="start", description=t(lang, "cmd_start")),
            BotCommand(command="balans", description=t(lang, "cmd_balance")),
            BotCommand(command="til", description=t(lang, "cmd_lang")),
        ]
        await bot.set_my_commands(commands, language_code=None if lang == "uz" else lang)

    if settings.webapp_url.startswith("https://"):
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(text=t("uz", "menu_button"), web_app=WebAppInfo(url=settings.webapp_url))
        )
        log.info("Menu button -> %s", settings.webapp_url)
    else:
        log.warning("WEBAPP_URL must be an https:// URL - Menu Button not configured")
