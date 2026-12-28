"""Jaspreet's admin dashboard: products, courses, lessons, quizzes, orders,
bookings, students, certificates, horoscopes, inbox and site settings."""
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.routing import Route

from . import auth, certificates, db, realtime
from .common import SIGNS, flash, redirect, render, save_upload, to_pence, unique_slug
from .routes_chat import _inbox

ORDER_STATUSES = ["pending", "paid", "shipped", "completed", "cancelled", "refunded"]
BOOKING_STATUSES = ["requested", "confirmed", "done", "cancelled"]


async def _form(request: Request):
    form = await request.form()
    await auth.check_csrf(request, form)
    return form


def _chk(form, key) -> int:
    return 1 if form.get(key) in ("on", "1", "true") else 0


@auth.admin_required
async def dashboard(request: Request):
    stats = {
        "revenue": db.scalar("SELECT COALESCE(SUM(total_pence),0) FROM orders WHERE status IN ('paid','shipped','completed')"),
        "orders": db.scalar("SELECT COUNT(*) FROM orders WHERE status != 'pending'"),
        "to_ship": db.scalar("SELECT COUNT(*) FROM orders WHERE status = 'paid' AND needs_shipping = 1"),
        "students": db.scalar("SELECT COUNT(DISTINCT user_id) FROM enrollments WHERE status='active'"),
        "users": db.scalar("SELECT COUNT(*) FROM users WHERE role='user'"),
        "certs": db.scalar("SELECT COUNT(*) FROM certificates WHERE revoked = 0"),
        "unread": db.scalar("SELECT COALESCE(SUM(admin_unread),0) FROM conversations"),
        "bookings": db.scalar("SELECT COUNT(*) FROM bookings WHERE status='requested'"),
    }
    orders = db.all_("SELECT o.*, u.name FROM orders o JOIN users u ON u.id = o.user_id WHERE o.status != 'pending' ORDER BY o.id DESC LIMIT 8")
    bookings = db.all_("SELECT b.*, u.name FROM bookings b JOIN users u ON u.id = b.user_id WHERE b.status IN ('requested','confirmed') ORDER BY b.id DESC LIMIT 8")
    online = db.all_(f"SELECT id, name FROM users WHERE id IN ({','.join('?' * len(realtime.online_user_ids())) or 'NULL'}) AND role='user'", realtime.online_user_ids())
    return render(request, "admin/dashboard.html", {"stats": stats, "orders": orders, "bookings": bookings, "online": online})


@auth.admin_required
async def inbox(request: Request):
    return render(request, "admin/inbox.html", {"inbox": _inbox()})


# ---------- products ----------
@auth.admin_required
async def products(request: Request):
    rows = db.all_("SELECT * FROM products ORDER BY id DESC")
    return render(request, "admin/products.html", {"rows": rows})


