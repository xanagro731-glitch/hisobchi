"""AI pipeline: audio/text -> structured transaction JSON.

Providers:
  * gemini  - single multimodal call (audio + instructions -> JSON with transcript)
  * openai  - Whisper/gpt-4o-transcribe (STT) + chat completion with strict JSON schema
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta
from typing import Any, Protocol

from ..config import Settings, get_settings
from ..schemas import CATEGORIES, ParseResult
from ..timeutil import now_local

log = logging.getLogger(__name__)


class AIUnavailable(Exception):
    """AI provider is not configured (missing API key)."""


class AIError(Exception):
    """Provider call failed or returned unusable output."""


WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def build_instructions(now: datetime, default_currency: str) -> str:
    return f"""You are "Hisobchi", a bookkeeping assistant for people in Uzbekistan.
The user speaks or writes in Uzbek (Latin or Cyrillic), Russian or English, often mixed.
Extract ONE financial transaction and return ONLY JSON that matches the schema.

Current local date-time: {now:%Y-%m-%d %H:%M} ({WEEKDAYS[now.weekday()]}), timezone Asia/Tashkent.
User's default currency: {default_currency}.

Fields:
- transcript: exact transcription of what the user said (for text input: repeat the text).
- is_transaction: false if the message is not about money spent/received (then other fields may be defaults).
- type: "kirim" = income (tushdi, kirim bo'ldi, oylik/maosh oldim, sotdim, mijoz to'ladi, qarzimni qaytarishdi,
  получил, доход, зарплата, продал, income, earned, received);
  "chiqim" = expense (sarfladim, to'ladim, xarid qildim, sotib oldim, ketdi, berdim, потратил, заплатил, купил,
  spent, paid, bought). NOTE: "oldim" alone is ambiguous: "pul oldim / oylik oldim" = kirim, "non oldim" (bought) = chiqim.
- amount: a plain number in the given currency. Convert words to digits:
  ming/тысяча/тыс/k = 1000, million/mln/миллион/млн = 1000000, milliard/mlrd/миллиард = 1000000000,
  "yarim" = half ("ikki yarim million" = 2500000, "yarim million" = 500000, "bir yarim ming" = 1500),
  "полтора миллиона" = 1500000, "45 ming" = 45000, "2 mln" = 2000000, "120k" = 120000.
- currency: "UZS" for so'm/sum/сум/сўм; "USD" for dollar/$/доллар/bucks/"ko'k". If not said use {default_currency}.
- category: one of {list(CATEGORIES)}:
  food = oziq-ovqat, tushlik, nonushta, kechki ovqat, restoran, kafe, bozor, market, mahsulot;
  transport = taksi, yandex, benzin, metan, propan, avtobus, metro, yo'l kira, mashina;
  salary = maosh, oylik, avans, bonus, зарплата;
  sales = savdo, sotuv, mijozdan tushum, buyurtma, продажа, client payment;
  other = everything else.
- description: short note (2-6 words) in the user's language, e.g. "Tushlik", "Mijozdan to'lov".
- date: ISO "YYYY-MM-DDTHH:MM:SS" if the user mentioned a time/day (bugun, kecha=yesterday, o'tgan kuni=2 days ago,
  dushanba..., "soat 3 da"); otherwise null.
