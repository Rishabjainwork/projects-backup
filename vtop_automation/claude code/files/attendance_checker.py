"""
attendance_checker.py — Attendance Checker
Assumes login is already handled by vtop_login.py.
This file ONLY does: navigate → select semester → screenshot → extract via Moondream.
"""

import os
from datetime import datetime
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

from config import Config
from ollama_vision import OllamaVision
from screenshot_manager import ScreenshotManager
from output_manager import OutputManager
from vtop_login import VtopLogin


def log(icon, msg):
    print(f"  {icon}  {msg}", flush=True)

def step(n, total, msg):
    print(f"\n{'─'*50}", flush=True)
    print(f"  STEP {n}/{total}  {msg}", flush=True)
    print(f"{'─'*50}", flush=True)

def _ts():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


class AttendanceChecker:

    TOTAL_STEPS = 5

    def __init__(self, config: Config):
        self.config  = config
        self.page    = None
        self.browser = None
        self.pw      = None
        self.vision  = OllamaVision(config.ollama_base_url, config.ollama_model)
        self.shots   = ScreenshotManager(config.screenshot_dir)
        self.output  = OutputManager(config.output_dir, config.output_mode)

    def _start_browser(self):
        log("🌐", "Starting Playwright Chromium...")
        self.pw      = sync_playwright().start()
        self.browser = self.pw.chromium.launch(
            headless=self.config.headless,
            slow_mo=100,
            args=["--disable-blink-features=AutomationControlled"]
        )
        context = self.browser.new_context(
            viewport={"width": 1440, "height": 900},
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        )
        self.page = context.new_page()
        self.page.on("load", lambda: log("🌐", f"Loaded → {self.page.url[:80]}"))
        log("✅", "Browser ready")

    def _stop_browser(self):
        try:
            if self.browser: self.browser.close()
            if self.pw:      self.pw.stop()
            log("🔒", "Browser closed")
        except Exception:
            pass

    def _shot(self, name: str) -> str:
        path = os.path.join(self.config.screenshot_dir, f"{name}_{_ts()}.png")
        try:
            self.page.screenshot(path=path, full_page=True)
            log("📸", f"Screenshot → {os.path.basename(path)}")
        except Exception as e:
            log("⚠️ ", f"Screenshot failed: {e}")
        return path

    def _do_login(self) -> bool:
        step(1, self.TOTAL_STEPS, "Logging into VTOP")
        login_handler = VtopLogin(
            page           = self.page,
            reg_no         = self.config.reg_no,
            password       = self.config.password,
            vision         = self.vision,
            screenshot_dir = self.config.screenshot_dir
        )
        return login_handler.login()

    def _navigate_to_attendance(self):
        step(2, self.TOTAL_STEPS, "Navigating → Academics → Attendance")
        self.page.wait_for_timeout(2000)
        self._shot("nav_01_dashboard")

        acad_selectors = [
            "text=Academics",
            "a:has-text('Academics')",
            "li:has-text('Academics')",
            "span:has-text('Academics')",
        ]
        clicked_acad = False
        for sel in acad_selectors:
            try:
                self.page.locator(sel).first.click(timeout=5000)
                self.page.wait_for_timeout(1500)
                log("✅", "Clicked Academics")
                clicked_acad = True
                break
            except Exception:
                continue

        if not clicked_acad:
            log("⚠️ ", "Could not find Academics — dumping sidebar:")
            self._dump_links()
            self._shot("nav_error_no_academics")

        att_selectors = [
            "text=Attendance",
            "a:has-text('Attendance')",
            "li:has-text('Attendance')",
            "span:has-text('Attendance')",
        ]
        for sel in att_selectors:
            try:
                self.page.locator(sel).first.click(timeout=5000)
                self.page.wait_for_timeout(2500)
                log("✅", "Clicked Attendance")
                self._shot("nav_02_attendance_page")
                return
            except Exception:
                continue

        self._shot("nav_error_no_attendance")
        raise RuntimeError(
            "Could not find Attendance link. "
            "Check screenshot nav_error_no_attendance."
        )

    def _select_semester(self):
        step(3, self.TOTAL_STEPS, "Selecting semester")
        self.page.wait_for_timeout(1500)

        dropdown_selectors = [
            "select#semesterSubId",
            "select[name*='semester' i]",
            "select[id*='semester' i]",
            "select[id*='sem' i]",
        ]
        dropdown = None
        for sel in dropdown_selectors:
            try:
                loc = self.page.locator(sel).first
                if loc.is_visible(timeout=3000):
                    dropdown = loc
                    log("✅", "Found semester dropdown")
                    break
            except Exception:
                continue

        if not dropdown:
            log("⚠️ ", "No semester dropdown — using current page data")
            return

        options      = dropdown.locator("option").all()
        option_texts = []
        for o in options:
            try:
                option_texts.append(o.text_content().strip())
            except Exception:
                pass
        log("📋", f"Semesters available: {option_texts}")

        if self.config.semester:
            try:
                dropdown.select_option(label=self.config.semester)
                log("✅", f"Selected: {self.config.semester}")
            except Exception:
                log("⚠️ ", f"'{self.config.semester}' not found — selecting latest")
                dropdown.select_option(index=len(options) - 1)
        else:
            dropdown.select_option(index=len(options) - 1)
            log("✅", f"Selected latest: {option_texts[-1] if option_texts else 'last'}")

        self.page.wait_for_timeout(2000)

        for sel in ["button:has-text('Go')", "button:has-text('Submit')",
                    "button:has-text('Search')", "input[type='submit']"]:
            try:
                btn = self.page.locator(sel).first
                if btn.is_visible(timeout=2000):
                    btn.click()
                    self.page.wait_for_timeout(3000)
                    log("✅", "Clicked Go/Submit")
                    break
            except Exception:
                continue

        self._shot("nav_03_semester_selected")

    def _capture_attendance(self) -> str:
        step(4, self.TOTAL_STEPS, "Capturing attendance + reading with Moondream")
        self.page.wait_for_timeout(2000)
        self.page.evaluate("window.scrollTo(0, 0)")
        self.page.wait_for_timeout(500)

        main_shot = self._shot("attendance_01_main")
        all_shots = [main_shot]

        page_h = self.page.evaluate("document.body.scrollHeight")
        view_h = self.page.evaluate("window.innerHeight")

        if page_h > view_h * 1.5:
            log("📜", "Long page — capturing scroll sections too")
            for i, frac in enumerate([0.4, 0.75, 1.0]):
                self.page.evaluate(f"window.scrollTo(0, {int(page_h * frac)})")
                self.page.wait_for_timeout(600)
                all_shots.append(self._shot(f"attendance_0{i+2}_scroll"))

        log("🤖", f"Sending {min(len(all_shots), 3)} screenshot(s) to Moondream...")
        extracted = ""
        for shot in all_shots[:3]:
            if shot and os.path.exists(shot):
                log("📤", f"Analyzing → {os.path.basename(shot)}")
                data = self.vision.extract_attendance_data(shot)
                if data:
                    extracted += data + "\n"
                    log("✅", f"Got {len(data)} chars from Moondream")

        if not extracted.strip():
            log("⚠️ ", "Moondream returned nothing — trying general extraction")
            extracted = self.vision.extract_text_from_screenshot(
                main_shot, "student attendance records table"
            )

        return extracted

    def _save_output(self, attendance_data: str, duration: int):
        step(5, self.TOTAL_STEPS, "Saving output")
        self.output.save_attendance(
            reg_no           = self.config.reg_no,
            semester         = self.config.semester or "Latest",
            attendance_data  = attendance_data,
            run_time         = datetime.now(),
            duration_seconds = duration,
            screenshots      = self.shots.list_screenshots()
        )

    def run(self):
        start = datetime.now()
        print(f"\n{'='*50}")
        print(f"  🚀  VTOP Attendance Check Started")
        print(f"  🕐  {start.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'='*50}\n")

        try:
            self._start_browser()

            logged_in = self._do_login()
            if not logged_in:
                log("❌", "Login failed. Check the screenshots/ folder.")
                log("💡", "Possible causes: wrong password, Moondream misread captcha")
                return

            self._navigate_to_attendance()
            self._select_semester()
            attendance_data = self._capture_attendance()
            duration = int((datetime.now() - start).total_seconds())
            self._save_output(attendance_data, duration)

            print(f"\n{'='*50}")
            print(f"  ✅  DONE in {duration}s — check outputs/ for your report")
            print(f"{'='*50}\n")

        except Exception as e:
            log("❌", f"Unexpected error: {e}")
            if self.page:
                self._shot("error_unexpected")
            raise

        finally:
            self._stop_browser()
            self.shots.cleanup_old_screenshots(keep_last=30)

    def _dump_links(self):
        try:
            elems = self.page.locator("a, li, span, button").all()
            for e in elems[:30]:
                txt = e.text_content().strip()
                if txt:
                    log("   →", txt[:80])
        except Exception:
            pass