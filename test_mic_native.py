import sounddevice as sd
import numpy as np
import wave

device_info = sd.query_devices(sd.default.device[0], 'input')
native_rate = int(device_info['default_samplerate'])
print(f"Native microphone sample rate: {native_rate} Hz")

native_channels = int(device_info['max_input_channels'])
print(f"Native microphone channels: {native_channels}")

duration = 4.0 # seconds
frames = int(duration * native_rate)

print(f"Recording {duration} seconds of native float32 audio...")
recording = sd.rec(frames, samplerate=native_rate, channels=native_channels, dtype='float32')
sd.wait()

print("Converting to 16-bit PCM and downmixing to mono...")
# Take only the first channel if it's multi-channel
if native_channels > 1:
    recording = recording[:, 0:1]

# Convert float32 [-1.0, 1.0] to int16 [-32768, 32767]
audio_int16 = (recording * 32767).astype(np.int16)
data = audio_int16.tobytes()

with wave.open("test_recording_native.wav", "wb") as wav_file:
    wav_file.setnchannels(1)
    wav_file.setsampwidth(2)
    wav_file.setframerate(native_rate)
    wav_file.writeframes(data)

print("Saved to test_recording_native.wav. Please play this and see if it's perfectly clear now!")
