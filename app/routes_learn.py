"""Courses, lessons, final quiz and certificates."""
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from . import auth, certificates, db
from .common import flash, redirect, render
from .routes_shop import create_order


async def courses(request: Request):
    rows = db.all_(
        """SELECT c.*, (SELECT COUNT(*) FROM lessons l WHERE l.course_id = c.id) AS lesson_count
           FROM courses c WHERE c.active = 1 ORDER BY c.featured DESC, c.id DESC"""
    )
    return render(request, "courses.html", {"courses": rows})


def _course(slug: str) -> dict:
    c = db.one("SELECT * FROM courses WHERE slug = ? AND active = 1", (slug,))
    if not c:
        raise HTTPException(404)
    return c


def _enrollment(user, course) -> dict | None:
    if not user:
        return None
    if user["role"] == "admin":  # Jaspreet can preview every course
        return {"status": "active", "quiz_score": None, "completed_at": None, "preview": True}
    return db.one("SELECT * FROM enrollments WHERE user_id = ? AND course_id = ? AND status = 'active'", (user["id"], course["id"]))


def _progress(user_id: int, course_id: int) -> tuple[list[dict], set[int]]:
    lessons = db.all_("SELECT * FROM lessons WHERE course_id = ? ORDER BY position, id", (course_id,))
    done = {r["lesson_id"] for r in db.all_(
        "SELECT p.lesson_id FROM lesson_progress p JOIN lessons l ON l.id = p.lesson_id WHERE p.user_id = ? AND l.course_id = ?",
        (user_id, course_id),
    )}
    return lessons, done


async def course_detail(request: Request):
    course = _course(request.path_params["slug"])
    user = auth.current_user(request)
    lessons = db.all_("SELECT id, title, duration_min, position FROM lessons WHERE course_id = ? ORDER BY position, id", (course["id"],))
    quiz_count = db.scalar("SELECT COUNT(*) FROM quiz_questions WHERE course_id = ?", (course["id"],))
    enr = _enrollment(user, course)
    cert = db.one("SELECT * FROM certificates WHERE user_id = ? AND course_id = ?", (user["id"], course["id"])) if user else None
    return render(request, "course.html", {"c": course, "lessons": lessons, "enr": enr, "quiz_count": quiz_count, "cert": cert})


@auth.login_required
async def enroll(request: Request):
    course = _course(request.path_params["slug"])
    form = await request.form()
    await auth.check_csrf(request, form)
    user = auth.current_user(request)
    if _enrollment(user, course):
        return redirect(f"/learn/{course['slug']}")
    if course["price_pence"] == 0:
        db.run(
            """INSERT INTO enrollments(user_id, course_id, status, created_at) VALUES(?,?,'active',?)
               ON CONFLICT(user_id, course_id) DO UPDATE SET status='active'""",
            (user["id"], course["id"], db.now()),
        )
        flash(request, f"You're enrolled in {course['title']}. Enjoy the course!")
        return redirect(f"/learn/{course['slug']}")
    oid = create_order(user["id"], [{"item_type": "course", "item_id": course["id"], "name": f"Course: {course['title']}", "unit_pence": course["price_pence"], "qty": 1}], False)
    return redirect(f"/checkout/{oid}")


@auth.login_required
async def learn_start(request: Request):
    course = _course(request.path_params["slug"])
    user = auth.current_user(request)
    if not _enrollment(user, course):
        return redirect(f"/courses/{course['slug']}")
    lessons, done = _progress(user["id"], course["id"])
    if not lessons:
        flash(request, "Lessons for this course are coming soon.", "err")
        return redirect(f"/courses/{course['slug']}")
    nxt = next((l for l in lessons if l["id"] not in done), lessons[-1])
    return redirect(f"/learn/{course['slug']}/{nxt['id']}")


