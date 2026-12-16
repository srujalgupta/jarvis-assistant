import jarvis.speech
engine = jarvis.speech.SpeechEngine()
import traceback

print("Testing VAD + wav save...")
text, err = engine.listen()
print("Result:", text)
print("Error:", err)
