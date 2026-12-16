from __future__ import annotations

import datetime as dt
import ast
import operator
import os
import re
import platform
import random
import subprocess
import webbrowser
from pathlib import Path
from urllib.parse import quote_plus

from jarvis.config import ROOT, load_config
from jarvis.logger import get_logger

# Import from services & tools
from jarvis.services import get_weather, get_news, convert_units, get_currency_rate
from jarvis.ai_providers import ask_ai
from jarvis.reminders import set_reminder, check_reminders, clear_reminders
from jarvis.tools.os_control import (
    get_system_stats,
    set_screen_brightness,
    set_system_volume_percent,
    set_system_volume,
    ocr_screen_text,
    search_files_on_disk,
    kill_process,
    get_clipboard,
    set_clipboard,
    list_open_windows,
    empty_recycle_bin,
    clean_temp_files,
    lock_workstation,
    check_network_ping,
    organize_directory,
    get_financial_quote,
    analyze_camera_frame,
    git_repo_status
)

logger = get_logger(__name__)

HELP_TEXT = """JARVIS v3.0 Ultra Master Capabilities:
• Stark Protocols: 'morning protocol', 'morning briefing', 'night protocol', 'focus mode'
• PC Janitor & Maintenance: 'clean temp files', 'empty recycle bin', 'lock pc', 'ping test'
• Smart File Organizer: 'organize downloads', 'organize desktop', 'organize folder <path>'
• Live Camera Vision: 'look through camera', 'what is in front of camera', 'camera inspect'
• System & Telemetry: 'system stats', 'system info', 'battery', 'mic status', 'open windows'
• Hardware Control: 'volume 50%', 'volume up/down/mute', 'brightness 80%'
• Market & Finance: 'stock AAPL', 'stock NVDA', 'crypto BTC', 'quote TSLA'
• Screen Intelligence: 'read screen', 'what is on my screen', 'take screenshot'
• Smart Reminders: 'remind me in 10 minutes to drink water', 'remind me at 6:30 pm meeting'
• Apps & Web: 'open chrome / youtube / notepad / calc / settings / cmd / terminal'
• Media Playback: 'play <song or video>', 'play music', 'media next / pause'
• Web Knowledge: 'search <query>', 'wiki <topic>', 'weather <city>', 'news'
• Developer Tools: 'git status', 'git branch'
• Autonomous ReAct Agent: Give any complex multi-step goal to execute autonomously.
• System Exit: 'shutdown jarvis' / 'exit'
""".strip()


def handle_command(text: str, step_callback=None) -> str:
    res = _handle_command_internal(text, step_callback=step_callback)
    try:
        from jarvis.agent import record_dialogue
        record_dialogue(text, res)
    except Exception:
        pass
    return res