@auth.admin_required
async def product_edit(request: Request):
    pid = request.path_params.get("pid")
    p = db.one("SELECT * FROM products WHERE id = ?", (pid,)) if pid else None
    if pid and not p:
        raise HTTPException(404)
    if request.method == "POST":
        form = await _form(request)
        if form.get("delete") and p:
            db.run("UPDATE products SET active = 0 WHERE id = ?", (p["id"],)) if db.scalar("SELECT COUNT(*) FROM order_items WHERE item_type='product' AND item_id=?", (p["id"],)) else db.run("DELETE FROM products WHERE id = ?", (p["id"],))
            flash(request, "Product removed.")
            return redirect("/admin/products")
        name = (form.get("name") or "").strip()
        if not name:
            flash(request, "Name is required.", "err")
            return redirect(request.url.path)
        image = await save_upload(form.get("image_file")) or (form.get("image") or "").strip()
        values = (
            name, (form.get("category") or "Remedies").strip(), (form.get("short") or "").strip(),
            (form.get("description") or "").strip(), to_pence(form.get("price")), image,
            int(form.get("stock") or 0), _chk(form, "is_digital"), _chk(form, "active"), _chk(form, "featured"),
        )
        if p:
            db.run("UPDATE products SET name=?, category=?, short=?, description=?, price_pence=?, image=?, stock=?, is_digital=?, active=?, featured=? WHERE id=?", values + (p["id"],))
        else:
            db.run("INSERT INTO products(name, category, short, description, price_pence, image, stock, is_digital, active, featured, slug, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                   values + (unique_slug("products", name), db.now()))
        flash(request, "Product saved.")
        return redirect("/admin/products")
    return render(request, "admin/product_form.html", {"p": p})


# ---------- courses ----------
@auth.admin_required
async def courses(request: Request):
    rows = db.all_(
        """SELECT c.*, (SELECT COUNT(*) FROM lessons WHERE course_id = c.id) AS lessons,
                  (SELECT COUNT(*) FROM enrollments WHERE course_id = c.id AND status='active') AS students
           FROM courses c ORDER BY c.id DESC"""
    )
    return render(request, "admin/courses.html", {"rows": rows})


@auth.admin_required
async def course_edit(request: Request):
    cid = request.path_params.get("cid")
    c = db.one("SELECT * FROM courses WHERE id = ?", (cid,)) if cid else None
    if cid and not c:
        raise HTTPException(404)
    if request.method == "POST":
        form = await _form(request)
        if form.get("delete") and c:
            if db.scalar("SELECT COUNT(*) FROM enrollments WHERE course_id = ?", (c["id"],)):
                db.run("UPDATE courses SET active = 0 WHERE id = ?", (c["id"],))
                flash(request, "Course has students, so it was hidden instead of deleted.")
            else:
                db.run("DELETE FROM courses WHERE id = ?", (c["id"],))
                flash(request, "Course deleted.")
            return redirect("/admin/courses")
        title = (form.get("title") or "").strip()
        if not title:
            flash(request, "Title is required.", "err")
            return redirect(request.url.path)
        image = await save_upload(form.get("image_file")) or (form.get("image") or "").strip()
        values = (
            title, (form.get("subtitle") or "").strip(), (form.get("description") or "").strip(),
            form.get("level") or "Beginner", to_pence(form.get("price")), image, (form.get("duration") or "").strip(),
            max(0, min(100, int(form.get("pass_mark") or 70))), _chk(form, "active"), _chk(form, "featured"),
        )
        if c:
            db.run("UPDATE courses SET title=?, subtitle=?, description=?, level=?, price_pence=?, image=?, duration=?, pass_mark=?, active=?, featured=? WHERE id=?", values + (c["id"],))
            new_id = c["id"]
        else:
            new_id = db.run("INSERT INTO courses(title, subtitle, description, level, price_pence, image, duration, pass_mark, active, featured, slug, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                            values + (unique_slug("courses", title), db.now()))
        flash(request, "Course saved.")
        return redirect(f"/admin/courses/{new_id}")
    lessons = db.all_("SELECT * FROM lessons WHERE course_id = ? ORDER BY position, id", (c["id"],)) if c else []
    quiz = db.all_("SELECT * FROM quiz_questions WHERE course_id = ? ORDER BY position, id", (c["id"],)) if c else []
    students = db.all_(
        """SELECT u.name, u.email, e.created_at, e.completed_at, e.quiz_score
           FROM enrollments e JOIN users u ON u.id = e.user_id WHERE e.course_id = ? AND e.status='active' ORDER BY e.id DESC""",
        (c["id"],),
    ) if c else []
    return render(request, "admin/course_form.html", {"c": c, "lessons": lessons, "quiz": quiz, "students": students})


@auth.admin_required
async def lesson_edit(request: Request):
    course = db.one("SELECT * FROM courses WHERE id = ?", (request.path_params["cid"],))
    if not course:
        raise HTTPException(404)
    lid = request.path_params.get("lid")
    l = db.one("SELECT * FROM lessons WHERE id = ? AND course_id = ?", (lid, course["id"])) if lid else None
    if lid and not l:
        raise HTTPException(404)
    if request.method == "POST":
        form = await _form(request)
        if form.get("delete") and l:
            db.run("DELETE FROM lessons WHERE id = ?", (l["id"],))
            flash(request, "Lesson deleted.")
            return redirect(f"/admin/courses/{course['id']}")
        title = (form.get("title") or "").strip()
        if not title:
            flash(request, "Lesson title is required.", "err")
            return redirect(request.url.path)
        default_pos = (db.scalar("SELECT COALESCE(MAX(position),0) FROM lessons WHERE course_id = ?", (course["id"],)) or 0) + 1
        values = (title, (form.get("video_url") or "").strip(), form.get("content") or "", int(form.get("duration_min") or 10), int(form.get("position") or default_pos))
        if l:
            db.run("UPDATE lessons SET title=?, video_url=?, content=?, duration_min=?, position=? WHERE id=?", values + (l["id"],))
        else:
            db.run("INSERT INTO lessons(title, video_url, content, duration_min, position, course_id) VALUES(?,?,?,?,?,?)", values + (course["id"],))
        flash(request, "Lesson saved.")
        return redirect(f"/admin/courses/{course['id']}")
    return render(request, "admin/lesson_form.html", {"c": course, "l": l})


@auth.admin_required
async def quiz_edit(request: Request):
    course = db.one("SELECT * FROM courses WHERE id = ?", (request.path_params["cid"],))
    if not course:
        raise HTTPException(404)
    form = await _form(request)
    if form.get("delete_id"):
        db.run("DELETE FROM quiz_questions WHERE id = ? AND course_id = ?", (form.get("delete_id"), course["id"]))
        flash(request, "Question removed.")
    else:
        question = (form.get("question") or "").strip()
        options = [o.strip() for o in (form.get("options") or "").splitlines() if o.strip()]
        try:
            answer = int(form.get("answer") or 1) - 1
        except ValueError:
            answer = -1
        if not question or len(options) < 2 or not 0 <= answer < len(options):
            flash(request, "Add a question, at least two options (one per line) and the number of the correct option.", "err")
        else:
            pos = (db.scalar("SELECT COALESCE(MAX(position),0) FROM quiz_questions WHERE course_id=?", (course["id"],)) or 0) + 1
            db.run("INSERT INTO quiz_questions(course_id, position, question, options, answer_index) VALUES(?,?,?,?,?)",
                   (course["id"], pos, question, "\n".join(options), answer))
            flash(request, "Question added.")
    return redirect(f"/admin/courses/{course['id']}#quiz")


# ---------- orders ----------
@auth.admin_required
async def orders(request: Request):
    status = request.query_params.get("status", "")
    sql = "SELECT o.*, u.name, u.email FROM orders o JOIN users u ON u.id = o.user_id"
    params = []
    if status:
        sql += " WHERE o.status = ?"
        params.append(status)
    rows = db.all_(sql + " ORDER BY o.id DESC LIMIT 300", params)
    return render(request, "admin/orders.html", {"rows": rows, "status": status, "statuses": ORDER_STATUSES})


@auth.admin_required
async def order_detail(request: Request):
    o = db.one("SELECT o.*, u.name, u.email FROM orders o JOIN users u ON u.id = o.user_id WHERE o.id = ?", (request.path_params["oid"],))
    if not o:
        raise HTTPException(404)
    if request.method == "POST":
        form = await _form(request)
        new = form.get("status")
        if new in ORDER_STATUSES:
            if new == "paid" and o["status"] == "pending":
                from .routes_shop import fulfil_order
                fulfil_order(o["id"])  # grants course access + adjusts stock
            else:
                db.run("UPDATE orders SET status = ? WHERE id = ?", (new, o["id"]))
            flash(request, f"Order #{o['id']} marked {new}.")
        return redirect(request.url.path)
    items = db.all_("SELECT * FROM order_items WHERE order_id = ?", (o["id"],))
    return render(request, "admin/order_detail.html", {"o": o, "items": items, "statuses": ORDER_STATUSES})


# ---------- bookings ----------
@auth.admin_required
async def bookings(request: Request):
    if request.method == "POST":
        form = await _form(request)
        if form.get("status") in BOOKING_STATUSES:
            db.run("UPDATE bookings SET status = ? WHERE id = ?", (form.get("status"), form.get("id")))
            flash(request, "Booking updated.")
        return redirect("/admin/bookings")
    rows = db.all_("SELECT b.*, u.name, u.email, c.id AS conv_id FROM bookings b JOIN users u ON u.id = b.user_id LEFT JOIN conversations c ON c.user_id = u.id ORDER BY b.id DESC")
    return render(request, "admin/bookings.html", {"rows": rows, "statuses": BOOKING_STATUSES})


# ---------- students / users ----------
@auth.admin_required
async def students(request: Request):
    rows = db.all_(
        """SELECT u.*, (SELECT COUNT(*) FROM enrollments e WHERE e.user_id = u.id AND e.status='active') AS courses,
                  (SELECT COUNT(*) FROM certificates c WHERE c.user_id = u.id AND c.revoked = 0) AS certs,
                  (SELECT COALESCE(SUM(total_pence),0) FROM orders o WHERE o.user_id = u.id AND o.status IN ('paid','shipped','completed')) AS spent,
                  (SELECT id FROM conversations v WHERE v.user_id = u.id) AS conv_id
           FROM users u WHERE u.role = 'user' ORDER BY u.id DESC"""
    )
    for r in rows:
        r["online"] = realtime.is_online(r["id"])
    return render(request, "admin/students.html", {"rows": rows})


@auth.admin_required
async def start_chat(request: Request):
    from .routes_chat import _get_or_create_conversation
    await _form(request)
    conv = _get_or_create_conversation(int(request.path_params["uid"]))
    return redirect(f"/admin/chat/{conv['id']}")


# ---------- certificates ----------
@auth.admin_required
async def certs(request: Request):
    if request.method == "POST":
        form = await _form(request)
        if form.get("revoke"):
            db.run("UPDATE certificates SET revoked = 1 - revoked WHERE id = ?", (form.get("revoke"),))
            flash(request, "Certificate status updated.")
        elif form.get("email") and form.get("course_id"):
            user = db.one("SELECT * FROM users WHERE email = ?", ((form.get("email") or "").strip().lower(),))
            course = db.one("SELECT * FROM courses WHERE id = ?", (form.get("course_id"),))
            if not user or not course:
                flash(request, "Student email or course not found.", "err")
            else:
                cert = certificates.issue(user, course, None)
                flash(request, f"Certificate {cert['code']} issued to {user['name']}.")
        return redirect("/admin/certificates")
    rows = db.all_("SELECT c.*, COALESCE(NULLIF(c.photo,''), u.photo) AS show_photo FROM certificates c LEFT JOIN users u ON u.id = c.user_id ORDER BY c.id DESC")
    all_courses = db.all_("SELECT id, title FROM courses ORDER BY title")
    return render(request, "admin/certificates.html", {"rows": rows, "courses": all_courses})


# ---------- horoscopes ----------
@auth.admin_required
async def horoscopes(request: Request):
    if request.method == "POST":
        form = await _form(request)
        for sign in SIGNS:
            db.run(
                """INSERT INTO horoscopes(sign, text, lucky_number, lucky_color, mood, updated_at) VALUES(?,?,?,?,?,?)
                   ON CONFLICT(sign) DO UPDATE SET text=excluded.text, lucky_number=excluded.lucky_number,
                   lucky_color=excluded.lucky_color, mood=excluded.mood, updated_at=excluded.updated_at""",
                (sign, (form.get(f"{sign}_text") or "").strip(), (form.get(f"{sign}_num") or "").strip(),
                 (form.get(f"{sign}_color") or "").strip(), (form.get(f"{sign}_mood") or "").strip(), db.now()),
            )
        flash(request, "Horoscopes published.")
        return redirect("/admin/horoscopes")
    rows = {r["sign"]: r for r in db.all_("SELECT * FROM horoscopes")}
    return render(request, "admin/horoscopes.html", {"rows": rows})


# ---------- settings ----------
@auth.admin_required
async def settings(request: Request):
    if request.method == "POST":
        form = await _form(request)
        for key in db.DEFAULT_SETTINGS:
            if key in form:
                db.set_setting(key, (form.get(key) or "").strip())
        photo = await save_upload(form.get("photo_file"))
        if photo:
            db.set_setting("photo", photo)
        flash(request, "Settings saved.")
        return redirect("/admin/settings")
    return render(request, "admin/settings.html", {"keys": db.DEFAULT_SETTINGS})


routes = [
    Route("/admin", dashboard),
    Route("/admin/inbox", inbox),
    Route("/admin/products", products),
    Route("/admin/products/new", product_edit, methods=["GET", "POST"]),
    Route("/admin/products/{pid:int}", product_edit, methods=["GET", "POST"]),
    Route("/admin/courses", courses),
    Route("/admin/courses/new", course_edit, methods=["GET", "POST"]),
    Route("/admin/courses/{cid:int}", course_edit, methods=["GET", "POST"]),
    Route("/admin/courses/{cid:int}/lessons/new", lesson_edit, methods=["GET", "POST"]),
    Route("/admin/courses/{cid:int}/lessons/{lid:int}", lesson_edit, methods=["GET", "POST"]),
    Route("/admin/courses/{cid:int}/quiz", quiz_edit, methods=["POST"]),
    Route("/admin/orders", orders),
    Route("/admin/orders/{oid:int}", order_detail, methods=["GET", "POST"]),
    Route("/admin/bookings", bookings, methods=["GET", "POST"]),
    Route("/admin/students", students),
    Route("/admin/students/{uid:int}/chat", start_chat, methods=["POST"]),
    Route("/admin/certificates", certs, methods=["GET", "POST"]),
    Route("/admin/horoscopes", horoscopes, methods=["GET", "POST"]),
    Route("/admin/settings", settings, methods=["GET", "POST"]),
]
