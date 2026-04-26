"""Fernet encryption for user API keys."""

import base64
import os

from cryptography.fernet import Fernet, InvalidToken

_KEY_ENV = "ENCRYPTION_KEY"


def _get_fernet() -> Fernet:
    raw = os.getenv(_KEY_ENV)
    if not raw:
        raise RuntimeError(
            f"{_KEY_ENV} not set. Generate with: python -c "
            f"\"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\""
        )
    # Ensure 32-byte url-safe base64
    try:
        return Fernet(raw.encode() if isinstance(raw, str) else raw)
    except (ValueError, base64.binascii.Error) as e:
        raise RuntimeError(f"{_KEY_ENV} is malformed: {e}") from e


def encrypt(plaintext: str) -> str:
    """Encrypt a string. Returns base64 ciphertext."""
    return _get_fernet().encrypt(plaintext.encode()).decode()


def decrypt(ciphertext: str) -> str:
    """Decrypt a base64 ciphertext. Raises ValueError on tamper/wrong key."""
    try:
        return _get_fernet().decrypt(ciphertext.encode()).decode()
    except InvalidToken as e:
        raise ValueError("Invalid or tampered ciphertext") from e


def mask(plaintext: str) -> str:
    """Return last-4-chars mask: 'sk-...3F2a'."""
    if not plaintext or len(plaintext) < 4:
        return "****"
    last4 = plaintext[-4:]
    prefix = plaintext[:3] if plaintext.startswith(("sk-", "rk-", "ak-")) else ""
    return f"{prefix}...{last4}" if prefix else f"...{last4}"
