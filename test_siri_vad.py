import sounddevice as sd
import numpy as np
import collections
import time
import threading
import wave
import tempfile
import os

from jarvis.config import load_config
from jarvis.ai_providers import transcribe_audio_groq

class SiriStreamingVAD:
    def __init__(self, on_command_callback):
        self.on_command = on_command_callback
        self.config = load_config()
        self.is_speaking = False
        self.is_listening = False
        
        # Audio stream parameters
        self.dev_id, self.channels, self.sample_rate = self._get_device()
        self.block_size = int(self.sample_rate * 0.05) # 50ms chunks
        
        # Buffers
        self.preroll_chunks = collections.deque(maxlen=10) # 0.5s preroll
        self.speech_chunks = []
        self.state = "IDLE" # IDLE, RECORDING
        self.silence_chunks = 0
        self.speech_threshold = 0.012
        self.silence_cutoff_chunks = 14 # 14 * 50ms = 700ms silence
        
        # Start stream
        self.stream = sd.InputStream(
            device=self.dev_id,
            channels=self.channels,
            samplerate=self.sample_rate,
            blocksize=self.block_size,
            dtype='float32',
            callback=self._audio_callback
        )
        self.stream.start()
        print(f"SiriStreamingVAD running on device {self.dev_id} (sr={self.sample_rate}, ch={self.channels})")

    def _get_device(self):
        devices = sd.query_devices()
        for i, d in enumerate(devices):
            if d['max_input_channels'] > 0:
                host_api = sd.query_hostapis(d['hostapi'])
                if 'wasapi' in host_api['name'].lower() and ('microphone' in d['name'].lower() or 'array' in d['name'].lower()):
                    return i, int(d['max_input_channels']), int(d['default_samplerate'])
        def_id = sd.default.device[0]
        dev = sd.query_devices(def_id)
        return def_id, int(dev['max_input_channels']), int(dev['default_samplerate'])

    def _audio_callback(self, indata, frames, time_info, status):
        if self.is_speaking:
            return

        # Pick active voice channel
        if self.channels > 1:
            ch_peaks = [np.max(np.abs(indata[:, c])) for c in range(self.channels)]
            best_c = int(np.argmax(ch_peaks))
            mono_chunk = indata[:, best_c].copy()
        else:
            mono_chunk = indata[:, 0].copy()

        rms = float(np.sqrt(np.mean(np.square(mono_chunk))))

        if self.state == "IDLE":
            self.preroll_chunks.append(mono_chunk)
            if rms > self.speech_threshold:
                print(f"\n[VAD] Speech Detected! (RMS: {rms:.4f}) -> Start Recording")
                self.state = "RECORDING"
                self.speech_chunks = list(self.preroll_chunks)
                self.speech_chunks.append(mono_chunk)
                self.silence_chunks = 0

        elif self.state == "RECORDING":
            self.speech_chunks.append(mono_chunk)
            if rms < self.speech_threshold:
                self.silence_chunks += 1
            else:
                self.silence_chunks = 0

            # Max duration 8 seconds or silence cutoff 700ms
            if self.silence_chunks >= self.silence_cutoff_chunks or len(self.speech_chunks) > (self.sample_rate * 8 / self.block_size):
                print(f"[VAD] End of Speech Detected (Silence: {self.silence_chunks * 50}ms). Total audio: {len(self.speech_chunks) * 0.05:.1f}s")
                self.state = "IDLE"
                audio_to_process = np.concatenate(self.speech_chunks)
                self.speech_chunks = []
                self.preroll_chunks.clear()
                threading.Thread(target=self._transcribe_and_dispatch, args=(audio_to_process,), daemon=True).start()

    def _transcribe_and_dispatch(self, audio_mono):
        try:
            # Downsample from 48kHz to 16kHz if needed
            if self.sample_rate == 48000:
                audio_16k = audio_mono[::3]
                sr = 16000
            else:
                audio_16k = audio_mono
                sr = self.sample_rate

            audio_int16 = (audio_16k * 32767).astype(np.int16)
            data = audio_int16.tobytes()

            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
                temp_path = temp_file.name

            with wave.open(temp_path, "wb") as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(sr)
                wav_file.writeframes(data)

            groq_key = os.getenv("GROQ_API_KEY") or self.config.get("groq_api_key")
            text = transcribe_audio_groq(temp_path, self.config, groq_key)
            try:
                os.remove(temp_path)
            except Exception:
                pass

            if text and len(text.strip()) > 1:
                print(f"[Transcribed]: '{text}'")
                self.on_command(text.strip())
        except Exception as e:
            print(f"[Transcription Error]: {e}")

if __name__ == "__main__":
    def handle_test(cmd):
        print(f">>> DISPATCHED COMMAND: {cmd} <<<")

    vad = SiriStreamingVAD(handle_test)
    print("Testing Siri Streaming VAD for 4 seconds...")
    time.sleep(4.0)
    vad.stream.stop()
    vad.stream.close()
    print("Test finished successfully!")
