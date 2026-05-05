import time
import pyautogui
import base64
import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


def screenshot():
    path = "screen.png"
    img = pyautogui.screenshot()
    img.save(path)
    return path

img = screenshot()
print("Saved at:", img, "Exists:", os.path.exists(img))

def ask_llm(instruction, image_path):
    if not os.path.exists(image_path):
        print("Image not found:", image_path)
        return "DONE"
    with open(image_path, "rb") as f:
        img_bytes = f.read()

    response = client.models.generate_content(
        model="gemini-2.5-flash-lite",
        contents=[
            types.Content(
                role="user",
                parts=[
                    types.Part.from_text(
                        text=f"""
You are a computer control agent.

Goal: {instruction}

Look at the screen and decide the NEXT best action.
using a macbook air M2 13 inch.

Allowed actions:
- CLICK x y
- TYPE text
- PRESS key
- DONE

Respond in ONE line only.
"""
                    ),
                    types.Part.from_bytes(
                        data=img_bytes,
                        mime_type="image/png"
                    )
                ],
            )
        ],
    )

    return response.text.strip()


def execute(action):
    print("Action:", action)

    try:
        if action.startswith("CLICK"):
            _, x, y = action.split()
            x, y = int(x), int(y)

            pyautogui.moveTo(x+1, y, duration=0.5)
            pyautogui.click()

        elif action.startswith("TYPE"):
            text = action.replace("TYPE", "").strip()
            pyautogui.write(text, interval=0.05)

        elif action.startswith("PRESS"):
            key = action.replace("PRESS", "").strip()
            pyautogui.press(key)

        elif action.startswith("DONE"):
            return True

    except Exception as e:
        print("Error:", e)

    return False


# MAIN LOOP
instruction = input("What task? ")

for step in range(15):  # safety limit
    time.sleep(4)

    img = screenshot()
    print("Screenshot taken:", img)
    action = ask_llm(instruction, img)

    done = execute(action)

    if done:
        print("Task completed")
        break