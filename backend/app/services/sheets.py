"""Google Sheets export (gspread, service account).

Layout:
  Sheet 1 "Tranzaksiyalar": ID | Sana va Vaqt | Foydalanuvchi | Turi | Kategoriya | Summa | Valyuta | Izoh | Manba
  Sheet 2 "Hisobot":        SUMIFS formulas - total income / expense / net per currency + per category
"""
from __future__ import annotations

import json
import logging
import re
import threading
from typing import Any

from pathlib import Path

from ..config import BACKEND_DIR, Settings, get_settings
from ..models import Transaction, User
from ..schemas import CATEGORIES, CATEGORY_LABELS_UZ, SOURCE_LABELS_UZ, TYPE_LABELS_UZ

log = logging.getLogger(__name__)

TX_SHEET = "Tranzaksiyalar"
REPORT_SHEET = "Hisobot"
HEADERS = ["ID", "Sana va Vaqt", "Foydalanuvchi", "Turi (Kirim/Chiqim)", "Kategoriya", "Summa", "Valyuta", "Izoh", "Manba"]
SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

_SHEET_ID_RE = re.compile(r"/spreadsheets/d/([a-zA-Z0-9-_]+)")


class SheetsError(Exception):
    pass


def extract_sheet_id(value: str) -> str | None:
    value = (value or "").strip()
    if not value:
        return None
    m = _SHEET_ID_RE.search(value)
    if m:
        return m.group(1)
    if re.fullmatch(r"[a-zA-Z0-9-_]{20,}", value):
        return value
    return None


def sheet_url(sheet_id: str | None) -> str | None:
    return f"https://docs.google.com/spreadsheets/d/{sheet_id}/edit" if sheet_id else None


def tx_to_row(tx: Transaction, user: User) -> list[Any]:
    amount = float(tx.amount)
    return [
        tx.id,
        tx.occurred_at.strftime("%Y-%m-%d %H:%M"),
        user.display_name,
        TYPE_LABELS_UZ.get(tx.type, tx.type),
        CATEGORY_LABELS_UZ.get(tx.category, tx.category),
        int(amount) if amount.is_integer() else amount,
        tx.currency,
        tx.description,
        SOURCE_LABELS_UZ.get(tx.source, tx.source),
    ]


def report_values() -> list[list[Any]]:
    t = f"'{TX_SHEET}'"

    def sumifs(type_label: str, currency: str, category: str | None = None) -> str:
        crit = f'{t}!D:D,"{type_label}",{t}!G:G,"{currency}"'
        if category:
            crit += f',{t}!E:E,"{category}"'
        return f"=SUMIFS({t}!F:F,{crit})"

    rows: list[list[Any]] = [
        ["Hisobot (avtomatik)", "", "", "", ""],
        ["", "", "", "", ""],
        ["Ko'rsatkich", "UZS", "USD", "", ""],
        ["Jami kirim", sumifs("Kirim", "UZS"), sumifs("Kirim", "USD"), "", ""],
        ["Jami chiqim", sumifs("Chiqim", "UZS"), sumifs("Chiqim", "USD"), "", ""],
        ["Sof qoldiq", "=B4-B5", "=C4-C5", "", ""],
        ["Tranzaksiyalar soni", f"=MAX(0,COUNTA({t}!A:A)-1)", "", "", ""],
        ["", "", "", "", ""],
        ["Kategoriya", "Kirim (UZS)", "Chiqim (UZS)", "Kirim (USD)", "Chiqim (USD)"],
    ]
    for key in CATEGORIES:
        label = CATEGORY_LABELS_UZ[key]
        rows.append([
            label,
            sumifs("Kirim", "UZS", label),
            sumifs("Chiqim", "UZS", label),
            sumifs("Kirim", "USD", label),
            sumifs("Chiqim", "USD", label),
        ])
    return rows


