"""Stateless signed session tokens: base64(user_id:expires_at).hmac_sha256."""

import base64
import hashlib
import hmac
import time
from uuid import UUID

SESSION_COOKIE_NAME = "foodics_session"

# Logged-out tokens, kept until they would have expired anyway. In-process: with several backend
# replicas a shared store (or a users.session_version column) would be needed.
_revoked_until: dict[str, float] = {}


def _token_key(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def revoke_session_token(token: str, secret: str) -> None:
    if read_session_token(token, secret) is None:
        return
    encoded_payload = token.split(".", 1)[0]
    payload = base64.urlsafe_b64decode(encoded_payload + "=" * (-len(encoded_payload) % 4)).decode()
    now = time.time()
    for key, until in list(_revoked_until.items()):
        if until < now:
            del _revoked_until[key]
    _revoked_until[_token_key(token)] = int(payload.split(":", 1)[1])


def _sign(payload: bytes, secret: str) -> str:
    digest = hmac.new(secret.encode(), payload, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def create_session_token(user_id: UUID, secret: str, lifetime_seconds: int) -> str:
    expires_at = int(time.time()) + lifetime_seconds
    payload = f"{user_id}:{expires_at}".encode()
    encoded_payload = base64.urlsafe_b64encode(payload).decode().rstrip("=")
    return f"{encoded_payload}.{_sign(payload, secret)}"


def read_session_token(token: str, secret: str) -> UUID | None:
    if _token_key(token) in _revoked_until:
        return None
    try:
        encoded_payload, signature = token.split(".", 1)
        payload = base64.urlsafe_b64decode(encoded_payload + "=" * (-len(encoded_payload) % 4))
        if not hmac.compare_digest(signature, _sign(payload, secret)):
            return None
        user_id_text, expires_at_text = payload.decode().split(":", 1)
        if int(expires_at_text) < time.time():
            return None
        return UUID(user_id_text)
    except (ValueError, UnicodeDecodeError):
        return None
