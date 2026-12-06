"""Argon2id password hashing, JWT tokens, token hashing, phone normalization, and TOTP MFA."""

from datetime import datetime, timedelta, timezone
import hashlib
import re
import secrets
from typing import Any
import uuid

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError
import bcrypt
import jwt
import pyotp

from app.core.config import get_settings
from app.core.exceptions import AppException, UnauthorizedError

_argon2_hasher = PasswordHasher(
    type=Type.ID,
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
)

INDIAN_MOBILE_REGEX = re.compile(r"^(?:\+91|91|0)?([6-9]\d{9})$")


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _argon2_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id (or legacy bcrypt) hash."""
    if password_hash.startswith("$argon2"):
        try:
            return _argon2_hasher.verify(password_hash, plain_password)
        except VerifyMismatchError:
            return False
    if password_hash.startswith("$2"):
        try:
            return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
        except ValueError:
            return False
    return False


def validate_password_strength(password: str) -> None:
    """Enforce enterprise password complexity rules."""
    errors: list[str] = []
    if len(password) < 8:
        errors.append("at least 8 characters")
    if not any(c.isupper() for c in password):
        errors.append("at least one uppercase letter")
    if not any(c.islower() for c in password):
        errors.append("at least one lowercase letter")
    if not any(c.isdigit() for c in password):
        errors.append("at least one digit")
    if not any(not c.isalnum() for c in password):
        errors.append("at least one special character")

    if errors:
        raise AppException(
            "Password must contain " + ", ".join(errors) + ".",
            status_code=422,
            error_code="WEAK_PASSWORD",
        )


def normalize_indian_mobile(raw_phone: str) -> str:
    """Normalize and validate an Indian mobile number to +91XXXXXXXXXX format."""
    cleaned = re.sub(r"[\s\-()]+", "", raw_phone.strip())
    match = INDIAN_MOBILE_REGEX.match(cleaned)
    if not match:
        raise AppException(
            "Enter a valid 10-digit Indian mobile number starting with 6, 7, 8, or 9.",
            status_code=422,
            error_code="INVALID_MOBILE_NUMBER",
        )
    return f"+91{match.group(1)}"


def generate_opaque_token(num_bytes: int = 32) -> str:
    """Generate a cryptographically random URL-safe token."""
    return secrets.token_urlsafe(num_bytes)


def hash_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest before persisting tokens to the database."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_application_reference() -> str:
    """Generate a readable TNPSC application reference ID."""
    year = datetime.now(timezone.utc).year
    suffix = secrets.token_hex(3).upper()
    return f"TNPSC-{year}-{suffix}"


def create_access_token(
    subject: str,
    *,
    session_id: str,
    roles: list[str],
    permissions: list[str],
    account_status: str,
    email_verified: bool,
    mfa_verified: bool = True,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a short-lived signed JWT access token bound to a server-side session."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    payload: dict[str, Any] = {
        "sub": subject,
        "sid": session_id,
        "jti": str(uuid.uuid4()),
        "roles": roles,
        "permissions": permissions,
        "status": account_status,
        "email_verified": email_verified,
        "mfa_verified": mfa_verified,
        "exp": expire,
        "iat": now,
    }
    return jwt.encode(payload, settings.jwt_signing_key, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a signed JWT access token."""
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_signing_key, algorithms=[settings.ALGORITHM])
        if not isinstance(payload, dict) or "sub" not in payload or "sid" not in payload:
            raise UnauthorizedError("Invalid authentication token payload.")
        return payload
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Authentication token has expired.") from exc
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid authentication token.") from exc


def generate_totp_secret() -> str:
    """Generate a base32 TOTP secret for administrator MFA."""
    return pyotp.random_base32()


def get_totp_provisioning_uri(secret: str, email: str) -> str:
    """Return otpauth:// URI for authenticator apps."""
    settings = get_settings()
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=settings.APP_NAME)


def verify_totp_code(secret: str, code: str) -> bool:
    """Validate a 6-digit TOTP MFA code with +/- 1 step tolerance."""
    cleaned = code.strip().replace(" ", "")
    if not cleaned.isdigit():
        return False
    return pyotp.TOTP(secret).verify(cleaned, valid_window=1)
