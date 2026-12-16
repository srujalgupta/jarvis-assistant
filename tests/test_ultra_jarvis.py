import os
import sys
import unittest
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent))

from jarvis.config import load_config
from jarvis.tools.os_control import (
    create_or_write_file,
    read_file_content,
    execute_python_code,
    get_system_stats,
    set_clipboard,
    get_clipboard,
    set_system_volume,
    set_system_volume_percent,
    search_files_on_disk
)
from jarvis.tools.web_tools import (
    get_current_datetime,
    wiki_search,
    web_search
)
from jarvis.reminders import parse_reminder_phrase, set_reminder, check_reminders, clear_reminders
from jarvis.speech import SpeechEngine
from jarvis.agent import execute_agent, extract_json


class TestJarvisUltraSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = load_config()

    def test_01_os_file_io(self):
        filename = "test_ultra_file.txt"
        w_res = create_or_write_file(filename, "Jarvis Ultra Test Content Line 1\n")
        self.assertIn("file", w_res.lower())
        
        r_res = read_file_content(filename)
        self.assertIn("Jarvis Ultra Test Content", r_res)

        if os.path.exists(filename):
            os.remove(filename)

    def test_02_system_stats(self):
        stats = get_system_stats()
        self.assertIn("CPU Usage", stats)
        self.assertIn("RAM Memory", stats)
        self.assertIn("Primary Storage", stats)

    def test_03_clipboard_operations(self):
        test_str = "Stark_Industries_Passcode_9941"
        set_clipboard(test_str)
        retrieved = get_clipboard()
        self.assertIn(test_str, retrieved)

    def test_04_python_sandbox_execution(self):
        code = """
nums = [2, 4, 6, 8, 10]
result = sum(nums) * 2
print(f"Computed: {result}")
"""
        out = execute_python_code(code)
        self.assertIn("Computed: 60", out)

    def test_05_volume_controls(self):
        res_up = set_system_volume("up")
        self.assertIn("volume", res_up.lower())
        res_pct = set_system_volume_percent(50)
        self.assertIn("50%", res_pct)

    def test_06_web_tools(self):
        dt_str = get_current_datetime()
        self.assertIn("Current Date & Time", dt_str)

        wiki = wiki_search("Python (programming language)")
        self.assertTrue(len(wiki) > 20)

    def test_07_natural_reminders(self):
        clear_reminders()
        target_dt, msg = parse_reminder_phrase("in 15 minutes to run diagnostics")
        self.assertIsNotNone(target_dt)
        self.assertEqual(msg, "run diagnostics")

        set_msg = set_reminder("in 2 hours to update firmware")
        self.assertIn("Reminder established", set_msg)
        
        active = check_reminders()
        self.assertIn("update firmware", active)

        clear_res = clear_reminders()
        self.assertIn("cleared", clear_res)

    def test_08_speech_talkback_cleaner(self):
        engine = SpeechEngine()
        raw = "```python\nprint('hello')\n``` Check https://google.com for **details** & updates."
        cleaned = engine._clean_for_speech(raw)
        self.assertNotIn("```", cleaned)
        self.assertNotIn("https://", cleaned)
        self.assertNotIn("**", cleaned)

    def test_09_json_extractor(self):
        sample = 'Here is the action:\n```json\n{"thought": "I should search", "action": "web_search", "kwargs": {"query": "AI"}}\n```'
        parsed = extract_json(sample)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.get("action"), "web_search")

    def test_10_react_agent_execution(self):
        steps_logged = []
        def step_tracker(step_text):
            steps_logged.append(step_text)

        command = "Calculate (150 * 4) - 200, and tell me the current day"
        response = execute_agent(command, self.config, step_callback=step_tracker)
        self.assertIsNotNone(response)
        self.assertTrue(len(response) > 5)

    def test_11_morning_protocol(self):
        from jarvis.commands import morning_protocol, night_protocol, focus_mode
        briefing = morning_protocol()
        self.assertIn("Good morning", briefing)
        self.assertIn("Telemetry", briefing)
        
        night_res = night_protocol()
        self.assertIn("Night protocol", night_res)
        
        focus_res = focus_mode()
        self.assertIn("Focus mode", focus_res)

    def test_12_pc_janitor_tools(self):
        from jarvis.tools.os_control import clean_temp_files, check_network_ping
        clean_res = clean_temp_files()
        self.assertIn("PC Janitor", clean_res)

        ping_res = check_network_ping("8.8.8.8")
        self.assertTrue("Network active" in ping_res or "Internet" in ping_res or "Ping" in ping_res or "ping" in ping_res.lower())

    def test_13_file_organizer(self):
        import tempfile
        import shutil
        from jarvis.tools.os_control import organize_directory
        
        tmp_dir = Path(tempfile.mkdtemp())
        (tmp_dir / "invoice.pdf").touch()
        (tmp_dir / "photo.jpg").touch()
        (tmp_dir / "setup.exe").touch()

        org_res = organize_directory(str(tmp_dir))
        self.assertIn("organized", org_res.lower())
        self.assertTrue((tmp_dir / "Documents" / "invoice.pdf").exists())
        self.assertTrue((tmp_dir / "Images" / "photo.jpg").exists())
        self.assertTrue((tmp_dir / "Installers" / "setup.exe").exists())
        
        shutil.rmtree(tmp_dir)

    def test_14_financial_quotes(self):
        from jarvis.tools.os_control import get_financial_quote
        quote = get_financial_quote("AAPL")
        self.assertTrue("AAPL" in quote or "Could not" in quote)

    def test_15_tray_icon_generation(self):
        from jarvis.tray import JarvisTray
        tray = JarvisTray(None)
        img = tray.create_icon_image()
        self.assertEqual(img.size, (64, 64))

    def test_16_command_router_new_intents(self):
        from jarvis.commands import handle_command
        self.assertIn("Good morning", handle_command("morning briefing"))
        self.assertIn("Night protocol", handle_command("goodnight jarvis"))
        self.assertIn("Focus mode", handle_command("focus mode"))
        self.assertIn("PC Janitor", handle_command("clean temp files"))


if __name__ == '__main__':
    unittest.main()