class SheetsService:
    def __init__(self, settings: Settings):
        self._settings = settings
        self._client = None
        self._lock = threading.Lock()
        self._sa_email: str | None = None
        self._prepared: set[str] = set()

    # ---- credentials -------------------------------------------------------
    def _credentials_info(self) -> dict | None:
        s = self._settings
        if s.google_service_account_json:
            try:
                return json.loads(s.google_service_account_json)
            except json.JSONDecodeError:
                log.error("GOOGLE_SERVICE_ACCOUNT_JSON is not valid JSON")
                return None
        if s.google_service_account_file:
            p = Path(s.google_service_account_file)
            if not p.is_file():
                p = BACKEND_DIR / s.google_service_account_file
            try:
                with open(p, encoding="utf-8") as f:
                    return json.load(f)
            except OSError:
                log.error("Service account file not found: %s", s.google_service_account_file)
                return None
        return None

    @property
    def enabled(self) -> bool:
        return self._credentials_info() is not None

    @property
    def service_account_email(self) -> str | None:
        if self._sa_email is None:
            info = self._credentials_info()
            self._sa_email = info.get("client_email") if info else None
        return self._sa_email

    @property
    def shared_sheet_id(self) -> str | None:
        return extract_sheet_id(self._settings.google_sheet_id)

    def target_sheet_id(self, user: User) -> str | None:
        return user.sheet_id or self.shared_sheet_id

    def _gc(self):
        import gspread

        with self._lock:
            if self._client is None:
                info = self._credentials_info()
                if not info:
                    raise SheetsError("Google service account is not configured")
                self._client = gspread.service_account_from_dict(info, scopes=SCOPES)
            return self._client

    # ---- structure ---------------------------------------------------------
    def ensure_structure(self, sheet_id: str, force: bool = False) -> None:
        """Create/repair 'Tranzaksiyalar' + 'Hisobot' sheets. Blocking."""
        if sheet_id in self._prepared and not force:
            return
        import gspread

        try:
            sh = self._gc().open_by_key(sheet_id)
        except gspread.exceptions.APIError as exc:
            raise SheetsError(f"Jadvalga kirish imkoni yo'q: {exc}") from exc
        except gspread.exceptions.SpreadsheetNotFound as exc:
            raise SheetsError("Jadval topilmadi yoki service account'ga ruxsat berilmagan") from exc

        titles = [ws.title for ws in sh.worksheets()]
        if TX_SHEET in titles:
            ws = sh.worksheet(TX_SHEET)
        else:
            first = sh.get_worksheet(0)
            if first is not None and not any(first.row_values(1)) and first.title != REPORT_SHEET:
                first.update_title(TX_SHEET)
                ws = first
            else:
                ws = sh.add_worksheet(TX_SHEET, rows=1000, cols=len(HEADERS), index=0)

        if ws.row_values(1) != HEADERS:
            ws.update(values=[HEADERS], range_name="A1:I1", value_input_option="RAW")
            try:
                ws.format("A1:I1", {"textFormat": {"bold": True}, "backgroundColor": {"red": 0.86, "green": 0.96, "blue": 0.89}})
                ws.freeze(rows=1)
            except Exception:  # cosmetic only
                log.debug("Header formatting failed", exc_info=True)

        titles = [w.title for w in sh.worksheets()]
        report = sh.worksheet(REPORT_SHEET) if REPORT_SHEET in titles else sh.add_worksheet(REPORT_SHEET, rows=40, cols=6, index=1)
        values = report_values()
        report.update(values=values, range_name=f"A1:E{len(values)}", value_input_option="USER_ENTERED")
        try:
            report.format("A1", {"textFormat": {"bold": True, "fontSize": 14}})
            report.format("A3:E3", {"textFormat": {"bold": True}})
            report.format("A9:E9", {"textFormat": {"bold": True}})
            report.format("B4:E15", {"numberFormat": {"type": "NUMBER", "pattern": "#,##0.##"}})
        except Exception:
            log.debug("Report formatting failed", exc_info=True)
        self._prepared.add(sheet_id)

    def _ws(self, sheet_id: str):
        self.ensure_structure(sheet_id)
        return self._gc().open_by_key(sheet_id).worksheet(TX_SHEET)

    @staticmethod
    def _row_index(ws, tx_id: int) -> int | None:
        ids = ws.col_values(1)
        target = str(tx_id)
        for i, v in enumerate(ids, start=1):
            if i > 1 and str(v).strip() == target:
                return i
        return None

    # ---- row operations (blocking; call via asyncio.to_thread) -------------
    def upsert(self, sheet_id: str, row: list[Any]) -> None:
        ws = self._ws(sheet_id)
        idx = self._row_index(ws, int(row[0]))
        if idx:
            ws.update(values=[row], range_name=f"A{idx}:I{idx}", value_input_option="RAW")
        else:
            # RAW prevents formula injection from user-provided descriptions.
            ws.append_row(row, value_input_option="RAW", table_range="A1")

    def bulk_append_missing(self, sheet_id: str, rows: list[list[Any]]) -> int:
        ws = self._ws(sheet_id)
        existing = {str(v).strip() for v in ws.col_values(1)[1:]}
        new_rows = [r for r in rows if str(r[0]) not in existing]
        if new_rows:
            ws.append_rows(new_rows, value_input_option="RAW", table_range="A1")
        return len(new_rows)

    def delete(self, sheet_id: str, tx_id: int) -> None:
        ws = self._ws(sheet_id)
        idx = self._row_index(ws, tx_id)
        if idx:
            ws.delete_rows(idx)


_service: SheetsService | None = None


def get_sheets() -> SheetsService:
    global _service
    if _service is None:
        _service = SheetsService(get_settings())
    return _service


def set_sheets(service: SheetsService | None) -> None:
    """Override the service (used by tests)."""
    global _service
    _service = service
