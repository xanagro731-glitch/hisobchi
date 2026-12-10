import io
from datetime import datetime

from app.schemas import ParseResult
from app.services.ai import build_instructions, normalize_result, set_ai

from .conftest import auth, drain

NOW = datetime(2026, 12, 8, 9, 30)


# ------------------------------------------------------------ normalize ----
def test_normalize_basic():
    r = normalize_result(
        {"transcript": "Bugun tushlikka 45 ming so'm sarfladim", "is_transaction": True, "type": "chiqim",
         "amount": 45000, "currency": "UZS", "category": "food", "description": "Tushlik", "date": None},
        "UZS", NOW,
    )
    assert (r.type, r.amount, r.currency, r.category, r.is_transaction) == ("chiqim", 45000, "UZS", "food", True)
    assert r.occurred_at == NOW  # no date said -> now


def test_normalize_amount_strings_and_bad_values():
    assert normalize_result({"amount": "2 500 000"}, now=NOW).amount == 2_500_000
    assert normalize_result({"amount": "2,5mln"}, now=NOW).amount == 2_500_000
    assert normalize_result({"amount": "120k"}, now=NOW).amount == 120_000
    assert normalize_result({"amount": "1,000,000"}, now=NOW).amount == 1_000_000
    assert normalize_result({"amount": -300}, now=NOW).amount == 300
    r = normalize_result({"amount": 10, "type": "??", "category": "cars", "currency": "EUR"}, "USD", NOW)
    assert (r.type, r.category, r.currency) == ("chiqim", "other", "USD")


def test_normalize_not_transaction_when_zero():
    assert normalize_result({"amount": 0, "is_transaction": True}, now=NOW).is_transaction is False
    assert normalize_result({"amount": 5, "is_transaction": False}, now=NOW).is_transaction is False


def test_normalize_dates():
    assert normalize_result({"amount": 1, "date": "2026-12-07T13:00:00"}, now=NOW).occurred_at == datetime(2026, 12, 7, 13)
    # hallucinated future / ancient dates fall back to now
    assert normalize_result({"amount": 1, "date": "2030-01-01T00:00:00"}, now=NOW).occurred_at == NOW
    assert normalize_result({"amount": 1, "date": "1999-01-01"}, now=NOW).occurred_at == NOW
    assert normalize_result({"amount": 1, "date": "kecha"}, now=NOW).occurred_at == NOW


def test_instructions_contain_context():
    text = build_instructions(NOW, "USD")
    assert "2026-12-08 09:30" in text and "Tuesday" in text and "USD" in text
    assert "ikki yarim million" in text


# ------------------------------------------------------- API with fake AI ---
class FakeAI:
    def __init__(self, raw: dict):
        self.raw = raw
        self.calls: list = []

    async def parse_audio(self, audio: bytes, mime: str, default_currency: str) -> ParseResult:
        self.calls.append(("audio", mime, len(audio), default_currency))
        return normalize_result(self.raw, default_currency)

    async def parse_text(self, text: str, default_currency: str) -> ParseResult:
        self.calls.append(("text", text, default_currency))
        return normalize_result({**self.raw, "transcript": ""}, default_currency)


LUNCH = {"transcript": "Bugun tushlikka 45 ming so'm sarfladim", "is_transaction": True, "type": "chiqim",
         "amount": 45000, "currency": "UZS", "category": "food", "description": "Tushlik", "date": None}


def test_voice_parse_without_ai_key_returns_503(client):
    files = {"file": ("v.webm", io.BytesIO(b"123"), "audio/webm")}
    assert client.post("/api/voice/parse", headers=auth(), files=files).status_code == 503


def test_voice_parse_returns_draft(client):
    fake = FakeAI(LUNCH)
    set_ai(fake)
    files = {"file": ("voice.wav", io.BytesIO(b"RIFF....WAVE"), "audio/wav")}
    r = client.post("/api/voice/parse", headers=auth(), files=files)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["transcript"].startswith("Bugun")
    assert body["draft"]["amount"] == 45000 and body["draft"]["source"] == "voice"
    assert body["saved"] is None
    assert fake.calls[0][:2] == ("audio", "audio/wav")
    assert client.get("/api/transactions", headers=auth()).json()["total"] == 0  # needs confirmation

    # confirm -> save
    r = client.post("/api/transactions", headers=auth(), json=body["draft"])
    assert r.status_code == 201 and r.json()["source"] == "voice"


def test_voice_parse_auto_save(client):
    set_ai(FakeAI(LUNCH))
    client.patch("/api/me", headers=auth(), json={"auto_save": True})
    files = {"file": ("voice.ogg", io.BytesIO(b"OggS"), "audio/ogg")}
    body = client.post("/api/voice/parse", headers=auth(), files=files).json()
    assert body["saved"]["id"] > 0
    drain(client)
    assert client.get("/api/summary", headers=auth()).json()["month_expense"] == 45000


def test_voice_parse_not_a_transaction(client):
    set_ai(FakeAI({"transcript": "Salom, qalaysan?", "is_transaction": False, "amount": 0}))
    files = {"file": ("voice.ogg", io.BytesIO(b"OggS"), "audio/ogg")}
    body = client.post("/api/voice/parse", headers=auth(), files=files).json()
    assert body["draft"] is None and body["transcript"] == "Salom, qalaysan?"


def test_voice_parse_rejects_empty_audio(client):
    set_ai(FakeAI(LUNCH))
    files = {"file": ("voice.ogg", io.BytesIO(b""), "audio/ogg")}
    assert client.post("/api/voice/parse", headers=auth(), files=files).status_code == 400


def test_text_parse(client):
    fake = FakeAI({**LUNCH, "type": "kirim", "amount": 2_000_000, "category": "sales", "description": "Mijoz"})
    set_ai(fake)
    body = client.post("/api/parse/text", headers=auth(), json={"text": "Mijozdan 2 million kirim"}).json()
    assert body["transcript"] == "Mijozdan 2 million kirim"
    assert body["draft"]["type"] == "kirim" and body["draft"]["source"] == "app"