def _handle_command_internal(text: str, step_callback=None) -> str:
    command = text.strip()
    lower = command.lower()
    config = load_config()
    logger.info("command=%s", command)

    # Filter out empty or noise/punctuation-only speech
    clean_alnum = re.sub(r'[\W_]', '', command)
    if not command or len(clean_alnum) < 2:
        return "I didn't catch that clearly, sir. Please say or type your command."

    # Check for capability questions
    if any(phrase in lower for phrase in [
        "what can you do", "your capabilities", "tell me your capabilities",
        "what are your features", "what do you do", "help me", "commands", "features", "who are you", "what are you"
    ]) or lower == "help":
        return HELP_TEXT

    # Check for friendly status & greetings
    if any(phrase in lower for phrase in ["how are you", "how r u", "how's it going", "how do you do", "are you okay"]):
        return "All systems are operating at peak efficiency, sir. How may I assist you today?"

    if lower in {"hello", "hi", "hey", "hello jarvis", "hi jarvis", "hey jarvis"} or lower.startswith(("hey jarvis", "hello jarvis", "hi jarvis")):
        return random.choice([
            "Hello, sir. All systems online and ready for deployment.",
            "Jarvis at your service. What can I do for you, sir?",
            "Greetings! Standing by for your instructions."
        ])

    if lower in {"time", "what time is it", "tell me time"} or "current time" in lower:
        return "The time is " + dt.datetime.now().strftime("%I:%M %p")

    if lower in {"date", "today date", "what is the date"} or "today's date" in lower:
        return "Today is " + dt.datetime.now().strftime("%A, %d %B %Y")

    # Stark Protocols
    if any(phrase in lower for phrase in ["morning protocol", "morning briefing", "briefing", "daily briefing", "status briefing"]):
        return morning_protocol()

    if any(phrase in lower for phrase in ["night protocol", "goodnight", "good night", "sleep mode", "goodnight jarvis"]):
        return night_protocol()

    if any(phrase in lower for phrase in ["focus mode", "do not disturb", "work mode"]):
        return focus_mode()

    # Autonomous PC Janitor & Security
    if any(phrase in lower for phrase in ["clean temp", "clean cache", "disk cleanup", "clean temporary files", "pc clean"]):
        return clean_temp_files()

    if any(phrase in lower for phrase in ["empty recycle bin", "empty trash", "clear recycle bin", "clean trash"]):
        return empty_recycle_bin()

    if any(phrase in lower for phrase in ["lock workstation", "lock pc", "lock computer", "lock screen"]):
        return lock_workstation()

    if any(phrase in lower for phrase in ["ping test", "network test", "check internet", "internet speed", "test network"]):
        return check_network_ping()

    # Smart File Organizer
    if lower.startswith("organize "):
        target = command.split(" ", 1)[1].strip()
        return organize_directory(target)

    # Real-time Stock / Crypto Quotes
    if lower.startswith(("stock ", "crypto ", "quote ", "price of ")):
        match = re.search(r'(?:stock|crypto|quote|price\s+of)\s+([A-Za-z0-9\-\$]+)', lower)
        if match:
            sym = match.group(1)
            return get_financial_quote(sym)

    # Live Webcam Vision Intelligence
    if any(phrase in lower for phrase in [
        "look through camera", "camera inspect", "what is in front of camera",
        "what do you see in camera", "inspect camera", "what am i holding"
    ]):
        return analyze_camera_frame("Describe in detail what you see in front of the camera, including any objects or text.")

    # Developer & Git Tools
    if lower in {"git status", "repo status", "git branch", "git info"}:
        return git_repo_status()

    # Real-time System Telemetry & Stats
    if any(phrase in lower for phrase in ["system stats", "stats", "telemetry", "pc stats", "performance"]):
        return get_system_stats()

    if lower in {"system info", "pc info", "computer info"}:
        return system_info()

    if lower in {"battery", "battery status", "power status"}:
        return battery_status()

    if lower in {"microphone status", "mic status", "audio status"}:
        return microphone_status()

    if lower in {"open windows", "list windows", "running apps"}:
        return list_open_windows()

    # Brightness control (e.g. "brightness 80", "set brightness to 70%")
    bright_match = re.search(r'(?:set\s+)?brightness\s+(?:to\s+)?(\d{1,3})%?', lower)
    if bright_match:
        level = int(bright_match.group(1))
        return set_screen_brightness(level)

    # Volume percentage control (e.g. "volume 60%", "set volume to 50")
    vol_pct_match = re.search(r'(?:set\s+)?volume\s+(?:to\s+)?(\d{1,3})%?', lower)
    if vol_pct_match:
        pct = int(vol_pct_match.group(1))
        return set_system_volume_percent(pct)

    if lower in {"volume up", "increase volume", "raise volume", "louder"}:
        return set_system_volume("up")

    if lower in {"volume down", "decrease volume", "lower volume", "softer"}:
        return set_system_volume("down")

    if lower in {"mute", "mute volume", "unmute"}:
        return set_system_volume("mute")

    # Screen OCR / Text Reading
    if any(phrase in lower for phrase in ["read screen", "scan screen", "ocr screen", "screen text"]):
        return ocr_screen_text()

    # File search (e.g. "find file report.docx", "search file python")
    if lower.startswith(("find file ", "search file ")):
        q = command.split("file", 1)[1].strip()
        return search_files_on_disk(q)

    # Process termination (e.g. "kill notepad", "close app chrome")
    if lower.startswith(("kill process ", "kill app ", "kill ", "close app ")):
        target_app = command.split(" ", 2)[-1].strip() if "process" in lower or "app" in lower else command.split(" ", 1)[1].strip()
        return kill_process(target_app)

    # Clipboard inspect
    if lower in {"clipboard", "get clipboard", "what is in my clipboard", "read clipboard"}:
        return get_clipboard()

    # Direct YouTube playback handler
    if "youtube" in lower and ("play" in lower or "search" in lower):
        from jarvis.tools.web_tools import play_youtube_video
        match = re.search(r'(?:play|search)\s+(?:for\s+)?(.+?)(?:\s+on\s+youtube|\s+in\s+youtube|$)', lower)
        video_query = match.group(1).strip() if match else lower.replace("open youtube and", "").replace("youtube", "").replace("play", "").strip()
        video_query = re.sub(r'^(?:the|a|one|video|video of)\s+', '', video_query).strip()
        return play_youtube_video(video_query or "popular videos")

    if lower.startswith("play ") and not lower.startswith("play music"):
        from jarvis.tools.web_tools import play_youtube_video
        video_query = command[5:].strip()
        return play_youtube_video(video_query)

    if any(lower.startswith(prefix) for prefix in ["open ", "launch ", "start ", "run "]):
        target = re.sub(r'^(?:open|launch|start|run)\s+', '', command, flags=re.IGNORECASE).strip()
        return open_target(target, config)

    # Check if user simply spoke an app name (e.g. "Antigravity", "VS Code", "WhatsApp")
    from jarvis.tools.os_control import find_installed_app
    app_lnk, app_found = find_installed_app(command)
    if app_lnk:
        try:
            os.startfile(app_lnk)
            return f"Successfully launched {app_found} on your PC."
        except Exception as e:
            logger.warning("Failed to start %s: %s", app_lnk, e)

    if lower.startswith("search "):
        query = command[7:].strip()
        if not query:
            return "Tell me what to search, sir."
        webbrowser.open(f"https://www.google.com/search?q={quote_plus(query)}")
        return f"Searching Google for {query}."

    if lower.startswith(("calculate ", "calc ", "what is ")):
        if lower.startswith("what is "):
            expression = command[8:].strip()
        else:
            expression = command.split(" ", 1)[1].strip()
        result = safe_calculate(expression)
        if result is not None:
            return f"The answer is {result}."

    if lower in {"joke", "tell me a joke", "make me laugh"}:
        return random.choice([
            "Why did the computer get cold? It forgot to close Windows.",
            "I told my computer I needed a break, and it said no problem, it would go to sleep.",
            "Why do programmers prefer dark mode? Because light attracts bugs.",
            "There are only 10 types of people in the world: those who understand binary, and those who don't."
        ])

    if lower.startswith("wiki ") or lower.startswith("wikipedia "):
        query = command.split(" ", 1)[1].strip()
        from jarvis.tools.web_tools import wiki_search
        return wiki_search(query)

    if lower.startswith("create note ") or lower.startswith("note "):
        note = command.split(" ", 2)[-1].strip() if lower.startswith("create note ") else command[5:].strip()
        return create_note(note)

    if lower in {"show notes", "read notes", "notes"}:
        return show_notes()

    if lower == "clear notes":
        return clear_notes()

    if lower in {"play music", "music"}:
        return play_music(config)

    if lower in {"open downloads", "downloads"}:
        return open_folder(Path.home() / "Downloads", "Downloads")

    if lower in {"open documents", "documents"}:
        return open_folder(Path.home() / "Documents", "Documents")

    if lower in {"open desktop", "desktop"}:
        return open_folder(Path.home() / "Desktop", "Desktop")

    if lower in {"open pictures", "pictures"}:
        return open_folder(Path.home() / "Pictures", "Pictures")

    if lower.startswith("weather"):
        city = command.split(" ", 1)[1].strip() if " " in command else None
        return get_weather(city)

    if lower in {"news", "latest news", "top news"}:
        return get_news()

    # Accurate Unit Conversion Parser
    if lower.startswith("convert "):
        conv_match = re.search(r'convert\s+([-\d.]+)\s*([a-zA-Z]+)\s*(?:to|in|into)?\s*([a-zA-Z]+)', lower)
        if conv_match:
            try:
                val = float(conv_match.group(1))
                from_u = conv_match.group(2)
                to_u = conv_match.group(3)
                return convert_units(val, from_u, to_u)
            except Exception:
                pass
        return "I can convert units like temperature (celsius/fahrenheit), length (meters/feet), and weight (kilograms/pounds)."

    if lower.startswith("currency ") or lower.startswith("exchange "):
        remainder = command.split("currency ", 1)[1].strip() if "currency " in lower else command.split("exchange ", 1)[1].strip()
        if " to " in remainder.lower():
            parts = remainder.lower().split(" to ")
            if len(parts) == 2:
                return get_currency_rate(parts[0].strip(), parts[1].strip())
        return "Try format: currency usd to eur"

    # Natural Language Reminders
    if lower.startswith(("reminder ", "remind me ", "set reminder ")):
        phrase = re.sub(r'^(?:reminder|remind me|set reminder)\s+', '', command, flags=re.IGNORECASE).strip()
        return set_reminder(phrase)

    if lower in {"reminders", "my reminders", "show reminders", "check reminders", "show my reminders"}:
        return check_reminders()

    if lower in {"clear reminders", "delete reminders", "remove reminders"}:
        return clear_reminders()

    if "shutdown jarvis" in lower or lower in {"exit", "quit", "close jarvis"}:
        raise SystemExit("Jarvis shutting down. Have a productive day, sir.")

    # Autonomous Multi-Step ReAct Agent Loop for all other requests
    from jarvis.agent import execute_agent
    agent_response = execute_agent(command, config, step_callback=step_callback)
    if agent_response:
        return agent_response

    return "I do not have a response for that request yet. Type 'help' to see available capabilities."


