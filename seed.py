"""Load starter content so the site looks complete on first run.
Usage:  python seed.py          (safe to run again — it skips anything that already exists)
        python seed.py --demo   (also creates a demo student account)"""
import sys

from app import auth, db
from app.common import SIGNS
from app.main import ensure_admin

PRODUCTS = [
    ("Natural Yellow Sapphire (Pukhraj)", "Gemstones", "Certified natural stone for Jupiter, energised before dispatch.", 1250000, 0, 1),
    ("Five Mukhi Rudraksha Mala", "Remedies", "108 + 1 bead mala for meditation, calm and focus.", 110000, 0, 1),
    ("Shree Yantra (Copper, 6 inch)", "Yantras", "Hand-finished copper yantra for prosperity and harmony at home.", 150000, 0, 0),
    ("Personal Kundli Report", "Reports", "Detailed PDF birth-chart report with dasha timeline and remedies, prepared by Jaspreet.", 99900, 1, 1),
    ("Marriage Compatibility Report", "Reports", "Guna milan plus manglik and dasha analysis for both partners.", 79900, 1, 0),
    ("30-minute Video Consultation", "Consultation", "One-to-one video reading (30 min at ₹40/min). After purchase, book your slot from the Consult page.", 120000, 1, 1),
]

COURSES = [
    {
        "title": "Foundations of Vedic Astrology",
        "subtitle": "Planets, signs and houses explained simply — start reading charts with confidence.",
        "level": "Beginner", "price": 0, "duration": "2 weeks", "featured": 1,
        "description": "A friendly first course for complete beginners. You'll learn what the nine grahas represent, how the twelve rashis and houses work together, and how to read the basic story of a birth chart.",
        "lessons": [
            ("Welcome & how astrology works", "Astrology studies the relationship between planetary positions at the moment of birth and the patterns of a life.\n\nIn this course you will learn the language of the chart step by step."),
            ("The nine planets (Navagraha)", "Sun – soul and authority\nMoon – mind and emotions\nMars – energy and courage\nMercury – intellect and speech\nJupiter – wisdom and growth\nVenus – love and comfort\nSaturn – discipline and time\nRahu & Ketu – the lunar nodes of desire and detachment"),
            ("The twelve signs", "Each sign belongs to an element (fire, earth, air, water) and a modality (movable, fixed, dual). Together they colour how each planet expresses itself."),
            ("The twelve houses", "Houses are the areas of life: self, wealth, siblings, home, children, health, partnership, transformation, fortune, career, gains and liberation."),
        ],
        "quiz": [
            ("Which planet represents the mind and emotions?", ["Sun", "Moon", "Saturn", "Mars"], 1),
            ("How many houses are there in a birth chart?", ["9", "10", "12", "27"], 2),
            ("Which house relates most to career?", ["4th house", "7th house", "10th house", "12th house"], 2),
        ],
    },
    {
        "title": "Professional Kundli Reading",
        "subtitle": "Dashas, yogas and real-life chart analysis for aspiring astrologers.",
        "level": "Intermediate", "price": 499900, "duration": "6 weeks", "featured": 1,
        "description": "Go beyond the basics: Vimshottari dasha timing, key yogas, divisional charts and a structured method to deliver accurate, ethical readings to clients.",
        "lessons": [
            ("Recap & reading method", "A repeatable 5-step method: lagna, Moon, strongest planet, current dasha, transits."),
            ("Vimshottari dasha", "How the 120-year dasha cycle is calculated from the Moon's nakshatra, and how to time events."),
            ("Important yogas", "Raj yoga, Dhan yoga, Gaja Kesari, Panch Mahapurush and how to judge their real strength."),
            ("Ethics & client communication", "Give guidance, not fear. Never predict death or diagnose illness; refer clients to professionals when appropriate."),
        ],
        "quiz": [
            ("The Vimshottari dasha cycle lasts how many years?", ["100", "108", "120", "144"], 2),
            ("Vimshottari dasha starts from the nakshatra of which planet?", ["Sun", "Moon", "Lagna lord", "Jupiter"], 1),
        ],
    },
]

HOROSCOPE = {
    "aries": "Fresh energy arrives — start the task you've been postponing.",
    "taurus": "Steady effort pays off. Look after your finances with patience.",
    "gemini": "Conversations open doors today; say what you really mean.",
    "cancer": "Home and family bring comfort. Make time for someone close.",
    "leo": "Your confidence inspires others — lead with kindness.",
    "virgo": "Small details matter. Organise one area of your life.",
    "libra": "Balance work and rest; a partnership needs gentle attention.",
    "scorpio": "Trust your intuition about a hidden matter.",
    "sagittarius": "Learning and travel plans look favourable.",
    "capricorn": "Discipline brings recognition at work.",
    "aquarius": "Friends and networks bring a useful idea.",
    "pisces": "Rest, reflect and listen to your inner voice.",
}


def seed(demo: bool = False) -> None:
    db.init_db()
    ensure_admin()
    from app.common import unique_slug

    if not db.scalar("SELECT COUNT(*) FROM products"):
        for name, cat, short, price, digital, featured in PRODUCTS:
            db.run(
                "INSERT INTO products(slug, name, category, short, description, price_pence, stock, is_digital, featured, created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (unique_slug("products", name), name, cat, short, short + "\n\nEdit this description from the admin dashboard.", price, 25, digital, featured, db.now()),
            )
        print("✓ products")

    if not db.scalar("SELECT COUNT(*) FROM courses"):
        for c in COURSES:
            cid = db.run(
                "INSERT INTO courses(slug, title, subtitle, description, level, price_pence, duration, featured, created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                (unique_slug("courses", c["title"]), c["title"], c["subtitle"], c["description"], c["level"], c["price"], c["duration"], c["featured"], db.now()),
            )
            for i, (title, content) in enumerate(c["lessons"], 1):
                db.run("INSERT INTO lessons(course_id, position, title, content, duration_min) VALUES(?,?,?,?,?)", (cid, i, title, content, 12))
            for i, (q, opts, ans) in enumerate(c["quiz"], 1):
                db.run("INSERT INTO quiz_questions(course_id, position, question, options, answer_index) VALUES(?,?,?,?,?)", (cid, i, q, "\n".join(opts), ans))
        print("✓ courses, lessons, quizzes")

    if not db.scalar("SELECT COUNT(*) FROM horoscopes"):
        for sign in SIGNS:
            db.run("INSERT INTO horoscopes(sign, text, mood, updated_at) VALUES(?,?,?,?)", (sign, HOROSCOPE[sign], "Positive", db.now()))
        print("✓ horoscopes")

    if demo and not db.one("SELECT id FROM users WHERE email = 'student@jassura.com'"):
        db.run("INSERT INTO users(name, email, password_hash, dob, created_at) VALUES(?,?,?,?,?)",
               ("Demo Student", "student@jassura.com", auth.hash_password("student123"), "1995-08-15", db.now()))
        print("✓ demo student  student@jassura.com / student123")
    print("Done.")


if __name__ == "__main__":
    seed(demo="--demo" in sys.argv)
