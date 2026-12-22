"""Резолверы GraphQL Query, Mutation и форматирования полей моделей."""

import json
from typing import Any, Optional
from uuid import uuid4

from ariadne import MutationType, ObjectType, QueryType
from email_validator import EmailNotValidError, validate_email
from graphql import GraphQLError
from sqlalchemy import select

from app.audit.service import extract_request_meta, write_event
from app.core.jwt import create_access_token
from app.core.passwords import WeakPasswordError, hash_password, validate_policy
from app.models.audit_event import AuditEvent
from app.models.oauth_client import OAuthClient
from app.models.user import User

query = QueryType()
mutation = MutationType()

user_type = ObjectType("User")
client_type = ObjectType("Client")
audit_event_type = ObjectType("AuditEvent")


def _format_dt(obj: Any, *_) -> str:
    """Преобразует datetime из SQLAlchemy в ISO-строку для GraphQL."""
    return obj.created_at.isoformat()


user_type.set_field("createdAt", _format_dt)
client_type.set_field("createdAt", _format_dt)
audit_event_type.set_field("createdAt", _format_dt)


@audit_event_type.field("metadata")
def resolve_audit_metadata(obj: AuditEvent, *_) -> Optional[str]:
    """Сериализует metadata_json события аудита в JSON-строку."""
    if obj.metadata_json is None:
        return None
    return json.dumps(obj.metadata_json, ensure_ascii=False)


# --- Query ---

@query.field("me")
def resolve_me(_, info) -> User:
    """Возвращает текущего пользователя из контекста."""
    return info.context["user"]


@query.field("users")
def resolve_users(
    _,
    info,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> list[User]:
    """Возвращает список пользователей с поиском по email и пагинацией."""
    db = info.context["db"]
    stmt = select(User).order_by(User.id.asc())

    if search and search.strip():
        stmt = stmt.where(User.email.ilike(f"%{search.strip()}%"))

    stmt = stmt.offset(max(offset, 0)).limit(max(min(limit, 200), 1))
    return list(db.scalars(stmt).all())


@query.field("clients")
def resolve_clients(_, info) -> list[OAuthClient]:
    """Возвращает список всех зарегистрированных OAuth-клиентов."""
    db = info.context["db"]
    stmt = select(OAuthClient).order_by(OAuthClient.created_at.desc(), OAuthClient.id.desc())
    return list(db.scalars(stmt).all())


@query.field("auditEvents")
def resolve_audit_events(
    _,
    info,
    event_type: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> list[AuditEvent]:
    """Возвращает события аудита с фильтрацией по eventType и сортировкой от новых к старым."""
    db = info.context["db"]
    stmt = select(AuditEvent).order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())

    if event_type and event_type.strip():
        stmt = stmt.where(AuditEvent.event_type == event_type.strip())

    stmt = stmt.offset(max(offset, 0)).limit(max(min(limit, 200), 1))
    return list(db.scalars(stmt).all())


# --- Mutation ---

@mutation.field("registerUser")
def resolve_register_user(_, info, email: str, password: str) -> dict[str, str]:
    """Публичная мутация регистрации пользователя с аудитом и выдачей JWT."""
    db = info.context["db"]
    ip, user_agent = extract_request_meta(info.context.get("request"))

    try:
        normalized_email = validate_email(email, check_deliverability=False).normalized.lower()
    except EmailNotValidError as exc:
        raise GraphQLError(f"Invalid email: {exc}") from exc

    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise GraphQLError("User with this email already exists")

    try:
        validate_policy(password, user_inputs=[normalized_email])
    except WeakPasswordError as exc:
        raise GraphQLError(str(exc)) from exc

    user = User(
        email=normalized_email,
        hashed_password=hash_password(password),
        is_active=True,
        is_admin=False,
    )
    db.add(user)
    db.flush()

    write_event(
        db,
        "user.created",
        actor_id=user.id,
        ip=ip,
        user_agent=user_agent,
        metadata={"email": normalized_email, "via": "graphql"},
        commit=False,
    )
    db.commit()

    return {
        "access_token": create_access_token(sub=str(user.id)),
        "token_type": "bearer",
    }


@mutation.field("createClient")
def resolve_create_client(
    _,
    info,
    name: str,
    is_confidential: bool = False,
    redirect_uris: Optional[list[str]] = None,
) -> OAuthClient:
    """Создаёт нового OAuth-клиента и записывает событие аудита client.created."""
    db = info.context["db"]
    actor: User = info.context["user"]
    ip, user_agent = extract_request_meta(info.context.get("request"))

    clean_name = name.strip()
    if not clean_name:
        raise GraphQLError("Client name cannot be empty")

    client = OAuthClient(
        client_id=f"vault_{uuid4().hex[:16]}",
        name=clean_name,
        is_confidential=bool(is_confidential),
        redirect_uris=list(redirect_uris or []),
    )
    db.add(client)
    db.flush()

    write_event(
        db,
        "client.created",
        actor_id=actor.id,
        client_id=client.client_id,
        ip=ip,
        user_agent=user_agent,
        metadata={"name": client.name, "is_confidential": client.is_confidential},
        commit=False,
    )
    db.commit()
    db.refresh(client)
    return client


@mutation.field("disableUser")
def resolve_disable_user(_, info, user_id: str) -> User:
    """Деактивирует пользователя по ID и записывает событие аудита user.disabled."""
    db = info.context["db"]
    actor: User = info.context["user"]
    ip, user_agent = extract_request_meta(info.context.get("request"))

    try:
        numeric_id = int(user_id)
    except (TypeError, ValueError) as exc:
        raise GraphQLError("Invalid userId") from exc

    target = db.scalar(select(User).where(User.id == numeric_id))
    if target is None:
        raise GraphQLError("User not found")

    target.is_active = False
    write_event(
        db,
        "user.disabled",
        actor_id=actor.id,
        ip=ip,
        user_agent=user_agent,
        metadata={"target_user_id": target.id, "target_email": target.email},
        commit=False,
    )
    db.commit()
    db.refresh(target)
    return target