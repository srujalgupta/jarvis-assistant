from __future__ import annotations

import datetime as dt
import re
import threading
import time
from tkinter import messagebox
from pathlib import Path
from typing import Optional, Tuple, List

from jarvis.config import ROOT
from jarvis.logger import get_logger

logger = get_logger(__name__)


def reminders_path() -> Path:
    return ROOT / "reminders.txt"


def parse_reminder_phrase(phrase: str) -> Tuple[Optional[dt.datetime], str]:
    """
    Parses natural language reminder phrases into a target datetime and clean message.
    Examples:
      - "in 5 minutes to drink water" -> (now + 5m, "drink water")
      - "in 30 seconds check oven" -> (now + 30s, "check oven")
      - "at 6:30 pm call alex" -> (6:30 PM, "call alex")
      - "at 14:00 team meeting" -> (14:00, "team meeting")
      - "tomorrow at 9 am standup" -> (tomorrow 9:00 AM, "standup")
    """
    now = dt.datetime.now()
    clean = phrase.strip()
    target_dt: Optional[dt.datetime] = None
    message = clean

    # 1. Match relative offset: "in X (sec|second|seconds|min|minute|minutes|hour|hours)"
    rel_match = re.search(r'\bin\s+(\d+)\s*(s|sec|secs|seconds?|m|min|mins|minutes?|h|hr|hrs|hours?)\b(?:\s+(?:to|for)\s+|\s+)?(.*)', clean, re.IGNORECASE)
    if rel_match:
        qty = int(rel_match.group(1))
        unit = rel_match.group(2).lower()
        remainder = rel_match.group(3).strip()

        if unit.startswith(('s', 'sec')):
            target_dt = now + dt.timedelta(seconds=qty)
        elif unit.startswith(('m', 'min')):
            target_dt = now + dt.timedelta(minutes=qty)
        elif unit.startswith(('h', 'hr')):
            target_dt = now + dt.timedelta(hours=qty)

        message = re.sub(r'^(?:to|for|about)\s+', '', remainder, flags=re.IGNORECASE).strip() or "Reminder"
        return target_dt, message

    # 2. Match "tomorrow at HH:MM (am|pm)?"
    tmr_match = re.search(r'\btomorrow\s+(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b(?:\s+(?:to|for)\s+|\s+)?(.*)', clean, re.IGNORECASE)
    if tmr_match:
        hr = int(tmr_match.group(1))
        mn = int(tmr_match.group(2)) if tmr_match.group(2) else 0
        ampm = tmr_match.group(3).lower() if tmr_match.group(3) else None
        remainder = tmr_match.group(4).strip()

        if ampm == "pm" and hr < 12:
            hr += 12
        elif ampm == "am" and hr == 12:
            hr = 0

        target_dt = (now + dt.timedelta(days=1)).replace(hour=hr, minute=mn, second=0, microsecond=0)
        message = re.sub(r'^(?:to|for|about)\s+', '', remainder, flags=re.IGNORECASE).strip() or "Reminder"
        return target_dt, message

    # 3. Match absolute time: "at HH:MM (am|pm)?" or "at HH (am|pm)"
    abs_match = re.search(r'\bat\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b(?:\s+(?:to|for)\s+|\s+)?(.*)', clean, re.IGNORECASE)
    if abs_match:
        hr = int(abs_match.group(1))
        mn = int(abs_match.group(2)) if abs_match.group(2) else 0
        ampm = abs_match.group(3).lower() if abs_match.group(3) else None
        remainder = abs_match.group(4).strip()

        if ampm == "pm" and hr < 12:
            hr += 12
        elif ampm == "am" and hr == 12:
            hr = 0

        target = now.replace(hour=hr, minute=mn, second=0, microsecond=0)
        if target <= now:
            target += dt.timedelta(days=1)
        target_dt = target
        message = re.sub(r'^(?:to|for|about)\s+', '', remainder, flags=re.IGNORECASE).strip() or "Reminder"
        return target_dt, message

    # 4. Default: fallback 10 minutes from now
    target_dt = now + dt.timedelta(minutes=10)
    message = re.sub(r'^(?:to|for|about)\s+', '', clean, flags=re.IGNORECASE).strip() or "General task"
    return target_dt, message


