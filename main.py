from __future__ import annotations

import queue
import threading
import time
import math
import ctypes
import tkinter as tk
from tkinter import messagebox, scrolledtext
from pathlib import Path

from jarvis.commands import HELP_TEXT, handle_command
from jarvis.config import ROOT, load_config
from jarvis.logger import get_logger
from jarvis.speech import SpeechEngine, play_chime
from jarvis.reminders import start_reminder_thread
from jarvis.tools.os_control import set_clipboard
from jarvis.tray import JarvisTray

logger = get_logger(__name__)


def set_dark_titlebar(window: tk.Tk):
    """Enables Windows 10/11 native dark mode title bar."""
    try:
        window.update()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        DWMWA_USE_IMMERSIVE_DARK_MODE = 20
        value = ctypes.c_int(2)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(value), ctypes.sizeof(value)
        )
    except Exception:
        pass


class JarvisApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.config = load_config()
        self.name = self.config.get("assistant_name", "Jarvis")
        
        # Window setup with standard title bar and taskbar presence
        self.root.title(f"{self.name} AI Desktop Assistant v3.0 Ultra")
        
        # Calculate screen position (right side of primary display)
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        win_w = 540
        win_h = min(800, screen_h - 80)
        pos_x = max(40, screen_w - win_w - 40)
        pos_y = 35
        
        self.root.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        self.root.minsize(460, 580)
        self.root.configure(bg="#04070d")

        # Make titlebar dark on Windows
        set_dark_titlebar(self.root)

        # Core State
        self.always_on_top = False
        self.is_reasoning = False
        self.visualizer_phase = 0.0
        self.last_ai_response = ""
        self.last_battery_alert_time = 0.0

        # Event Queue
        self.events: queue.Queue = queue.Queue()

        # Core Siri-Grade Streaming Engine
        self.speech = SpeechEngine(on_command_callback=self._voice_command_callback)
        self.speech.register_global_hotkey(self._hotkey_summon)

        # Build Extraordinary HUD UI
        self._build_ui()

        # Background System Tray Daemon
        self.tray = JarvisTray(self)
        self.tray.start()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close_window)

        # Background services
        start_reminder_thread(self.say_alert, self.root)

        # Optional Face Monitor
        try:
            from jarvis.face_recognition import FaceMonitor
            self.face_monitor = FaceMonitor(self._face_event_callback)
            self.face_monitor.start()
        except Exception:
            self.face_monitor = None
            logger.info("FaceMonitor disabled (OpenCV camera optional).")

        # Start animation visualizer, telemetry poller & event loops
        self._animate_visualizer()
        self._poll_telemetry()
        self.root.after(100, self.process_events)

        voice_status = "Edge-TTS Neural Voice" if self.speech.tts_available else "Text-Only"
        mode_str = "Continuous Listening" if self.speech.always_listen_mode else "Wake-Word Mode ('Hey Jarvis')"
        self.say(f"Jarvis AI Online ({voice_status}, {mode_str}). Press Ctrl+Shift+J or speak 'Hey Jarvis'.")

    def _hotkey_summon(self) -> None:
        """Summons the assistant and triggers listening on Ctrl+Shift+J."""
        self.events.put(("summon", None))

    def _face_event_callback(self, event_type: str) -> None:
        self.events.put(("face_event", event_type))

    def _voice_command_callback(self, command: str) -> None:
        """Streaming VAD callback when wake word or active command is spoken."""
        self.events.put(("heard", command))

    def _agent_step_callback(self, step_text: str) -> None:
        """Pushes real-time agent reasoning/tool actions into event queue."""
        self.events.put(("agent_step", step_text))

    def _build_ui(self) -> None:
        # Header banner
        header = tk.Frame(self.root, bg="#04070d")
        header.pack(fill=tk.X, padx=16, pady=(12, 4))

        title_box = tk.Frame(header, bg="#04070d")
        title_box.pack(side=tk.LEFT)

        title = tk.Label(title_box, text="J.A.R.V.I.S.", font=("Segoe UI", 18, "bold"), fg="#00e5ff", bg="#04070d")
        title.pack(side=tk.LEFT)

        sub_title = tk.Label(title_box, text=" v2.0 HUD", font=("Segoe UI", 8, "bold"), fg="#00b4d8", bg="#04070d")
        sub_title.pack(side=tk.LEFT, padx=(6, 0), pady=(5, 0))

        # Top Control Buttons
        top_ctrls = tk.Frame(header, bg="#04070d")
        top_ctrls.pack(side=tk.RIGHT)

        self.btn_pin = tk.Button(
            top_ctrls, text="📌 PIN", command=self.toggle_pin,
            bg="#0d1829", fg="#94a3b8", font=("Segoe UI", 8, "bold"), relief=tk.FLAT, bd=0, padx=6, pady=3,
            activebackground="#00e5ff", activeforeground="#000", cursor="hand2"
        )
        self.btn_pin.pack(side=tk.RIGHT, padx=(4, 0))

        is_always = self.speech.always_listen_mode
        listen_text = "🎙️ ALWAYS ON" if is_always else "🎙️ WAKE-WORD"
        listen_bg = "#0f293d" if is_always else "#1e293b"
        listen_fg = "#00e5ff" if is_always else "#94a3b8"

        self.btn_listen_mode = tk.Button(
            top_ctrls, text=listen_text, command=self.toggle_listen_mode,
            bg=listen_bg, fg=listen_fg, font=("Segoe UI", 8, "bold"), relief=tk.FLAT, bd=0, padx=7, pady=3,
            activebackground="#00e5ff", activeforeground="#000", cursor="hand2"
        )
        self.btn_listen_mode.pack(side=tk.RIGHT, padx=(4, 0))

        self.btn_voice_toggle = tk.Button(
            top_ctrls, text="🔊 TALK-BACK", command=self.toggle_voice,
            bg="#0f293d", fg="#00e5ff", font=("Segoe UI", 8, "bold"), relief=tk.FLAT, bd=0, padx=7, pady=3,
            activebackground="#00e5ff", activeforeground="#000", cursor="hand2"
        )
        self.btn_voice_toggle.pack(side=tk.RIGHT)

        # Status & Visualizer Ribbon
        status_frame = tk.Frame(self.root, bg="#0a101d", highlightthickness=1, highlightbackground="#162238")
        status_frame.pack(fill=tk.X, padx=16, pady=4)

        status_text = "● READY (CONTINUOUS LISTENING ACTIVE)" if is_always else "● READY ('Hey Jarvis' / Ctrl+Shift+J)"
        self.status_label = tk.Label(status_frame, text=status_text, font=("Consolas", 9, "bold"), fg="#00e676", bg="#0a101d")
        self.status_label.pack(side=tk.LEFT, padx=12, pady=7)

        # Canvas for animated audio spectrum & arc reactor orb
        self.viz_canvas = tk.Canvas(status_frame, width=130, height=26, bg="#0a101d", highlightthickness=0)
        self.viz_canvas.pack(side=tk.RIGHT, padx=10, pady=2)

        # System Telemetry HUD Bar (RAM & CPU)
        telemetry_frame = tk.Frame(self.root, bg="#04070d")
        telemetry_frame.pack(fill=tk.X, padx=16, pady=(1, 4))

        self.telemetry_label = tk.Label(
            telemetry_frame, text="CPU: --% | RAM: --% | STREAM: 48kHz WASAPI",
            font=("Consolas", 8), fg="#475569", bg="#04070d"
        )
        self.telemetry_label.pack(side=tk.LEFT)

        # Quick Action Chips
        quick_frame = tk.Frame(self.root, bg="#04070d")
        quick_frame.pack(fill=tk.X, padx=16, pady=(3, 6))

        def make_chip(text: str, cmd):
            btn = tk.Button(quick_frame, text=text, command=cmd, bg="#0c1626", fg="#38bdf8",
                            font=("Segoe UI", 8, "bold"), relief=tk.FLAT, bd=0, padx=6, pady=3,
                            activebackground="#00e5ff", activeforeground="#000", cursor="hand2")
            btn.pack(side=tk.LEFT, padx=1)

        make_chip("🌅 Briefing", lambda: self.run_command("morning protocol"))
        make_chip("🧹 Clean PC", lambda: self.run_command("clean temp files"))
        make_chip("📁 Organize", lambda: self.run_command("organize downloads"))
        make_chip("🔍 Search", lambda: self.run_command("search latest tech news"))
        make_chip("▶️ YouTube", lambda: self.run_command("open youtube and play relaxing music"))
        make_chip("🖥️ Vision", lambda: self.run_command("What is currently on my screen?"))
        make_chip("⚡ Stats", lambda: self.run_command("system stats"))

        # Chat / Console Area
        chat_frame = tk.Frame(self.root, bg="#04070d", highlightthickness=1, highlightbackground="#162238")
        chat_frame.pack(fill=tk.BOTH, expand=True, padx=16, pady=4)

        self.chat = scrolledtext.ScrolledText(
            chat_frame, wrap=tk.WORD, font=("Consolas", 10),
            bg="#020408", fg="#e0f2fe", insertbackground="#00e5ff",
            relief=tk.FLAT, padx=14, pady=12
        )
        self.chat.pack(fill=tk.BOTH, expand=True)
        self.chat.configure(state="disabled")

        # Color Tags for Terminal Aesthetics
        self.chat.tag_configure("user", foreground="#38bdf8", font=("Consolas", 10, "bold"))
        self.chat.tag_configure("jarvis", foreground="#a7f3d0", font=("Consolas", 10))
        self.chat.tag_configure("agent_step", foreground="#fbbf24", font=("Consolas", 9, "italic"))
        self.chat.tag_configure("alert", foreground="#f87171", font=("Consolas", 10, "bold"))
        self.chat.tag_configure("sys", foreground="#64748b", font=("Consolas", 9))
        self.chat.tag_configure("time", foreground="#334155", font=("Consolas", 8))

        # Bottom Utilities Bar (Clear & Copy)
        util_bar = tk.Frame(self.root, bg="#04070d")
        util_bar.pack(fill=tk.X, padx=16, pady=(1, 4))

        btn_clear = tk.Button(util_bar, text="CLEAR CONSOLE", command=self.clear_chat,
                              bg="#04070d", fg="#475569", font=("Consolas", 8), relief=tk.FLAT, bd=0, cursor="hand2")
        btn_clear.pack(side=tk.LEFT)

        btn_copy = tk.Button(util_bar, text="COPY LAST RESPONSE", command=self.copy_last_response,
                             bg="#04070d", fg="#475569", font=("Consolas", 8), relief=tk.FLAT, bd=0, cursor="hand2")
        btn_copy.pack(side=tk.RIGHT)

        # Bottom Command Input Area
        bottom = tk.Frame(self.root, bg="#04070d")
        bottom.pack(fill=tk.X, padx=16, pady=(2, 14))

        input_border = tk.Frame(bottom, bg="#1e293b", padx=1, pady=1)
        input_border.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))

        self.entry = tk.Entry(
            input_border, font=("Segoe UI", 11), bg="#090f1a", fg="#00e5ff",
            relief=tk.FLAT, insertbackground="#00e5ff", bd=6
        )
        self.entry.pack(fill=tk.X)
        self.entry.bind("<Return>", lambda _: self.send_text())
        self.entry.focus_set()

        # Action Buttons
        btn_send = tk.Button(bottom, text="EXEC", command=self.send_text, bg="#00e5ff", fg="#020617",
                             font=("Segoe UI", 9, "bold"), relief=tk.FLAT, bd=0, padx=12, pady=5,
                             activebackground="#38bdf8", cursor="hand2")
        btn_send.pack(side=tk.LEFT, padx=2)

        self.btn_mic = tk.Button(bottom, text="🎤 MIC", command=self.listen_once, bg="#00e676", fg="#020617",
                                 font=("Segoe UI", 9, "bold"), relief=tk.FLAT, bd=0, padx=10, pady=5,
                                 activebackground="#69f0ae", cursor="hand2")
        self.btn_mic.pack(side=tk.LEFT, padx=2)

    def toggle_pin(self) -> None:
        """Toggles 'Always On Top' window mode."""
        self.always_on_top = not self.always_on_top
        self.root.attributes("-topmost", self.always_on_top)
        if self.always_on_top:
            self.btn_pin.configure(text="📌 PINNED", bg="#00e5ff", fg="#000")
        else:
            self.btn_pin.configure(text="📌 PIN", bg="#0d1829", fg="#94a3b8")

    def toggle_listen_mode(self) -> None:
        """Toggles between Continuous Always-Listen and Wake-Word Only mode."""
        is_always = self.speech.toggle_always_listen()
        if is_always:
            self.btn_listen_mode.configure(text="🎙️ ALWAYS ON", bg="#0f293d", fg="#00e5ff")
            self.set_status("CONTINUOUS LISTENING ACTIVE", "#00e676")
        else:
            self.btn_listen_mode.configure(text="🎙️ WAKE-WORD", bg="#1e293b", fg="#94a3b8")
            self.set_status("WAKE-WORD MODE ('Hey Jarvis')", "#38bdf8")

    def toggle_voice(self) -> None:
        """Toggles TTS Talk-Back on and off."""
        is_active = self.speech.toggle_mute()
        if is_active:
            self.btn_voice_toggle.configure(text="🔊 TALK-BACK", bg="#0f293d", fg="#00e5ff")
        else:
            self.btn_voice_toggle.configure(text="🔇 MUTED", bg="#261c1c", fg="#f87171")

    def _poll_telemetry(self) -> None:
        """Updates CPU, RAM, and Battery health telemetry in HUD."""
        try:
            import psutil
            cpu = psutil.cpu_percent()
            ram = psutil.virtual_memory().percent
            batt = psutil.sensors_battery()
            batt_text = f" | BATT: {int(batt.percent)}%" if batt else ""
            stream_state = "RECORDING" if self.speech.state == "RECORDING" else "IDLE"
            self.telemetry_label.configure(
                text=f"CPU: {cpu}% | RAM: {ram}%{batt_text} | VAD: {stream_state}"
            )

            # Proactive low battery alert
            if batt and not batt.power_plugged and batt.percent <= 20:
                if self.config.get("proactive_battery_alert", True) and (time.time() - self.last_battery_alert_time > 600):
                    self.last_battery_alert_time = time.time()
                    self.say_alert(f"Attention sir, workstation battery is low at {int(batt.percent)} percent.")
        except Exception:
            pass
        self.root.after(2000, self._poll_telemetry)

    def _animate_visualizer(self) -> None:
        """Draws animated Arc Reactor orb and audio spectrum bars reacting live to speech volume."""
        self.viz_canvas.delete("all")
        
        # 1. Arc Reactor Orb
        cx, cy = 16, 13
        r = 9
        pulse = 1.0 + 0.3 * math.sin(self.visualizer_phase)
        
        live_vol = self.speech.current_volume
        if self.speech.state == "RECORDING":
            core_color = "#ff1744" # Recording
            r = min(12, int(9 + live_vol * 8))
        elif self.is_reasoning:
            core_color = "#fbbf24"
        elif self.speech.is_speaking:
            core_color = "#00e676"
        else:
            core_color = "#00e5ff"

        self.viz_canvas.create_oval(cx - r*pulse, cy - r*pulse, cx + r*pulse, cy + r*pulse, outline=core_color, width=1.5)
        self.viz_canvas.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, fill=core_color, outline="")

        # 2. Live Audio Spectrum Bars
        bar_count = 7
        start_x = 42
        w = 11
        for i in range(bar_count):
            if self.speech.state == "RECORDING":
                h = 4 + int(18 * live_vol * (1.0 + math.sin(self.visualizer_phase * 2.0 + i * 0.8)))
                color = "#ff1744"
            elif self.is_reasoning:
                h = 3 + 16 * math.sin(self.visualizer_phase * 2.2 + i * 0.6) ** 2
                color = "#fbbf24"
            elif self.speech.is_speaking:
                h = 4 + 20 * math.cos(self.visualizer_phase * 1.5 + i * 0.7) ** 2
                color = "#00e676"
            else:
                h = 2 + 3 * math.sin(self.visualizer_phase * 0.4 + i * 0.5)
                color = "#1e293b"

            h = max(2, min(24, int(h)))
            x0 = start_x + i * w + 2
            y0 = 25 - h
            x1 = start_x + (i + 1) * w - 2
            y1 = 25
            self.viz_canvas.create_rectangle(x0, y0, x1, y1, fill=color, outline="")

        self.visualizer_phase += 0.25
        self.root.after(40, self._animate_visualizer)

    def set_status(self, text: str, color: str = "#00e676") -> None:
        self.status_label.configure(text=f"● {text}", fg=color)

    def log(self, who: str, text: str, tag: str = "jarvis") -> None:
        t_str = time.strftime("%H:%M:%S")
        self.chat.configure(state="normal")
        self.chat.insert(tk.END, f"[{t_str}] ", "time")
        self.chat.insert(tk.END, f"{who}:\n", tag if tag in ["user", "agent_step", "alert", "sys"] else "jarvis")
        self.chat.insert(tk.END, f"{text}\n\n", tag)
        self.chat.see(tk.END)
        self.chat.configure(state="disabled")

    def copy_last_response(self) -> None:
        if self.last_ai_response:
            set_clipboard(self.last_ai_response)
            self.set_status("RESPONSE COPIED TO CLIPBOARD", "#00e5ff")

    def clear_chat(self) -> None:
        self.chat.configure(state="normal")
        self.chat.delete("1.0", tk.END)
        self.chat.configure(state="disabled")

    def say(self, text: str) -> None:
        """Logs the full text to the HUD and speaks the Talk-Back summary."""
        self.last_ai_response = text
        self.log(self.name, text, "jarvis")
        self.speech.say_talkback(text)

    def say_alert(self, text: str) -> None:
        self.log("SYSTEM ALERT", text, "alert")
        play_chime("alert")
        self.speech.say(text)

    def send_text(self) -> None:
        text = self.entry.get().strip()
        if not text:
            return
        self.entry.delete(0, tk.END)
        self.run_command(text)

    def run_command(self, text: str) -> None:
        self.log("You", text, "user")
        self.is_reasoning = True
        self.set_status("AGENT REASONING...", "#fbbf24")
        threading.Thread(target=self.respond, args=(text,), daemon=True).start()

    def respond(self, text: str) -> None:
        try:
            response = handle_command(text, step_callback=self._agent_step_callback)
            from jarvis.memory import add_memory
            add_memory(text, response)
        except SystemExit as exc:
            self.events.put(str(exc) or "Goodbye, sir.")
            self.root.after(600, self.root.destroy)
            return
        except Exception as exc:
            logger.exception("Command failed")
            response = f"An error occurred during execution: {exc}."
        finally:
            self.is_reasoning = False
        self.events.put(response)

    def listen_once(self) -> None:
        """Triggered by clicking MIC button: starts immediate streaming recording."""
        self.btn_mic.configure(bg="#ff1744", text="🔴 REC")
        self.set_status("VOICE LISTENING...", "#ff1744")
        self.speech.trigger_manual_listen()
        self.root.after(2000, lambda: self.btn_mic.configure(bg="#00e676", text="🎤 MIC"))

    def process_events(self) -> None:
        try:
            while True:
                item = self.events.get_nowait()
                if isinstance(item, tuple):
                    action, data = item
                    if action == "heard":
                        self.run_command(data)
                    elif action == "agent_step":
                        self.log("Agent Step", str(data), "agent_step")
                    elif action == "summon":
                        self.root.deiconify()
                        self.root.lift()
                        self.root.focus_force()
                        self.listen_once()
                    elif action == "face_event":
                        if data == "user_arrived":
                            self.say("User presence detected. Jarvis standing by.")
                        elif data == "user_left":
                            self.log("System", "[User left workstation]", "sys")
                else:
                    self.say(str(item))
                    status_mode = "CONTINUOUS LISTENING ACTIVE" if self.speech.always_listen_mode else "READY ('Hey Jarvis' / Ctrl+Shift+J)"
                    self.set_status(status_mode, "#00e676")
        except queue.Empty:
            pass
        self.root.after(100, self.process_events)


    def on_close_window(self) -> None:
        """Handles window close button by minimizing to tray if enabled, or quitting."""
        if self.config.get("minimize_to_tray", True) and hasattr(self, "tray") and self.tray.is_running:
            self.root.withdraw()
            self.log("System", "Jarvis minimized to background system tray. Continuous listening active.", "sys")
        else:
            self.quit_app()

    def restore_from_tray(self) -> None:
        """Restores the HUD window from the background system tray."""
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def quit_app(self) -> None:
        """Cleanly terminates all background threads, streams, and destroys window."""
        try:
            if hasattr(self, "tray"):
                self.tray.stop()
        except Exception:
            pass
        try:
            if hasattr(self, "face_monitor") and self.face_monitor:
                self.face_monitor.stop()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass


def main() -> None:
    root = tk.Tk()
    JarvisApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
