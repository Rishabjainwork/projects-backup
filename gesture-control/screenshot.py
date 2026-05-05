import pyautogui
import time

# Wait 3 seconds so you can prepare screen
print("Taking screenshot in 3 seconds...")
time.sleep(3)

# Take screenshot
screenshot = pyautogui.screenshot()

# Save file
filename = "screenshot.png"
screenshot.save(filename)

print("Screenshot saved as", filename)