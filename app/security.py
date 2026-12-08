"""Schutzmaßnahmen rund um Anmeldung und Formulare (1.33).

- Bremse gegen Passwort-Raten: nach mehreren Fehlversuchen ist ein Konto für
  eine Weile gesperrt, beim 2FA-Code genauso.
- SECRET_KEY: ein fehlender, zu kurzer oder aus der .env.example übernommener
  Schlüssel wird nicht benutzt, weil damit jeder Sitzungs-Cookies fälschen
  könnte. Stattdessen gibt es einen zufälligen Schlüssel bis zum nächsten
  Neustart, dazu eine Warnung im Log und beim Elite-Admin.
- Schutz gegen fremde Formulare (CSRF): Änderungen (POST usw.) werden nur
  angenommen, wenn der Browser sie von Elite selbst schickt. Geprüft wird das
  über die Kopfzeilen Sec-Fetch-Site bzw. Origin/Referer, die eine fremde
  Website nicht fälschen kann. So braucht kein Formular ein eigenes Token, und
  große Bild-Uploads müssen nicht zwischengespeichert werden.
- Sicherheits-Kopfzeilen für alle Antworten.
"""
import logging
import os
import secrets
import threading
import time
from collections import deque
from urllib.parse import urlsplit

from starlette.datastructures import Headers
from starlette.responses import PlainTextResponse

logger = logging.getLogger("security")

# ------------------------------------------------------------ SECRET_KEY

# Platzhalter aus .env.example, README und älteren Versionen
_PLATZHALTER = {
    "change-me-please",
    "bitte-aendern",
    "bitte-aendern-zu-einem-langen-zufallsstring",
    "changeme",
    "secret",
}
MIN_SECRET_LENGTH = 32


def _load_secret_key():
    value = (os.environ.get("SECRET_KEY") or "").strip()
    if not value:
        return secrets.token_hex(32), "SECRET_KEY fehlt"
    if value.lower() in _PLATZHALTER:
        return secrets.token_hex(32), "SECRET_KEY ist noch der Platzhalter aus der Vorlage"
    if len(value) < MIN_SECRET_LENGTH:
        return secrets.token_hex(32), f"SECRET_KEY ist kürzer als {MIN_SECRET_LENGTH} Zeichen"
    return value, None


SECRET_KEY, SECRET_KEY_PROBLEM = _load_secret_key()


def cookie_secure() -> bool:
    """Session-Cookie nur über HTTPS schicken (COOKIE_SECURE=true). Standard
    ist aus, damit eine Installation ohne HTTPS im Heimnetz weiter funktioniert."""
    return (os.environ.get("COOKIE_SECURE") or "").strip().lower() in ("1", "true", "yes", "ja", "on")


def warn_insecure_config():
    if SECRET_KEY_PROBLEM:
        logger.warning(
            "%s. Elite benutzt bis zum nächsten Neustart einen zufälligen Schlüssel, "
            "nach jedem Neustart muss sich deshalb jeder neu anmelden. Bitte in der .env "
            "einen langen Zufallswert setzen, z. B. mit `openssl rand -hex 32`.",
            SECRET_KEY_PROBLEM,
        )
    if not cookie_secure():
        logger.info("COOKIE_SECURE ist aus: Das Session-Cookie geht auch über http. "
                    "Hinter HTTPS bitte COOKIE_SECURE=true setzen.")


# ------------------------------------------------------- Login-Bremse

MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60
LOCK_SECONDS = 15 * 60


