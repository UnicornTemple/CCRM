"""Password hashing, stateless JWT tokens and login throttling.

Only the Python standard library is used for cryptography primitives so the
service has a small dependency surface and no native crypto build step.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone

from .config import settings

PBKDF2_ITERATIONS = 260_000
ROLE_RANK = {"VIEWER": 1, "OFFICER": 2, "MANAGER": 3, "ADMIN": 4}


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations, salt_hex, digest_hex = encoded.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
        )
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def create_access_token(subject: str, role: str, minutes: int | None = None) -> tuple[str, int]:
    expires_in = (minutes or settings.access_token_minutes) * 60
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": subject,
        "role": role,
        "iat": now,
        "exp": now + expires_in,
        "jti": secrets.token_urlsafe(8),
        "iss": "nexus-ccrm",
    }
    signing_input = f"{_b64encode(json.dumps(header, separators=(',', ':')).encode())}." \
                    f"{_b64encode(json.dumps(payload, separators=(',', ':')).encode())}"
    signature = hmac.new(settings.secret_key.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256).digest()
    return f"{signing_input}.{_b64encode(signature)}", expires_in


def decode_access_token(token: str) -> dict:
    """Decode and verify a token. Raises ``ValueError`` when invalid/expired."""
    try:
        header_b64, payload_b64, signature_b64 = token.split(".")
        signing_input = f"{header_b64}.{payload_b64}"
        expected = hmac.new(
            settings.secret_key.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256
        ).digest()
        if not hmac.compare_digest(expected, _b64decode(signature_b64)):
            raise ValueError("Invalid token signature")
        header = json.loads(_b64decode(header_b64))
        if header.get("alg") != "HS256":
            raise ValueError("Unsupported token algorithm")
        payload = json.loads(_b64decode(payload_b64))
        if int(payload.get("exp", 0)) < int(time.time()):
            raise ValueError("Token has expired")
        if not payload.get("sub"):
            raise ValueError("Token is missing subject")
        return payload
    except (ValueError, KeyError, json.JSONDecodeError, TypeError) as exc:
        raise ValueError(str(exc) or "Invalid token") from exc


class LoginThrottle:
    """Small in-process sliding-window throttle for failed logins.

    A shared Redis counter can replace this in horizontally scaled deployments;
    the interface intentionally mirrors that shape.
    """

    def __init__(self, limit: int, window_seconds: int = 300) -> None:
        self.limit = limit
        self.window = window_seconds
        self._attempts: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> list[float]:
        bucket = [stamp for stamp in self._attempts.get(key, []) if now - stamp < self.window]
        if bucket:
            self._attempts[key] = bucket
        else:
            self._attempts.pop(key, None)
        return bucket

    def is_blocked(self, key: str) -> bool:
        with self._lock:
            return len(self._prune(key, time.time())) >= self.limit

    def record_failure(self, key: str) -> None:
        with self._lock:
            now = time.time()
            bucket = self._prune(key, now)
            bucket.append(now)
            self._attempts[key] = bucket

    def record_success(self, key: str) -> None:
        with self._lock:
            self._attempts.pop(key, None)


login_throttle = LoginThrottle(settings.login_attempts_per_5min)


def token_expiry_iso(expires_in: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=expires_in)).isoformat()
