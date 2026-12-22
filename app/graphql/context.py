"""Формирование контекста GraphQL-запроса (request, db, user)."""

from typing import Any

from starlette.requests import Request

from app.core.deps import extract_bearer_token, resolve_user_from_token
from app.db import session as db_session


def get_context_value(request: Request, data: Any = None) -> dict[str, Any]:
    """Создаёт сессию БД, извлекает пользователя из Bearer-токена и возвращает контекст."""
    db = db_session.SessionLocal()
    request.state.graphql_db = db

    user = None
    token = extract_bearer_token(request.headers.get("authorization"))
    if token:
        try:
            user = resolve_user_from_token(token, db)
        except ValueError:
            user = None

    return {
        "request": request,
        "db": db,
        "user": user,
    }