"""
IRCTC Tatkal Ticket Booking Assistant
--------------------------------------
Personal use only. Automates form filling.
You still manually handle CAPTCHA and OTP.

SETUP (one time):
    pip install playwright
    playwright install chromium

USAGE:
    python irctc_tatkal.py                        # Bhopal to Delhi
    python irctc_tatkal.py --to TONA              # Bhopal to Tohana
    python irctc_tatkal.py --date 28/03/2026      # Different date
    python irctc_tatkal.py --to TONA --date 28/03/2026

HOW IT WORKS:
    1. Waits until 10:58 AM, then opens IRCTC in real Chrome
    2. Logs you in automatically
    3. Searches your train, selects Tatkal + SL
    4. Waits until exactly 11:00 AM (Tatkal opens)
    5. Fills all passenger details instantly
    6. YOU solve CAPTCHA manually
    7. Selects IRCTC Wallet (fastest) or UPI as fallback
    8. YOU enter OTP if prompted
    9. Done — screenshot your ticket!
"""

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
import time
import sys
from datetime import datetime

# ─────────────────────────────────────────────────────────────
#  YOUR DETAILS — fill these before running
# ─────────────────────────────────────────────────────────────

CONFIG = {
    # IRCTC credentials
    "username": "YOUR_IRCTC_USERNAME",
    "password": "YOUR_IRCTC_PASSWORD",

    # Journey
    "from_station": "BPL",         # Bhopal
    "to_station":   "NDLS",        # Delhi (override with --to TONA for Tohana)
    "journey_date": "27/03/2026",  # DD/MM/YYYY — change to your travel date
    "train_number": "",            # e.g. "12627" — leave "" to pick manually

    # Booking
    "quota":        "TATKAL",
    "travel_class": "SL",

    # Passenger
    "passengers": [
        {
            "name":   "RISHABH JAIN",  # All caps, as on ID proof
            "age":    "19",
            "gender": "Male",
            "berth":  "Upper",
        }
    ],

    # ID proof
    "id_type":   "AADHAAR CARD",
    "id_number": "XXXX-XXXX-XXXX",

    # Payment — Wallet = fastest (no payment OTP), UPI = fallback
    "primary_payment":  "IRCTC_WALLET",
    "fallback_payment": "UPI",
    "upi_id":           "yourname@upi",
}

# ─────────────────────────────────────────────────────────────
#  TIMING
#  SL Tatkal opens at 11:00 AM sharp
#  We login and search at 10:58 AM so we're ready
# ─────────────────────────────────────────────────────────────

PREPARE_HOUR   = 10
PREPARE_MINUTE = 58
TATKAL_HOUR    = 11
TATKAL_MINUTE  = 0


# ─────────────────────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────────────────────

def log(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}")


def wait_until(hour, minute, label):
    now = datetime.now()
    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if now >= target:
        return
    log(f"Waiting until {hour:02d}:{minute:02d} to {label}...")
    while True:
        now = datetime.now()
        diff = (target - now).seconds
        if diff <= 0:
            break
        print(f"  ⏳ {diff}s remaining...   ", end="\r")
        time.sleep(1)
    print()
    log(f"✅ Time! — {label.upper()}")


def pause(message):
    print(f"\n{'─'*55}")
    print(f"  👤 YOUR TURN: {message}")
    print(f"{'─'*55}")
    input("  Press ENTER when done → ")
    print()


def safe_fill(page, selector, value, label):
    try:
        page.wait_for_selector(selector, timeout=8000)
        page.fill(selector, "")
        page.fill(selector, value)
        log(f"  ✅ Filled: {label}")
    except PlaywrightTimeout:
        log(f"  ⚠️  Field not found: {label} — fill manually")


def safe_click(page, selector, label):
    try:
        page.wait_for_selector(selector, timeout=8000)
        page.click(selector)
        log(f"  ✅ Clicked: {label}")
    except PlaywrightTimeout:
        log(f"  ⚠️  Button not found: {label} — click manually")


# ─────────────────────────────────────────────────────────────
#  MAIN FLOW
# ─────────────────────────────────────────────────────────────

