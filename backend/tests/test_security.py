import time

import pytest

from app.security import InitDataError, validate_init_data

from .conftest import ALICE, TEST_TOKEN, auth, sign_init_data


def test_valid_init_data():
    data = validate_init_data(sign_init_data(ALICE), TEST_TOKEN)
    assert data.user["id"] == ALICE["id"]
    assert data.query_id


def test_signature_field_is_part_of_check_string():
    raw = sign_init_data(ALICE, extra={"signature": "abc", "chat_instance": "-123"})
    assert validate_init_data(raw, TEST_TOKEN).user["id"] == ALICE["id"]


def test_wrong_token_rejected():
    with pytest.raises(InitDataError, match="hash mismatch"):
        validate_init_data(sign_init_data(ALICE, token="999:other"), TEST_TOKEN)


def test_tampered_user_rejected():
    raw = sign_init_data(ALICE).replace("1001", "1002")
    with pytest.raises(InitDataError):
        validate_init_data(raw, TEST_TOKEN)


def test_expired_rejected():
    raw = sign_init_data(ALICE, auth_date=int(time.time()) - 90000)
    with pytest.raises(InitDataError, match="expired"):
        validate_init_data(raw, TEST_TOKEN, max_age=86400)


@pytest.mark.parametrize("raw", ["", "foo", "user=%7B%7D&auth_date=1"])
def test_garbage_rejected(raw):
    with pytest.raises(InitDataError):
        validate_init_data(raw, TEST_TOKEN)


def test_api_requires_init_data(client):
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers={"X-Telegram-Init-Data": "hash=deadbeef&auth_date=1"}).status_code == 401
    assert client.get("/api/health").status_code == 200  # public


def test_api_accepts_authorization_tma_header(client):
    raw = auth()["X-Telegram-Init-Data"]
    r = client.get("/api/me", headers={"Authorization": f"tma {raw}"})
    assert r.status_code == 200
    assert r.json()["id"] == ALICE["id"]
