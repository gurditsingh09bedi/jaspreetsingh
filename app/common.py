"""Shared helpers: templates, flash messages, money, uploads, zodiac data."""
import re
import secrets
from datetime import date, datetime
from pathlib import Path

from markupsafe import Markup, escape
from starlette.requests import Request
from starlette.responses import RedirectResponse
from starlette.templating import Jinja2Templates

from . import auth, db, realtime
from .config import BASE_DIR, CURRENCY_SYMBOL, MAX_UPLOAD_MB, SITE_NAME, UPLOAD_DIR, ice_servers
from . import payments

templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

ZODIAC = [
    # sign, symbol, dates, element, (start month, start day)
    ("aries", "♈\ufe0e", "Mar 21 – Apr 19", "Fire", (3, 21)),
    ("taurus", "♉\ufe0e", "Apr 20 – May 20", "Earth", (4, 20)),
    ("gemini", "♊\ufe0e", "May 21 – Jun 20", "Air", (5, 21)),
    ("cancer", "♋\ufe0e", "Jun 21 – Jul 22", "Water", (6, 21)),
    ("leo", "♌\ufe0e", "Jul 23 – Aug 22", "Fire", (7, 23)),
    ("virgo", "♍\ufe0e", "Aug 23 – Sep 22", "Earth", (8, 23)),
    ("libra", "♎\ufe0e", "Sep 23 – Oct 22", "Air", (9, 23)),
    ("scorpio", "♏\ufe0e", "Oct 23 – Nov 21", "Water", (10, 23)),
    ("sagittarius", "♐\ufe0e", "Nov 22 – Dec 21", "Fire", (11, 22)),
    ("capricorn", "♑\ufe0e", "Dec 22 – Jan 19", "Earth", (12, 22)),
    ("aquarius", "♒\ufe0e", "Jan 20 – Feb 18", "Air", (1, 20)),
    ("pisces", "♓\ufe0e", "Feb 19 – Mar 20", "Water", (2, 19)),
]
SIGNS = {z[0]: {"sign": z[0], "name": z[0].title(), "symbol": z[1], "dates": z[2], "element": z[3]} for z in ZODIAC}


def sun_sign(d: date) -> str:
    md = (d.month, d.day)
    ordered = sorted(ZODIAC, key=lambda z: z[4])
    sign = "capricorn"
    for z in ordered:
        if md >= z[4]:
            sign = z[0]
    return sign


def money(pence: int | None) -> str:
    pence = pence or 0
    if pence == 0:
        return "Free"
    return f"{CURRENCY_SYMBOL}{pence / 100:,.2f}".replace(".00", "")


def to_pence(value: str) -> int:
    try:
        return max(0, round(float(str(value).replace(",", "").strip() or 0) * 100))
    except ValueError:
        return 0


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or secrets.token_hex(3)


def unique_slug(table: str, text: str, exclude_id: int | None = None) -> str:
    base = slugify(text)
    slug, n = base, 2
    while True:
        row = db.one(f"SELECT id FROM {table} WHERE slug = ?", (slug,))
        if not row or row["id"] == exclude_id:
            return slug
        slug = f"{base}-{n}"
        n += 1


def nl2br(text: str | None) -> Markup:
    return Markup("<br>".join(escape(text or "").split("\n")))


def fmt_dt(value: str | None, fmt: str = "%d %b %Y, %H:%M") -> str:
    if not value:
        return ""
    try:
        return datetime.fromisoformat(value).strftime(fmt)
    except ValueError:
        return value


def embed_url(url: str) -> str:
    """Turn YouTube/Vimeo watch links into embeddable URLs."""
    if not url:
        return ""
    m = re.search(r"(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/)([\w-]{6,})", url)
    if m:
        return f"https://www.youtube-nocookie.com/embed/{m.group(1)}"
    m = re.search(r"vimeo\.com/(\d+)", url)
    if m:
        return f"https://player.vimeo.com/video/{m.group(1)}"
    return url


templates.env.filters.update(money=money, nl2br=nl2br, dt=fmt_dt, embed=embed_url)
templates.env.globals.update(SITE_NAME=SITE_NAME, SIGNS=SIGNS, CURRENCY_SYMBOL=CURRENCY_SYMBOL)


# ---------- flash ----------
def flash(request: Request, message: str, kind: str = "ok") -> None:
    request.session.setdefault("_flash", []).append({"m": message, "k": kind})


def pop_flashes(request: Request) -> list[dict]:
    return request.session.pop("_flash", [])


def cart_count(request: Request) -> int:
    return sum(i["qty"] for i in request.session.get("cart", []))


def render(request: Request, name: str, ctx: dict | None = None, status: int = 200):
    user = auth.current_user(request)
    unread = 0
    if user:
        if user["role"] == "admin":
            unread = db.scalar("SELECT COALESCE(SUM(admin_unread),0) FROM conversations") or 0
        else:
            unread = db.scalar("SELECT user_unread FROM conversations WHERE user_id = ?", (user["id"],)) or 0
    admin = auth.admin_user()
    base = {
        "user": user,
        "csrf": auth.csrf_token(request),
        "flashes": pop_flashes(request),
        "settings": db.get_settings(),
        "cart_count": cart_count(request),
        "unread": unread,
        "admin_online": realtime.is_online(admin["id"]) if admin else False,
        "stripe_enabled": payments.enabled(),
        "ice_servers": ice_servers(),
        "path": request.url.path,
    }
    base.update(ctx or {})
    return templates.TemplateResponse(request, name, base, status_code=status)


def redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


ALLOWED_IMG = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


async def save_upload(upload) -> str | None:
    """Save an uploaded image; returns its public URL or None."""
    if not upload or not getattr(upload, "filename", ""):
        return None
    ext = Path(upload.filename).suffix.lower()
    if ext not in ALLOWED_IMG:
        return None
    data = await upload.read()
    if not data or len(data) > MAX_UPLOAD_MB * 1024 * 1024:
        return None
    name = f"{secrets.token_hex(8)}{ext}"
    (UPLOAD_DIR / name).write_bytes(data)
    return f"/uploads/{name}"
