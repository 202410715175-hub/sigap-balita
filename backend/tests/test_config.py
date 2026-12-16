"""Uji normalisasi URL database (Supabase / cloud)."""

from __future__ import annotations

from app.config import (
    _normalize_database_url,
    ensure_ssl_on_url,
    resolve_sslmode,
    sqlalchemy_connect_args,
)


def test_normalize_postgres_schemes():
    assert (
        _normalize_database_url("postgres://u:p@h:5432/d")
        == "postgresql+psycopg://u:p@h:5432/d"
    )
    assert (
        _normalize_database_url("postgresql://u:p@h/d")
        == "postgresql+psycopg://u:p@h/d"
    )
    assert _normalize_database_url("sqlite:///x.db") == "sqlite:///x.db"


def test_supabase_ssl_auto():
    url = (
        "postgresql+psycopg://postgres.x:secret@db.abcdefghijklmnop.supabase.co:5432/postgres"
    )
    assert resolve_sslmode(url) == "require"
    merged = ensure_ssl_on_url(url)
    assert "sslmode=require" in merged


def test_supabase_transaction_pooler_disables_prepared_statements():
    url = "postgresql+psycopg://u:p@aws-0-region.pooler.supabase.com:6543/postgres"
    args = sqlalchemy_connect_args(url)
    assert args.get("prepare_threshold") is None
    assert args.get("sslmode") == "require"


def test_localhost_no_ssl():
    url = "postgresql+psycopg://postgres:admin123@localhost:5432/sigap_balita"
    assert resolve_sslmode(url) is None
    assert ensure_ssl_on_url(url) == url
