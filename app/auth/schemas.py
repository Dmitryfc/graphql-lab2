"""Pydantic-схемы для REST-эндпоинтов аутентификации."""

from pydantic import BaseModel, ConfigDict, EmailStr


class Credentials(BaseModel):
    """Входные данные для регистрации и входа."""

    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    """Ответ с выданным JWT access-токеном."""

    access_token: str
    token_type: str = "bearer"


class UserMeResponse(BaseModel):
    """Краткая информация о текущем авторизованном пользователе."""

    id: int
    email: EmailStr
    is_admin: bool

    model_config = ConfigDict(from_attributes=True)