def run():
    print()
    print("═" * 55)
    print("  IRCTC TATKAL ASSISTANT — Rishabh Jain")
    print(f"  {CONFIG['from_station']} → {CONFIG['to_station']}")
    print(f"  Date: {CONFIG['journey_date']}  |  SL  |  Tatkal")
    print("═" * 55)
    print()

    # Wait until 10:58
    wait_until(PREPARE_HOUR, PREPARE_MINUTE, "start login and search")

    with sync_playwright() as pw:

        # Persistent profile — IRCTC sees this as your regular browser
        # Sessions, cookies, and history are preserved between runs
        context = pw.chromium.launch_persistent_context(
            user_data_dir="./irctc_chrome_profile",
            headless=False,
            slow_mo=80,         # slight human-like delay between actions
            args=["--start-maximized"],
            viewport=None,
        )
        page = context.pages[0] if context.pages else context.new_page()

        # ── 1. Open IRCTC ────────────────────────────────────
        log("Opening IRCTC...")
        page.goto("https://www.irctc.co.in/nget/train-search", wait_until="domcontentloaded")
        time.sleep(2)

        # ── 2. Login ─────────────────────────────────────────
        log("Logging in...")
        try:
            # Click login link if shown
            btn = page.query_selector("a.loginText, span.loginText")
            if btn:
                btn.click()
                time.sleep(1.5)

            safe_fill(page, "input#userId",  CONFIG["username"], "Username")
            safe_fill(page, "input#pwd",     CONFIG["password"], "Password")

            pause("Solve the LOGIN CAPTCHA on screen, then press Enter")

            safe_click(page, "button#login, button[type='submit']", "Login button")
            time.sleep(3)

        except Exception as e:
            log(f"Login automation issue: {e}")
            pause("Complete login manually on screen, then press Enter")

        # ── 3. Fill search form ──────────────────────────────
        log("Filling journey search...")
        try:
            # From
            safe_fill(page, "input#origin", CONFIG["from_station"], "From station")
            time.sleep(1)
            page.keyboard.press("ArrowDown")
            time.sleep(0.3)
            page.keyboard.press("Enter")
            time.sleep(0.5)

            # To
            safe_fill(page, "input#destination", CONFIG["to_station"], "To station")
            time.sleep(1)
            page.keyboard.press("ArrowDown")
            time.sleep(0.3)
            page.keyboard.press("Enter")
            time.sleep(0.5)

            # Date
            safe_fill(page, "input#jDate", CONFIG["journey_date"], "Journey date")
            time.sleep(0.5)

            # Quota = TATKAL
            page.evaluate("""
                () => {
                    const items = document.querySelectorAll('p-dropdownitem li, li.ui-dropdown-item');
                    items.forEach(i => { if (i.textContent.trim() === 'TATKAL') i.click(); });
                }
            """)
            time.sleep(0.5)

            safe_click(page, "button.search_btn, button.train_Search", "Search trains")
            log("Search submitted — loading results...")
            time.sleep(5)

        except Exception as e:
            log(f"Search issue: {e}")
            pause("Complete the train search manually, then press Enter")

        # ── 4. Wait for 11:00 AM sharp ───────────────────────
        wait_until(TATKAL_HOUR, TATKAL_MINUTE, "book Tatkal slot")

        # ── 5. Select train ──────────────────────────────────
        log("Selecting train...")
        if CONFIG["train_number"]:
            try:
                page.evaluate(f"""
                    () => {{
                        const rows = document.querySelectorAll('.train-heading, .trainNo');
                        rows.forEach(r => {{
                            if (r.textContent.includes('{CONFIG["train_number"]}')) r.click();
                        }});
                    }}
                """)
                log(f"  ✅ Train {CONFIG['train_number']} selected")
                time.sleep(1)
            except:
                pause(f"Select train {CONFIG['train_number']} on screen, then press Enter")
        else:
            pause("Select your preferred train on screen, then press Enter")

        # ── 6. Select SL + Book Now ──────────────────────────
        log("Selecting SL class...")
        try:
            page.evaluate("""
                () => {
                    const cells = document.querySelectorAll('.pre-avl, .avl-status');
                    cells.forEach(c => {
                        if (c.textContent.trim().startsWith('SL')) c.click();
                    });
                }
            """)
            time.sleep(1)
            safe_click(page, "button.btnDefault, button.book-btn", "Book Now")
            time.sleep(3)
        except Exception as e:
            log(f"Class selection issue: {e}")
            pause("Select SL and click Book Now manually, then press Enter")

        # ── 7. Fill passenger details ────────────────────────
        log("Filling passenger details...")
        try:
            p = CONFIG["passengers"][0]

            safe_fill(page, "input[placeholder='Passenger Name'], input[formcontrolname='passengerName']",
                      p["name"], "Name")
            safe_fill(page, "input[placeholder='Age'], input[formcontrolname='passengerAge']",
                      p["age"], "Age")

            # Gender
            page.evaluate(f"""
                () => {{
                    const opts = document.querySelectorAll('p-dropdownitem li');
                    opts.forEach(o => {{
                        if (o.textContent.trim() === '{p["gender"]}') o.click();
                    }});
                }}
            """)
            time.sleep(0.5)

            # Berth preference
            page.evaluate(f"""
                () => {{
                    const opts = document.querySelectorAll('p-dropdownitem li');
                    opts.forEach(o => {{
                        if (o.textContent.trim() === '{p["berth"]}') o.click();
                    }});
                }}
            """)
            time.sleep(0.5)

            log("  ✅ Passenger details filled")

            # Continue to next step
            safe_click(page, "button.btnDefault", "Continue")
            time.sleep(2)

        except Exception as e:
            log(f"Passenger fill issue: {e}")
            pause("Fill passenger details manually, then press Enter")

        # ── 8. Review + CAPTCHA ──────────────────────────────
        log("Review page — your turn...")
        pause("Check the booking summary, solve the CAPTCHA, then press Enter")

        # ── 9. Payment ───────────────────────────────────────
        log("Selecting payment method...")
        try:
            wallet = page.query_selector("label[for='walletPayment'], input#walletPayment, .wallet-option")
            if wallet:
                wallet.click()
                log("  ✅ IRCTC Wallet selected — fastest, no payment OTP needed")
                time.sleep(0.8)
                safe_click(page, "button.master-payment-btn, button.pay-btn, button.payBtn", "Pay Now")
            else:
                log("  ⚠️  Wallet unavailable — switching to UPI")
                upi = page.query_selector("label[for='bhimUpi'], input#bhimUpi, .upi-option")
                if upi:
                    upi.click()
                    time.sleep(0.5)
                    safe_fill(page,
                              "input#upiId, input[placeholder*='UPI'], input[placeholder*='upi']",
                              CONFIG["upi_id"], "UPI ID")
                    safe_click(page, "button.master-payment-btn, button.pay-btn", "Pay Now")
                    pause("Approve the UPI payment on your phone, then press Enter")
                else:
                    pause("Select payment method manually, then press Enter")

        except Exception as e:
            log(f"Payment issue: {e}")
            pause("Complete payment manually, then press Enter")

        # ── 10. OTP (booking confirmation) ───────────────────
        pause("Enter booking OTP if shown on screen, then press Enter")

        # ── Done ─────────────────────────────────────────────
        print()
        print("═" * 55)
        print("  🎉 BOOKING FLOW COMPLETE!")
        print("  Take a screenshot of your ticket now.")
        print("═" * 55)
        print()

        input("Press Enter to close the browser...")
        context.close()


# ─────────────────────────────────────────────────────────────
#  COMMAND LINE OVERRIDES
#  --to TONA          → changes destination to Tohana
#  --date 28/03/2026  → changes journey date
#  --train 12627      → pre-selects a specific train
# ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    if "--to" in sys.argv:
        i = sys.argv.index("--to")
        if i + 1 < len(sys.argv):
            CONFIG["to_station"] = sys.argv[i + 1].upper()
            print(f"  Destination → {CONFIG['to_station']}")

    if "--date" in sys.argv:
        i = sys.argv.index("--date")
        if i + 1 < len(sys.argv):
            CONFIG["journey_date"] = sys.argv[i + 1]
            print(f"  Date → {CONFIG['journey_date']}")

    if "--train" in sys.argv:
        i = sys.argv.index("--train")
        if i + 1 < len(sys.argv):
            CONFIG["train_number"] = sys.argv[i + 1]
            print(f"  Train → {CONFIG['train_number']}")

    run()