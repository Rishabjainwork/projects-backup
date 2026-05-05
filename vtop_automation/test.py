import os
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

VTOP_LOGIN = "https://vtop.vitbhopal.ac.in/vtop/login"

YOUR_USERNAME = os.getenv("VTOP_USERNAME")
YOUR_PASSWORD = os.getenv("VTOP_PASSWORD")


def wait_for_captcha(page, max_retries=5):
    for attempt in range(max_retries):
        try:
            print(f"Attempt {attempt + 1} to find captcha...")

            page.wait_for_selector(
                "img.form-control.img-fluid.bg-light.border-0",
                timeout=3000
            )

            print("✅ Captcha found!")
            return True

        except PlaywrightTimeoutError:
            print("Captcha not found. Reloading page...")
            page.reload()
            page.wait_for_load_state("networkidle")

    print("❌ Failed to detect captcha after retries.")
    return False


def login_and_continue():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        print("Opening VTOP login page...")
        page.goto(VTOP_LOGIN)

        # Click Student
        page.get_by_role("link", name="Student").click()

        # Wait for captcha
        if not wait_for_captcha(page):
            print("Captcha not detected. Exiting.")
            browser.close()
            return

        # Fill credentials
        page.fill('input[name="username"]', YOUR_USERNAME)
        page.fill('input[name="password"]', YOUR_PASSWORD)

        print("👉 Please enter CAPTCHA manually in the browser.")
        input("Press ENTER here after submitting login...")

        # Wait for login to finish
        page.wait_for_load_state("networkidle")

        print("✅ Logged in successfully!")

        # Example automation step
        page.screenshot(path="after_login.png")
        print("Screenshot saved: after_login.png")

        page.wait_for_timeout(5000)

        browser.close()


if __name__ == "__main__":
    login_and_continue()