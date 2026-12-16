import sounddevice as sd
import numpy as np

def get_best_input_device():
    devices = sd.query_devices()
    for i, d in enumerate(devices):
        if d['max_input_channels'] > 0:
            try:
                host_api = sd.query_hostapis(d['hostapi'])
                api_name = host_api['name'].lower()
                dev_name = d['name'].lower()
                if 'wasapi' in api_name and ('microphone' in dev_name or 'array' in dev_name):
                    return i, int(d['max_input_channels']), int(d['default_samplerate'])
            except Exception:
                pass
    def_id = sd.default.device[0]
    dev = sd.query_devices(def_id)
    return def_id, int(dev['max_input_channels']), int(dev['default_samplerate'])

dev_id, ch, sr = get_best_input_device()
d_info = sd.query_devices(dev_id)
print(f"Selected Device [{dev_id}]: {d_info['name']} | Channels: {ch} | Rate: {sr}")

rec = sd.rec(int(sr * 1.5), samplerate=sr, channels=ch, device=dev_id, dtype='float32')
sd.wait()

peaks = [float(np.max(np.abs(rec[:, c]))) for c in range(ch)]
best_c = int(np.argmax(peaks))
print(f"Channel Peaks: {peaks}")
print(f"Active Voice Channel [{best_c}] Peak: {peaks[best_c]:.6f}")
