"""
╔══════════════════════════════════════════════════════╗
║          SHREYA BROWSER  —  by Rishabh Jain          ║
║     AI-powered browser that works on your command    ║
╚══════════════════════════════════════════════════════╝

Layer 1: UI          — tabs, toolbar, bookmarks, history
Layer 2: AI Agent    — voice, intent, planner, executor
Layer 3: Control     — JS injection, page manipulation
"""

import sys
import os
import json
import base64
import sqlite3
import threading
import traceback
import urllib.request
import urllib.parse
from datetime import datetime
from pathlib import Path
from database import Database
from browser_controller import BrowserController

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QPushButton, QTabWidget, QStatusBar,
    QDialog, QListWidget, QListWidgetItem, QLabel,
    QShortcut, QSplitter, QTextEdit, QMessageBox, QFrame,
    QProgressBar, QComboBox, QCheckBox
)
from PyQt5.QtWebEngineWidgets import QWebEngineView, QWebEngineSettings
from PyQt5.QtCore import QUrl, Qt, pyqtSignal, QObject, QTimer, QThread
from PyQt5.QtGui import QKeySequence, QFont, QTextCursor, QPixmap, QImage

#for voice recognition
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

# ── Global exception hook (prevents silent crashes) ───
def exception_hook(exctype, value, tb):
    traceback.print_exception(exctype, value, tb)
sys.excepthook = exception_hook

# ═══════════════════════════════════════════════════════
#  CONFIG  —  persists API key & settings to disk
# ═══════════════════════════════════════════════════════
class Config:
    PATH = Path.home() / ".shreya_config.json"

    DEFAULTS = {
        "gemini_api_key": "",
        "dark_mode": False,
        "home_url": "https://www.google.com",
        "voice_enabled": True,
        "analytics_opt_in": False,
        "browser_name": "Shreya",
        "version": "1.0.0",
    }

    def __init__(self):
        self.data = dict(self.DEFAULTS)
        self.load()

    def load(self):
        try:
            if self.PATH.exists():
                saved = json.loads(self.PATH.read_text())
                self.data.update(saved)
        except Exception:
            pass

    def save(self):
        try:
            self.PATH.write_text(json.dumps(self.data, indent=2))
        except Exception:
            pass

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        self.data[key] = value
        self.save()


# ═══════════════════════════════════════════════════════
#  DATABASE  —  history, bookmarks, agent task log
# ═══════════════════════════════════════════════════════


# ═══════════════════════════════════════════════════════
#  SIGNALS  —  thread-safe UI communication
# ═══════════════════════════════════════════════════════
class ShreyaSignals(QObject):
    # AI chat
    response_ready   = pyqtSignal(str)
    error_occurred   = pyqtSignal(str)
    thinking_start   = pyqtSignal(str)   # message to show
    thinking_stop    = pyqtSignal()

    # Agent (Layer 2)
    agent_step       = pyqtSignal(str)   # step description
    agent_done       = pyqtSignal(str)   # final result
    agent_error      = pyqtSignal(str)

    # Voice
    voice_text       = pyqtSignal(str)   # recognized speech
    voice_listening  = pyqtSignal(bool)  # listening state

    # Browser actions
    navigate_to      = pyqtSignal(str)   # URL to navigate
    inject_js        = pyqtSignal(str)   # JS to run on page
    page_content     = pyqtSignal(str)   # extracted page text


