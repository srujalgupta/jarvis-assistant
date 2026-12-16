import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import sounddevice
import numpy
import speech_recognition
import pyttsx3
from jarvis.speech import SpeechEngine

engine = SpeechEngine()
print("voice imports ok")
print("tts_available=", engine.tts_available)
