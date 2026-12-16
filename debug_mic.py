import sounddevice as sd
import numpy as np
import time

sample_rate = 16000
chunk_ms = 100
chunk_frames = int(sample_rate * (chunk_ms / 1000.0))

print("Testing microphone with sounddevice...")
try:
    with sd.InputStream(samplerate=sample_rate, channels=1, blocksize=chunk_frames, dtype='int16') as stream:
        print("Stream opened. Say something loud!")
        max_amps = []
        for i in range(20): # 2 seconds
            chunk, overflowed = stream.read(chunk_frames)
            amp = np.max(np.abs(chunk))
            max_amps.append(amp)
        print(f"Max amplitudes over 2 seconds: {max_amps}")
        if max(max_amps) == 0:
            print("ERROR: Microphone is picking up absolute silence (zeros).")
        else:
            print(f"SUCCESS: Microphone is picking up audio. Peak amplitude: {max(max_amps)}")
except Exception as e:
    print(f"CRITICAL ERROR: {e}")