# ═══════════════════════════════════════════════════════
#  GEMINI CLIENT  —  handles all Gemini API calls
# ═══════════════════════════════════════════════════════
class GeminiClient:
    BASE = "https://generativelanguage.googleapis.com/v1beta/models"
    TEXT_MODEL   = "gemini-3.1-flash-lite-preview"   # text-only model
    VISION_MODEL = "gemini-3.1-flash-lite-preview"   # supports vision too

    def __init__(self, api_key: str):
        self.api_key = api_key

    def _post(self, model: str, payload: dict) -> dict:
        url = f"{self.BASE}/{model}:generateContent?key={self.api_key}"
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url, data=data,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))

    def chat(self, messages: list, system: str = "") -> str:
        """Multi-turn text conversation."""
        contents = []
        if system:
            contents.append({
                "role": "user",
                "parts": [{"text": f"[System]: {system}"}]
            })
            contents.append({
                "role": "model",
                "parts": [{"text": "Understood. I will follow these instructions."}]
            })
        for m in messages:
            role = "user" if m["role"] == "user" else "model"
            contents.append({"role": role, "parts": [{"text": m["content"]}]})

        resp = self._post(self.TEXT_MODEL, {
            "contents": contents,
            "generationConfig": {"maxOutputTokens": 2048, "temperature": 0.7}
        })
        return resp["candidates"][0]["content"]["parts"][0]["text"]

    def vision(self, prompt: str, image_b64: str,
               image_type: str = "image/png") -> str:
        """Send screenshot + prompt to Gemini Vision."""
        resp = self._post(self.VISION_MODEL, {
            "contents": [{
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": image_type, "data": image_b64}}
                ]
            }],
            "generationConfig": {"maxOutputTokens": 1024, "temperature": 0.2}
        })
        return resp["candidates"][0]["content"]["parts"][0]["text"]

    def classify_intent(self, user_input: str, page_url: str,
                        page_title: str) -> dict:
        """
        Classify whether the user wants to CHAT or EXECUTE an action.
        Returns: {"type": "chat|action", "action": "...", "target": "..."}
        """
        prompt = f"""
You are an intent classifier for an AI browser called Shreya.

User said: "{user_input}"
Current page: {page_title} ({page_url})

Classify this into exactly ONE of these types:
- "chat"     : user wants to ask a question or have a conversation
- "navigate" : user wants to go to a website or URL
- "search"   : user wants to search for something
- "click"    : user wants to click something on the current page
- "fill"     : user wants to fill a form or type something
- "extract"  : user wants to read/extract info from current page
- "scroll"   : user wants to scroll the page
- "task"     : multi-step task requiring navigation + interaction, 
           e.g. "play a video", "open and click something", 
           "search and then do something with results"

Respond ONLY with valid JSON, no explanation:
{{
  "type": "<one of the types above>",
  "target": "<what to act on, empty if chat>",
  "details": "<any extra details>"
}}
"""
        resp = self.chat([{"role": "user", "content": prompt}])
        try:
            clean = resp.strip()
            if "```" in clean:
                clean = clean.split("```")[1]
                if clean.startswith("json"):
                    clean = clean[4:]
            return json.loads(clean.strip())
        except Exception:
            return {"type": "chat", "target": "", "details": ""}

    def plan_task(self, instruction: str, page_url: str,
                  page_title: str, screenshot_b64: str) -> list:
        """
        Given a task, return a list of steps to execute.
        Each step: {"action": "...", "value": "..."}
        """
        prompt = f"""
You are an AI agent controlling a web browser called Shreya.

Task: "{instruction}"
Current URL: {page_url}
Current page title: {page_title}

Looking at the screenshot, create a step-by-step plan.

Available actions:
- navigate: go to a URL  → value: "https://..."
- click: click an element → value: "CSS selector like #id or .class or button[type=submit]"
- type: type text → value: "text to type"
- scroll: scroll down/up → value: "down" or "up"
- extract: extract page content → value: "what to extract"
- wait: wait for page load → value: "1"
- done: task complete → value: "summary of what was done"

Respond ONLY with valid JSON array, no explanation:
[
  {{"action": "navigate", "value": "https://...", "reason": "why"}},
  {{"action": "click", "value": "search button", "reason": "why"}},
  ...
  {{"action": "done", "value": "task summary", "reason": "completed"}}
]

IMPORTANT rules:
- You MUST complete the FULL task end to end, not just part of it.
- "Play a video" means: navigate + search + wait + click the video. All 4 steps.
- "Search and open" means: navigate + type + press enter + wait + click result.
- Always include a "wait" step after navigate to let the page load.
- Always end with "done" summarizing what was accomplished.
- Max 10 steps.

Example for "play latest video of Triggered Insaan on youtube":
[
  {{"action": "navigate", "value": "https://www.youtube.com", "reason": "open youtube"}},
  {{"action": "wait", "value": "2", "reason": "let youtube load"}},
  {{"action": "search", "value": "Triggered Insaan latest video", "reason": "search for channel"}},
  {{"action": "wait", "value": "2", "reason": "wait for results"}},
  {{"action": "click", "value": "ytd-video-renderer a#video-title", "reason": "click first video"}},
  {{"action": "done", "value": "Opened latest Triggered Insaan video", "reason": "task complete"}}
].
"""
        resp = self.vision(prompt, screenshot_b64)
        try:
            clean = resp.strip()
            if "```" in clean:
                clean = clean.split("```")[1]
                if clean.startswith("json"):
                    clean = clean[4:]
            steps = json.loads(clean.strip())
            if not isinstance(steps, list):
                raise ValueError("Not a list")
            return steps
        except Exception:
            return [{"action": "done",
                     "value": "Could not plan task. Please try again.",
                     "reason": "planning failed"}]
            
    def plan_task_text_only(self, instruction: str) -> list:
        """Plan a task using text only (no screenshot)."""
        prompt = f"""
    You are an AI agent controlling a web browser.

    Task: "{instruction}"

    Create a step-by-step plan to complete this task FULLY end to end.

    Available actions:
    - navigate: go to a URL → value: "https://..."
    - search: type in search box and press enter → value: "search query"
    - click: click an element → value: "CSS selector like ytd-video-renderer a#video-title"
    - wait: wait for page load → value: seconds as string
    - scroll: scroll → value: "down" or "up"  
    - done: task complete → value: "summary"

    IMPORTANT: Complete the FULL task. "Play a video" = navigate + search + wait + click.

    Respond ONLY with valid JSON array:
    [
    {{"action": "navigate", "value": "https://...", "reason": "why"}},
    ...
    {{"action": "done", "value": "summary", "reason": "completed"}}
    ]
    """
        resp = self.chat([{"role": "user", "content": prompt}])
        try:
            clean = resp.strip()
            if "```" in clean:
                clean = clean.split("```")[1]
                if clean.startswith("json"):
                    clean = clean[4:]
            steps = json.loads(clean.strip())
            if not isinstance(steps, list):
                raise ValueError("Not a list")
            return steps
        except Exception:
            return [{"action": "done", "value": "Could not plan task.", "reason": "failed"}]        

    def find_element(self, description: str, screenshot_b64: str,
                     page_source: str) -> dict:
        """
        Given a description of an element, find its JS selector or coordinates.
        """
        prompt = f"""
You are controlling a browser. Find the element described below.

Element to find: "{description}"
Page HTML snippet (first 3000 chars):
{page_source[:3000]}

Respond ONLY with valid JSON:
{{
  "found": true/false,
  "js_selector": "CSS selector or null",
  "js_code": "JavaScript to interact with element",
  "description": "what you found"
}}

Examples of js_code:
- Click: "document.querySelector('.btn').click()"
- Type: "document.querySelector('#input').value = 'text'; document.querySelector('#input').dispatchEvent(new Event('input'))"
- Find button: "document.querySelector('button[type=submit]').click()"
"""
        resp = self.vision(prompt, screenshot_b64)
        try:
            clean = resp.strip()
            if "```" in clean:
                clean = clean.split("```")[1]
                if clean.startswith("json"):
                    clean = clean[4:]
            return json.loads(clean.strip())
        except Exception:
            return {"found": False, "js_selector": None,
                    "js_code": None, "description": "Could not find element"}
            


# ═══════════════════════════════════════════════════════
#  VOICE ENGINE  —  speech → text
# ═══════════════════════════════════════════════════════

class VoiceEngine(QObject):
    """Background thread for voice recognition."""

    text_recognized = pyqtSignal(str)
    listening_state = pyqtSignal(bool)
    error_signal    = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._available = False
        self._is_listening = False  
        self._check_availability()

    def _check_availability(self):
        try:
            import speech_recognition
            import pyaudio  
            self._available = True
        except ImportError:
            self._available = False

    @property
    def available(self):
        return self._available

    def listen(self):
        if not self._available:
            self.error_signal.emit(
                "Voice not available.\nInstall: pip install SpeechRecognition pyaudio"
            )
            return
            
        if self._is_listening:
            return
            
        self._is_listening = True
        thread = threading.Thread(target=self._listen_worker, daemon=True)
        thread.start()

    def _listen_worker(self):
        try:
            import speech_recognition as sr
            r = sr.Recognizer()
            with sr.Microphone() as source:
                self.listening_state.emit(True)
                r.adjust_for_ambient_noise(source, duration=0.5)
                audio = r.listen(source, timeout=8, phrase_time_limit=10)
            
            self.listening_state.emit(False) 
            text = r.recognize_google(audio)
            if text:
                self.text_recognized.emit(text)

        except sr.WaitTimeoutError:
            self.listening_state.emit(False)
        except Exception as e:
            self.listening_state.emit(False)
            self.error_signal.emit(f"Voice error: {str(e)}")
        finally:
            self._is_listening = False


