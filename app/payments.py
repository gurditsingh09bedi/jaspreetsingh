"""Stripe Checkout using Stripe's REST API directly (no SDK needed).
If STRIPE_SECRET_KEY is empty the site runs in DEMO mode: orders can be marked paid
from the checkout screen so you can test every flow before going live."""
import hashlib
import hmac
import json
import time
import urllib.parse
import urllib.request

from .config import CURRENCY, SITE_URL, STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET

API = "https://api.stripe.com/v1"


def enabled() -> bool:
    return bool(STRIPE_SECRET_KEY)


def _post(path: str, fields: list[tuple[str, str]]) -> dict:
    data = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(f"{API}{path}", data=data, method="POST")
    req.add_header("Authorization", f"Bearer {STRIPE_SECRET_KEY}")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read())


def _get(path: str) -> dict:
    req = urllib.request.Request(f"{API}{path}")
    req.add_header("Authorization", f"Bearer {STRIPE_SECRET_KEY}")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read())


def create_checkout(order: dict, items: list[dict], email: str) -> dict:
    fields: list[tuple[str, str]] = [
        ("mode", "payment"),
        ("customer_email", email),
        ("client_reference_id", str(order["id"])),
        ("metadata[order_id]", str(order["id"])),
        ("success_url", f"{SITE_URL}/checkout/success?order={order['id']}&session_id={{CHECKOUT_SESSION_ID}}"),
        ("cancel_url", f"{SITE_URL}/checkout/{order['id']}"),
    ]
    for i, it in enumerate(items):
        fields += [
            (f"line_items[{i}][quantity]", str(it["qty"])),
            (f"line_items[{i}][price_data][currency]", CURRENCY),
            (f"line_items[{i}][price_data][unit_amount]", str(it["unit_pence"])),
            (f"line_items[{i}][price_data][product_data][name]", it["name"]),
        ]
    return _post("/checkout/sessions", fields)


def session_is_paid(session_id: str) -> bool:
    try:
        return _get(f"/checkout/sessions/{urllib.parse.quote(session_id)}").get("payment_status") == "paid"
    except Exception:
        return False


def verify_webhook(payload: bytes, sig_header: str, tolerance: int = 300) -> dict | None:
    if not STRIPE_WEBHOOK_SECRET:
        return None
    try:
        parts = dict(p.split("=", 1) for p in sig_header.split(","))
        ts = int(parts["t"])
        expected = hmac.new(STRIPE_WEBHOOK_SECRET.encode(), f"{ts}.".encode() + payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, parts.get("v1", "")) or abs(time.time() - ts) > tolerance:
            return None
        return json.loads(payload)
    except Exception:
        return None
