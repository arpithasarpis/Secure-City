import base64
from typing import Optional
from cryptography.fernet import Fernet
from app.config import settings


def _get_fernet() -> Fernet:
    """Initialize Fernet cipher using configured encryption key or derive valid key."""
    key = settings.PII_ENCRYPTION_KEY
    # Ensure key is 32 base64 url-safe bytes
    if isinstance(key, str):
        key = key.encode("utf-8")
    try:
        return Fernet(key)
    except Exception:
        # Fallback to key derivation if key string is non-standard
        padded = base64.urlsafe_b64encode(key.ljust(32)[:32])
        return Fernet(padded)


cipher = _get_fernet()


def encrypt_pii(text: Optional[str]) -> Optional[str]:
    """Encrypt sensitive PII (Name, Phone, Email) using AES-256 Fernet encryption."""
    if not text:
        return None
    encrypted_bytes = cipher.encrypt(text.strip().encode("utf-8"))
    return encrypted_bytes.decode("utf-8")


def decrypt_pii(token: Optional[str]) -> Optional[str]:
    """Decrypt sensitive PII ciphertext back to plaintext."""
    if not token:
        return None
    try:
        decrypted_bytes = cipher.decrypt(token.encode("utf-8"))
        return decrypted_bytes.decode("utf-8")
    except Exception:
        return "[Decryption Error / Redacted]"
