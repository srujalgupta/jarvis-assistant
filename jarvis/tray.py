from __future__ import annotations

import threading
from typing import Optional, Any
from jarvis.logger import get_logger

logger = get_logger(__name__)

try:
    import pystray
    from PIL import Image, ImageDraw
    PYSTRAY_AVAILABLE = True
except ImportError:
    PYSTRAY_AVAILABLE = False
    logger.warning("pystray or Pillow not available. System tray icon disabled.")


class JarvisTray:
    def __init__(self, app: Any):
        self.app = app
        self.icon: Optional[pystray.Icon] = None
        self.thread: Optional[threading.Thread] = None
        self.is_running = False

    def create_icon_image(self) -> Image.Image:
        """Generates a sharp 64x64 glowing Arc Reactor icon for the Windows Notification area."""
        width = 64
        height = 64
        image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        dc = ImageDraw.Draw(image)
        # Outer cyan glow ring
        dc.ellipse([3, 3, 61, 61], outline=(0, 229, 255, 255), width=3)
        # Inner metallic ring
        dc.ellipse([15, 15, 49, 49], outline=(0, 180, 216, 255), width=2)
        # Center glowing energy core
        dc.ellipse([23, 23, 41, 41], fill=(0, 229, 255, 255))
        return image

    def start(self) -> None:
        """Launches the system tray icon in a dedicated background thread."""
        if not PYSTRAY_AVAILABLE or self.is_running:
            return

        try:
            self.is_running = True
            menu = pystray.Menu(
                pystray.MenuItem("⚡ Open J.A.R.V.I.S.", self._on_open, default=True),
                pystray.MenuItem("🌅 Morning Briefing", self._on_morning_briefing),
                pystray.MenuItem("🧹 Clean Temp Files", self._on_clean_temp),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("🎙️ Toggle Always-Listen", self._on_toggle_listen),
                pystray.MenuItem("🔊 Toggle Talk-Back", self._on_toggle_voice),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("❌ Exit Jarvis", self._on_exit)
            )
            self.icon = pystray.Icon(
                "JARVIS_AI",
                self.create_icon_image(),
                "J.A.R.V.I.S. AI Assistant (Active)",
                menu
            )
            self.thread = threading.Thread(target=self.icon.run, daemon=True)
            self.thread.start()
            logger.info("System Tray background daemon active.")
        except Exception as e:
            logger.warning("Failed to start system tray icon: %s", e)
            self.is_running = False

    def _on_open(self, icon=None, item=None) -> None:
        if hasattr(self.app, "root"):
            self.app.root.after(0, self.app.restore_from_tray)

    def _on_morning_briefing(self, icon=None, item=None) -> None:
        if hasattr(self.app, "root"):
            self.app.root.after(0, lambda: self.app.run_command("morning protocol"))

    def _on_clean_temp(self, icon=None, item=None) -> None:
        if hasattr(self.app, "root"):
            self.app.root.after(0, lambda: self.app.run_command("clean temp files"))

    def _on_toggle_listen(self, icon=None, item=None) -> None:
        if hasattr(self.app, "root"):
            self.app.root.after(0, self.app.toggle_listen_mode)

    def _on_toggle_voice(self, icon=None, item=None) -> None:
        if hasattr(self.app, "root"):
            self.app.root.after(0, self.app.toggle_voice)

    def _on_exit(self, icon=None, item=None) -> None:
        self.stop()
        if hasattr(self.app, "root"):
            self.app.root.after(0, self.app.quit_app)

    def stop(self) -> None:
        """Stops the system tray icon."""
        try:
            if self.icon:
                self.icon.stop()
        except Exception:
            pass
        self.is_running = False
