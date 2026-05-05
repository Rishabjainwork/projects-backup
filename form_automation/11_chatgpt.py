import time
import random
import os
from playwright.sync_api import sync_playwright
from dotenv import load_dotenv
from google import genai

# ==============================
# 🔐 Gemini Setup (NEW SDK)
# ==============================

# IMPORTANT: Set this in your terminal first:
# export GEMINI_API_KEY="your_new_key"
load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# ==============================
# 📁 Folders
# ==============================

os.makedirs("screenshots", exist_ok=True)
os.makedirs("sops", exist_ok=True)

PROJECTS_URL = "https://srip.iitgn.ac.in/portal/projects-newpage/"
APPLY_URL = "https://srip.iitgn.ac.in/portal/apply-now/"


# ==============================
# ✍️ SOP Generator (Updated)
# ==============================

def generate_sop(description):
    prompt = f"""
You are writing a genuine Statement of Purpose for an undergraduate student applying to a research internship.

Internship Description:
{description}

The student:
- Has strong knowledge of Data Structures and Algorithms
- Is comfortable with C++ and Python
- Has built a Python automation project
- Is highly motivated to learn and contribute

Instructions:
- Write in layman terms
- First person
- Natural tone
- Under 400 words
- No personal identifiers
- Avoid generic phrases

Write the SOP.
"""

    try:
        response = client.models.generate_content(
            model="gemini-1.5-flash",
            contents=prompt
        )
        return response.text
    except Exception as e:
        print("Gemini Error:", e)
        return None


# ==============================
# 🚀 Automation
# ==============================

def run_automation():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        # STEP 1: Scrape Projects
        print("Scraping projects...")
        page.goto(PROJECTS_URL)
        page.wait_for_selector("table#DataTables_Table_0")

        page.select_option(
            'select[name="DataTables_Table_0_length"]',
            value='-1'
        )

        page.wait_for_timeout(2000)

        rows = page.locator("table#DataTables_Table_0 tbody tr")

        internships = []

        for i in range(rows.count()):
            row = rows.nth(i)
            internships.append({
                "description": row.locator(
                    'td[data-column-index="2"] div'
                ).inner_text(),
                "faculty": row.locator(
                    'td[data-column-index="3"]'
                ).inner_text().strip(),
                "project_code": row.locator(
                    'td[data-column-index="0"]'
                ).inner_text().strip()
            })

        # Apply to limited slice (safer)
        for idx, internship in enumerate(internships[98:105], start=98):
            print(f"\n--- Processing {internship['project_code']} ---")

            sop = generate_sop(internship["description"])

            if not sop:
                print("Skipping due to SOP failure.")
                continue

            with open(f"sops/sop_{idx}.txt", "w", encoding="utf-8") as f:
                f.write(sop)

            # STEP 2: Fill Form
            page.goto(APPLY_URL)
            page.wait_for_selector('#input_36_24_1', timeout=15000)

            page.select_option('#input_36_24_1', label=internship["faculty"])
            page.wait_for_function(
                "() => document.querySelector('#input_36_24_2')?.options.length > 1"
            )

            page.select_option('#input_36_24_2', label=internship["project_code"])
            page.wait_for_function(
                "() => document.querySelector('#input_36_24_3')?.options.length > 1"
            )

            page.select_option('#input_36_24_3', index=1)

            # Personal Details
            page.fill('#input_36_4', 'Rishab Jain')
            page.fill('#input_36_5', '7015691261')
            page.fill('#input_36_45', 'INDIAN')
            page.fill('#input_36_11', '7015691261')
            page.fill('#input_36_8', 'rishabjain1006@gmail.com')
            page.fill('#input_36_3', 'Tohana')
            page.fill('#input_36_12', 'B.tech')
            page.fill('#input_36_13', 'Computer Science')
            page.fill('#input_36_14', 'VIT Bhopal')
            page.fill('#input_36_21', '2025')
            page.check('#choice_36_17_1')
            page.fill('#input_36_20', '9')
            page.fill('#input_36_15_3', 'kotrikalan village')
            page.fill('#input_36_15_4', 'Madhya pradesh')
            page.fill('#input_36_7', 'rishab.25bce10989@vitbhopal.ac.in')
            page.fill('#input_36_7_2', 'rishab.25bce10989@vitbhopal.ac.in')
            page.select_option('#input_36_15_6', value='India')
            page.fill('#input_36_10', '09-12-2006')

            page.fill('#input_36_23', sop)

            page.screenshot(path=f"screenshots/form_{idx}.png")
            print("Form filled.")

            # Submit
            submit_button = page.locator('#gform_submit_button_36')
            submit_button.click()

            page.wait_for_timeout(3000)
            time.sleep(random.randint(3, 6))

        browser.close()


if __name__ == "__main__":
    run_automation()