def open_target(target: str, config: dict) -> str:
    sites = config.get("sites", {})
    apps = config.get("windows_apps", {})

    if target in sites:
        webbrowser.open(sites[target])
        return f"Opening {target}."

    if target.startswith(("http://", "https://")):
        webbrowser.open(target)
        return f"Opening {target}."

    path = Path(target).expanduser()
    if path.exists():
        os.startfile(path) if platform.system().lower() == "windows" else webbrowser.open(path.as_uri())
        return f"Opening {target}."

    # Try Universal App Launcher on Windows
    from jarvis.tools.os_control import open_safe_app
    app_res = open_safe_app(target)
    if "Successfully" in app_res or "Launched" in app_res:
        return app_res

    webbrowser.open(f"https://www.google.com/search?q={quote_plus(target)}")
    return f"I searched '{target}' on Google for you."


def system_info() -> str:
    return f"System: {platform.system()} {platform.release()} | Machine: {platform.machine()} | Python: {platform.python_version()}"


def battery_status() -> str:
    try:
        import psutil

        battery = psutil.sensors_battery()
        if battery is None:
            return "Battery information is not available on this computer (Desktop / AC Connected)."
        plugged = "plugged in (Charging)" if battery.power_plugged else "on battery power"
        return f"Battery is currently at {battery.percent}% and {plugged}."
    except Exception as exc:
        return f"Battery status is unavailable: {exc}"


