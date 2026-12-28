"""Reset Jaspreet's admin login.
Usage:  python reset_admin.py                       -> sets email/password from .env (ADMIN_EMAIL / ADMIN_PASSWORD)
        python reset_admin.py NewPassword123        -> sets this password
        python reset_admin.py NewPassword123 me@x.com -> sets password and email"""
import sys

from app import auth, db
from app.config import ADMIN_EMAIL, ADMIN_NAME, ADMIN_PASSWORD

db.init_db()
password = sys.argv[1] if len(sys.argv) > 1 else ADMIN_PASSWORD
email = (sys.argv[2] if len(sys.argv) > 2 else ADMIN_EMAIL).strip().lower()
if len(password) < 8:
    sys.exit("Password must be at least 8 characters.")

admin = db.one("SELECT * FROM users WHERE role = 'admin' ORDER BY id LIMIT 1")
clash = db.one("SELECT id FROM users WHERE email = ? AND role != 'admin'", (email,))
if clash:
    sys.exit(f"{email} is already used by a normal user account. Choose another email.")
if admin:
    db.run("UPDATE users SET email = ?, password_hash = ? WHERE id = ?", (email, auth.hash_password(password), admin["id"]))
else:
    db.run("INSERT INTO users(name, email, password_hash, role, created_at) VALUES(?,?,?,?,?)",
           (ADMIN_NAME, email, auth.hash_password(password), "admin", db.now()))
print(f"Admin login reset.\n  Email:    {email}\n  Password: {password}")
