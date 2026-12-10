from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import case, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Transaction, User
from ..schemas import CurrencyTotals, Summary, TransactionCreate, TransactionUpdate
from ..timeutil import now_local, to_local_naive

LANG_MAP = {"uz": "uz", "ru": "ru", "en": "en"}


# ---------------------------------------------------------------- users ----
async def upsert_user(session: AsyncSession, tg_user: dict) -> User:
    user = await session.get(User, tg_user["id"])
    changed = False
    if user is None:
        lang_code = str(tg_user.get("language_code") or "uz")[:2].lower()
        user = User(
            id=tg_user["id"],
            language=LANG_MAP.get(lang_code, "uz"),
            currency="UZS",
            auto_save=False,
            onboarded=False,
        )
        session.add(user)
        changed = True
    for field in ("first_name", "last_name", "username"):
        value = tg_user.get(field)
        if value and getattr(user, field) != value:
            setattr(user, field, value)
            changed = True
    if changed:
        await session.commit()
    return user


# --------------------------------------------------------- transactions ----
async def create_tx(session: AsyncSession, user: User, data: TransactionCreate) -> Transaction:
    tx = Transaction(
        user_id=user.id,
        type=data.type,
        amount=Decimal(str(round(data.amount, 2))),
        currency=data.currency,
        category=data.category,
        description=data.description,
        occurred_at=to_local_naive(data.occurred_at),
        source=data.source,
        synced=False,
    )
    session.add(tx)
    await session.commit()
    await session.refresh(tx)
    return tx


async def get_tx(session: AsyncSession, user: User, tx_id: int) -> Transaction | None:
    tx = await session.get(Transaction, tx_id)
    return tx if tx is not None and tx.user_id == user.id else None


async def list_tx(
    session: AsyncSession, user: User, limit: int = 20, offset: int = 0, tx_type: str | None = None
) -> tuple[list[Transaction], int]:
    cond = [Transaction.user_id == user.id]
    if tx_type in ("kirim", "chiqim"):
        cond.append(Transaction.type == tx_type)
    total = await session.scalar(select(func.count()).select_from(Transaction).where(*cond)) or 0
    rows = await session.scalars(
        select(Transaction).where(*cond).order_by(Transaction.occurred_at.desc(), Transaction.id.desc()).limit(limit).offset(offset)
    )
    return list(rows), int(total)


async def update_tx(session: AsyncSession, tx: Transaction, data: TransactionUpdate) -> Transaction:
    patch = data.model_dump(exclude_unset=True)
    for key, value in patch.items():
        if value is None:
            continue
        if key == "amount":
            value = Decimal(str(round(value, 2)))
        elif key == "occurred_at":
            value = to_local_naive(value)
        setattr(tx, key, value)
    tx.synced = False
    await session.commit()
    await session.refresh(tx)
    return tx


async def delete_tx(session: AsyncSession, tx: Transaction) -> None:
    await session.execute(delete(Transaction).where(Transaction.id == tx.id))
    await session.commit()


def month_start(now: datetime | None = None) -> datetime:
    now = now or now_local()
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


async def summary(session: AsyncSession, user: User, now: datetime | None = None) -> Summary:
    start = month_start(now)
    in_month = case((Transaction.occurred_at >= start, Transaction.amount), else_=0)
    rows = await session.execute(
        select(Transaction.currency, Transaction.type, func.sum(Transaction.amount), func.sum(in_month))
        .where(Transaction.user_id == user.id)
        .group_by(Transaction.currency, Transaction.type)
    )
    by_currency: dict[str, CurrencyTotals] = {}
    for currency, tx_type, total, month in rows:
        t = by_currency.setdefault(currency, CurrencyTotals())
        total, month = float(total or 0), float(month or 0)
        if tx_type == "kirim":
            t.total_income += total
            t.month_income += month
        else:
            t.total_expense += total
            t.month_expense += month
    for t in by_currency.values():
        t.balance = round(t.total_income - t.total_expense, 2)
    main = by_currency.get(user.currency, CurrencyTotals())
    return Summary(
        currency=user.currency,  # type: ignore[arg-type]
        balance=main.balance,
        month_income=round(main.month_income, 2),
        month_expense=round(main.month_expense, 2),
        by_currency=by_currency,
    )
