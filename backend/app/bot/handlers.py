from __future__ import annotations

import base64
import html
import json
import logging
import secrets
import time

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

from ..config import get_settings
from ..db import get_sessionmaker
from ..schemas import ParseResult, TransactionCreate
from ..services import ledger, sync
from ..services.ai import AIError, AIUnavailable, get_ai
from .texts import fmt_money, t

log = logging.getLogger(__name__)
router = Router(name="hisobchi")

DRAFT_TTL = 3600
_drafts: dict[str, tuple[float, int, TransactionCreate]] = {}


def _put_draft(user_id: int, draft: TransactionCreate) -> str:
    now = time.time()
    for key in [k for k, (ts, _, _) in _drafts.items() if now - ts > DRAFT_TTL]:
        _drafts.pop(key, None)
    key = secrets.token_urlsafe(6)
    _drafts[key] = (now, user_id, draft)
    return key


def _webapp_url(draft: TransactionCreate | None = None) -> str | None:
    url = get_settings().webapp_url
    if not url or not url.startswith("https://"):
        return None
    if draft is None:
        return url
    payload = draft.model_dump(mode="json")
    b64 = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    return f"{url}{'&' if '?' in url else '?'}draft={b64}"


def _open_app_kb(lang: str) -> InlineKeyboardMarkup | None:
    url = _webapp_url()
    if not url:
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t(lang, "open_app"), web_app=WebAppInfo(url=url))]])


async def _get_user(message_or_cb: Message | CallbackQuery):
    tg = message_or_cb.from_user
    async with get_sessionmaker()() as session:
        user = await ledger.upsert_user(
            session,
            {"id": tg.id, "first_name": tg.first_name, "last_name": tg.last_name, "username": tg.username, "language_code": tg.language_code},
        )
        session.expunge(user)
        return user


# --------------------------------------------------------------- commands ---
@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    user = await _get_user(message)
    kb = _open_app_kb(user.language)
    text = t(user.language, "start", name=html.escape(message.from_user.first_name or ""))
    if kb is None:
        text += "\n\n" + t(user.language, "no_webapp")
    await message.answer(text, reply_markup=kb)


@router.message(Command("balans", "balance"))
async def cmd_balance(message: Message) -> None:
    user = await _get_user(message)
    async with get_sessionmaker()() as session:
        s = await ledger.summary(session, user)
    lines = [
        t(user.language, "balance",
          balance=fmt_money(s.balance, s.currency, user.language),
          income=fmt_money(s.month_income, s.currency, user.language),
          expense=fmt_money(s.month_expense, s.currency, user.language))
    ]
    for cur, tot in s.by_currency.items():
        if cur != s.currency:
            lines.append(f"• {cur}: {fmt_money(tot.balance, cur, user.language)}")
    await message.answer("\n".join(lines), reply_markup=_open_app_kb(user.language))


@router.message(Command("til", "lang", "language"))
async def cmd_lang(message: Message) -> None:
    user = await _get_user(message)
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🇺🇿 O'zbek", callback_data="lang:uz"),
        InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang:ru"),
        InlineKeyboardButton(text="🇬🇧 English", callback_data="lang:en"),
    ]])
    await message.answer(t(user.language, "choose_lang"), reply_markup=kb)


@router.callback_query(F.data.startswith("lang:"))
async def cb_lang(cb: CallbackQuery) -> None:
    lang = cb.data.split(":", 1)[1]
    if lang not in ("uz", "ru", "en"):
        await cb.answer()
        return
    async with get_sessionmaker()() as session:
        user = await ledger.upsert_user(session, {"id": cb.from_user.id})
        user.language = lang
        await session.commit()
    await cb.answer(t(lang, "lang_set"))
    if cb.message:
        await cb.message.edit_text(t(lang, "lang_set"))


