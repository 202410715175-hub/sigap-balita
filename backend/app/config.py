"""Konfigurasi aplikasi dari environment variable."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path


def _normalize_database_url(url: str) -> str:
    """Render dan layanan cloud sering memberi ``postgres://`` atau ``postgresql://``.

    SQLAlchemy + driver psycopg3 membutuhkan ``postgresql+psycopg://``.
    """
    raw = url.strip()
    if raw.startswith("postgres://"):
        return "postgresql+psycopg://" + raw[len("postgres://") :]
    if raw.startswith("postgresql://") and not raw.startswith("postgresql+"):
        return "postgresql+psycopg://" + raw[len("postgresql://") :]
    return raw


class Settings:
    """Pengaturan runtime; semua bisa dioverride lewat environment."""

    def __init__(self) -> None:
        self.app_name = "SIGAP BALITA API"
        self.version = "1.0.0"
        self.api_prefix = "/api/v1"

        # Default: PostgreSQL lokal (database sigap_balita). Dapat diganti lewat
        # environment DATABASE_URL, mis. ke SQLite saat menjalankan uji otomatis.
        self.database_url = _normalize_database_url(
            os.getenv(
                "DATABASE_URL",
                "postgresql+psycopg://postgres:admin123@localhost:5432/sigap_balita",
            )
        )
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


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
