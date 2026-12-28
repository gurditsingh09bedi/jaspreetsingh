/* Hermeticism — 1:1 voice & video calls over WebRTC.
   Signalling travels through the existing event stream (/events) + POST /api/call/... */
(function () {
  const J = window.JASSURA;
  if (!J || !J.me) return;
  const $ = (id) => document.getElementById(id);
  const overlay = $("callOverlay");
  if (!overlay) return;

  let call = null; // {id, media, role: 'caller'|'callee', otherName, otherId}
  let pc = null, localStream = null, pendingIce = [], ringTimer = null, clock = null, ringtone = null;

  // ---------- UI helpers ----------
  function show(state) {
    overlay.classList.remove("hidden");
    $("callName").textContent = call.otherName || "Call";
    $("callAvatar").textContent = (call.otherName || "?").charAt(0).toUpperCase();
    $("callStage").classList.toggle("audio", call.media !== "video" || state !== "active");
    $("callerInfo").classList.toggle("hidden", call.media === "video" && state === "active");
    $("incomingControls").classList.toggle("hidden", state !== "incoming");
    $("activeControls").classList.toggle("hidden", state === "incoming");
    $("btnCam").classList.toggle("hidden", call.media !== "video");
    const labels = { incoming: (call.media === "video" ? "Incoming video call" : "Incoming voice call"), ringing: "Ringing…", connecting: "Connecting…", active: "Connected" };
    $("callStatus").textContent = labels[state] || state;
  }

  function startClock() {
    const t0 = Date.now();
    clock = setInterval(() => {
      const s = Math.floor((Date.now() - t0) / 1000);
      $("callTimer").textContent = Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
    }, 1000);
  }

  function ring(on) {
    if (!on) { if (ringtone) { clearInterval(ringtone.timer); ringtone.ctx.close(); ringtone = null; } return; }
    try {
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const beep = () => {
        const o = ctx.createOscillator(), g = ctx.createGain();
        o.frequency.value = 660; g.gain.value = 0.08;
        o.connect(g); g.connect(ctx.destination); o.start(); o.stop(ctx.currentTime + 0.4);
      };
      beep();
      ringtone = { ctx, timer: setInterval(beep, 1500) };
    } catch (_) {}
  }

  async function getMedia(media) {
    try {
      return await navigator.mediaDevices.getUserMedia({ audio: true, video: media === "video" ? { width: 1280, height: 720 } : false });
    } catch (e) {
      throw new Error("Please allow microphone" + (media === "video" ? " and camera" : "") + " access to make calls.");
    }
  }

  function createPeer() {
    pc = new RTCPeerConnection({ iceServers: J.ice || [{ urls: "stun:stun.l.google.com:19302" }] });
    localStream.getTracks().forEach((t) => pc.addTrack(t, localStream));
    pc.onicecandidate = (e) => { if (e.candidate && call) J.api(`/api/call/${call.id}/signal`, { type: "ice", data: e.candidate }).catch(() => {}); };
    pc.ontrack = (e) => {
      const stream = e.streams[0];
      if (call.media === "video") $("remoteVideo").srcObject = stream;
      $("remoteAudio").srcObject = stream;
    };
    pc.onconnectionstatechange = () => {
      if (!pc) return;
      if (pc.connectionState === "connected") { show("active"); if (!clock) startClock(); }
      if (["failed", "closed"].includes(pc.connectionState)) hangUp(true);
    };
  }

  async function flushIce() {
    for (const c of pendingIce) { try { await pc.addIceCandidate(c); } catch (_) {} }
    pendingIce = [];
  }

  function cleanup() {
    ring(false);
    clearTimeout(ringTimer); clearInterval(clock); clock = null;
    if (pc) { pc.ontrack = pc.onicecandidate = pc.onconnectionstatechange = null; pc.close(); }
    if (localStream) localStream.getTracks().forEach((t) => t.stop());
    pc = localStream = null; pendingIce = []; call = null;
    $("remoteVideo").srcObject = null; $("localVideo").srcObject = null; $("remoteAudio").srcObject = null;
    $("callTimer").textContent = "";
    $("btnMute").classList.remove("off"); $("btnCam").classList.remove("off");
    overlay.classList.add("hidden");
  }

  async function hangUp(silent) {
    if (!call) return;
    const id = call.id;
    cleanup();
    if (!silent) J.api(`/api/call/${id}/end`, {}).catch(() => {});
  }

  // ---------- outgoing ----------
  J.startCall = async function (conversationId, media, otherName, otherId) {
    if (call) return J.toast("You're already on a call.", "err");
    if (!window.RTCPeerConnection) return J.toast("Your browser doesn't support calls. Try Chrome, Edge, Safari or Firefox.", "err");
    try {
      localStream = await getMedia(media);
    } catch (e) { return J.toast(e.message, "err"); }
    try {
      const res = await J.api(`/api/chat/${conversationId}/call`, { media });
      call = { id: res.call_id, media: res.media, role: "caller", otherName, otherId };
    } catch (e) {
      localStream.getTracks().forEach((t) => t.stop()); localStream = null;
      return J.toast(e.message, "err");
    }
    if (media === "video") $("localVideo").srcObject = localStream;
    show("ringing");
    ringTimer = setTimeout(() => { J.toast(otherName + " didn't answer.", "err"); hangUp(false); }, 45000);
  };

  // ---------- incoming + signalling ----------
  J.on("call", async (d) => {
    if (d.type === "incoming") {
      if (call) { J.api(`/api/call/${d.call_id}/decline`, {}).catch(() => {}); return; }
      call = { id: d.call_id, media: d.media, role: "callee", otherName: d.from.name, otherId: d.from.id };
      show("incoming"); ring(true);
      ringTimer = setTimeout(() => { if (call && call.id === d.call_id && !pc) cleanup(); }, 45000);
      if (document.hidden && "Notification" in window && Notification.permission === "granted") {
        new Notification("Incoming call", { body: d.from.name + " is calling you on " + (document.title.split(" — ")[0] || "Hermeticism") });
      }
      return;
    }
    if (!call || d.call_id !== call.id) return;
    try {
      if (d.type === "accepted" && call.role === "caller") {
        clearTimeout(ringTimer); show("connecting");
        createPeer();
        const offer = await pc.createOffer();
        await pc.setLocalDescription(offer);
        await J.api(`/api/call/${call.id}/signal`, { type: "offer", data: offer });
      } else if (d.type === "offer" && pc) {
        await pc.setRemoteDescription(d.data);
        await flushIce();
        const answer = await pc.createAnswer();
        await pc.setLocalDescription(answer);
        await J.api(`/api/call/${call.id}/signal`, { type: "answer", data: answer });
      } else if (d.type === "answer" && pc) {
        await pc.setRemoteDescription(d.data);
        await flushIce();
      } else if (d.type === "ice") {
        if (pc && pc.remoteDescription) await pc.addIceCandidate(d.data).catch(() => {});
        else pendingIce.push(d.data);
      } else if (d.type === "declined") {
        J.toast(call.otherName + " is busy right now. Try again later or send a message.", "err"); cleanup();
      } else if (d.type === "ended") {
        J.toast("Call ended."); cleanup();
      }
    } catch (e) { console.error(e); J.toast("Call failed: " + e.message, "err"); hangUp(false); }
  });

  // other party disconnected entirely
  J.on("presence", (p) => { if (call && !p.online && p.user_id === call.otherId) { J.toast(call.otherName + " went offline."); hangUp(false); } });

  // ---------- buttons ----------
  $("btnAccept").onclick = async () => {
    if (!call) return;
    ring(false); clearTimeout(ringTimer);
    try { localStream = await getMedia(call.media); } catch (e) { J.toast(e.message, "err"); return hangUpDecline(); }
    if (call.media === "video") $("localVideo").srcObject = localStream;
    createPeer();
    show("connecting");
    J.api(`/api/call/${call.id}/accept`, {}).catch((e) => { J.toast(e.message, "err"); cleanup(); });
  };
  function hangUpDecline() { if (!call) return; const id = call.id; cleanup(); J.api(`/api/call/${id}/decline`, {}).catch(() => {}); }
  $("btnDecline").onclick = hangUpDecline;
  $("btnHang").onclick = () => hangUp(false);
  $("btnMute").onclick = (e) => {
    if (!localStream) return;
    const t = localStream.getAudioTracks()[0]; if (!t) return;
    t.enabled = !t.enabled; e.currentTarget.classList.toggle("off", !t.enabled);
  };
  $("btnCam").onclick = (e) => {
    if (!localStream) return;
    const t = localStream.getVideoTracks()[0]; if (!t) return;
    t.enabled = !t.enabled; e.currentTarget.classList.toggle("off", !t.enabled);
  };
  window.addEventListener("pagehide", () => {
    if (!call) return;
    fetch(`/api/call/${call.id}/end`, { method: "POST", keepalive: true, credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": J.csrf }, body: "{}" });
  });

  if ("Notification" in window && Notification.permission === "default") {
    document.addEventListener("click", () => Notification.requestPermission().catch(() => {}), { once: true });
  }
})();
