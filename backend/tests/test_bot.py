import base64
import json
from datetime import datetime

from app.bot.handlers import _draft_text, _webapp_url
from app.bot.texts import TEXTS, fmt_money
from app.schemas import TransactionCreate


def test_texts_have_same_keys():
    assert set(TEXTS["uz"]) == set(TEXTS["ru"]) == set(TEXTS["en"])


def test_fmt_money():
    assert fmt_money(2_500_000, "UZS") == "2 500 000 so'm"
    assert fmt_money(2_500_000, "UZS", "ru") == "2 500 000 сум"
    assert fmt_money(12.5, "USD") == "$12.50"
    assert fmt_money(1200, "USD") == "$1,200"


def test_draft_text_and_edit_link():
    d = TransactionCreate(type="chiqim", amount=45000, category="food", description="<b>x</b>",
                          occurred_at=datetime(2026, 12, 8, 13, 0), source="bot")
    text = _draft_text("uz", d)
    assert "Chiqim" in text and "45 000 so'm" in text and "Oziq-ovqat" in text and "&lt;b&gt;" in text

    url = _webapp_url(d)
    assert url.startswith("https://example.test/app?draft=")
    b64 = url.split("draft=")[1]
    payload = json.loads(base64.urlsafe_b64decode(b64 + "=" * (-len(b64) % 4)))
    assert payload["amount"] == 45000 and payload["source"] == "bot"
