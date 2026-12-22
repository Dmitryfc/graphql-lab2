"""Главный модуль FastAPI-приложения Vault."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.auth.router import router as auth_router
from app.config import settings
from app.graphql.schema import graphql_app

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title=settings.app_name,
    description="Vault — базовый сервис пользователей, OAuth-клиентов и аудита (REST + GraphQL).",
)

# REST-эндпоинты аутентификации (/auth/register, /auth/login, /auth/me)
app.include_router(auth_router)

# GraphQL API и интерактивный GraphiQL Playground (/graphql)
app.mount("/graphql", graphql_app)

# Мини-админка на vanilla JS (/admin)
app.mount("/admin", StaticFiles(directory=str(STATIC_DIR), html=True), name="admin")


@app.get("/", tags=["system"])
def root() -> dict[str, str]:
    """Краткая навигация по доступным интерфейсам сервиса."""
    return {
        "service": settings.app_name,
        "docs": "/docs",
        "graphql": "/graphql",
        "admin": "/admin",
    }