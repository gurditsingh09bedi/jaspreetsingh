"""Password hashing, sessions, CSRF and access-control helpers."""
import functools
import hashlib
import hmac
import secrets

from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import RedirectResponse

from . import db

PBKDF2_ROUNDS = 260_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), PBKDF2_ROUNDS).hex()
    return f"pbkdf2_sha256${PBKDF2_ROUNDS}${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, rounds, salt, digest = stored.split("$")
        test = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(rounds)).hex()
        return hmac.compare_digest(test, digest)
    except (ValueError, AttributeError):
        return False


def current_user(request: Request) -> dict | None:
    if "_user" in request.scope:
        return request.scope["_user"]
    uid = request.session.get("uid")
    user = db.one("SELECT * FROM users WHERE id = ?", (uid,)) if uid else None
    request.scope["_user"] = user
    return user


def login(request: Request, user: dict) -> None:
    request.session.clear()
    request.session["uid"] = user["id"]
    request.session["csrf"] = secrets.token_urlsafe(24)
    request.scope["_user"] = user


def logout(request: Request) -> None:
    request.session.clear()
    request.scope["_user"] = None


# ---------- CSRF ----------
def csrf_token(request: Request) -> str:
    token = request.session.get("csrf")
    if not token:
        token = secrets.token_urlsafe(24)
        request.session["csrf"] = token
    return token


async def check_csrf(request: Request, form=None) -> None:
    expected = request.session.get("csrf")
    supplied = request.headers.get("x-csrf-token")
    if not supplied and form is not None:
        supplied = form.get("csrf")
    if not expected or not supplied or not hmac.compare_digest(str(expected), str(supplied)):
        raise HTTPException(403, "Your session expired. Please refresh the page and try again.")


# ---------- decorators ----------
def login_required(handler):
    @functools.wraps(handler)
    async def wrapper(request: Request):
        if not current_user(request):
            return RedirectResponse(f"/login?next={request.url.path}", status_code=303)
        return await handler(request)

    return wrapper


def admin_required(handler):
    @functools.wraps(handler)
    async def wrapper(request: Request):
        user = current_user(request)
        if not user:
            return RedirectResponse(f"/login?next={request.url.path}", status_code=303)
        if user["role"] != "admin":
            raise HTTPException(403, "Admins only.")
        return await handler(request)

    return wrapper


def admin_user() -> dict | None:
    return db.one("SELECT * FROM users WHERE role = 'admin' ORDER BY id LIMIT 1")
