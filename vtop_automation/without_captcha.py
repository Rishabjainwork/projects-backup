from playwright.sync_api import sync_playwright

VTOP_LOGIN = "https://vtop.vitbhopal.ac.in/vtop/login"

YOUR_USERNAME = os.getenv("VTOP_USERNAME")
YOUR_PASSWORD = os.getenv("VTOP_PASSWORD")

def wait_for_captcha(page, max_retries=5):
    for attempt in range(max_retries):
        try:
            print(f" Attempt {attempt + 1} to find captcha...")

            page.wait_for_selector(
                "img.form-control.img-fluid.bg-light.border-0",
                timeout=3000
            )

            print("✅ Captcha found!")
            return True

        except TimeoutError:
            print(" Captcha not found. Reloading...")
            page.reload()
            page.wait_for_load_state("networkidle")

def login_and_continue():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        page.goto(VTOP_LOGIN)

        # Click Student properly
        page.get_by_role("link", name="Student").click()
        
        wait_for_captcha(page)  # Ensure captcha is loaded before proceeding

        # Fill username & password
        page.fill('input[name="username"]', YOUR_USERNAME)
        page.fill('input[name="password"]', YOUR_PASSWORD)

        print("👉 Please enter CAPTCHA manually in the browser.")
        input("Press ENTER here after you submit login...")

        # Now wait for successful navigation
        page.wait_for_load_state("networkidle")

        print("✅ Logged in. Continuing automation...")

        # Now automate post-login tasks
        # Example:
        page.screenshot(path="after_login.png")

        page.wait_for_timeout(5000)

if __name__ == "__main__":
    login_and_continue()