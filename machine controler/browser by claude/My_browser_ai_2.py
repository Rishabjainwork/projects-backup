"""
╔══════════════════════════════════════════════════════╗
║          SHREYA BROWSER  —  by Rishabh Jain          ║
║     AI-powered browser that works on your command    ║
╚══════════════════════════════════════════════════════╝

Layer 1: UI       — tabs, toolbar, bookmarks, history
Layer 2: AI Agent — voice, intent, planner, executor
Layer 3: Control  — JS injection, page manipulation
"""

import sys
import os
import json
import time
import base64
import sqlite3
import threading
import traceback
import urllib.request
import urllib.parse
from datetime import datetime
from pathlib import Path

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QPushButton, QTabWidget, QStatusBar,
    QDialog, QListWidget, QListWidgetItem, QLabel,
    QShortcut, QSplitter, QTextEdit, QMessageBox, QFrame,
    QProgressBar
)
from PyQt5.QtWebEngineWidgets import QWebEngineView
from PyQt5.QtCore import (
    QUrl, Qt, pyqtSignal, QObject, QBuffer, QIODevice
)
from PyQt5.QtGui import QKeySequence, QFont, QTextCursor


# ── Global exception hook — shows errors instead of silent crash ──
def exception_hook(exctype, value, tb):
    traceback.print_exception(exctype, value, tb)
sys.excepthook = exception_hook


# ═══════════════════════════════════════════════════════════════════
#  CONFIG  —  saves API key + settings to ~/.shreya_config.json
# ═══════════════════════════════════════════════════════════════════
class Config:
    PATH = Path.home() / ".shreya_config.json"
    DEFAULTS = {
        "gemini_api_key": "",
        "dark_mode":      False,
        "home_url":       "https://www.google.com",
        "version":        "1.0.0",
    }

    def __init__(self):
        self.data = dict(self.DEFAULTS)
        self._load()

    def _load(self):
        try:
            if self.PATH.exists():
                self.data.update(json.loads(self.PATH.read_text()))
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


# ═══════════════════════════════════════════════════════════════════
#  DATABASE  —  history, bookmarks, agent task log
# ═══════════════════════════════════════════════════════════════════
class Database:
    def __init__(self):
        self.conn = sqlite3.connect(
            str(Path.home() / ".shreya_browser.db"),
            check_same_thread=False
        )
        self._create_tables()

    def _create_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT, title TEXT, visited_at TEXT
            );
            CREATE TABLE IF NOT EXISTS bookmarks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT UNIQUE, title TEXT, added_at TEXT
            );
            CREATE TABLE IF NOT EXISTS agent_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                instruction TEXT, steps TEXT,
                result TEXT, created_at TEXT
            );
        """)
        self.conn.commit()

    # ── History ──
    def add_history(self, url, title):
        if not url or url == "about:blank":
            return
        try:
            self.conn.execute(
                "INSERT INTO history (url, title, visited_at) VALUES (?,?,?)",
                (url, title or url, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            )
            self.conn.commit()
        except Exception:
            pass

    def get_history(self, limit=200):
        return self.conn.execute(
            "SELECT url, title, visited_at FROM history "
            "ORDER BY visited_at DESC LIMIT ?", (limit,)
        ).fetchall()

    def clear_history(self):
        self.conn.execute("DELETE FROM history")
        self.conn.commit()

    # ── Bookmarks ──
    def add_bookmark(self, url, title):
        try:
            self.conn.execute(
                "INSERT INTO bookmarks (url, title, added_at) VALUES (?,?,?)",
                (url, title or url,
                 datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            )
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def get_bookmarks(self):
        return self.conn.execute(
            "SELECT url, title FROM bookmarks ORDER BY added_at DESC"
        ).fetchall()

    def remove_bookmark(self, url):
        self.conn.execute("DELETE FROM bookmarks WHERE url=?", (url,))
        self.conn.commit()

    # ── Agent log ──
    def log_agent_task(self, instruction, steps, result):
        try:
            self.conn.execute(
                "INSERT INTO agent_log "
                "(instruction, steps, result, created_at) VALUES (?,?,?,?)",
                (instruction, json.dumps(steps), result,
                 datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            )
            self.conn.commit()
        except Exception:
            pass


# ═══════════════════════════════════════════════════════════════════
#  SIGNALS  —  thread-safe communication between threads and UI
# ═══════════════════════════════════════════════════════════════════
class ShreyaSignals(QObject):
    response_ready  = pyqtSignal(str)
    error_occurred  = pyqtSignal(str)
    thinking_start  = pyqtSignal(str)
    thinking_stop   = pyqtSignal()
    agent_step      = pyqtSignal(str)
    agent_done      = pyqtSignal(str)
    agent_error     = pyqtSignal(str)
    chat_reply      = pyqtSignal(str)
    do_navigate     = pyqtSignal(str)
    do_js           = pyqtSignal(str)


# ═══════════════════════════════════════════════════════════════════
#  GEMINI CLIENT  —  all Gemini API calls in one place
# ═══════════════════════════════════════════════════════════════════
class GeminiClient:
    BASE         = "https://generativelanguage.googleapis.com/v1beta/models"
    TEXT_MODEL   = "gemini-3.1-flash-lite-preview"
    VISION_MODEL = "gemini-3.1-flash-lite-preview"

    def __init__(self, api_key: str):
        self.api_key = api_key

    def _post(self, model: str, payload: dict) -> dict:
        url  = f"{self.BASE}/{model}:generateContent?key={self.api_key}"
        data = json.dumps(payload).encode("utf-8")
        req  = urllib.request.Request(
            url, data=data,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))

    def _extract_text(self, resp: dict) -> str:
        """Safely extract text from Gemini response."""
        try:
            return resp["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError):
            return ""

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
                "parts": [{"text": "Understood."}]
            })
        for m in messages:
            role = "user" if m["role"] == "user" else "model"
            contents.append({
                "role": role,
                "parts": [{"text": m["content"]}]
            })
        resp = self._post(self.TEXT_MODEL, {
            "contents": contents,
            "generationConfig": {
                "maxOutputTokens": 2048,
                "temperature": 0.7
            }
        })
        return self._extract_text(resp)

    def vision(self, prompt: str, image_b64: str,
               image_type: str = "image/png") -> str:
        """Send screenshot + prompt to Gemini Vision."""
        resp = self._post(self.VISION_MODEL, {
            "contents": [{
                "parts": [
                    {"text": prompt},
                    {"inline_data": {
                        "mime_type": image_type,
                        "data": image_b64
                    }}
                ]
            }],
            "generationConfig": {
                "maxOutputTokens": 1024,
                "temperature": 0.2
            }
        })
        return self._extract_text(resp)

    def classify_intent(self, user_input: str,
                        page_url: str, page_title: str) -> dict:
        """Classify user intent into action types."""
        prompt = f"""