"""


GEMINI_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "transcript": {"type": "STRING"},
        "is_transaction": {"type": "BOOLEAN"},
        "type": {"type": "STRING", "enum": ["kirim", "chiqim"]},
        "amount": {"type": "NUMBER"},
        "currency": {"type": "STRING", "enum": ["UZS", "USD"]},
        "category": {"type": "STRING", "enum": list(CATEGORIES)},
        "description": {"type": "STRING"},
        "date": {"type": "STRING", "nullable": True},
    },
    "required": ["transcript", "is_transaction", "type", "amount", "currency", "category", "description"],
    "propertyOrdering": ["transcript", "is_transaction", "type", "amount", "currency", "category", "description", "date"],
}

OPENAI_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "transcript": {"type": "string"},
        "is_transaction": {"type": "boolean"},
        "type": {"type": "string", "enum": ["kirim", "chiqim"]},
        "amount": {"type": "number"},
        "currency": {"type": "string", "enum": ["UZS", "USD"]},
        "category": {"type": "string", "enum": list(CATEGORIES)},
        "description": {"type": "string"},
        "date": {"type": ["string", "null"]},
    },
    "required": ["transcript", "is_transaction", "type", "amount", "currency", "category", "description", "date"],
}


# ---------------------------------------------------------------------------
# Normalization (provider-independent, unit tested)
# ---------------------------------------------------------------------------

def _to_amount(value: Any) -> float:
    if isinstance(value, bool):
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        s = value.strip().lower().replace("\u00a0", "").replace(" ", "")
        mult = 1.0
        for suffix, m in (("mlrd", 1e9), ("mln", 1e6), ("k", 1e3)):
            if s.endswith(suffix):
                s, mult = s[: -len(suffix)], m
                break
        if s.count(",") and not s.count("."):
            # "2,5" -> 2.5 ; "1,000,000" -> 1000000
            s = s.replace(",", ".") if re.fullmatch(r"\d+,\d{1,2}", s) else s.replace(",", "")
        s = s.replace(",", "")
        try:
            return float(s) * mult
        except ValueError:
            return 0.0
    return 0.0


def _to_date(value: Any, now: datetime) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is not None:
        from ..timeutil import to_local_naive

        dt = to_local_naive(dt)
    # Guard against hallucinated far-away dates.
    if dt > now + timedelta(days=1) or dt < now - timedelta(days=366 * 2):
        return None
    return dt.replace(microsecond=0)


def normalize_result(raw: dict[str, Any], default_currency: str = "UZS", now: datetime | None = None) -> ParseResult:
    now = now or now_local()
    amount = round(abs(_to_amount(raw.get("amount"))), 2)
    tx_type = raw.get("type") if raw.get("type") in ("kirim", "chiqim") else "chiqim"
    currency = str(raw.get("currency") or default_currency).upper()
    if currency not in ("UZS", "USD"):
        currency = default_currency
    category = raw.get("category") if raw.get("category") in CATEGORIES else "other"
    description = str(raw.get("description") or "").strip()[:255]
    is_tx = bool(raw.get("is_transaction", True)) and amount > 0
    return ParseResult(
        transcript=str(raw.get("transcript") or "").strip(),
        is_transaction=is_tx,
        type=tx_type,  # type: ignore[arg-type]
        amount=amount,
        currency=currency,  # type: ignore[arg-type]
        category=category,  # type: ignore[arg-type]
        description=description,
        occurred_at=_to_date(raw.get("date"), now) or now,
    )


def _loads(text: str | None) -> dict[str, Any]:
    if not text:
        raise AIError("Empty AI response")
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AIError(f"AI returned invalid JSON: {text[:200]}") from exc
    if isinstance(data, list) and data:
        data = data[0]
    if not isinstance(data, dict):
        raise AIError("AI returned unexpected JSON")
    return data


def _clean_mime(mime: str | None) -> str:
    mime = (mime or "").split(";")[0].strip().lower()
    return mime or "audio/ogg"


# ---------------------------------------------------------------------------
# Providers
# ---------------------------------------------------------------------------

class AIProvider(Protocol):
    async def parse_audio(self, audio: bytes, mime: str, default_currency: str) -> ParseResult: ...

    async def parse_text(self, text: str, default_currency: str) -> ParseResult: ...


class GeminiProvider:
    def __init__(self, settings: Settings):
        from google import genai

        self._client = genai.Client(api_key=settings.gemini_api_key)
        self._model = settings.gemini_model

    async def _generate(self, parts: list[Any], default_currency: str) -> ParseResult:
        from google.genai import types

        now = now_local()
        cfg = types.GenerateContentConfig(
            system_instruction=build_instructions(now, default_currency),
            response_mime_type="application/json",
            response_schema=GEMINI_SCHEMA,
            temperature=0.1,
        )
        candidates = list(dict.fromkeys([self._model, "gemini-3.5-flash-lite", "gemini-3.5-flash"]))
        last_exc: Exception | None = None
        for model in candidates:
            try:
                resp = await self._client.aio.models.generate_content(model=model, contents=parts, config=cfg)
                self._model = model
                return normalize_result(_loads(resp.text), default_currency, now)
            except Exception as exc:
                last_exc = exc
                if "NOT_FOUND" in str(exc) or "no longer available" in str(exc):
                    log.warning("Gemini model %s unavailable, trying next fallback", model)
                    continue
                break
        log.exception("Gemini call failed")
        raise AIError(str(last_exc)) from last_exc

    async def parse_audio(self, audio: bytes, mime: str, default_currency: str) -> ParseResult:
        from google.genai import types

        part = types.Part.from_bytes(data=audio, mime_type=_clean_mime(mime))
        return await self._generate([part, "Transcribe this voice message and extract the transaction."], default_currency)

    async def parse_text(self, text: str, default_currency: str) -> ParseResult:
        return await self._generate([f"User message: {text}"], default_currency)


class OpenAIProvider:
    EXT = {
        "audio/ogg": "ogg", "audio/webm": "webm", "audio/wav": "wav", "audio/x-wav": "wav",
        "audio/mpeg": "mp3", "audio/mp4": "m4a", "audio/m4a": "m4a", "audio/x-m4a": "m4a",
        "audio/aac": "m4a", "audio/flac": "flac",
    }

    def __init__(self, settings: Settings):
        from openai import AsyncOpenAI

        self._client = AsyncOpenAI(api_key=settings.openai_api_key)
        self._stt_model = settings.openai_transcribe_model
        self._model = settings.openai_model

    async def parse_audio(self, audio: bytes, mime: str, default_currency: str) -> ParseResult:
        mime = _clean_mime(mime)
        filename = f"voice.{self.EXT.get(mime, 'ogg')}"
        try:
            tr = await self._client.audio.transcriptions.create(model=self._stt_model, file=(filename, audio, mime))
        except Exception as exc:
            log.exception("OpenAI transcription failed")
            raise AIError(str(exc)) from exc
        text = (getattr(tr, "text", "") or "").strip()
        if not text:
            return ParseResult(transcript="", is_transaction=False, currency=default_currency)  # type: ignore[arg-type]
        result = await self.parse_text(text, default_currency)
        result.transcript = text
        return result

    async def parse_text(self, text: str, default_currency: str) -> ParseResult:
        now = now_local()
        try:
            resp = await self._client.chat.completions.create(
                model=self._model,
                temperature=0.1,
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": "transaction", "strict": True, "schema": OPENAI_SCHEMA},
                },
                messages=[
                    {"role": "system", "content": build_instructions(now, default_currency)},
                    {"role": "user", "content": text},
                ],
            )
        except Exception as exc:
            log.exception("OpenAI parse failed")
            raise AIError(str(exc)) from exc
        return normalize_result(_loads(resp.choices[0].message.content), default_currency, now)


_provider: AIProvider | None = None


def ai_enabled(settings: Settings | None = None) -> bool:
    s = settings or get_settings()
    return bool(s.gemini_api_key) if s.ai_provider == "gemini" else bool(s.openai_api_key)


def get_ai() -> AIProvider:
    global _provider
    if _provider is None:
        s = get_settings()
        if not ai_enabled(s):
            raise AIUnavailable(f"{s.ai_provider.upper()} API key is not configured")
        _provider = GeminiProvider(s) if s.ai_provider == "gemini" else OpenAIProvider(s)
    return _provider


def set_ai(provider: AIProvider | None) -> None:
    """Override the provider (used by tests)."""
    global _provider
    _provider = provider
