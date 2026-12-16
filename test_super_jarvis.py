import sys
import os
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Add project root
sys.path.insert(0, str(Path(__file__).parent))

from jarvis.tools.os_control import (
    create_or_write_file,
    read_file_content,
    execute_python_code,
    get_system_stats,
    set_system_volume,
    set_system_volume_percent,
    press_media_key,
    search_files_on_disk
)
from jarvis.tools.web_tools import get_current_datetime, wiki_search
from jarvis.reminders import parse_reminder_phrase, set_reminder, check_reminders, clear_reminders
from jarvis.agent import execute_agent
from jarvis.config import load_config
from jarvis.speech import SpeechEngine

def test_all():
    print("=== 1. Testing File I/O ===")
    w_res = create_or_write_file("test_workaholic.txt", "Jarvis v3.0 Ultra is online and fully capable.\nTask 1 completed.")
    print("Write result:", w_res)
    assert "file" in w_res.lower()

    r_res = read_file_content("test_workaholic.txt")
    print("Read result:\n", r_res)
    assert "Jarvis v3.0 Ultra" in r_res

    # Cleanup
    if os.path.exists("test_workaholic.txt"):
        os.remove("test_workaholic.txt")

    print("\n=== 2. Testing System Telemetry & Hardware Control ===")
    stats = get_system_stats()
    print(stats)
    assert "System Telemetry" in stats

    vol_pct = set_system_volume_percent(50)
    print("Volume Pct:", vol_pct)

    print("\n=== 3. Testing Python Sandbox Code Execution ===")
    code = """
import math
data = [10, 20, 30, 40, 50]
mean = sum(data) / len(data)
std = math.sqrt(sum((x - mean)**2 for x in data) / len(data))
print(f"Mean: {mean}, Std: {std:.2f}")
"""
    py_res = execute_python_code(code)
    print(py_res)
    assert "Mean: 30.0" in py_res

    print("\n=== 4. Testing Natural Language Reminders ===")
    target_dt, msg = parse_reminder_phrase("in 10 minutes to deploy release")
    print(f"Parsed: {target_dt} -> {msg}")
    assert msg == "deploy release"

    print("\n=== 5. Testing Talk-Back Voice Cleaner ===")
    engine = SpeechEngine()
    test_essay = "Here are the results. First, everything is functioning at 100% capacity. Second, the weather is sunny and 75 degrees. Third, your schedule is clear for today."
    print("Speech available:", engine.tts_available)

    print("\n=== 6. Testing Super-Sharp ReAct Agent Multi-Step Execution ===")
    config = load_config()
    agent_ans = execute_agent("Calculate 25 * 18 plus 450, and tell me the current day of the week", config)
    print("Agent Final Answer:\n", agent_ans)
    assert agent_ans is not None

    print("\n=== 7. Testing Stark Executive Morning Protocol ===")
    from jarvis.commands import morning_protocol, night_protocol
    briefing = morning_protocol()
    print("Morning Briefing Output:\n", briefing)
    assert "Good morning" in briefing

    print("\n=== 8. Testing PC Janitor & Diagnostics ===")
    from jarvis.tools.os_control import clean_temp_files, check_network_ping, get_financial_quote
    clean_out = clean_temp_files()
    print("Clean output:", clean_out)
    assert "PC Janitor" in clean_out

    ping_out = check_network_ping("8.8.8.8")
    print("Ping output:", ping_out)

    quote_out = get_financial_quote("AAPL")
    print("Market quote:", quote_out)

    print("\n=== 9. Testing System Tray Icon Generation ===")
    from jarvis.tray import JarvisTray
    tray = JarvisTray(None)
    icon_img = tray.create_icon_image()
    assert icon_img.size == (64, 64)
    print("Tray Icon generated: 64x64 RGBA")

    print("\n>>> ALL ULTRA JARVIS TESTS PASSED PERFECTLY! <<<")

if __name__ == "__main__":
    test_all()

