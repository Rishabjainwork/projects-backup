from playwright.sync_api import sync_playwright

PROJECTS_URL = "https://srip.iitgn.ac.in/portal/projects-newpage/"

def get_first_project_description(row_index):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()

        page.goto(PROJECTS_URL)
        page.wait_for_load_state("networkidle")

        # Wait for table to load
        page.wait_for_selector("table#DataTables_Table_0")

        # Get first row description
        description = page.locator(
            "table#DataTables_Table_0 tbody tr"
        ).nth(row_index).locator(
            'td[data-column-index="2"] div'
        ).inner_text()

        print("Extracted Description:\n")
        print(description)

        browser.close()

        return description


if __name__ == "__main__":
    get_first_project_description(9)  # Change the index to get different rows (0-based index)