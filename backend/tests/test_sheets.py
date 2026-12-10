from datetime import datetime
from decimal import Decimal

from app.config import get_settings
from app.models import Transaction, User
from app.services.sheets import HEADERS, SheetsService, extract_sheet_id, report_values, set_sheets, tx_to_row

from .conftest import ALICE, auth, drain

SHEET = "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"


def test_extract_sheet_id():
    assert extract_sheet_id(f"https://docs.google.com/spreadsheets/d/{SHEET}/edit#gid=0") == SHEET
    assert extract_sheet_id(SHEET) == SHEET
    assert extract_sheet_id("https://example.com") is None
    assert extract_sheet_id("") is None


def test_row_format():
    user = User(id=1, first_name="Ali", username="ali")
    tx = Transaction(id=7, type="chiqim", amount=Decimal("45000.00"), currency="UZS", category="food",
                     description="=HACK()", occurred_at=datetime(2026, 12, 8, 9, 5), source="voice")
    row = tx_to_row(tx, user)
    assert row == [7, "2026-12-08 09:05", "Ali (@ali)", "Chiqim", "Oziq-ovqat", 45000, "UZS", "=HACK()", "Ovoz"]
    assert len(row) == len(HEADERS)


def test_report_formulas():
    rows = report_values()
    flat = {r[0]: r for r in rows}
    assert flat["Jami kirim"][1] == "=SUMIFS('Tranzaksiyalar'!F:F,'Tranzaksiyalar'!D:D,\"Kirim\",'Tranzaksiyalar'!G:G,\"UZS\")"
    assert flat["Jami chiqim"][2].endswith('"Chiqim",\'Tranzaksiyalar\'!G:G,"USD")')
    assert flat["Sof qoldiq"][1:3] == ["=B4-B5", "=C4-C5"]
    assert rows[3][0] == "Jami kirim" and rows[4][0] == "Jami chiqim"  # B4/B5 references stay valid
    assert '"Oziq-ovqat"' in flat["Oziq-ovqat"][2]


# ------------------------------------------- row ops on a fake worksheet ----
class FakeWS:
    def __init__(self):
        self.rows: list[list] = [HEADERS[:]]

    def col_values(self, col):
        return [str(r[col - 1]) for r in self.rows]

    def update(self, values, range_name, value_input_option):
        assert value_input_option == "RAW"
        idx = int(range_name.split(":")[0][1:])
        self.rows[idx - 1] = values[0]

    def append_row(self, row, value_input_option, table_range):
        assert value_input_option == "RAW"  # formula-injection safe
        self.rows.append(row)

    def append_rows(self, rows, value_input_option, table_range):
        self.rows.extend(rows)

    def delete_rows(self, idx):
        del self.rows[idx - 1]


class FakeSheets(SheetsService):
    def __init__(self):
        super().__init__(get_settings())
        self.ws = FakeWS()
        self.structured: list[str] = []

    @property
    def enabled(self):
        return True

    @property
    def service_account_email(self):
        return "bot@project.iam.gserviceaccount.com"

    def ensure_structure(self, sheet_id, force=False):
        self.structured.append(sheet_id)

    def _ws(self, sheet_id):
        return self.ws


def test_upsert_update_delete_logic():
    s = FakeSheets()
    s.upsert(SHEET, [1, "d", "u", "Kirim", "Savdo", 100, "UZS", "", "App"])
    s.upsert(SHEET, [2, "d", "u", "Chiqim", "Boshqa", 5, "UZS", "", "App"])
    s.upsert(SHEET, [1, "d", "u", "Kirim", "Savdo", 200, "UZS", "", "App"])  # update in place
    assert [r[0] for r in s.ws.rows[1:]] == [1, 2] and s.ws.rows[1][5] == 200
    s.delete(SHEET, 1)
    assert [r[0] for r in s.ws.rows[1:]] == [2]
    added = s.bulk_append_missing(SHEET, [[2, "x"], [3, "y"]])
    assert added == 1 and [r[0] for r in s.ws.rows[1:]] == [2, 3]


def test_api_sheet_connect_and_sync(client):
    fake = FakeSheets()
    set_sheets(fake)
    h = auth()
    client.post("/api/transactions", headers=h, json={"type": "kirim", "amount": 1000})
    drain(client)
    assert len(fake.ws.rows) == 1  # no sheet connected yet -> nothing written

    assert client.post("/api/sheets/connect", headers=h, json={"url": "https://example.com/nope"}).status_code == 400
    r = client.post("/api/sheets/connect", headers=h, json={"url": f"https://docs.google.com/spreadsheets/d/{SHEET}/edit"})
    assert r.status_code == 200, r.text
    assert r.json()["exported"] == 1 and r.json()["user"]["sheet_id"] == SHEET
    assert fake.structured == [SHEET]

    tx = client.post("/api/transactions", headers=h, json={"type": "chiqim", "amount": 45000, "category": "food", "description": "Tushlik"}).json()
    drain(client)
    assert fake.ws.rows[-1][0] == tx["id"] and fake.ws.rows[-1][4] == "Oziq-ovqat"
    assert client.get("/api/transactions", headers=h).json()["items"][0]["synced"] is True

    client.patch(f"/api/transactions/{tx['id']}", headers=h, json={"amount": 50000})
    drain(client)
    assert fake.ws.rows[-1][5] == 50000 and len(fake.ws.rows) == 3

    client.delete(f"/api/transactions/{tx['id']}", headers=h)
    drain(client)
    assert len(fake.ws.rows) == 2

    me = client.get("/api/me", headers=h).json()
    assert me["sheet_url"].endswith(f"{SHEET}/edit") and me["service_account_email"]
    assert client.post("/api/sheets/sync", headers=h).json()["exported"] == 0  # nothing missing
    assert client.delete("/api/sheets", headers=h).json()["sheet_id"] is None


def test_shared_sheet_fallback(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_SHEET_ID", SHEET)
    get_settings.cache_clear()
    fake = FakeSheets()
    set_sheets(fake)
    client.post("/api/transactions", headers=auth(ALICE), json={"type": "kirim", "amount": 7})
    drain(client)
    assert fake.ws.rows[-1][5] == 7 and fake.ws.rows[-1][2] == "Ali Valiyev (@ali)"
