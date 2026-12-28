"""Central configuration — every value can be overridden with an environment variable or a .env file."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if not value.startswith(("'", '"')) and " #" in value:
            value = value.split(" #", 1)[0].strip()  # allow inline comments
        os.environ.setdefault(key.strip(), value.strip('"').strip("'"))


_load_dotenv()

SITE_NAME = os.getenv("SITE_NAME", "Hermeticism")
if SITE_NAME.strip().lower() == "jassura":  # old name in an existing .env
    SITE_NAME = "Hermeticism"
SITE_URL = os.getenv("SITE_URL", "http://localhost:8000").rstrip("/")
SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production-please")
DEBUG = os.getenv("DEBUG", "true").lower() == "true"

DATABASE_PATH = Path(os.getenv("DATABASE_PATH", str(BASE_DIR / "data" / "jassura.db")))
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads")))

ADMIN_NAME = os.getenv("ADMIN_NAME", "Jaspreet")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "jaspreet@jassura.com")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "Jassura@2026")

CURRENCY = os.getenv("CURRENCY", "inr").lower()
CURRENCY_SYMBOL = os.getenv("CURRENCY_SYMBOL", "₹")

# Stripe — leave empty to run in demo-payment mode
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")

# WebRTC ICE servers (add a TURN server in production so calls work behind strict NATs)
STUN_URL = os.getenv("STUN_URL", "stun:stun.l.google.com:19302")
TURN_URL = os.getenv("TURN_URL", "")
TURN_USERNAME = os.getenv("TURN_USERNAME", "")
TURN_PASSWORD = os.getenv("TURN_PASSWORD", "")

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "8"))

DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def ice_servers() -> list[dict]:
    servers = [{"urls": STUN_URL}]
    if TURN_URL:
        servers.append({"urls": TURN_URL, "username": TURN_USERNAME, "credential": TURN_PASSWORD})
    return servers
