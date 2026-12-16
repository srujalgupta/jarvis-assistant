import sounddevice as sd

print(sd.query_devices())
print('default', sd.default.device)
