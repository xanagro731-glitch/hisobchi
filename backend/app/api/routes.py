from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..db import get_session
from ..models import User
from ..schemas import (
    ParseResponse,
    ParseResult,
    SheetConnectIn,
    Summary,
    TextParseIn,
    TransactionCreate,
    TransactionList,
    TransactionOut,
    TransactionUpdate,
    UserOut,
    UserUpdate,
)
from ..services import ledger, sync
from ..services.ai import AIError, AIUnavailable, ai_enabled, get_ai
from ..services.sheets import SheetsError, extract_sheet_id, get_sheets, sheet_url
from .deps import current_user

router = APIRouter()


def user_out(user: User) -> UserOut:
    sheets = get_sheets()
    return UserOut(
        id=user.id,
        first_name=user.first_name,
        username=user.username,
        language=user.language,  # type: ignore[arg-type]
        currency=user.currency,  # type: ignore[arg-type]
        auto_save=user.auto_save,
        onboarded=user.onboarded,
        sheet_id=user.sheet_id,
        sheet_url=sheet_url(user.sheet_id),
        shared_sheet_url=sheet_url(sheets.shared_sheet_id) if sheets.enabled else None,
        sheets_enabled=sheets.enabled,
        service_account_email=sheets.service_account_email,
        ai_enabled=ai_enabled(),
    )


# ------------------------------------------------------------------ meta ----
@router.get("/health")
async def health() -> dict:
    return {"ok": True, "ai": ai_enabled(), "sheets": get_sheets().enabled, "provider": get_settings().ai_provider}


# --------------------------------------------------------------- profile ----
@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(current_user)) -> UserOut:
    return user_out(user)


@router.patch("/me", response_model=UserOut)
async def update_me(body: UserUpdate, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)) -> UserOut:
    for key, value in body.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(user, key, value)
    await session.commit()
    return user_out(user)


# ---------------------------------------------------------------- sheets ----
@router.post("/sheets/connect")
async def sheets_connect(body: SheetConnectIn, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)) -> dict:
    sheets = get_sheets()
    if not sheets.enabled:
        raise HTTPException(503, "Google Sheets is not configured on the server")
    sheet_id = extract_sheet_id(body.url)
    if not sheet_id:
        raise HTTPException(400, "Invalid Google Sheets link")
    try:
        await asyncio.to_thread(sheets.ensure_structure, sheet_id, True)
    except SheetsError as exc:
        raise HTTPException(400, str(exc)) from exc
    user.sheet_id = sheet_id
    await session.commit()
    exported = await sync.export_all(user.id)
    return {"user": user_out(user), "exported": exported}


@router.delete("/sheets", response_model=UserOut)
async def sheets_disconnect(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)) -> UserOut:
    user.sheet_id = None
    await session.commit()
    return user_out(user)


@router.post("/sheets/sync")
async def sheets_sync(user: User = Depends(current_user)) -> dict:
    sheets = get_sheets()
    if not sheets.enabled or not sheets.target_sheet_id(user):
        raise HTTPException(400, "No Google Sheet connected")
    try:
        exported = await sync.export_all(user.id)
    except Exception as exc:
        raise HTTPException(502, f"Google Sheets error: {exc}") from exc
    return {"exported": exported}


# ---------------------------------------------------------- transactions ----
@router.get("/summary", response_model=Summary)
async def get_summary(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)) -> Summary:
    return await ledger.summary(session, user)


@router.get("/transactions", response_model=TransactionList)
async def list_transactions(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    type: str | None = Query(None, pattern="^(kirim|chiqim)$"),
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> TransactionList:
    items, total = await ledger.list_tx(session, user, limit, offset, type)
    return TransactionList(items=[TransactionOut.model_validate(t) for t in items], total=total)


@router.post("/transactions", response_model=TransactionOut, status_code=201)
async def create_transaction(body: TransactionCreate, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)) -> TransactionOut:
    tx = await ledger.create_tx(session, user, body)
    sync.schedule_push(tx.id)
    return TransactionOut.model_validate(tx)


@router.patch("/transactions/{tx_id}", response_model=TransactionOut)
async def update_transaction(
    tx_id: int, body: TransactionUpdate, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)
) -> TransactionOut:
    tx = await ledger.get_tx(session, user, tx_id)
    if tx is None:
        raise HTTPException(404, "Transaction not found")
    tx = await ledger.update_tx(session, tx, body)
    sync.schedule_push(tx.id)
    return TransactionOut.model_validate(tx)


@router.delete("/transactions/{tx_id}", status_code=204)
async def delete_transaction(tx_id: int, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)) -> Response:
    tx = await ledger.get_tx(session, user, tx_id)
    if tx is None:
        raise HTTPException(404, "Transaction not found")
    await ledger.delete_tx(session, tx)
    sync.schedule_remove(user, tx_id)
    return Response(status_code=204)


# ------------------------------------------------------------ AI parsing ----
async def _finish_parse(result: ParseResult, source: str, user: User, session: AsyncSession) -> ParseResponse:
    if not result.is_transaction:
        return ParseResponse(transcript=result.transcript)
    draft = TransactionCreate(
        type=result.type,
        amount=result.amount,
        currency=result.currency,
        category=result.category,
        description=result.description,
        occurred_at=result.occurred_at,
        source=source,  # type: ignore[arg-type]
    )
    saved = None
    if user.auto_save:
        tx = await ledger.create_tx(session, user, draft)
        sync.schedule_push(tx.id)
        saved = TransactionOut.model_validate(tx)
    return ParseResponse(transcript=result.transcript, draft=draft, saved=saved)


async def _run_ai(coro_factory):
    try:
        ai = get_ai()
    except AIUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    try:
        return await coro_factory(ai)
    except AIError as exc:
        raise HTTPException(502, f"AI error: {exc}") from exc


@router.post("/voice/parse", response_model=ParseResponse)
async def voice_parse(
    file: UploadFile = File(...), user: User = Depends(current_user), session: AsyncSession = Depends(get_session)
) -> ParseResponse:
    max_bytes = get_settings().max_audio_mb * 1024 * 1024
    audio = await file.read(max_bytes + 1)
    if not audio:
        raise HTTPException(400, "Empty audio")
    if len(audio) > max_bytes:
        raise HTTPException(413, "Audio is too large")
    mime = file.content_type or "audio/webm"
    result = await _run_ai(lambda ai: ai.parse_audio(audio, mime, user.currency))
    return await _finish_parse(result, "voice", user, session)


@router.post("/parse/text", response_model=ParseResponse)
async def text_parse(body: TextParseIn, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)) -> ParseResponse:
    result = await _run_ai(lambda ai: ai.parse_text(body.text, user.currency))
    if not result.transcript:
        result.transcript = body.text
    return await _finish_parse(result, "app", user, session)
