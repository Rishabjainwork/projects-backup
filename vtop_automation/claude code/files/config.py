"""
config.py — Configuration Manager
Handles loading, saving, and prompting for user credentials and settings.
"""

import os
import json
import getpass

CONFIG_FILE = "vtop_config.json"

class Config:
    def __init__(self, reg_no=None, password=None, semester=None,
                 output_mode="both", headless=False):
        self.reg_no = reg_no
        self.password = password
        self.semester = semester  # None = latest
        self.output_mode = output_mode
        self.headless = headless

        # VTOP URLs
        self.base_url = "https://vtop.vitbhopal.ac.in/vtop/open/page"
        self.login_url = "https://vtop.vitbhopal.ac.in/vtop/open/page"

        # Ollama settings
        self.ollama_base_url = "http://localhost:11434"
        self.ollama_model = "moondream"

        # Screenshot folder (same folder as script)
        self.screenshot_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "screenshots")
        self.output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs")

        # Ensure directories exist
        os.makedirs(self.screenshot_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)

    def load_or_prompt(self):
        """Load config from file, or prompt user for credentials."""
        saved = self._load_saved_config()

        # Registration number
        if not self.reg_no:
            if saved.get("reg_no"):
                use_saved = input(f"\n💾 Found saved Registration No: {saved['reg_no']}\n   Use this? (y/n): ").strip().lower()
                if use_saved == "y":
                    self.reg_no = saved["reg_no"]
            if not self.reg_no:
                self.reg_no = input("📋 Enter your Registration Number (e.g. 23BCE1234): ").strip().upper()

        # Password
        if not self.password:
            self.password = getpass.getpass("🔑 Enter your VTOP Password: ").strip()

        # Save config (without password for security)
        self._save_config()

        print(f"\n✅ Config loaded for: {self.reg_no}")
        print(f"   Semester: {'Latest (auto-detect)' if not self.semester else self.semester}")
        print(f"   Output mode: {self.output_mode}")
        print(f"   Screenshots: {self.screenshot_dir}")
        print(f"   Ollama model: {self.ollama_model}")

    def _load_saved_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def _save_config(self):
        """Save config without password."""
        data = {
            "reg_no": self.reg_no,
            "output_mode": self.output_mode,
            "headless": self.headless,
            "ollama_model": self.ollama_model,
            "ollama_base_url": self.ollama_base_url
        }
        try:
            with open(CONFIG_FILE, "w") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"⚠️  Could not save config: {e}")
