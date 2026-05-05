"""
output_manager.py — Output Manager
Handles displaying and saving attendance results to terminal and/or file.
"""

import os
import json
from datetime import datetime
from pathlib import Path


class OutputManager:
    def __init__(self, output_dir: str, mode: str = "both"):
        """
        Args:
            output_dir: Directory to save output files
            mode: 'terminal', 'file', or 'both'
        """
        self.output_dir = output_dir
        self.mode = mode
        os.makedirs(output_dir, exist_ok=True)

    def save_attendance(
        self,
        reg_no: str,
        semester: str,
        attendance_data: str,
        run_time: datetime,
        duration_seconds: int,
        screenshots: list
    ):
        """Save and/or display the attendance data."""

        # Build the formatted report
        report = self._build_report(
            reg_no, semester, attendance_data,
            run_time, duration_seconds, screenshots
        )

        if self.mode in ("terminal", "both"):
            self._print_to_terminal(report)

        if self.mode in ("file", "both"):
            self._save_to_file(report, run_time, reg_no)
            self._save_to_json(reg_no, semester, attendance_data, run_time)

    def _build_report(
        self, reg_no, semester, attendance_data,
        run_time, duration_seconds, screenshots
    ) -> str:
        divider = "=" * 60
        thin_divider = "-" * 60

        report = f"""
{divider}
        VTOP ATTENDANCE REPORT — VIT BHOPAL
{divider}
  Registration No : {reg_no}
  Semester        : {semester}
  Checked At      : {run_time.strftime('%d %B %Y, %I:%M %p')}
  Time Taken      : {duration_seconds} seconds
{thin_divider}

ATTENDANCE DATA:
{thin_divider}
{attendance_data if attendance_data else "⚠️  No data could be extracted."}

{thin_divider}
  Screenshots saved in: screenshots/
  Total screenshots   : {len(screenshots)}
{divider}
"""
        return report

    def _print_to_terminal(self, report: str):
        """Print the report to terminal with formatting."""
        print("\n" + report)

    def _save_to_file(self, report: str, run_time: datetime, reg_no: str):
        """Save the report as a .txt file."""
        filename = f"attendance_{reg_no}_{run_time.strftime('%Y%m%d_%H%M%S')}.txt"
        filepath = os.path.join(self.output_dir, filename)

        try:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(report)
            print(f"\n💾 Report saved to: outputs/{filename}")
        except Exception as e:
            print(f"⚠️  Could not save report: {e}")

    def _save_to_json(self, reg_no: str, semester: str, attendance_data: str, run_time: datetime):
        """Save raw data as JSON for programmatic use."""
        data = {
            "reg_no": reg_no,
            "semester": semester,
            "checked_at": run_time.isoformat(),
            "raw_attendance": attendance_data,
            "parsed": self._try_parse_attendance(attendance_data)
        }

        filename = f"attendance_{reg_no}_{run_time.strftime('%Y%m%d_%H%M%S')}.json"
        filepath = os.path.join(self.output_dir, filename)

        try:
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            print(f"💾 JSON data saved to: outputs/{filename}")
        except Exception as e:
            print(f"⚠️  Could not save JSON: {e}")

    def _try_parse_attendance(self, raw_text: str) -> list:
        """
        Try to parse attendance lines into structured data.
        Returns a list of dicts with subject info.
        """
        if not raw_text:
            return []

        subjects = []
        lines = raw_text.strip().split("\n")

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # Look for percentage patterns
            import re
            percent_match = re.search(r"(\d{1,3}(?:\.\d{1,2})?)\s*%", line)
            if percent_match:
                percent = float(percent_match.group(1))
                subjects.append({
                    "raw_line": line,
                    "attendance_percent": percent,
                    "status": "⚠️ Low" if percent < 75 else "✅ Good"
                })

        return subjects

    def get_latest_report(self) -> str:
        """Get the most recent attendance report file content."""
        try:
            files = sorted(
                Path(self.output_dir).glob("attendance_*.txt"),
                key=lambda f: f.stat().st_mtime,
                reverse=True
            )
            if files:
                return files[0].read_text(encoding="utf-8")
        except Exception:
            pass
        return ""
