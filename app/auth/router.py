"""REST-эндпоинты аутентификации: /auth/register, /auth/login, /auth/me."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import extract_request_meta, write_event
from app.auth.schemas import Credentials, TokenResponse, UserMeResponse
from app.core.deps import get_current_user
from app.core.jwt import create_access_token
from app.core.passwords import WeakPasswordError, hash_password, validate_policy, verify_password
from app.db.session import get_db
from app.models.user import User

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: Credentials,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Регистрирует нового пользователя и сразу выдаёт access-токен."""
    email = payload.email.strip().lower()
    ip, user_agent = extract_request_meta(request)

    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User with this email already exists",
        )

    try:
        validate_policy(payload.password, user_inputs=[email])
    except WeakPasswordError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    user = User(
        email=email,
        hashed_password=hash_password(payload.password),
        is_active=True,
        is_admin=False,
    )
    db.add(user)
    db.flush()  # Получаем user.id до коммита, чтобы привязать событие аудита

    write_event(
        db,
        "user.created",
        actor_id=user.id,
        ip=ip,
        user_agent=user_agent,
        metadata={"email": email, "via": "rest"},
        commit=False,
    )
    db.commit()

    token = create_access_token(sub=str(user.id))
    return TokenResponse(access_token=token, token_type="bearer")


@router.post("/login", response_model=TokenResponse)
def login(
    payload: Credentials,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Проверяет учётные данные и выдаёт access-токен (или 401 с нейтральным текстом)."""
    email = payload.email.strip().lower()
    ip, user_agent = extract_request_meta(request)

    user = db.scalar(select(User).where(User.email == email))
    password_ok = user is not None and verify_password(payload.password, user.hashed_password)

    if user is None or not user.is_active or not password_ok:
        # Записываем неудачную попытку входа БЕЗ пароля
        write_event(
            db,
            "user.login.failure",
            actor_id=user.id if user is not None else None,
            ip=ip,
            user_agent=user_agent,
            metadata={"email": email},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    write_event(
        db,
        "user.login.success",
        actor_id=user.id,
        ip=ip,
        user_agent=user_agent,
        metadata={"email": email},
    )
    token = create_access_token(sub=str(user.id))
    return TokenResponse(access_token=token, token_type="bearer")


@router.get("/me", response_model=UserMeResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserMeResponse:
    """Возвращает профиль текущего аутентифицированного пользователя."""
    return UserMeResponse.model_validate(current_user)