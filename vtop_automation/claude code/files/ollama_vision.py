"""
ollama_vision.py — Ollama Moondream Vision Handler
Sends images to local Ollama Moondream model and returns text output.
"""

import base64
import requests
import os
from pathlib import Path


class OllamaVision:
    def __init__(self, base_url="http://localhost:11434", model="moondream"):
        self.base_url = base_url
        self.model = model
        self.api_url = f"{base_url}/api/generate"

    def is_available(self):
        """Check if Ollama is running and moondream model is available."""
        try:
            resp = requests.get(f"{self.base_url}/api/tags", timeout=5)
            if resp.status_code == 200:
                models = [m["name"] for m in resp.json().get("models", [])]
                available = any(self.model in m for m in models)
                if available:
                    print(f"✅ Ollama is running. Model '{self.model}' found.")
                else:
                    print(f"⚠️  Ollama running but '{self.model}' not found.")
                    print(f"   Available models: {models}")
                    print(f"   Run: ollama pull {self.model}")
                return available
            return False
        except requests.exceptions.ConnectionError:
            print("❌ Ollama is not running. Start it with: ollama serve")
            return False
        except Exception as e:
            print(f"❌ Error checking Ollama: {e}")
            return False

    def image_to_base64(self, image_path: str) -> str:
        """Convert image file to base64 string."""
        with open(image_path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode("utf-8")

    def ask_about_image(self, image_path: str, prompt: str) -> str:
        """
        Send an image to Moondream with a prompt and get a response.
        
        Args:
            image_path: Path to the image file
            prompt: Question or instruction about the image
            
        Returns:
            str: Model's text response
        """
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found: {image_path}")

        print(f"🔍 Sending image to Moondream: {Path(image_path).name}")
        print(f"   Prompt: {prompt[:80]}...")

        image_b64 = self.image_to_base64(image_path)

        payload = {
            "model": self.model,
            "prompt": prompt,
            "images": [image_b64],
            "stream": False
        }

        try:
            response = requests.post(
                self.api_url,
                json=payload,
                timeout=120  # Moondream can be slow on first load
            )
            response.raise_for_status()
            result = response.json()
            text = result.get("response", "").strip()
            print(f"✅ Moondream response received ({len(text)} chars)")
            return text

        except requests.exceptions.Timeout:
            print("⏱️  Moondream timed out. Try again.")
            return ""
        except requests.exceptions.RequestException as e:
            print(f"❌ Ollama API error: {e}")
            return ""

    def read_captcha(self, image_path: str) -> str:
        """
        Specifically read a CAPTCHA text from an image.
        
        Args:
            image_path: Path to the captcha image
            
        Returns:
            str: The captcha text
        """
        prompt = (
            "This is a CAPTCHA image from a university login page. "
            "Please read and return ONLY the exact characters/text shown in the CAPTCHA. "
            "Return just the characters, nothing else. No spaces unless the captcha has spaces. "
            "Be precise — this is used for login authentication."
        )
        result = self.ask_about_image(image_path, prompt)
        # Clean the result
        captcha_text = result.strip().replace(" ", "").replace("\n", "")
        print(f"🔐 Captcha read: '{captcha_text}'")
        return captcha_text

    def extract_attendance_data(self, image_path: str) -> str:
        """
        Extract attendance information from a screenshot of the VTOP attendance page.
        
        Args:
            image_path: Path to the attendance page screenshot
            
        Returns:
            str: Structured attendance data as text
        """
        prompt = (
            "This is a screenshot of a university student portal showing attendance records. "
            "Please extract ALL attendance information visible in this image. "
            "For each subject/course, provide: "
            "1. Subject name/code "
            "2. Total classes held "
            "3. Classes attended "
            "4. Attendance percentage "
            "5. Any shortage warnings if visible. "
            "Format the output clearly with each subject on a new line. "
            "Also mention the semester if visible. "
            "Be thorough and accurate."
        )
        return self.ask_about_image(image_path, prompt)

    def extract_text_from_screenshot(self, image_path: str, context: str = "") -> str:
        """
        General text extraction from any screenshot.
        
        Args:
            image_path: Path to screenshot
            context: Additional context about what to look for
            
        Returns:
            str: Extracted text
        """
        prompt = (
            f"Please read and extract all visible text from this screenshot. "
            f"{'Context: ' + context if context else ''} "
            "Organize the information clearly."
        )
        return self.ask_about_image(image_path, prompt)