# ═══════════════════════════════════════════════════════
#  AI AGENT  —  Layer 2 brain: intent → plan → execute
# ═══════════════════════════════════════════════════════
class AIAgent(QObject):
    """
    The core AI Agent (Layer 2).
    Receives instructions → classifies → plans → executes → reports.
    """
    step_update  = pyqtSignal(str)    # status update for UI
    task_done    = pyqtSignal(str)    # task completed message
    task_error   = pyqtSignal(str)    # error message
    chat_reply   = pyqtSignal(str)    # simple chat response
    do_navigate  = pyqtSignal(str)    # signal to browser to navigate
    do_js        = pyqtSignal(str)    # signal to browser to run JS
    request_screenshot = pyqtSignal() # ask browser for screenshot
    request_page_source = pyqtSignal()

    def __init__(self, gemini: GeminiClient, db: Database ,controller=None):
        super().__init__()
        self.gemini = gemini
        self.db = db
        self.controller = controller
        self.chat_history = []
        self._screenshot_b64 = ""
        self._page_source = ""
        self._page_url = ""
        self._page_title = ""

    def set_page_context(self, url: str, title: str,
                         screenshot_b64: str, page_source: str):
        self._page_url = url
        self._page_title = title
        self._screenshot_b64 = screenshot_b64
        self._page_source = page_source

    def process(self, user_input: str):
        """Main entry point — called in a background thread."""
        try:
            self.step_update.emit("🧠 Understanding your request...")

            # Step 1: Classify intent
            intent = self.gemini.classify_intent(
                user_input, self._page_url, self._page_title
            )
            intent_type = intent.get("type", "chat")

            self.step_update.emit(f"💡 Intent: {intent_type}")

            # Step 2: Route to correct handler
            # Check for multiple steps implied first, regardless of intent
            if any(word in user_input.lower() for word in ["play", "click", "open and", "search and", "find and", "go to and"]):
                self._handle_task(user_input)
            elif intent_type in ("task", "click", "fill", "scroll", "extract"):
                self._handle_task(user_input)
            elif intent_type == "navigate":
                self._handle_navigate(user_input, intent)
            elif intent_type == "search":
                self._handle_search(user_input, intent)
            else:
                self._handle_chat(user_input)
                

        except Exception as e:
            self.task_error.emit(f"❌ Error: {str(e)}")

    def _handle_chat(self, text: str):
        """Simple chat — just answer the question."""
        self.step_update.emit("💬 Thinking...")
        system = (
            f"You are Shreya, an intelligent AI browser assistant. "
            f"The user is on: {self._page_title} ({self._page_url}). "
            "Be helpful, concise, and friendly. Use emojis occasionally."
        )
        self.chat_history.append({"role": "user", "content": text})
        reply = self.gemini.chat(self.chat_history, system)
        self.chat_history.append({"role": "assistant", "content": reply})

        # Keep history manageable (last 20 messages)
        if len(self.chat_history) > 20:
            self.chat_history = self.chat_history[-20:]

        self.chat_reply.emit(reply)

    def _handle_navigate(self, text: str, intent: dict):
        """Navigate to a URL."""
        target = intent.get("target", "")
        if target and ("." in target or target.startswith("http")):
            if not target.startswith("http"):
                target = "https://" + target
            self.step_update.emit(f"🌐 Navigating to {target}...")
            self.do_navigate.emit(target)
            self.task_done.emit(f"✅ Navigated to {target}")
        else:
            # Ask Gemini to extract the URL
            prompt = f'Extract just the URL from: "{text}". Reply with ONLY the URL.'
            url = self.gemini.chat([{"role": "user", "content": prompt}]).strip()
            if "." in url and " " not in url:
                if not url.startswith(("http://", "https://")):
                    url = "https://" + url
                self.do_navigate.emit(url)
                self.task_done.emit(f"✅ Navigated to {url}")
            else:
                self._handle_search(text, intent)

    def _handle_search(self, text: str, intent: dict):
        """Search Google for something."""
        query = intent.get("target", text)
        encoded = urllib.parse.quote_plus(query)
        url = f"https://www.google.com/search?q={encoded}"
        self.step_update.emit(f"🔍 Searching for '{query}'...")
        self.do_navigate.emit(url)
        self.task_done.emit(f"✅ Searching for: {query}")

    def _handle_task(self, instruction: str):
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        from selenium.webdriver.common.keys import Keys
        import time

        if not self._screenshot_b64:
            self.task_error.emit("⚠️ No screenshot yet, proceeding without vision...")
            return

        self.step_update.emit("📋 Planning task steps...")

        if self._screenshot_b64:
            steps = self.gemini.plan_task(
                instruction, self._page_url,
                self._page_title, self._screenshot_b64
            )
        else:
            steps = self.gemini.plan_task_text_only(instruction)

        self.step_update.emit(f"✅ Plan ready — {len(steps)} steps")

        executed_steps = []
        result_summary = ""
        driver = self.controller.driver if self.controller else None
        
        local_driver_created = False
        if not driver:
            try:
                chrome_options = Options()
                chrome_options.add_experimental_option("debuggerAddress", "127.0.0.1:9222")
                driver = webdriver.Chrome(options=chrome_options)
                local_driver_created = True
            except Exception as e:
                self.step_update.emit(f"⚠️ Selenium connection failed: {str(e)}")

        try:
            for i, step in enumerate(steps):
                action = step.get("action", "done")
                value  = step.get("value", "")
                reason = step.get("reason", "")

                self.step_update.emit(f"⚡ Step {i+1}/{len(steps)}: {action} — {reason}")

                try:
                    if action == "navigate":
                        if driver:
                            driver.get(value)
                            WebDriverWait(driver, 10).until(
                                lambda d: d.execute_script("return document.readyState") == "complete"
                            )
                        else:
                            self.do_navigate.emit(value)
                        time.sleep(2)

                    elif action in ["click", "type"]:
                        try:
                            if not driver:
                                raise Exception("No valid Selenium driver connected")
                            
                            if action == "click":
                                # Tell Selenium to find a button with that text and click it
                                element = driver.find_element(By.PARTIAL_LINK_TEXT, value)
                                element.click()
                                import time; time.sleep(1)
                                
                            elif action == "type":
                                # Tell Selenium to find the active input box and type like a human
                                active_element = driver.switch_to.active_element
                                active_element.send_keys(value)
                                # Hit enter just in case it's a search bar
                                active_element.send_keys(Keys.RETURN)
                                import time; time.sleep(0.5)

                        except Exception as e:
                            self.step_update.emit(f"⚠️ Selenium struggled with {action}: {str(e)}")
                            # Fallback to your old JS method if Selenium can't find it!
                            if action == "scroll":
                                self.do_js.emit(f"window.scrollBy(0, 500)")
                            elif action == "click":
                                js_click = f"let el = document.querySelector({json.dumps(value)}); if(el) el.click(); else document.activeElement.click();"
                                self.do_js.emit(js_click)
                            else:
                                self.do_js.emit(f"document.activeElement.value = {json.dumps(value)}")
                            time.sleep(0.5)

                    elif action == "search":
                        if driver:
                            wait = WebDriverWait(driver, 10)
                            selectors = [
                                (By.CSS_SELECTOR, "input[name='search_query']"),
                                (By.CSS_SELECTOR, "input[name='q']"),
                                (By.TAG_NAME, "input"),
                            ]
                            for by, sel in selectors:
                                try:
                                    el = wait.until(EC.presence_of_element_located((by, sel)))
                                    el.clear()
                                    el.send_keys(value)
                                    el.send_keys(Keys.RETURN)
                                    break
                                except Exception:
                                    continue
                        time.sleep(2)

                    elif action == "scroll":
                        if driver:
                            amount = 500 if value.lower() == "down" else -500
                            driver.execute_script(f"window.scrollBy(0, {amount})")
                        else:
                            amount = "500" if value.lower() == "down" else "-500"
                            self.do_js.emit(f"window.scrollBy(0, {amount})")
                        time.sleep(0.5)

                    elif action == "extract":
                        if driver:
                            text = driver.find_element(By.TAG_NAME, "body").text[:3000]
                            self.chat_reply.emit(f"📄 Extracted:\n\n{text}")
                        else:
                            self.do_js.emit(f"__shreya_extract__ document.body.innerText.substring(0, 3000)")

                    elif action == "wait":
                        time.sleep(float(value) if value else 1)

                    elif action == "done":
                        result_summary = value
                        break

                except Exception as e:
                    self.step_update.emit(f"⚠️ Step failed: {str(e)}")

                executed_steps.append(step)

        finally:
            if local_driver_created and driver:
                try:
                    driver.quit()
                except Exception:
                    pass

        self.db.log_agent_task(instruction, executed_steps, result_summary or "Task completed")
        self.task_done.emit(f"✅ Done! {result_summary or 'Task completed successfully.'}")

    def clear_history(self):
        self.chat_history = []


