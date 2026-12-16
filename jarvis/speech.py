from __future__ import annotations

import tempfile
import wave
import re
import threading
import queue
import time
import os
import subprocess
import collections
import winsound
from typing import Optional, Callable, Tuple

import sounddevice as sd
import numpy as np

from jarvis.config import ROOT, load_config
from jarvis.logger import get_logger
import hashlib
import asyncio
import ctypes
from pathlib import Path

logger = get_logger(__name__)

VOICE_CACHE_DIR = ROOT / ".cache" / "speech"
VOICE_CACHE_DIR.mkdir(parents=True, exist_ok=True)


def play_audio_file(file_path: str) -> bool:
    """Plays audio file using native Windows MCI with PowerShell fallback."""
    try:
        abs_path = os.path.abspath(file_path)
        alias = f"jarvis_speech_{int(time.time()*1000)}"
        mci = ctypes.windll.winmm.mciSendStringW
        res1 = mci(f'open "{abs_path}" type mpegvideo alias {alias}', None, 0, 0)
        res2 = mci(f'play {alias} wait', None, 0, 0)
        mci(f'close {alias}', None, 0, 0)
        if res1 == 0 and res2 == 0:
            return True
    except Exception as e:
        logger.debug("MCI audio playback failed: %s", e)

    # Fallback to PowerShell MediaPlayer
    try:
        abs_esc = os.path.abspath(file_path).replace("'", "''")
        cmd = f"Add-Type -AssemblyName PresentationCore; $p = New-Object System.Windows.Media.MediaPlayer; $p.Open('{abs_esc}'); $p.Play(); Start-Sleep -Milliseconds 2500"
        proc = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd], capture_output=True, timeout=5)
        if proc.returncode == 0:
            return True
    except Exception:
        pass

    return False

# Broad wake word recognition supporting various accents & phonetic variations
WAKE_WORDS = [
    "jarvis", "hey jarvis", "jarvise", "hey jarvise", "javis", "hey javis",
    "computer", "ok jarvis", "hi jarvis", "hello jarvis", "wake up jarvis", "javes"
]

# Comprehensive filter for Whisper phantom hallucinations on silence or background noise
HALLUCINATIONS = {
    "thank you", "thank you.", "thank you very much", "thank you very much.",
    "thanks for watching", "thanks for watching.", "thanks for listening", "thanks for listening.",
    "you", "you.", "bye", "bye.", "bye bye", "bye-bye", "okay", "ok", "okay.", "ok.",
    "subtitles", "subtitles by", "subtitles by amara.org", "amara.org",
    "i'm sorry", "sorry", "like and subscribe", "please subscribe",
    "see you soon", "see you next time", "the end", "the end.",
    "goodbye", "goodbye.", "watching", "silence", "mb",
    "[music]", "[applause]", "[blank_audio]", "[laughter]",
    "so", "yeah", "yes", "no", "very much", "very much.",
    "what the dickadogemm", "meaning"
}


def play_chime(sound_type: str = "listen") -> None:
    """Plays subtle audio confirmation feedback."""
    try:
        if sound_type == "listen":
            winsound.Beep(1300, 80)
        elif sound_type == "wake":
            winsound.Beep(1200, 60)
            winsound.Beep(1600, 100)
        elif sound_type == "done":
            winsound.Beep(1500, 70)
    except Exception:
        pass


def get_best_input_device() -> tuple[int, int, int]:
    """Finds the optimal Windows input device (prefers high-fidelity WASAPI)."""
    devices = sd.query_devices()
    for i, d in enumerate(devices):
        if d['max_input_channels'] > 0:
            try:
                host_api = sd.query_hostapis(d['hostapi'])
                api_name = host_api['name'].lower()
                dev_name = d['name'].lower()
                if 'wasapi' in api_name and ('microphone' in dev_name or 'array' in dev_name):
                    logger.info("Selected WASAPI Input Device [%d]: %s", i, d['name'])
                    return i, int(d['max_input_channels']), int(d['default_samplerate'])
            except Exception:
                pass
                
    default_id = sd.default.device[0]
    dev = sd.query_devices(default_id)
    logger.info("Selected Default Input Device [%d]: %s", default_id, dev['name'])
    return default_id, int(dev['max_input_channels']), int(dev['default_samplerate'])


