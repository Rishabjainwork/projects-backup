"""
scheduler.py — Daily Scheduler
Runs the attendance checker automatically at a specified time every day.
"""

import time
import schedule
from datetime import datetime
from config import Config
from attendance_checker import AttendanceChecker


def run_attendance_check(config: Config):
    """Wrapper function to run attendance check."""
    print(f"\n⏰ Scheduled run triggered at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    try:
        checker = AttendanceChecker(config)
        checker.run()
    except Exception as e:
        print(f"❌ Scheduled run failed: {e}")


def start_scheduler(config: Config, run_time: str):
    """
    Start the daily scheduler.
    
    Args:
        config: Config object with credentials
        run_time: Time string like '08:00' for 8:00 AM
    """
    print(f"\n📅 Scheduler started!")
    print(f"   Will run attendance check daily at {run_time}")
    print(f"   Press Ctrl+C to stop the scheduler\n")

    # Schedule daily job
    schedule.every().day.at(run_time).do(run_attendance_check, config=config)

    # Also run immediately once
    print("▶ Running once immediately before scheduling...")
    run_attendance_check(config)

    # Keep running
    try:
        while True:
            schedule.run_pending()
            next_run = schedule.next_run()
            if next_run:
                time_until = next_run - datetime.now()
                hours = int(time_until.total_seconds() // 3600)
                mins = int((time_until.total_seconds() % 3600) // 60)
                print(f"\r⏳ Next run in {hours}h {mins}m — Press Ctrl+C to stop", end="", flush=True)
            time.sleep(60)  # Check every minute
    except KeyboardInterrupt:
        print("\n\n🛑 Scheduler stopped by user.")
