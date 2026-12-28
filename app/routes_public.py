"""Portfolio pages, horoscopes, authentication, account and booking."""
import re
from datetime import date

from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.routing import Route

from . import auth, db
from .config import SITE_NAME
from .common import SIGNS, flash, redirect, render, save_upload, sun_sign

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SERVICES = ["Birth chart reading", "Career & finance", "Love & compatibility", "Marriage matching", "Vastu guidance", "Gemstone advice"]


async def home(request: Request):
    products = db.all_("SELECT * FROM products WHERE active = 1 ORDER BY featured DESC, id DESC LIMIT 4")
    courses = db.all_("SELECT * FROM courses WHERE active = 1 ORDER BY featured DESC, id DESC LIMIT 3")
    stats = {
        "students": db.scalar("SELECT COUNT(DISTINCT user_id) FROM enrollments") or 0,
        "certificates": db.scalar("SELECT COUNT(*) FROM certificates WHERE revoked = 0") or 0,
        "courses": db.scalar("SELECT COUNT(*) FROM courses WHERE active = 1") or 0,
    }
    return render(request, "home.html", {"products": products, "courses": courses, "stats": stats, "services": SERVICES})


async def horoscope_index(request: Request):
    rows = {r["sign"]: r for r in db.all_("SELECT * FROM horoscopes")}
    found = None
    dob = request.query_params.get("dob")
    if dob:
        try:
            found = sun_sign(date.fromisoformat(dob))
        except ValueError:
            flash(request, "Please enter a valid date of birth.", "err")
    return render(request, "horoscope.html", {"rows": rows, "found": found, "dob": dob or ""})


async def horoscope_sign(request: Request):
    sign = request.path_params["sign"].lower()
    if sign not in SIGNS:
        raise HTTPException(404)
    row = db.one("SELECT * FROM horoscopes WHERE sign = ?", (sign,))
    return render(request, "horoscope_sign.html", {"s": SIGNS[sign], "h": row})


async def consult(request: Request):
    return render(request, "consult.html", {"services": SERVICES})


# ---------- auth ----------
async def register(request: Request):
    if auth.current_user(request):
        return redirect("/account")
    nxt = request.query_params.get("next", "/account")
    if request.method == "POST":
        form = await request.form()
        await auth.check_csrf(request, form)
        name = (form.get("name") or "").strip()
        email = (form.get("email") or "").strip().lower()
        password = form.get("password") or ""
        errors = []
        if len(name) < 2:
            errors.append("Please enter your full name.")
        if not EMAIL_RE.match(email):
            errors.append("Please enter a valid email address.")
        if len(password) < 8:
            errors.append("Password must be at least 8 characters.")
        if db.one("SELECT id FROM users WHERE email = ?", (email,)):
            errors.append("An account with this email already exists — please log in.")
        if errors:
            return render(request, "auth.html", {"mode": "register", "errors": errors, "form": dict(form), "next": nxt}, 400)
        uid = db.run(
            "INSERT INTO users(name, email, password_hash, phone, dob, created_at) VALUES(?,?,?,?,?,?)",
            (name, email, auth.hash_password(password), (form.get("phone") or "").strip(), form.get("dob") or "", db.now()),
        )
        auth.login(request, db.one("SELECT * FROM users WHERE id = ?", (uid,)))
        flash(request, f"Welcome to {SITE_NAME}, {name.split()[0]}!")
        return redirect(_safe_next(form.get("next") or nxt))
    return render(request, "auth.html", {"mode": "register", "errors": [], "form": {}, "next": nxt})


async def login(request: Request):
    if auth.current_user(request):
        return redirect("/account")
    nxt = request.query_params.get("next", "")
    if request.method == "POST":
        form = await request.form()
        await auth.check_csrf(request, form)
        email = (form.get("email") or "").strip().lower()
        user = db.one("SELECT * FROM users WHERE email = ?", (email,))
        if not user or not auth.verify_password(form.get("password") or "", user["password_hash"]):
            return render(request, "auth.html", {"mode": "login", "errors": ["Incorrect email or password."], "form": {"email": email}, "next": nxt}, 400)
        auth.login(request, user)
        default = "/admin" if user["role"] == "admin" else "/account"
        return redirect(_safe_next(form.get("next") or default))
    return render(request, "auth.html", {"mode": "login", "errors": [], "form": {}, "next": nxt})


