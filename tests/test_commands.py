import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from jarvis.commands import (
    handle_command,
    create_note,
    show_notes,
    clear_notes,
    system_info,
    safe_calculate
)
from jarvis.reminders import parse_reminder_phrase, set_reminder, check_reminders, clear_reminders
from jarvis.tools.os_control import get_system_stats, set_system_volume, execute_python_code


class TestJarvisCommands(unittest.TestCase):
    def test_help(self):
        res = handle_command('help')
        self.assertIn('JARVIS', res)
        self.assertIn('Capabilities', res)

    def test_time_date_system(self):
        self.assertIn('The time is', handle_command('time'))
        self.assertIn('Today is', handle_command('date'))
        self.assertIn('System:', system_info())

    def test_system_stats(self):
        stats = get_system_stats()
        self.assertIn('CPU Usage', stats)
        self.assertIn('RAM Memory', stats)

    def test_calculator(self):
        self.assertEqual(safe_calculate('2 + 3 * 4'), 14)
        self.assertIn('The answer is 9', handle_command('calculate 4 + 5'))
        self.assertIsNone(safe_calculate('__import__("os")'))

    @patch('webbrowser.open')
    def test_open_site(self, open_mock):
        result = handle_command('open youtube')
        self.assertIn('Opening youtube', result)
        open_mock.assert_called()

    @patch('webbrowser.open')
    def test_search(self, open_mock):
        result = handle_command('search python')
        self.assertIn('Searching Google', result)
        open_mock.assert_called()

    def test_notes(self):
        clear_notes()
        self.assertIn('Note recorded', create_note('test note'))
        self.assertIn('test note', show_notes())
        self.assertIn('cleared', clear_notes())

    def test_natural_language_reminders(self):
        clear_reminders()
        target_dt, msg = parse_reminder_phrase("in 5 minutes to call Sarah")
        self.assertIsNotNone(target_dt)
        self.assertEqual(msg, "call Sarah")

        target_dt_abs, msg_abs = parse_reminder_phrase("at 16:30 team sync")
        self.assertIsNotNone(target_dt_abs)
        self.assertEqual(msg_abs, "team sync")

        set_res = set_reminder("in 10 minutes to take break")
        self.assertIn("Reminder established", set_res)
        
        reminders_list = check_reminders()
        self.assertIn("take break", reminders_list)

        clear_res = clear_reminders()
        self.assertIn("cleared", clear_res)

    def test_python_sandbox_timeout(self):
        res = execute_python_code("result = 10 * 5")
        self.assertIn("50", res)

        infinite_loop = "while True: pass"
        timeout_res = execute_python_code(infinite_loop, timeout_sec=1)
        self.assertIn("timed out", timeout_res.lower())


if __name__ == '__main__':
    unittest.main()
