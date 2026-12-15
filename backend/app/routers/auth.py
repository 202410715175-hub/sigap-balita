"""Router autentikasi dan profil pengguna."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import AuditLog, User
from ..schemas import LoginRequest, Token, UserOut
from ..security import create_access_token, get_current_user, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


def _authenticate(db: Session, username: str, password: str) -> User:
    user = (
        db.execute(select(User).where(User.username == username))
        .scalars()
        .first()
    )
    if user is None or not verify_password(password, user.password_hash):
        db.add(
            AuditLog(
                actor=username,
                actor_role="anonim",
                event_type="auth.failed",
                entity_type="user",
                metadata_json={"username": username},
            )
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Nama pengguna atau kata sandi salah.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akun tidak aktif. Hubungi admin.",
        )
    return user


def _issue(db: Session, user: User) -> Token:
    token, expires_in = create_access_token(user)
    db.add(
        AuditLog(
            actor=user.username,
            actor_role=user.role.value,
            event_type="auth.login",
            entity_type="user",
            entity_id=user.user_id,
            metadata_json={"role": user.role.value},
        )
    )
    db.commit()
    return Token(
        access_token=token,
        expires_in=expires_in,
        user=UserOut.model_validate(user),
    )


@router.post("/login", response_model=Token, summary="Masuk dengan nama pengguna")
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> Token:
    user = _authenticate(db, payload.username, payload.password)
    return _issue(db, user)


@router.post(
    "/token",
    response_model=Token,
    summary="OAuth2 password flow (dipakai tombol Authorize di /docs)",
)
def login_form(
    form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)
) -> Token:
    user = _authenticate(db, form.username, form.password)
    return _issue(db, user)


@router.get("/me", response_model=UserOut, summary="Profil pengguna yang sedang masuk")
def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(user)