def _safe_next(url: str) -> str:
    return url if url.startswith("/") and not url.startswith("//") else "/account"


async def logout(request: Request):
    if request.method == "POST":
        form = await request.form()
        await auth.check_csrf(request, form)
        auth.logout(request)
    return redirect("/")


# ---------- account ----------
@auth.login_required
async def account(request: Request):
    user = auth.current_user(request)
    if request.method == "POST":
        form = await request.form()
        await auth.check_csrf(request, form)
        db.run(
            "UPDATE users SET name=?, phone=?, dob=?, birth_time=?, birth_place=? WHERE id=?",
            (
                (form.get("name") or user["name"]).strip(),
                (form.get("phone") or "").strip(),
                form.get("dob") or "",
                form.get("birth_time") or "",
                (form.get("birth_place") or "").strip(),
                user["id"],
            ),
        )
        upload = form.get("photo_file")
        if upload is not None and getattr(upload, "filename", ""):
            photo = await save_upload(upload)
            if photo:
                db.run("UPDATE users SET photo=? WHERE id=?", (photo, user["id"]))
            else:
                flash(request, "Photo must be a JPG, PNG or WEBP image under 8 MB.", "err")
                return redirect("/account")
        if form.get("remove_photo"):
            db.run("UPDATE users SET photo='' WHERE id=?", (user["id"],))
        new_pw = form.get("new_password") or ""
        if new_pw:
            if len(new_pw) < 8:
                flash(request, "New password must be at least 8 characters.", "err")
                return redirect("/account")
            db.run("UPDATE users SET password_hash=? WHERE id=?", (auth.hash_password(new_pw), user["id"]))
        flash(request, "Profile saved.")
        return redirect("/account")
    enrollments = db.all_(
        """SELECT e.*, c.title, c.slug, c.image,
                  (SELECT COUNT(*) FROM lessons l WHERE l.course_id = c.id) AS total,
                  (SELECT COUNT(*) FROM lesson_progress p JOIN lessons l ON l.id = p.lesson_id
                    WHERE l.course_id = c.id AND p.user_id = e.user_id) AS done
           FROM enrollments e JOIN courses c ON c.id = e.course_id
           WHERE e.user_id = ? AND e.status = 'active' ORDER BY e.id DESC""",
        (user["id"],),
    )
    orders = db.all_("SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC LIMIT 20", (user["id"],))
    certs = db.all_("SELECT * FROM certificates WHERE user_id = ? AND revoked = 0 ORDER BY id DESC", (user["id"],))
    bookings = db.all_("SELECT * FROM bookings WHERE user_id = ? ORDER BY id DESC LIMIT 10", (user["id"],))
    sign = None
    if user["dob"]:
        try:
            sign = SIGNS[sun_sign(date.fromisoformat(user["dob"]))]
        except ValueError:
            pass
    return render(request, "account.html", {"enrollments": enrollments, "orders": orders, "certs": certs, "bookings": bookings, "sign": sign})


@auth.login_required
async def book(request: Request):
    user = auth.current_user(request)
    form = await request.form()
    await auth.check_csrf(request, form)
    service = (form.get("service") or "").strip()[:80]
    preferred = (form.get("preferred_at") or "").strip()[:40]
    if not service or not preferred:
        flash(request, "Please choose a service and a preferred time.", "err")
        return redirect("/consult")
    db.run(
        "INSERT INTO bookings(user_id, service, preferred_at, notes, created_at) VALUES(?,?,?,?,?)",
        (user["id"], service, preferred, (form.get("notes") or "").strip()[:1000], db.now()),
    )
    flash(request, "Booking request sent! Jaspreet will confirm your slot in chat.")
    return redirect("/account#bookings")


routes = [
    Route("/", home),
    Route("/horoscope", horoscope_index),
    Route("/horoscope/{sign}", horoscope_sign),
    Route("/consult", consult),
    Route("/register", register, methods=["GET", "POST"]),
    Route("/login", login, methods=["GET", "POST"]),
    Route("/logout", logout, methods=["GET", "POST"]),
    Route("/account", account, methods=["GET", "POST"]),
    Route("/book", book, methods=["POST"]),
]