def set_reminder(phrase_or_time: str, message: str = "") -> str:
    """Sets an active reminder with natural language support."""
    full_text = f"{phrase_or_time} {message}".strip() if message else phrase_or_time.strip()
    target_dt, clean_msg = parse_reminder_phrase(full_text)
    
    if not target_dt:
        target_dt = dt.datetime.now() + dt.timedelta(minutes=5)
        clean_msg = full_text or "Reminder"

    timestamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    target_str = target_dt.strftime("%Y-%m-%d %H:%M:%S")
    display_time = target_dt.strftime("%I:%M %p (%A)")

    path = reminders_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as file:
        file.write(f"[{timestamp}] {clean_msg} (due: {target_str})\n")

    return f"Reminder established for {display_time}: \"{clean_msg}\""


def check_reminders() -> str:
    """Lists all pending and due reminders."""
    path = reminders_path()
    if not path.exists():
        return "You have no active reminders."
    
    now = dt.datetime.now()
    active_list = []
    with path.open("r", encoding="utf-8") as file:
        for line in file:
            parts = line.strip().split(" (due: ", 1)
            if len(parts) == 2:
                msg_part, due_part = parts
                due_time_str = due_part.rstrip(")")
                clean_msg = re.sub(r'^\[.*?\]\s*', '', msg_part)
                try:
                    due_time = dt.datetime.strptime(due_time_str, "%Y-%m-%d %H:%M:%S")
                    status = "DUE NOW" if now >= due_time else f"at {due_time.strftime('%I:%M %p, %b %d')}"
                    active_list.append(f"• {clean_msg} [{status}]")
                except Exception:
                    active_list.append(f"• {clean_msg}")

    if not active_list:
        return "No pending reminders."
    return "Your Active Reminders:\n" + "\n".join(active_list)


def clear_reminders() -> str:
    """Clears all reminders from the database."""
    path = reminders_path()
    if path.exists():
        path.write_text("", encoding="utf-8")
    return "All reminders have been cleared, sir."


def _reminder_background_loop(app_say_callback, app_ui_root):
    """Background monitoring thread to actively alert user when reminders are due."""
    while True:
        try:
            path = reminders_path()
            if path.exists() and path.stat().st_size > 0:
                now = dt.datetime.now()
                lines_to_keep = []
                alerts_triggered = []
                
                with path.open("r", encoding="utf-8") as file:
                    lines = file.readlines()
                    
                for line in lines:
                    parts = line.strip().split(" (due: ", 1)
                    if len(parts) == 2:
                        msg_part, due_part = parts
                        due_time_str = due_part.rstrip(")")
                        clean_msg = re.sub(r'^\[.*?\]\s*', '', msg_part)
                        try:
                            due_time = dt.datetime.strptime(due_time_str, "%Y-%m-%d %H:%M:%S")
                            if now >= due_time:
                                alerts_triggered.append(clean_msg)
                            else:
                                lines_to_keep.append(line)
                        except Exception:
                            lines_to_keep.append(line)
                    else:
                        lines_to_keep.append(line)
                        
                if alerts_triggered:
                    with path.open("w", encoding="utf-8") as file:
                        file.writelines(lines_to_keep)
                        
                    for msg in alerts_triggered:
                        alert_text = f"Sir, reminder: {msg}!"
                        logger.info(alert_text)
                        if app_say_callback:
                            app_say_callback(alert_text)
                        
                        if app_ui_root:
                            try:
                                app_ui_root.after(0, lambda m=msg: messagebox.showinfo("Jarvis Alert", f"Reminder: {m}"))
                            except Exception:
                                pass
                            
        except Exception as exc:
            logger.debug("Reminder thread loop exception: %s", exc)
            
        time.sleep(10) # Responsive 10-second check


def start_reminder_thread(say_callback, root_window):
    """Starts active reminder thread."""
    thread = threading.Thread(
        target=_reminder_background_loop, 
        args=(say_callback, root_window), 
        daemon=True
    )
    thread.start()
    return thread
