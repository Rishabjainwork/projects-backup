"""
╔══════════════════════════════════════════════════════════════╗
║         IRCTC TATKAL AUTO-BOOKING BOT  —  Playwright         ║
║                                                              ║
║  What this bot does:                                         ║
║   1. Pre-loads IRCTC and logs you in BEFORE tatkal opens     ║
║   2. Waits with a tight timing loop for exact open time      ║
║   3. Auto-fills train search, passenger details, berth pref  ║
║   4. PAUSES at captcha & payment for you to fill manually    ║
║   5. Blocks images/ads to make IRCTC pages load faster       ║
║                                                              ║
║  Install:  pip install -r requirements.txt                   ║
║            playwright install chromium                       ║
║  Run:      python tatkal_bot.py                              ║
╚══════════════════════════════════════════════════════════════╝
"""

import json
import time
import datetime
import asyncio
import pytz
from pathlib import Path
from playwright.async_api import async_playwright, TimeoutError as PWTimeout

# ── Load config ───────────────────────────────────────────────
CONFIG_PATH = Path(__file__).parent / "config.json"
with open(CONFIG_PATH) as f:
    CFG = json.load(f)

CREDS    = CFG["credentials"]
JOURNEY  = CFG["journey"]
TIMING   = CFG["tatkal_timing"]
PAXLIST  = CFG["passengers"]
CONTACT  = CFG["contact"]
PAYMENT  = CFG["payment"]
SPEED    = CFG["speed"]

IST = pytz.timezone("Asia/Kolkata")

# URLs
BASE_URL        = "https://www.irctc.co.in/nget/train-search"
LOGIN_API       = "https://www.irctc.co.in"

# Domains to block for speed (images, analytics, ads)
BLOCKED_DOMAINS = [
    "googletagmanager.com", "google-analytics.com", "doubleclick.net",
    "facebook.net", "twitter.com", "cdn.cookielaw.org",
    "assets.adobedtm.com", "omtrdc.net", "decibelinsight.net",
    "hotjar.com", "clarity.ms",
]
BLOCKED_RESOURCE_TYPES = ["image", "media", "font"] if SPEED["block_images"] else []


# ═══════════════════════════════════════════════════════════════
#  LOGGING
# ═══════════════════════════════════════════════════════════════
def log(msg: str, level: str = "INFO"):
    icons = {"INFO": "ℹ️ ", "OK": "✅", "WARN": "⚠️ ", "ERR": "❌", "TIME": "⏱️ ", "GO": "🚀"}
    ts = datetime.datetime.now(IST).strftime("%H:%M:%S.%f")[:-3]
    print(f"[{ts}]  {icons.get(level,'  ')} {msg}")


# ═══════════════════════════════════════════════════════════════
#  TIMING HELPERS
# ═══════════════════════════════════════════════════════════════
def get_tatkal_target() -> datetime.datetime:
    now = datetime.datetime.now(IST)
    return now.replace(
        hour=TIMING["hour"],
        minute=TIMING["minute"],
        second=TIMING["second"],
        microsecond=0,
    )

def seconds_until_target() -> float:
    return (get_tatkal_target() - datetime.datetime.now(IST)).total_seconds()

async def wait_until_tatkal():
    diff = seconds_until_target()
    if diff < 0:
        log("Tatkal time already passed today. Update config.json and retry.", "ERR")
        raise SystemExit(1)

    target_str = get_tatkal_target().strftime("%H:%M:%S IST")
    log(f"Tatkal opens at {target_str} — waiting...", "TIME")

    # Sleep in big chunks until 10 seconds before
    while seconds_until_target() > 10:
        remaining = seconds_until_target()
        log(f"  {int(remaining)}s remaining...", "TIME")
        await asyncio.sleep(min(remaining - 10, 15))

    log("10 seconds to go — switching to tight loop 🔥", "TIME")

    # Tight async spin for final 10 seconds
    while seconds_until_target() > 0.05:
        await asyncio.sleep(0.01)

    log("TATKAL OPEN — EXECUTING NOW!", "GO")


