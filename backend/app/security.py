"""Keamanan: hashing password, JWT, dan dependency RBAC."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import Role, User

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.api_prefix}/auth/token", auto_error=False
)

#: Hirarki peran: peran atas mewarisi hak peran bawah dalam alur layanan.
ROLE_ACCESS = {
    Role.KADER: {"ASSESS", "READ_OWN"},
    Role.BIDAN: {"ASSESS", "READ_OWN", "READ_ALL", "OVERRIDE"},
    Role.AHLI_GIZI: {"ASSESS", "READ_OWN", "READ_ALL", "OVERRIDE"},
    Role.DOKTER: {"ASSESS", "READ_OWN", "READ_ALL", "OVERRIDE", "READ_SENSITIVE"},
    Role.PAKAR: {"READ_ALL", "MANAGE_RULES", "READ_SENSITIVE", "READ_AUDIT"},
    Role.ADMIN: {"READ_ALL", "MANAGE_RULES", "READ_AUDIT", "MANAGE_USERS"},
}


def hash_password(password: str) -> str:
    """Hash bcrypt langsung (tanpa passlib, agar kompatibel Python 3.13+)."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode(
        "utf-8"
    )


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(
            password.encode("utf-8"), password_hash.encode("utf-8")
        )
    except (ValueError, TypeError):
        return False


def create_access_token(user: User) -> tuple[str, int]:
    expires_in = settings.access_token_expire_minutes * 60
    payload = {
        "sub": user.user_id,
        "username": user.username,
        "role": user.role.value,
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(seconds=expires_in),
    }
    token = jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)
    return token, expires_in


def can(role: Role, action: str) -> bool:
    return action in ROLE_ACCESS.get(role, set())


async def _user_from_token(token: str | None, db: Session) -> User:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Sesi tidak valid atau sudah berakhir.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credentials_error
    try:
        payload = jwt.decode(
            token, settings.secret_key, algorithms=[settings.algorithm]
        )
    except jwt.PyJWTError as exc:  # pragma: no cover - jalur error
        raise credentials_error from exc

    user = db.get(User, payload.get("sub"))
    if user is None or not user.is_active:
        raise credentials_error
    return user


async def get_current_user(
    token: str | None = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> User:
    return await _user_from_token(token, db)


def require_action(action: str):
    """Dependency factory: pastikan peran pengguna berhak atas ``action``."""

    async def checker(user: User = Depends(get_current_user)) -> User:
        if not can(user.role, action):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Peran '{user.role.value}' tidak berhak melakukan '{action}'. "
                    "Hubungi admin bila akses dibutuhkan."
                ),
            )
        return user

    return checker
