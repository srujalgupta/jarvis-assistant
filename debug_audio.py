from jarvis.speech import SpeechEngine
import time

print("Testing SpeechEngine initialization...")
engine = SpeechEngine()

print("Testing TTS...")
engine.say("Testing audio output.")
print("TTS test complete.")

print("\nTesting listen(). Speak into the mic for 3 seconds...")
text, error = engine.listen()
print(f"Result: {text}")
if error:
    print(f"Error: {error}")

print("\nDone.")
