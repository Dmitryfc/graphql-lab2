"""Выпуск и валидация JWT-токенов (HS256)."""

from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from uuid import uuid4

from jose import ExpiredSignatureError, JWTError, jwt

from app.config import settings


def create_access_token(
    sub: str,
    ttl_min: Optional[int] = None,
) -> str:
    """Создаёт подписанный JWT access-токен с claim'ами sub, iat, exp, jti, typ."""
    now = datetime.now(timezone.utc)
    lifetime = ttl_min if ttl_min is not None else settings.access_token_ttl_min
    expires_at = now + timedelta(minutes=lifetime)

    payload: dict[str, Any] = {
        "sub": str(sub),
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "jti": str(uuid4()),
        "typ": "access",
    }
    return jwt.encode(
        payload,
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )


def decode_token(token: str) -> dict[str, Any]:
    """Декодирует и проверяет JWT-токен; при любой ошибке выбрасывает ValueError."""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )
    except ExpiredSignatureError as exc:
        raise ValueError("Срок действия токена истёк") from exc
    except JWTError as exc:
        raise ValueError("Невалидный JWT-токен") from exc

    if payload.get("typ") != "access":
        raise ValueError("Некорректный тип токена")
    if not payload.get("sub"):
        raise ValueError("В токене отсутствует обязательное поле 'sub'")

    return payload