"""
app.py — VTOP Assistant Web App (Fixed)
Key fix: start_login was timing out because Playwright operations
block Flask response. Fixed with proper error handling + timeouts.
"""

import os
import json
import base64
from flask import Flask, request, jsonify

BASE_DIR  = os.path.dirname(os.path.abspath(__file__))
HTML_FILE = os.path.join(BASE_DIR, "templates", "index.html")

app = Flask(__name__)
app.secret_key = "vtop_secret_key_2024"

VTOP_LOGIN = "https://vtop.vitbhopal.ac.in/vtop/login"
CREDS_FILE = os.path.join(BASE_DIR, "vtop_credentials.json")

# Single global session
_vtop_session = None


def get_session():
    global _vtop_session
    if _vtop_session is None or _vtop_session.page is None:
        print("🌐 Creating new browser session...")
        _vtop_session = VtopSession()
        _vtop_session.start()
    return _vtop_session


# ── Credentials ───────────────────────────────────────────────────────────────

def save_credentials(reg_no, password):
    with open(CREDS_FILE, "w") as f:
        json.dump({"reg_no": reg_no, "password": password}, f)
    print(f"💾 Credentials saved for {reg_no}")


def load_credentials():
    if os.path.exists(CREDS_FILE):
        with open(CREDS_FILE) as f:
            return json.load(f)
    return {}


# ── VtopSession ───────────────────────────────────────────────────────────────

class VtopSession:
    def __init__(self):
        self.pw        = None
        self.browser   = None
        self.page      = None
        self.logged_in = False

    def start(self):
        from playwright.sync_api import sync_playwright
        print("🚀 Starting Playwright...")
        self.pw      = sync_playwright().start()
        self.browser = self.pw.chromium.launch(
            headless=False,
            slow_mo=50,
            args=["--disable-blink-features=AutomationControlled"]
        )
        ctx       = self.browser.new_context(viewport={"width": 1440, "height": 900})
        self.page = ctx.new_page()
        print("✅ Browser ready")

    def stop(self):
        global _vtop_session
        print("🔒 Stopping browser...")
        try:
            if self.browser: self.browser.close()
            if self.pw:      self.pw.stop()
        except Exception as e:
            print(f"⚠️  Stop error: {e}")
        self.page = self.browser = self.pw = None
        self.logged_in = False
        _vtop_session  = None

    def screenshot_b64(self):
        try:
            return base64.b64encode(self.page.screenshot()).decode()
        except Exception as e:
            print(f"⚠️  Screenshot error: {e}")
            return ""

    def element_b64(self, selector):
        try:
            return base64.b64encode(
                self.page.locator(selector).first.screenshot()
            ).decode()
        except Exception as e:
            print(f"⚠️  Element screenshot error ({selector}): {e}")
            return self.screenshot_b64()


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    with open(HTML_FILE, "r") as f:
        return f.read()


@app.route("/api/get_credentials")
def api_get_credentials():
    creds = load_credentials()
    return jsonify({"reg_no": creds.get("reg_no", ""), "ok": True})


@app.route("/api/ping")
def api_ping():
    print("✅ /api/ping hit")
    return jsonify({"ok": True, "message": "Flask is connected!"})


@app.route("/test")
def test():
    return "Flask is working!", 200


@app.route("/api/credentials", methods=["POST"])
def api_save_creds():
    data   = request.json
    reg_no = data.get("reg_no", "").strip().upper()
    pwd    = data.get("password", "").strip()
    if not reg_no or not pwd:
        return jsonify({"ok": False, "error": "Missing credentials"})
    save_credentials(reg_no, pwd)
    return jsonify({"ok": True})


