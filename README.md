# Hermeticism — Astrology website (GitHub Pages, free)

Jaspreet ki astrology website — **bilkul free**, GitHub Pages pe chalti hai. Koi server, database ya monthly kharcha nahi.

**Pages:** Home (portfolio) · Consult (WhatsApp / call / booking form) · Shop + cart (order WhatsApp pe jata hai) · Academy (courses, enrol on WhatsApp) · Daily horoscope (12 signs + "find my sign") · Verify certificate · Printable certificate with student photo + QR code

---

## 1. GitHub pe live karo (ek baar, 5 minute)

1. **github.com** pe login → upar **+** → **New repository**
   - Name: `hermeticism` · **Public** select karo (free GitHub Pages ke liye zaroori) → **Create repository**
2. Repo page pe **"uploading an existing file"** link pe click karo
3. Is folder ke **andar ki saari cheezein** drag karke daal do (`index.html`, `data.js`, `css`, `js`, `images` …) → neeche **Commit changes**
4. Repo mein **Settings → Pages** kholo
   - *Source*: **Deploy from a branch** · *Branch*: **main** · folder **/ (root)** → **Save**
5. 1–2 minute baad upar link aayega: **`https://APNA-USERNAME.github.io/hermeticism/`** 🎉

> Pehli baar link 404 dikhaye toh 2 minute ruk ke refresh karo.

## 2. Admin panel (sabse aasaan) — `admin.html`

Website pe jao: **`https://APNA-USERNAME.github.io/hermeticism/admin.html`** (footer mein bhi "Admin login" link hai)

**Pehli baar: GitHub token banao (2 minute)**
1. github.com → upar right photo → **Settings** → neeche **Developer settings**
2. **Personal access tokens → Fine-grained tokens → Generate new token**
3. Name: `hermeticism-admin` · Expiration: 1 year
4. Repository access: **Only select repositories** → `hermeticism`
5. Permissions → Repository permissions → **Contents: Read and write**
6. **Generate token** → copy karo → admin page pe paste karo → Login (✓ "Is device pe yaad rakho")

**Admin mein kya kar sakte ho:** contact/prices/about/photo · products add/edit/delete + photo upload · courses · roz ka horoscope · certificates (code apne aap, student photo upload, "Copy link")
Badlav karke **💾 Save & publish** dabao → website 1–10 minute mein update.

> Token password jaisa hai — kisi ko mat do. Kabhi leak ho jaye toh GitHub → Settings → Developer settings → token **Delete** kar do.

## 3. Haath se badalna (optional) — `data.js`

GitHub pe `data.js` kholo → ✏️ **Edit** → badlo → **Commit changes**. 1–2 minute mein site update.

| Kya badalna hai | `data.js` mein kahan |
|---|---|
| Phone, WhatsApp, email | `phone1`, `phone2`, `whatsapp`, `email` |
| ₹ per minute | `chatPrice`, `callPrice` |
| About text, photo | `aboutText`, `photo` (e.g. `"images/jaspreet.jpg"`) |
| Upar offer ki patti | `announcement` |
| Products | `products: [ … ]` — copy-paste ek `{ … },` block aur badlo |
| Courses | `courses: [ … ]` |
| Daily horoscope | `horoscope: { aries: { text: "…" } … }` aur `horoscopeDate` |
| Certificates | `certificates: [ … ]` |

**Photo daalna:** repo mein `images` folder kholo → **Add file → Upload files** → photo daalo → `data.js` mein uska naam likho, e.g. `image: "images/products/pukhraj.jpg"`.

**Dhyan rahe:** text "double quotes" mein, har item ke baad comma `,`, price sirf number (₹ nahi).

## 4. Certificate banana (admin panel se — sabse aasaan)

Admin → **Certificates** → **+ New certificate** → student ka naam, course, score, date, photo → **Done**
- Code apne aap banta hai (HRM-0002, 0003…) aur certificate **apne aap publish** ho jata hai
- **⬇ Certificate / PDF** → turant certificate khulta hai → **Download PDF** (Save as PDF, Landscape, Background graphics ON)
- **Copy link** → student ko WhatsApp pe bhejo; QR scan karke koi bhi verify kar sakta hai
- Sirf admin (GitHub token wala) hi certificate bana sakta hai — baaki log sirf dekh/verify kar sakte hain

## 4b. Student ko certificate dena (haath se, bina admin)

1. Student ki photo `images/students/` mein upload karo (e.g. `asha.jpg`)
2. `data.js` → `certificates` mein ek line add karo:
   ```js
   { code: "HRM-0002", name: "Asha Kaur", course: "Foundations of Vedic Astrology", score: 90, date: "2027-01-15", photo: "images/students/asha.jpg" },
   ```
3. Student ko link bhejo: `https://APNA-USERNAME.github.io/hermeticism/certificate.html?code=HRM-0002`
   - Wahan **Download PDF** dabake certificate save/print hota hai
   - QR code scan karne pe verify page khulta hai — koi bhi check kar sakta hai ki certificate asli hai
4. `HRM-0001` (Demo Student) sample hai — launch se pehle delete kar dena.

## 5. Kaise kaam karta hai

- Cart, booking aur course enrol → sab **WhatsApp message** ban ke Jaspreet ko jaata hai (number `data.js` ka `whatsapp`). Payment UPI/bank se Jaspreet confirm karti hai.
- Login, live website chat, video call aur online card payment is free version mein **nahi** hain (uske liye server chahiye — full Python version alag hai).
- Apna domain (jaise `hermeticism.com`): Settings → Pages → **Custom domain**.

## 6. Computer pe test karna (optional)
Folder mein `index.html` double-click karo — site browser mein khul jayegi.
