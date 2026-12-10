from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

TxType = Literal["kirim", "chiqim"]
Currency = Literal["UZS", "USD"]
Category = Literal["food", "transport", "salary", "sales", "other"]
Source = Literal["voice", "app", "bot"]
Language = Literal["uz", "ru", "en"]

CATEGORIES: tuple[str, ...] = ("food", "transport", "salary", "sales", "other")

# Canonical (Uzbek) labels used in Google Sheets and SUMIFS formulas.
CATEGORY_LABELS_UZ = {
    "food": "Oziq-ovqat",
    "transport": "Transport",
    "salary": "Maosh",
    "sales": "Savdo",
    "other": "Boshqa",
}
TYPE_LABELS_UZ = {"kirim": "Kirim", "chiqim": "Chiqim"}
SOURCE_LABELS_UZ = {"voice": "Ovoz", "app": "App", "bot": "Bot"}


class TransactionBase(BaseModel):
    type: TxType
    amount: float = Field(gt=0, le=1e15)
    currency: Currency = "UZS"
    category: Category = "other"
    description: str = Field(default="", max_length=255)
    occurred_at: datetime | None = None

    @field_validator("description", mode="before")
    @classmethod
    def _strip(cls, v: object) -> object:
        return v.strip() if isinstance(v, str) else (v or "")


class TransactionCreate(TransactionBase):
    source: Source = "app"


class TransactionUpdate(BaseModel):
    type: TxType | None = None
    amount: float | None = Field(default=None, gt=0, le=1e15)
    currency: Currency | None = None
    category: Category | None = None
    description: str | None = Field(default=None, max_length=255)
    occurred_at: datetime | None = None


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: TxType
    amount: float
    currency: Currency
    category: Category
    description: str
    occurred_at: datetime
    source: Source
    synced: bool


class TransactionList(BaseModel):
    items: list[TransactionOut]
    total: int


class CurrencyTotals(BaseModel):
    balance: float = 0
    month_income: float = 0
    month_expense: float = 0
    total_income: float = 0
    total_expense: float = 0


class Summary(BaseModel):
    currency: Currency
    balance: float
    month_income: float
    month_expense: float
    by_currency: dict[str, CurrencyTotals]


class ParseResult(BaseModel):
    """Normalized output of the AI pipeline."""

    transcript: str = ""
    is_transaction: bool = False
    type: TxType = "chiqim"
    amount: float = 0
    currency: Currency = "UZS"
    category: Category = "other"
    description: str = ""
    occurred_at: datetime | None = None


class ParseResponse(BaseModel):
    transcript: str
    draft: TransactionCreate | None = None
    saved: TransactionOut | None = None


class TextParseIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class UserOut(BaseModel):
    id: int
    first_name: str | None
    username: str | None
    language: Language
    currency: Currency
    auto_save: bool
    onboarded: bool
    sheet_id: str | None
    sheet_url: str | None
    shared_sheet_url: str | None
    sheets_enabled: bool
    service_account_email: str | None
    ai_enabled: bool


class UserUpdate(BaseModel):
    language: Language | None = None
    currency: Currency | None = None
    auto_save: bool | None = None
    onboarded: bool | None = None


class SheetConnectIn(BaseModel):
    url: str = Field(min_length=10, max_length=500)
