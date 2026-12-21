"""Security helpers: password hashing, validation, and safe filename handling."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from pathlib import Path
from typing import Tuple

_PBKDF2_ALGO = "sha256"
_PBKDF2_ITERATIONS = 260_000
_SALT_BYTES = 16


def hash_password(password: str) -> str:
    """Hash a password securely using PBKDF2-HMAC-SHA256 with a random salt.

    Stored format: `pbkdf2_sha256$<iterations>$<salt_hex>$<digest_hex>`
    """
    if not password:
        raise ValueError("Password cannot be empty.")
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        _PBKDF2_ALGO, password.encode("utf-8"), salt, _PBKDF2_ITERATIONS
    )
    return f"pbkdf2_{_PBKDF2_ALGO}${_PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored PBKDF2 hash in constant time."""
    if not password or not stored_hash:
        return False
    try:
        scheme, iter_str, salt_hex, digest_hex = stored_hash.split("$", 3)
        if scheme != f"pbkdf2_{_PBKDF2_ALGO}":
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac(
            _PBKDF2_ALGO, password.encode("utf-8"), salt, iterations
        )
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def validate_password_strength(password: str) -> Tuple[bool, str]:
    """Validate admin password strength with beginner-friendly messages."""
    if not password:
        return False, "Password is required."
    if len(password) < 6:
        return False, "Password must be at least 6 characters long."
    if len(password) > 128:
        return False, "Password must be 128 characters or fewer."
    if password.strip() != password:
        return False, "Password should not start or end with spaces."
    has_alpha = any(ch.isalpha() for ch in password)
    has_digit = any(ch.isdigit() for ch in password)
    if not (has_alpha and has_digit):
        return False, "Password must include at least one letter and one number."
    return True, ""


def safe_filename(name: str, fallback: str = "file") -> str:
    """Sanitize a filename so it cannot contain path traversal characters."""
    base = Path(name).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned or fallback