# ------------------------------------------------------ voice / free text ---
async def _handle_parsed(message: Message, status: Message, user, result: ParseResult) -> None:
    lang = user.language
    heard = t(lang, "heard", text=html.escape(result.transcript)) + "\n\n" if result.transcript else ""
    if not result.is_transaction:
        await status.edit_text(heard + t(lang, "not_tx"))
        return
    draft = TransactionCreate(
        type=result.type, amount=result.amount, currency=result.currency, category=result.category,
        description=result.description, occurred_at=result.occurred_at, source="bot",
    )
    if user.auto_save:
        async with get_sessionmaker()() as session:
            tx = await ledger.create_tx(session, user, draft)
        sync.schedule_push(tx.id)
        body = _draft_text(lang, draft).rsplit("\n\n", 1)[0]
        await status.edit_text(heard + body + "\n\n" + t(lang, "saved", id=tx.id))
        return

    key = _put_draft(user.id, draft)
    row2 = [InlineKeyboardButton(text=t(lang, "cancel"), callback_data=f"tx:cancel:{key}")]
    edit_url = _webapp_url(draft)
    if edit_url and message.chat.type == "private":
        row2.insert(0, InlineKeyboardButton(text=t(lang, "edit"), web_app=WebAppInfo(url=edit_url)))
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t(lang, "save"), callback_data=f"tx:save:{key}")], row2])
    await status.edit_text(heard + _draft_text(lang, draft), reply_markup=kb)


def _draft_text(lang: str, d: TransactionCreate) -> str:
    return t(
        lang, "draft",
        icon="📈" if d.type == "kirim" else "📉",
        type=t(lang, d.type),
        amount=fmt_money(d.amount, d.currency, lang),
        category=t(lang, f"cat_{d.category}"),
        description=html.escape(d.description or "—"),
        date=d.occurred_at.strftime("%d.%m.%Y %H:%M") if d.occurred_at else "—",
    )


async def _parse_and_reply(message: Message, kind: str, payload: bytes | str, mime: str = "audio/ogg") -> None:
    user = await _get_user(message)
    lang = user.language
    try:
        ai = get_ai()
    except AIUnavailable:
        await message.reply(t(lang, "ai_off"), reply_markup=_open_app_kb(lang))
        return
    status = await message.reply(t(lang, "processing"))
    try:
        if kind == "audio":
            result = await ai.parse_audio(payload, mime, user.currency)  # type: ignore[arg-type]
        else:
            result = await ai.parse_text(payload, user.currency)  # type: ignore[arg-type]
            result.transcript = ""  # user already sees their own text
    except AIError:
        await status.edit_text(t(lang, "ai_error"))
        return
    await _handle_parsed(message, status, user, result)


@router.message(F.voice | F.audio)
async def on_voice(message: Message, bot: Bot) -> None:
    media = message.voice or message.audio
    if media.file_size and media.file_size > get_settings().max_audio_mb * 1024 * 1024:
        return
    buf = await bot.download(media)
    await _parse_and_reply(message, "audio", buf.read(), media.mime_type or "audio/ogg")


@router.message(F.text & ~F.text.startswith("/"))
async def on_text(message: Message) -> None:
    await _parse_and_reply(message, "text", message.text[:1000])


# ------------------------------------------------------------- callbacks ----
@router.callback_query(F.data.startswith("tx:"))
async def cb_tx(cb: CallbackQuery) -> None:
    _, action, key = cb.data.split(":", 2)
    entry = _drafts.get(key)
    user = await _get_user(cb)
    lang = user.language
    if entry is None or entry[1] != cb.from_user.id:
        await cb.answer(t(lang, "expired"), show_alert=True)
        if cb.message:
            await cb.message.edit_reply_markup(reply_markup=None)
        return
    _drafts.pop(key, None)
    text = cb.message.html_text if cb.message else ""
    body = text.rsplit("\n\n", 1)[0]
    if action == "save":
        async with get_sessionmaker()() as session:
            tx = await ledger.create_tx(session, user, entry[2])
        sync.schedule_push(tx.id)
        await cb.answer(t(lang, "saved", id=tx.id))
        if cb.message:
            await cb.message.edit_text(body + "\n\n" + t(lang, "saved", id=tx.id))
    else:
        await cb.answer(t(lang, "cancelled"))
        if cb.message:
            await cb.message.edit_text(body + "\n\n" + t(lang, "cancelled"))
