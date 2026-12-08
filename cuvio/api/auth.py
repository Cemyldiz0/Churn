"""
Oturum: tek kullanıcı, imzalı çerez.
Parola ortam değişkeninden gelir (CUVIO_AUTH_PASSWORD). Parola yoksa oturum kapalıdır ve API herkese açıktır
(yerel geliştirme ve testler). Çerez HttpOnly olduğundan tarayıcı betikleri okuyamaz; indirme bağlantıları da
aynı çerezle çalışır.
"""
from __future__ import annotations

import hashlib
import hmac
import time

from fastapi import Request

COOKIE = "cuvio_session"
SESSION_SECONDS = 12 * 3600
OPEN_PATHS = ("/api/health", "/api/auth/")      # oturum istemeyen uçlar (sağlık kontrolü + giriş)
MAX_FAILURES = 8                                # bu kadar hatalı denemeden sonra giriş bir süre kilitlenir
LOCK_SECONDS = 300


class Auth:
    def __init__(self, user: str, password: str | None) -> None:
        self.user = user
        self.password = password or None
        # İmza anahtarı paroladan türetilir: yeniden başlatma oturumları düşürmez, parola değişince hepsi geçersiz olur.
        self._key = hashlib.sha256(f"cuvio-session|{user}|{password}".encode()).digest()
        self._failures: dict[str, list[float]] = {}

    @property
    def required(self) -> bool:
        return self.password is not None

    # --- çerez ---
    def _sign(self, expires: int) -> str:
        return hmac.new(self._key, f"{self.user}|{expires}".encode(), hashlib.sha256).hexdigest()

    def issue(self) -> str:
        expires = int(time.time()) + SESSION_SECONDS
        return f"{expires}.{self._sign(expires)}"

    def valid(self, token: str | None) -> bool:
        if not token or "." not in token:
            return False
        raw, sig = token.split(".", 1)
        if not raw.isdigit() or int(raw) < time.time():
            return False
        return hmac.compare_digest(sig, self._sign(int(raw)))

    def authenticated(self, request: Request) -> bool:
        return not self.required or self.valid(request.cookies.get(COOKIE))

    # --- giriş ---
    def locked(self, client: str) -> bool:
        recent = [t for t in self._failures.get(client, []) if t > time.time() - LOCK_SECONDS]
        self._failures[client] = recent
        return len(recent) >= MAX_FAILURES

    def check(self, client: str, username: str, password: str) -> bool:
        ok = (self.required
              and hmac.compare_digest(username.encode(), self.user.encode())
              and hmac.compare_digest(password.encode(), self.password.encode()))
        if ok:
            self._failures.pop(client, None)
        else:
            self._failures.setdefault(client, []).append(time.time())
        return ok


def is_https(request: Request) -> bool:
    """Ters vekil (nginx, tünel) arkasında asıl şema X-Forwarded-Proto başlığındadır."""
    return request.headers.get("x-forwarded-proto", request.url.scheme).split(",")[0].strip() == "https"
