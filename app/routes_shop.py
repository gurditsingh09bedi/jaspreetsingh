"""Product shop, cart, checkout (Stripe or demo) and order fulfilment."""
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from . import auth, db, payments, realtime
from .common import flash, redirect, render


async def shop(request: Request):
    cat = request.query_params.get("category", "")
    q = request.query_params.get("q", "").strip()
    sql, params = "SELECT * FROM products WHERE active = 1", []
    if cat:
        sql += " AND category = ?"
        params.append(cat)
    if q:
        sql += " AND (name LIKE ? OR short LIKE ?)"
        params += [f"%{q}%", f"%{q}%"]
    products = db.all_(sql + " ORDER BY featured DESC, id DESC", params)
    cats = [r["category"] for r in db.all_("SELECT DISTINCT category FROM products WHERE active = 1 ORDER BY category")]
    return render(request, "shop.html", {"products": products, "cats": cats, "cat": cat, "q": q})


async def product(request: Request):
    p = db.one("SELECT * FROM products WHERE slug = ? AND active = 1", (request.path_params["slug"],))
    if not p:
        raise HTTPException(404)
    related = db.all_("SELECT * FROM products WHERE active = 1 AND category = ? AND id != ? LIMIT 3", (p["category"], p["id"]))
    return render(request, "product.html", {"p": p, "related": related})


# ---------- cart (kept in the signed session cookie) ----------
def _cart(request: Request) -> list[dict]:
    return request.session.setdefault("cart", [])


def cart_lines(request: Request) -> tuple[list[dict], int]:
    lines, total = [], 0
    for item in _cart(request):
        p = db.one("SELECT * FROM products WHERE id = ? AND active = 1", (item["id"],))
        if not p:
            continue
        qty = max(1, min(int(item["qty"]), p["stock"] if not p["is_digital"] else 99))
        lines.append({"p": p, "qty": qty, "line": p["price_pence"] * qty})
        total += p["price_pence"] * qty
    return lines, total


async def cart_add(request: Request):
    form = await request.form()
    await auth.check_csrf(request, form)
    pid = int(form.get("product_id") or 0)
    qty = max(1, int(form.get("qty") or 1))
    p = db.one("SELECT * FROM products WHERE id = ? AND active = 1", (pid,))
    if not p:
        raise HTTPException(404)
    if not p["is_digital"] and p["stock"] <= 0:
        flash(request, "Sorry, that item is out of stock.", "err")
        return redirect(f"/shop/{p['slug']}")
    cart = _cart(request)
    for item in cart:
        if item["id"] == pid:
            item["qty"] += qty
            break
    else:
        cart.append({"id": pid, "qty": qty})
    request.session["cart"] = cart
    flash(request, f"Added {p['name']} to your cart.")
    return redirect(form.get("back") or "/cart")


async def cart_view(request: Request):
    lines, total = cart_lines(request)
    return render(request, "cart.html", {"lines": lines, "total": total})


async def cart_update(request: Request):
    form = await request.form()
    await auth.check_csrf(request, form)
    new = []
    for item in _cart(request):
        qty = int(form.get(f"qty_{item['id']}", item["qty"]) or 0)
        if qty > 0 and not form.get(f"remove_{item['id']}"):
            new.append({"id": item["id"], "qty": qty})
    request.session["cart"] = new
    return redirect("/cart")


# ---------- orders ----------
def create_order(user_id: int, items: list[dict], needs_shipping: bool) -> int:
    total = sum(i["unit_pence"] * i["qty"] for i in items)
    with db.tx() as c:
        cur = c.execute(
            "INSERT INTO orders(user_id, total_pence, needs_shipping, created_at) VALUES(?,?,?,?)",
            (user_id, total, int(needs_shipping), db.now()),
        )
        oid = cur.lastrowid
        for i in items:
            c.execute(
                "INSERT INTO order_items(order_id, item_type, item_id, name, unit_pence, qty) VALUES(?,?,?,?,?,?)",
                (oid, i["item_type"], i["item_id"], i["name"], i["unit_pence"], i["qty"]),
            )
    return oid


def fulfil_order(order_id: int) -> None:
    """Mark an order paid (idempotent) and grant everything it contains."""
    order = db.one("SELECT * FROM orders WHERE id = ?", (order_id,))
    if not order or order["status"] != "pending":
        return
    items = db.all_("SELECT * FROM order_items WHERE order_id = ?", (order_id,))
    with db.tx() as c:
        c.execute("UPDATE orders SET status = 'paid', paid_at = ? WHERE id = ?", (db.now(), order_id))
        for it in items:
            if it["item_type"] == "product":
                c.execute("UPDATE products SET stock = MAX(0, stock - ?) WHERE id = ? AND is_digital = 0", (it["qty"], it["item_id"]))
            elif it["item_type"] == "course":
                c.execute(
                    """INSERT INTO enrollments(user_id, course_id, status, created_at) VALUES(?,?, 'active', ?)
                       ON CONFLICT(user_id, course_id) DO UPDATE SET status = 'active'""",
                    (order["user_id"], it["item_id"], db.now()),
                )
    admin = auth.admin_user()
    if admin:
        realtime.publish(admin["id"], "notice", {"text": f"New paid order #{order_id}", "url": f"/admin/orders/{order_id}"})


