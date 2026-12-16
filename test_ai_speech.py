from jarvis.config import load_config
from jarvis.ai_providers import ask_ai, ask_groq_ai
import os

config = load_config()
groq_key = os.getenv("GROQ_API_KEY") or config.get("groq_api_key")

print("1. Testing Groq Chat...")
res = ask_groq_ai("Hello, reply with 'Groq online'", config, groq_key)
print("Groq Chat Result:", res)

print("\n2. Testing ask_ai fallback chain...")
ai_res = ask_ai("Hello, what is 2+2?", config)
print("ask_ai Result:", ai_res)