You are an intent classifier for an AI browser called Shreya.

User said: "{user_input}"
Current page: {page_title} ({page_url})

Classify into ONE type:
- "chat"     : question or conversation
- "navigate" : go to a website or URL
- "search"   : search for something on Google
- "click"    : click something on current page
- "fill"     : fill a form or input field
- "extract"  : read/extract info from current page
- "scroll"   : scroll the page
- "task"     : complex multi-step browser task

Respond ONLY with valid JSON (no extra text, no markdown):
{{"type":"chat","target":"","details":""}}
"""
        try:
            resp = self.chat([{"role": "user", "content": prompt}])
            clean = resp.strip()
            if clean.startswith("```"):
                clean = clean.split("```")[1]
                if clean.startswith("json"):
                    clean = clean[4:]
            return json.loads(clean.strip())
        except Exception:
            return {"type": "chat", "target": "", "details": ""}

    def plan_task(self, instruction: str, page_url: str,
                  page_title: str, screenshot_b64: str) -> list:
        """Generate a step-by-step plan using vision."""
        prompt = f"""
You are an AI agent controlling a web browser called Shreya.

Task: "{instruction}"
Current URL: {page_url}
Page title: {page_title}

Based on the screenshot, create a simple step-by-step plan.

Available actions:
- navigate : go to URL  (value: "https://...")
- click    : click element (value: "text or description of element")
- type     : type text (value: "text to type")
- scroll   : scroll page (value: "down" or "up")
- extract  : get page text (value: "what to get")
- wait     : wait briefly (value: "2")
- done     : task complete (value: "what was done")

Respond ONLY with a valid JSON array (no markdown, no extra text):
[{{"action":"navigate","value":"https://...","reason":"why"}},{{"action":"done","value":"summary","reason":"done"}}]

Max 6 steps. Always end with done action.
"""
        try:
            resp = self.vision(prompt, screenshot_b64)
            clean = resp.strip()
            if clean.startswith("```"):
                clean = clean.split("```")[1]
                if clean.startswith("json"):
                    clean = clean[4:]
            steps = json.loads(clean.strip())
            if isinstance(steps, list) and len(steps) > 0:
                return steps
        except Exception as e:
            pass
        return [{
            "action": "done",
            "value": "Could not plan task automatically. Please try a simpler instruction.",
            "reason": "planning failed"
        }]

    def find_element_js(self, description: str,
                        page_source: str) -> str:
        """Ask Gemini to generate JS to interact with an element."""
        prompt = f"""
Generate JavaScript to interact with: "{description}"

Page HTML (first 2000 chars):
{page_source[:2000]}

Return ONLY the JavaScript code (no explanation, no markdown).
The code should find and interact with the element.

Examples:
- For clicking a button: document.querySelector('button.submit').click()
- For clicking a link: document.querySelector('a[href*="login"]').click()
- For an input: var el = document.querySelector('input[type="search"]'); el.value='test'; el.dispatchEvent(new Event('input',{{bubbles:true}}));

