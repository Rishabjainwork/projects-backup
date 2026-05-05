# 🚆 IRCTC Auto Booker — Playwright Stealth

Automated IRCTC ticket booking with a beautiful web UI, station autocomplete, and human-like browser behavior.

---

## 📦 Setup

```bash
# 1. Install dependencies
npm install

# 2. Install Playwright browsers
npm run install-browsers

# 3. Start the server
npm start

# 4. Open your browser
#    → http://localhost:3000
```

---

## 🔧 How It Works

```
Browser UI (localhost:3000)
      │  WebSocket
      ▼
 server.js  (Express + WS)
      │
      ▼
  booker.js  (Playwright Stealth)
      │
      ▼
  irctc.co.in  (Real browser, visible)
```

1. You fill in your IRCTC credentials, journey details, and passenger info in the UI
2. Click **START AUTO BOOKING** — the Node server launches a real Chromium window
3. The bot fills in all details automatically using human-like typing + mouse movement
4. **CAPTCHA**: The browser pauses and waits for you to solve it manually (120 sec)
5. **OTP**: The browser pauses and waits for you to enter the SMS OTP (120 sec)
6. Bot continues to payment — you complete the final payment step

---

## 🛡️ Stealth Techniques Applied

| Technique | Purpose |
|-----------|---------|
| `navigator.webdriver = undefined` | Hides bot flag |
| Custom User-Agent | Mimics real Chrome on Windows |
| Human typing delays (60–180ms/char) | Avoids keystroke-rate detection |
| Random mouse jitter | Mimics real cursor movement |
| `slowMo: 50ms` | Natural pacing between actions |
| Geolocation + locale (Indore/en-IN) | Looks like real Indian user |
| Analytics request blocking | Prevents fingerprint collection |
| `--disable-blink-features=AutomationControlled` | Hides Chromium automation flag |

---

## 📋 Station Database

`stations.js` contains 100+ major Indian Railway stations with codes and states.
The UI auto-completes as you type the station name or code (e.g. "Indore" or "INDB").

---

## ⚠️ Notes

- **Headless is OFF** — the browser opens visibly so you can handle CAPTCHA/OTP
- IRCTC terms of service apply; use responsibly
- For Tatkal quota, run the script a few minutes before the window opens (10:00 AM for AC, 11:00 AM for non-AC)
- Max 6 passengers per booking (IRCTC limit)

---

## 🗂️ Project Structure

```
irctc-booker/
├── server.js       ← Express + WebSocket server
├── booker.js       ← Playwright automation engine
├── stations.js     ← Indian Railways station database
├── package.json
└── public/
    └── index.html  ← Beautiful booking UI
```
