"""
vtop_login.py — VTOP Login Handler

Part 1: Open login page → click Student → wait until captcha visible
Part 2: Screenshot captcha → EasyOCR → fill form → submit → verify
"""

import os
from datetime import datetime
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError

from ollama_vision import OllamaVision
from captcha_solver import CaptchaSolver


def log(icon, msg):
    print(f"  {icon}  {msg}", flush=True)

def step(n, total, msg):
    print(f"\n{'─'*50}", flush=True)
    print(f"  STEP {n}/{total}  {msg}", flush=True)
    print(f"{'─'*50}", flush=True)

def _ts():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


VTOP_LOGIN      = "https://vtop.vitbhopal.ac.in/vtop/login"
CAPTCHA_IMG     = "img.form-control.img-fluid.bg-light.border-0"
CAPTCHA_INPUT   = "div#captchaBlock input"
CAPTCHA_REFRESH = "button#button-addon2"
USERNAME_INPUT  = 'input[name="username"]'
PASSWORD_INPUT  = 'input[name="password"]'
SUBMIT_BTN      = "button#submitBtn"


class VtopLogin:

    def __init__(self, page: Page, reg_no: str, password: str,
                 vision: OllamaVision, screenshot_dir: str):
        self.page           = page
        self.reg_no         = reg_no
        self.password       = password
        self.vision         = vision          # still used for attendance reading
        self.captcha        = CaptchaSolver() # EasyOCR for captcha only
        self.screenshot_dir = screenshot_dir
        os.makedirs(screenshot_dir, exist_ok=True)

    # ── Public entry point ───────────────────────────────────────────────────

    def login(self) -> bool:
        step(1, 3, "Opening VTOP + clicking Student + waiting for captcha")
        ready = self._open_and_get_to_captcha()
        if not ready:
            log("❌", "Could not reach captcha page.")
            return False

        step(2, 3, "Solving captcha + submitting login")
        success = self._fill_and_submit()

        if success:
            step(3, 3, "Login verified ✅")
        else:
            log("❌", "Login failed after all attempts.")
        return success

    # ────────────────────────────────────────────────────────────────────────
    # PART 1 — Open page, click Student, wait for captcha
    # ────────────────────────────────────────────────────────────────────────

    def _open_and_get_to_captcha(self, max_retries: int = 10) -> bool:
        log("🔗", f"Opening {VTOP_LOGIN}")
        self.page.goto(VTOP_LOGIN)
        self.page.wait_for_load_state("networkidle")
        log("✅", "Login page loaded")

        log("🖱️ ", "Clicking Student link...")
        try:
            self.page.get_by_role("link", name="Student").click()
            self.page.wait_for_load_state("networkidle")
            log("✅", "Clicked Student")
        except Exception as e:
            log("⚠️ ", f"Could not click Student: {e}")
            self._shot("error_no_student_link")

        # Check captcha — reload login URL only if not visible
        for attempt in range(1, max_retries + 1):
            log("🔍", f"Checking captcha visibility (attempt {attempt}/{max_retries})...")
            try:
                self.page.wait_for_selector(CAPTCHA_IMG, timeout=3000)
                log("✅", "Captcha image visible! Proceeding...")
                self._shot("login_captcha_visible")
                return True   # ← stop here, no more reloads
            except PlaywrightTimeoutError:
                log("🔄", "Captcha not visible — reloading login page only...")
                self._shot(f"captcha_missing_{attempt}")
                self.page.goto(VTOP_LOGIN)
                self.page.wait_for_load_state("networkidle")
                try:
                    self.page.get_by_role("link", name="Student").click()
                    self.page.wait_for_load_state("networkidle")
                except Exception:
                    pass

        log("❌", "Captcha never appeared.")
        self._shot("error_captcha_never_appeared")
        return False

    # ────────────────────────────────────────────────────────────────────────
    # PART 2 — Fill form + EasyOCR captcha + submit
    # ────────────────────────────────────────────────────────────────────────

    def _fill_and_submit(self, max_attempts: int = 8) -> bool:
        # Fill credentials once — they stay between captcha retries
        self.page.fill(USERNAME_INPUT, self.reg_no)
        log("✅", f"Entered username: {self.reg_no}")
        self.page.fill(PASSWORD_INPUT, self.password)
        log("✅", "Entered password ✓")
        self._shot("login_credentials_filled")

        for attempt in range(1, max_attempts + 1):
            log("🔄", f"Captcha attempt {attempt}/{max_attempts}")

            # Make sure captcha is still on screen
            try:
                self.page.wait_for_selector(CAPTCHA_IMG, timeout=3000)
            except PlaywrightTimeoutError:
                log("🔄", "Captcha disappeared — reopening...")
                self._open_and_get_to_captcha()
                self.page.fill(USERNAME_INPUT, self.reg_no)
                self.page.fill(PASSWORD_INPUT, self.password)

            # Screenshot just the captcha image element
            captcha_path = self._screenshot_captcha(attempt)
            if not captcha_path:
                log("⚠️ ", "Could not capture captcha — refreshing...")
                self._refresh_captcha()
                continue

            # ── EasyOCR solves the captcha ────────────────────────────────
            captcha_text = self.captcha.solve(captcha_path)

            # Manual fallback if EasyOCR failed or result looks wrong
            if not captcha_text or len(captcha_text) < 3:
                log("⚠️ ", f"EasyOCR result looks wrong: '{captcha_text}'")
                log("👀", "Check the browser window and type captcha manually:")
                captcha_text = input("  👉 Enter captcha: ").strip()

            if not captcha_text:
                log("⚠️ ", "No captcha text — refreshing and retrying")
                self._refresh_captcha()
                continue

            # Enter captcha text
            self.page.fill(CAPTCHA_INPUT, "")
            self.page.type(CAPTCHA_INPUT, captcha_text, delay=60)
            log("✅", f"Entered captcha: '{captcha_text}'")

            # Click Submit
            try:
                self.page.click(SUBMIT_BTN)
                log("✅", "Clicked Submit (button#submitBtn)")
            except Exception as e:
                log("⚠️ ", f"Submit failed: {e} — pressing Enter")
                self.page.keyboard.press("Enter")

            self.page.wait_for_load_state("networkidle")
            self.page.wait_for_timeout(2000)
            self._shot(f"after_submit_{attempt}")

            if self._is_logged_in():
                log("✅", "LOGIN SUCCESSFUL! 🎉")
                self._shot("login_success")
                return True

            log("❌", f"Attempt {attempt} failed — wrong captcha, refreshing...")
            self._refresh_captcha()
            self.page.fill(CAPTCHA_INPUT, "")
            self.page.wait_for_timeout(1200)

        return False

    # ── Helpers ──────────────────────────────────────────────────────────────

    def _screenshot_captcha(self, attempt: int) -> str:
        try:
            img  = self.page.locator(CAPTCHA_IMG)
            path = os.path.join(self.screenshot_dir,
                                f"captcha_only_{attempt}_{_ts()}.png")
            img.screenshot(path=path)
            log("📷", f"Captcha screenshot → {os.path.basename(path)}")
            return path
        except Exception as e:
            log("⚠️ ", f"Could not screenshot captcha: {e} — using full page")
            return self._shot(f"captcha_fullpage_{attempt}")

    def _refresh_captcha(self):
        try:
            self.page.click(CAPTCHA_REFRESH, timeout=2000)
            self.page.wait_for_timeout(1000)
            log("🔄", "Refreshed captcha (button#button-addon2)")
        except Exception:
            log("⚠️ ", "Could not click captcha refresh button")

    def _is_logged_in(self) -> bool:
        url  = self.page.url.lower()
        html = self.page.content().lower()
        if any(x in html for x in ["invalid captcha", "invalid password",
                                     "incorrect", "spring_security_last_exception"]):
            return False
        if "login" in url:
            return False
        return any(x in url or x in html for x in [
            "dashboard", "home", "content", "logout",
            "vtop/content", self.reg_no.lower()
        ])

    def _shot(self, name: str) -> str:
        path = os.path.join(self.screenshot_dir, f"{name}_{_ts()}.png")
        try:
            self.page.screenshot(path=path, full_page=True)
            log("📸", f"Screenshot → {os.path.basename(path)}")
        except Exception as e:
            log("⚠️ ", f"Screenshot failed: {e}")
        return path