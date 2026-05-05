#!/usr/bin/env python3
"""
VTOP Attendance Automation — Main Entry Point
VIT Bhopal | macOS M2 | Playwright + EasyOCR (captcha) + Moondream (attendance)
"""

import sys
import os
import glob
import argparse
import requests


def check_preflight():
    print("\n" + "=" * 55)
    print("   PRE-FLIGHT CHECKS")
    print("=" * 55)
    ok = True

    # 1. Python version
    v = sys.version_info
    if v.major == 3 and v.minor >= 9:
        print(f"   ✅ Python {v.major}.{v.minor}.{v.micro}")
    else:
        print(f"   ⚠️  Python {v.major}.{v.minor} — recommend 3.9+")

    # 2. Playwright
    try:
        import playwright
        print("   ✅ Playwright installed")
    except ImportError:
        print("   ❌ Playwright NOT installed")
        print("      → Fix: pip install playwright && playwright install chromium")
        ok = False

    # 3. Playwright Chromium
    patterns = [
        os.path.expanduser("~/Library/Caches/ms-playwright/chromium-*/chrome-mac/Chromium.app/Contents/MacOS/Chromium"),
        os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-mac/Chromium.app/Contents/MacOS/Chromium"),
    ]
    chromium_found = any(glob.glob(p) for p in patterns)
    if chromium_found:
        print("   ✅ Playwright Chromium found")
    else:
        print("   ❌ Playwright Chromium NOT found")
        print("      → Fix: playwright install chromium")
        ok = False

    # 4. EasyOCR (for captcha solving)
    try:
        import easyocr
        print("   ✅ EasyOCR installed")
    except ImportError:
        print("   ❌ EasyOCR NOT installed")
        print("      → Fix: pip install easyocr")
        ok = False

    # 5. OpenCV (for captcha preprocessing)
    try:
        import cv2
        print("   ✅ OpenCV installed")
    except ImportError:
        print("   ❌ OpenCV NOT installed")
        print("      → Fix: pip install opencv-python")
        ok = False

    # 6. Ollama running (for attendance reading with Moondream)
    try:
        resp = requests.get("http://localhost:11434/api/tags", timeout=4)
        if resp.status_code == 200:
            models = [m["name"] for m in resp.json().get("models", [])]
            print("   ✅ Ollama is running")
            if any("moondream" in m for m in models):
                print("   ✅ Moondream model found")
            else:
                print("   ❌ Moondream NOT found (needed for reading attendance page)")
                print(f"      → Fix: ollama pull moondream")
                print(f"      Available: {models if models else 'none'}")
                ok = False
        else:
            raise Exception()
    except Exception:
        print("   ❌ Ollama is NOT running!")
        print("      → Fix: open a new terminal and run: ollama serve")
        ok = False

    print()
    return ok


def parse_arguments():
    parser = argparse.ArgumentParser(
        description="VTOP Attendance Automation — VIT Bhopal",
        formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--reg-no",      type=str, help="Registration Number e.g. 23BCE1234")
    parser.add_argument("--password",    type=str, help="Your VTOP password")
    parser.add_argument("--semester",    type=str, default=None, help="Semester (default: latest)")
    parser.add_argument("--schedule",    type=str, default=None, help="Daily run time e.g. '08:00'")
    parser.add_argument("--output",      type=str, choices=["terminal","file","both"], default="both")
    parser.add_argument("--headless",    action="store_true", default=False, help="No browser window")
    parser.add_argument("--skip-checks", action="store_true", default=False, help="Skip preflight checks")
    return parser.parse_args()


def main():
    print("=" * 55)
    print("   VTOP Attendance Checker — VIT Bhopal")
    print("   EasyOCR (captcha) + Moondream (attendance)")
    print("=" * 55)

    args = parse_arguments()

    if not args.skip_checks:
        ok = check_preflight()
        if not ok:
            print("❌ Fix the issues above, then run again.\n")
            sys.exit(1)
        print("✅ All checks passed!\n")

    from config import Config
    from attendance_checker import AttendanceChecker
    from scheduler import start_scheduler

    config = Config(
        reg_no=args.reg_no,
        password=args.password,
        semester=args.semester,
        output_mode=args.output,
        headless=args.headless
    )
    config.load_or_prompt()

    if args.schedule:
        print(f"\n⏰ Scheduling daily run at {args.schedule}...")
        start_scheduler(config, args.schedule)
    else:
        print("\n▶  Starting now...\n")
        checker = AttendanceChecker(config)
        checker.run()


if __name__ == "__main__":
    main()