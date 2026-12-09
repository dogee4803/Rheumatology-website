import hashlib
import hmac
import secrets

from app.core.config import settings
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from email_validator import validate_email

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
)


def hash_password(password: str) -> str:
    """Hash a password using Argon2id."""
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password against its stored hash."""
    try:
        return password_hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def needs_password_rehash(password_hash: str) -> bool:
    """Check whether the password hash needs to be updated."""
    return password_hasher.check_needs_rehash(password_hash)


def normalize_email(email: str) -> str:
    """Validate and normalize an email address."""
    result = validate_email(
        email.strip(),
        check_deliverability=False,
    )
    return result.normalized.lower()


def hash_email(email: str) -> bytes:
    """Generate a deterministic HMAC-SHA256 email hash."""
    normalized_email = normalize_email(email)

    return hmac.new(
        key=settings.EMAIL_HASH_KEY.encode("utf-8"),
        msg=normalized_email.encode("utf-8"),
        digestmod=hashlib.sha256,
    ).digest()

def generate_session_token() -> str:
    """Generate a cryptographically secure session token."""
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> bytes:
    """Hash a session token before storing it."""
    return hashlib.sha256(
        token.encode("utf-8")
    ).digest()
