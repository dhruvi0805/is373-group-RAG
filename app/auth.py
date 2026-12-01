"""Reviewer passwords and sign-in cookies, using only the standard library."""

import base64
import hashlib
import hmac
import secrets
import time

COOKIE = "reviewer"
LIFETIME = 8 * 60 * 60  # seconds a sign-in lasts


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return "scrypt$" + base64.b64encode(salt + digest).decode()


def check_password(password: str, stored: str) -> bool:
    try:
        raw = base64.b64decode(stored.split("$", 1)[1])
    except (IndexError, ValueError):
        return False
    salt, expected = raw[:16], raw[16:]
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return hmac.compare_digest(digest, expected)


def _sign(value: str, secret: str) -> str:
    return hmac.new(secret.encode(), value.encode(), hashlib.sha256).hexdigest()


def make_cookie(username: str, secret: str, now: float | None = None) -> str:
    value = f"{username}|{int((time.time() if now is None else now) + LIFETIME)}"
    return f"{value}|{_sign(value, secret)}"


def read_cookie(cookie: str | None, secret: str, now: float | None = None):
    """Return the reviewer's username, or None if the cookie is missing or bad."""
    if not cookie or cookie.count("|") != 2:
        return None
    username, expires, signature = cookie.split("|")
    if not hmac.compare_digest(signature, _sign(f"{username}|{expires}", secret)):
        return None
    if not expires.isdigit() or int(expires) < (time.time() if now is None else now):
        return None
    return username