# ═══════════════════════════════════════════════════════
#  AI AGENT PANEL  —  Layer 2 UI
# ═══════════════════════════════════════════════════════
class AIAgentPanel(QWidget):
    """
    The right-side panel.
    Contains: API setup → voice input → chat/command interface → status
    """

    send_instruction = pyqtSignal(str)   # user wants to do something

    def __init__(self, config: Config, get_browser_context, parent=None):
        super().__init__(parent)
        self.config = config
        self.get_browser_context = get_browser_context
        self.agent = None      # set after browser is ready
        self.voice = VoiceEngine()
        self._setup_signals()
        self._build_ui()
        self._load_saved_key()

    def _setup_signals(self):
        self.voice.text_recognized.connect(self._on_voice_text)
        self.voice.listening_state.connect(self._on_listening)
        self.voice.error_signal.connect(lambda e: self._show_status(e))

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # ── Header ───────────────────────────────
        header = QHBoxLayout()
        lbl = QLabel("✨ Shreya AI")
        lbl.setFont(QFont("Arial", 13, QFont.Bold))
        header.addWidget(lbl)
        header.addStretch()

        self.clear_btn = QPushButton("🗑")
        self.clear_btn.setFixedSize(28, 28)
        self.clear_btn.setToolTip("Clear chat")
        self.clear_btn.clicked.connect(self.clear_chat)

        self.page_btn = QPushButton("📄")
        self.page_btn.setFixedSize(28, 28)
        self.page_btn.setToolTip("Read current page")
        self.page_btn.clicked.connect(self._read_page)

        header.addWidget(self.clear_btn)
        header.addWidget(self.page_btn)
        layout.addLayout(header)

        # ── API Key Setup Frame ───────────────────
        self.setup_frame = QFrame()
        self.setup_frame.setFrameStyle(QFrame.StyledPanel)
        sf_layout = QVBoxLayout(self.setup_frame)
        sf_layout.setSpacing(6)

        api_lbl = QLabel("Enter your Gemini API Key:")
        api_lbl.setWordWrap(True)
        self.api_input = QLineEdit()
        self.api_input.setPlaceholderText("AIza...")
        self.api_input.setEchoMode(QLineEdit.Password)
        self.api_input.returnPressed.connect(self._save_key)

        save_btn = QPushButton("✅ Save Key & Start")
        save_btn.clicked.connect(self._save_key)

        get_key_lbl = QLabel("Get free key: aistudio.google.com")
        get_key_lbl.setStyleSheet("color: #888; font-size: 11px;")

        sf_layout.addWidget(api_lbl)
        sf_layout.addWidget(self.api_input)
        sf_layout.addWidget(save_btn)
        sf_layout.addWidget(get_key_lbl)
        layout.addWidget(self.setup_frame)

        # ── Chat Area ────────────────────────────
        self.chat_area = QTextEdit()
        self.chat_area.setReadOnly(True)
        self.chat_area.setFont(QFont("Arial", 11))
        layout.addWidget(self.chat_area, 1)

        # ── Status Bar ───────────────────────────
        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet(
            "color: #888; font-size: 11px; padding: 2px;"
        )
        self.status_lbl.setWordWrap(True)
        layout.addWidget(self.status_lbl)

        # ── Progress Bar ─────────────────────────
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)   # indeterminate
        self.progress.setFixedHeight(3)
        self.progress.hide()
        layout.addWidget(self.progress)

        # ── Quick Actions ─────────────────────────
        quick = QHBoxLayout()
        quick.setSpacing(4)
        for label, cmd in [
            ("📝 Summarize", "Summarize the current page"),
            ("🔍 Extract",   "Extract the main content from this page"),
            ("❓ Key points","What are the key points on this page?"),
        ]:
            b = QPushButton(label)
            b.setFixedHeight(26)
            b.clicked.connect(lambda _, c=cmd: self._send(c))
            quick.addWidget(b)
        layout.addLayout(quick)

        # ── Input Row ────────────────────────────
        input_row = QHBoxLayout()
        input_row.setSpacing(4)

        self.voice_btn = QPushButton("🎤")
        self.voice_btn.setFixedSize(36, 36)
        self.voice_btn.setToolTip("Voice command")
        self.voice_btn.clicked.connect(self._start_voice)
        if not self.voice.available:
            self.voice_btn.setEnabled(False)
            self.voice_btn.setToolTip(
                "pip install SpeechRecognition pyaudio"
            )

        self.input_box = QLineEdit()
        self.input_box.setPlaceholderText(
            "Ask anything or give a command..."
        )
        self.input_box.setFixedHeight(36)
        self.input_box.returnPressed.connect(self._on_send)

        self.send_btn = QPushButton("➤")
        self.send_btn.setFixedSize(36, 36)
        self.send_btn.clicked.connect(self._on_send)

        input_row.addWidget(self.voice_btn)
        input_row.addWidget(self.input_box)
        input_row.addWidget(self.send_btn)
        layout.addLayout(input_row)

        # ── Initially disable chat until key saved ──
        self._set_chat_enabled(False)
        self.chat_area.hide()
        self.status_lbl.hide()
        self.progress.hide()

    # ── Key management ───────────────────────────
    def _load_saved_key(self):
        key = self.config.get("gemini_api_key", "")
        if key and key.startswith("AIza"):
            self._init_agent(key)

    def _save_key(self):
        key = self.api_input.text().strip()
        if not key.startswith("AIza"):
            QMessageBox.warning(
                self, "Invalid Key",
                "Please enter a valid Gemini API key (starts with 'AIza')\n"
                "Get yours free at: aistudio.google.com"
            )
            return
        self.config.set("gemini_api_key", key)
        self._init_agent(key)

    def _init_agent(self, key: str):
        """Initialize the AI agent with the API key."""
        gemini = GeminiClient(key)
        
        # FIX: Use self.window() to get the main ShreyaBrowser window 
        mw = self.window()
        db = mw.db if hasattr(mw, 'db') else Database()
        controller = mw.controller if hasattr(mw, 'controller') else None
        self.agent = AIAgent(gemini, db ,controller)

        # Connect agent signals
        self.agent.step_update.connect(self._show_status)
        self.agent.chat_reply.connect(self._on_chat_reply)
        self.agent.task_done.connect(self._on_task_done)
        self.agent.task_error.connect(self._on_task_error)
        self.agent.do_navigate.connect(self._on_agent_navigate)
        self.agent.do_js.connect(self._on_agent_js)

        # Show chat UI
        self.setup_frame.hide()
        self.chat_area.show()
        self.status_lbl.show()
        self._set_chat_enabled(True)

        self._append("assistant",
            "👋 Hi! I'm Shreya, your AI browser assistant.\n\n"
            "I can:\n"
            "• 💬 Answer questions about any page\n"
            "• 🌐 Navigate to websites\n"
            "• 🤖 Automate tasks on your behalf\n"
            "• 🎤 Listen to voice commands\n\n"
            "Just tell me what you need!"
        )

    def set_agent(self, agent: AIAgent):
        """Called by main window to pass the agent reference."""
        self.agent = agent

    # ── Sending messages ─────────────────────────
    def _on_send(self):
        text = self.input_box.text().strip()
        if text:
            self.input_box.clear()
            self._send(text)

    def _send(self, text: str):
        if not self.agent:
            QMessageBox.warning(self, "No API Key",
                                "Please set your Gemini API key first.")
            return
        self._append("user", text)
        self._set_busy(True)
        self._update_agent_context()
        thread = threading.Thread(
            target=self.agent.process, args=(text,), daemon=True
        )
        thread.start()

    def _read_page(self):
        """Ask Shreya to summarize the current page."""
        self._send("Summarize the current page for me.")

    # ── Agent context update ──────────────────────
    def _update_agent_context(self):
        """Grab screenshot + page source → give to agent."""
        if not self.agent:
            return
        ctx = self.get_browser_context()
        self.agent.set_page_context(
            ctx.get("url", ""),
            ctx.get("title", ""),
            ctx.get("screenshot_b64", ""),
            ctx.get("page_source", "")
        )

    # ── Agent signal handlers ─────────────────────
    def _on_chat_reply(self, text: str):
        self._set_busy(False)
        self._append("assistant", text)

    def _on_task_done(self, text: str):
        self._set_busy(False)
        self._append("assistant", text)
        self._show_status("")

    def _on_task_error(self, text: str):
        self._set_busy(False)
        self._append("error", text)
        self._show_status("")

    def _on_agent_navigate(self, url: str):
        """Forward navigation command to main browser."""
        mw = self.window()
        if hasattr(mw, "navigate_to"):
            mw.navigate_to(url)

    def _on_agent_js(self, js: str):
        """Run JS on current tab."""
        mw = self.window()
        if hasattr(mw, "run_js"):
            mw.run_js(js)

    # ── Voice ────────────────────────────────────
    def _start_voice(self):
        self.voice.listen()

    def _on_voice_text(self, text: str):
        self.input_box.setText(text)
        self._append("user", f"🎤 {text}")
        self._send(text)

    def _on_listening(self, listening: bool):
        if listening:
            self.voice_btn.setText("🔴")
            self.voice_btn.setToolTip("Listening...")
            self._show_status("🎤 Listening...")
        else:
            self.voice_btn.setText("🎤")
            self.voice_btn.setToolTip("Voice command")
            self._show_status("")

    # ── UI helpers ───────────────────────────────
    def _append(self, role: str, text: str):
        cursor = self.chat_area.textCursor()
        cursor.movePosition(QTextCursor.End)

        if role == "user":
            bg, border, label = "#e8f0fe", "#4a90d9", "You"
        elif role == "error":
            bg, border, label = "#fdecea", "#e53935", "Error"
        else:
            bg, border, label = "#f0f7f0", "#5cb85c", "Shreya"

        cursor.insertHtml(
            f'<div style="margin:6px 0; padding:8px 12px; '
            f'background:{bg}; border-radius:10px; '
            f'border-left:3px solid {border};">'
            f'<b>{label}:</b><br>'
            f'{text.replace(chr(10), "<br>")}'
            f'</div><br>'
        )
        self.chat_area.setTextCursor(cursor)
        self.chat_area.ensureCursorVisible()

    def _show_status(self, msg: str):
        self.status_lbl.setText(msg)

    def _set_busy(self, busy: bool):
        if busy:
            self.progress.show()
            self.send_btn.setEnabled(False)
            self.input_box.setEnabled(False)
        else:
            self.progress.hide()
            self.send_btn.setEnabled(True)
            self.input_box.setEnabled(True)

    def _set_chat_enabled(self, enabled: bool):
        self.send_btn.setEnabled(enabled)
        self.input_box.setEnabled(enabled)
        self.voice_btn.setEnabled(enabled and self.voice.available)

    def clear_chat(self):
        self.chat_area.clear()
        if self.agent:
            self.agent.clear_history()
        self._append("assistant", "Chat cleared! How can I help? 😊")


