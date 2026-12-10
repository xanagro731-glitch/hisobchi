from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlencode

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

TEST_TOKEN = "123456789:TEST_token_for_unit_tests"
_TMP = Path(tempfile.mkdtemp(prefix="hisobchi-test-"))

os.environ.update(
    {
        "BOT_TOKEN": TEST_TOKEN,
        "BOT_MODE": "off",
        "DEV_MODE": "false",
        "WEBAPP_URL": "https://example.test/app",
        "AI_PROVIDER": "gemini",
        "GEMINI_API_KEY": "",
        "OPENAI_API_KEY": "",
        "GOOGLE_SERVICE_ACCOUNT_FILE": "",
        "GOOGLE_SERVICE_ACCOUNT_JSON": "",
        "GOOGLE_SHEET_ID": "",
        "FRONTEND_DIST": str(_TMP / "no-dist"),
        "DATABASE_URL": "sqlite+aiosqlite:///" + (_TMP / "boot.db").as_posix(),
        "INIT_DATA_MAX_AGE": "86400",
    }
)


def sign_init_data(user: dict, token: str = TEST_TOKEN, auth_date: int | None = None, extra: dict | None = None) -> str:
    """Independent implementation of Telegram's signing algorithm (for tests)."""
    fields = {
        "auth_date": str(auth_date if auth_date is not None else int(time.time())),
        "query_id": "AAHdF6IQAAAAAN0XohDhrOrc",
        "user": json.dumps(user, separators=(",", ":"), ensure_ascii=False),
        **(extra or {}),
    }
    check = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


ALICE = {"id": 1001, "first_name": "Ali", "last_name": "Valiyev", "username": "ali", "language_code": "ru"}
BOB = {"id": 2002, "first_name": "Bob", "language_code": "en"}


def auth(user: dict = ALICE) -> dict:
    return {"X-Telegram-Init-Data": sign_init_data(user)}


@pytest.fixture
def client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.config import get_settings
    from app.services.ai import set_ai
    from app.services.sheets import set_sheets

    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///" + (tmp_path / "test.db").as_posix())
    get_settings.cache_clear()
    set_ai(None)
    set_sheets(None)
    from app.main import app

    with TestClient(app) as c:
        yield c
    set_ai(None)
    set_sheets(None)
    get_settings.cache_clear()


def drain(client) -> None:
    from app.services import sync

    client.portal.call(sync.drain)
