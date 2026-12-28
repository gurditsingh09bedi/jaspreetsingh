"""SQLite data layer. Small, dependency-free and safe for a single-server deployment.
Swap for PostgreSQL later by replacing `connect()` — the SQL is kept portable."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from .config import DATABASE_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user',
    phone TEXT DEFAULT '',
    dob TEXT DEFAULT '',
    birth_time TEXT DEFAULT '',
    birth_place TEXT DEFAULT '',
    photo TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    last_seen TEXT
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Remedies',
    short TEXT DEFAULT '',
    description TEXT DEFAULT '',
    price_pence INTEGER NOT NULL DEFAULT 0,
    image TEXT DEFAULT '',
    stock INTEGER NOT NULL DEFAULT 100,
    is_digital INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,
    featured INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    subtitle TEXT DEFAULT '',
    description TEXT DEFAULT '',
    level TEXT DEFAULT 'Beginner',
    price_pence INTEGER NOT NULL DEFAULT 0,
    image TEXT DEFAULT '',
    duration TEXT DEFAULT '',
    pass_mark INTEGER NOT NULL DEFAULT 70,
    active INTEGER NOT NULL DEFAULT 1,
    featured INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS lessons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    position INTEGER NOT NULL DEFAULT 1,
    title TEXT NOT NULL,
    video_url TEXT DEFAULT '',
    content TEXT DEFAULT '',
    duration_min INTEGER DEFAULT 10
);
CREATE TABLE IF NOT EXISTS quiz_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    position INTEGER NOT NULL DEFAULT 1,
    question TEXT NOT NULL,
    options TEXT NOT NULL,          -- one option per line
    answer_index INTEGER NOT NULL   -- 0-based index of the correct option
);
CREATE TABLE IF NOT EXISTS enrollments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'active',
    quiz_score INTEGER,
    created_at TEXT NOT NULL,
    completed_at TEXT,
    UNIQUE(user_id, course_id)
);
CREATE TABLE IF NOT EXISTS lesson_progress (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    completed_at TEXT NOT NULL,
    PRIMARY KEY(user_id, lesson_id)
);
CREATE TABLE IF NOT EXISTS certificates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    student_name TEXT NOT NULL,
    course_title TEXT NOT NULL,
    score INTEGER,
    photo TEXT DEFAULT '',
    issued_at TEXT NOT NULL,
    revoked INTEGER NOT NULL DEFAULT 0,
    UNIQUE(user_id, course_id)
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'pending',
    total_pence INTEGER NOT NULL DEFAULT 0,
    needs_shipping INTEGER NOT NULL DEFAULT 0,
    shipping_name TEXT DEFAULT '',
    shipping_address TEXT DEFAULT '',
    phone TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    stripe_session_id TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    paid_at TEXT
);
CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    item_type TEXT NOT NULL,        -- product | course
    item_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    unit_pence INTEGER NOT NULL,
    qty INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    admin_unread INTEGER NOT NULL DEFAULT 0,
    user_unread INTEGER NOT NULL DEFAULT 0,
    last_message_at TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    body TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'text', -- text | call | system | file
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    caller_id INTEGER NOT NULL,
    callee_id INTEGER NOT NULL,
    media TEXT NOT NULL DEFAULT 'audio',
    status TEXT NOT NULL DEFAULT 'ringing', -- ringing | active | ended | missed | declined
    started_at TEXT NOT NULL,
    answered_at TEXT,
    ended_at TEXT
);
CREATE TABLE IF NOT EXISTS horoscopes (
    sign TEXT PRIMARY KEY,
    text TEXT NOT NULL DEFAULT '',
    lucky_number TEXT DEFAULT '',
    lucky_color TEXT DEFAULT '',
    mood TEXT DEFAULT '',
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    service TEXT NOT NULL,
    preferred_at TEXT NOT NULL,
    notes TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'requested', -- requested | confirmed | done | cancelled
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id, id);
CREATE INDEX IF NOT EXISTS idx_lessons_course ON lessons(course_id, position);
CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id);
"""


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DATABASE_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def tx():
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


MIGRATIONS = [  # (table, column, definition) — added automatically to older databases
    ("users", "photo", "TEXT DEFAULT ''"),
    ("certificates", "photo", "TEXT DEFAULT ''"),
]


def init_db() -> None:
    with tx() as c:
        c.executescript(SCHEMA)
        for table, col, definition in MIGRATIONS:
            cols = {r[1] for r in c.execute(f"PRAGMA table_info({table})").fetchall()}
            if col not in cols:
                c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {definition}")


def one(sql: str, params=()) -> dict | None:
    with tx() as c:
        row = c.execute(sql, params).fetchone()
        return dict(row) if row else None


def all_(sql: str, params=()) -> list[dict]:
    with tx() as c:
        return [dict(r) for r in c.execute(sql, params).fetchall()]


def run(sql: str, params=()) -> int:
    """Execute a write; returns lastrowid."""
    with tx() as c:
        cur = c.execute(sql, params)
        return cur.lastrowid


def scalar(sql: str, params=()):
    with tx() as c:
        row = c.execute(sql, params).fetchone()
        return row[0] if row else None


# ---------- settings ----------
DEFAULT_SETTINGS = {
    "hero_title": "Guidance written in the stars",
    "hero_subtitle": "Personal astrology readings, authentic remedies and certified courses with Jaspreet.",
    "about_title": "Meet Jaspreet",
    "about_text": (
        "Jaspreet is a Vedic astrologer and teacher who helps people understand their birth chart, "
        "timing and choices with clarity and compassion. Through one-to-one consultations, "
        "practical remedies and structured courses, Hermeticism makes astrology personal, honest and easy to learn."
    ),
    "years_experience": "10+",
    "chat_price": "40",
    "call_price": "",
    "contact_email": "singh.jaspreet208@gmail.com",
    "contact_phone": "+91 89684 92616",
    "contact_phone_2": "+91 88375 35122",
    "instagram": "",
    "youtube": "",
    "whatsapp": "918968492616",
    "announcement": "",
}


def get_settings() -> dict:
    data = dict(DEFAULT_SETTINGS)
    for row in all_("SELECT key, value FROM settings"):
        data[row["key"]] = row["value"]
    return data


def set_setting(key: str, value: str) -> None:
    run("INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
