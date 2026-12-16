import sounddevice as sd
import numpy as np
import wave

sample_rate = 44100
duration = 4.0 # seconds
frames = int(duration * sample_rate)

print(f"Recording {duration} seconds of audio directly...")
recording = sd.rec(frames, samplerate=sample_rate, channels=1, dtype='int16')
sd.wait()

data = recording.tobytes()
with wave.open("test_recording.wav", "wb") as wav_file:
    wav_file.setnchannels(1)
    wav_file.setsampwidth(2)
    wav_file.setframerate(sample_rate)
    wav_file.writeframes(data)

print("Saved to test_recording.wav. Please play this file and check if you can hear your voice clearly.")
