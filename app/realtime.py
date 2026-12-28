"""In-process real-time hub (Server-Sent Events).

Every logged-in browser tab opens one EventSource on /events. The server pushes
chat messages, typing indicators, presence and WebRTC call-signalling through it,
and the browser sends its own actions with ordinary POST requests.

This works behind any proxy/CDN, needs no extra packages and is perfect for a
single server. To run several server processes, replace `_publish` with Redis pub/sub.
"""
import asyncio
import json
from collections import defaultdict

_subscribers: dict[int, set[asyncio.Queue]] = defaultdict(set)
_loop: asyncio.AbstractEventLoop | None = None


def subscribe(user_id: int) -> asyncio.Queue:
    global _loop
    _loop = asyncio.get_running_loop()
    q: asyncio.Queue = asyncio.Queue(maxsize=200)
    first = not _subscribers[user_id]
    _subscribers[user_id].add(q)
    if first:
        broadcast_presence(user_id, True)
    return q


def unsubscribe(user_id: int, q: asyncio.Queue) -> None:
    _subscribers[user_id].discard(q)
    if not _subscribers[user_id]:
        _subscribers.pop(user_id, None)
        broadcast_presence(user_id, False)


def is_online(user_id: int | None) -> bool:
    return bool(user_id and _subscribers.get(user_id))


def online_user_ids() -> list[int]:
    return [uid for uid, qs in _subscribers.items() if qs]


def _put(q: asyncio.Queue, payload: str) -> None:
    try:
        q.put_nowait(payload)
    except asyncio.QueueFull:
        pass  # slow client — drop rather than block everyone


def publish(user_id: int, event: str, data: dict) -> None:
    payload = f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"
    for q in list(_subscribers.get(user_id, ())):
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is _loop:
            _put(q, payload)
        elif _loop is not None:
            _loop.call_soon_threadsafe(_put, q, payload)


def broadcast_presence(user_id: int, online: bool) -> None:
    for uid in list(_subscribers.keys()):
        if uid != user_id:
            publish(uid, "presence", {"user_id": user_id, "online": online})
