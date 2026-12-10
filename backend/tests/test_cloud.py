from app.config import Settings
from app.db import normalize_database_url


def test_normalize_neon_postgres_url():
    raw = "postgresql://user:pass@ep-cool-host.eu-central-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
    url, connect_args = normalize_database_url(raw)
    assert url == "postgresql+asyncpg://user:pass@ep-cool-host.eu-central-1.aws.neon.tech/neondb"
    assert connect_args == {"ssl": "require"}


def test_normalize_neon_dotenv_block_paste():
    raw = "# Recommended for most uses\nDATABASE_URL='postgresql://u:p@h.neon.tech/db?sslmode=require'\nDIRECT_URL='postgresql://u:p@h2.neon.tech/db'"
    url, connect_args = normalize_database_url(raw)
    assert url == "postgresql+asyncpg://u:p@h.neon.tech/db"
    assert connect_args == {"ssl": "require"}


def test_normalize_short_postgres_scheme():
    url, connect_args = normalize_database_url("postgres://u:p@localhost:5432/db?sslmode=disable")
    assert url == "postgresql+asyncpg://u:p@localhost:5432/db"
    assert connect_args == {}


def test_render_auto_webhook_configuration():
    s = Settings(
        _env_file=None,
        bot_token="123:ABC",
        webapp_url="",
        render_external_url="https://hisobchi-miniapp.onrender.com/",
        bot_mode="auto",
        webhook_secret="",
        database_url="",
    )
    assert s.webapp_url == "https://hisobchi-miniapp.onrender.com"
    assert s.bot_mode == "webhook"
    assert s.resolved_webhook_url == "https://hisobchi-miniapp.onrender.com/tg/webhook"
    assert len(s.webhook_secret) == 32
    assert s.database_url.startswith("sqlite+aiosqlite:///")
