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

## 2. Content kaise badlein (sab `data.js` mein)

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

## 3. Student ko certificate dena

1. Student ki photo `images/students/` mein upload karo (e.g. `asha.jpg`)
2. `data.js` → `certificates` mein ek line add karo:
   ```js
   { code: "HRM-0002", name: "Asha Kaur", course: "Foundations of Vedic Astrology", score: 90, date: "2027-01-15", photo: "images/students/asha.jpg" },
   ```
3. Student ko link bhejo: `https://APNA-USERNAME.github.io/hermeticism/certificate.html?code=HRM-0002`
   - Wahan **Download PDF** dabake certificate save/print hota hai
   - QR code scan karne pe verify page khulta hai — koi bhi check kar sakta hai ki certificate asli hai
4. `HRM-0001` (Demo Student) sample hai — launch se pehle delete kar dena.

## 4. Kaise kaam karta hai

- Cart, booking aur course enrol → sab **WhatsApp message** ban ke Jaspreet ko jaata hai (number `data.js` ka `whatsapp`). Payment UPI/bank se Jaspreet confirm karti hai.
- Login, live website chat, video call aur online card payment is free version mein **nahi** hain (uske liye server chahiye — full Python version alag hai).
- Apna domain (jaise `hermeticism.com`): Settings → Pages → **Custom domain**.

## 5. Computer pe test karna (optional)
Folder mein `index.html` double-click karo — site browser mein khul jayegi.
