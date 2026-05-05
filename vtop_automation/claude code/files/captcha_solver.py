"""
captcha_solver.py — EasyOCR based CAPTCHA solver
Specifically tuned for VTOP's distorted captcha style.

Pipeline:
  1. Load captcha image
  2. Preprocess: upscale → grayscale → denoise → threshold → sharpen
  3. Run EasyOCR on cleaned image
  4. Clean result: remove spaces, keep only alphanumeric chars
  5. Return text (fallback to manual input if confidence is too low)
"""

import os
import re
import cv2
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance


def log(icon, msg):
    print(f"  {icon}  {msg}", flush=True)


class CaptchaSolver:

    def __init__(self):
        self._reader = None   # lazy load — EasyOCR is slow to import

    def _get_reader(self):
        """Lazy-load EasyOCR reader (only loads once)."""
        if self._reader is None:
            log("⏳", "Loading EasyOCR (first time may take ~30 seconds)...")
            import easyocr
            self._reader = easyocr.Reader(
                ["en"],
                gpu=False,          # safe default — works on M2 without MPS issues
                verbose=False
            )
            log("✅", "EasyOCR loaded!")
        return self._reader

    # ── Public method ────────────────────────────────────────────────────────

    def solve(self, image_path: str) -> str:
        """
        Read captcha text from image file.
        Returns cleaned alphanumeric string, or empty string if failed.
        """
        if not os.path.exists(image_path):
            log("❌", f"Captcha image not found: {image_path}")
            return ""

        log("🔍", f"Solving captcha: {os.path.basename(image_path)}")

        # Try multiple preprocessing strategies and pick the best result
        results = []

        strategies = [
            ("standard",    self._preprocess_standard),
            ("high_contrast", self._preprocess_high_contrast),
            ("inverted",    self._preprocess_inverted),
        ]

        reader = self._get_reader()

        for name, preprocess_fn in strategies:
            try:
                processed_path = preprocess_fn(image_path)
                raw_results = reader.readtext(processed_path, detail=1)

                if raw_results:
                    # Combine all detected text chunks
                    text = ""
                    confidence = 0
                    for (bbox, detected_text, conf) in raw_results:
                        text += detected_text
                        confidence += conf
                    avg_conf = confidence / len(raw_results)

                    cleaned = self._clean(text)
                    log("📝", f"Strategy '{name}': '{cleaned}' (confidence: {avg_conf:.2f})")

                    if cleaned:
                        results.append((avg_conf, cleaned))

                # Clean up temp file
                if processed_path != image_path and os.path.exists(processed_path):
                    os.remove(processed_path)

            except Exception as e:
                log("⚠️ ", f"Strategy '{name}' failed: {e}")
                continue

        if not results:
            log("⚠️ ", "EasyOCR returned no results from any strategy")
            return ""

        # Pick result with highest confidence
        results.sort(key=lambda x: x[0], reverse=True)
        best_conf, best_text = results[0]
        log("✅", f"Best result: '{best_text}' (confidence: {best_conf:.2f})")
        return best_text

    # ── Preprocessing strategies ─────────────────────────────────────────────

    def _preprocess_standard(self, image_path: str) -> str:
        """
        Standard preprocessing:
        Upscale → Grayscale → Denoise → Threshold → Sharpen
        """
        img = cv2.imread(image_path)

        # Upscale 3x so OCR has more pixels to work with
        img = cv2.resize(img, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)

        # Convert to grayscale
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # Denoise
        denoised = cv2.fastNlMeansDenoising(gray, h=15)

        # Sharpen
        kernel = np.array([[0, -1, 0],
                            [-1, 5, -1],
                            [0, -1, 0]])
        sharpened = cv2.filter2D(denoised, -1, kernel)

        # Adaptive threshold to separate text from noisy background
        thresh = cv2.adaptiveThreshold(
            sharpened, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY, 11, 2
        )

        out_path = image_path.replace(".png", "_proc_standard.png")
        cv2.imwrite(out_path, thresh)
        return out_path

    def _preprocess_high_contrast(self, image_path: str) -> str:
        """
        High contrast preprocessing using PIL:
        Upscale → Grayscale → Boost contrast → Sharpen
        """
        img = Image.open(image_path).convert("RGB")

        # Upscale
        w, h  = img.size
        img   = img.resize((w * 3, h * 3), Image.LANCZOS)

        # Grayscale
        gray  = img.convert("L")

        # Boost contrast heavily
        gray  = ImageEnhance.Contrast(gray).enhance(3.0)

        # Sharpen
        gray  = gray.filter(ImageFilter.SHARPEN)
        gray  = gray.filter(ImageFilter.SHARPEN)

        # Convert to pure black/white
        gray  = gray.point(lambda x: 0 if x < 128 else 255, "1").convert("L")

        out_path = image_path.replace(".png", "_proc_hc.png")
        gray.save(out_path)
        return out_path

    def _preprocess_inverted(self, image_path: str) -> str:
        """
        Same as standard but with inverted colours —
        helps when text is light on dark background.
        """
        img = cv2.imread(image_path)
        img = cv2.resize(img, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)

        gray      = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        denoised  = cv2.fastNlMeansDenoising(gray, h=15)
        inverted  = cv2.bitwise_not(denoised)

        thresh = cv2.adaptiveThreshold(
            inverted, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY, 11, 2
        )

        out_path = image_path.replace(".png", "_proc_inv.png")
        cv2.imwrite(out_path, thresh)
        return out_path

    # ── Text cleaning ────────────────────────────────────────────────────────

    def _clean(self, text: str) -> str:
        """
        Clean OCR output:
        - Remove spaces and newlines
        - Keep only alphanumeric characters
        - VTOP captcha is typically 6 chars: letters + numbers
        """
        # Remove everything except letters and digits
        cleaned = re.sub(r"[^a-zA-Z0-9]", "", text)

        # VTOP captcha is typically 4-8 characters
        # If result is too short or too long, it's probably wrong
        if len(cleaned) < 3 or len(cleaned) > 10:
            log("⚠️ ", f"Suspicious captcha length ({len(cleaned)}): '{cleaned}'")

        return cleaned