Return ONLY the JS code:
"""
        try:
            resp = self.chat([{"role": "user", "content": prompt}])
            clean = resp.strip()
            if clean.startswith("```"):
                parts = clean.split("```")
                if len(parts) >= 2:
                    clean = parts[1]
                    if clean.startswith(("js", "javascript")):
                        clean = clean.split("\n", 1)[1] if "\n" in clean else clean[10:]
            return clean.strip()
        except Exception:
            return ""


# ═══════════════════════════════════════════════════════════════════
#  VOICE ENGINE  —  speech → text (optional, needs pyaudio)
# ═══════════════════════════════════════════════════════════════════
class VoiceEngine(QObject):
    text_recognized = pyqtSignal(str)
    listening_state = pyqtSignal(bool)
    error_signal    = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._available = False
        try:
            import speech_recognition
            self._available = True
        except ImportError:
            pass

    @property
    def available(self):
        return self._available

    def listen(self):
        if not self._available:
            self.error_signal.emit(
                "Voice not available.\n"
                "Install: brew install portaudio && "
                "pip install SpeechRecognition pyaudio"
            )
            return
        threading.Thread(target=self._listen_worker, daemon=True).start()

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
        except Exception as e:
            self.listening_state.emit(False)
            self.error_signal.emit(f"Voice error: {str(e)}")


# ═══════════════════════════════════════════════════════════════════
#  AI AGENT  —  Layer 2 brain: intent → plan → execute
# ═══════════════════════════════════════════════════════════════════
class AIAgent(QObject):
    step_update  = pyqtSignal(str)
    task_done    = pyqtSignal(str)
    task_error   = pyqtSignal(str)
    chat_reply   = pyqtSignal(str)
    do_navigate  = pyqtSignal(str)
    do_js        = pyqtSignal(str)

    def __init__(self, gemini: GeminiClient, db: Database):
        super().__init__()
        self.gemini       = gemini
        self.db           = db
        self.chat_history = []
        self._url         = ""
        self._title       = ""
        self._screenshot  = ""
        self._page_source = ""

    def set_page_context(self, url: str, title: str,
                         screenshot_b64: str, page_source: str):
        self._url        = url
        self._title      = title
        self._screenshot = screenshot_b64
        self._page_source = page_source

    def process(self, user_input: str):
        """Main entry — runs in background thread."""
        try:
            self.step_update.emit("🧠 Understanding your request...")

            intent = self.gemini.classify_intent(
                user_input, self._url, self._title
            )
            intent_type = intent.get("type", "chat")

            self.step_update.emit(f"💡 Detected: {intent_type}")

            if intent_type == "chat":
                self._do_chat(user_input)
            elif intent_type == "navigate":
                self._do_navigate(user_input, intent)
            elif intent_type == "search":
                self._do_search(user_input, intent)
            elif intent_type in ("task", "click", "fill",
                                  "scroll", "extract"):
                self._do_task(user_input)
            else:
                self._do_chat(user_input)

        except Exception as e:
            self.task_error.emit(f"❌ Error: {str(e)}")

    # ── Chat ──────────────────────────────────────────────────────
    def _do_chat(self, text: str):
        self.step_update.emit("💬 Thinking...")
        system = (
            f"You are Shreya, an intelligent AI browser assistant "
            f"built by Rishabh Jain. "
            f"Current page: {self._title} ({self._url}). "
            "Be helpful, concise, and friendly."
        )
        self.chat_history.append({"role": "user", "content": text})
        reply = self.gemini.chat(self.chat_history, system)
        self.chat_history.append({"role": "assistant", "content": reply})
        if len(self.chat_history) > 20:
            self.chat_history = self.chat_history[-20:]
        self.chat_reply.emit(reply)

    # ── Navigate ──────────────────────────────────────────────────
    def _do_navigate(self, text: str, intent: dict):
        target = intent.get("target", "").strip()
        if not target:
            # Ask Gemini to extract the URL
            prompt = (f'Extract only the URL or domain from: "{text}". '
                      f'Reply with ONLY the URL, nothing else.')
            target = self.gemini.chat(
                [{"role": "user", "content": prompt}]
            ).strip()

        if target:
            if not target.startswith("http"):
                target = "https://" + target
            self.step_update.emit(f"🌐 Navigating to {target}...")
            self.do_navigate.emit(target)
            self.task_done.emit(f"✅ Navigated to {target}")
        else:
            self._do_search(text, intent)

    # ── Search ────────────────────────────────────────────────────
    def _do_search(self, text: str, intent: dict):
        query   = intent.get("target", text) or text
        encoded = urllib.parse.quote_plus(query)
        url     = f"https://www.google.com/search?q={encoded}"
        self.step_update.emit(f"🔍 Searching: {query}")
        self.do_navigate.emit(url)
        self.task_done.emit(f"✅ Searching for: {query}")

    # ── Multi-step Task ───────────────────────────────────────────
    def _do_task(self, instruction: str):
        """Core Layer 2 — vision-guided task execution."""

        if not self._screenshot:
            # Fallback to simple chat if no screenshot
            self._do_chat(instruction)
            return

        self.step_update.emit("📋 Planning task steps...")

        steps = self.gemini.plan_task(
            instruction, self._url,
            self._title, self._screenshot
        )

        self.step_update.emit(f"✅ Plan: {len(steps)} steps")
        executed = []

        for i, step in enumerate(steps):
            action = step.get("action", "done")
            value  = step.get("value", "")
            reason = step.get("reason", "")

            self.step_update.emit(
                f"⚡ Step {i+1}/{len(steps)}: {action}"
                + (f" — {reason}" if reason else "")
            )

            if action == "navigate":
                if value and not value.startswith("http"):
                    value = "https://" + value
                self.do_navigate.emit(value)
                time.sleep(2)

            elif action == "click":
                # Ask Gemini to generate JS for clicking
                js = self.gemini.find_element_js(
                    value, self._page_source
                )
                if js:
                    self.do_js.emit(js)
                else:
                    # Fallback: search by text content
                    safe_value = value.lower()[:30].replace("'", "\\'")
                    self.do_js.emit(f"""
