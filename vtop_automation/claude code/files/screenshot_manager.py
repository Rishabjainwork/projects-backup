"""
screenshot_manager.py — Screenshot Manager
Handles listing and managing screenshots saved during automation.
(Screenshots are now taken directly via Playwright in attendance_checker.py)
"""

import os
from pathlib import Path
from datetime import datetime


class ScreenshotManager:
    def __init__(self, screenshot_dir: str):
        self.screenshot_dir = screenshot_dir
        os.makedirs(screenshot_dir, exist_ok=True)

    def get_latest_screenshot(self, prefix: str = "") -> str:
        """Get the most recently created screenshot file."""
        try:
            files = list(Path(self.screenshot_dir).glob(f"{prefix}*.png"))
            if not files:
                return ""
            latest = max(files, key=lambda f: f.stat().st_mtime)
            return str(latest)
        except Exception:
            return ""

    def cleanup_old_screenshots(self, keep_last: int = 20):
        """Keep only the most recent N screenshots to save disk space."""
        try:
            files = sorted(
                Path(self.screenshot_dir).glob("*.png"),
                key=lambda f: f.stat().st_mtime,
                reverse=True
            )
            for old_file in files[keep_last:]:
                old_file.unlink()
                print(f"🗑️  Deleted old screenshot: {old_file.name}")
        except Exception as e:
            print(f"⚠️  Could not clean up screenshots: {e}")

    def list_screenshots(self) -> list:
        """List all screenshots in the directory."""
        try:
            files = sorted(
                Path(self.screenshot_dir).glob("*.png"),
                key=lambda f: f.stat().st_mtime,
                reverse=True
            )
            return [str(f) for f in files]
        except Exception:
            return []