"""Primitive di sicurezza: nessun segreto di produzione incorporato nel codice."""
import hashlib
import hmac
import os
import re
import secrets
import threading
import time
from collections import defaultdict, deque

from cryptography.fernet import Fernet
from fastapi import HTTPException, Request


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


_password_capacity = threading.BoundedSemaphore(3)


def _derive(password: str, salt: str):
    if not _password_capacity.acquire(blocking=False):
        raise HTTPException(429, "Accessi in corso. Riprova tra poco.", headers={"Retry-After": "5"})
    try:
        return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=32768,
                              r=8, p=1, maxmem=64 * 1024 * 1024, dklen=32)
    finally:
        _password_capacity.release()


def password_hash(password: str) -> str:
    salt = secrets.token_hex(16)
    key = _derive(password, salt)
    return f"scrypt${salt}${key.hex()}"


def password_matches(password: str, encoded: str) -> bool:
    try:
        algorithm, salt, expected = encoded.split("$")
        if algorithm != 'scrypt':
            return False
        actual = _derive(password, salt)
        return hmac.compare_digest(actual.hex(), expected)
    except (ValueError, TypeError):
        return False


def normalized_email(value: str) -> str:
    value = value.strip().lower()
    if len(value) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
        raise HTTPException(422, "Indirizzo email non valido")
    return value


def cipher() -> Fernet:
    key = os.getenv("HEALTH_ENCRYPTION_KEY")
    if not key:
        raise HTTPException(503, "Cifratura del portale non configurata")
    return Fernet(key.encode())


def cf_values(value: str) -> tuple[str, str]:
    value = value.strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{16}", value):
        raise HTTPException(422, "Il codice fiscale deve avere 16 caratteri alfanumerici")
    secret = os.getenv("HEALTH_CF_HMAC_KEY", "")
    if len(secret) < 32:
        raise HTTPException(503, "Indice identificativo non configurato")
    return hmac.new(secret.encode(), value.encode(), hashlib.sha256).hexdigest(), cipher().encrypt(value.encode()).decode()


class RateLimiter:
    """Protezione locale al processo; quote economiche persistenti sono separate."""
    def __init__(self):
        self._lock = threading.Lock()
        self._events = defaultdict(deque)
        self._last_cleanup = 0.0

    def check(self, key: str, limit: int, period: int = 60):
        now = time.monotonic()
        with self._lock:
            if now - self._last_cleanup > 60:
                # Tutte le finestre in uso sono <= 1 ora; limita la memoria delle chiavi scadute.
                for old in list(self._events):
                    if not self._events[old] or self._events[old][-1] < now - 3600:
                        del self._events[old]
                self._last_cleanup = now
            events = self._events[key]
            while events and events[0] <= now - period:
                events.popleft()
            if len(events) >= limit:
                raise HTTPException(429, "Troppe richieste. Riprova tra poco.", headers={"Retry-After": str(period)})
            events.append(now)


limiter = RateLimiter()


def client_key(request: Request) -> str:
    # Uvicorn accetta forwarded headers soltanto dal proxy loopback configurato.
    return request.client.host if request.client else "unknown"


def check_origin(request: Request):
    origin = request.headers.get("origin")
    expected = os.getenv("HEALTH_PUBLIC_ORIGIN", "http://127.0.0.1:8046")
    if origin != expected:
        raise HTTPException(403, "Origine della richiesta non consentita")
