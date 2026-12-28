"""One-to-one chat with Jaspreet, live events (SSE) and WebRTC call signalling."""
import asyncio
import json

from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse, StreamingResponse
from starlette.routing import Route

from . import auth, db, realtime
from .common import redirect, render

MAX_LEN = 4000


def _get_or_create_conversation(user_id: int) -> dict:
    conv = db.one("SELECT * FROM conversations WHERE user_id = ?", (user_id,))
    if not conv:
        db.run("INSERT OR IGNORE INTO conversations(user_id, created_at) VALUES(?,?)", (user_id, db.now()))
        conv = db.one("SELECT * FROM conversations WHERE user_id = ?", (user_id,))
    return conv


def _access(request: Request, conv_id: int) -> tuple[dict, dict, dict]:
    """Return (me, conversation, other_party) or raise 404."""
    me = auth.current_user(request)
    if not me:
        raise HTTPException(401)
    conv = db.one("SELECT * FROM conversations WHERE id = ?", (conv_id,))
    if not conv:
        raise HTTPException(404)
    admin = auth.admin_user()
    if me["role"] == "admin":
        other = db.one("SELECT id, name, email, role, dob, birth_time, birth_place, phone FROM users WHERE id = ?", (conv["user_id"],))
    elif conv["user_id"] == me["id"]:
        other = {"id": admin["id"], "name": admin["name"], "role": "admin"}
    else:
        raise HTTPException(404)
    return me, conv, other


def _msg_out(m: dict) -> dict:
    return {"id": m["id"], "conversation_id": m["conversation_id"], "sender_id": m["sender_id"], "body": m["body"], "kind": m["kind"], "created_at": m["created_at"]}


def post_message(conv: dict, sender: dict, body: str, kind: str = "text") -> dict:
    ts = db.now()
    mid = db.run("INSERT INTO messages(conversation_id, sender_id, body, kind, created_at) VALUES(?,?,?,?,?)", (conv["id"], sender["id"], body, kind, ts))
    if sender["role"] == "admin":
        db.run("UPDATE conversations SET user_unread = user_unread + 1, last_message_at = ? WHERE id = ?", (ts, conv["id"]))
    else:
        db.run("UPDATE conversations SET admin_unread = admin_unread + 1, last_message_at = ? WHERE id = ?", (ts, conv["id"]))
    msg = _msg_out(db.one("SELECT * FROM messages WHERE id = ?", (mid,)))
    msg["sender_name"] = sender["name"]
    admin = auth.admin_user()
    for uid in {conv["user_id"], admin["id"]}:
        realtime.publish(uid, "message", msg)
    return msg


# ---------- pages ----------
@auth.login_required
async def chat_page(request: Request):
    me = auth.current_user(request)
    if me["role"] == "admin":
        return redirect("/admin/inbox")
    conv = _get_or_create_conversation(me["id"])
    return _render_chat(request, conv["id"])


@auth.admin_required
async def admin_chat_page(request: Request):
    return _render_chat(request, request.path_params["cid"])


def _render_chat(request: Request, conv_id: int):
    me, conv, other = _access(request, conv_id)
    messages = db.all_("SELECT * FROM messages WHERE conversation_id = ? ORDER BY id DESC LIMIT 100", (conv["id"],))[::-1]
    _mark_read(me, conv)
    inbox = _inbox() if me["role"] == "admin" else []
    return render(request, "chat.html", {"conv": conv, "other": other, "messages": messages, "other_online": realtime.is_online(other["id"]), "inbox": inbox})


def _inbox() -> list[dict]:
    rows = db.all_(
        """SELECT c.*, u.name, u.email,
                  (SELECT body FROM messages m WHERE m.conversation_id = c.id ORDER BY m.id DESC LIMIT 1) AS last_body
           FROM conversations c JOIN users u ON u.id = c.user_id
           ORDER BY COALESCE(c.last_message_at, c.created_at) DESC"""
    )
    for r in rows:
        r["online"] = realtime.is_online(r["user_id"])
    return rows


