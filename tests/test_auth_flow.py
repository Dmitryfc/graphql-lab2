"""Тесты REST-аутентификации (/auth/register, /auth/login, /auth/me) и аудита."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit_event import AuditEvent

STRONG_PASSWORD = "Correct!Horse#Battery99Vault"


def test_register_weak_password_returns_400(client: TestClient):
    resp = client.post(
        "/auth/register",
        json={"email": "weak@example.com", "password": "password123456"},
    )
    assert resp.status_code == 400


def test_full_auth_flow_and_audit_events(client: TestClient, db: Session):
    # 1. Регистрация
    reg = client.post(
        "/auth/register",
        json={"email": "alice@example.com", "password": STRONG_PASSWORD},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    assert reg.json()["token_type"] == "bearer"

    # 2. Доступ к /auth/me без токена -> 401
    me_unauth = client.get("/auth/me")
    assert me_unauth.status_code == 401

    # 3. Доступ к /auth/me с токеном -> 200
    me_ok = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_ok.status_code == 200
    assert me_ok.json()["email"] == "alice@example.com"
    assert me_ok.json()["is_admin"] is False

    # 4. Неверный пароль -> 401 и нейтральное сообщение
    bad_login = client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword!999"},
    )
    assert bad_login.status_code == 401
    assert bad_login.json()["detail"] == "Invalid credentials"

    # 5. Несуществующий email -> то же нейтральное сообщение
    unknown_login = client.post(
        "/auth/login",
        json={"email": "nobody@example.com", "password": STRONG_PASSWORD},
    )
    assert unknown_login.status_code == 401
    assert unknown_login.json()["detail"] == "Invalid credentials"

    # 6. Успешный логин -> 200 + запись user.login.success в audit_events
    ok_login = client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": STRONG_PASSWORD},
    )
    assert ok_login.status_code == 200
    assert ok_login.json()["access_token"]

    events = list(db.scalars(select(AuditEvent)).all())
    event_types = [ev.event_type for ev in events]
    assert "user.created" in event_types
    assert "user.login.failure" in event_types
    assert "user.login.success" in event_types

    # Проверяем, что пароль не попал ни в одно событие аудита
    for ev in events:
        meta_str = str(ev.metadata_json or "")
        assert STRONG_PASSWORD not in meta_str
        assert "WrongPassword!999" not in meta_str