from jarvis.config import load_config
from jarvis.ai_providers import transcribe_audio_groq
import os

config = load_config()
groq_key = os.getenv("GROQ_API_KEY") or config.get("groq_api_key")

print("Testing Whisper Transcription on test_recording_native.wav...")
text = transcribe_audio_groq("test_recording_native.wav", config, groq_key)
print("Transcription result:", text)
