# 🎓 VTOP Attendance Automation
### VIT Bhopal — macOS (Apple M2) | Python + Selenium + Moondream

Automatically logs into your VTOP portal, navigates to your attendance page, captures screenshots, and uses the **Moondream** AI vision model (via Ollama) to read and report your attendance — all from your terminal.

---

## 📁 Project Structure

```
vtop_attendance/
├── main.py                  # Entry point — run this
├── attendance_checker.py    # Core automation engine
├── ollama_vision.py         # Moondream/Ollama API handler
├── screenshot_manager.py    # Screenshot capture & management
├── output_manager.py        # Output formatting & saving
├── scheduler.py             # Daily scheduler
├── config.py                # Config & credentials manager
├── requirements.txt         # Python dependencies
├── screenshots/             # Auto-created — all screenshots saved here
├── outputs/                 # Auto-created — attendance reports saved here
└── vtop_config.json         # Auto-created — saves your reg no (no password)
```

---

## ⚙️ Setup Instructions

### 1. Install Python Dependencies
```bash
cd vtop_attendance
pip install -r requirements.txt
```

### 2. Install & Start Ollama
```bash
# Install Ollama (macOS)
brew install ollama

# Start Ollama server
ollama serve

# Pull Moondream vision model (in a new terminal)
ollama pull moondream
```

### 3. Make sure Google Chrome is installed
Download from: https://www.google.com/chrome/

---

## 🚀 How to Run

### Run once manually (recommended first time):
```bash
python main.py
```
You'll be prompted to enter your Registration Number and Password.

### Run with arguments (skip prompts):
```bash
python main.py --reg-no 23BCE1234 --password yourpassword
```

### Run in headless mode (no browser window):
```bash
python main.py --headless
```

### Schedule daily at 8:00 AM:
```bash
python main.py --schedule 08:00
```

### Check a specific semester:
```bash
python main.py --semester "Semester 5"
```

### Save output to file only (no terminal print):
```bash
python main.py --output file
```

---

## 📋 All Command Line Options

| Option | Description | Default |
|--------|-------------|---------|
| `--reg-no` | Your Registration Number | Prompted |
| `--password` | Your VTOP Password | Prompted |
| `--semester` | Semester to check | Latest |
| `--schedule` | Daily run time (HH:MM) | Manual only |
| `--output` | Output mode: terminal/file/both | both |
| `--headless` | Run browser without window | False |

---

## 📂 Output Files

All files are saved in the same folder as the script:

- **`screenshots/`** — All browser screenshots during automation
- **`outputs/attendance_REGNO_DATETIME.txt`** — Human-readable report
- **`outputs/attendance_REGNO_DATETIME.json`** — Structured JSON data
- **`vtop_config.json`** — Saved config (registration number only, NO password)

---

## 🔍 How It Works

```
1. Opens Chrome → goes to vtop.vitbhopal.ac.in
2. Clicks "Student" login button
3. Enters your Registration Number + Password
4. Captures CAPTCHA screenshot → sends to Moondream
5. Moondream reads the CAPTCHA text → enters it automatically
6. Navigates: Academics → Attendance
7. Selects latest semester
8. Takes full-page screenshot of attendance table
9. Sends screenshot to Moondream for text extraction
10. Formats and saves your attendance data
```

---

## ⚠️ Troubleshooting

### "Ollama is not running"
```bash
ollama serve   # Run this in a terminal and keep it open
```

### "moondream not found"
```bash
ollama pull moondream
```

### "ChromeDriver error"
The script auto-downloads ChromeDriver. Make sure Chrome is updated:
```
Chrome menu → Help → About Google Chrome → Update
```

### "Login failed after multiple attempts"
- Check that your VTOP password is correct
- VTOP may have updated its page structure — screenshots are saved in `screenshots/` so you can see what happened
- Try running without `--headless` first to watch the browser

### Captcha keeps failing
Moondream may struggle with some captcha styles. The script tries up to 5 times. If it keeps failing:
- Run without `--headless` to observe
- Check `screenshots/captcha_only_*.png` to see what Moondream is seeing

---

## 🔒 Security Note

- Your **password is NEVER saved** to disk
- Only your Registration Number is saved in `vtop_config.json`
- All data stays on your local machine

---

## 🛠️ Tech Stack

| Tool | Purpose |
|------|---------|
| Python 3.9+ | Core language |
| Selenium | Browser automation |
| webdriver-manager | Auto ChromeDriver management |
| Ollama + Moondream | AI vision for CAPTCHA + attendance reading |
| schedule | Daily automation |
| Pillow | Image handling |

---

## 📞 Need Help?

Check the `screenshots/` folder — every step is captured so you can debug exactly where something went wrong.