# ═══════════════════════════════════════════════════════
#  HISTORY & BOOKMARKS DIALOGS
# ═══════════════════════════════════════════════════════
class HistoryDialog(QDialog):
    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("🕐 Browsing History")
        self.setMinimumSize(640, 500)
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel("History"))
        top.addStretch()
        clear = QPushButton("🗑️ Clear All")
        clear.clicked.connect(self._clear)
        top.addWidget(clear)
        layout.addLayout(top)
        self.lst = QListWidget()
        self.lst.itemDoubleClicked.connect(self._open)
        layout.addWidget(self.lst)
        self._load()

    def _load(self):
        self.lst.clear()
        for url, title, visited in self.db.get_history():
            item = QListWidgetItem(f"🕐  {title or url}   —   {visited}")
            item.setData(Qt.UserRole, url)
            self.lst.addItem(item)

    def _open(self, item):
        p = self.parent()
        if p and hasattr(p, "navigate_to"):
            p.navigate_to(item.data(Qt.UserRole))
        self.close()

    def _clear(self):
        self.db.clear_history()
        self.lst.clear()


class BookmarksDialog(QDialog):
    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("⭐ Bookmarks")
        self.setMinimumSize(640, 500)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Bookmarks"))
        self.lst = QListWidget()
        self.lst.itemDoubleClicked.connect(self._open)
        layout.addWidget(self.lst)
        rem = QPushButton("🗑️ Remove Selected")
        rem.clicked.connect(self._remove)
        layout.addWidget(rem)
        self._load()

    def _load(self):
        self.lst.clear()
        for url, title in self.db.get_bookmarks():
            item = QListWidgetItem(f"⭐  {title or url}")
            item.setData(Qt.UserRole, url)
            self.lst.addItem(item)

    def _open(self, item):
        p = self.parent()
        if p and hasattr(p, "navigate_to"):
            p.navigate_to(item.data(Qt.UserRole))
        self.close()

    def _remove(self):
        item = self.lst.currentItem()
        if item:
            self.db.remove_bookmark(item.data(Qt.UserRole))
            self._load()


