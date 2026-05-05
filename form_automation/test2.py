import os 
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
import google.generativeai as genai

load_dotenv() 

# 🔐 Put your real API key here
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

model = genai.GenerativeModel("gemini-3-flash-preview")

PROJECTS_URL = "https://srip.iitgn.ac.in/portal/projects-newpage/"

def get_first_project_description(row_index):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()

        page.goto(PROJECTS_URL)
        page.wait_for_load_state("networkidle")

        page.wait_for_selector("table#DataTables_Table_0")

        description = page.locator(
            "table#DataTables_Table_0 tbody tr"
        ).nth(row_index).locator(
            'td[data-column-index="2"] div'
        ).inner_text()

        browser.close()
        return description


def generate_sop(description):
    prompt = f"""
    Write a strong and professional Statement of Purpose
    for applying to this internship:

    {description}

    Keep it under 500 words. my name is Rishab Jain, I am a 1st year undergraduate student at vit Bhopal, phone-7015691261, email- rishab.25bce10989@vitbhopal.ac.in. 
    """

    response = model.generate_content(prompt)
    return response.text


if __name__ == "__main__":
    description = get_first_project_description(1)

    print("\nGenerating SOP...\n")

    sop = generate_sop(description)

    print("Generated SOP:\n")
    print(sop)