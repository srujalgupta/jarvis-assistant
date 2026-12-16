from jarvis.agent import execute_agent
from jarvis.config import load_config

config = load_config()

# Test 1: Ask it to do something safe (open calculator)
print("--- TEST 1: Open Calculator ---")
res1 = execute_agent("Jarvis, open the calculator app", config)
print("Result:", res1)

# Test 2: Ask it to get screen resolution
print("\n--- TEST 2: Screen Resolution ---")
res2 = execute_agent("Can you tell me my screen resolution?", config)
print("Result:", res2)

# Test 3: Ask it to type something
print("\n--- TEST 3: Type text ---")
res3 = execute_agent("Jarvis, open notepad and type 'hello world'", config)
print("Result:", res3)
