"""
🌐 My Personal Browser
A fully functional web browser built with Python & PyQt5
Features: Tabs, Bookmarks, History, Dark Mode, AI Assistant
"""

import sys
import json
import sqlite3
from datetime import datetime
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QToolBar, QPushButton, QTabWidget, QStatusBar,
    QAction, QMenu, QMenuBar, QDialog, QListWidget, QListWidgetItem,
    QLabel, QShortcut, QSplitter, QTextEdit, QMessageBox
)
from PyQt5.QtWebEngineWidgets import QWebEngineView, QWebEngineProfile
from PyQt5.QtCore import QUrl, Qt, QSize
from PyQt5.QtGui import QIcon, QKeySequence, QFont, QColor, QPalette


# ─────────────────────────────────────────────
#  DATABASE — History & Bookmarks
# ─────────────────────────────────────────────
class Database:
    def __init__(self):
        self.conn = sqlite3.connect("browser_data.db")
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT,
                title TEXT,
                visited_at TEXT
            )
        """)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS bookmarks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT,
                title TEXT,
                added_at TEXT
            )
        """)
        self.conn.commit()

    def add_history(self, url, title):
        self.conn.execute(
            "INSERT INTO history (url, title, visited_at) VALUES (?, ?, ?)",
            (url, title, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        )
        self.conn.commit()

    def get_history(self, limit=100):
        return self.conn.execute(
            "SELECT url, title, visited_at FROM history ORDER BY visited_at DESC LIMIT ?",
            (limit,)
        ).fetchall()

    def add_bookmark(self, url, title):
        # Avoid duplicates
        exists = self.conn.execute(
            "SELECT id FROM bookmarks WHERE url = ?", (url,)
        ).fetchone()
        if not exists:
            self.conn.execute(
                "INSERT INTO bookmarks (url, title, added_at) VALUES (?, ?, ?)",
                (url, title, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            )
            self.conn.commit()
            return True
        return False

    def get_bookmarks(self):
        return self.conn.execute(
            "SELECT url, title FROM bookmarks ORDER BY added_at DESC"
        ).fetchall()

    def remove_bookmark(self, url):
        self.conn.execute("DELETE FROM bookmarks WHERE url = ?", (url,))
        self.conn.commit()

    def clear_history(self):
        self.conn.execute("DELETE FROM history")
        self.conn.commit()


# ─────────────────────────────────────────────
#  HISTORY DIALOG
# ─────────────────────────────────────────────
class HistoryDialog(QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.parent_window = parent
        self.setWindowTitle("🕐 History")
        self.setMinimumSize(600, 500)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout()

        top = QHBoxLayout()
        title = QLabel("Browsing History")
        title.setFont(QFont("Arial", 14, QFont.Bold))
        top.addWidget(title)

        clear_btn = QPushButton("🗑️ Clear All")
        clear_btn.clicked.connect(self.clear_history)
        top.addStretch()
        top.addWidget(clear_btn)
        layout.addLayout(top)

        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(self.open_url)
        layout.addWidget(self.list)

        self.setLayout(layout)
        self.load_history()

    def load_history(self):
        self.list.clear()
        for url, title, visited_at in self.db.get_history():
            display = f"{title or url}  —  {visited_at}"
            item = QListWidgetItem(display)
            item.setData(Qt.UserRole, url)
            self.list.addItem(item)

    def open_url(self, item):
        url = item.data(Qt.UserRole)
        if self.parent_window:
            self.parent_window.navigate_to(url)
        self.close()

    def clear_history(self):
        self.db.clear_history()
        self.list.clear()


# ─────────────────────────────────────────────
#  BOOKMARKS DIALOG
# ─────────────────────────────────────────────
class BookmarksDialog(QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.parent_window = parent
        self.setWindowTitle("⭐ Bookmarks")
        self.setMinimumSize(600, 500)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout()

        title = QLabel("Your Bookmarks")
        title.setFont(QFont("Arial", 14, QFont.Bold))
        layout.addWidget(title)

        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(self.open_url)
        layout.addWidget(self.list)

        remove_btn = QPushButton("🗑️ Remove Selected")
        remove_btn.clicked.connect(self.remove_bookmark)
        layout.addWidget(remove_btn)

        self.setLayout(layout)
        self.load_bookmarks()

    def load_bookmarks(self):
        self.list.clear()
        for url, title in self.db.get_bookmarks():
            display = f"⭐  {title or url}"
            item = QListWidgetItem(display)
            item.setData(Qt.UserRole, url)
            self.list.addItem(item)

    def open_url(self, item):
        url = item.data(Qt.UserRole)
        if self.parent_window:
            self.parent_window.navigate_to(url)
        self.close()

    def remove_bookmark(self):
        item = self.list.currentItem()
        if item:
            url = item.data(Qt.UserRole)
            self.db.remove_bookmark(url)
            self.load_bookmarks()


# ─────────────────────────────────────────────
#  BROWSER TAB
# ─────────────────────────────────────────────
class BrowserTab(QWidget):
    def __init__(self, url="https://www.google.com", parent=None):
        super().__init__(parent)
        self.main_window = parent
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)

        self.web = QWebEngineView()
        self.web.setUrl(QUrl(url))
        layout.addWidget(self.web)
        self.setLayout(layout)

        # Connect signals
        self.web.titleChanged.connect(self.on_title_changed)
        self.web.urlChanged.connect(self.on_url_changed)
        self.web.loadStarted.connect(self.on_load_started)
        self.web.loadFinished.connect(self.on_load_finished)

    def on_title_changed(self, title):
        if self.main_window:
            index = self.main_window.tabs.indexOf(self)
            if index >= 0:
                short_title = title[:18] + "..." if len(title) > 18 else title
                self.main_window.tabs.setTabText(index, short_title)
            # Save to history
            url = self.web.url().toString()
            if url and url != "about:blank":
                self.main_window.db.add_history(url, title)

    def on_url_changed(self, url):
        if self.main_window:
            current = self.main_window.tabs.currentWidget()
            if current == self:
                self.main_window.url_bar.setText(url.toString())

    def on_load_started(self):
        if self.main_window:
            current = self.main_window.tabs.currentWidget()
            if current == self:
                self.main_window.status_bar.showMessage("Loading...")

    def on_load_finished(self, ok):
        if self.main_window:
            current = self.main_window.tabs.currentWidget()
            if current == self:
                status = "✅ Done" if ok else "❌ Failed to load"
                self.main_window.status_bar.showMessage(status, 3000)


# ─────────────────────────────────────────────
#  MAIN BROWSER WINDOW
# ─────────────────────────────────────────────
class MyBrowser(QMainWindow):
    def __init__(self):
        super().__init__()
        self.db = Database()
        self.dark_mode = False

        self.setWindowTitle("🌐 My Browser")
        self.setGeometry(100, 100, 1280, 800)

        self.setup_ui()
        self.setup_shortcuts()
        self.apply_style()

    # ── UI SETUP ──────────────────────────────
    def setup_ui(self):
        # Central widget
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Toolbar
        self.toolbar = QWidget()
        self.toolbar.setFixedHeight(52)
        toolbar_layout = QHBoxLayout(self.toolbar)
        toolbar_layout.setContentsMargins(8, 6, 8, 6)
        toolbar_layout.setSpacing(6)

        # Navigation buttons
        self.back_btn    = self._make_btn("←", "Go Back",    self.go_back)
        self.forward_btn = self._make_btn("→", "Go Forward", self.go_forward)
        self.reload_btn  = self._make_btn("↺", "Reload",     self.reload_page)
        self.home_btn    = self._make_btn("⌂", "Home",       self.go_home)

        for btn in [self.back_btn, self.forward_btn, self.reload_btn, self.home_btn]:
            toolbar_layout.addWidget(btn)

        # URL bar
        self.url_bar = QLineEdit()
        self.url_bar.setPlaceholderText("🔍  Search or enter URL...")
        self.url_bar.returnPressed.connect(self.navigate)
        self.url_bar.setFixedHeight(34)
        toolbar_layout.addWidget(self.url_bar)

        # Right side buttons
        self.bookmark_btn = self._make_btn("⭐", "Bookmark this page", self.toggle_bookmark)
        self.new_tab_btn  = self._make_btn("＋", "New Tab",            self.add_new_tab)
        self.dark_btn     = self._make_btn("🌙", "Toggle Dark Mode",   self.toggle_dark_mode)
        self.menu_btn     = self._make_btn("☰",  "Menu",               self.show_menu)

        for btn in [self.bookmark_btn, self.new_tab_btn, self.dark_btn, self.menu_btn]:
            toolbar_layout.addWidget(btn)

        main_layout.addWidget(self.toolbar)

        # Tabs
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self.on_tab_changed)
        main_layout.addWidget(self.tabs)

        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        # Open first tab
        self.add_new_tab("https://www.google.com")

    def _make_btn(self, text, tooltip, callback):
        btn = QPushButton(text)
        btn.setToolTip(tooltip)
        btn.setFixedSize(34, 34)
        btn.clicked.connect(callback)
        return btn

    # ── SHORTCUTS ─────────────────────────────
    def setup_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+T"), self, self.add_new_tab)
        QShortcut(QKeySequence("Ctrl+W"), self, self.close_current_tab)
        QShortcut(QKeySequence("Ctrl+L"), self, lambda: self.url_bar.selectAll())
        QShortcut(QKeySequence("Ctrl+R"), self, self.reload_page)
        QShortcut(QKeySequence("Ctrl+H"), self, self.show_history)
        QShortcut(QKeySequence("Ctrl+B"), self, self.show_bookmarks)
        QShortcut(QKeySequence("Alt+Left"),  self, self.go_back)
        QShortcut(QKeySequence("Alt+Right"), self, self.go_forward)

    # ── NAVIGATION ────────────────────────────
    def navigate(self):
        url = self.url_bar.text().strip()
        self.navigate_to(url)

    def navigate_to(self, url):
        if not url:
            return
        # If it looks like a URL
        if "." in url and " " not in url:
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
        else:
            # Treat as Google search
            url = f"https://www.google.com/search?q={url.replace(' ', '+')}"

        tab = self.tabs.currentWidget()
        if tab:
            tab.web.setUrl(QUrl(url))

    def go_back(self):
        tab = self.tabs.currentWidget()
        if tab:
            tab.web.back()

    def go_forward(self):
        tab = self.tabs.currentWidget()
        if tab:
            tab.web.forward()

    def reload_page(self):
        tab = self.tabs.currentWidget()
        if tab:
            tab.web.reload()

    def go_home(self):
        self.navigate_to("https://www.google.com")

    # ── TABS ──────────────────────────────────
    def add_new_tab(self, url="https://www.google.com"):
        tab = BrowserTab(url, self)
        index = self.tabs.addTab(tab, "New Tab")
        self.tabs.setCurrentIndex(index)
        self.url_bar.setFocus()

    def close_tab(self, index):
        if self.tabs.count() > 1:
            self.tabs.removeTab(index)
        else:
            self.go_home()

    def close_current_tab(self):
        self.close_tab(self.tabs.currentIndex())

    def on_tab_changed(self, index):
        tab = self.tabs.widget(index)
        if tab:
            self.url_bar.setText(tab.web.url().toString())

    # ── BOOKMARKS ─────────────────────────────
    def toggle_bookmark(self):
        tab = self.tabs.currentWidget()
        if tab:
            url   = tab.web.url().toString()
            title = tab.web.title()
            added = self.db.add_bookmark(url, title)
            if added:
                self.status_bar.showMessage("⭐ Bookmark added!", 3000)
                self.bookmark_btn.setStyleSheet("color: gold; font-size: 16px;")
            else:
                self.db.remove_bookmark(url)
                self.status_bar.showMessage("🗑️ Bookmark removed", 3000)
                self.bookmark_btn.setStyleSheet("")

    def show_bookmarks(self):
        dialog = BookmarksDialog(self.db, self)
        dialog.exec_()

    # ── HISTORY ───────────────────────────────
    def show_history(self):
        dialog = HistoryDialog(self.db, self)
        dialog.exec_()

    # ── MENU ──────────────────────────────────
    def show_menu(self):
        menu = QMenu(self)
        menu.addAction("⭐ Bookmarks  (Ctrl+B)", self.show_bookmarks)
        menu.addAction("🕐 History    (Ctrl+H)", self.show_history)
        menu.addSeparator()
        menu.addAction("🌙 Toggle Dark Mode",    self.toggle_dark_mode)
        menu.addSeparator()
        menu.addAction("ℹ️  About My Browser",    self.show_about)
        menu.exec_(self.menu_btn.mapToGlobal(self.menu_btn.rect().bottomLeft()))

    def show_about(self):
        QMessageBox.information(self, "About My Browser",
            "🌐 My Personal Browser\n\nBuilt with Python + PyQt5\n\n"
            "Features:\n• Tabs\n• Bookmarks\n• History\n• Dark Mode\n\n"
            "Shortcuts:\n"
            "Ctrl+T  = New Tab\n"
            "Ctrl+W  = Close Tab\n"
            "Ctrl+L  = Focus URL bar\n"
            "Ctrl+H  = History\n"
            "Ctrl+B  = Bookmarks\n"
            "Ctrl+R  = Reload\n"
        )

    # ── DARK MODE ─────────────────────────────
    def toggle_dark_mode(self):
        self.dark_mode = not self.dark_mode
        self.apply_style()
        mode = "🌙 Dark" if self.dark_mode else "☀️ Light"
        self.status_bar.showMessage(f"{mode} mode enabled", 2000)

    def apply_style(self):
        if self.dark_mode:
            self.setStyleSheet("""
                QMainWindow, QWidget {
                    background-color: #1a1a2e;
                    color: #e0e0e0;
                }
                QLineEdit {
                    background-color: #16213e;
                    color: #e0e0e0;
                    border: 1px solid #0f3460;
                    border-radius: 17px;
                    padding: 0 14px;
                    font-size: 13px;
                }
                QPushButton {
                    background-color: #16213e;
                    color: #e0e0e0;
                    border: 1px solid #0f3460;
                    border-radius: 6px;
                    font-size: 16px;
                }
                QPushButton:hover {
                    background-color: #0f3460;
                }
                QTabWidget::pane {
                    border: none;
                    background: #1a1a2e;
                }
                QTabBar::tab {
                    background: #16213e;
                    color: #aaa;
                    padding: 6px 14px;
                    border-radius: 4px;
                    margin: 2px;
                }
                QTabBar::tab:selected {
                    background: #0f3460;
                    color: white;
                }
                QStatusBar {
                    background: #16213e;
                    color: #888;
                }
                QDialog, QListWidget {
                    background-color: #1a1a2e;
                    color: #e0e0e0;
                }
                QListWidget::item:hover {
                    background: #0f3460;
                }
            """)
        else:
            self.setStyleSheet("""
                QMainWindow, QWidget {
                    background-color: #f5f5f5;
                    color: #222;
                }
                QLineEdit {
                    background-color: white;
                    color: #222;
                    border: 1px solid #ddd;
                    border-radius: 17px;
                    padding: 0 14px;
                    font-size: 13px;
                }
                QLineEdit:focus {
                    border: 1.5px solid #4a90d9;
                }
                QPushButton {
                    background-color: white;
                    color: #333;
                    border: 1px solid #ddd;
                    border-radius: 6px;
                    font-size: 16px;
                }
                QPushButton:hover {
                    background-color: #e8e8e8;
                }
                QTabWidget::pane {
                    border: none;
                }
                QTabBar::tab {
                    background: #e8e8e8;
                    color: #555;
                    padding: 6px 14px;
                    border-radius: 4px;
                    margin: 2px;
                }
                QTabBar::tab:selected {
                    background: white;
                    color: #222;
                    font-weight: bold;
                }
                QStatusBar {
                    background: #eee;
                    color: #666;
                }
            """)


# ─────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("My Browser")
    app.setFont(QFont("Arial", 11))

    window = MyBrowser()
    window.show()

    sys.exit(app.exec_())