# ═══════════════════════════════════════════════════════════════
#  BROWSER SETUP
# ═══════════════════════════════════════════════════════════════
async def setup_browser(playwright):
    """Launch Chromium with anti-detection and speed flags."""
    browser = await playwright.chromium.launch(
        headless=False,   # Must be visible — user handles captcha manually
        args=[
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
            "--disable-infobars",
            "--disable-notifications",
            "--start-maximized",
            "--disable-gpu",                   # Reduces render overhead
            "--disable-extensions",
        ],
    )

    ctx = await browser.new_context(
        viewport={"width": 1366, "height": 768},
        user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/123.0.0.0 Safari/537.36"
        ),
        locale="en-IN",
        timezone_id="Asia/Kolkata",
    )

    # Remove automation fingerprints
    await ctx.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
        window.chrome = { runtime: {} };
        Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });
        Object.defineProperty(navigator, 'languages', { get: () => ['en-IN', 'en'] });
    """)

    page = await ctx.new_page()

    # Block unwanted resources for speed
    async def block_route(route):
        req = route.request
        if req.resource_type in BLOCKED_RESOURCE_TYPES:
            await route.abort()
            return
        if SPEED["block_analytics"]:
            for domain in BLOCKED_DOMAINS:
                if domain in req.url:
                    await route.abort()
                    return
        await route.continue_()

    await page.route("**/*", block_route)

    return browser, ctx, page


# ═══════════════════════════════════════════════════════════════
#  STEP 1 — LOGIN
# ═══════════════════════════════════════════════════════════════
async def login(page):
    log("Navigating to IRCTC...")
    await page.goto(BASE_URL, wait_until="domcontentloaded", timeout=30000)
    await page.wait_for_timeout(1500)

    # Click LOGIN button in navbar
    try:
        await page.click("text=LOGIN", timeout=8000)
    except PWTimeout:
        # Try alternate selector
        await page.click("a.search_btn.loginText", timeout=8000)

    await page.wait_for_timeout(1000)

    # Fill username
    user_input = page.locator("input#userId")
    await user_input.fill(CREDS["username"])
    await page.wait_for_timeout(300)

    # Fill password
    pass_input = page.locator("input#pwd")
    await pass_input.fill(CREDS["password"])
    await page.wait_for_timeout(300)

    log("⚠️  CAPTCHA on login — solve it in the browser, then press ENTER here...")
    print("\n" + "="*60)
    print("  → Solve the LOGIN CAPTCHA in the browser window")
    print("  → Then press ENTER in this terminal to continue")
    print("="*60 + "\n")
    input()

    # Submit login
    await page.click("button.search_btn.loginText", timeout=5000)
    await page.wait_for_timeout(2000)

    # Verify login success
    try:
        await page.wait_for_selector("a.loginText.ng-star-inserted", timeout=10000)
        log("Logged in successfully!", "OK")
    except PWTimeout:
        log("Login may have failed — check browser. Continuing anyway...", "WARN")


# ═══════════════════════════════════════════════════════════════
#  STEP 2 — FILL SEARCH FORM (do this BEFORE tatkal opens)
# ═══════════════════════════════════════════════════════════════
async def fill_search_form(page):
    log("Pre-filling train search form...")

    # From station
    from_box = page.locator("input[placeholder='From Station']").first
    await from_box.fill("")
    await from_box.type(JOURNEY["from_station"], delay=SPEED["type_delay_ms"])
    await page.wait_for_timeout(800)
    # Select first suggestion
    await page.keyboard.press("ArrowDown")
    await page.keyboard.press("Enter")
    await page.wait_for_timeout(400)

    # To station
    to_box = page.locator("input[placeholder='To Station']").first
    await to_box.fill("")
    await to_box.type(JOURNEY["to_station"], delay=SPEED["type_delay_ms"])
    await page.wait_for_timeout(800)
    await page.keyboard.press("ArrowDown")
    await page.keyboard.press("Enter")
    await page.wait_for_timeout(400)

    # Travel date — click date picker and select
    date_input = page.locator("input[placeholder='Journey Date']").first
    await date_input.click()
    await page.wait_for_timeout(400)

    # Type date directly into the input
    await date_input.fill(JOURNEY["travel_date"])
    await page.keyboard.press("Tab")
    await page.wait_for_timeout(400)

    # Select quota (TATKAL / PT)
    try:
        quota_select = page.locator("select#journeyQuota, p-dropdown[formcontrolname='journeyQuota']").first
        await quota_select.select_option(JOURNEY["quota"])
        await page.wait_for_timeout(300)
    except Exception:
        log("Quota dropdown not found — may need manual selection", "WARN")

    log("Search form pre-filled ✓", "OK")


# ═══════════════════════════════════════════════════════════════
#  STEP 3 — SUBMIT SEARCH (fires exactly at tatkal open time)
# ═══════════════════════════════════════════════════════════════
async def submit_search_and_select_train(page):
    log("Clicking SEARCH TRAINS...", "GO")
    await page.click("button.search_btn, button.train_Search", timeout=5000)

    log("Waiting for train list...")
    await page.wait_for_selector("app-train-list, .train-heading", timeout=20000)
    log("Train list loaded!", "OK")

    await page.wait_for_timeout(500)

    # Find our specific train by number
    train_number = JOURNEY["train_number"]
    train_class  = JOURNEY["class"]

    log(f"Selecting train {train_number}, class {train_class}...")

    # Click on the correct train row
    try:
        train_row = page.locator(f"text={train_number}").first
        await train_row.click(timeout=8000)
        await page.wait_for_timeout(600)
    except PWTimeout:
        log(f"Train {train_number} not found — please select manually!", "WARN")

    # Click on the class (e.g., 3A)
    try:
        class_btn = page.locator(f".pre-avl:has-text('{train_class}'), td:has-text('{train_class}')").first
        await class_btn.click(timeout=8000)
        await page.wait_for_timeout(600)
        log(f"Class {train_class} selected ✓", "OK")
    except PWTimeout:
        log(f"Class {train_class} button not found — click manually!", "WARN")

    # Click BOOK NOW
    try:
        book_btn = page.locator("button.btnDefault:has-text('Book Now'), button:has-text('Book Now')").first
        await book_btn.click(timeout=8000)
        log("BOOK NOW clicked ✓", "OK")
    except PWTimeout:
        log("BOOK NOW not found — click it manually!", "WARN")

    await page.wait_for_timeout(1500)


# ═══════════════════════════════════════════════════════════════
#  STEP 4 — FILL PASSENGER DETAILS
# ═══════════════════════════════════════════════════════════════
GENDER_MAP = {"Male": "M", "Female": "F", "Transgender": "T"}

BERTH_MAP = {
    "Lower":       "LB",
    "Middle":      "MB",
    "Upper":       "UB",
    "Side Lower":  "SL",
    "Side Upper":  "SU",
    "No Preference": "NO",
}

async def fill_passenger_details(page):
    log("Waiting for passenger form...")
    await page.wait_for_selector("app-passenger-details, .passenger-form", timeout=20000)
    log("Passenger form loaded — filling details...", "OK")

    await page.wait_for_timeout(500)

    for i, pax in enumerate(PAXLIST):
        log(f"  Filling passenger {i+1}: {pax['name']}")

        # Name
        try:
            name_inputs = page.locator("input[placeholder='Passenger Name'], input[formcontrolname='passengerName']")
            await name_inputs.nth(i).fill(pax["name"])
            await page.wait_for_timeout(200)
        except Exception as e:
            log(f"  Name field error: {e}", "WARN")

        # Age
        try:
            age_inputs = page.locator("input[placeholder='Age'], input[formcontrolname='passengerAge']")
            await age_inputs.nth(i).fill(str(pax["age"]))
            await page.wait_for_timeout(200)
        except Exception as e:
            log(f"  Age field error: {e}", "WARN")

        # Gender
        try:
            gender_val = GENDER_MAP.get(pax["gender"], "M")
            gender_selects = page.locator("select[formcontrolname='passengerGender'], p-dropdown[formcontrolname='passengerGender']")
            await gender_selects.nth(i).select_option(gender_val)
            await page.wait_for_timeout(200)
        except Exception as e:
            log(f"  Gender field error: {e}", "WARN")

        # Berth preference
        try:
            berth_val = BERTH_MAP.get(pax["berth"], "NO")
            berth_selects = page.locator("select[formcontrolname='passengerBerthChoice'], p-dropdown[formcontrolname='passengerBerthChoice']")
            await berth_selects.nth(i).select_option(berth_val)
            await page.wait_for_timeout(200)
        except Exception as e:
            log(f"  Berth field error: {e}", "WARN")

    # Mobile number
    try:
        mobile_input = page.locator("input[formcontrolname='alternateNo'], input[placeholder*='Mobile']").first
        await mobile_input.fill(CONTACT["mobile"])
        await page.wait_for_timeout(200)
    except Exception as e:
        log(f"  Mobile field error: {e}", "WARN")

    log("All passenger details filled ✓", "OK")


# ═══════════════════════════════════════════════════════════════
#  STEP 5 — BOOKING CAPTCHA (manual pause)
# ═══════════════════════════════════════════════════════════════
async def handle_booking_captcha(page):
    print("\n" + "="*60)
    print("  ✋ BOOKING CAPTCHA — solve it in the browser window")
    print("  → Fill the captcha on screen")
    print("  → Then press ENTER in this terminal")
    print("="*60 + "\n")
    input()

    # Click CONTINUE / NEXT after captcha
    try:
        await page.click(
            "button:has-text('Continue'), button:has-text('Next'), button.btn-primary",
            timeout=5000
        )
        log("Continued past captcha ✓", "OK")
    except PWTimeout:
        log("Continue button not found — click manually", "WARN")

    await page.wait_for_timeout(1500)


# ═══════════════════════════════════════════════════════════════
#  STEP 6 — PAYMENT
# ═══════════════════════════════════════════════════════════════
async def handle_payment(page):
    log("Waiting for payment page...")
    await page.wait_for_timeout(2000)

    if not PAYMENT["auto_select"]:
        print("\n" + "="*60)
        print("  💳 PAYMENT PAGE — complete payment manually")
        print("  → Select your payment method")
        print("  → Complete OTP / UPI approval on your phone")
        print("  → Bot will detect success automatically")
        print("="*60 + "\n")

        # Wait for booking confirmation page
        try:
            await page.wait_for_url("**/booking-history*", timeout=300000)
            log("🎉 TICKET BOOKED SUCCESSFULLY!", "OK")
        except PWTimeout:
            log("Confirmation page timeout — check browser for status", "WARN")
        return

    # Auto-select payment (optional)
    method = PAYMENT["method"]
    log(f"Auto-selecting payment method: {method}")

    try:
        if method == "UPI":
            await page.click("label:has-text('UPI'), input[value='UPI']", timeout=5000)
            await page.wait_for_timeout(500)
            upi_input = page.locator("input[placeholder*='UPI'], input[formcontrolname='vpa']").first
            await upi_input.fill(PAYMENT["upi_id"])
            await page.wait_for_timeout(300)
            await page.click("button:has-text('Verify'), button:has-text('Pay')", timeout=5000)

        elif method == "CARD":
            await page.click("label:has-text('Debit/Credit Card'), label:has-text('Card')", timeout=5000)

        elif method == "NB":
            await page.click("label:has-text('Net Banking'), label:has-text('Internet Banking')", timeout=5000)

    except PWTimeout:
        log("Payment auto-select failed — complete manually", "WARN")

    print("\n" + "="*60)
    print("  📱 COMPLETE OTP / UPI APPROVAL on your phone")
    print("  → Bot will wait up to 5 minutes for confirmation")
    print("="*60 + "\n")

    try:
        await page.wait_for_url("**/booking-history*", timeout=300000)
        log("🎉 TICKET BOOKED SUCCESSFULLY!", "OK")
    except PWTimeout:
        log("Confirmation timeout — check browser for booking status", "WARN")


# ═══════════════════════════════════════════════════════════════
#  STEP 7 — SAVE CONFIRMATION
# ═══════════════════════════════════════════════════════════════
async def save_confirmation(page):
    try:
        await page.wait_for_selector("app-print-ticket, .pnr-details, .booking-success", timeout=15000)
        pnr_el = page.locator(".pnr-number, span:has-text('PNR')").first
        pnr = await pnr_el.inner_text()
        log(f"PNR: {pnr}", "OK")

        # Screenshot of confirmation
        ts = datetime.datetime.now(IST).strftime("%Y%m%d_%H%M%S")
        screenshot_path = Path(__file__).parent / f"booking_confirmation_{ts}.png"
        await page.screenshot(path=str(screenshot_path), full_page=True)
        log(f"Confirmation screenshot saved: {screenshot_path}", "OK")

    except Exception as e:
        log(f"Could not save confirmation: {e}", "WARN")


# ═══════════════════════════════════════════════════════════════
#  MAIN ORCHESTRATOR
# ═══════════════════════════════════════════════════════════════
async def main():
    print("""
