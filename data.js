/* =====================================================================
   HERMETICISM — WEBSITE CONTENT
   Sab kuch yahin se badlo: naam, number, products, courses, horoscope,
   certificates. GitHub pe ye file kholo → ✏️ (Edit) → badlo → "Commit changes".
   1-2 minute mein website update ho jayegi.

   Rules:  text hamesha "double quotes" mein · har item ke baad comma ,
           price sirf number (₹ mat likho) · photo images/ folder mein daalo
   ===================================================================== */

window.SITE = {
  // ---------- Basic details ----------
  name: "Hermeticism",
  astrologer: "Jaspreet",
  tagline: "Vedic astrology · Remedies · Academy",
  heroTitle: "Guidance written in",
  heroTitleGold: "the stars",
  heroSubtitle: "Personal astrology readings, authentic remedies and certified courses with Jaspreet.",
  aboutTitle: "Meet Jaspreet",
  aboutText:
    "Jaspreet is a Vedic astrologer and teacher who helps people understand their birth chart, timing and choices with clarity and compassion. Through one-to-one consultations, practical remedies and structured courses, Hermeticism makes astrology personal, honest and easy to learn.",
  photo: "",                 // e.g. "images/jaspreet.jpg" (khali chhodoge toh "J" dikhega)
  yearsExperience: "10+",
  announcement: "",          // upar ki patti, e.g. "Diwali offer: 20% off on all reports"

  // ---------- Contact ----------
  phone1: "+91 89684 92616",
  phone2: "+91 88375 35122",
  whatsapp: "918968492616",  // sirf digits, country code ke saath
  email: "singh.jaspreet208@gmail.com",
  instagram: "",             // full link
  youtube: "",               // full link

  // ---------- Prices ----------
  chatPrice: 40,             // ₹ per minute (text chat & WhatsApp)
  callPrice: 0,              // ₹ per minute for calls (0 = hide)

  services: ["Birth chart reading", "Career & finance", "Love & compatibility", "Marriage matching", "Vastu guidance", "Gemstone advice"],

  // ---------- Shop ----------
  // id: unique short name (no spaces) · digital: true = no delivery needed
  products: [
    { id: "yellow-sapphire", name: "Natural Yellow Sapphire (Pukhraj)", category: "Gemstones", price: 12500, image: "", digital: false, featured: true,
      short: "Certified natural stone for Jupiter, energised before dispatch.",
      description: "Lab-certified natural yellow sapphire, selected for your chart and energised before dispatch. Size and carat suggested after a quick chart check." },
    { id: "rudraksha-mala", name: "Five Mukhi Rudraksha Mala", category: "Remedies", price: 1100, image: "", digital: false, featured: true,
      short: "108 + 1 bead mala for meditation, calm and focus.",
      description: "Authentic five mukhi rudraksha beads strung as a 108 + 1 mala. Ideal for daily jaap and meditation." },
    { id: "shree-yantra", name: "Shree Yantra (Copper, 6 inch)", category: "Yantras", price: 1500, image: "", digital: false, featured: false,
      short: "Hand-finished copper yantra for prosperity and harmony at home.",
      description: "Hand-finished copper Shree Yantra with installation guidance." },
    { id: "kundli-report", name: "Personal Kundli Report", category: "Reports", price: 999, image: "", digital: true, featured: true,
      short: "Detailed PDF birth-chart report with dasha timeline and remedies.",
      description: "A detailed PDF report prepared by Jaspreet: lagna, planets, houses, current dasha, upcoming periods and practical remedies. Share your date, time and place of birth after ordering." },
    { id: "compatibility-report", name: "Marriage Compatibility Report", category: "Reports", price: 799, image: "", digital: true, featured: false,
      short: "Guna milan plus manglik and dasha analysis for both partners.",
      description: "Guna milan, manglik check and dasha comparison for both partners, with clear guidance." },
    { id: "video-consult-30", name: "30-minute Video Consultation", category: "Consultation", price: 1200, image: "", digital: true, featured: true,
      short: "One-to-one video reading (30 min at ₹40/min).",
      description: "A private 30-minute video reading with Jaspreet. After ordering, Jaspreet will confirm your time slot on WhatsApp." },
  ],

  // ---------- Academy ----------
  courses: [
    { id: "vedic-foundations", title: "Foundations of Vedic Astrology", level: "Beginner", price: 0, duration: "2 weeks", image: "",
      subtitle: "Planets, signs and houses explained simply — start reading charts with confidence.",
      description: "A friendly first course for complete beginners. You'll learn what the nine grahas represent, how the twelve rashis and houses work together, and how to read the basic story of a birth chart.",
      lessons: ["Welcome & how astrology works", "The nine planets (Navagraha)", "The twelve signs", "The twelve houses", "Final assessment"] },
    { id: "pro-kundli", title: "Professional Kundli Reading", level: "Intermediate", price: 4999, duration: "6 weeks", image: "",
      subtitle: "Dashas, yogas and real-life chart analysis for aspiring astrologers.",
      description: "Go beyond the basics: Vimshottari dasha timing, key yogas, divisional charts and a structured method to deliver accurate, ethical readings to clients.",
      lessons: ["Recap & reading method", "Vimshottari dasha", "Important yogas", "Ethics & client communication", "Final assessment"] },
  ],

  // ---------- Daily horoscope (roz yahan update karo) ----------
  horoscopeDate: "28 December 2026",
  horoscope: {
    aries:       { text: "Fresh energy arrives — start the task you've been postponing.", mood: "Positive", number: "9", color: "Red" },
    taurus:      { text: "Steady effort pays off. Look after your finances with patience.", mood: "Calm", number: "6", color: "Green" },
    gemini:      { text: "Conversations open doors today; say what you really mean.", mood: "Curious", number: "5", color: "Yellow" },
    cancer:      { text: "Home and family bring comfort. Make time for someone close.", mood: "Warm", number: "2", color: "White" },
    leo:         { text: "Your confidence inspires others — lead with kindness.", mood: "Bold", number: "1", color: "Gold" },
    virgo:       { text: "Small details matter. Organise one area of your life.", mood: "Focused", number: "5", color: "Olive" },
    libra:       { text: "Balance work and rest; a partnership needs gentle attention.", mood: "Balanced", number: "6", color: "Pink" },
    scorpio:     { text: "Trust your intuition about a hidden matter.", mood: "Intense", number: "8", color: "Maroon" },
    sagittarius: { text: "Learning and travel plans look favourable.", mood: "Hopeful", number: "3", color: "Purple" },
    capricorn:   { text: "Discipline brings recognition at work.", mood: "Steady", number: "8", color: "Grey" },
    aquarius:    { text: "Friends and networks bring a useful idea.", mood: "Inventive", number: "4", color: "Blue" },
    pisces:      { text: "Rest, reflect and listen to your inner voice.", mood: "Dreamy", number: "7", color: "Sea green" },
  },

  // ---------- Certificates ----------
  // Student course pass kare toh yahan ek line add karo.
  // code: unique (e.g. HRM-0002) · photo: images/students/ mein photo daalo
  // Certificate link: https://<aapka-site>/certificate.html?code=HRM-0002
  certificates: [
    { code: "HRM-0001", name: "Demo Student", course: "Foundations of Vedic Astrology", score: 100, date: "2026-12-28", photo: "" },
  ],
};
