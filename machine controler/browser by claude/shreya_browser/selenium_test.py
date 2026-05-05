from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
import time

def test_shreya_selenium():
    print("🔌 Connecting to Shreya via Selenium on port 9222...")
    
    # 1. Point Selenium to the exact port Shreya is broadcasting on
    chrome_options = Options()
    chrome_options.add_experimental_option("debuggerAddress", "127.0.0.1:9222")
    
    # 2. Attach to the running PyQt5 browser (No fatal context errors!)
    driver = webdriver.Chrome(options=chrome_options)
    
    print(f"✅ Connected! Current page: {driver.title}")
    print("🤖 Taking control...")
    
    # 3. Navigate to YouTube
    driver.get("https://www.youtube.com")
    time.sleep(3) # Wait for YouTube's heavy framework to load
    
    # 4. Find the search box by its HTML 'name' attribute, type, and hit Enter
    search_box = driver.find_element(By.NAME, "search_query")
    search_box.send_keys("latest technology news")
    search_box.send_keys(Keys.RETURN)

    print("🎉 Task complete! Disconnecting.")
    # Notice we do NOT run driver.quit(), because that would close your actual Shreya app!

if __name__ == "__main__":
    test_shreya_selenium()