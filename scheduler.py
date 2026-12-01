"""Fetch on startup, then every Monday at 10:30 in Europe/Rome."""

from datetime import datetime, timedelta
import subprocess
import time
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("Europe/Rome")


def next_run(now):
    target = now.replace(hour=10, minute=30, second=0, microsecond=0)
    target += timedelta(days=(0 - now.weekday()) % 7)
    if target <= now:
        target += timedelta(days=7)
    return target


def fetch():
    result = subprocess.run(["uv", "run", "--no-sync", "main.py"])
    if result.returncode:
        print(f"Fetch failed (exit {result.returncode}); scheduler will continue.", flush=True)


def main():
    fetch()
    scheduled = next_run(datetime.now(ZONE))
    print(f"Next fetch: {scheduled.isoformat()}", flush=True)
    while True:
        if datetime.now(ZONE) >= scheduled:
            fetch()
            scheduled = next_run(datetime.now(ZONE))
            print(f"Next fetch: {scheduled.isoformat()}", flush=True)
        time.sleep(30)


if __name__ == "__main__":
    main()
