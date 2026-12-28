/* Hermeticism — static site engine (GitHub Pages). Content lives in data.js. */
(function () {
  const S = window.SITE || {};
  const $ = (sel, el = document) => el.querySelector(sel);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const nl2br = (s) => esc(s).replace(/\n/g, "<br>");
  const money = (n) => (!n ? "Free" : "₹" + Number(n).toLocaleString("en-IN"));
  const qs = (k) => new URLSearchParams(location.search).get(k);
  const tel = (p) => "tel:" + String(p || "").replace(/\s+/g, "");
  const wa = (text) => "https://wa.me/" + S.whatsapp + "?text=" + encodeURIComponent(text);
  const initial = (S.astrologer || S.name || "J").charAt(0).toUpperCase();

  const SIGNS = [
    ["aries", "♈", "Mar 21 – Apr 19", "Fire", [3, 21]], ["taurus", "♉", "Apr 20 – May 20", "Earth", [4, 20]],
    ["gemini", "♊", "May 21 – Jun 20", "Air", [5, 21]], ["cancer", "♋", "Jun 21 – Jul 22", "Water", [6, 21]],
    ["leo", "♌", "Jul 23 – Aug 22", "Fire", [7, 23]], ["virgo", "♍", "Aug 23 – Sep 22", "Earth", [8, 23]],
    ["libra", "♎", "Sep 23 – Oct 22", "Air", [9, 23]], ["scorpio", "♏", "Oct 23 – Nov 21", "Water", [10, 23]],
    ["sagittarius", "♐", "Nov 22 – Dec 21", "Fire", [11, 22]], ["capricorn", "♑", "Dec 22 – Jan 19", "Earth", [12, 22]],
    ["aquarius", "♒", "Jan 20 – Feb 18", "Air", [1, 20]], ["pisces", "♓", "Feb 19 – Mar 20", "Water", [2, 19]],
  ].map(([key, sym, dates, element, start]) => ({ key, sym: sym + "\uFE0E", dates, element, start, name: key[0].toUpperCase() + key.slice(1) }));

  function sunSign(d) {
    const md = [d.getMonth() + 1, d.getDate()];
    const sorted = [...SIGNS].sort((a, b) => a.start[0] - b.start[0] || a.start[1] - b.start[1]);
    let sign = "capricorn";
    for (const z of sorted) if (md[0] > z.start[0] || (md[0] === z.start[0] && md[1] >= z.start[1])) sign = z.key;
    return sign;
  }

  // Photo just uploaded from admin may not be on GitHub Pages yet: load it straight from the repo.
  window.hmImgFix = function (img) {
    const tries = +(img.dataset.tries || 0); img.dataset.tries = tries + 1;
    const m = location.hostname.match(/^([^.]+)\.github\.io$/i);
    const rel = (img.dataset.rel = img.dataset.rel || img.getAttribute("src"));
    if (!m || /^(https?:|data:|blob:)/.test(rel) || tries > 1) { img.onerror = null; img.style.display = "none"; return; }
    const seg = location.pathname.split("/").filter(Boolean)[0] || "";
    const repo = seg && !seg.endsWith(".html") ? seg : location.hostname;
    img.src = `https://raw.githubusercontent.com/${m[1]}/${repo}/${tries === 0 ? "main" : "master"}/${rel.replace(/^\.?\//, "")}?t=${Date.now()}`;
  };

  // ---------- cart (saved in this browser) ----------
  const Cart = {
    get() { try { return JSON.parse(localStorage.getItem("hm_cart") || "[]"); } catch (_) { return []; } },
    set(items) { try { localStorage.setItem("hm_cart", JSON.stringify(items)); } catch (_) {} renderCartBadge(); },
    add(id, qty = 1) { const c = Cart.get(); const it = c.find((x) => x.id === id); it ? (it.qty += qty) : c.push({ id, qty }); Cart.set(c); },
    lines() {
      return Cart.get().map((x) => ({ ...x, p: (S.products || []).find((p) => p.id === x.id) })).filter((x) => x.p);
    },
    count() { return Cart.get().reduce((n, x) => n + x.qty, 0); },
  };
  function renderCartBadge() { const b = $("#cartBadge"); if (!b) return; const n = Cart.count(); b.textContent = n; b.classList.toggle("hidden", !n); }

  function toast(text, kind = "ok") {
    const box = $("#flashes"); if (!box) return;
    const el = document.createElement("div"); el.className = "flash " + kind; el.textContent = text;
    box.appendChild(el); setTimeout(() => el.remove(), 4500);
  }

  // ---------- layout ----------
  const page = document.body.dataset.page;
  function header() {
    const links = [["index.html", "Home", "home"], ["consult.html", "Consult", "consult"], ["shop.html", "Shop", "shop"],
      ["academy.html", "Academy", "academy"], ["horoscope.html", "Horoscope", "horoscope"], ["verify.html", "Verify certificate", "verify"]];
    const active = { product: "shop", cart: "shop", course: "academy", certificate: "verify" }[page] || page;
    return `${S.announcement ? `<div class="topbar">${esc(S.announcement)}</div>` : ""}
    <header class="site"><div class="container nav">
      <a class="brand" href="index.html"><span class="brand-mark">✦</span>${esc(S.name)}</a>
      <nav class="nav-links" id="navLinks">${links.map(([h, t, k]) => `<a href="${h}" class="${k === active ? "active" : ""}">${t}</a>`).join("")}</nav>
      <div class="nav-right">
        <a class="icon-btn" href="cart.html" title="Cart" aria-label="Cart">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="9" cy="21" r="1"/><circle cx="20" cy="21" r="1"/><path d="M1 1h4l2.7 13.4a2 2 0 0 0 2 1.6h9.7a2 2 0 0 0 2-1.6L23 6H6"/></svg>
          <span class="badge hidden" id="cartBadge">0</span></a>
        <a class="btn btn-gold btn-sm hide-sm" href="${wa(`Namaste ${S.astrologer} ji, I would like a consultation.`)}" target="_blank" rel="noopener">WhatsApp</a>
        <button class="icon-btn menu-toggle" onclick="document.getElementById('navLinks').classList.toggle('open')" aria-label="Menu">☰</button>
      </div></div></header><div class="flashes" id="flashes"></div>`;
  }
  function footer() {
    return `<footer class="site"><div class="container foot-grid">
      <div><a class="brand" href="index.html"><span class="brand-mark">✦</span>${esc(S.name)}</a>
        <p class="small" style="margin-top:12px">Astrology consultations, remedies and certified courses with ${esc(S.astrologer)}. Guidance is for spiritual and personal insight and is not a substitute for medical, legal or financial advice.</p></div>
      <div><h4>Explore</h4><a href="consult.html">Consultations</a><a href="shop.html">Shop</a><a href="academy.html">Academy</a><a href="horoscope.html">Daily horoscope</a></div>
      <div><h4>Certificates</h4><a href="verify.html">Verify a certificate</a><a href="academy.html">Join a course</a><a href="admin.html">Admin login</a></div>
      <div><h4>Contact</h4>
        ${S.phone1 ? `<a href="${tel(S.phone1)}">${esc(S.phone1)}</a>` : ""}
        ${S.phone2 ? `<a href="${tel(S.phone2)}">${esc(S.phone2)}</a>` : ""}
        ${S.email ? `<a href="mailto:${esc(S.email)}">${esc(S.email)}</a>` : ""}
        ${S.whatsapp ? `<a href="${wa("Namaste " + S.astrologer + " ji")}" target="_blank" rel="noopener">WhatsApp</a>` : ""}
        ${S.instagram ? `<a href="${esc(S.instagram)}" target="_blank" rel="noopener">Instagram</a>` : ""}
        ${S.youtube ? `<a href="${esc(S.youtube)}" target="_blank" rel="noopener">YouTube</a>` : ""}
      </div></div>
      <div class="container small" style="margin-top:28px;border-top:1px solid var(--line-soft);padding-top:18px">© ${new Date().getFullYear()} ${esc(S.name)}. All rights reserved.</div></footer>
      ${S.whatsapp && page !== "certificate" ? `<a class="wa-float" href="${wa(`Namaste ${S.astrologer} ji, I would like a consultation.`)}" target="_blank" rel="noopener" aria-label="WhatsApp">
        <svg width="28" height="28" viewBox="0 0 24 24" fill="#fff"><path d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2zm0 18.2a8.2 8.2 0 0 1-4.2-1.2l-.3-.2-3 .8.8-2.9-.2-.3A8.2 8.2 0 1 1 12 20.2zm4.5-6.1c-.2-.1-1.5-.7-1.7-.8s-.4-.1-.6.1-.7.8-.8 1-.3.2-.5.1a6.7 6.7 0 0 1-3.3-2.9c-.3-.4.2-.4.6-1.3a.4.4 0 0 0 0-.4l-.8-1.8c-.2-.5-.4-.4-.6-.4h-.5a1 1 0 0 0-.7.3 3 3 0 0 0-.9 2.2 5.2 5.2 0 0 0 1.1 2.8 11.9 11.9 0 0 0 4.6 4c1.7.7 2.4.8 3.2.7a2.8 2.8 0 0 0 1.9-1.3 2.3 2.3 0 0 0 .2-1.3c-.1-.1-.3-.2-.5-.3z"/></svg></a>` : ""}`;
  }

  // ---------- cards ----------
  const productCard = (p) => `<a class="card tile" href="product.html?id=${encodeURIComponent(p.id)}">
    <div class="tile-img">${p.image ? `<img src="${esc(p.image)}" alt="${esc(p.name)}" loading="lazy" onerror="hmImgFix(this)">` : `<div class="ph">${p.digital ? "📜" : "💎"}</div>`}
      <span class="pill tag-corner">${esc(p.category)}</span></div>
    <div class="tile-body"><h3>${esc(p.name)}</h3><p class="muted small" style="margin:0;flex:1">${esc(p.short)}</p>
      <div class="spread" style="margin-top:8px"><span class="price">${money(p.price)}</span>${p.digital ? '<span class="pill dim">Digital</span>' : ""}</div></div></a>`;
  const courseCard = (c) => `<a class="card tile" href="course.html?id=${encodeURIComponent(c.id)}">
    <div class="tile-img">${c.image ? `<img src="${esc(c.image)}" alt="${esc(c.title)}" loading="lazy" onerror="hmImgFix(this)">` : '<div class="ph">🪐</div>'}<span class="pill tag-corner">${esc(c.level)}</span></div>
    <div class="tile-body"><h3>${esc(c.title)}</h3><p class="muted small" style="margin:0;flex:1">${esc(c.subtitle)}</p>
      <div class="spread" style="margin-top:8px"><span class="price">${money(c.price)}</span><span class="muted small">${(c.lessons || []).length} lessons · ${esc(c.duration)}</span></div>
      <span class="small gold">🎓 Certificate included</span></div></a>`;
  const zodiacGrid = (found) => `<div class="zodiac-grid">${SIGNS.map((z) => `<a class="card zodiac ${found === z.key ? "found" : ""}" href="horoscope.html?sign=${z.key}">
      <div class="sym">${z.sym}</div><b>${z.name}</b><span class="muted small">${z.dates}</span>
      ${S.horoscope?.[z.key]?.mood ? `<div class="pill" style="margin-top:8px">${esc(S.horoscope[z.key].mood)}</div>` : ""}</a>`).join("")}</div>`;
  const empty = (msg) => `<div class="card empty"><div class="big">✦</div>${msg}</div>`;
  const portrait = () => (S.photo ? `<img src="${esc(S.photo)}" alt="${esc(S.astrologer)}" onerror="hmImgFix(this)">` : `<span class="initial">${initial}</span>`);

  // ---------- pages ----------
  const pages = {
    home() {
      const featuredP = (S.products || []).filter((p) => p.featured).slice(0, 4);
      const courses = (S.courses || []).slice(0, 3);
      return `<section class="hero"><div class="container hero-grid"><div>
          <span class="eyebrow">✦ ${esc(S.tagline)}</span>
          <h1>${esc(S.heroTitle)} <span>${esc(S.heroTitleGold)}</span></h1>
          <p class="lead">${esc(S.heroSubtitle)}</p>
          <div class="hero-actions">
            <a class="btn btn-gold" href="${wa(`Namaste ${S.astrologer} ji, I would like a consultation.`)}" target="_blank" rel="noopener">WhatsApp ${esc(S.phone1)}</a>
            <a class="btn btn-ghost" href="${tel(S.phone1)}">Call now</a>
            <a class="btn btn-ghost" href="academy.html">Learn astrology</a></div>
          ${S.chatPrice ? `<p class="small muted" style="margin-top:-12px">Text chat & WhatsApp consultation: <b class="gold">₹${S.chatPrice} per minute</b></p>` : ""}
          <div class="hero-stats"><div><b>${esc(S.yearsExperience)}</b><span>Years practice</span></div>
            <div><b>${(S.courses || []).length}</b><span>Courses</span></div><div><b>${(S.certificates || []).length}</b><span>Certified students</span></div></div>
        </div>
        <div class="orb" aria-hidden="true"><div class="ring"></div><div class="ring"></div><div class="ring"></div>
          <div class="ring zodiac-ring" style="border:0">${SIGNS.map((z, i) => `<span style="transform: translate(-50%,-50%) rotate(${i * 30}deg) translateY(-44cqw) rotate(-${i * 30}deg)">${z.sym}</span>`).join("")}</div>
          <div class="portrait">${portrait()}</div>
          <div class="online-chip"><span class="dot on"></span>Replies on WhatsApp daily</div></div></div></section>

      <section class="section"><div class="container">
        <div class="center" style="margin-bottom:36px"><span class="eyebrow">How ${esc(S.name)} helps</span><h2>Everything in one sacred space</h2>
          <p class="muted narrow">Talk privately with ${esc(S.astrologer)}, get authentic remedies, follow your daily horoscope and learn astrology with a certificate.</p></div>
        <div class="cards">
          <a class="card feature tile" style="padding:24px" href="consult.html"><div class="ico">💬</div><h3>Chat & WhatsApp</h3><p class="muted small">Private one-to-one guidance on career, love, family or timing.</p></a>
          <a class="card feature tile" style="padding:24px" href="consult.html"><div class="ico">📞</div><h3>Voice & video calls</h3><p class="muted small">Book a call slot and talk face to face with ${esc(S.astrologer)}.</p></a>
          <a class="card feature tile" style="padding:24px" href="shop.html"><div class="ico">💎</div><h3>Remedies & reports</h3><p class="muted small">Gemstones, yantras, rudraksha and personalised written reports.</p></a>
          <a class="card feature tile" style="padding:24px" href="academy.html"><div class="ico">🎓</div><h3>Certified courses</h3><p class="muted small">Learn step by step and earn a certificate anyone can verify online.</p></a>
        </div></div></section>

      <section class="section" id="about"><div class="container about">
        <div class="about-photo">${S.photo ? `<img src="${esc(S.photo)}" alt="${esc(S.astrologer)}" onerror="hmImgFix(this)">` : initial}</div>
        <div><span class="eyebrow">About</span><h2>${esc(S.aboutTitle)}</h2><p class="muted" style="font-size:1.05rem">${nl2br(S.aboutText)}</p>
          <div class="row" style="margin:18px 0 26px">${(S.services || []).map((s) => `<span class="pill">${esc(s)}</span>`).join("")}</div>
          <div class="row"><a class="btn btn-gold" href="consult.html">Book a consultation</a><a class="btn btn-ghost" href="horoscope.html">Today's horoscope</a></div></div></div></section>

      ${featuredP.length ? `<section class="section"><div class="container"><div class="section-head"><div><span class="eyebrow">Shop</span><h2 style="margin:0">Remedies & readings</h2></div>
        <a class="btn btn-ghost btn-sm" href="shop.html">View all →</a></div><div class="cards">${featuredP.map(productCard).join("")}</div></div></section>` : ""}
      ${courses.length ? `<section class="section"><div class="container"><div class="section-head"><div><span class="eyebrow">${esc(S.name)} Academy</span><h2 style="margin:0">Learn astrology with ${esc(S.astrologer)}</h2></div>
        <a class="btn btn-ghost btn-sm" href="academy.html">All courses →</a></div><div class="cards">${courses.map(courseCard).join("")}</div></div></section>` : ""}
      <section class="section"><div class="container"><div class="center" style="margin-bottom:28px"><span class="eyebrow">Daily horoscope</span><h2>Choose your sign</h2></div>${zodiacGrid()}</div></section>
      <section class="section"><div class="container cta-band"><span class="eyebrow">Ready when you are</span><h2>Ask ${esc(S.astrologer)} your question today</h2>
        <p class="muted narrow">Send your date, time and place of birth on WhatsApp and get personal guidance.</p>
        <div class="row" style="justify-content:center;margin-top:20px"><a class="btn btn-gold" href="${wa(`Namaste ${S.astrologer} ji, I would like a consultation.`)}" target="_blank" rel="noopener">Start on WhatsApp</a><a class="btn btn-ghost" href="verify.html">Verify a certificate</a></div></div></section>`;
    },

    consult() {
      return `<section class="section"><div class="container">
        <div class="center" style="margin-bottom:36px"><span class="eyebrow">Consultations</span><h1>Talk to ${esc(S.astrologer)}</h1>
          <p class="muted narrow">Chat, call or video — share your date, time and place of birth so every answer is personal.</p></div>
        <div class="grid-3">
          <div class="card card-glow feature"><div class="ico">💬</div><h3>Text chat & WhatsApp</h3>
            <p class="muted small">Message ${esc(S.astrologer)} on WhatsApp at <b>${esc(S.phone1)}</b>.</p>
            ${S.chatPrice ? `<p class="price">₹${S.chatPrice} <span class="muted small">per minute</span></p>` : ""}
            <a class="btn btn-gold" href="${wa(`Namaste ${S.astrologer} ji, I would like a chat consultation.`)}" target="_blank" rel="noopener">Chat on WhatsApp</a></div>
          <div class="card card-glow feature"><div class="ico">📞</div><h3>Voice call</h3>
            <p class="muted small">Call directly:<br><a href="${tel(S.phone1)}">${esc(S.phone1)}</a>${S.phone2 ? `<br><a href="${tel(S.phone2)}">${esc(S.phone2)}</a>` : ""}</p>
            ${S.callPrice ? `<p class="price">₹${S.callPrice} <span class="muted small">per minute</span></p>` : ""}
            <a class="btn btn-ghost" href="${tel(S.phone1)}">Call now</a></div>
          <div class="card card-glow feature"><div class="ico">🎥</div><h3>Video consultation</h3>
            <p class="muted small">Face-to-face readings for kundli, marriage matching and detailed life guidance.</p>
            <a class="btn btn-ghost" href="shop.html?category=Consultation">See packages</a></div></div>
        <div class="grid-2" style="margin-top:48px;align-items:start">
          <form class="card" id="bookForm"><h3>Book a call slot</h3><p class="muted small">Fill this in — it opens WhatsApp with your booking ready to send.</p>
            <div class="field"><label>Your name</label><input name="name" required></div>
            <div class="field"><label>Service</label><select name="service">${(S.services || []).map((s) => `<option>${esc(s)}</option>`).join("")}<option>Other</option></select></div>
            <div class="grid-2"><div class="field"><label>Preferred date & time</label><input type="datetime-local" name="when" required></div>
              <div class="field"><label>Call type</label><select name="type"><option>WhatsApp chat</option><option>Voice call</option><option>Video call</option></select></div></div>
            <div class="grid-2"><div class="field"><label>Date of birth</label><input type="date" name="dob"></div><div class="field"><label>Time of birth</label><input type="time" name="tob"></div></div>
            <div class="field"><label>Place of birth</label><input name="pob" placeholder="City, country"></div>
            <div class="field"><label>Your question (optional)</label><textarea name="notes"></textarea></div>
            <button class="btn btn-gold">Send booking on WhatsApp</button></form>
          <div class="card"><h3>Before your reading</h3><ul class="muted" style="padding-left:18px">
            <li>Keep your date, time and place of birth ready.</li><li>Write down the two or three questions that matter most.</li>
            ${S.email ? `<li>Email: <a href="mailto:${esc(S.email)}">${esc(S.email)}</a></li>` : ""}
            <li>Astrology offers guidance and reflection — it is not a substitute for medical, legal or financial advice.</li></ul></div></div></div></section>`;
    },

    shop() {
      const cat = qs("category") || "";
      const cats = [...new Set((S.products || []).map((p) => p.category))];
      const list = (S.products || []).filter((p) => !cat || p.category === cat);
      return `<section class="section"><div class="container">
        <div class="section-head"><div><span class="eyebrow">${esc(S.name)} shop</span><h1 style="margin:0">Remedies, reports & sessions</h1></div></div>
        <div class="filters"><a class="chip ${!cat ? "active" : ""}" href="shop.html">All</a>${cats.map((c) => `<a class="chip ${c === cat ? "active" : ""}" href="shop.html?category=${encodeURIComponent(c)}">${esc(c)}</a>`).join("")}</div>
        ${list.length ? `<div class="cards">${list.map(productCard).join("")}</div>` : empty("No products in this category yet.")}
        <p class="small muted center" style="margin-top:28px">Add items to your cart and send the order on WhatsApp — payment by UPI / bank transfer is confirmed by ${esc(S.astrologer)}.</p></div></section>`;
    },

    product() {
      const p = (S.products || []).find((x) => x.id === qs("id"));
      if (!p) return `<section class="section"><div class="narrow">${empty('Product not found. <a href="shop.html">Back to shop</a>')}</div></section>`;
      const related = (S.products || []).filter((x) => x.category === p.category && x.id !== p.id).slice(0, 3);
      document.title = p.name + " — " + S.name;
      return `<section class="section"><div class="container"><a href="shop.html" class="small">← Back to shop</a>
        <div class="product-layout" style="margin-top:18px">
          <div class="product-img">${p.image ? `<img src="${esc(p.image)}" alt="${esc(p.name)}" onerror="hmImgFix(this)">` : p.digital ? "📜" : "💎"}</div>
          <div><span class="pill">${esc(p.category)}</span><h1 style="margin-top:12px">${esc(p.name)}</h1>
            <p class="price" style="font-size:1.6rem">${money(p.price)}</p><p class="muted">${esc(p.short)}</p>
            <div class="row" style="margin:24px 0"><input class="qty" type="number" id="qty" value="1" min="1" max="99">
              <button class="btn btn-gold" id="addCart">Add to cart</button>
              <a class="btn btn-ghost" href="${wa(`Namaste ${S.astrologer} ji, I want to order: ${p.name} (${money(p.price)}).`)}" target="_blank" rel="noopener">Order on WhatsApp</a></div>
            <div class="card" style="margin-top:20px"><h3>Details</h3><div class="muted">${nl2br(p.description || p.short)}</div>
              <p class="small muted" style="margin-top:14px">${p.digital ? "Delivered digitally / arranged with " + esc(S.astrologer) + " after ordering." : "Shipped to your address after payment."}</p></div></div></div>
        ${related.length ? `<h2 style="margin-top:60px">You may also like</h2><div class="cards">${related.map(productCard).join("")}</div>` : ""}</div></section>`;
    },

    cart() {
      const lines = Cart.lines();
      if (!lines.length) return `<section class="section"><div class="container" style="max-width:900px"><h1>Your cart</h1>
        <div class="card empty"><div class="big">🛒</div><p>Your cart is empty.</p><a class="btn btn-gold" href="shop.html">Browse the shop</a></div></div></section>`;
      const total = lines.reduce((t, l) => t + l.p.price * l.qty, 0);
      const ship = lines.some((l) => !l.p.digital);
      return `<section class="section"><div class="container" style="max-width:960px"><h1>Your cart</h1>
        <div class="table-wrap"><table><thead><tr><th>Item</th><th>Price</th><th>Qty</th><th>Total</th><th></th></tr></thead><tbody>
        ${lines.map((l) => `<tr><td><a href="product.html?id=${encodeURIComponent(l.p.id)}">${esc(l.p.name)}</a><div class="muted small">${esc(l.p.category)}</div></td>
          <td>${money(l.p.price)}</td><td><input class="qty" type="number" min="1" value="${l.qty}" data-qty="${esc(l.p.id)}"></td>
          <td>${money(l.p.price * l.qty)}</td><td><button class="btn btn-danger btn-sm" data-remove="${esc(l.p.id)}">Remove</button></td></tr>`).join("")}
        </tbody></table></div>
        <div class="spread" style="margin:16px 0 28px"><span></span><div class="price" style="font-size:1.4rem">Total: ${money(total)}</div></div>
        <form class="card" id="orderForm" style="max-width:620px;margin-left:auto"><h3>Send your order on WhatsApp</h3>
          <div class="grid-2"><div class="field"><label>Full name</label><input name="name" required></div><div class="field"><label>Phone</label><input name="phone" required></div></div>
          ${ship ? `<div class="field"><label>Delivery address</label><textarea name="address" required placeholder="House, street, city, PIN code"></textarea></div>` : ""}
          <div class="field"><label>Notes (optional)</label><input name="notes" placeholder="e.g. date/time/place of birth for reports"></div>
          <button class="btn btn-gold btn-block">Send order on WhatsApp</button>
          <p class="small muted" style="margin-top:10px">${esc(S.astrologer)} will confirm the order and share UPI / payment details.</p></form></div></section>`;
    },

    academy() {
      return `<section class="section"><div class="container">
        <div class="center" style="margin-bottom:36px"><span class="eyebrow">${esc(S.name)} Academy</span><h1>Learn astrology from ${esc(S.astrologer)}</h1>
          <p class="muted narrow">Structured courses, a final assessment and a certificate with a unique verification code.</p></div>
        ${(S.courses || []).length ? `<div class="cards">${S.courses.map(courseCard).join("")}</div>` : empty("New courses are coming soon.")}
        <div class="grid-3" style="margin-top:56px">
          <div class="card feature"><div class="ico">▶</div><h3>Learn live</h3><p class="muted small">Classes and notes shared by ${esc(S.astrologer)} on WhatsApp / video.</p></div>
          <div class="card feature"><div class="ico">✎</div><h3>Pass the assessment</h3><p class="muted small">A final test checks your understanding before certification.</p></div>
          <div class="card feature"><div class="ico">🎓</div><h3>Get certified</h3><p class="muted small">A certificate with your photo that anyone can verify on this website.</p></div></div></div></section>`;
    },

    course() {
      const c = (S.courses || []).find((x) => x.id === qs("id"));
      if (!c) return `<section class="section"><div class="narrow">${empty('Course not found. <a href="academy.html">All courses</a>')}</div></section>`;
      document.title = c.title + " — " + S.name + " Academy";
      return `<section class="section"><div class="container"><a href="academy.html" class="small">← All courses</a>
        <div class="product-layout" style="margin-top:18px"><div><span class="pill">${esc(c.level)}</span><h1 style="margin-top:12px">${esc(c.title)}</h1>
          <p class="muted" style="font-size:1.1rem">${esc(c.subtitle)}</p>
          <div class="row muted small" style="margin:14px 0"><span>📚 ${(c.lessons || []).length} lessons</span><span>⏱ ${esc(c.duration)}</span><span>🎓 Certificate</span></div>
          <div class="card" style="margin-top:22px"><h3>About this course</h3><div class="muted">${nl2br(c.description)}</div></div>
          <div class="card" style="margin-top:22px"><h3>Curriculum</h3><ul class="curriculum">${(c.lessons || []).map((l, i) => `<li><span class="n">${i + 1}</span><span style="flex:1">${esc(l)}</span></li>`).join("")}</ul></div></div>
        <div><div class="card card-glow" style="position:sticky;top:90px">
          <div class="product-img" style="aspect-ratio:16/10;border-radius:14px;margin-bottom:18px;font-size:4rem">${c.image ? `<img src="${esc(c.image)}" alt="">` : "🪐"}</div>
          <div class="price" style="font-size:1.8rem">${money(c.price)}</div>
          <a class="btn btn-gold btn-block" style="margin-top:12px" href="${wa(`Namaste ${S.astrologer} ji, I want to join the course "${c.title}" (${money(c.price)}).`)}" target="_blank" rel="noopener">Enrol on WhatsApp</a>
          <p class="small muted center" style="margin-top:12px">${esc(S.astrologer)} will share the joining details and schedule.</p></div></div></div></div></section>`;
    },

    horoscope() {
      const sign = qs("sign");
      const z = SIGNS.find((x) => x.key === sign);
      if (z) {
        const h = (S.horoscope || {})[z.key] || {};
        document.title = z.name + " horoscope — " + S.name;
        return `<section class="section"><div class="narrow"><a href="horoscope.html" class="small">← All signs</a>
          <div class="card card-glow center" style="margin-top:16px;padding:40px"><div style="font-size:4rem;color:var(--gold-2);line-height:1">${z.sym}</div>
            <h1 style="margin:10px 0 4px">${z.name}</h1><p class="muted">${z.dates} · ${z.element} sign</p>
            ${h.text ? `<p style="font-size:1.1rem;text-align:left;margin-top:24px">${nl2br(h.text)}</p>
              <div class="row" style="justify-content:center;margin-top:20px">${h.mood ? `<span class="pill">Mood: ${esc(h.mood)}</span>` : ""}${h.number ? `<span class="pill">Lucky number: ${esc(h.number)}</span>` : ""}${h.color ? `<span class="pill">Lucky colour: ${esc(h.color)}</span>` : ""}</div>
              ${S.horoscopeDate ? `<p class="muted small" style="margin-top:18px">${esc(S.horoscopeDate)}</p>` : ""}` : `<p class="muted" style="margin-top:20px">Today's reading for ${z.name} is coming soon.</p>`}</div>
          <div class="card center" style="margin-top:20px"><h3>Want a reading made just for you?</h3><p class="muted small">Sun-sign horoscopes are general. Your full birth chart tells the real story.</p>
            <a class="btn btn-gold" href="${wa(`Namaste ${S.astrologer} ji, I'm ${z.name} and would like a personal reading.`)}" target="_blank" rel="noopener">Ask ${esc(S.astrologer)}</a></div></div></section>`;
      }
      return `<section class="section"><div class="container"><div class="center" style="margin-bottom:30px"><span class="eyebrow">Daily horoscope</span><h1>What do the stars say today?</h1>
        <form class="row" style="justify-content:center;margin-top:18px" id="signForm"><label for="dob" style="margin:0">Find your sign:</label>
          <input id="dob" type="date" style="width:auto"><button class="btn btn-gold btn-sm">Find</button></form>
        ${S.horoscopeDate ? `<p class="muted small" style="margin-top:10px">${esc(S.horoscopeDate)}</p>` : ""}</div>${zodiacGrid()}</div></section>`;
    },

    verify() {
      const code = (qs("code") || "").trim().toUpperCase();
      const cert = code ? (S.certificates || []).find((c) => String(c.code).toUpperCase() === code) : null;
      let result = "";
      if (code && cert) {
        result = `<div class="cert-card">${cert.photo ? `<img src="${esc(cert.photo)}" alt="" onerror="hmImgFix(this)" style="max-width:180px;max-height:220px;width:auto;height:auto;border-radius:12px;margin:0 auto 14px;display:block;border:3px solid var(--gold);background:#fff">` : '<div class="seal">✓</div>'}
          <span class="pill ok">Valid certificate</span><h2 style="margin:14px 0 4px">${esc(cert.name)}</h2><p class="muted">successfully completed</p>
          <h3 class="gold">${esc(cert.course)}</h3><p class="muted small">Issued ${fmtDate(cert.date)}${cert.score != null ? " · Score " + esc(cert.score) + "%" : ""} · ID ${esc(cert.code)}</p>
          <a class="btn btn-gold" href="certificate.html?code=${encodeURIComponent(cert.code)}">View / download certificate</a></div>`;
      } else if (code && !verifyChecked) {
        result = `<div class="card center"><p class="muted">Checking the latest records…</p></div>`;
        setTimeout(async () => { const f = await freshSite(); if (f) Object.assign(S, f); verifyChecked = true; render(); }, 0);
      } else if (code) {
        result = `<div class="card center"><span class="pill err">Not found</span><p class="muted" style="margin-top:12px">No certificate matches <b>${esc(code)}</b>. Check the code and try again.</p></div>`;
      }
      return `<section class="section"><div class="narrow"><div class="center" style="margin-bottom:24px"><span class="eyebrow">Certificate verification</span>
        <h1>Verify a ${esc(S.name)} certificate</h1><form class="row" style="justify-content:center" method="get" action="verify.html">
          <input name="code" value="${esc(code)}" placeholder="e.g. HRM-0001" style="max-width:300px"><button class="btn btn-gold">Verify</button></form></div>${result}</div></section>`;
    },
  };

  // Newest data.js, skipping caches — so a certificate shows up right after the admin publishes it.
  let verifyChecked = false;
  async function freshSite() {
    const evalSite = (text) => { const w = {}; new Function("window", text)(w); return w.SITE || null; };
    try {
      const r = await fetch("data.js?t=" + Date.now(), { cache: "no-store" });
      if (r.ok) { const s = evalSite(await r.text()); const code = (qs("code") || "").trim().toUpperCase();
        if (s && (!code || (s.certificates || []).some((c) => String(c.code).toUpperCase() === code))) return s; }
    } catch (_) {}
    // GitHub Pages can take a few minutes to rebuild — read the file straight from the repo instead
    try {
      const m = location.hostname.match(/^([^.]+)\.github\.io$/i); if (!m) return null;
      const seg = location.pathname.split("/").filter(Boolean)[0] || "";
      const repo = seg && !seg.endsWith(".html") ? seg : location.hostname;
      const r = await fetch(`https://api.github.com/repos/${m[1]}/${repo}/contents/data.js?t=${Date.now()}`, { headers: { Accept: "application/vnd.github.raw" }, cache: "no-store" });
      if (r.ok) return evalSite(await r.text());
    } catch (_) {}
    return null;
  }

  function fmtDate(s) { const d = new Date(s); return isNaN(d) ? esc(s || "") : d.toLocaleDateString("en-GB", { day: "2-digit", month: "long", year: "numeric" }); }

  // ---------- wiring ----------
  function wire() {
    const addBtn = $("#addCart");
    if (addBtn) addBtn.onclick = () => { Cart.add(qs("id"), Math.max(1, parseInt($("#qty").value, 10) || 1)); toast("Added to cart ✓"); };

    document.querySelectorAll("[data-qty]").forEach((inp) => (inp.onchange = () => {
      const c = Cart.get(); const it = c.find((x) => x.id === inp.dataset.qty); if (it) it.qty = Math.max(1, parseInt(inp.value, 10) || 1); Cart.set(c); render();
    }));
    document.querySelectorAll("[data-remove]").forEach((b) => (b.onclick = () => { Cart.set(Cart.get().filter((x) => x.id !== b.dataset.remove)); render(); }));

    const orderForm = $("#orderForm");
    if (orderForm) orderForm.onsubmit = (e) => {
      e.preventDefault(); const f = new FormData(orderForm); const lines = Cart.lines();
      const total = lines.reduce((t, l) => t + l.p.price * l.qty, 0);
      const msg = [`Namaste ${S.astrologer} ji, I want to place an order:`, "",
        ...lines.map((l) => `• ${l.p.name} × ${l.qty} = ${money(l.p.price * l.qty)}`), "", `Total: ${money(total)}`, "",
        `Name: ${f.get("name")}`, `Phone: ${f.get("phone")}`, f.get("address") ? `Address: ${f.get("address")}` : "", f.get("notes") ? `Notes: ${f.get("notes")}` : ""].filter((x) => x !== null).join("\n");
      window.open(wa(msg.trim()), "_blank", "noopener");
    };

    const bookForm = $("#bookForm");
    if (bookForm) bookForm.onsubmit = (e) => {
      e.preventDefault(); const f = new FormData(bookForm);
      const when = f.get("when") ? new Date(f.get("when")).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" }) : "";
      const msg = [`Namaste ${S.astrologer} ji, I'd like to book a consultation.`, "", `Name: ${f.get("name")}`, `Service: ${f.get("service")}`,
        `Type: ${f.get("type")}`, `Preferred time: ${when}`, f.get("dob") ? `Birth date: ${f.get("dob")}` : "", f.get("tob") ? `Birth time: ${f.get("tob")}` : "",
        f.get("pob") ? `Birth place: ${f.get("pob")}` : "", f.get("notes") ? `Question: ${f.get("notes")}` : ""].filter(Boolean).join("\n");
      window.open(wa(msg), "_blank", "noopener");
    };

    const signForm = $("#signForm");
    if (signForm) signForm.onsubmit = (e) => {
      e.preventDefault(); const v = $("#dob").value; if (!v) return toast("Please choose your date of birth.", "err");
      location.href = "horoscope.html?sign=" + sunSign(new Date(v + "T12:00:00"));
    };
  }

  function render() {
    const main = $("#app");
    if (main && pages[page]) main.innerHTML = pages[page]();
    renderCartBadge();
    wire();
  }

  // expose for certificate.html
  window.HM = { S, esc, fmtDate, header, footer, freshSite };

  if (page !== "certificate") {
    document.body.insertAdjacentHTML("afterbegin", header());
    document.body.insertAdjacentHTML("beforeend", footer());
    if (!document.title || document.title === "Hermeticism") document.title = S.name + " — Astrology with " + S.astrologer;
    render();
  }
})();
