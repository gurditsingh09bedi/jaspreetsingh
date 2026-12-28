/* Hermeticism — live 1:1 chat page */
(function () {
  const J = window.JASSURA, C = window.JASSURA_CHAT;
  if (!J || !C) return;
  const body = document.getElementById("chatBody");
  const form = document.getElementById("chatForm");
  const input = document.getElementById("chatInput");
  const typingEl = document.getElementById("typing");
  const statusEl = document.getElementById("otherStatus");
  const dotEl = document.getElementById("otherDot");
  let lastId = C.lastId || 0, typingTimer = null, lastTypingSent = 0;
  const seen = new Set();
  body.querySelectorAll("[data-id]").forEach((el) => seen.add(+el.dataset.id));

  const fmtTime = (iso) => new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  const scrollDown = () => { body.scrollTop = body.scrollHeight; };

  function add(m) {
    if (seen.has(m.id) || m.conversation_id !== C.conversationId) return;
    seen.add(m.id); lastId = Math.max(lastId, m.id);
    const empty = document.getElementById("chatEmpty"); if (empty) empty.remove();
    const el = document.createElement("div");
    el.dataset.id = m.id;
    if (m.kind === "call") { el.className = "bubble call"; el.textContent = "📞 " + m.body; }
    else {
      el.className = "bubble " + (m.sender_id === J.me.id ? "me" : "them");
      el.innerHTML = J.escape(m.body) + "<time>" + fmtTime(m.created_at) + "</time>";
    }
    const nearBottom = body.scrollHeight - body.scrollTop - body.clientHeight < 160;
    body.appendChild(el);
    if (nearBottom || m.sender_id === J.me.id) scrollDown();
  }

  async function send(text) {
    input.value = ""; autosize();
    try { const r = await J.api(`/api/chat/${C.conversationId}/send`, { body: text }); add(r.message); }
    catch (e) { J.toast(e.message, "err"); input.value = text; }
  }

  function autosize() { input.style.height = "46px"; input.style.height = Math.min(input.scrollHeight, 140) + "px"; }

  form.addEventListener("submit", (e) => { e.preventDefault(); const t = input.value.trim(); if (t) send(t); });
  input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); } });
  input.addEventListener("input", () => {
    autosize();
    if (Date.now() - lastTypingSent > 2500) { lastTypingSent = Date.now(); J.api(`/api/chat/${C.conversationId}/typing`, {}).catch(() => {}); }
  });

  J.on("message", (m) => { add(m); if (m.sender_id !== J.me.id && !document.hidden) markRead(); typingEl.textContent = ""; });
  J.on("typing", (t) => {
    if (t.conversation_id !== C.conversationId) return;
    typingEl.textContent = t.name + " is typing…";
    clearTimeout(typingTimer); typingTimer = setTimeout(() => (typingEl.textContent = ""), 3500);
  });
  J.on("presence", (p) => {
    if (p.user_id !== C.otherId) return;
    setOnline(p.online);
  });
  function setOnline(on) {
    if (dotEl) dotEl.classList.toggle("on", on);
    if (statusEl) statusEl.textContent = on ? "Online now" : "Offline — messages will be delivered";
    document.querySelectorAll(`[data-presence="${C.otherId}"]`).forEach((d) => d.classList.toggle("on", on));
  }
  // catch-up after reconnects (e.g. phone sleeping)
  J.on("hello", async () => {
    try { const r = await J.api(`/api/chat/${C.conversationId}/messages?after=${lastId}`); r.messages.forEach(add); } catch (_) {}
  });

  function markRead() { J.api(`/api/chat/${C.conversationId}/read`, {}).catch(() => {}); }
  document.addEventListener("visibilitychange", () => { if (!document.hidden) markRead(); });

  document.querySelectorAll("[data-call]").forEach((btn) =>
    btn.addEventListener("click", () => J.startCall(C.conversationId, btn.dataset.call, C.otherName, C.otherId))
  );
  document.querySelectorAll("[data-quick]").forEach((btn) => btn.addEventListener("click", () => send(btn.dataset.quick)));

  body.querySelectorAll("time[data-ts]").forEach((t) => (t.textContent = fmtTime(t.dataset.ts)));
  scrollDown();
})();
