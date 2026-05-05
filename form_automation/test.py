from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    # Setting headless=False forces the visible window to open
    browser = p.chromium.launch(headless=False) 
    
    page = browser.new_page()
    page.goto("https://github.com")
    
    # You will actually see the browser navigate to GitHub before it closes
    print("Page title:", page.title())
    page.wait_for_timeout(300000)  # Wait for 3 seconds to see the page before closing
    