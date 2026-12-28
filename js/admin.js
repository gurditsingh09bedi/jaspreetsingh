/* Hermeticism — admin panel for GitHub Pages.
   Edits data.js and uploads photos straight into the GitHub repo using a
   GitHub token that stays only in this browser. No server needed. */
(function () {
  const app = document.getElementById("admin");
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const money = (n) => (!n ? "Free" : "₹" + Number(n).toLocaleString("en-IN"));
  const slug = (t) => String(t).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "item";
  const today = () => new Date().toISOString().slice(0, 10);
  const SIGN_KEYS = ["aries", "taurus", "gemini", "cancer", "leo", "virgo", "libra", "scorpio", "sagittarius", "capricorn", "aquarius", "pisces"];
  const SYM = { aries: "♈", taurus: "♉", gemini: "♊", cancer: "♋", leo: "♌", virgo: "♍", libra: "♎", scorpio: "♏", sagittarius: "♐", capricorn: "♑", aquarius: "♒", pisces: "♓" };
  const HEADER = `/* =====================================================================
   HERMETICISM — WEBSITE CONTENT
   Is file ko admin panel (admin.html) se badlo — ya GitHub pe ✏️ Edit karke.
   Text "double quotes" mein · har item ke baad comma · price sirf number.
   ===================================================================== */

`;

  let cfg = load("hm_admin_cfg") || guessRepo();
  let SITE = null, sha = null, dirty = false, tab = "overview";
  const previews = {}; // freshly uploaded photos show instantly, before GitHub Pages rebuilds
  const src = (path) => esc(previews[path] || path);
  const previewData = {}; // small data-URL copies for the certificate preview tab

  // ---------- storage ----------
  function load(k) { try { return JSON.parse(localStorage.getItem(k)); } catch (_) { return null; } }
  function save(k, v) { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, JSON.stringify(v)); } catch (_) {} }
  function guessRepo() {
    const h = location.hostname, m = h.match(/^([^.]+)\.github\.io$/i);
    const seg = location.pathname.split("/").filter(Boolean)[0] || "";
    return { owner: m ? m[1] : "", repo: m ? (seg && !seg.endsWith(".html") ? seg : h) : "hermeticism", branch: "main", token: "" };
  }

  // ---------- UI helpers ----------
  function toast(text, kind = "ok") {
    const box = document.getElementById("flashes"); const el = document.createElement("div");
    el.className = "flash " + kind; el.textContent = text; box.appendChild(el); setTimeout(() => el.remove(), 5000);
  }
  function setDirty(v = true) { dirty = v; const d = document.getElementById("dirtyNote"); if (d) d.classList.toggle("hidden", !dirty); }
  window.addEventListener("beforeunload", (e) => { if (dirty) { e.preventDefault(); e.returnValue = ""; } });

  // ---------- GitHub API ----------
  const API = "https://api.github.com";
  async function gh(path, opts = {}) {
    const res = await fetch(API + path, {
      ...opts,
      headers: { Accept: "application/vnd.github+json", Authorization: "Bearer " + cfg.token, "X-GitHub-Api-Version": "2022-11-28", ...(opts.headers || {}) },
    });
    let data = null; try { data = await res.json(); } catch (_) {}
    if (!res.ok) {
      const msg = (data && data.message) || res.statusText;
      if (res.status === 401) throw new Error("Token galat hai ya expire ho gaya (401). Naya token banao.");
      if (res.status === 404) throw new Error("Repo ya file nahi mili (404). Username, repo naam aur token ki repo access check karo.");
      if (res.status === 403) throw new Error("Permission nahi hai (403): " + msg + ". Token ko 'Contents: Read and write' do.");
      if (res.status === 409) throw new Error("File beech mein badal gayi (409). Page refresh karke dobara save karo.");
      throw new Error(msg);
    }
    return data;
  }
  const b64encode = (str) => { const bytes = new TextEncoder().encode(str); let bin = ""; for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000)); return btoa(bin); };
  const b64decode = (b64) => new TextDecoder().decode(Uint8Array.from(atob(b64.replace(/\n/g, "")), (c) => c.charCodeAt(0)));
  const repoPath = (p) => `/repos/${encodeURIComponent(cfg.owner)}/${encodeURIComponent(cfg.repo)}${p}`;

  async function fetchData() {
    const f = await gh(repoPath(`/contents/data.js?ref=${encodeURIComponent(cfg.branch)}`));
    const text = b64decode(f.content);
    const win = {};
    new Function("window", text)(win); // own repo file
    if (!win.SITE) throw new Error("data.js mein window.SITE nahi mila.");
    SITE = win.SITE; sha = f.sha;
    ["products", "courses", "certificates", "services"].forEach((k) => (SITE[k] = SITE[k] || []));
    SITE.horoscope = SITE.horoscope || {};
  }
  function serialize() { return HEADER + "window.SITE = " + JSON.stringify(SITE, null, 2) + ";\n"; }

  async function publish() {
    const btn = document.getElementById("saveBtn"); if (btn) { btn.disabled = true; btn.textContent = "Saving…"; }
    try {
      const res = await gh(repoPath("/contents/data.js"), { method: "PUT",
        body: JSON.stringify({ message: "Update website content (admin)", content: b64encode(serialize()), sha, branch: cfg.branch }) });
      sha = res.content.sha; setDirty(false);
      toast("Saved ✓ Website 1–2 minute mein update ho jayegi.");
    } catch (e) { toast(e.message, "err"); }
    finally { if (btn) { btn.disabled = false; btn.textContent = "💾 Save & publish"; } }
  }

  // resize + upload a photo, returns its site path
  async function uploadImage(file, folder) {
    if (!file) return "";
    if (!/^image\//.test(file.type)) throw new Error("Sirf photo (JPG/PNG) upload karo.");
    const blob = await shrink(file, 1200);
    const bin = new Uint8Array(await blob.arrayBuffer()); let s = ""; for (let i = 0; i < bin.length; i += 0x8000) s += String.fromCharCode.apply(null, bin.subarray(i, i + 0x8000));
    const name = `${Date.now()}-${slug(file.name.replace(/\.[^.]+$/, "")).slice(0, 40)}.jpg`;
    const path = `images/${folder}/${name}`;
    await gh(repoPath(`/contents/${path}`), { method: "PUT", body: JSON.stringify({ message: `Upload ${path}`, content: btoa(s), branch: cfg.branch }) });
    previews[path] = URL.createObjectURL(blob);
    if (folder === "students") previewData[path] = await blobToDataURL(await shrink(file, 500));
    return path;
  }
  const blobToDataURL = (blob) => new Promise((res) => { const r = new FileReader(); r.onload = () => res(r.result); r.readAsDataURL(blob); });
  function shrink(file, max) {
    return new Promise((resolve, reject) => {
      const img = new Image(); const url = URL.createObjectURL(file);
      img.onload = () => {
        const k = Math.min(1, max / Math.max(img.width, img.height));
        const c = document.createElement("canvas"); c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
        const ctx = c.getContext("2d"); ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, c.width, c.height); ctx.drawImage(img, 0, 0, c.width, c.height);
        URL.revokeObjectURL(url); c.toBlob((b) => (b ? resolve(b) : reject(new Error("Photo process nahi hui"))), "image/jpeg", 0.86);
      };
      img.onerror = () => reject(new Error("Photo khul nahi rahi"));
      img.src = url;
    });
  }

  // ---------- screens ----------
  function loginScreen(error) {
    app.innerHTML = `<section class="section"><div class="container" style="max-width:640px">
      <div class="card card-glow">
        <div class="center"><span class="brand-mark" style="margin:0 auto 12px;width:52px;height:52px;font-size:1.4rem">✦</span>
          <h2 style="margin:0">Admin login</h2><p class="muted small">Website ka content yahan se badlo — sab seedha GitHub pe save hota hai.</p></div>
        ${error ? `<div class="errors"><p>${esc(error)}</p></div>` : ""}
        <form id="loginForm">
          <div class="grid-2"><div class="field"><label>GitHub username</label><input name="owner" required value="${esc(cfg.owner)}"></div>
            <div class="field"><label>Repository name</label><input name="repo" required value="${esc(cfg.repo)}"></div></div>
          <div class="field"><label>GitHub token</label><input name="token" type="password" required autocomplete="off" placeholder="github_pat_…" value="${esc(cfg.token)}"></div>
          <div class="grid-2"><div class="field"><label>Branch</label><input name="branch" value="${esc(cfg.branch || "main")}"></div>
            <div class="field" style="display:flex;align-items:end"><label class="check"><input type="checkbox" name="remember" ${load("hm_admin_cfg") ? "checked" : ""}> Is device pe yaad rakho</label></div></div>
          <button class="btn btn-gold btn-block">Login</button>
        </form>
        <details class="help" style="margin-top:18px"><summary style="cursor:pointer;color:var(--gold-2)">Token kaise banayein? (sirf ek baar)</summary>
          <ol>
            <li>github.com → upar right photo → <b>Settings</b> → neeche <b>Developer settings</b></li>
            <li><b>Personal access tokens → Fine-grained tokens → Generate new token</b></li>
            <li>Name: <code>hermeticism-admin</code> · Expiration: 1 year</li>
            <li>Repository access: <b>Only select repositories</b> → apna <code>${esc(cfg.repo || "hermeticism")}</code> repo</li>
            <li>Permissions → Repository permissions → <b>Contents: Read and write</b></li>
            <li><b>Generate token</b> → copy karke yahan paste karo</li>
          </ol>
          Token kisi ko mat dena — ye password jaisa hai. Ye sirf aapke browser mein rehta hai.</details>
      </div></div></section>`;
    document.getElementById("loginForm").onsubmit = async (e) => {
      e.preventDefault();
      const f = new FormData(e.target);
      cfg = { owner: f.get("owner").trim(), repo: f.get("repo").trim(), branch: (f.get("branch") || "main").trim(), token: f.get("token").trim() };
      const btn = e.target.querySelector("button"); btn.disabled = true; btn.textContent = "Connecting…";
      try {
        await fetchData();
        save("hm_admin_cfg", f.get("remember") ? cfg : null);
        if (!f.get("remember")) sessionStorage.setItem("hm_admin_session", JSON.stringify(cfg));
        render();
      } catch (err) { loginScreen(err.message); }
    };
  }

  function shell(body) {
    const siteUrl = cfg.owner ? `https://${cfg.owner}.github.io/${cfg.repo.toLowerCase() === (cfg.owner + ".github.io").toLowerCase() ? "" : cfg.repo + "/"}` : "index.html";
    const tabs = [["overview", "Overview"], ["settings", "Settings & contact"], ["products", "Products"], ["courses", "Courses"], ["horoscope", "Horoscope"], ["certificates", "Certificates"]];
    app.innerHTML = `<div class="admin-bar"><div class="container">
        <a class="brand" href="index.html"><span class="brand-mark">✦</span>${esc(SITE.name)} <span class="pill" style="margin-left:6px">Admin</span></a>
        <span style="flex:1"></span>
        <span id="dirtyNote" class="small gold ${dirty ? "" : "hidden"}"><span class="dirty-dot"></span> Unsaved changes</span>
        <button class="btn btn-gold btn-sm" id="saveBtn">💾 Save & publish</button>
        <a class="btn btn-ghost btn-sm hide-sm" href="${esc(siteUrl)}" target="_blank" rel="noopener">View site ↗</a>
        <button class="btn btn-ghost btn-sm" id="logoutBtn">Logout</button>
      </div></div>
      <div class="container" style="padding-bottom:60px">
        <div class="tabs">${tabs.map(([k, t]) => `<button data-tab="${k}" class="${tab === k ? "on" : ""}">${t}</button>`).join("")}</div>
        ${body}
      </div>`;
    document.getElementById("saveBtn").onclick = publish;
    document.getElementById("logoutBtn").onclick = () => {
      if (dirty && !confirm("Unsaved changes hain. Phir bhi logout karein?")) return;
      save("hm_admin_cfg", null); sessionStorage.removeItem("hm_admin_session"); dirty = false; cfg = { ...cfg, token: "" }; loginScreen();
    };
    app.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => { tab = b.dataset.tab; render(); }));
  }

  const views = {
    overview() {
      return `<div class="stat-grid">
          <div class="card stat"><b>${SITE.products.length}</b><span>Products</span></div>
          <div class="card stat"><b>${SITE.courses.length}</b><span>Courses</span></div>
          <div class="card stat"><b>${SITE.certificates.length}</b><span>Certificates</span></div>
          <div class="card stat"><b>${esc(SITE.horoscopeDate || "—")}</b><span>Horoscope date</span></div></div>
        <div class="grid-2" style="align-items:start">
          <div class="card"><h3>Kaise kaam karta hai</h3><ol class="muted" style="padding-left:18px">
            <li>Upar ke tabs mein kuch bhi badlo — product, course, horoscope, certificate.</li>
            <li><b>💾 Save & publish</b> dabao.</li><li>1–2 minute mein live website update ho jayegi.</li></ol>
            <p class="small muted">Photos upload karte hi GitHub pe save ho jaati hain, lekin website pe tab dikhengi jab aap Save & publish dabaoge.</p></div>
          <div class="card"><h3>Quick actions</h3><div class="row">
            <button class="btn btn-ghost btn-sm" data-go="horoscope">✎ Aaj ka horoscope</button>
            <button class="btn btn-ghost btn-sm" data-go="certificates">🎓 Naya certificate</button>
            <button class="btn btn-ghost btn-sm" data-go="products">💎 Naya product</button>
            <button class="btn btn-ghost btn-sm" id="backupBtn">⬇ Backup (data.js)</button></div></div></div>`;
    },

    settings() {
      const f = (k, label, type = "text", extra = "") => `<div class="field"><label>${label}</label><input name="${k}" type="${type}" value="${esc(SITE[k] ?? "")}" ${extra}></div>`;
      return `<form class="card" id="settingsForm" style="max-width:900px">
        <h3>Contact</h3>
        <div class="grid-2">${f("phone1", "Phone 1 (main)")}${f("phone2", "Phone 2")}
          ${f("whatsapp", "WhatsApp (sirf digits, country code ke saath, e.g. 918968492616)")}${f("email", "Email", "email")}
          ${f("instagram", "Instagram link")}${f("youtube", "YouTube link")}</div>
        <h3 style="margin-top:18px">Prices (₹ per minute)</h3>
        <div class="grid-2">${f("chatPrice", "Text chat & WhatsApp", "number", 'min="0"')}${f("callPrice", "Call (0 = hide)", "number", 'min="0"')}</div>
        <h3 style="margin-top:18px">Home page & about</h3>
        <div class="grid-2">${f("name", "Website name")}${f("astrologer", "Astrologer name")}</div>
        ${f("tagline", "Small line above title")}
        <div class="grid-2">${f("heroTitle", "Title (white part)")}${f("heroTitleGold", "Title (gold part)")}</div>
        ${f("heroSubtitle", "Subtitle")}${f("announcement", "Announcement bar (khali = hide)")}
        <div class="grid-2">${f("aboutTitle", "About heading")}${f("yearsExperience", "Years of experience")}</div>
        <div class="field"><label>About text</label><textarea name="aboutText" rows="5">${esc(SITE.aboutText)}</textarea></div>
        <div class="field"><label>Services (comma se alag)</label><input name="services" value="${esc((SITE.services || []).join(", "))}"></div>
        <div class="field"><label>Jaspreet ki photo</label>
          <div class="row">${SITE.photo ? `<img src="${src(SITE.photo)}" alt="" style="width:72px;height:72px;border-radius:50%;object-fit:cover;border:2px solid var(--gold)">` : ""}
          <input type="file" name="photoFile" accept="image/*" style="max-width:320px">${SITE.photo ? '<label class="check small"><input type="checkbox" name="removePhoto"> Remove</label>' : ""}</div></div>
        <button class="btn btn-gold">Apply changes</button> <span class="small muted">phir upar 💾 Save & publish</span></form>`;
    },

    products() {
      return `<div class="spread"><h2 style="margin:0">Products (${SITE.products.length})</h2><button class="btn btn-gold btn-sm" data-edit-product="">+ New product</button></div>
        <div class="card" style="margin-top:16px">${SITE.products.map((p, i) => `<div class="item">
          ${p.image ? `<img class="thumb" src="${src(p.image)}" alt="">` : `<span class="thumb">${p.digital ? "📜" : "💎"}</span>`}
          <div class="grow"><b>${esc(p.name)} ${p.featured ? '<span class="pill">Featured</span>' : ""}</b><span class="small muted">${esc(p.category)} · ${money(p.price)}${p.digital ? " · digital" : ""}</span></div>
          <button class="btn btn-ghost btn-sm" data-move-product="${i}" title="Upar le jao">↑</button>
          <button class="btn btn-ghost btn-sm" data-edit-product="${i}">Edit</button></div>`).join("") || '<p class="muted">Koi product nahi.</p>'}</div>`;
    },

    courses() {
      return `<div class="spread"><h2 style="margin:0">Courses (${SITE.courses.length})</h2><button class="btn btn-gold btn-sm" data-edit-course="">+ New course</button></div>
        <div class="card" style="margin-top:16px">${SITE.courses.map((c, i) => `<div class="item">
          ${c.image ? `<img class="thumb" src="${src(c.image)}" alt="">` : '<span class="thumb">🪐</span>'}
          <div class="grow"><b>${esc(c.title)}</b><span class="small muted">${esc(c.level)} · ${money(c.price)} · ${(c.lessons || []).length} lessons</span></div>
          <button class="btn btn-ghost btn-sm" data-edit-course="${i}">Edit</button></div>`).join("") || '<p class="muted">Koi course nahi.</p>'}</div>`;
    },

    horoscope() {
      const h = SITE.horoscope;
      return `<form id="horoForm"><div class="card spread" style="margin-bottom:16px">
          <div class="field" style="margin:0;flex:1;min-width:220px"><label>Date jo website pe dikhegi</label><input name="date" value="${esc(SITE.horoscopeDate || "")}" placeholder="e.g. 29 December 2026"></div>
          <button type="button" class="btn btn-ghost btn-sm" id="todayBtn">Aaj ki date</button>
          <button class="btn btn-gold">Apply changes</button></div>
        <div class="sign-grid">${SIGN_KEYS.map((k) => { const v = h[k] || {}; return `<div class="card">
          <h3 style="margin:0 0 8px">${SYM[k]}\uFE0E ${k[0].toUpperCase() + k.slice(1)}</h3>
          <textarea name="${k}_text" rows="3" placeholder="Aaj ki reading…">${esc(v.text || "")}</textarea>
          <div class="grid-3" style="margin-top:8px"><input name="${k}_mood" placeholder="Mood" value="${esc(v.mood || "")}">
            <input name="${k}_number" placeholder="Lucky no." value="${esc(v.number || "")}"><input name="${k}_color" placeholder="Colour" value="${esc(v.color || "")}"></div></div>`; }).join("")}</div>
        <div style="position:sticky;bottom:16px;text-align:right;margin-top:16px"><button class="btn btn-gold">Apply changes</button></div></form>`;
    },

    certificates() {
      const base = new URL("certificate.html", location.href).href;
      return `<div class="spread"><h2 style="margin:0">Certificates (${SITE.certificates.length})</h2><button class="btn btn-gold btn-sm" data-edit-cert="">+ New certificate</button></div>
        <p class="small muted"><b>+ New certificate</b> → naam, course, score, photo daalo → <b>Done</b>. Certificate apne aap publish ho jata hai. <b>⬇ Certificate / PDF</b> se turant download karo, ya <b>Copy link</b> student ko bhejo. Sirf admin hi certificate bana sakta hai.</p>
        <div class="card" style="margin-top:12px">${SITE.certificates.map((c, i) => `<div class="item">
          ${c.photo ? `<img class="thumb" style="border-radius:50%" src="${src(c.photo)}" alt="">` : `<span class="thumb" style="border-radius:50%">${esc((c.name || "?")[0])}</span>`}
          <div class="grow"><b>${esc(c.name)}</b><span class="small muted">${esc(c.code)} · ${esc(c.course)} · ${esc(c.date)}${c.score != null && c.score !== "" ? " · " + esc(c.score) + "%" : ""}</span></div>
          <button class="btn btn-gold btn-sm" data-pdf="${i}">⬇ Certificate / PDF</button>
          <button class="btn btn-ghost btn-sm" data-copy="${esc(base + "?code=" + encodeURIComponent(c.code))}">Copy link</button>
          <a class="btn btn-ghost btn-sm hide-sm" href="certificate.html?code=${encodeURIComponent(c.code)}" target="_blank" rel="noopener">Open</a>
          <button class="btn btn-ghost btn-sm" data-edit-cert="${i}">Edit</button></div>`).join("") || '<p class="muted">Abhi koi certificate nahi.</p>'}</div>`;
    },
  };

  // ---------- modals ----------
  function modal(html, onSubmit, onDelete) {
    const wrap = document.createElement("div"); wrap.className = "modal";
    wrap.innerHTML = `<form class="card card-glow">${html}
      <div class="spread" style="margin-top:18px"><div class="row"><button class="btn btn-gold">Done</button><button type="button" class="btn btn-ghost" data-close>Cancel</button></div>
      ${onDelete ? '<button type="button" class="btn btn-danger" data-delete>Delete</button>' : ""}</div></form>`;
    document.body.appendChild(wrap);
    const form = wrap.querySelector("form");
    const close = () => wrap.remove();
    wrap.querySelector("[data-close]").onclick = close;
    wrap.addEventListener("click", (e) => { if (e.target === wrap) close(); });
    if (onDelete) wrap.querySelector("[data-delete]").onclick = () => { if (confirm("Pakka delete karna hai?")) { onDelete(); close(); setDirty(); render(); } };
    form.onsubmit = async (e) => {
      e.preventDefault(); const btn = form.querySelector(".btn-gold"); btn.disabled = true; btn.textContent = "Please wait…";
      try { const r = await onSubmit(new FormData(form)); close(); setDirty(); render(); if (r === "publish") publish(); }
      catch (err) { toast(err.message, "err"); btn.disabled = false; btn.textContent = "Done"; }
    };
    return form;
  }
  const imgField = (label, current, round) => `<div class="field"><label>${label}</label><div class="row">
      ${current ? `<img src="${src(current)}" alt="" style="width:64px;height:64px;object-fit:cover;border-radius:${round ? "50%" : "12px"}">` : ""}
      <input type="file" name="file" accept="image/*" style="max-width:320px">${current ? '<label class="check small"><input type="checkbox" name="removeImg"> Remove</label>' : ""}</div></div>`;

  function editProduct(i) {
    const p = i === "" ? null : SITE.products[+i];
    const cats = [...new Set(SITE.products.map((x) => x.category).concat(["Gemstones", "Remedies", "Reports", "Consultation", "Yantras"]))];
    modal(`<h3>${p ? "Edit product" : "New product"}</h3>
      <div class="field"><label>Name</label><input name="name" required value="${esc(p?.name)}"></div>
      <div class="grid-2"><div class="field"><label>Category</label><input name="category" list="cats" value="${esc(p?.category || "Remedies")}"><datalist id="cats">${cats.map((c) => `<option>${esc(c)}</option>`).join("")}</datalist></div>
        <div class="field"><label>Price (₹)</label><input name="price" type="number" min="0" required value="${esc(p?.price ?? "")}"></div></div>
      <div class="field"><label>Short line</label><input name="short" maxlength="160" value="${esc(p?.short)}"></div>
      <div class="field"><label>Full description</label><textarea name="description" rows="4">${esc(p?.description)}</textarea></div>
      ${imgField("Photo", p?.image)}
      <div class="row"><label class="check"><input type="checkbox" name="digital" ${p?.digital ? "checked" : ""}> Digital / service (no delivery)</label>
        <label class="check"><input type="checkbox" name="featured" ${p?.featured ? "checked" : ""}> Home page pe dikhao</label></div>`,
      async (f) => {
        const obj = p || {};
        obj.name = f.get("name").trim(); obj.category = (f.get("category") || "Remedies").trim(); obj.price = Number(f.get("price")) || 0;
        obj.short = f.get("short").trim(); obj.description = f.get("description").trim();
        obj.digital = !!f.get("digital"); obj.featured = !!f.get("featured");
        if (f.get("removeImg")) obj.image = "";
        const file = f.get("file"); if (file && file.size) obj.image = await uploadImage(file, "products");
        if (!p) {
          let id = slug(obj.name), n = 2; while (SITE.products.some((x) => x.id === id)) id = slug(obj.name) + "-" + n++;
          SITE.products.push({ id, ...obj, image: obj.image || "" });
        }
      },
      p ? () => SITE.products.splice(+i, 1) : null);
  }

  function editCourse(i) {
    const c = i === "" ? null : SITE.courses[+i];
    modal(`<h3>${c ? "Edit course" : "New course"}</h3>
      <div class="field"><label>Title</label><input name="title" required value="${esc(c?.title)}"></div>
      <div class="grid-3"><div class="field"><label>Level</label><select name="level">${["Beginner", "Intermediate", "Advanced", "All levels"].map((l) => `<option ${c?.level === l ? "selected" : ""}>${l}</option>`).join("")}</select></div>
        <div class="field"><label>Price (₹, 0 = free)</label><input name="price" type="number" min="0" value="${esc(c?.price ?? 0)}"></div>
        <div class="field"><label>Duration</label><input name="duration" value="${esc(c?.duration)}" placeholder="e.g. 6 weeks"></div></div>
      <div class="field"><label>Subtitle</label><input name="subtitle" value="${esc(c?.subtitle)}"></div>
      <div class="field"><label>Description</label><textarea name="description" rows="4">${esc(c?.description)}</textarea></div>
      <div class="field"><label>Lessons (ek line = ek lesson)</label><textarea name="lessons" rows="6">${esc((c?.lessons || []).join("\n"))}</textarea></div>
      ${imgField("Cover photo", c?.image)}`,
      async (f) => {
        const obj = c || {};
        obj.title = f.get("title").trim(); obj.level = f.get("level"); obj.price = Number(f.get("price")) || 0; obj.duration = f.get("duration").trim();
        obj.subtitle = f.get("subtitle").trim(); obj.description = f.get("description").trim();
        obj.lessons = f.get("lessons").split("\n").map((s) => s.trim()).filter(Boolean);
        if (f.get("removeImg")) obj.image = "";
        const file = f.get("file"); if (file && file.size) obj.image = await uploadImage(file, "courses");
        if (!c) {
          let id = slug(obj.title), n = 2; while (SITE.courses.some((x) => x.id === id)) id = slug(obj.title) + "-" + n++;
          SITE.courses.push({ id, ...obj, image: obj.image || "" });
        }
      },
      c ? () => SITE.courses.splice(+i, 1) : null);
  }

  function nextCode() {
    const nums = SITE.certificates.map((c) => parseInt(String(c.code).replace(/\D/g, ""), 10)).filter((n) => !isNaN(n));
    return "HRM-" + String((nums.length ? Math.max(...nums) : 0) + 1).padStart(4, "0");
  }
  function editCert(i) {
    const c = i === "" ? null : SITE.certificates[+i];
    modal(`<h3>${c ? "Edit certificate" : "New certificate"}</h3>
      <div class="grid-2"><div class="field"><label>Certificate code</label><input name="code" required value="${esc(c?.code || nextCode())}"></div>
        <div class="field"><label>Date</label><input name="date" type="date" required value="${esc(c?.date || today())}"></div></div>
      <div class="field"><label>Student name</label><input name="name" required value="${esc(c?.name)}"></div>
      <div class="grid-2"><div class="field"><label>Course</label><input name="course" required list="courseList" value="${esc(c?.course || SITE.courses[0]?.title || "")}">
          <datalist id="courseList">${SITE.courses.map((x) => `<option>${esc(x.title)}</option>`).join("")}</datalist></div>
        <div class="field"><label>Score % (optional)</label><input name="score" type="number" min="0" max="100" value="${esc(c?.score ?? "")}"></div></div>
      ${imgField("Student photo (certificate pe chhapegi)", c?.photo, true)}
      <p class="small muted">Done dabate hi certificate save + publish ho jayega. Phir list mein <b>⬇ Certificate / PDF</b> se turant download karo.</p>`,
      async (f) => {
        const code = f.get("code").trim().toUpperCase();
        if (SITE.certificates.some((x, j) => x.code.toUpperCase() === code && String(j) !== String(i))) throw new Error("Ye code pehle se hai. Doosra code do.");
        const obj = c || {};
        obj.code = code; obj.name = f.get("name").trim(); obj.course = f.get("course").trim(); obj.date = f.get("date");
        obj.score = f.get("score") === "" ? null : Number(f.get("score"));
        if (f.get("removeImg")) obj.photo = "";
        const file = f.get("file"); if (file && file.size) obj.photo = await uploadImage(file, "students");
        if (!c) SITE.certificates.unshift({ ...obj, photo: obj.photo || "" });
        toast("Certificate ban gaya ✓ Publish ho raha hai… ab ⬇ Certificate / PDF dabao.");
        return "publish";
      },
      c ? () => SITE.certificates.splice(+i, 1) : null);
  }

  // ---------- render ----------
  function render() {
    if (!SITE) return loginScreen();
    shell(views[tab]());
    app.querySelectorAll("[data-go]").forEach((b) => (b.onclick = () => { tab = b.dataset.go; render(); }));
    app.querySelectorAll("[data-edit-product]").forEach((b) => (b.onclick = () => editProduct(b.dataset.editProduct)));
    app.querySelectorAll("[data-move-product]").forEach((b) => (b.onclick = () => {
      const i = +b.dataset.moveProduct; if (i === 0) return; const arr = SITE.products; [arr[i - 1], arr[i]] = [arr[i], arr[i - 1]]; setDirty(); render();
    }));
    app.querySelectorAll("[data-edit-course]").forEach((b) => (b.onclick = () => editCourse(b.dataset.editCourse)));
    app.querySelectorAll("[data-edit-cert]").forEach((b) => (b.onclick = () => editCert(b.dataset.editCert)));
    app.querySelectorAll("[data-pdf]").forEach((b) => (b.onclick = () => {
      const c = { ...SITE.certificates[+b.dataset.pdf] };
      if (c.photo && previewData[c.photo]) c.photo = previewData[c.photo];
      const site = { name: SITE.name, astrologer: SITE.astrologer, phone1: SITE.phone1, phone2: SITE.phone2, email: SITE.email };
      try { localStorage.setItem("hm_preview", JSON.stringify({ cert: c, site, at: Date.now() })); }
      catch (_) { c.photo = c.photo && c.photo.startsWith("data:") ? "" : c.photo; localStorage.setItem("hm_preview", JSON.stringify({ cert: c, site, at: Date.now() })); }
      window.open("certificate.html?preview=1", "_blank");
    }));
    app.querySelectorAll("[data-copy]").forEach((b) => (b.onclick = async () => {
      try { await navigator.clipboard.writeText(b.dataset.copy); toast("Link copy ho gaya ✓"); } catch (_) { prompt("Ye link copy karo:", b.dataset.copy); }
    }));
    const backup = document.getElementById("backupBtn");
    if (backup) backup.onclick = () => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([serialize()], { type: "text/javascript" })); a.download = "data.js"; a.click(); };

    const sf = document.getElementById("settingsForm");
    if (sf) sf.onsubmit = async (e) => {
      e.preventDefault(); const f = new FormData(sf);
      ["phone1", "phone2", "whatsapp", "email", "instagram", "youtube", "name", "astrologer", "tagline", "heroTitle", "heroTitleGold", "heroSubtitle", "announcement", "aboutTitle", "yearsExperience", "aboutText"]
        .forEach((k) => (SITE[k] = (f.get(k) || "").trim()));
      SITE.whatsapp = SITE.whatsapp.replace(/\D/g, "");
      SITE.chatPrice = Number(f.get("chatPrice")) || 0; SITE.callPrice = Number(f.get("callPrice")) || 0;
      SITE.services = (f.get("services") || "").split(",").map((s) => s.trim()).filter(Boolean);
      try {
        if (f.get("removePhoto")) SITE.photo = "";
        const file = f.get("photoFile"); if (file && file.size) SITE.photo = await uploadImage(file, "site");
        setDirty(); toast("Changes ready — ab 💾 Save & publish dabao."); render();
      } catch (err) { toast(err.message, "err"); }
    };

    const hf = document.getElementById("horoForm");
    if (hf) {
      document.getElementById("todayBtn").onclick = () => { hf.date.value = new Date().toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" }); };
      hf.onsubmit = (e) => {
        e.preventDefault(); const f = new FormData(hf);
        SITE.horoscopeDate = f.get("date").trim();
        SIGN_KEYS.forEach((k) => (SITE.horoscope[k] = { text: f.get(k + "_text").trim(), mood: f.get(k + "_mood").trim(), number: f.get(k + "_number").trim(), color: f.get(k + "_color").trim() }));
        setDirty(); toast("Horoscope ready — ab 💾 Save & publish dabao.");
        render();
      };
    }
  }

  // ---------- start ----------
  (async () => {
    const sess = load("hm_admin_cfg") || (() => { try { return JSON.parse(sessionStorage.getItem("hm_admin_session")); } catch (_) { return null; } })();
    if (sess && sess.token) {
      cfg = sess;
      app.innerHTML = '<section class="section"><p class="center muted">Loading…</p></section>';
      try { await fetchData(); render(); } catch (e) { loginScreen(e.message); }
    } else loginScreen();
  })();
})();
