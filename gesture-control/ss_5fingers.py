import cv2
import mediapipe as mp
import pyautogui
from datetime import datetime
import time

# -------- Screenshot Function --------
def take_screenshot():
    now = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    filename = f"screenshot_{now}.png"
    pyautogui.screenshot().save(filename)
    print("Screenshot saved:", filename)

# -------- MediaPipe Setup --------
mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils

hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=1,
    min_detection_confidence=0.7,
    min_tracking_confidence=0.7
)

cap = cv2.VideoCapture(0)

last_screenshot_time = 0  # Prevent spamming screenshots

while True:
    success, img = cap.read()
    if not success:
        break

    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    results = hands.process(img_rgb)

    finger_count = 0

    if results.multi_hand_landmarks:
        for hand_landmarks in results.multi_hand_landmarks:

            mp_draw.draw_landmarks(
                img,
                hand_landmarks,
                mp_hands.HAND_CONNECTIONS
            )

            landmarks = hand_landmarks.landmark
            tip_ids = [4, 8, 12, 16, 20]

            # Thumb
            if landmarks[tip_ids[0]].x < landmarks[tip_ids[0] - 1].x:
                finger_count += 1

            # Other fingers
            for id in range(1, 5):
                if landmarks[tip_ids[id]].y < landmarks[tip_ids[id] - 2].y:
                    finger_count += 1

    # If 5 fingers detected → Take screenshot
    current_time = time.time()
    if finger_count == 5 and current_time - last_screenshot_time > 3:
        take_screenshot()
        last_screenshot_time = current_time

    cv2.putText(
        img,
        f'Fingers: {finger_count}',
        (50, 100),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.5,
        (0, 255, 0),
        3
    )

    cv2.imshow("Gesture Screenshot Control", img)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()