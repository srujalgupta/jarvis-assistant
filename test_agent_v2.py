from jarvis.agent import execute_agent
from jarvis.config import load_config
from jarvis.tools.web_tools import web_search
from jarvis.tools.os_control import get_screen_info, set_clipboard, get_clipboard

config = load_config()

print("========================================")
print("1. Testing OS Tools & Clipboard...")
print("========================================")
screen = get_screen_info()
print("Screen info:", screen)

set_res = set_clipboard("Jarvis V2 Test String")
print(set_res)
clip_val = get_clipboard()
print("Retrieved:", clip_val)

print("\n========================================")
print("2. Testing Web Search Tool...")
print("========================================")
search_res = web_search("Python latest release version")
print("Search Output snippet:\n", search_res[:300])

print("\n========================================")
print("3. Testing ReAct Agent with Step Callback...")
print("========================================")
def on_step(msg):
    print("  [STEP CALLBACK]:", msg)

res = execute_agent("Search the web for the current year and copy the year to my clipboard", config, step_callback=on_step)
print("\nFinal Agent Response:\n", res)
print("========================================")
