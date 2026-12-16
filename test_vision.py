from jarvis.agent import execute_agent
from jarvis.config import load_config

config = load_config()

print("Testing Vision Agent...")
print("Ask Jarvis: 'What is on my screen?'")
res = execute_agent("Can you tell me what is currently open on my screen?", config)
print("\nResult:")
print(res)
