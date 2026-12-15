"""Konfigurasi pytest: database sementara per sesi uji."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

# Database uji terpisah agar tidak mengganggu data demo.
_TMP = Path(tempfile.mkdtemp(prefix="sigap-test-"))
os.environ.setdefault("DATABASE_URL", f"sqlite:///{(_TMP / 'test.db').as_posix()}")
os.environ.setdefault("AUTO_SEED", "false")
os.environ.setdefault("SECRET_KEY", "kunci-uji")


@pytest.fixture(scope="session")
def app_client():
    """TestClient dengan tabel & seed dasar (tanpa data Excel)."""
    from fastapi.testclient import TestClient

    from app import models  # noqa: F401
    from app.db import Base, SessionLocal, engine
    from app.main import app
    from app.seed import seed_reference_metadata, seed_rules, seed_users

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        seed_users(db)
        seed_reference_metadata(db)
        seed_rules(db)
    finally:
        db.close()

    with TestClient(app) as client:
        yield client


@pytest.fixture(scope="session")
def auth_headers(app_client):
    """Token untuk tiap peran yang dipakai di uji API."""
    headers: dict[str, dict[str, str]] = {}
    for username, password in [
        ("kader", "kader123"),
        ("bidan", "bidan123"),
        ("pakar", "pakar123"),
        ("admin", "admin123"),
    ]:
        response = app_client.post(
            "/api/v1/auth/login", json={"username": username, "password": password}
        )
        assert response.status_code == 200, response.text
        headers[username] = {
            "Authorization": f"Bearer {response.json()['access_token']}"
        }
    return headers
