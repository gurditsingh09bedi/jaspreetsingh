"""Certificate issuing + premium PDF rendering (ReportLab) with the student's photo."""
import io
import math
import secrets
from datetime import datetime

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode import qr
from reportlab.graphics.shapes import Drawing
from reportlab.lib.colors import Color, HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from . import db
from .config import ADMIN_NAME, BASE_DIR, SITE_NAME, SITE_URL, UPLOAD_DIR

NAVY = HexColor("#0d0b2e")
NAVY_2 = HexColor("#1c1850")
INK = HexColor("#1c1b3a")
GOLD = HexColor("#c9a046")
GOLD_LIGHT = HexColor("#e9cf8c")
PAPER = HexColor("#fbf6ea")
MUTED = HexColor("#6a6688")

# ---------- fonts (bundled in static/fonts, with safe fallbacks) ----------
FONT_DIR = BASE_DIR / "static" / "fonts"
F = {"serif": "Times-Bold", "serif_it": "Times-Italic", "sans": "Helvetica", "sans_md": "Helvetica-Bold",
     "sans_lt": "Helvetica", "symbols": "Helvetica"}


def _register():
    files = {"serif": "Lora-Variable.ttf", "serif_it": "Lora-Italic-Variable.ttf", "sans": "Poppins-Regular.ttf",
             "sans_md": "Poppins-Medium.ttf", "sans_lt": "Poppins-Light.ttf", "symbols": "DejaVuSans.ttf"}
    for key, fname in files.items():
        name = f"Jas-{key}"
        try:
            if name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / fname)))
            F[key] = name
        except Exception:
            pass  # keep built-in fallback


_register()
ZODIAC_GLYPHS = "♈♉♊♋♌♍♎♏♐♑♒♓"


# ---------- issuing ----------
def _new_code() -> str:
    while True:
        code = "HRM-" + secrets.token_hex(3).upper() + "-" + secrets.token_hex(2).upper()
        if not db.one("SELECT id FROM certificates WHERE code = ?", (code,)):
            return code


def issue(user: dict, course: dict, score: int | None) -> dict:
    existing = db.one("SELECT * FROM certificates WHERE user_id = ? AND course_id = ?", (user["id"], course["id"]))
    if existing:
        return existing
    code = _new_code()
    db.run(
        "INSERT INTO certificates(code, user_id, course_id, student_name, course_title, score, photo, issued_at) VALUES(?,?,?,?,?,?,?,?)",
        (code, user["id"], course["id"], user["name"], course["title"], score, user.get("photo") or "", db.now()),
    )
    return db.one("SELECT * FROM certificates WHERE code = ?", (code,))


def photo_for(cert: dict) -> str:
    """Photo saved on the certificate, or the student's current profile photo."""
    if cert.get("photo"):
        return cert["photo"]
    row = db.one("SELECT photo FROM users WHERE id = ?", (cert["user_id"],))
    return (row or {}).get("photo") or ""


def _circle_photo(url: str, px: int = 700):
    """Load an uploaded image and return a circular RGBA ImageReader (or None)."""
    if not url or not url.startswith("/uploads/"):
        return None
    path = UPLOAD_DIR / url.split("/uploads/", 1)[1]
    if not path.exists():
        return None
    try:
        from PIL import Image, ImageDraw, ImageOps
        img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
        img = ImageOps.fit(img, (px, px), Image.LANCZOS, centering=(0.5, 0.4))
        mask = Image.new("L", (px * 4, px * 4), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, px * 4, px * 4), fill=255)
        mask = mask.resize((px, px), Image.LANCZOS)
        img.putalpha(mask)
        buf = io.BytesIO()
        img.save(buf, "PNG")
        buf.seek(0)
        return ImageReader(buf)
    except Exception:
        return None


# ---------- drawing helpers ----------
def _fit_font(text: str, font: str, size: float, max_w: float, min_size: float = 12) -> float:
    while size > min_size and pdfmetrics.stringWidth(text, font, size) > max_w:
        size -= 1
    return size