def _mark_read(me: dict, conv: dict) -> None:
    col = "admin_unread" if me["role"] == "admin" else "user_unread"
    db.run(f"UPDATE conversations SET {col} = 0 WHERE id = ?", (conv["id"],))


# ---------- JSON API ----------
async def _json(request: Request) -> dict:
    await auth.check_csrf(request)
    try:
        return await request.json()
    except json.JSONDecodeError:
        raise HTTPException(400, "Invalid JSON")


async def api_messages(request: Request):
    me, conv, _ = _access(request, request.path_params["cid"])
    after = int(request.query_params.get("after") or 0)
    rows = db.all_("SELECT * FROM messages WHERE conversation_id = ? AND id > ? ORDER BY id LIMIT 200", (conv["id"], after))
    return JSONResponse({"messages": [_msg_out(r) for r in rows]})


async def api_send(request: Request):
    me, conv, _ = _access(request, request.path_params["cid"])
    data = await _json(request)
    body = str(data.get("body") or "").strip()[:MAX_LEN]
    if not body:
        raise HTTPException(400, "Empty message")
    return JSONResponse({"message": post_message(conv, me, body)})


async def api_read(request: Request):
    me, conv, other = _access(request, request.path_params["cid"])
    await auth.check_csrf(request)
    _mark_read(me, conv)
    realtime.publish(other["id"], "read", {"conversation_id": conv["id"], "by": me["id"]})
    return JSONResponse({"ok": True})


async def api_typing(request: Request):
    me, conv, other = _access(request, request.path_params["cid"])
    await auth.check_csrf(request)
    realtime.publish(other["id"], "typing", {"conversation_id": conv["id"], "user_id": me["id"], "name": me["name"]})
    return JSONResponse({"ok": True})


# ---------- Server-Sent Events ----------
async def events(request: Request):
    me = auth.current_user(request)
    if not me:
        raise HTTPException(401)
    db.run("UPDATE users SET last_seen = ? WHERE id = ?", (db.now(), me["id"]))
    queue = realtime.subscribe(me["id"])

    async def stream():
        try:
            yield "retry: 3000\n\n"
            yield f"event: hello\ndata: {json.dumps({'user_id': me['id']})}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    payload = await asyncio.wait_for(queue.get(), timeout=15)
                    yield payload
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        finally:
            realtime.unsubscribe(me["id"], queue)
            db.run("UPDATE users SET last_seen = ? WHERE id = ?", (db.now(), me["id"]))

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---------- calls (WebRTC signalling) ----------
def _call_access(request: Request) -> tuple[dict, dict, dict, int]:
    me = auth.current_user(request)
    if not me:
        raise HTTPException(401)
    call = db.one("SELECT * FROM calls WHERE id = ?", (request.path_params["call_id"],))
    if not call or me["id"] not in (call["caller_id"], call["callee_id"]):
        raise HTTPException(404)
    other_id = call["callee_id"] if me["id"] == call["caller_id"] else call["caller_id"]
    conv = db.one("SELECT * FROM conversations WHERE id = ?", (call["conversation_id"],))
    return me, call, conv, other_id


