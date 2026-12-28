"""Hermeticism — application entry point.  Run:  python run.py"""
import contextlib

from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.middleware.sessions import SessionMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles

from . import auth, db
from .common import render
from .config import ADMIN_EMAIL, ADMIN_NAME, ADMIN_PASSWORD, BASE_DIR, DEBUG, SECRET_KEY, SITE_URL, UPLOAD_DIR
from . import routes_admin, routes_chat, routes_learn, routes_public, routes_shop


def ensure_admin() -> None:
    if not db.one("SELECT id FROM users WHERE role = 'admin'"):
        db.run(
            "INSERT INTO users(name, email, password_hash, role, created_at) VALUES(?,?,?,?,?)",
            (ADMIN_NAME, ADMIN_EMAIL.lower(), auth.hash_password(ADMIN_PASSWORD), "admin", db.now()),
        )


@contextlib.asynccontextmanager
async def lifespan(app):
    db.init_db()
    ensure_admin()
    _auto_seed()
    yield


def _auto_seed() -> None:
    """First start only: load starter products, courses and horoscopes so the site isn't empty.
    Runs once (remembered in settings), so items Jaspreet deletes later never come back."""
    if db.one("SELECT value FROM settings WHERE key = 'seeded'"):
        return
    try:
        import sys
        sys.path.insert(0, str(BASE_DIR))
        import seed  # project-root seed.py
        seed.seed(demo=False)
    except Exception as exc:  # never block startup
        print("Starter content not loaded:", exc)
    db.set_setting("seeded", "1")


async def http_error(request: Request, exc: HTTPException):
    wants_json = request.url.path.startswith("/api/") or "application/json" in request.headers.get("accept", "")
    if wants_json:
        return JSONResponse({"error": exc.detail}, status_code=exc.status_code)
    titles = {401: "Please log in", 403: "Not allowed", 404: "Page not found"}
    return render(request, "error.html", {"code": exc.status_code, "title": titles.get(exc.status_code, "Something went wrong"), "detail": exc.detail}, exc.status_code)


async def server_error(request: Request, exc: Exception):
    if DEBUG:
        raise exc
    return render(request, "error.html", {"code": 500, "title": "Something went wrong", "detail": "Please try again in a moment."}, 500)


routes = (
    routes_public.routes
    + routes_shop.routes
    + routes_learn.routes
    + routes_chat.routes
    + routes_admin.routes
    + [
        Mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static"),
        Mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads"),
    ]
)

app = Starlette(
    debug=DEBUG,
    routes=routes,
    middleware=[
        Middleware(
            SessionMiddleware,
            secret_key=SECRET_KEY,
            session_cookie="jassura_session",
            max_age=60 * 60 * 24 * 30,
            same_site="lax",
            https_only=SITE_URL.startswith("https://"),
        )
    ],
    exception_handlers={HTTPException: http_error, 500: server_error},
    lifespan=lifespan,
)
