"""Сервис записи бизнес-событий в таблицу audit_events."""

from typing import Any, Optional

from sqlalchemy.orm import Session
from starlette.requests import Request

from app.models.audit_event import AuditEvent


def extract_request_meta(request: Optional[Request]) -> tuple[Optional[str], Optional[str]]:
    """Аккуратно извлекает IP-адрес и User-Agent из HTTP-запроса."""
    if request is None:
        return None, None

    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        ip = forwarded_for.split(",")[0].strip()
    elif request.client:
        ip = request.client.host
    else:
        ip = None

    user_agent = request.headers.get("user-agent")
    return ip, user_agent


def write_event(
    db: Session,
    event_type: str,
    *,
    actor_id: Optional[int] = None,
    client_id: Optional[str] = None,
    ip: Optional[str] = None,
    user_agent: Optional[str] = None,
    metadata: Optional[dict[str, Any]] = None,
    commit: bool = True,
) -> AuditEvent:
    """Создаёт запись аудита в БД (пароли и токены сюда никогда не передаются)."""
    event = AuditEvent(
        event_type=event_type,
        actor_id=actor_id,
        client_id=client_id,
        ip=ip,
        user_agent=user_agent,
        metadata_json=metadata,
    )
    db.add(event)
    if commit:
        db.commit()
        db.refresh(event)
    return event