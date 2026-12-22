"""Тесты политики стойкости паролей и хэширования Argon2id."""

import pytest

from app.core.passwords import (
    WeakPasswordError,
    hash_password,
    validate_policy,
    verify_password,
)


def test_short_password_rejected():
    with pytest.raises(WeakPasswordError):
        validate_policy("Ab1!short")


def test_weak_dictionary_password_rejected():
    with pytest.raises(WeakPasswordError):
        validate_policy("password123456", user_inputs=["alice@example.com"])


def test_password_similar_to_email_rejected():
    with pytest.raises(WeakPasswordError):
        validate_policy(
            "alice.ivanova@example.com",
            user_inputs=["alice.ivanova@example.com"],
        )


def test_strong_password_accepted_and_verified():
    strong = "Correct!Horse#Battery99Vault"
    validate_policy(strong, user_inputs=["alice@example.com"])

    hashed = hash_password(strong)
    assert hashed.startswith("$argon2id$")
    assert hashed != strong
    assert verify_password(strong, hashed) is True
    assert verify_password("WrongPassword!12345", hashed) is False