def _spaced(c, x, y, text, font, size, spacing, color):
    """Centered letter-spaced caps."""
    c.setFont(font, size)
    c.setFillColor(color)
    width = pdfmetrics.stringWidth(text, font, size) + spacing * (len(text) - 1)
    t = c.beginText(x - width / 2, y)
    t.setFont(font, size)
    t.setCharSpace(spacing)
    t.textOut(text)
    t.setCharSpace(0)  # don't leak spacing into later text
    c.drawText(t)


def _corner(c, x, y, sx, sy):
    """Ornamental corner flourish; sx/sy = +1/-1 direction into the page."""
    c.saveState()
    c.translate(x, y)
    c.scale(sx, sy)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.2)
    p = c.beginPath()
    p.moveTo(0, 46); p.lineTo(0, 0); p.lineTo(46, 0)
    c.drawPath(p, stroke=1, fill=0)
    c.setLineWidth(0.7)
    c.arc(-14, -14, 26, 26, 0, 90)
    c.arc(-30, -30, 42, 42, 0, 90)
    c.setFillColor(GOLD)
    d = c.beginPath()
    d.moveTo(12, 6); d.lineTo(16, 12); d.lineTo(12, 18); d.lineTo(8, 12); d.close()
    c.drawPath(d, stroke=0, fill=1)
    c.circle(54, 0, 1.6, stroke=0, fill=1)
    c.circle(0, 54, 1.6, stroke=0, fill=1)
    c.restoreState()


def _star(c, cx, cy, r_out, r_in, points=5, fill=GOLD):
    p = c.beginPath()
    for i in range(points * 2):
        r = r_out if i % 2 == 0 else r_in
        a = math.pi / 2 + i * math.pi / points
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        p.moveTo(x, y) if i == 0 else p.lineTo(x, y)
    p.close()
    c.setFillColor(fill)
    c.drawPath(p, stroke=0, fill=1)


def _zodiac_wheel(c, cx, cy, r, alpha=0.07):
    c.saveState()
    c.setStrokeColor(Color(GOLD.red, GOLD.green, GOLD.blue, alpha=alpha * 2.2))
    c.setFillColor(Color(GOLD.red, GOLD.green, GOLD.blue, alpha=alpha * 2.2))
    c.setLineWidth(0.8)
    for rr in (r, r * 0.82, r * 0.5, r * 0.47):
        c.circle(cx, cy, rr, stroke=1, fill=0)
    for i in range(12):
        a = math.radians(i * 30)
        c.line(cx + r * 0.5 * math.cos(a), cy + r * 0.5 * math.sin(a), cx + r * math.cos(a), cy + r * math.sin(a))
    c.setFont(F["symbols"], r * 0.11)
    for i, g in enumerate(ZODIAC_GLYPHS):
        a = math.radians(90 - (i * 30 + 15))
        rr = r * 0.91
        c.drawCentredString(cx + rr * math.cos(a), cy + rr * math.sin(a) - r * 0.04, g)
    c.restoreState()


def _seal(c, cx, cy, r):
    """Gold rosette seal."""
    c.saveState()
    c.setFillColor(GOLD)
    teeth = 28
    p = c.beginPath()
    for i in range(teeth * 2):
        rr = r if i % 2 == 0 else r * 0.9
        a = i * math.pi / teeth
        x, y = cx + rr * math.cos(a), cy + rr * math.sin(a)
        p.moveTo(x, y) if i == 0 else p.lineTo(x, y)
    p.close()
    c.drawPath(p, stroke=0, fill=1)
    c.setFillColor(NAVY)
    c.circle(cx, cy, r * 0.78, stroke=0, fill=1)
    c.setStrokeColor(GOLD_LIGHT)
    c.setLineWidth(0.8)
    c.circle(cx, cy, r * 0.7, stroke=1, fill=0)
    _star(c, cx, cy + r * 0.22, r * 0.2, r * 0.08, fill=GOLD_LIGHT)
    c.setFillColor(GOLD_LIGHT)
    c.setFont(F["sans_md"], r * 0.2)
    c.drawCentredString(cx, cy - r * 0.12, "CERTIFIED")
    c.setFont(F["sans_lt"], r * 0.13)
    c.drawCentredString(cx, cy - r * 0.36, SITE_NAME.upper())
    c.restoreState()


