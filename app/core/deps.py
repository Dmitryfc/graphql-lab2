"""Зависимости FastAPI для аутентификации и проверки прав администратора."""

from typing import Optional

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.jwt import decode_token
from app.db.session import get_db
from app.models.user import User


def extract_bearer_token(authorization: Optional[str]) -> Optional[str]:
    """Извлекает токен из заголовка 'Authorization: Bearer <token>'."""
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        return None
    return parts[1].strip()


def resolve_user_from_token(token: str, db: Session) -> Optional[User]:
    """Декодирует токен и возвращает активного пользователя из БД или None."""
    payload = decode_token(token)
    sub = str(payload["sub"])

    # Поддерживаем поиск по id (числовой sub) или по email
    if sub.isdigit():
        stmt = select(User).where(User.id == int(sub))
    else:
        stmt = select(User).where(User.email == sub)

    user = db.scalar(stmt)
    if user is None or not user.is_active:
        return None
    return user


def get_current_user(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    """Проверяет Bearer-токен и возвращает текущего активного пользователя (иначе 401)."""
    token = extract_bearer_token(authorization)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        user = resolve_user_from_token(token, db)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or inactive user",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    """Проверяет, что текущий пользователь является администратором (иначе 403)."""
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return user