@auth.login_required
async def checkout_start(request: Request):
    form = await request.form()
    await auth.check_csrf(request, form)
    lines, _ = cart_lines(request)
    if not lines:
        flash(request, "Your cart is empty.", "err")
        return redirect("/shop")
    items = [{"item_type": "product", "item_id": l["p"]["id"], "name": l["p"]["name"], "unit_pence": l["p"]["price_pence"], "qty": l["qty"]} for l in lines]
    needs_shipping = any(not l["p"]["is_digital"] for l in lines)
    oid = create_order(auth.current_user(request)["id"], items, needs_shipping)
    request.session["cart"] = []
    return redirect(f"/checkout/{oid}")


def _own_order(request: Request) -> dict:
    user = auth.current_user(request)
    order = db.one("SELECT * FROM orders WHERE id = ?", (request.path_params["oid"],))
    if not order or (order["user_id"] != user["id"] and user["role"] != "admin"):
        raise HTTPException(404)
    return order


@auth.login_required
async def checkout(request: Request):
    order = _own_order(request)
    items = db.all_("SELECT * FROM order_items WHERE order_id = ?", (order["id"],))
    return render(request, "checkout.html", {"order": order, "items": items})


@auth.login_required
async def checkout_pay(request: Request):
    order = _own_order(request)
    form = await request.form()
    await auth.check_csrf(request, form)
    if order["status"] != "pending":
        return redirect(f"/orders/{order['id']}")
    if order["needs_shipping"]:
        name, address = (form.get("shipping_name") or "").strip(), (form.get("shipping_address") or "").strip()
        if not name or not address:
            flash(request, "Please enter your delivery name and address.", "err")
            return redirect(f"/checkout/{order['id']}")
        db.run(
            "UPDATE orders SET shipping_name=?, shipping_address=?, phone=?, notes=? WHERE id=?",
            (name, address, (form.get("phone") or "").strip(), (form.get("notes") or "").strip(), order["id"]),
        )
    user = auth.current_user(request)
    if order["total_pence"] == 0:
        fulfil_order(order["id"])
        return redirect(f"/checkout/success?order={order['id']}")
    if payments.enabled():
        items = db.all_("SELECT * FROM order_items WHERE order_id = ?", (order["id"],))
        try:
            session = payments.create_checkout(order, items, user["email"])
        except Exception as exc:  # network / Stripe error
            flash(request, f"Payment could not be started: {exc}", "err")
            return redirect(f"/checkout/{order['id']}")
        db.run("UPDATE orders SET stripe_session_id = ? WHERE id = ?", (session["id"], order["id"]))
        return redirect(session["url"])
    # DEMO MODE — no Stripe key configured
    fulfil_order(order["id"])
    return redirect(f"/checkout/success?order={order['id']}&demo=1")


@auth.login_required
async def checkout_success(request: Request):
    oid = int(request.query_params.get("order") or 0)
    order = db.one("SELECT * FROM orders WHERE id = ? AND user_id = ?", (oid, auth.current_user(request)["id"]))
    if not order:
        raise HTTPException(404)
    sid = request.query_params.get("session_id")
    if order["status"] == "pending" and sid and sid == order["stripe_session_id"] and payments.session_is_paid(sid):
        fulfil_order(oid)
        order = db.one("SELECT * FROM orders WHERE id = ?", (oid,))
    items = db.all_("SELECT * FROM order_items WHERE order_id = ?", (oid,))
    return render(request, "order.html", {"order": order, "items": items, "just_paid": True})


@auth.login_required
async def order_view(request: Request):
    order = _own_order(request)
    items = db.all_("SELECT * FROM order_items WHERE order_id = ?", (order["id"],))
    return render(request, "order.html", {"order": order, "items": items, "just_paid": False})


async def stripe_webhook(request: Request):
    payload = await request.body()
    event = payments.verify_webhook(payload, request.headers.get("stripe-signature", ""))
    if not event:
        return JSONResponse({"ok": False}, status_code=400)
    if event.get("type") == "checkout.session.completed":
        obj = event["data"]["object"]
        oid = int((obj.get("metadata") or {}).get("order_id") or obj.get("client_reference_id") or 0)
        if oid and obj.get("payment_status") == "paid":
            fulfil_order(oid)
    return JSONResponse({"ok": True})


routes = [
    Route("/shop", shop),
    Route("/shop/{slug}", product),
    Route("/cart", cart_view),
    Route("/cart/add", cart_add, methods=["POST"]),
    Route("/cart/update", cart_update, methods=["POST"]),
    Route("/checkout", checkout_start, methods=["POST"]),
    Route("/checkout/success", checkout_success),
    Route("/checkout/{oid:int}", checkout),
    Route("/checkout/{oid:int}/pay", checkout_pay, methods=["POST"]),
    Route("/orders/{oid:int}", order_view),
    Route("/stripe/webhook", stripe_webhook, methods=["POST"]),
]
