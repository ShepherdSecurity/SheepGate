"""Pure sign-in rules: allow-list, signed session cookies, bearer tokens. No network, no FastAPI."""
import base64
import hashlib
import hmac
import json
import time

SESSION_COOKIE = "sg_session"
# ~6 months, like SheepImages (MAX_AGE = 180 days). Signing out still ends it at once.
SESSION_SECONDS = 180 * 24 * 3600
# Cookie flags (spec: HttpOnly, Secure, SameSite=Lax)
COOKIE_FLAGS = {"httponly": True, "secure": True, "samesite": "lax", "path": "/"}
# Open without signing in: only the health check and the sign-in routes.
PUBLIC_PREFIXES = ("/health", "/auth/")
GOOGLE_SCOPES = "openid email profile"


def parse_allowed_emails(raw: str) -> frozenset:
    """'a@x.mn, B@x.mn' -> {'a@x.mn', 'b@x.mn'}."""
    return frozenset(e.strip().lower() for e in (raw or "").split(",") if e.strip())


def is_allowed(email: str, allowed: frozenset) -> bool:
    return bool(email) and email.strip().lower() in allowed


def is_public_path(path: str) -> bool:
    return any(path == p.rstrip("/") or path.startswith(p) for p in PUBLIC_PREFIXES)


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def sign_session(email: str, secret: str, now: float = None, ttl: int = SESSION_SECONDS, name: str = "") -> str:
    """Make a tamper-proof cookie value carrying the email and an expiry."""
    now = time.time() if now is None else now
    body = _b64(json.dumps({"e": email.lower(), "n": name[:60], "x": int(now + ttl)}).encode())
    sig = _b64(hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{sig}"


def session_info(value: str, secret: str, now: float = None):
    """Return {"email","name"} if the cookie is genuine and not expired, else None."""
    if not value or not secret or value.count(".") != 1:
        return None
    body, sig = value.split(".")
    good = _b64(hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, good):
        return None
    try:
        data = json.loads(_unb64(body))
    except ValueError:
        return None
    now = time.time() if now is None else now
    if not isinstance(data, dict) or data.get("x", 0) < now:
        return None
    return {"email": data.get("e") or "", "name": data.get("n") or ""}


def verify_session(value: str, secret: str, now: float = None):
    """Return the email if the cookie is genuine and not expired, else None."""
    info = session_info(value, secret, now)
    return info["email"] if info else None


def bearer_ok(header: str, token: str) -> bool:
    """Machine-to-machine check (SheepBook, AI OS agent): 'Bearer <token>' vs the .env token."""
    if not token or not header or not header.startswith("Bearer "):
        return False
    return hmac.compare_digest(header[7:].strip(), token)