class Throttle:
    """Zählt Fehlversuche je Schlüssel (z. B. Benutzername). Nach MAX_FAILURES
    Fehlversuchen innerhalb von WINDOW_SECONDS ist der Schlüssel LOCK_SECONDS
    lang gesperrt. Liegt nur im Speicher: Elite läuft als ein Prozess, und ein
    Neustart hebt Sperren auf, was hier in Ordnung ist."""

    def __init__(self, max_failures=MAX_FAILURES, window=WINDOW_SECONDS, lock=LOCK_SECONDS, clock=time.monotonic):
        self.max_failures = max_failures
        self.window = window
        self.lock = lock
        self.clock = clock
        self._failures = {}
        self._locked_until = {}
        self._mutex = threading.Lock()

    def locked_for(self, key) -> int:
        """Restliche Sperrzeit in Sekunden, 0 = nicht gesperrt."""
        with self._mutex:
            until = self._locked_until.get(key)
            if until is None:
                return 0
            remaining = until - self.clock()
            if remaining <= 0:
                del self._locked_until[key]
                return 0
            return int(remaining) + 1

    def fail(self, key) -> int:
        """Fehlversuch zählen; gibt die Sperrzeit zurück, falls jetzt gesperrt."""
        now = self.clock()
        with self._mutex:
            q = self._failures.setdefault(key, deque())
            q.append(now)
            while q and q[0] < now - self.window:
                q.popleft()
            if len(q) >= self.max_failures:
                self._locked_until[key] = now + self.lock
                del self._failures[key]
                self._prune(now)
                return self.lock
            return 0

    def reset(self, key):
        with self._mutex:
            self._failures.pop(key, None)
            self._locked_until.pop(key, None)

    def clear(self):
        with self._mutex:
            self._failures.clear()
            self._locked_until.clear()

    def _prune(self, now):
        for k in [k for k, q in self._failures.items() if not q or q[-1] < now - self.window]:
            del self._failures[k]
        for k in [k for k, until in self._locked_until.items() if until <= now]:
            del self._locked_until[k]


login_throttle = Throttle()


def login_key(username: str) -> str:
    return "login:" + (username or "").strip().lower()


def totp_key(user_id) -> str:
    return f"2fa:{user_id}"


def lock_message(seconds: int) -> str:
    minutes = max(1, (seconds + 59) // 60)
    return (f"Zu viele Fehlversuche. Die Anmeldung ist für {minutes} "
            f"{'Minute' if minutes == 1 else 'Minuten'} gesperrt.")


def client_ip(request) -> str:
    return request.client.host if request.client else "?"


# ------------------------------------------------- CSRF und Kopfzeilen

SAFE_METHODS = {"GET", "HEAD", "OPTIONS", "TRACE"}

SECURITY_HEADERS = [
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"SAMEORIGIN"),
    (b"referrer-policy", b"same-origin"),
]


def _host_of(url: str):
    try:
        return urlsplit(url).netloc.lower() or None
    except ValueError:
        return None


def is_same_origin(headers: Headers) -> bool:
    """True, wenn eine ändernde Anfrage von Elite selbst kommt (oder von keinem
    Browser, z. B. curl: der schickt keine Cookies einer fremden Seite mit)."""
    site = headers.get("sec-fetch-site")
    if site:
        # „none“: direkt eingegeben/Lesezeichen, das schickt kein Formular einer fremden Seite
        return site in ("same-origin", "none")
    hosts = {h.strip().lower() for h in (headers.get("host"), headers.get("x-forwarded-host")) if h}
    origin = headers.get("origin")
    if origin:
        return _host_of(origin) in hosts
    referer = headers.get("referer")
    if referer:
        return _host_of(referer) in hosts
    return True


class SecurityMiddleware:
    """Reine ASGI-Middleware: liest den Request-Body nicht an, damit Uploads
    direkt durchgereicht werden."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        if scope["method"] not in SAFE_METHODS and not is_same_origin(Headers(scope=scope)):
            logger.warning("Abgelehnt (CSRF): %s %s", scope["method"], scope.get("path"))
            response = PlainTextResponse(
                "Abgelehnt: Diese Anfrage kam nicht von Elite selbst. "
                "Bitte die Seite neu laden und es noch einmal versuchen.",
                status_code=403,
            )
            await response(scope, receive, send)
            return

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                existing = {k.lower() for k, _ in message.get("headers", [])}
                message.setdefault("headers", [])
                message["headers"] = list(message["headers"]) + [
                    (k, v) for k, v in SECURITY_HEADERS if k not in existing
                ]
            await send(message)

        await self.app(scope, receive, send_with_headers)
