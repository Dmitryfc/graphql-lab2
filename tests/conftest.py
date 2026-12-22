"""Фикстуры pytest: изолированная in-memory БД и TestClient."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.jwt import create_access_token
from app.core.passwords import hash_password
from app.db import session as db_session
from app.db.base import Base
from app.db.session import get_db
from app.main import app as fastapi_app
from app.models.user import User


@pytest.fixture()
def db(monkeypatch: pytest.MonkeyPatch):
    """Создаёт чистую in-memory SQLite БД для каждого теста и очищает её после."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    TestingSessionLocal = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    Base.metadata.create_all(bind=engine)

    # Подменяем SessionLocal для GraphQL-контекста
    monkeypatch.setattr(db_session, "SessionLocal", TestingSessionLocal)

    # Переопределяем зависимость get_db для REST-эндпоинтов
    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    fastapi_app.dependency_overrides[get_db] = override_get_db

    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        fastapi_app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db: Session) -> TestClient:
    """HTTP-клиент для тестирования REST и GraphQL эндпоинтов."""
    return TestClient(fastapi_app)


@pytest.fixture()
def regular_user(db: Session) -> tuple[User, str]:
    """Создаёт обычного пользователя и возвращает (User, access_token)."""
    user = User(
        email="user@example.com",
        hashed_password=hash_password("UserVault!2026#Strong"),
        is_active=True,
        is_admin=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user, create_access_token(sub=str(user.id))


@pytest.fixture()
def admin_user(db: Session) -> tuple[User, str]:
    """Создаёт администратора и возвращает (User, access_token)."""
    user = User(
        email="admin@example.com",
        hashed_password=hash_password("AdminVault!2026#Strong"),
        is_active=True,
        is_admin=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user, create_access_token(sub=str(user.id))