# ═══════════════════════════════════════════════════════
#  BROWSER TAB
# ═══════════════════════════════════════════════════════
class BrowserTab(QWidget):
    def __init__(self, url: str = "https://www.google.com", parent=None):
        super().__init__(parent)
        self.main_window = parent
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.web = QWebEngineView()
        self.web.setUrl(QUrl(url))
        layout.addWidget(self.web)

        self.web.titleChanged.connect(self._on_title)
        self.web.urlChanged.connect(self._on_url)
        self.web.loadStarted.connect(self._on_load_start)
        self.web.loadFinished.connect(self._on_load_finish)

    def _on_title(self, title: str):
        mw = self.main_window
        if mw:
            idx = mw.tabs.indexOf(self)
            if idx >= 0:
                short = (title[:16] + "…") if len(title) > 16 else title
                mw.tabs.setTabText(idx, short)
            url = self.web.url().toString()
            if url and url != "about:blank":
                mw.db.add_history(url, title)

    def _on_url(self, url):
        mw = self.main_window
        if mw and mw.tabs.currentWidget() == self:
            mw.url_bar.setText(url.toString())

    def _on_load_start(self):
        mw = self.main_window
        if mw and mw.tabs.currentWidget() == self:
            mw.status_bar.showMessage("Loading…")

    def _on_load_finish(self, ok: bool):
        mw = self.main_window
        if mw and mw.tabs.currentWidget() == self:
            mw.status_bar.showMessage(
                "✅ Ready" if ok else "❌ Failed to load", 3000
            )

    def screenshot_b64(self) -> str:
        """Capture tab as base64 PNG for AI vision."""
        pixmap = self.web.grab()
        if pixmap.isNull():
            return ""
        img = pixmap.toImage().scaled(1280, 800)
        
        from PyQt5.QtCore import QBuffer, QIODevice
        try:
            buffer = QBuffer()
            buffer.open(QIODevice.WriteOnly)
            img.save(buffer, "PNG")
            return base64.b64encode(buffer.data().data()).decode()
        except Exception:
            return ""

    def page_source(self) -> str:
        """Get page HTML source (sync approximation)."""
        return ""   # async — handled via JS injection in main window