@app.route("/api/start_login", methods=["POST"])
def api_start_login():
    from playwright.sync_api import TimeoutError as PWTimeout

    print("\n" + "="*40)
    print("📥 /api/start_login called")

    creds = load_credentials()
    if not creds:
        print("❌ No credentials found")
        return jsonify({"ok": False, "error": "No credentials saved."})

    print(f"👤 Logging in as: {creds['reg_no']}")

    try:
        # Step 1: Start browser
        print("Step 1: Getting browser session...")
        s = get_session()
        print("Step 1: ✅ Browser session ready")

        # Step 2: Go to login page
        print("Step 2: Opening VTOP login page...")
        s.page.goto(VTOP_LOGIN, timeout=30000)
        s.page.wait_for_load_state("domcontentloaded")
        s.page.wait_for_timeout(2000)
        print(f"Step 2: ✅ Page loaded — URL: {s.page.url}")

        # Step 3: Click Student
        print("Step 3: Clicking Student link...")
        s.page.get_by_role("link", name="Student").click()
        s.page.wait_for_load_state("domcontentloaded")
        s.page.wait_for_timeout(2000)
        print("Step 3: ✅ Clicked Student")

        # Step 4: Wait for captcha
        captcha_sel = "img.form-control.img-fluid.bg-light.border-0"
        print("Step 4: Waiting for captcha image...")

        captcha_found = False
        for attempt in range(8):
            try:
                s.page.wait_for_selector(captcha_sel, timeout=3000)
                captcha_found = True
                print(f"Step 4: ✅ Captcha found (attempt {attempt+1})")
                break
            except PWTimeout:
                print(f"Step 4: Captcha not visible, reloading (attempt {attempt+1})...")
                s.page.goto(VTOP_LOGIN, timeout=20000)
                s.page.wait_for_load_state("domcontentloaded")
                s.page.wait_for_timeout(1500)
                try:
                    s.page.get_by_role("link", name="Student").click()
                    s.page.wait_for_load_state("domcontentloaded")
                    s.page.wait_for_timeout(1500)
                except Exception as e:
                    print(f"   Re-click Student failed: {e}")

        if not captcha_found:
            print("❌ Captcha never appeared")
            return jsonify({"ok": False, "error": "Captcha not loading. Check internet."})

        # Step 5: Fill username + password
        print("Step 5: Filling credentials...")
        s.page.fill('input[name="username"]', creds["reg_no"])
        s.page.fill('input[name="password"]', creds["password"])
        print("Step 5: ✅ Credentials filled")

        # Step 6: Get captcha image
        print("Step 6: Taking captcha screenshot...")
        captcha_b64 = s.element_b64(captcha_sel)
        print(f"Step 6: ✅ Captcha image size: {len(captcha_b64)} chars")

        print("✅ start_login complete — returning captcha to UI")
        return jsonify({"ok": True, "captcha_image": captcha_b64})

    except Exception as e:
        print(f"❌ start_login EXCEPTION: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"ok": False, "error": f"{type(e).__name__}: {str(e)}"})


@app.route("/api/submit_captcha", methods=["POST"])
def api_submit_captcha():
    from playwright.sync_api import TimeoutError as PWTimeout

    print("\n📥 /api/submit_captcha called")
    captcha_text = request.json.get("captcha", "").strip()
    print(f"   Captcha entered: '{captcha_text}'")

    if not captcha_text:
        return jsonify({"ok": False, "error": "Please enter the captcha"})

    try:
        s     = get_session()
        creds = load_credentials()

        print("Typing captcha...")
        # Correct selector: input#captchaStr (outside captchaBlock, in div.mb-3)
        s.page.fill("input#captchaStr", "")
        s.page.type("input#captchaStr", captcha_text, delay=60)

        print("Clicking Submit...")
        s.page.click("button#submitBtn")
        s.page.wait_for_load_state("domcontentloaded")
        s.page.wait_for_timeout(3000)

        url  = s.page.url.lower()
        html = s.page.content().lower()
        print(f"After submit — URL: {url[:80]}")

        # Failed
        if any(x in html for x in ["invalid captcha", "invalid password",
                                     "incorrect", "spring_security_last_exception"]):
            print("❌ Login failed — wrong captcha/password")
            try:
                s.page.click("button#button-addon2", timeout=2000)
                s.page.wait_for_timeout(1200)
            except Exception:
                pass
            captcha_b64 = s.element_b64("img.form-control.img-fluid.bg-light.border-0")
            return jsonify({
                "ok": False, "retry": True,
                "captcha_image": captcha_b64,
                "error": "Wrong captcha or password. Try again."
            })

        # Success
        if "login" not in url:
            s.logged_in = True
            print(f"✅ Login SUCCESS as {creds.get('reg_no')}")
            return jsonify({
                "ok": True,
                "message": f"Logged in as {creds.get('reg_no', '')}! What would you like to check?"
            })

        print("❌ Login failed — still on login page")
        return jsonify({"ok": False, "error": "Login failed. Check your credentials."})

    except Exception as e:
        print(f"❌ submit_captcha EXCEPTION: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"ok": False, "error": str(e)})


@app.route("/api/command", methods=["POST"])
def api_command():
    cmd = request.json.get("command", "").strip().lower()
    print(f"\n📥 /api/command: '{cmd}'")

    try:
        s = get_session()
        if not s.logged_in:
            return jsonify({"ok": False, "error": "Not logged in. Please login first."})

        if any(x in cmd for x in ["attendance", "present", "absent"]):
            return jsonify(fetch_attendance(s))
        elif any(x in cmd for x in ["mark", "grade", "score", "result", "cgpa", "gpa", "test"]):
            return jsonify(fetch_marks(s))
        elif any(x in cmd for x in ["timetable", "time table", "class", "classes"]):
            return jsonify(fetch_timetable(s))
        elif any(x in cmd for x in ["profile", "my info", "student info", "about me"]):
            return jsonify(fetch_profile(s))
        elif any(x in cmd for x in ["exam", "examination"]):
            return jsonify(fetch_exam_schedule(s))
        elif any(x in cmd for x in ["fee", "fees", "payment", "dues"]):
            return jsonify(fetch_fees(s))
        elif any(x in cmd for x in ["course", "registration", "register"]):
            return jsonify(fetch_course_registration(s))
        elif any(x in cmd for x in ["logout", "log out", "sign out"]):
            s.stop()
            return jsonify({"ok": True, "message": "Logged out successfully."})
        else:
            return jsonify({"ok": True, "message": (
                "I can help you with:\n"
                "• **check attendance**\n• **check marks**\n• **show timetable**\n"
                "• **my profile**\n• **exam schedule**\n• **check fees**\n• **course registration**"
            )})

    except Exception as e:
        print(f"❌ command error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"ok": False, "error": str(e)})


# ── VTOP Helpers ──────────────────────────────────────────────────────────────

def nav_to(s, menu, submenu):
    print(f"🧭 Navigating: {menu} → {submenu}")
    try:
        s.page.locator(f"text={menu}").first.click(timeout=5000)
        s.page.wait_for_timeout(1200)
        s.page.locator(f"text={submenu}").first.click(timeout=5000)
        s.page.wait_for_timeout(3000)
        print(f"✅ Navigated to {submenu}")
        return True
    except Exception as e:
        print(f"⚠️  nav_to failed: {e}")
        return False


def extract_tables(s):
    try:
        tables = s.page.locator("table").all()
        if not tables:
            try:
                text = s.page.locator("#content, .container-fluid, main").first.inner_text()
                return text[:4000].strip()
            except Exception:
                return "No data found."

        result = ""
        for table in tables[:6]:
            try:
                for row in table.locator("tr").all():
                    cells = []
                    for c in row.locator("th, td").all():
                        try:
                            t = c.inner_text().strip().replace("\n", " ")
                            if t:
                                cells.append(t)
                        except Exception:
                            pass
                    if cells:
                        result += " | ".join(cells) + "\n"
                result += "\n"
            except Exception:
                continue
        return result.strip() or "No table data found."
    except Exception as e:
        return f"Error: {e}"


def fetch_attendance(s):
    nav_to(s, "Academics", "Attendance")
    try:
        dd = s.page.locator("select#semesterSubId").first
        if dd.is_visible(timeout=2000):
            opts = dd.locator("option").all()
            if opts: dd.select_option(index=len(opts)-1)
            s.page.wait_for_timeout(2500)
    except Exception:
        pass
    return {"ok": True, "type": "Attendance", "data": extract_tables(s), "screenshot": s.screenshot_b64()}


def fetch_marks(s):
    nav_to(s, "Academics", "Test Performance")
    try:
        dd = s.page.locator("select[id*='sem' i]").first
        if dd.is_visible(timeout=2000):
            opts = dd.locator("option").all()
            if opts: dd.select_option(index=len(opts)-1)
            s.page.wait_for_timeout(2500)
    except Exception:
        pass
    return {"ok": True, "type": "Marks & Grades", "data": extract_tables(s), "screenshot": s.screenshot_b64()}


def fetch_timetable(s):
    nav_to(s, "Academics", "Time Table")
    return {"ok": True, "type": "Timetable", "data": extract_tables(s), "screenshot": s.screenshot_b64()}


def fetch_profile(s):
    nav_to(s, "My Profile", "My Profile")
    return {"ok": True, "type": "Student Profile", "data": extract_tables(s), "screenshot": s.screenshot_b64()}


def fetch_exam_schedule(s):
    nav_to(s, "Examination", "Exam Schedule")
    return {"ok": True, "type": "Exam Schedule", "data": extract_tables(s), "screenshot": s.screenshot_b64()}


def fetch_fees(s):
    nav_to(s, "Fees", "Fee Details")
    return {"ok": True, "type": "Fee Details", "data": extract_tables(s), "screenshot": s.screenshot_b64()}


def fetch_course_registration(s):
    nav_to(s, "Academics", "Course Registration")
    return {"ok": True, "type": "Course Registration", "data": extract_tables(s), "screenshot": s.screenshot_b64()}


if __name__ == "__main__":
    import webbrowser, threading
    print("🚀 VTOP Assistant → http://127.0.0.1:5000")
    threading.Timer(1.5, lambda: webbrowser.open("http://127.0.0.1:5000")).start()
    app.run(debug=True, port=5000, use_reloader=False, threaded=False)