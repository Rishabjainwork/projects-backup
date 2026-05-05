# 🚆 IRCTC Tatkal Auto-Booking Bot — Playwright Edition

## What it does
1. Opens IRCTC and **logs you in** before tatkal opens
2. **Pre-fills** the entire search form while waiting
3. **Waits with millisecond precision** for 10:00:00 / 11:00:00 AM
4. Instantly submits search, selects train + class, fills all passenger details
5. **Pauses at captcha** — you solve it manually (avoids bans)
6. **Pauses at payment** — you complete OTP/UPI approval manually
7. Screenshots your confirmation and prints PNR

---

## 📦 Setup (One Time)

### 1. Install Python 3.9+
Download from https://python.org if not already installed.

### 2. Install dependencies
```bash
pip install -r requirements.txt
playwright install chromium
```

### 3. Edit `config.json`
Fill in your details:
- `credentials` → Your IRCTC username & password
- `journey` → From/to station codes, date, train number, class
- `tatkal_timing` → 10 for AC classes, 11 for SL (non-AC)
- `passengers` → Name, age, gender, berth preference for each passenger
- `contact` → Your mobile number

---

## ▶️ Running the Bot

```bash
python tatkal_bot.py
```

### What happens step by step:
```
[09:45:00]  🌐 Opening IRCTC...
[09:45:05]  ✅ Logged in successfully!
[09:45:08]  ✅ Search form pre-filled (waiting for tatkal to open)
[09:50:00]  ⏱️  10 minutes remaining...
[09:59:50]  🔥 10 seconds to go — tight loop activated
[10:00:00]  🚀 TATKAL OPEN — EXECUTING NOW!
[10:00:01]  ✅ Train list loaded!
[10:00:02]  ✅ Class 3A selected
[10:00:02]  ✅ BOOK NOW clicked
[10:00:04]  ✅ Passenger form loaded
[10:00:05]  ✅ All passenger details filled

  ✋ SOLVE CAPTCHA → press ENTER

[10:00:12]  ✅ Continued past captcha
[10:00:13]  💳 COMPLETE PAYMENT MANUALLY
[10:01:30]  🎉 TICKET BOOKED SUCCESSFULLY!
```

---

## ⚙️ Station Codes Reference
| City | Code |
|------|------|
| New Delhi | NDLS |
| Mumbai Central | MMCT |
| Mumbai CST | CSTM |
| Chennai | MAS |
| Bangalore | SBC |
| Kolkata | HWH |
| Hyderabad | SC |
| Ahmedabad | ADI |
| Pune | PUNE |
| Jaipur | JP |

For full list: https://www.irctc.co.in

---

## ⚠️ Important Notes

- **Run the bot 15–20 minutes before tatkal opens** so you're already logged in
- **Tatkal timings:**
  - AC classes (1A, 2A, 3A, CC, EC) → 10:00 AM
  - Non-AC (SL) → 11:00 AM
- The bot **does NOT bypass captcha or OTP** — those are manual by design
- If IRCTC updates their UI, some selectors may need updating — open an issue

---

## 🛡️ Disclaimer
This tool is for personal use to assist with form-filling. It does not bypass any security mechanisms. Use responsibly and in accordance with IRCTC's terms of service.

---

## 🗺️ Roadmap
- [ ] Browser extension version (Chrome/Firefox)
- [ ] Web UI with form to enter passenger details visually  
- [ ] Auto-retry if tatkal quota fills and waitlist opens
- [ ] Multiple train fallback list
