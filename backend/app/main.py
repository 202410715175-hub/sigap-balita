"""Aplikasi FastAPI SIGAP BALITA.

Menjalankan:
    uvicorn app.main:app --reload

Dokumentasi interaktif tersedia di ``/docs``.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import settings
from .db import Base, engine
from . import models  # noqa: F401  (daftarkan seluruh tabel ke metadata)
from .routers import assessments, auth, children, dashboard, rules


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Buat tabel bila belum ada (prototipe; produksi memakai Alembic/migrasi).
    Base.metadata.create_all(bind=engine)
    if settings.auto_seed:
        from .seed import seed_all

        seed_all()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description=(
        "Sistem Pakar Rekomendasi Tata Laksana Balita Berisiko Stunting.\n\n"
        "Hasil sistem adalah **rekomendasi pendukung keputusan**, bukan diagnosis. "
        "Keputusan akhir tetap pada tenaga kesehatan (RB-01)."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ------------------------------------------------------------ rate limiting
_request_log: dict[str, deque[float]] = defaultdict(deque)


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    """Batas permintaan per menit per klien (NFR-05)."""
    if request.url.path.endswith(("/health", "/docs", "/openapi.json")):
        return await call_next(request)

    client = request.client.host if request.client else "unknown"
    now = time.monotonic()
    window = _request_log[client]
    while window and now - window[0] > 60:
        window.popleft()
    if len(window) >= settings.rate_limit_per_minute:
        return JSONResponse(
            status_code=429,
            content={
                "detail": "Terlalu banyak permintaan. Coba lagi dalam satu menit."
            },
        )
    window.append(now)
    return await call_next(request)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


app.include_router(auth.router, prefix=settings.api_prefix)
app.include_router(children.router, prefix=settings.api_prefix)
app.include_router(assessments.router, prefix=settings.api_prefix)
app.include_router(rules.router, prefix=settings.api_prefix)
app.include_router(dashboard.router, prefix=settings.api_prefix)


@app.get("/", tags=["meta"], summary="Info layanan")
def root() -> dict:
    return {
        "name": settings.app_name,
        "version": settings.version,
        "docs": "/docs",
        "api": settings.api_prefix,
        "disclaimer": (
            "Keluaran sistem adalah rekomendasi pendukung keputusan, bukan diagnosis."
        ),
    }
