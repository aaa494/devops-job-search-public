"""
Daily scheduler — runs the job search automatically every day.

Usage:
  python scheduler.py             # schedule daily runs at time set in config.py
  python scheduler.py --now       # run immediately, then schedule
  python scheduler.py --startup   # used by macOS auto-start:
                                  #   checks if today's run was missed while laptop
                                  #   was off → runs immediately if so, then schedules

The scheduler saves a timestamp after each run to last_run.txt.
On --startup it reads that file to detect missed runs.
"""

import subprocess
import sys
import time
from datetime import datetime, date
from pathlib import Path
from zoneinfo import ZoneInfo

import schedule
from dotenv import load_dotenv
from rich.console import Console

load_dotenv()

from config import SCHEDULER_CONFIG, PATHS, now, TIMEZONE
from google_sheets import apply_sheets_config, is_enabled as sheets_enabled
from reporter import generate_report
import telegram_notifier as tg
import asyncio

console = Console()

LAST_RUN_FILE = Path("last_run.txt")


def _to_utc_time(local_time_str: str) -> str:
    """Convert HH:MM in configured timezone to HH:MM UTC for the schedule library."""
    hour, minute = map(int, local_time_str.split(":"))
    local_dt = datetime.now(TIMEZONE).replace(hour=hour, minute=minute, second=0, microsecond=0)
    utc_dt = local_dt.astimezone(ZoneInfo("UTC"))
    return utc_dt.strftime("%H:%M")


def save_last_run():
    LAST_RUN_FILE.write_text(now().isoformat())


def was_missed_today() -> bool:
    """Returns True if the scheduled run didn't happen yet today."""
    run_time = SCHEDULER_CONFIG.get("run_at", "09:00")
    hour, minute = map(int, run_time.split(":"))
    scheduled_today = now().replace(hour=hour, minute=minute, second=0, microsecond=0)

    # Not yet time today — nothing missed
    if now() < scheduled_today:
        return False

    # Check last recorded run
    if not LAST_RUN_FILE.exists():
        return True  # Never ran before

    try:
        last = datetime.fromisoformat(LAST_RUN_FILE.read_text().strip())
        return last.date() < now().date()
    except Exception:
        return True


_DAY_MAP = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
            "friday": 4, "saturday": 5, "sunday": 6}


def run_job_search(reason: str = "scheduled"):
    skip_day_names = SCHEDULER_CONFIG.get("skip_days", ["Sunday", "Monday"])
    skip_days = {_DAY_MAP[d.lower()] for d in skip_day_names if d.lower() in _DAY_MAP}
    weekday = now().weekday()  # 0=Mon, 1=Tue, 2=Wed, 3=Thu, 4=Fri, 5=Sat, 6=Sun
    if weekday in skip_days:
        day_name = now().strftime("%A")
        console.print(f"[dim]Skipping run ({day_name}) — in skip_days list.[/dim]")
        return

    console.rule(f"[bold cyan]Job Search Run — {now().strftime('%Y-%m-%d %H:%M')} ({reason})[/bold cyan]")

    result = subprocess.run(
        [sys.executable, "main.py", "--prepare"],
        capture_output=False,
    )

    save_last_run()

    try:
        generate_report()
    except Exception as e:
        console.print(f"[red]Report error: {e}[/red]")

    run_time = SCHEDULER_CONFIG.get("run_at", "09:00")
    console.print(f"[dim]Next run: {run_time} tomorrow[/dim]\n")


def main():
    # Load run_at from Google Sheets settings if enabled
    if sheets_enabled():
        try:
            apply_sheets_config()
        except Exception as e:
            console.print(f"[dim]Sheets config load skipped: {e}[/dim]")

    run_time = SCHEDULER_CONFIG.get("run_at", "09:00")
    # Normalize format: "9:00" → "09:00" (schedule library requires zero-padded hours)
    run_time = ":".join(part.zfill(2) for part in run_time.split(":"))
    startup_mode = "--startup" in sys.argv

    console.print(f"[cyan]Job Search Scheduler — daily at {run_time}[/cyan]")

    if startup_mode:
        # macOS just booted (or app just started). Check if we missed today's run.
        asyncio.run(tg.send(
            "💻 <b>Laptop is online.</b>\n"
            f"Scheduler started — daily run at {run_time}."
        ))

        if was_missed_today():
            console.print("[yellow]Missed run detected — starting now.[/yellow]")
            asyncio.run(tg.send(
                f"⏰ <b>Missed run detected.</b>\n"
                f"The {run_time} job search did not run (laptop was off).\n"
                "Starting now..."
            ))
            run_job_search(reason="missed run — laptop was off")
        else:
            console.print("[green]Today's run already completed. Waiting for tomorrow.[/green]")

    elif "--now" in sys.argv:
        run_job_search(reason="manual --now")

    utc_time = _to_utc_time(run_time)
    schedule.every().day.at(utc_time).do(run_job_search)

    console.print(f"[dim]Waiting for next run at {run_time} Chicago ({utc_time} UTC)...[/dim]\n")

    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == "__main__":
    main()
