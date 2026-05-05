import random
import os 
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
import google.generativeai as genai

# Create screenshots directory if it doesn't exist
os.makedirs("screenshots", exist_ok=True)

#loading environment variables from .env file
load_dotenv()

#gemini api key configuration
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel("gemini-3-flash-preview")

PROJECTS_URL = "https://srip.iitgn.ac.in/portal/projects-newpage/"
APPLY_URL = "https://srip.iitgn.ac.in/portal/apply-now/"

#this is a fake SOP generator function that return a dummy SOP for testing purposes. replace it with actual function that call gemini api to generate SOP based on project description.
# def generate_sop(description):

#     return "This is a fake SOP generated for testing purposes. The project description is: " + description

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
    - Write in first person.
    - Keep the tone natural, thoughtful, and specific.
    - Avoid generic phrases like "I am passionate about".
    - Explain why this particular internship matches the student's interests.
    - Mention relevant skills only where they logically connect to the project.
    - Keep it under 400 words.
    - Do not include phone number, email, or personal identifiers.
    - Make the writing flow naturally with varied sentence lengths.

    Write the SOP.
    """
    response = model.generate_content(prompt)
    return response.text


with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    for row_index in range(8,10):
        
        print(f"Processing row {row_index}")
        page = browser.new_page()

        # --- STEP 1: Extract Project Data ---
        page.goto(PROJECTS_URL)
        page.wait_for_selector("table#DataTables_Table_0")

        # Scroll table to force rendering
        page.evaluate("""
        const table = document.querySelector('#DataTables_Table_0');
        table.parentElement.scrollTop = table.parentElement.scrollHeight;
        """)

        page.wait_for_timeout(1000)

        row = page.locator("table#DataTables_Table_0 tbody tr").nth(row_index)
     
        description = row.locator('td[data-column-index="2"] div').inner_text() 
        faculty = row.locator('td[data-column-index="3"]').inner_text().strip()
        project_code = row.locator('td[data-column-index="0"]').inner_text().strip()

        print("Generating SOP...")
        sop = generate_sop(description)

        # --- STEP 2: Open Apply Page ---
        page.goto(APPLY_URL)
        page.wait_for_load_state("networkidle")
    
        print("Current URL:", page.url)
        # --- STEP 3: Select Faculty ---
        page.wait_for_selector('#input_36_24_1',timeout=1000)
        page.select_option('#input_36_24_1', label=faculty)
    
        # Wait until project dropdown becomes enabled
        # Wait until project code dropdown has more than 1 option
    
        page.wait_for_function("""
        () => {
        const select = document.querySelector('#input_36_24_2');
        return select && select.options.length > 1;
        }
        """)

        # --- STEP 4: Select Project Code ---
        page.select_option('#input_36_24_2', label=project_code)

        print("Faculty and project selected successfully.")

   
    
        # Wait until project title dropdown is populated
        page.wait_for_function("""
        () => {
        const select = document.querySelector('#input_36_24_3');
        return select && select.options.length > 1;
        }
        """)
 
        page.select_option('#input_36_24_3', index=1)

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
        # page.locator('#input_36_23').click()
        # page.keyboard.type(sop, delay=1)
    
        # STOP HERE for now (no submission yet)
        page.wait_for_timeout(100)
        
        
        # Take a screenshot before submission
        page.screenshot(path=f"screenshots/form_{row_index}.png")
        page.click('#gform_submit_button_36')
        
        # Wait for confirmation message or page navigation
        page.wait_for_selector('.gform_confirmation_message', timeout=10000)
         
        page.wait_for_timeout(random.randint(2000, 5000))
        page.close()
       
        
        print ('done for row index:---->', row_index)
        print("Automation complete.")

       