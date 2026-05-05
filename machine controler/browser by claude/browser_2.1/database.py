import sqlite3
import threading
import json
from datetime import datetime
from pathlib import Path

class Database:
    def __init__(self):
        self.lock = threading.Lock() 
        self.conn = sqlite3.connect(
            str(Path.home() / ".shreya_browser.db"),
            check_same_thread=False  
        )
        self._create_tables()

    def _create_tables(self):
        with self.lock:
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

    # ── History ──────────────────────────────────────
    def add_history(self, url, title):
        if not url or url == "about:blank":
            return
        with self.lock:
            self.conn.execute(
                "INSERT INTO history (url, title, visited_at) VALUES (?, ?, ?)",
                (url, title or url, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            )
            self.conn.commit()

    def get_history(self, limit=200):
        with self.lock:
            return self.conn.execute(
                "SELECT url, title, visited_at FROM history "
                "ORDER BY visited_at DESC LIMIT ?", (limit,)
            ).fetchall()

    def clear_history(self):
        with self.lock:
            self.conn.execute("DELETE FROM history")
            self.conn.commit()

    # ── Bookmarks ─────────────────────────────────────
    def add_bookmark(self, url, title):
        try:
            with self.lock:
                self.conn.execute(
                    "INSERT INTO bookmarks (url, title, added_at) VALUES (?, ?, ?)",
                    (url, title or url, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                )
                self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def get_bookmarks(self):
        with self.lock:
            return self.conn.execute(
                "SELECT url, title FROM bookmarks ORDER BY added_at DESC"
            ).fetchall()

    def remove_bookmark(self, url):
        with self.lock:
            self.conn.execute("DELETE FROM bookmarks WHERE url = ?", (url,))
            self.conn.commit()

    # ── Agent log ─────────────────────────────────────
    def log_agent_task(self, instruction, steps, result):
        with self.lock:
            self.conn.execute(
                "INSERT INTO agent_log (instruction, steps, result, created_at) "
                "VALUES (?, ?, ?, ?)",
                (instruction, json.dumps(steps), result,
                 datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            )
            self.conn.commit()