╔══════════════════════════════════════════════════════════╗
║        IRCTC TATKAL BOT  —  Playwright Edition          ║
╠══════════════════════════════════════════════════════════╣
║  Journey : {from_} → {to_}                              
║  Train   : {train}  |  Class : {cls}  |  Quota : {quota}
║  Date    : {date}                                        
║  Pax     : {pax_count} passenger(s)                     
╚══════════════════════════════════════════════════════════╝
""".format(
        from_     = JOURNEY["from_station"],
        to_       = JOURNEY["to_station"],
        train     = JOURNEY["train_number"],
        cls       = JOURNEY["class"],
        quota     = JOURNEY["quota"],
        date      = JOURNEY["travel_date"],
        pax_count = len(PAXLIST),
    ))

    async with async_playwright() as pw:
        browser, ctx, page = await setup_browser(pw)

        try:
            # ── Phase 1: Login BEFORE tatkal opens ──────────────
            await login(page)

            # ── Phase 2: Pre-fill search form ───────────────────
            await fill_search_form(page)

            # ── Phase 3: WAIT FOR TATKAL TIME ───────────────────
            await wait_until_tatkal()

            # ── Phase 4: Submit search at exact open time ───────
            await submit_search_and_select_train(page)

            # ── Phase 5: Fill passenger details ─────────────────
            await fill_passenger_details(page)

            # ── Phase 6: Manual captcha pause ───────────────────
            await handle_booking_captcha(page)

            # ── Phase 7: Payment ─────────────────────────────────
            await handle_payment(page)

            # ── Phase 8: Save confirmation ───────────────────────
            await save_confirmation(page)

        except KeyboardInterrupt:
            log("Bot interrupted by user.", "WARN")

        except Exception as e:
            log(f"Unexpected error: {e}", "ERR")
            import traceback
            traceback.print_exc()
            print("\n⚠️  Browser is still open — you can complete booking manually!")
            input("Press ENTER to close browser...")

        finally:
            await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
