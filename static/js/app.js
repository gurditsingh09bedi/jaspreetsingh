/* Hermeticism — global client: API helper, live event stream, toasts. */
(function () {
  const J = window.JASSURA || {};
  const listeners = {};

  J.on = (event, fn) => ((listeners[event] = listeners[event] || []).push(fn));
  J.emit = (event, data) => (listeners[event] || []).forEach((fn) => { try { fn(data); } catch (e) { console.error(e); } });

  J.api = async (url, body, method) => {
    const res = await fetch(url, {
      method: method || (body === undefined ? "GET" : "POST"),
      headers: { "Content-Type": "application/json", "X-CSRF-Token": J.csrf, Accept: "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      credentials: "same-origin",
    });
    let data = {};
    try { data = await res.json(); } catch (_) {}
    if (!res.ok) throw new Error(data.error || "Request failed (" + res.status + ")");
    return data;
  };

  J.toast = (text, kind = "ok", href) => {
    const box = document.getElementById("flashes");
    if (!box) return;
    const el = document.createElement(href ? "a" : "div");
    el.className = "flash " + kind;
    el.textContent = text;
    if (href) { el.href = href; el.style.display = "block"; el.style.color = "inherit"; }
    box.appendChild(el);
    setTimeout(() => el.remove(), 6000);
  };

  J.escape = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  // auto-hide server flashes
  document.querySelectorAll("#flashes .flash").forEach((el) => setTimeout(() => el.remove(), 6000));

  // ---------- live events (Server-Sent Events) ----------
  if (J.me && "EventSource" in window) {
    let es;
    const connect = () => {
      es = new EventSource("/events");
      ["hello", "message", "typing", "read", "presence", "call", "notice"].forEach((evt) =>
        es.addEventListener(evt, (e) => { let d = {}; try { d = JSON.parse(e.data); } catch (_) {} J.emit(evt, d); })
      );
      es.onerror = () => { /* browser auto-reconnects using the retry hint */ };
    };
    connect();
    window.addEventListener("beforeunload", () => es && es.close());

    // global unread badge + toast for messages when not viewing that chat
    const badge = document.getElementById("unreadBadge");
    J.on("message", (m) => {
      if (m.sender_id === J.me.id || m.kind === "call") return;
      if (window.JASSURA_CHAT && window.JASSURA_CHAT.conversationId === m.conversation_id && !document.hidden) return;
      if (badge) { badge.textContent = (parseInt(badge.textContent || "0", 10) || 0) + 1; badge.classList.remove("hidden"); }
      const url = J.me.role === "admin" ? "/admin/chat/" + m.conversation_id : "/chat";
      J.toast((m.sender_name || "New message") + ": " + m.body.slice(0, 80), "ok", url);
    });
    J.on("notice", (n) => J.toast(n.text, "ok", n.url));
  }

  window.JASSURA = J;
})();