@auth.login_required
async def lesson(request: Request):
    course = _course(request.path_params["slug"])
    user = auth.current_user(request)
    enr = _enrollment(user, course)
    if not enr:
        return redirect(f"/courses/{course['slug']}")
    lessons, done = _progress(user["id"], course["id"])
    current = next((l for l in lessons if l["id"] == request.path_params["lid"]), None)
    if not current:
        raise HTTPException(404)
    idx = lessons.index(current)
    if request.method == "POST":
        form = await request.form()
        await auth.check_csrf(request, form)
        db.run("INSERT OR IGNORE INTO lesson_progress(user_id, lesson_id, completed_at) VALUES(?,?,?)", (user["id"], current["id"], db.now()))
        done.add(current["id"])
        if idx + 1 < len(lessons):
            return redirect(f"/learn/{course['slug']}/{lessons[idx + 1]['id']}")
        return redirect(_maybe_finish(request, user, course))
    has_quiz = bool(db.scalar("SELECT COUNT(*) FROM quiz_questions WHERE course_id = ?", (course["id"],)))
    return render(request, "lesson.html", {
        "c": course, "lessons": lessons, "done": done, "l": current,
        "prev": lessons[idx - 1] if idx > 0 else None,
        "next": lessons[idx + 1] if idx + 1 < len(lessons) else None,
        "pct": round(100 * len(done) / len(lessons)) if lessons else 0,
        "has_quiz": has_quiz, "all_done": len(done) == len(lessons),
    })


def _maybe_finish(request: Request, user: dict, course: dict) -> str:
    lessons, done = _progress(user["id"], course["id"])
    if len(done) < len(lessons):
        return f"/learn/{course['slug']}"
    if db.scalar("SELECT COUNT(*) FROM quiz_questions WHERE course_id = ?", (course["id"],)):
        flash(request, "All lessons complete! Pass the final assessment to earn your certificate.")
        return f"/learn/{course['slug']}/quiz"
    return _complete(request, user, course, None)


def _complete(request: Request, user: dict, course: dict, score: int | None) -> str:
    if user["role"] == "admin":
        flash(request, "Preview complete (certificates are only issued to students).")
        return f"/courses/{course['slug']}"
    db.run("UPDATE enrollments SET completed_at = COALESCE(completed_at, ?), quiz_score = ? WHERE user_id = ? AND course_id = ?",
           (db.now(), score, user["id"], course["id"]))
    cert = certificates.issue(user, course, score)
    if user.get("photo"):
        flash(request, "Congratulations! Your certificate is ready.")
    else:
        flash(request, "Congratulations! Your certificate is ready. Add your photo in My account and it will appear on your certificate.")
    return f"/verify/{cert['code']}"


@auth.login_required
async def quiz(request: Request):
    course = _course(request.path_params["slug"])
    user = auth.current_user(request)
    if not _enrollment(user, course):
        return redirect(f"/courses/{course['slug']}")
    lessons, done = _progress(user["id"], course["id"])
    if len(done) < len(lessons):
        flash(request, "Finish all lessons before the final assessment.", "err")
        return redirect(f"/learn/{course['slug']}")
    questions = db.all_("SELECT * FROM quiz_questions WHERE course_id = ? ORDER BY position, id", (course["id"],))
    for q in questions:
        q["opts"] = [o.strip() for o in q["options"].splitlines() if o.strip()]
    if not questions:
        return redirect(_complete(request, user, course, None))
    result = None
    if request.method == "POST":
        form = await request.form()
        await auth.check_csrf(request, form)
        correct = sum(1 for q in questions if str(form.get(f"q{q['id']}")) == str(q["answer_index"]))
        score = round(100 * correct / len(questions))
        if score >= course["pass_mark"]:
            return redirect(_complete(request, user, course, score))
        result = {"score": score, "correct": correct}
    return render(request, "quiz.html", {"c": course, "questions": questions, "result": result})


async def certificate_pdf(request: Request):
    cert = db.one("SELECT * FROM certificates WHERE code = ? AND revoked = 0", (request.path_params["code"].upper(),))
    if not cert:
        raise HTTPException(404)
    pdf = certificates.render_pdf(cert)
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="Hermeticism-Certificate-{cert["code"]}.pdf"'})


async def verify(request: Request):
    code = (request.path_params.get("code") or request.query_params.get("code") or "").strip().upper()
    cert = db.one("SELECT * FROM certificates WHERE code = ?", (code,)) if code else None
    photo = certificates.photo_for(cert) if cert and not cert["revoked"] else ""
    return render(request, "verify.html", {"code": code, "cert": cert, "photo": photo})


routes = [
    Route("/courses", courses),
    Route("/courses/{slug}", course_detail),
    Route("/courses/{slug}/enroll", enroll, methods=["POST"]),
    Route("/learn/{slug}", learn_start),
    Route("/learn/{slug}/quiz", quiz, methods=["GET", "POST"]),
    Route("/learn/{slug}/{lid:int}", lesson, methods=["GET", "POST"]),
    Route("/certificates/{code}.pdf", certificate_pdf),
    Route("/verify", verify),
    Route("/verify/{code}", verify),
]
