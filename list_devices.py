import sounddevice as sd

print("--- Audio Devices ---")
print(sd.query_devices())

default_in = sd.default.device[0]
print(f"\nDefault Input Device ID: {default_in}")
print(f"Default Input Device Info:\n{sd.query_devices(default_in, 'input')}")