# ---------- render ----------
def render_pdf(cert: dict) -> bytes:
    buf = io.BytesIO()
    w, h = landscape(A4)
    c = canvas.Canvas(buf, pagesize=(w, h))
    c.setTitle(f"{SITE_NAME} Certificate {cert['code']} — {cert['student_name']}")
    c.setAuthor(f"{SITE_NAME} Astrology Academy")

    # frame: navy border band, ivory paper, double gold rule
    c.setFillColor(NAVY)
    c.rect(0, 0, w, h, fill=1, stroke=0)
    c.setFillColor(PAPER)
    c.rect(18, 18, w - 36, h - 36, fill=1, stroke=0)
    c.setStrokeColor(GOLD)
    c.setLineWidth(2.4)
    c.rect(28, 28, w - 56, h - 56, fill=0, stroke=1)
    c.setLineWidth(0.6)
    c.rect(34, 34, w - 68, h - 68, fill=0, stroke=1)
    for x, y, sx, sy in [(42, 42, 1, 1), (w - 42, 42, -1, 1), (42, h - 42, 1, -1), (w - 42, h - 42, -1, -1)]:
        _corner(c, x, y, sx, sy)

    photo = _circle_photo(photo_for(cert))
    has_photo = photo is not None

    # watermark wheel behind the text block
    _zodiac_wheel(c, w / 2 if not has_photo else 548, h / 2 - 8, 175)

    # header: medallion + academy name + title
    c.setFillColor(GOLD)
    c.circle(w / 2, h - 74, 19, stroke=0, fill=1)
    c.setFillColor(NAVY)
    c.circle(w / 2, h - 74, 15.5, stroke=0, fill=1)
    c.setFillColor(GOLD_LIGHT)
    c.setFont(F["serif"], 19)
    c.drawCentredString(w / 2, h - 80.5, (SITE_NAME[:1] or "J").upper())
    _spaced(c, w / 2, h - 110, f"{SITE_NAME.upper()}  ASTROLOGY  ACADEMY", F["sans_md"], 9, 3.2, GOLD)

    c.setFillColor(NAVY)
    c.setFont(F["serif"], 50)
    c.drawCentredString(w / 2, h - 162, "Certificate")
    _spaced(c, w / 2, h - 186, "OF  COMPLETION", F["sans"], 11, 6, GOLD)
    # small rule with star under title
    c.setStrokeColor(GOLD)
    c.setLineWidth(0.8)
    c.line(w / 2 - 110, h - 202, w / 2 - 14, h - 202)
    c.line(w / 2 + 14, h - 202, w / 2 + 110, h - 202)
    _star(c, w / 2, h - 202, 6, 2.4)

    # body: photo column (optional) + text column
    if has_photo:
        px, py, pr = 205, 300, 64
        c.setFillColor(NAVY)
        c.circle(px, py, pr + 9, stroke=0, fill=1)
        c.setStrokeColor(GOLD)
        c.setLineWidth(2.6)
        c.circle(px, py, pr + 5, stroke=1, fill=0)
        c.drawImage(photo, px - pr, py - pr, 2 * pr, 2 * pr, mask="auto")
        c.setLineWidth(0.6)
        c.circle(px, py, pr + 14, stroke=1, fill=0)
        for i in range(8):  # little stars around the ring
            a = math.radians(i * 45 + 22.5)
            _star(c, px + (pr + 14) * math.cos(a), py + (pr + 14) * math.sin(a), 3.2, 1.3)
        _spaced(c, px, py - pr - 34, "STUDENT", F["sans_md"], 8, 3, MUTED)
        tx, max_w = 548, 450
    else:
        tx, max_w = w / 2, 560

    c.setFillColor(MUTED)
    c.setFont(F["sans_lt"], 12)
    c.drawCentredString(tx, h - 238, "This certificate is proudly presented to")

    name = cert["student_name"]
    ns = _fit_font(name, F["serif_it"], 38, max_w)
    c.setFillColor(NAVY)
    c.setFont(F["serif_it"], ns)
    c.drawCentredString(tx, h - 282, name)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1)
    c.line(tx - min(max_w, 360) / 2, h - 294, tx + min(max_w, 360) / 2, h - 294)

    c.setFillColor(MUTED)
    c.setFont(F["sans_lt"], 12)
    c.drawCentredString(tx, h - 318, "for successfully completing the course")

    title = cert["course_title"]
    ts = 22
    lines = simpleSplit(title, F["serif"], ts, max_w)
    while len(lines) > 2 and ts > 14:
        ts -= 1
        lines = simpleSplit(title, F["serif"], ts, max_w)
    c.setFillColor(INK)
    c.setFont(F["serif"], ts)
    y = h - 348
    for line in lines[:2]:
        c.drawCentredString(tx, y, line)
        y -= ts + 4

    issued = datetime.fromisoformat(cert["issued_at"]).strftime("%d %B %Y")
    details = [f"Issued {issued}"]
    if cert.get("score") is not None:
        details.insert(0, f"Final assessment {cert['score']}%")
    c.setFillColor(MUTED)
    c.setFont(F["sans"], 9.5)
    c.drawCentredString(tx, y - 2, "   ·   ".join(details))

    # footer row: signature · seal · date · QR
    base = 108
    c.setStrokeColor(INK)
    c.setLineWidth(0.7)
    c.line(110, base, 290, base)
    c.setFillColor(NAVY)
    c.setFont(F["serif_it"], 24)
    c.drawCentredString(200, base + 8, ADMIN_NAME)
    c.setFont(F["sans_md"], 9)
    c.setFillColor(INK)
    c.drawCentredString(200, base - 14, ADMIN_NAME.upper())
    c.setFont(F["sans_lt"], 8.5)
    c.setFillColor(MUTED)
    c.drawCentredString(200, base - 26, "Founder & Lead Astrologer")

    _seal(c, w / 2, base + 4, 40)

    c.setStrokeColor(INK)
    c.line(w - 330, base, w - 190, base)
    c.setFillColor(NAVY)
    c.setFont(F["serif"], 15)
    c.drawCentredString(w - 260, base + 8, issued)
    c.setFont(F["sans_md"], 9)
    c.setFillColor(INK)
    c.drawCentredString(w - 260, base - 14, "DATE OF ISSUE")

    verify_url = f"{SITE_URL}/verify/{cert['code']}"
    widget = qr.QrCodeWidget(verify_url, barFillColor=NAVY)
    b = widget.getBounds()
    size = 66
    d = Drawing(size, size, transform=[size / (b[2] - b[0]), 0, 0, size / (b[3] - b[1]), 0, 0])
    d.add(widget)
    qx, qy = w - 140, base - 34
    renderPDF.draw(d, c, qx, qy)
    c.setFont(F["sans"], 7)
    c.setFillColor(MUTED)
    c.drawCentredString(qx + size / 2, qy - 6, "Scan to verify")

    # contact line: both phone numbers + email (from Site settings)
    st = db.get_settings()
    runs = []  # (text, font, color)
    phones = [p for p in (st.get("contact_phone"), st.get("contact_phone_2")) if p]
    if phones:
        runs += [("☎ ", F["symbols"], GOLD), ("   |   ".join(phones), F["sans_md"], INK)]
    if st.get("contact_email"):
        if runs:
            runs.append(("      ", F["sans"], INK))
        runs += [("✉ ", F["symbols"], GOLD), (st["contact_email"], F["sans_md"], INK)]
    if runs:
        size = 9
        total = sum(pdfmetrics.stringWidth(t, f, size) for t, f, _ in runs)
        x = w / 2 - total / 2
        for t, f, col in runs:
            c.setFont(f, size)
            c.setFillColor(col)
            c.drawString(x, 60, t)
            x += pdfmetrics.stringWidth(t, f, size)

    c.setFont(F["sans"], 7.5)
    c.setFillColor(MUTED)
    c.drawCentredString(w / 2, 45, f"Certificate ID  {cert['code']}   ·   Verify at {verify_url}")

    c.showPage()
    c.save()
    return buf.getvalue()