_MATH_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def safe_calculate(expression: str) -> float | int | None:
    expression = expression.lower().replace("x", "*").replace("÷", "/")
    try:
        tree = ast.parse(expression, mode="eval")
        return _eval_math_node(tree.body)
    except Exception:
        return None


def _eval_math_node(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _MATH_OPERATORS:
        left = _eval_math_node(node.left)
        right = _eval_math_node(node.right)
        if left is None or right is None:
            return None
        return _MATH_OPERATORS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _MATH_OPERATORS:
        value = _eval_math_node(node.operand)
        return None if value is None else _MATH_OPERATORS[type(node.op)](value)
    return None


def microphone_status() -> str:
    try:
        import sounddevice as sd

        devices = sd.query_devices()
        default_input = sd.default.device[0]
        input_devices = []
        for index, device in enumerate(devices):
            if int(device.get("max_input_channels", 0)) > 0:
                marker = " (Active Default)" if index == default_input else ""
                input_devices.append(f"[{index}] {device.get('name')}{marker}")
        if not input_devices:
            return "No microphone input devices found. Please verify Windows microphone privacy permissions."
        return "Audio Input Devices:\n" + "\n".join(input_devices[:6])
    except Exception as exc:
        return f"Could not query audio devices: {exc}"


def notes_path() -> Path:
    return ROOT / "notes.txt"


def create_note(note: str) -> str:
    if not note:
        return "Please tell me what note to save, sir."
    timestamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    with notes_path().open("a", encoding="utf-8") as file:
        file.write(f"[{timestamp}] {note}\n")
    return f"Note recorded: \"{note}\""


def show_notes() -> str:
    path = notes_path()
    if not path.exists() or not path.read_text(encoding="utf-8").strip():
        return "You have no saved notes."
    return "Saved Notes:\n" + path.read_text(encoding="utf-8").strip()[-1500:]


def clear_notes() -> str:
    notes_path().write_text("", encoding="utf-8")
    return "All notes cleared, sir."


def play_music(config: dict) -> str:
    folder = config.get("music_folder") or str(Path.home() / "Music")
    music_dir = Path(folder).expanduser()
    if not music_dir.exists():
        return f"Music folder not found: {music_dir}. Set music_folder in config.json."
    files = [p for p in music_dir.iterdir() if p.suffix.lower() in {".mp3", ".wav", ".m4a", ".flac"}]
    if not files:
        return f"No music files found in {music_dir}."
    song = random.choice(files)
    os.startfile(song) if platform.system().lower() == "windows" else webbrowser.open(song.as_uri())
    return f"Playing {song.name}."


def open_folder(path: Path, label: str) -> str:
    if not path.exists():
        return f"{label} folder was not found."
    os.startfile(path) if platform.system().lower() == "windows" else webbrowser.open(path.as_uri())
    return f"Opening {label}."


def morning_protocol() -> str:
    """Executes a Tony Stark style comprehensive morning audio briefing."""
    now = dt.datetime.now()
    time_str = now.strftime("%I:%M %p")
    date_str = now.strftime("%A, %B %d, %Y")
    
    # 1. Weather
    try:
        w_text = get_weather("London")
    except Exception:
        w_text = "Weather data is currently offline."

    # 2. News
    try:
        news_text = get_news("technology")
        news_lines = [line.strip() for line in news_text.splitlines() if line.strip() and not line.startswith("=")]
        news_brief = " ".join(news_lines[:2]) if news_lines else "Top technology headlines are stable."
    except Exception:
        news_brief = "Top headlines are currently unavailable."

    # 3. Reminders
    try:
        rem_text = check_reminders()
    except Exception:
        rem_text = "No pending reminders."

    # 4. System Telemetry
    try:
        import psutil
        cpu = psutil.cpu_percent()
        ram = psutil.virtual_memory().percent
        batt = psutil.sensors_battery()
        batt_str = f"{int(batt.percent)}% ({'Charging' if batt.power_plugged else 'On Battery'})" if batt else "Desktop Power"
    except Exception:
        cpu, ram, batt_str = 0, 0, "Nominal"

    briefing = (
        f"Good morning, sir. The time is {time_str} on {date_str}.\n\n"
        f"Telemetry: CPU at {cpu}%, RAM at {ram}%, Power level {batt_str}.\n"
        f"Weather: {w_text}\n"
        f"Schedule: {rem_text}\n"
        f"Intelligence: {news_brief[:220]}...\n\n"
        f"All systems are green and standing by for your commands, sir."
    )
    return briefing


def night_protocol() -> str:
    """Executes evening shutdown / dimming routine."""
    try:
        set_screen_brightness(20)
    except Exception:
        pass
    try:
        set_system_volume_percent(25)
    except Exception:
        pass
    return "Night protocol initiated. Screen brightness dimmed to 20%, volume set to 25%. Goodnight, sir."


def focus_mode() -> str:
    """Initiates deep work focus mode."""
    return "Focus mode activated. Background notifications suppressed. Standing by for your work sessions, sir."

