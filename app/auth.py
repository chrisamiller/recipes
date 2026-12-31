"""Sign-in: one shared household password and a signed cookie that lasts a year per device.

RECIPES_PASSWORD    the password. With none set, nobody can sign in.
RECIPES_SECRET_KEY  signs the cookie (default: a random key saved in the data folder)
RECIPES_API_TOKEN   lets scripts (and Claude) call /api with "Authorization: Bearer <token>"
RECIPES_AUTH=off    turns sign-in off, for local use and tests
"""
import hashlib
import hmac
import os
import secrets
import time

from . import store

COOKIE = "recipes_session"
MAX_AGE = 365 * 24 * 3600
OPEN = ("/login", "/api/login", "/manifest.webmanifest", "/favicon.ico")
MAX_FAILURES, WINDOW = 10, 15 * 60
_failures: dict[str, list[float]] = {}


def enabled() -> bool:
    return os.environ.get("RECIPES_AUTH", "on").lower() != "off"


def _same(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


def _key() -> bytes:
    key = os.environ.get("RECIPES_SECRET_KEY")
    if not key:
        path = store.DATA_DIR / "secret_key"
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(secrets.token_hex(32))
        key = path.read_text().strip()
    # Including the password means that changing it signs every device out.
    return f"{key}|{os.environ.get('RECIPES_PASSWORD', '')}".encode()


def check_password(password: str) -> bool:
    expected = os.environ.get("RECIPES_PASSWORD", "")
    return bool(expected) and _same(password, expected)


def check_token(header: str | None) -> bool:
    token = os.environ.get("RECIPES_API_TOKEN", "").strip()
    return bool(token) and _same(header or "", f"Bearer {token}")


def _sign(issued: str) -> str:
    return hmac.new(_key(), issued.encode(), hashlib.sha256).hexdigest()


def make_cookie() -> str:
    issued = str(int(time.time()))
    return f"{issued}.{_sign(issued)}"


def valid_cookie(value: str | None) -> bool:
    issued, _, sig = (value or "").partition(".")
    return issued.isdecimal() and _same(sig, _sign(issued)) and time.time() - int(issued) < MAX_AGE


def is_open(path: str) -> bool:
    return path in OPEN or path.startswith("/static/")


def _recent(ip: str) -> list[float]:
    return [t for t in _failures.get(ip, []) if time.time() - t < WINDOW]


def locked_out(ip: str) -> bool:
    return len(_recent(ip)) >= MAX_FAILURES


def record_failure(ip: str) -> None:
    if len(_failures) > 10_000:
        _failures.clear()
    _failures[ip] = _recent(ip) + [time.time()]
