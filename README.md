# Hermeticism — Astrology portfolio, shop, live consultations & academy

A complete website for **Jaspreet**:

| Area | What it does |
|---|---|
| **Portfolio home** | Hero, About Jaspreet, services, featured products & courses, zodiac grid, live "Jaspreet is online" indicator |
| **Shop** | Gemstones, remedies, reports, consultation packages · categories & search · cart · checkout with delivery address · **Stripe** payments (demo mode until you add a key) |
| **1:1 live chat** | Private real-time messaging between each client and Jaspreet · typing indicator · online/offline presence · unread badges & pop-up notifications |
| **Voice & video calls** | Browser-to-browser **WebRTC** calls started from the chat (no app needed) · mute / camera toggle · call duration logged in the chat |
| **Bookings** | Clients request a consultation slot; Jaspreet confirms it from the dashboard |
| **Academy** | Courses → video lessons (YouTube / Vimeo / MP4) → progress tracking → final quiz with pass mark |
| **Certificates** | Auto-issued PDF certificate with unique ID + QR code · public **/verify** page · revoke / re-issue from admin |
| **Daily horoscope** | 12 signs, edited by Jaspreet · "find my sign" by date of birth |
| **Client account** | Profile & birth details (shown to Jaspreet in chat), courses, certificates, orders, bookings |
| **Admin dashboard** | Revenue & stats, inbox, bookings, orders (status/shipping), products, courses/lessons/quizzes, students, certificates, horoscopes, site text/photo/prices/social links |

**Tech:** Python 3.10+ · Starlette (the engine under FastAPI) · Uvicorn · SQLite · Jinja2 templates · vanilla JS · Server-Sent Events for real-time · WebRTC for calls · ReportLab for PDFs. Only six small pip packages, no Node build step.

---

## 1. Run it on your computer

**Windows:** double-click `start.bat`
**Mac / Linux:** `./start.sh`

Or manually:
```bash
python -m venv .venv
.venv\Scripts\activate          # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # Mac/Linux: cp .env.example .env
python seed.py --demo           # starter products, courses, horoscopes + demo student
python run.py
```
Open **http://localhost:8000**

| Login | Email | Password |
|---|---|---|
| Jaspreet (admin) | `jaspreet@jassura.com` | `Jassura@2026` (change `ADMIN_PASSWORD` in `.env` **before first run**) |
| Demo student (`--demo` only) | `student@jassura.com` | `student123` |

**Forgot / can't log in as Jaspreet?** Run `python reset_admin.py` (uses ADMIN_EMAIL / ADMIN_PASSWORD from `.env`) or `python reset_admin.py YourNewPassword`.

**Test a call locally:** open the site in two different browsers (e.g. Chrome + Edge), log in as the student in one and Jaspreet in the other, open the chat, press 📞 or 🎥.

## 2. Go live

1. Get a server (Render, Railway, a VPS, etc.) and a domain (e.g. jassura.com).
2. Set environment variables from `.env.example` — especially `SITE_URL=https://yourdomain`, a long random `SECRET_KEY`, `DEBUG=false` and a strong `ADMIN_PASSWORD`.
3. **HTTPS is required** for microphone/camera access in browsers (calls won't work on plain http except localhost).
4. Run with Docker (`docker build -t jassura . && docker run -p 8000:8000 -v jassura-data:/app/data -v jassura-uploads:/app/uploads --env-file .env jassura`) or `python run.py` behind Nginx/Caddy.
5. Keep **one** server process (chat and call signalling are in-memory). For multiple servers later, swap `app/realtime.py` to Redis pub/sub.
6. If you use Nginx, disable buffering for `/events` (`proxy_buffering off;`) so live chat stays instant.

### Deploy from GitHub to Render (easiest)
GitHub only stores the code; GitHub Pages cannot run this Python server. Render runs it straight from your GitHub repo:
1. Create a GitHub repo (e.g. `jassura`) and upload this folder (no `.env`, no `data/*.db` — `.gitignore` already skips them).
2. On render.com → **New → Blueprint** → pick the repo. Render reads `render.yaml`.
3. Fill in `ADMIN_PASSWORD` and `SITE_URL` (use `https://jassura.onrender.com` first; change later to your domain) → **Apply**.
4. After the build, open the URL and log in as Jaspreet. Every `git push` redeploys automatically.
5. Custom domain: Render → service → Settings → Custom Domains → add `jassura.com` and follow the DNS steps; then update `SITE_URL`.
The persistent disk at `/var/data` keeps the database and uploaded images safe across deploys (it needs a paid instance; the free instance has no disk, so data would be wiped on every restart).

### Payments (Stripe)
1. Create a Stripe account → Developers → API keys → put the secret key in `STRIPE_SECRET_KEY`.
2. Add a webhook to `https://yourdomain/stripe/webhook` for event `checkout.session.completed` and put its signing secret in `STRIPE_WEBHOOK_SECRET`.
Without a key, checkout runs in **demo mode** (no card charged) so you can test everything.

### Calls on mobile networks
Calls use a free Google STUN server, which works for most home/office Wi-Fi. For reliable calls on 4G/5G or strict corporate networks add a TURN server (e.g. Twilio Network Traversal, Metered.ca, or self-hosted coturn) via `TURN_URL / TURN_USERNAME / TURN_PASSWORD`.

## 3. Day-to-day for Jaspreet
- **Dashboard → Site settings:** upload your photo, edit About text, prices, contact & social links, announcement bar.
- **Products / Courses:** add items, upload images, mark featured. In a course, add lessons (paste a YouTube link + notes) and quiz questions.
- **Horoscopes:** update all 12 signs on one page and press Publish.
- **Inbox:** reply to clients; you get a pop-up when a new message or paid order arrives. Keep a tab open to show as *online* and receive calls.
- **Orders:** mark paid (e.g. bank transfer — this also unlocks courses), shipped, completed.
- **Certificates:** issued automatically when a student passes; you can issue manually or revoke.

## 4. Project structure
```
app/
  main.py            app setup, sessions, error pages
  config.py          settings from .env
  db.py              SQLite schema + helpers
  auth.py            password hashing, login, CSRF, admin guard
  realtime.py        live event hub (chat, presence, call signalling)
  routes_public.py   home, consult, horoscope, register/login, account, bookings
  routes_shop.py     shop, cart, checkout, Stripe, order fulfilment
  routes_learn.py    courses, lessons, quiz, certificates, verify
  routes_chat.py     chat pages + API, /events stream, call signalling
  routes_admin.py    admin dashboard
  certificates.py    PDF certificate (ReportLab + QR)
  payments.py        Stripe Checkout via REST
templates/           Jinja2 pages (admin/ for dashboard)
static/css, js       style.css · app.js (events, toasts) · chat.js · call.js (WebRTC)
seed.py              starter content
```

## 5. Notes
- Security: hashed passwords (PBKDF2), signed session cookies, CSRF tokens on every form/API call, admin-only routes, upload type/size limits.
- Lesson notes accept HTML (admin only) for headings and lists.
- Sample products, courses and horoscopes are placeholders — edit or delete them from the dashboard before launch.
- Astrology guidance disclaimer is in the footer and consult page; adjust to your own wording and add Terms/Privacy pages before taking payments.
