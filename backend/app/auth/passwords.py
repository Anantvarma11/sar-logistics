"""Password rules, and hashing with Argon2id."""

import secrets
from functools import lru_cache
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128

# 19 MiB, 2 iterations, parallelism 1. PasswordHasher uses Argon2id.
_hasher = PasswordHasher(time_cost=2, memory_cost=19 * 1024, parallelism=1)

# Checked when the username is unknown, so that the response takes just as long.
_UNKNOWN_USER_HASH = _hasher.hash(secrets.token_urlsafe(32))


@lru_cache
def common_passwords() -> frozenset[str]:
    return frozenset(Path(__file__).with_name("common_passwords.txt").read_text().split())


def password_problem(password: str, username: str) -> str | None:
    """The one rule for every place that sets a password. None when it is acceptable."""
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"The password needs at least {MIN_PASSWORD_LENGTH} characters."
    if len(password) > MAX_PASSWORD_LENGTH:
        return f"The password can have at most {MAX_PASSWORD_LENGTH} characters."
    if password.lower() == username.lower():
        return "The password can't be the same as the username."
    if password.lower() in common_passwords():
        return "This password is too common. Choose another one."
    return None


def generate_password() -> str:
    """24 characters that can be typed, from 144 random bits."""
    return secrets.token_urlsafe(18)


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def password_matches(password: str, password_hash: str | None) -> bool:
    try:
        _hasher.verify(password_hash or _UNKNOWN_USER_HASH, password)
    except (VerificationError, InvalidHashError):
        return False
    return password_hash is not None