(function(){{
    var all = document.querySelectorAll(
        'a, button, input[type=submit], [role=button]'
    );
    for(var i=0;i<all.length;i++){{
        if(all[i].innerText &&
           all[i].innerText.toLowerCase().includes('{safe_value}')){{
            all[i].click();
            return 'clicked: '+all[i].innerText;
        }}
    }}
    return 'element not found';
}})()
""")
                time.sleep(1)

            elif action == "type":
                safe_val = json.dumps(value)
                self.do_js.emit(f"""
(function(){{
    var active = document.activeElement;
    if(active && (active.tagName==='INPUT'||active.tagName==='TEXTAREA')){{
        active.value = {safe_val};
        active.dispatchEvent(new Event('input',{{bubbles:true}}));
        active.dispatchEvent(new Event('change',{{bubbles:true}}));
        return 'typed in active element';
    }}
    var inputs = document.querySelectorAll(
        'input:not([type=hidden]):not([type=submit]):not([type=button]), textarea'
    );
    if(inputs.length>0){{
        inputs[0].focus();
        inputs[0].value = {safe_val};
        inputs[0].dispatchEvent(new Event('input',{{bubbles:true}}));
        return 'typed in first input';
    }}
    return 'no input found';
}})()
""")
                time.sleep(0.5)

            elif action == "scroll":
                amount = "500" if "down" in value.lower() else "-500"
                self.do_js.emit(f"window.scrollBy(0, {amount})")
                time.sleep(0.5)

            elif action == "extract":
                self.do_js.emit(
                    "document.body.innerText.substring(0, 3000)"
                )
                time.sleep(0.5)

            elif action == "wait":
                try:
                    time.sleep(float(value) if value else 1)
                except ValueError:
                    time.sleep(1)

            elif action == "done":
                executed.append(step)
                self.db.log_agent_task(
                    instruction, executed, value or "completed"
                )
                self.task_done.emit(
                    f"✅ Done! {value or 'Task completed successfully.'}"
                )
                return

            executed.append(step)

        # If loop ended without "done" step
        self.db.log_agent_task(instruction, executed, "completed")
        self.task_done.emit("✅ Task completed!")

    def clear_history(self):
        self.chat_history = []


# ═══════════════════════════════════════════════════════════════════
#  AI AGENT PANEL  —  right-side UI panel
# ═══════════════════════════════════════════════════════════════════
class AIAgentPanel(QWidget):

    def __init__(self, config: Config, get_context_fn,
                 db: Database = None, parent=None):
        super().__init__(parent)
        self.config         = config
        self.get_context_fn = get_context_fn
        self.db             = db or Database()   # passed directly — no parent lookup
        self.agent          = None
        self.voice          = VoiceEngine()

        self._setup_voice_signals()
        self._build_ui()
        self._load_saved_key()

    def _setup_voice_signals(self):
        self.voice.text_recognized.connect(self._on_voice_text)
        self.voice.listening_state.connect(self._on_listening)
        self.voice.error_signal.connect(
            lambda e: self._show_status(e)
        )

    # ── Build UI ──────────────────────────────────────────────────
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        # Header
        hdr = QHBoxLayout()
        title = QLabel("✨ Shreya AI")
        title.setFont(QFont("Arial", 13, QFont.Bold))
        hdr.addWidget(title)
        hdr.addStretch()
        clr = QPushButton("🗑")
        clr.setFixedSize(28, 28)
        clr.setToolTip("Clear chat")
        clr.clicked.connect(self.clear_chat)
        pg = QPushButton("📄")
        pg.setFixedSize(28, 28)
        pg.setToolTip("Summarize current page")
        pg.clicked.connect(
            lambda: self._send("Summarize the current page")
        )
        hdr.addWidget(clr)
        hdr.addWidget(pg)
        root.addLayout(hdr)

        # API key setup frame
        self.setup_frame = QFrame()
        self.setup_frame.setFrameStyle(QFrame.StyledPanel)
        sf = QVBoxLayout(self.setup_frame)
        sf.setSpacing(6)
        sf.addWidget(QLabel("🔑 Enter your Gemini API Key:"))
        self.api_input = QLineEdit()
        self.api_input.setPlaceholderText("AIza...")
        self.api_input.setEchoMode(QLineEdit.Password)
        self.api_input.returnPressed.connect(self._save_key)
        sf.addWidget(self.api_input)
        save_btn = QPushButton("✅ Save Key & Start")
        save_btn.clicked.connect(self._save_key)
        sf.addWidget(save_btn)
        note = QLabel("Get free key: aistudio.google.com")
        note.setStyleSheet("color:#888; font-size:11px;")
        sf.addWidget(note)
        root.addWidget(self.setup_frame)

        # Chat display
        self.chat_area = QTextEdit()
        self.chat_area.setReadOnly(True)
        self.chat_area.setFont(QFont("Arial", 11))
        self.chat_area.hide()
        root.addWidget(self.chat_area, 1)

        # Status label
        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet(
            "color:#888; font-size:11px; padding:2px;"
        )
        self.status_lbl.setWordWrap(True)
        self.status_lbl.hide()
        root.addWidget(self.status_lbl)

        # Progress bar
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setFixedHeight(3)
        self.progress.hide()
        root.addWidget(self.progress)

        # Quick action buttons
        ql = QHBoxLayout()
        ql.setSpacing(4)
        for lbl, cmd in [
            ("📝 Summarize", "Summarize the current page"),
            ("🔍 Key points", "What are the key points on this page?"),
            ("🔗 Extract links", "List all important links on this page"),
        ]:
            b = QPushButton(lbl)
            b.setFixedHeight(26)
            b.clicked.connect(lambda _, c=cmd: self._send(c))
            ql.addWidget(b)
        root.addLayout(ql)

        # Input row
        ir = QHBoxLayout()
        ir.setSpacing(4)
        self.voice_btn = QPushButton("🎤")
        self.voice_btn.setFixedSize(36, 36)
        self.voice_btn.setToolTip(
            "Voice command" if self.voice.available
            else "Install: brew install portaudio && pip install SpeechRecognition pyaudio"
        )
        self.voice_btn.setEnabled(False)  # enabled after key saved
        self.voice_btn.clicked.connect(self.voice.listen)

        self.input_box = QLineEdit()
        self.input_box.setPlaceholderText("Ask anything or give a command...")
        self.input_box.setFixedHeight(36)
        self.input_box.setEnabled(False)
        self.input_box.returnPressed.connect(self._on_send)

        self.send_btn = QPushButton("➤")
        self.send_btn.setFixedSize(36, 36)
        self.send_btn.setEnabled(False)
        self.send_btn.clicked.connect(self._on_send)

        ir.addWidget(self.voice_btn)
        ir.addWidget(self.input_box)
        ir.addWidget(self.send_btn)
        root.addLayout(ir)

    # ── Key management ────────────────────────────────────────────
    def _load_saved_key(self):
        key = self.config.get("gemini_api_key", "")
        if key and key.startswith("AIza"):
            self._init_agent(key)

    def _save_key(self):
        key = self.api_input.text().strip()
        if not key.startswith("AIza"):
            QMessageBox.warning(
                self, "Invalid Key",
                "Please enter a valid Gemini API key.\n"
                "It should start with 'AIza'.\n\n"
                "Get yours free at: aistudio.google.com"
            )
            return
        self.config.set("gemini_api_key", key)
        self._init_agent(key)

    def _init_agent(self, key: str):
        """Create agent and show chat UI."""
        gemini     = GeminiClient(key)
        self.agent = AIAgent(gemini, self.db)   # use self.db directly

        # Connect agent signals
        self.agent.step_update.connect(self._show_status)
        self.agent.chat_reply.connect(self._on_chat_reply)
        self.agent.task_done.connect(self._on_task_done)
        self.agent.task_error.connect(self._on_task_error)
        self.agent.do_navigate.connect(self._on_agent_navigate)
        self.agent.do_js.connect(self._on_agent_js)

        # Switch UI to chat mode
        self.setup_frame.hide()
        self.chat_area.show()
        self.status_lbl.show()
        self.input_box.setEnabled(True)
        self.send_btn.setEnabled(True)
        self.voice_btn.setEnabled(self.voice.available)

        self._append("assistant",
            "👋 Hi! I'm Shreya, your AI browser assistant.\n\n"
            "I can:\n"
            "• 💬 Answer questions about any page\n"
            "• 🌐 Navigate to any website\n"
            "• 🤖 Automate multi-step tasks\n"
            "• 🎤 Listen to voice commands\n\n"
            "Just tell me what you need!"
        )

    # ── Sending ───────────────────────────────────────────────────
    def _on_send(self):
        text = self.input_box.text().strip()
        if text:
            self.input_box.clear()
            self._send(text)

    def _send(self, text: str):
        if not self.agent:
            QMessageBox.warning(
                self, "No API Key",
                "Please enter your Gemini API key first."
            )
            return
        self._append("user", text)
        self._set_busy(True)

        # Grab context from browser (must be in main thread)
        ctx = self.get_context_fn()
        self.agent.set_page_context(
            ctx.get("url", ""),
            ctx.get("title", ""),
            ctx.get("screenshot_b64", ""),
            ctx.get("page_source", "")
        )

        threading.Thread(
            target=self.agent.process,
            args=(text,),
            daemon=True
        ).start()

    # ── Agent signal handlers ─────────────────────────────────────
    def _on_chat_reply(self, text: str):
        self._set_busy(False)
        self._show_status("")
        self._append("assistant", text)

    def _on_task_done(self, text: str):
        self._set_busy(False)
        self._show_status("")
        self._append("assistant", text)

    def _on_task_error(self, text: str):
        self._set_busy(False)
        self._show_status("")
        self._append("error", text)

    def _on_agent_navigate(self, url: str):
        mw = self.window()
        if hasattr(mw, "navigate_to"):
            mw.navigate_to(url)

    def _on_agent_js(self, js: str):
        mw = self.window()
        if hasattr(mw, "run_js"):
            mw.run_js(js)

    # ── Voice ─────────────────────────────────────────────────────
    def _on_voice_text(self, text: str):
        self._append("user", f"🎤 {text}")
        self._send(text)

    def _on_listening(self, listening: bool):
        if listening:
            self.voice_btn.setText("🔴")
            self._show_status("🎤 Listening... speak now")
        else:
            self.voice_btn.setText("🎤")
            self._show_status("")

    # ── UI helpers ────────────────────────────────────────────────
    def _append(self, role: str, text: str):
        cursor = self.chat_area.textCursor()
        cursor.movePosition(QTextCursor.End)
        if role == "user":
            bg, border, lbl = "#e8f0fe", "#4a90d9", "You"
        elif role == "error":
            bg, border, lbl = "#fdecea", "#e53935", "Error"
        else:
            bg, border, lbl = "#f0f7f0", "#5cb85c", "Shreya"
        safe = text.replace("&", "&amp;").replace(
            "<", "&lt;").replace(">", "&gt;").replace(
            "\n", "<br>")
        cursor.insertHtml(
            f'<div style="margin:6px 0;padding:8px 12px;'
            f'background:{bg};border-radius:10px;'
            f'border-left:3px solid {border};">'
            f'<b>{lbl}:</b><br>{safe}</div><br>'
        )
        self.chat_area.setTextCursor(cursor)
        self.chat_area.ensureCursorVisible()

    def _show_status(self, msg: str):
        self.status_lbl.setText(msg)

    def _set_busy(self, busy: bool):
        self.progress.setVisible(busy)
        self.send_btn.setEnabled(not busy)
        self.input_box.setEnabled(not busy)

    def clear_chat(self):
        self.chat_area.clear()
        if self.agent:
            self.agent.clear_history()
        self._append("assistant", "Chat cleared! How can I help? 😊")


# ═══════════════════════════════════════════════════════════════════
#  HISTORY & BOOKMARKS DIALOGS
# ═══════════════════════════════════════════════════════════════════
class HistoryDialog(QDialog):
    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("🕐 Browsing History")
        self.setMinimumSize(640, 500)
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel("Browsing History"))
        top.addStretch()
        clr = QPushButton("🗑️ Clear All")
        clr.clicked.connect(self._clear)
        top.addWidget(clr)
        layout.addLayout(top)
        self.lst = QListWidget()
        self.lst.itemDoubleClicked.connect(self._open)
        layout.addWidget(self.lst)
        self._load()

    def _load(self):
        self.lst.clear()
        for url, title, visited in self.db.get_history():
            item = QListWidgetItem(
                f"🕐  {title or url}   —   {visited}"
            )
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
        layout.addWidget(QLabel("Your Bookmarks"))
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


# ═══════════════════════════════════════════════════════════════════
#  BROWSER TAB
# ═══════════════════════════════════════════════════════════════════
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
        if not mw:
            return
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


# ═══════════════════════════════════════════════════════════════════
#  MAIN BROWSER WINDOW  —  Shreya Browser
# ═══════════════════════════════════════════════════════════════════
class ShreyaBrowser(QMainWindow):
    def __init__(self):
        super().__init__()
        self.config             = Config()
        self.db                 = Database()
        self._ai_visible        = True
        self._page_source_cache = ""

        self.setWindowTitle("✨ Shreya Browser")
        self.setGeometry(60, 60, 1440, 880)
        self._build_ui()
        self._setup_shortcuts()
        self._apply_style()

    # ── UI ────────────────────────────────────────────────────────
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Toolbar
        toolbar = QWidget()
        toolbar.setFixedHeight(52)
        tl = QHBoxLayout(toolbar)
        tl.setContentsMargins(8, 6, 8, 6)
        tl.setSpacing(5)

        self.back_btn   = self._btn("←", "Back",           self.go_back)
        self.fwd_btn    = self._btn("→", "Forward",        self.go_forward)
        self.reload_btn = self._btn("↺", "Reload",         self.reload_page)
        self.home_btn   = self._btn("⌂", "Home",           self.go_home)

        for b in [self.back_btn, self.fwd_btn,
                  self.reload_btn, self.home_btn]:
            tl.addWidget(b)

        self.url_bar = QLineEdit()
        self.url_bar.setPlaceholderText("🔍  Search or enter URL...")
        self.url_bar.setFixedHeight(34)
        self.url_bar.returnPressed.connect(self.navigate)
        tl.addWidget(self.url_bar)

        self.bm_btn   = self._btn("⭐", "Bookmark",        self.toggle_bookmark)
        self.tab_btn  = self._btn("＋", "New Tab",          lambda: self.add_new_tab())
        self.ai_btn   = self._btn("✨", "Toggle Shreya AI", self.toggle_ai)
        self.dark_btn = self._btn("🌙", "Dark Mode",        self.toggle_dark)
        self.menu_btn = self._btn("☰",  "Menu",             self._show_menu)

        for b in [self.bm_btn, self.tab_btn,
                  self.ai_btn, self.dark_btn, self.menu_btn]:
            tl.addWidget(b)

        root.addWidget(toolbar)

        # Splitter
        self.splitter = QSplitter(Qt.Horizontal)

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.splitter.addWidget(self.tabs)

        self.ai_panel = AIAgentPanel(
            self.config, self._get_browser_context,
            self.db, self          # ← pass db directly
        )
        self.ai_panel.setMinimumWidth(300)
        self.ai_panel.setMaximumWidth(440)
        self.splitter.addWidget(self.ai_panel)
        self.splitter.setSizes([1050, 370])

        root.addWidget(self.splitter)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        self.add_new_tab(
            self.config.get("home_url", "https://www.google.com")
        )

    def _btn(self, text, tooltip, cb):
        b = QPushButton(text)
        b.setToolTip(tooltip)
        b.setFixedSize(34, 34)
        b.clicked.connect(cb)
        return b

    # ── Shortcuts ─────────────────────────────────────────────────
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

    # ── Navigation ────────────────────────────────────────────────
    def navigate(self):
        self.navigate_to(self.url_bar.text().strip())

    def navigate_to(self, url: str):
        if not url:
            return
        if "." in url and " " not in url:
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
        else:
            url = ("https://www.google.com/search?q="
                   + urllib.parse.quote_plus(url))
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

    # ── JS Injection ──────────────────────────────────────────────
    def run_js(self, js: str, callback=None):
        tab = self.tabs.currentWidget()
        if not tab:
            return
        if callback:
            tab.web.page().runJavaScript(js, callback)
        else:
            tab.web.page().runJavaScript(js)

    # ── Browser context for AI ────────────────────────────────────
    def _get_browser_context(self) -> dict:
        """Grab URL, title, screenshot, page source for AI."""
        tab = self.tabs.currentWidget()
        if not tab:
            return {"url": "", "title": "",
                    "screenshot_b64": "", "page_source": ""}

        url   = tab.web.url().toString()
        title = tab.web.title()

        # Take screenshot using Qt's built-in PNG encoder
        screenshot_b64 = ""
        try:
            pixmap = tab.web.grab()
            if not pixmap.isNull():
                buf = QBuffer()
                buf.open(QIODevice.WriteOnly)
                pixmap.save(buf, "PNG")
                buf.close()
                screenshot_b64 = base64.b64encode(
                    bytes(buf.data())
                ).decode("utf-8")
        except Exception as e:
            print(f"Screenshot error: {e}")

        return {
            "url":            url,
            "title":          title,
            "screenshot_b64": screenshot_b64,
            "page_source":    self._page_source_cache,
        }

    def _fetch_page_source(self):
        """Cache page HTML for AI context."""
        def _store(result):
            if result:
                self._page_source_cache = str(result)[:5000]
        self.run_js(
            "document.documentElement.outerHTML", _store
        )

    # ── Tabs ──────────────────────────────────────────────────────
    def add_new_tab(self, url: str = "https://www.google.com"):
        tab = BrowserTab(url, self)
        idx = self.tabs.addTab(tab, "New Tab")
        self.tabs.setCurrentIndex(idx)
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

    # ── Bookmarks ─────────────────────────────────────────────────
    def toggle_bookmark(self):
        tab = self.tabs.currentWidget()
        if not tab:
            return
        url   = tab.web.url().toString()
        title = tab.web.title()
        added = self.db.add_bookmark(url, title)
        if added:
            self.status_bar.showMessage("⭐ Bookmarked!", 3000)
        else:
            self.db.remove_bookmark(url)
            self.status_bar.showMessage("🗑️ Bookmark removed", 3000)

    def _show_bookmarks(self):
        BookmarksDialog(self.db, self).exec_()

    def _show_history(self):
        HistoryDialog(self.db, self).exec_()

    # ── AI Panel ──────────────────────────────────────────────────
    def toggle_ai(self):
        self._ai_visible = not self._ai_visible
        self.ai_panel.setVisible(self._ai_visible)
        self.ai_btn.setStyleSheet(
            "background:#7c3aed; color:white;"
            if self._ai_visible else ""
        )

    # ── Menu ──────────────────────────────────────────────────────
    def _show_menu(self):
        from PyQt5.QtWidgets import QMenu
        menu = QMenu(self)
        menu.addAction("⭐ Bookmarks  Ctrl+B", self._show_bookmarks)
        menu.addAction("🕐 History    Ctrl+H", self._show_history)
        menu.addSeparator()
        menu.addAction("✨ Shreya AI  Ctrl+I", self.toggle_ai)
        menu.addAction("🌙 Dark Mode",          self.toggle_dark)
        menu.addSeparator()
        menu.addAction("⚙️  Change API Key",     self._change_api_key)
        menu.addAction("ℹ️  About Shreya",        self._show_about)
        menu.exec_(
            self.menu_btn.mapToGlobal(
                self.menu_btn.rect().bottomLeft()
            )
        )

    def _change_api_key(self):
        self.ai_panel.setup_frame.show()
        self.ai_panel.api_input.clear()
        self.ai_panel.api_input.setFocus()
        if not self.ai_panel.chat_area.isHidden():
            self.ai_panel.chat_area.hide()

    def _show_about(self):
        QMessageBox.information(
            self, "About Shreya Browser",
            "✨ Shreya Browser\n"
            "Built by Rishabh Jain (RJ)\n\n"
            "AI-powered browser that works on your command.\n"
            "Named after Shreya — with ❤️\n\n"
            "Version 1.0.0\n\n"
            "Keyboard shortcuts:\n"
            "Ctrl+T   New Tab\n"
            "Ctrl+W   Close Tab\n"
            "Ctrl+L   Focus URL bar\n"
            "Ctrl+H   History\n"
            "Ctrl+B   Bookmarks\n"
            "Ctrl+I   Toggle Shreya AI\n"
            "Ctrl+R   Reload\n"
            "Alt+←    Back\n"
            "Alt+→    Forward\n"
        )

    # ── Dark mode ─────────────────────────────────────────────────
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
                    border: 1px solid #7c3aed;
                    border-radius: 17px;
                    padding: 0 14px; font-size: 13px;
                }
                QLineEdit:focus { border: 1.5px solid #a855f7; }
                QPushButton {
                    background: #1a1a2e; color: #e0e0e0;
                    border: 1px solid #3d3d5c;
                    border-radius: 6px; font-size: 15px;
                }
                QPushButton:hover  { background: #2d2d4e; }
                QPushButton:disabled { color: #555; }
                QTabBar::tab {
                    background: #1a1a2e; color: #aaa;
                    padding: 6px 14px; border-radius: 4px; margin: 2px;
                }
                QTabBar::tab:selected {
                    background: #7c3aed; color: white;
                }
                QTabWidget::pane {
                    border: none; background: #0f0f1a;
                }
                QTextEdit {
                    background: #1a1a2e; color: #e0e0e0;
                    border: 1px solid #3d3d5c; border-radius: 8px;
                }
                QStatusBar { background: #1a1a2e; color: #666; }
                QDialog { background: #0f0f1a; color: #e0e0e0; }
                QListWidget {
                    background: #1a1a2e; color: #e0e0e0;
                    border: 1px solid #3d3d5c;
                }
                QListWidget::item:hover { background: #2d2d4e; }
                QSplitter::handle { background: #3d3d5c; }
                QProgressBar {
                    background: #1a1a2e; border: none;
                }
                QProgressBar::chunk { background: #7c3aed; }
            """)
        else:
            self.setStyleSheet("""
                QMainWindow, QWidget {
                    background: #fafafa; color: #1a1a1a;
                }
                QLineEdit {
                    background: white; color: #1a1a1a;
                    border: 1px solid #e0e0e0;
                    border-radius: 17px;
                    padding: 0 14px; font-size: 13px;
                }
                QLineEdit:focus { border: 1.5px solid #7c3aed; }
                QPushButton {
                    background: white; color: #333;
                    border: 1px solid #e0e0e0;
                    border-radius: 6px; font-size: 15px;
                }
                QPushButton:hover    { background: #f0e6ff; }
                QPushButton:disabled { color: #bbb; }
                QTabBar::tab {
                    background: #f0f0f0; color: #555;
                    padding: 6px 14px; border-radius: 4px; margin: 2px;
                }
                QTabBar::tab:selected {
                    background: white; color: #7c3aed;
                    font-weight: bold;
                }
                QTabWidget::pane { border: none; }
                QTextEdit {
                    background: white; border: 1px solid #e0e0e0;
                    border-radius: 8px;
                }
                QStatusBar { background: #f0f0f0; color: #888; }
                QDialog { background: #fafafa; color: #1a1a1a; }
                QListWidget {
                    background: white; border: 1px solid #e0e0e0;
                }
                QListWidget::item:hover { background: #f0e6ff; }
                QSplitter::handle { background: #e0e0e0; }
                QProgressBar {
                    background: #f0e6ff; border: none;
                    border-radius: 2px;
                }
                QProgressBar::chunk {
                    background: #7c3aed; border-radius: 2px;
                }
            """)


# ═══════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ═══════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    # Enable CDP port for future Playwright integration (Layer 3)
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