class SpeechEngine:
    def __init__(self, on_command_callback: Optional[Callable[[str], None]] = None):
        self.config = load_config()
        self.on_command = on_command_callback
        self.tts_queue: queue.Queue = queue.Queue()
        self.is_speaking = False
        self.is_muted = False
        self.manual_listening = False
        
        # Default to Wake-Word Only mode to prevent background noise triggers
        self.always_listen_mode = self.config.get("always_listen", False)
        self.follow_up_until = 0.0
        self.follow_up_duration = 8.0 # 8-second conversational follow-up window
        
        self.tts_available = self.config.get("voice_enabled", True)
        self.current_volume = 0.0
        
        # Adaptive VAD parameters
        self.base_speech_threshold = float(self.config.get("speech_threshold", 0.015))
        self.ambient_noise_floor = 0.005
        
        # Audio stream setup
        self.dev_id, self.channels, self.sample_rate = get_best_input_device()
        self.block_size = int(self.sample_rate * 0.05) # 50ms chunks
        
        # Streaming VAD buffers
        self.preroll_chunks = collections.deque(maxlen=10) # 0.5s preroll
        self.speech_chunks = []
        self.state = "IDLE" # IDLE, RECORDING
        self.silence_chunks = 0
        self.silence_cutoff_chunks = 20 # ~1000ms silence = End of Speech
        
        # Start dedicated COM-safe TTS worker thread
        if self.tts_available:
            self._tts_thread = threading.Thread(target=self._tts_worker, daemon=True)
            self._tts_thread.start()

        # Start continuous Siri-style streaming InputStream
        self.stream = None
        self._start_stream()

    def _start_stream(self) -> None:
        try:
            self.stream = sd.InputStream(
                device=self.dev_id,
                channels=self.channels,
                samplerate=self.sample_rate,
                blocksize=self.block_size,
                dtype='float32',
                callback=self._audio_callback
            )
            self.stream.start()
            logger.info("Siri-Grade Streaming VAD active on device %d (sr=%d, ch=%d)", self.dev_id, self.sample_rate, self.channels)
        except Exception as e:
            logger.error("Failed to start audio stream: %s", e)

    def _audio_callback(self, indata, frames, time_info, status) -> None:
        if self.is_speaking:
            return

        # Multi-channel auto-detect: select active vocal channel
        if self.channels > 1:
            ch_peaks = [np.max(np.abs(indata[:, c])) for c in range(self.channels)]
            best_c = int(np.argmax(ch_peaks))
            mono_chunk = indata[:, best_c].copy()
        else:
            mono_chunk = indata[:, 0].copy()

        rms = float(np.sqrt(np.mean(np.square(mono_chunk))))
        self.current_volume = min(1.0, rms * 4.0)

        # Smooth dynamic noise floor tracking
        self.ambient_noise_floor = 0.96 * self.ambient_noise_floor + 0.04 * rms
        dynamic_threshold = max(self.base_speech_threshold, self.ambient_noise_floor * 2.2)

        # 1. State: IDLE
        if self.state == "IDLE":
            self.preroll_chunks.append(mono_chunk)
            # Trigger recording on real speech energy or manual click
            if rms > dynamic_threshold or self.manual_listening:
                self.state = "RECORDING"
                self.speech_chunks = list(self.preroll_chunks)
                self.speech_chunks.append(mono_chunk)
                self.silence_chunks = 0
                logger.info("Speech detected (RMS: %.4f vs thresh: %.4f). Recording utterance...", rms, dynamic_threshold)

        # 2. State: RECORDING
        elif self.state == "RECORDING":
            self.speech_chunks.append(mono_chunk)
            if rms < dynamic_threshold:
                self.silence_chunks += 1
            else:
                self.silence_chunks = 0

            # Dynamic End-of-Speech Cutoff (1000ms silence or 10s max duration)
            max_chunks = int(self.sample_rate * 10.0 / self.block_size)
            if self.silence_chunks >= self.silence_cutoff_chunks or len(self.speech_chunks) >= max_chunks:
                logger.info("End of Speech detected (%d ms silence). Processing audio...", self.silence_chunks * 50)
                self.state = "IDLE"
                was_manual = self.manual_listening
                self.manual_listening = False
                audio_to_process = np.concatenate(self.speech_chunks)
                self.speech_chunks = []
                self.preroll_chunks.clear()
                threading.Thread(target=self._transcribe_and_dispatch, args=(audio_to_process, was_manual), daemon=True).start()

    def _transcribe_and_dispatch(self, audio_mono: np.ndarray, was_manual: bool = False) -> None:
        try:
            # 1. Pre-screening: Duration check (ignore < 0.6s)
            duration_sec = len(audio_mono) / self.sample_rate
            if duration_sec < 0.6:
                logger.debug("Audio duration too short (%.2fs), dropping phantom sound.", duration_sec)
                return

            # 2. Pre-screening: Energy check (RMS and Peak)
            mean_rms = float(np.sqrt(np.mean(np.square(audio_mono))))
            peak = float(np.max(np.abs(audio_mono)))
            if not was_manual and (mean_rms < 0.006 or peak < 0.018):
                logger.debug("Audio energy too low (RMS: %.4f, Peak: %.4f), dropping ambient noise.", mean_rms, peak)
                return

            # 3. Controlled normalization
            if peak > 0.03:
                audio_norm = audio_mono / peak * 0.90
            else:
                audio_norm = audio_mono

            # Downsample to 16kHz for whisper
            if self.sample_rate == 48000:
                audio_16k = audio_norm[::3]
                sr = 16000
            elif self.sample_rate == 44100:
                audio_16k = audio_norm[::3] # approximate
                sr = 14700
            else:
                audio_16k = audio_norm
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

            from jarvis.ai_providers import transcribe_audio_groq
            groq_key = os.getenv("GROQ_API_KEY") or self.config.get("groq_api_key")
            
            transcription = None
            if groq_key:
                transcription = transcribe_audio_groq(temp_path, self.config, groq_key)

            if not transcription:
                try:
                    import speech_recognition as sr_lib
                    recognizer = sr_lib.Recognizer()
                    with sr_lib.AudioFile(temp_path) as source:
                        audio_d = recognizer.record(source)
                        transcription = recognizer.recognize_google(audio_d)
                except Exception:
                    pass

            try:
                os.remove(temp_path)
            except Exception:
                pass

            if not transcription or len(re.sub(r'[\W_]', '', transcription)) < 2:
                return

            text = transcription.strip()
            lower = text.lower()
            logger.info("Transcribed stream text: '%s'", text)

            # 4. Anti-Hallucination Filtering
            clean_check = re.sub(r'[^\w\s]', '', lower).strip()
            if clean_check in HALLUCINATIONS or lower in HALLUCINATIONS:
                logger.info("Filtered Whisper hallucination: '%s'", text)
                return

            # Check single short words
            words = clean_check.split()
            if len(words) == 1 and len(words[0]) < 3 and words[0] not in {"hi", "ok", "go", "no"}:
                logger.info("Filtered short noise transcription: '%s'", text)
                return

            # Check repetitive looping words (e.g. "I don't know. I don't know. I don't know.")
            if len(words) >= 4:
                unique_words = set(words)
                if len(unique_words) <= 2:
                    logger.info("Filtered repetitive loop text: '%s'", text)
                    return

            is_follow_up = time.time() < self.follow_up_until
            wake_matched = False
            clean_cmd = text

            for w in WAKE_WORDS:
                pattern = rf'\b{re.escape(w)}\b'
                if re.search(pattern, lower):
                    wake_matched = True
                    command = re.sub(pattern, '', lower, flags=re.IGNORECASE).strip()
                    command = re.sub(r'^[,\s\-]+|[,\s\-]+$', '', command).strip()
                    clean_cmd = command if len(re.sub(r'[\W_]', '', command)) >= 2 else "hello"
                    break

            # 5. Dispatch Decision:
            # Only dispatch if wake word matched, manual click, inside follow-up window, or explicitly Always-On
            if self.always_listen_mode or wake_matched or is_follow_up or was_manual:
                cmd_to_run = clean_cmd if wake_matched else text
                logger.info("Dispatching voice command -> '%s' (wake=%s, follow_up=%s, manual=%s, always=%s)",
                            cmd_to_run, wake_matched, is_follow_up, was_manual, self.always_listen_mode)
                play_chime("wake" if (wake_matched or was_manual) else "done")
                self.follow_up_until = time.time() + self.follow_up_duration
                if self.on_command:
                    self.on_command(cmd_to_run)
            else:
                logger.debug("Speech ignored (wake word not detected): '%s'", text)

        except Exception as e:
            logger.error("Transcription & dispatch error: %s", e)

    def toggle_always_listen(self) -> bool:
        """Toggles between ALWAYS LISTEN mode and WAKE-WORD ONLY mode."""
        self.always_listen_mode = not self.always_listen_mode
        self.follow_up_until = time.time() + self.follow_up_duration if self.always_listen_mode else 0.0
        return self.always_listen_mode

    def trigger_manual_listen(self) -> None:
        """Called when MIC button or hotkey is clicked (starts instant recording)."""
        play_chime("listen")
        self.manual_listening = True
        self.follow_up_until = time.time() + self.follow_up_duration

    def _tts_worker(self) -> None:
        """Dedicated COM-safe TTS worker thread with Edge-TTS, winsound, and SAPI.SpVoice fallback."""
        try:
            ctypes.windll.ole32.CoInitialize(None)
        except Exception:
            pass

        while True:
            try:
                text = self.tts_queue.get()
                if text is None:
                    break
                if not self.is_muted and text:
                    self.is_speaking = True
                    spoken = False
                    
                    # 1. Primary: Edge-TTS Neural Butler Voice -> WAV -> winsound
                    voice_engine = self.config.get("voice_engine", "edge-tts")
                    if voice_engine == "edge-tts":
                        try:
                            import edge_tts
                            import pydub
                            voice = self.config.get("edge_tts_voice", "en-GB-RyanNeural")
                            cache_key = hashlib.md5(f"{voice}_{text}".encode("utf-8")).hexdigest()
                            mp3_path = VOICE_CACHE_DIR / f"{cache_key}.mp3"
                            wav_path = VOICE_CACHE_DIR / f"{cache_key}.wav"
                            
                            if not wav_path.exists() or wav_path.stat().st_size < 1000:
                                loop = asyncio.new_event_loop()
                                asyncio.set_event_loop(loop)
                                communicate = edge_tts.Communicate(text, voice)
                                loop.run_until_complete(communicate.save(str(mp3_path)))
                                loop.close()

                                seg = pydub.AudioSegment.from_file(str(mp3_path))
                                seg.export(str(wav_path), format="wav")

                            if wav_path.exists() and wav_path.stat().st_size > 1000:
                                winsound.PlaySound(str(wav_path), winsound.SND_FILENAME)
                                spoken = True
                        except Exception as edge_err:
                            logger.warning("Edge-TTS speech error, trying SAPI fallback: %s", edge_err)

                    # 2. Fallback: Direct Windows Native SAPI.SpVoice (COM)
                    if not spoken:
                        try:
                            import win32com.client
                            speaker = win32com.client.Dispatch("SAPI.SpVoice")
                            speaker.Rate = 1
                            speaker.Speak(text)
                            spoken = True
                        except Exception as sapi_err:
                            logger.warning("Direct SAPI.SpVoice failed, trying pyttsx3: %s", sapi_err)
                            try:
                                import pyttsx3
                                py_engine = pyttsx3.init()
                                py_engine.setProperty("rate", int(self.config.get("voice_rate", 180)))
                                py_engine.say(text)
                                py_engine.runAndWait()
                                spoken = True
                            except Exception as py_err:
                                logger.error("All TTS fallbacks failed: %s", py_err)

                    time.sleep(0.3)
                    self.is_speaking = False
                    self.follow_up_until = time.time() + self.follow_up_duration
                self.tts_queue.task_done()
            except Exception as e:
                logger.error("TTS worker exception: %s", e)
                self.is_speaking = False

    def toggle_mute(self) -> bool:
        """Toggles TTS talk-back voice output on or off."""
        self.is_muted = not self.is_muted
        return not self.is_muted

    def say(self, text: str) -> None:
        """Enqueues text for safe vocalization."""
        if self.is_muted or not self.tts_available or not text:
            return
        cleaned = self._clean_for_speech(text)
        if cleaned:
            self.tts_queue.put(cleaned)

    def say_talkback(self, text: str) -> None:
        """Shortens long text to a crisp, conversational voice summary for the butler talk-back."""
        if self.is_muted or not self.tts_available or not text:
            return
        lines = [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("=")]
        combined = " ".join(lines[:3]) if lines else text
        sentences = [s.strip() for s in re.split(r'[\.\!\?]\s+', combined) if s.strip()]
        if len(sentences) > 2:
            voice_summary = ". ".join(sentences[:2]) + "."
        else:
            voice_summary = combined
        self.say(voice_summary)

    def _clean_for_speech(self, text: str) -> str:
        """Clean markdown, links, degree symbols, and code blocks for smooth natural speech."""
        text = re.sub(r'```.*?```', 'code block omitted', text, flags=re.DOTALL)
        text = re.sub(r'https?://\S+', '', text)
        text = text.replace("°F", " degrees Fahrenheit").replace("°C", " degrees Celsius").replace("%", " percent")
        text = text.replace("—", " - ").replace("–", " - ").replace('“', '"').replace('”', '"').replace("’", "'")
        text = re.sub(r'[\*\_`\#\>\[\]\{\}\|•]', ' ', text)
        text = re.sub(r'[^\x00-\x7F]+', ' ', text)  # Strip stray unicode emojis for clean speech
        text = re.sub(r'\s+', ' ', text).strip()
        if text and not text.endswith(('.', '!', '?')):
            text += '.'
        return text

    def register_global_hotkey(self, callback: Callable[[], None]) -> None:
        """Listens in background for Ctrl+Shift+J to summon Jarvis."""
        def hotkey_loop():
            try:
                import ctypes
                from ctypes import wintypes

                user32 = ctypes.windll.user32
                HOTKEY_ID = 1
                MOD_CONTROL = 0x0002
                MOD_SHIFT = 0x0004
                VK_J = 0x4A

                if not user32.RegisterHotKey(None, HOTKEY_ID, MOD_CONTROL | MOD_SHIFT, VK_J):
                    logger.warning("Could not register global hotkey Ctrl+Shift+J")
                    return

                logger.info("Global hotkey Ctrl+Shift+J registered.")
                msg = wintypes.MSG()
                while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
                    if msg.message == 0x0312:  # WM_HOTKEY
                        callback()
                    user32.TranslateMessage(ctypes.byref(msg))
                    user32.DispatchMessageW(ctypes.byref(msg))
            except Exception as e:
                logger.warning("Global hotkey failed to initialize: %s", e)

        thread = threading.Thread(target=hotkey_loop, daemon=True)
        thread.start()