async def call_start(request: Request):
    me, conv, other = _access(request, request.path_params["cid"])
    data = await _json(request)
    media = "video" if data.get("media") == "video" else "audio"
    if not realtime.is_online(other["id"]):
        return JSONResponse({"error": f"{other['name']} is offline right now. Leave a message or book a call slot."}, status_code=409)
    # expire abandoned calls (tab closed mid-ring / mid-call)
    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc)
    db.run("UPDATE calls SET status='missed', ended_at=? WHERE status='ringing' AND started_at < ?", (db.now(), (now - timedelta(seconds=60)).isoformat()))
    db.run("UPDATE calls SET status='ended', ended_at=? WHERE status='active' AND started_at < ?", (db.now(), (now - timedelta(hours=3)).isoformat()))
    busy = db.one("SELECT id FROM calls WHERE status IN ('ringing','active') AND (caller_id IN (?,?) OR callee_id IN (?,?))", (me["id"], other["id"], me["id"], other["id"]))
    if busy:
        return JSONResponse({"error": "A call is already in progress."}, status_code=409)
    call_id = db.run("INSERT INTO calls(conversation_id, caller_id, callee_id, media, started_at) VALUES(?,?,?,?,?)", (conv["id"], me["id"], other["id"], media, db.now()))
    realtime.publish(other["id"], "call", {"type": "incoming", "call_id": call_id, "media": media, "from": {"id": me["id"], "name": me["name"]}, "conversation_id": conv["id"]})
    return JSONResponse({"call_id": call_id, "media": media})


async def call_signal(request: Request):
    me, call, _, other_id = _call_access(request)
    data = await _json(request)
    kind = data.get("type")
    if kind not in ("offer", "answer", "ice"):
        raise HTTPException(400)
    realtime.publish(other_id, "call", {"type": kind, "call_id": call["id"], "data": data.get("data")})
    return JSONResponse({"ok": True})


async def call_action(request: Request):
    me, call, conv, other_id = _call_access(request)
    await auth.check_csrf(request)
    action = request.path_params["action"]
    ts = db.now()
    if action == "accept" and call["status"] == "ringing" and me["id"] == call["callee_id"]:
        db.run("UPDATE calls SET status='active', answered_at=? WHERE id=?", (ts, call["id"]))
        realtime.publish(other_id, "call", {"type": "accepted", "call_id": call["id"]})
    elif action == "decline" and call["status"] == "ringing":
        db.run("UPDATE calls SET status='declined', ended_at=? WHERE id=?", (ts, call["id"]))
        realtime.publish(other_id, "call", {"type": "declined", "call_id": call["id"]})
        _log_call(conv, call, "declined")
    elif action == "end" and call["status"] in ("ringing", "active"):
        status = "ended" if call["status"] == "active" else "missed"
        db.run("UPDATE calls SET status=?, ended_at=? WHERE id=?", (status, ts, call["id"]))
        realtime.publish(other_id, "call", {"type": "ended", "call_id": call["id"]})
        _log_call(conv, call, status)
    return JSONResponse({"ok": True})


def _log_call(conv: dict, call: dict, status: str) -> None:
    call = db.one("SELECT * FROM calls WHERE id = ?", (call["id"],))
    caller = db.one("SELECT id, name, role FROM users WHERE id = ?", (call["caller_id"],))
    label = "Video call" if call["media"] == "video" else "Voice call"
    if status == "ended" and call["answered_at"]:
        from datetime import datetime
        secs = int((datetime.fromisoformat(call["ended_at"]) - datetime.fromisoformat(call["answered_at"])).total_seconds())
        text = f"{label} · {secs // 60}m {secs % 60:02d}s"
    elif status == "declined":
        text = f"{label} declined"
    else:
        text = f"Missed {label.lower()}"
    post_message(conv, caller, text, kind="call")


routes = [
    Route("/chat", chat_page),
    Route("/admin/chat/{cid:int}", admin_chat_page),
    Route("/events", events),
    Route("/api/chat/{cid:int}/messages", api_messages),
    Route("/api/chat/{cid:int}/send", api_send, methods=["POST"]),
    Route("/api/chat/{cid:int}/read", api_read, methods=["POST"]),
    Route("/api/chat/{cid:int}/typing", api_typing, methods=["POST"]),
    Route("/api/chat/{cid:int}/call", call_start, methods=["POST"]),
    Route("/api/call/{call_id:int}/signal", call_signal, methods=["POST"]),
    Route("/api/call/{call_id:int}/{action:str}", call_action, methods=["POST"]),
]
