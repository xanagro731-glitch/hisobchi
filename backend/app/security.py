"""Telegram Mini App `initData` validation.

Algorithm (https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app):
    secret_key       = HMAC_SHA256(key="WebAppData", msg=bot_token)
    data_check_string = "\n".join(sorted(f"{k}={v}" for every field except `hash`))
    valid            = hex(HMAC_SHA256(key=secret_key, msg=data_check_string)) == hash
"""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl


class InitDataError(Exception):
    """Raised when initData is missing, malformed, forged or expired."""


@dataclass(frozen=True)
class InitData:
    user: dict
    auth_date: int
    query_id: str | None
    start_param: str | None
    raw: dict


def _secret_key(bot_token: str) -> bytes:
    return hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()


def compute_hash(fields: dict[str, str], bot_token: str) -> str:
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    return hmac.new(_secret_key(bot_token), data_check_string.encode(), hashlib.sha256).hexdigest()


def validate_init_data(init_data: str, bot_token: str, max_age: int = 86400) -> InitData:
    if not bot_token:
        raise InitDataError("Server is not configured (BOT_TOKEN missing)")
    if not init_data:
        raise InitDataError("initData is empty")

    try:
        pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True)
    except ValueError as exc:
        raise InitDataError("initData is malformed") from exc

    fields = dict(pairs)
    received_hash = fields.pop("hash", None)
    if not received_hash:
        raise InitDataError("hash is missing")

    expected = compute_hash(fields, bot_token)
    if not hmac.compare_digest(expected, received_hash):
        raise InitDataError("hash mismatch")

    try:
        auth_date = int(fields.get("auth_date", "0"))
    except ValueError as exc:
        raise InitDataError("auth_date is invalid") from exc
    if max_age > 0 and (auth_date <= 0 or time.time() - auth_date > max_age):
        raise InitDataError("initData expired")

    try:
        user = json.loads(fields.get("user", ""))
    except json.JSONDecodeError as exc:
        raise InitDataError("user field is invalid") from exc
    if not isinstance(user, dict) or not isinstance(user.get("id"), int):
        raise InitDataError("user field is invalid")

    return InitData(
        user=user,
        auth_date=auth_date,
        query_id=fields.get("query_id"),
        start_param=fields.get("start_param"),
        raw=fields,
    )
