"""Konfigurasi aplikasi dari environment variable."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse


def _load_local_env() -> None:
    """Muat ``backend/.env`` bila ada (tanpa dependensi python-dotenv)."""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_local_env()


def _normalize_database_url(url: str) -> str:
    """Cloud (Render, Railway, Supabase) sering memberi ``postgres://``.

    SQLAlchemy + driver psycopg3 membutuhkan ``postgresql+psycopg://``.
    """
    raw = url.strip()
    if raw.startswith("postgres://"):
        return "postgresql+psycopg://" + raw[len("postgres://") :]
    if raw.startswith("postgresql://") and not raw.startswith("postgresql+"):
        return "postgresql+psycopg://" + raw[len("postgresql://") :]
    return raw


def _merge_query_param(url: str, key: str, value: str) -> str:
    """Tambahkan parameter query bila belum ada."""
    parsed = urlparse(url)
    q = dict(parse_qsl(parsed.query, keep_blank_values=True))
    if key in q:
        return url
    q[key] = value
    new_query = urlencode(q)
    return urlunparse(parsed._replace(query=new_query))


def _host_from_database_url(url: str) -> str:
    try:
        return (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""


def _is_local_postgres(url: str) -> bool:
    host = _host_from_database_url(url)
    return host in {"", "localhost", "127.0.0.1", "db"}


def resolve_sslmode(url: str) -> str | None:
    """Mode SSL untuk psycopg. ``None`` = biarkan driver default (lokal)."""
    override = os.getenv("DATABASE_SSLMODE", "").strip()
    if override:
        return override
    if url.startswith("sqlite"):
        return None
    if not url.startswith("postgresql"):
        return None
    if _is_local_postgres(url):
        return None
    host = _host_from_database_url(url)
    if "supabase" in host or os.getenv("DATABASE_SSL", "").lower() in {
        "1",
        "true",
        "yes",
    }:
        return "require"
    # Postgres cloud umumnya membutuhkan SSL.
    return "require"


def sqlalchemy_connect_args(url: str) -> dict:
    """``connect_args`` untuk ``create_engine`` (SSL, Supabase pooler)."""
    if url.startswith("sqlite"):
        return {"check_same_thread": False}

    args: dict = {}
    sslmode = resolve_sslmode(url)
    if sslmode:
        args["sslmode"] = sslmode

    parsed = urlparse(url)
    port = parsed.port
    # Supabase transaction pooler (6543) + PgBouncer: nonaktifkan prepared statements.
    if port == 6543 or "pgbouncer=true" in (parsed.query or "").lower():
        args["prepare_threshold"] = None

    return args


def ensure_ssl_on_url(url: str) -> str:
    """Pastikan ``sslmode=require`` ada di URL bila koneksi remote."""
    if url.startswith("sqlite") or _is_local_postgres(url):
        return url
    sslmode = resolve_sslmode(url)
    if sslmode:
        return _merge_query_param(url, "sslmode", sslmode)
    return url


class Settings:
    """Pengaturan runtime; semua bisa dioverride lewat environment."""

    def __init__(self) -> None:
        self.app_name = "SIGAP BALITA API"
        self.version = "1.0.0"
        self.api_prefix = "/api/v1"

        raw_db = os.getenv(
            "DATABASE_URL",
            "postgresql+psycopg://postgres:admin123@localhost:5432/sigap_balita",
        )
        self.database_url = ensure_ssl_on_url(_normalize_database_url(raw_db))

        self.secret_key = os.getenv(
            "SECRET_KEY", "ganti-dengan-kunci-rahasia-produksi"
        )
        self.algorithm = "HS256"
        self.access_token_expire_minutes = int(
            os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "480")
        )

        # Rate limiting sederhana (NFR-05).
        self.rate_limit_per_minute = int(os.getenv("RATE_LIMIT_PER_MINUTE", "120"))

        # Mode pengembangan: seed otomatis saat startup bila database kosong.
        self.auto_seed = os.getenv("AUTO_SEED", "false").lower() in {"1", "true", "yes"}

        backend_root = Path(__file__).resolve().parent.parent
        self.seed_dir = Path(os.getenv("SEED_DIR", backend_root / "seed"))

        self.cors_origins = [
            origin.strip()
            for origin in os.getenv(
                "CORS_ORIGINS",
                "http://localhost:3000,http://127.0.0.1:3000",
            ).split(",")
            if origin.strip()
        ]

        pool_default = "5" if self.database_url.startswith("sqlite") else "10"
        self.database_pool_size = int(os.getenv("DATABASE_POOL_SIZE", pool_default))
        self.database_max_overflow = int(os.getenv("DATABASE_MAX_OVERFLOW", "20"))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
