from datetime import datetime

from app.services.ledger import month_start
from app.timeutil import now_local

from .conftest import ALICE, BOB, auth


def test_profile_onboarding_flow(client):
    me = client.get("/api/me", headers=auth()).json()
    assert me["language"] == "ru"  # from Telegram language_code
    assert me["onboarded"] is False
    assert me["currency"] == "UZS"
    assert me["ai_enabled"] is False

    r = client.patch("/api/me", headers=auth(), json={"language": "uz", "onboarded": True, "currency": "USD"})
    assert r.status_code == 200
    assert r.json()["language"] == "uz" and r.json()["onboarded"] and r.json()["currency"] == "USD"
    assert client.patch("/api/me", headers=auth(), json={"language": "de"}).status_code == 422


def test_crud_and_summary(client):
    now = now_local()
    h = auth()
    r = client.post("/api/transactions", headers=h, json={"type": "kirim", "amount": 2_500_000, "category": "sales", "description": "Mijoz"})
    assert r.status_code == 201, r.text
    income = r.json()
    assert income["source"] == "app" and income["currency"] == "UZS" and income["amount"] == 2_500_000

    r = client.post("/api/transactions", headers=h, json={"type": "chiqim", "amount": 45000, "category": "food", "description": " Tushlik "})
    lunch = r.json()
    assert lunch["description"] == "Tushlik"

    # previous month expense: affects balance but not the monthly numbers
    old = month_start(now).replace(year=now.year - 1)
    client.post("/api/transactions", headers=h, json={"type": "chiqim", "amount": 100000, "occurred_at": old.isoformat()})
    # USD is tracked separately
    client.post("/api/transactions", headers=h, json={"type": "kirim", "amount": 50.5, "currency": "USD"})

    s = client.get("/api/summary", headers=h).json()
    assert s["currency"] == "UZS"
    assert s["balance"] == 2_500_000 - 45000 - 100000
    assert s["month_income"] == 2_500_000
    assert s["month_expense"] == 45000
    assert s["by_currency"]["USD"]["balance"] == 50.5

    lst = client.get("/api/transactions?limit=10", headers=h).json()
    assert lst["total"] == 4
    assert lst["items"][-1]["amount"] == 100000  # oldest last

    only_income = client.get("/api/transactions?type=kirim", headers=h).json()
    assert only_income["total"] == 2

    r = client.patch(f"/api/transactions/{lunch['id']}", headers=h, json={"amount": 50000, "category": "transport"})
    assert r.status_code == 200
    assert r.json()["amount"] == 50000 and r.json()["category"] == "transport"

    assert client.delete(f"/api/transactions/{lunch['id']}", headers=h).status_code == 204
    assert client.delete(f"/api/transactions/{lunch['id']}", headers=h).status_code == 404
    assert client.get("/api/summary", headers=h).json()["month_expense"] == 0


def test_validation(client):
    h = auth()
    assert client.post("/api/transactions", headers=h, json={"type": "kirim", "amount": -5}).status_code == 422
    assert client.post("/api/transactions", headers=h, json={"type": "foo", "amount": 5}).status_code == 422
    assert client.post("/api/transactions", headers=h, json={"type": "kirim", "amount": 5, "category": "x"}).status_code == 422


def test_users_are_isolated(client):
    tx = client.post("/api/transactions", headers=auth(ALICE), json={"type": "kirim", "amount": 1000}).json()
    assert client.get("/api/transactions", headers=auth(BOB)).json()["total"] == 0
    assert client.patch(f"/api/transactions/{tx['id']}", headers=auth(BOB), json={"amount": 1}).status_code == 404
    assert client.delete(f"/api/transactions/{tx['id']}", headers=auth(BOB)).status_code == 404


def test_timezone_aware_dates_are_converted(client):
    r = client.post(
        "/api/transactions", headers=auth(),
        json={"type": "chiqim", "amount": 10, "occurred_at": "2026-12-01T05:00:00+00:00"},
    )
    assert datetime.fromisoformat(r.json()["occurred_at"]) == datetime(2026, 12, 1, 10, 0)  # UTC+5
