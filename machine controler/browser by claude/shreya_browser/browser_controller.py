from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time

class BrowserController:
    def __init__(self, port=9222):
        self.driver = None
        self.port = port

    def connect(self):
        chrome_options = Options()
        chrome_options.add_experimental_option(
            "debuggerAddress", f"127.0.0.1:{self.port}"
        )
        self.driver = webdriver.Chrome(options=chrome_options)
        print(f"✅ Connected to Shreya: {self.driver.title}")

    def disconnect(self):
        # Never call driver.quit() — it would close Shreya!
        self.driver = None

    def navigate(self, url: str):
        self.driver.get(url)
        self._wait_for_load()

    def click(self, by: By, selector: str, timeout=10):
        el = WebDriverWait(self.driver, timeout).until(
            EC.element_to_be_clickable((by, selector))
        )
        el.click()

    def type_text(self, by: By, selector: str, text: str, press_enter=False):
        el = WebDriverWait(self.driver, 10).until(
            EC.presence_of_element_located((by, selector))
        )
        el.clear()
        el.send_keys(text)
        if press_enter:
            el.send_keys(Keys.RETURN)

    def extract_text(self) -> str:
        return self.driver.find_element(By.TAG_NAME, "body").text[:3000]

    def current_url(self) -> str:
        return self.driver.current_url

    def current_title(self) -> str:
        return self.driver.title

    def _wait_for_load(self, timeout=10):
        WebDriverWait(self.driver, timeout).until(
            lambda d: d.execute_script("return document.readyState") == "complete"
        )