import requests
import time
import os
from dotenv import load_dotenv
#from playwright.sync_api import sync_playwright
import google.generativeai as genai
#from bs4 import BeautifulSoup

load_dotenv()

VTOP_LOGIN = "https://vtop.vitbhopal.ac.in/vtop/login"

USERNAME = os.getenv("VTOP_USERNAME")
PASSWORD = os.getenv("VTOP_PASSWORD")
#GEMINI_API_KEY = configuration.
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel("gemini-3-flash-preview")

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

    print(" Captcha did not load after retries.")
    return False

#getting captcha text using gemini
def get_captcha_text(path="captcha_screenshot/captcha.png"):
    with open(path, "rb") as f:
        image_data = f.read()

    # response = model.generate_content(
    #     input=[{"type": "image", "image": {"data": image_data}},
    #            "Extract the text from this captcha image and return only the text without any additional information."],
    # )
    response = requests.post(
        "http://localhost:11434/api/generate",
        json={
            "model": "llama3:8b",
            "prompt": [{"type": "image", "image": {"data": image_data}},
                    "Extract the text from this captcha image and return only the text without any additional information."],
            "stream": False
        }    )

    captcha_text = response.text.strip()
    print(f"Extracted Captcha Text: {captcha_text}")
    return captcha_text


def login_vtop():
    os.makedirs("captcha_screenshot", exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)  # open browser
        page = browser.new_page()
        
        page.goto(VTOP_LOGIN)
        page.wait_for_timeout(2000)  # Wait for the page to load completely
        page.get_by_role("link", name="Student").click()
        # Fill login form
        page.wait_for_timeout(1000)  # Wait for the login form to appear
        
        wait_for_captcha(page)  # Ensure captcha is loaded before proceeding
        page.wait_for_timeout(1000)  # Wait a bit after captcha is loaded
        page.fill('input[name="username"]', USERNAME)
        page.fill('input[name="password"]', PASSWORD)
        
        page.wait_for_selector("img.form-control.img-fluid.bg-light.border-0")
        captcha = page.locator("img.form-control.img-fluid.bg-light.border-0")
        
        captcha.screenshot(path="captcha_screenshot/captcha.png")
        captcha_text = get_captcha_text("captcha_screenshot/captcha.png")
        page.fill('input[name="captcha"]', captcha_text)


        # Submit
        page.click('button[type="submit"]')

        # Wait for navigation after login
        page.wait_for_load_state("networkidle")

        # Now you're logged in
        print("Logged in successfully 🙂")

        # Keep open
        page.wait_for_timeout(100000)

if __name__ == "__main__":
    login_vtop()