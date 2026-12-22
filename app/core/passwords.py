"""Хэширование паролей (Argon2id + pepper) и проверка стойкости (zxcvbn)."""

from collections.abc import Iterable
from typing import Optional

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from zxcvbn import zxcvbn

from app.config import settings

# Параметры Argon2id по рекомендациям OWASP (64 MiB памяти, 2 итерации, 2 потока)
_password_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


class WeakPasswordError(ValueError):
    """Исключение при несоответствии пароля политике безопасности."""


def _with_pepper(password: str) -> str:
    """Добавляет глобальный секрет (pepper) из переменных окружения."""
    return f"{password}{settings.password_pepper}"


def validate_policy(
    password: str,
    user_inputs: Optional[Iterable[str]] = None,
) -> None:
    """Проверяет минимальную длину пароля и его стойкость через zxcvbn (score >= 3)."""
    if len(password) < settings.password_min_length:
        raise WeakPasswordError(
            f"Пароль слишком короткий: минимум {settings.password_min_length} символов."
        )

    # zxcvbn ограничивает длину анализируемой строки (берём первые 72 символа для оценки)
    inputs = [str(item) for item in (user_inputs or []) if item]
    result = zxcvbn(password[:72], user_inputs=inputs)
    score = int(result.get("score", 0))

    if score < 3:
        feedback = result.get("feedback") or {}
        warning = feedback.get("warning") or ""
        suggestions = " ".join(feedback.get("suggestions") or [])
        hint = f" {warning} {suggestions}".strip()
        raise WeakPasswordError(
            f"Слишком слабый пароль (оценка zxcvbn: {score}/4, требуется >= 3)."
            + (f" Подсказка: {hint}" if hint else "")
        )


def hash_password(password: str) -> str:
    """Возвращает Argon2id-хэш от (password + pepper)."""
    return _password_hasher.hash(_with_pepper(password))


def verify_password(password: str, hashed: str) -> bool:
    """Проверяет соответствие пароля сохранённому Argon2id-хэшу."""
    try:
        return _password_hasher.verify(hashed, _with_pepper(password))
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False