# ═══════════════════════════════════════════════════════
#  MAIN BROWSER WINDOW  —  Shreya Browser
# ═══════════════════════════════════════════════════════
class ShreyaBrowser(QMainWindow):
    def __init__(self):
        super().__init__()
        self.config = Config()
        self.db = Database()
        self._ai_visible = True
        self._page_source_cache = ""

        self.setWindowTitle("Shreya Browser")
        self.setGeometry(60, 60, 1440, 880)

        self._build_ui()
        self._setup_shortcuts()
        self._apply_style()
        self.controller = BrowserController()
        QTimer.singleShot(2000, self._start_controller_thread) 
        
    # connecting to Selenium can take a moment, so we do it after a short delay to let the UI load first.    
    def _start_controller_thread(self):
        thread = threading.Thread(target=self._connect_controller, daemon=True)
        thread.start()

    def _connect_controller(self):
        try:
            self.controller.connect()
            # Can't update UI directly from background thread — use a signal or print
            print("✅ Selenium connected to Shreya")
        except Exception as e:
            print(f"⚠️ Selenium not ready: {e}")
    # ── UI BUILD ──────────────────────────────────────
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Toolbar ──────────────────────────────
        toolbar = QWidget()
        toolbar.setFixedHeight(52)
        tl = QHBoxLayout(toolbar)
        tl.setContentsMargins(8, 6, 8, 6)
        tl.setSpacing(5)

        self.back_btn    = self._btn("←", "Back",       self.go_back)
        self.fwd_btn     = self._btn("→", "Forward",    self.go_forward)
        self.reload_btn  = self._btn("↺", "Reload",     self.reload_page)
        self.home_btn    = self._btn("⌂", "Home",       self.go_home)

        for b in [self.back_btn, self.fwd_btn,
                  self.reload_btn, self.home_btn]:
            tl.addWidget(b)

        self.url_bar = QLineEdit()
        self.url_bar.setPlaceholderText("🔍  Search or enter URL...")
        self.url_bar.returnPressed.connect(self.navigate)
        self.url_bar.setFixedHeight(34)
        tl.addWidget(self.url_bar)

        self.bm_btn   = self._btn("⭐", "Bookmark",         self.toggle_bookmark)
        self.tab_btn  = self._btn("＋", "New Tab",           self.add_new_tab)
        self.ai_btn   = self._btn("✨", "Toggle Shreya AI",  self.toggle_ai)
        self.dark_btn = self._btn("🌙", "Dark Mode",         self.toggle_dark)
        self.menu_btn = self._btn("☰",  "Menu",              self._show_menu)

        for b in [self.bm_btn, self.tab_btn,
                  self.ai_btn, self.dark_btn, self.menu_btn]:
            tl.addWidget(b)

        root.addWidget(toolbar)

        # ── Splitter: browser | AI panel ──────────
        self.splitter = QSplitter(Qt.Horizontal)

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.splitter.addWidget(self.tabs)

        self.ai_panel = AIAgentPanel(
            self.config, self._get_browser_context, self
        )
        self.ai_panel.setMinimumWidth(300)
        self.ai_panel.setMaximumWidth(440)
        self.splitter.addWidget(self.ai_panel)
        self.splitter.setSizes([1050, 370])

        root.addWidget(self.splitter)

        # ── Status bar ────────────────────────────
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        # ── First tab ─────────────────────────────
        self.add_new_tab(self.config.get("home_url", "https://www.google.com"))

    def _btn(self, text, tooltip, cb):
        b = QPushButton(text)
        b.setToolTip(tooltip)
        b.setFixedSize(34, 34)
        b.clicked.connect(cb)
        return b

    # ── SHORTCUTS ────────────────────────────────────
    def _setup_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+T"), self, self.add_new_tab)
        QShortcut(QKeySequence("Ctrl+W"), self, self.close_current_tab)
        QShortcut(QKeySequence("Ctrl+R"), self, self.reload_page)
        QShortcut(QKeySequence("Ctrl+H"), self, self._show_history)
        QShortcut(QKeySequence("Ctrl+B"), self, self._show_bookmarks)
        QShortcut(QKeySequence("Ctrl+I"), self, self.toggle_ai)
        QShortcut(QKeySequence("Ctrl+L"), self,
                  lambda: (self.url_bar.setFocus(),
                           self.url_bar.selectAll()))
        QShortcut(QKeySequence("Alt+Left"),  self, self.go_back)
        QShortcut(QKeySequence("Alt+Right"), self, self.go_forward)

    # ── NAVIGATION ───────────────────────────────────
    def navigate(self):
        self.navigate_to(self.url_bar.text().strip())

    def navigate_to(self, url: str):
        if not url:
            return
        if "." in url and " " not in url:
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
        else:
            url = (f"https://www.google.com/search?"
                   f"q={urllib.parse.quote_plus(url)}")
        tab = self.tabs.currentWidget()
        if tab:
            tab.web.setUrl(QUrl(url))

    def go_back(self):
        tab = self.tabs.currentWidget()
        if tab: tab.web.back()

    def go_forward(self):
        tab = self.tabs.currentWidget()
        if tab: tab.web.forward()

    def reload_page(self):
        tab = self.tabs.currentWidget()
        if tab: tab.web.reload()

    def go_home(self):
        self.navigate_to(
            self.config.get("home_url", "https://www.google.com")
        )

    # ── JS INJECTION ─────────────────────────────────
    def run_js(self, js: str, callback=None):
        """Run JavaScript on the current tab."""
        tab = self.tabs.currentWidget()
        if tab:
            if callback:
                tab.web.page().runJavaScript(js, callback)
            else:
                tab.web.page().runJavaScript(js)

    # ── BROWSER CONTEXT FOR AI ───────────────────────
    def _get_browser_context(self) -> dict:
        """
        Called by AIAgentPanel before each agent run.
        Returns: url, title, screenshot_b64, page_source
        """
        tab = self.tabs.currentWidget()
        if not tab:
            return {"url": "", "title": "",
                    "screenshot_b64": "", "page_source": ""}

        url   = tab.web.url().toString()
        title = tab.web.title()

        # Screenshot
        screenshot_b64 = ""
        try:
            pixmap = tab.web.grab()
            if not pixmap.isNull():
                import io
                byte_array = pixmap.toImage()
                # Convert to PNG bytes
                from PyQt5.QtCore import QBuffer, QIODevice
                buffer = QBuffer()
                buffer.open(QIODevice.WriteOnly)
                pixmap.save(buffer, "PNG")
                screenshot_b64 = base64.b64encode(
                    buffer.data().data()
                ).decode()
        except Exception:
            pass

        return {
            "url": url,
            "title": title,
            "screenshot_b64": screenshot_b64,
            "page_source": self._page_source_cache,
        }

    def _fetch_page_source(self):
        """Async fetch of page source into cache."""
        def _store(result):
            if result:
                self._page_source_cache = str(result)[:5000]
        self.run_js("document.documentElement.outerHTML", _store)

    # ── TABS ─────────────────────────────────────────
    def add_new_tab(self, url: str = "https://www.google.com"):
        # Catch the PyQt button signal accidentally passing 'False'
        if isinstance(url, bool):
            url = "https://www.google.com"
            
        tab = BrowserTab(url, self)
        idx = self.tabs.addTab(tab, "New Tab")
        self.tabs.setCurrentIndex(idx)
        
        # Fetch page source after load for AI context
        tab.web.loadFinished.connect(
            lambda _: self._fetch_page_source()
        )

    def close_tab(self, index: int):
        if self.tabs.count() > 1:
            self.tabs.removeTab(index)
        else:
            self.go_home()

    def close_current_tab(self):
        self.close_tab(self.tabs.currentIndex())

    def _on_tab_changed(self, index: int):
        tab = self.tabs.widget(index)
        if tab:
            self.url_bar.setText(tab.web.url().toString())
            self._fetch_page_source()

    # ── BOOKMARKS ────────────────────────────────────
    def toggle_bookmark(self):
        tab = self.tabs.currentWidget()
        if tab:
            added = self.db.add_bookmark(
                tab.web.url().toString(), tab.web.title()
            )
            msg = "⭐ Bookmarked!" if added else "🗑️ Bookmark removed"
            if not added:
                self.db.remove_bookmark(tab.web.url().toString())
            self.status_bar.showMessage(msg, 3000)

    def _show_bookmarks(self):
        BookmarksDialog(self.db, self).exec_()

    def _show_history(self):
        HistoryDialog(self.db, self).exec_()

    # ── AI PANEL ─────────────────────────────────────
    def toggle_ai(self):
        self._ai_visible = not self._ai_visible
        self.ai_panel.setVisible(self._ai_visible)
        self.ai_btn.setStyleSheet(
            "background:#7c3aed; color:white;"
            if self._ai_visible else ""
        )

    # ── MENU ─────────────────────────────────────────
    def _show_menu(self):
        from PyQt5.QtWidgets import QMenu
        menu = QMenu(self)
        menu.addAction("⭐ Bookmarks   Ctrl+B", self._show_bookmarks)
        menu.addAction("🕐 History     Ctrl+H", self._show_history)
        menu.addSeparator()
        menu.addAction("✨ Shreya AI   Ctrl+I", self.toggle_ai)
        menu.addAction("🌙 Dark Mode",           self.toggle_dark)
        menu.addSeparator()
        menu.addAction("⚙️  Change API Key",      self._change_api_key)
        menu.addAction("ℹ️  About Shreya",         self._show_about)
        menu.exec_(
            self.menu_btn.mapToGlobal(
                self.menu_btn.rect().bottomLeft()
            )
        )

    def _change_api_key(self):
        """Show API key setup again."""
        self.ai_panel.setup_frame.show()
        self.ai_panel.api_input.clear()
        self.ai_panel.api_input.setFocus()

    def _show_about(self):
        QMessageBox.information(
            self, "About Shreya Browser",
            "✨ Shreya Browser\n"
            "Built by Rishabh Jain (RJ)\n\n"
            "An AI-powered browser that works on your command.\n"
            "Named after Shreya — with ❤️\n\n"
            "Version 1.0.0\n\n"
            "Shortcuts:\n"
            "Ctrl+T   New Tab\n"
            "Ctrl+W   Close Tab\n"
            "Ctrl+L   Focus URL bar\n"
            "Ctrl+H   History\n"
            "Ctrl+B   Bookmarks\n"
            "Ctrl+I   Toggle Shreya AI\n"
            "Ctrl+R   Reload\n"
        )

    # ── DARK MODE ────────────────────────────────────
    def toggle_dark(self):
        dark = not self.config.get("dark_mode", False)
        self.config.set("dark_mode", dark)
        self._apply_style()

    def _apply_style(self):
        dark = self.config.get("dark_mode", False)
        if dark:
            self.setStyleSheet("""
                QMainWindow, QWidget {
                    background: #0f0f1a; color: #e0e0e0;
                }
                QLineEdit {
                    background: #1a1a2e; color: #e0e0e0;
                    border: 1px solid #7c3aed; border-radius: 17px;
                    padding: 0 14px; font-size: 13px;
                }
                QLineEdit:focus { border: 1.5px solid #a855f7; }
                QPushButton {
                    background: #1a1a2e; color: #e0e0e0;
                    border: 1px solid #3d3d5c; border-radius: 6px;
                    font-size: 15px;
                }
                QPushButton:hover { background: #2d2d4e; }
                QTabBar::tab {
                    background: #1a1a2e; color: #aaa;
                    padding: 6px 14px; border-radius: 4px; margin: 2px;
                }
                QTabBar::tab:selected {
                    background: #7c3aed; color: white;
                }
                QTabWidget::pane { border: none; background: #0f0f1a; }
                QTextEdit {
                    background: #1a1a2e; color: #e0e0e0;
                    border: 1px solid #3d3d5c; border-radius: 8px;
                }
                QStatusBar { background: #1a1a2e; color: #666; }
                QDialog, QListWidget {
                    background: #0f0f1a; color: #e0e0e0;
                }
                QListWidget::item:hover { background: #2d2d4e; }
                QSplitter::handle { background: #3d3d5c; width: 1px; }
                QProgressBar { background: #1a1a2e; border: none; }
                QProgressBar::chunk { background: #7c3aed; }
            """)
        else:
            self.setStyleSheet("""
                QMainWindow, QWidget { background: #fafafa; color: #1a1a1a; }
                QLineEdit {
                    background: white; color: #1a1a1a;
                    border: 1px solid #e0e0e0; border-radius: 17px;
                    padding: 0 14px; font-size: 13px;
                }
                QLineEdit:focus { border: 1.5px solid #7c3aed; }
                QPushButton {
                    background: white; color: #333;
                    border: 1px solid #e0e0e0; border-radius: 6px;
                    font-size: 15px;
                }
                QPushButton:hover { background: #f0e6ff; }
                QTabBar::tab {
                    background: #f0f0f0; color: #555;
                    padding: 6px 14px; border-radius: 4px; margin: 2px;
                }
                QTabBar::tab:selected {
                    background: white; color: #7c3aed; font-weight: bold;
                }
                QTabWidget::pane { border: none; }
                QTextEdit {
                    background: white; border: 1px solid #e0e0e0;
                    border-radius: 8px;
                }
                QStatusBar { background: #f0f0f0; color: #888; }
                QSplitter::handle { background: #e0e0e0; width: 1px; }
                QProgressBar {
                    background: #f0e6ff; border: none;
                    border-radius: 2px;
                }
                QProgressBar::chunk {
                    background: #7c3aed; border-radius: 2px;
                }
            """)


# ═══════════════════════════════════════════════════════
#  ENTRY POINT
# ═══════════════════════════════════════════════════════
if __name__ == "__main__":
    # Enable CDP debugging port for future Playwright integration
    os.environ.setdefault(
        "QTWEBENGINE_CHROMIUM_FLAGS",
        "--remote-debugging-port=9222"
    )

    app = QApplication(sys.argv)
    app.setApplicationName("Shreya Browser")
    app.setFont(QFont("Arial", 11))

    window = ShreyaBrowser()
    window.show()

    sys.exit(app.exec_())