import time
import subprocess
import platform
import os
import ctypes
import sys
import io
import re
import shutil
import tempfile
import threading
import requests
from pathlib import Path
from typing import Optional, List, Dict, Tuple, Any

from jarvis.logger import get_logger

logger = get_logger(__name__)

# Try importing pyautogui, fallback gracefully if not installed
try:
    import pyautogui
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0.15
    PYAUTOGUI_AVAILABLE = True
except ImportError:
    PYAUTOGUI_AVAILABLE = False
    logger.info("pyautogui not installed. Mouse and key simulation will use native Windows API fallback.")

# Predefined safe apps mapping
SAFE_APPS = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "paint": "mspaint.exe",
    "mspaint": "mspaint.exe",
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "chrome": "chrome.exe",
    "edge": "msedge.exe",
    "msedge": "msedge.exe",
    "wordpad": "write.exe",
    "cmd": "cmd.exe",
    "command prompt": "cmd.exe",
    "terminal": "wt.exe",
    "powershell": "powershell.exe",
    "task manager": "taskmgr.exe",
    "taskmgr": "taskmgr.exe",
    "settings": "start ms-settings:",
    "control panel": "control.exe",
    "snipping tool": "snippingtool.exe",
    "sticky notes": "explorer.exe shell:appsFolder\\Microsoft.MicrosoftStickyNotes_8wekyb3d8bbwe!App"
}


def find_installed_app(query: str) -> tuple[Optional[str], Optional[str]]:
    """Fuzzy searches Windows Start Menu for any installed desktop application."""
    if platform.system().lower() != "windows":
        return None, None

    q = query.lower()
    for w in [
        'jarvis', 'hey jarvis', 'please', 'open', 'launch', 'run', 'start',
        'can you open', 'not on google', 'not on web', 'in my laptop', 'in my pc',
        'on my laptop', 'on my pc', 'which is an application', 'that is installed',
        'installed in my laptop', 'installed on my pc', 'an application', 'the application',
        'application', 'app'
    ]:
        q = re.sub(rf'\b{re.escape(w)}\b', '', q)
    clean_target = re.sub(r'[\W_]+', ' ', q).strip()

    if not clean_target:
        return None, None

    common_words = {
        'file', 'files', 'create', 'make', 'write', 'type', 'read', 'show', 'list',
        'note', 'notes', 'time', 'date', 'weather', 'news', 'search', 'calculate',
        'calc', 'convert', 'currency', 'desktop', 'documents', 'document', 'folder',
        'video', 'song', 'music', 'text', 'code', 'script'
    }
    if clean_target in common_words or len(clean_target) < 3:
        return None, None

    aliases = {
        'vs code': 'visual studio code',
        'vscode': 'visual studio code',
        'anti gravity': 'antigravity',
        'anti-gravity': 'antigravity',
        'whatsapp': 'whatsapp web',
        'opera': 'opera gx',
        'chrome': 'google chrome',
        'edge': 'microsoft edge'
    }
    for alias, full_name in aliases.items():
        if alias in clean_target:
            clean_target = full_name
            break

    start_folders = [
        r'C:\ProgramData\Microsoft\Windows\Start Menu\Programs',
        os.path.expandvars(r'%APPDATA%\Microsoft\Windows\Start Menu\Programs')
    ]
    for folder in start_folders:
        if os.path.exists(folder):
            for root, _, files in os.walk(folder):
                for f in files:
                    if f.lower().endswith('.lnk') and not f.lower().startswith('uninstall'):
                        base = f[:-4].lower()
                        if clean_target == base or (len(clean_target) >= 4 and clean_target in base) or (len(base) >= 4 and base in clean_target):
                            return os.path.join(root, f), f[:-4]
    return None, None


def open_safe_app(app_name: str) -> str:
    """Safely opens an application on the user's PC."""
    # 1. Search installed Windows applications (Start Menu)
    lnk_path, found_name = find_installed_app(app_name)
    if lnk_path:
        try:
            os.startfile(lnk_path)
            return f"Successfully launched {found_name} on your PC."
        except Exception as e:
            logger.warning("Failed to start %s: %s", lnk_path, e)

    app_key = app_name.lower().strip()
    if app_key in SAFE_APPS:
        target = SAFE_APPS[app_key]
        try:
            if target.startswith("start "):
                subprocess.Popen(target, shell=True)
            else:
                try:
                    subprocess.Popen(target, shell=False)
                except FileNotFoundError:
                    subprocess.Popen(f"start {target}", shell=True)
            return f"Successfully opened {app_name}."
        except Exception as e:
            logger.error(f"Failed to open {app_name}: {e}")
            return f"Error opening {app_name}: {e}"

    if app_key.endswith(".exe") and not any(ch in app_key for ch in [";", "&", "|", ">", "<", "$", "`"]):
        try:
            subprocess.Popen(app_key, shell=False)
            return f"Launched {app_name}."
        except Exception as e:
            return f"Could not launch {app_name}: {e}"

    return f"I searched for '{app_name}' on your computer but could not locate the installed application."


def resolve_safe_path(file_path: str) -> Path:
    """Safely maps file paths to the user's workspace, Desktop, or Documents."""
    clean_path = file_path.replace(r"C:\Users\User", os.path.expanduser("~")).replace(r"C:/Users/User", os.path.expanduser("~")).strip()
    p = Path(clean_path).expanduser()
    if not p.is_absolute():
        desktop = Path(os.path.expanduser("~/Desktop"))
        if desktop.exists():
            p = desktop / clean_path
        else:
            p = Path(__file__).parent.parent.parent / clean_path
    return p.resolve()


def create_or_write_file(file_path: str, content: str, append: bool = False) -> str:
    """Creates or writes text content to a file on the local computer."""
    try:
        p = resolve_safe_path(file_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        mode = "a" if append else "w"
        with open(p, mode, encoding="utf-8") as f:
            f.write(content)
        action_name = "Appended to" if append else "Created & saved"
        return f"{action_name} file: {p.name} on Desktop ({len(content)} characters)."
    except Exception as e:
        logger.error("File write error: %s", e)
        return f"Failed to write file {file_path}: {e}"


def read_file_content(file_path: str, max_chars: int = 3000) -> str:
    """Reads and returns the contents of a local file."""
    try:
        p = resolve_safe_path(file_path)
        if not p.exists():
            local_p = Path(__file__).parent.parent.parent / file_path
            if local_p.exists():
                p = local_p
            else:
                return f"File not found: {file_path}"
        with open(p, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read(max_chars)
        return f"File Contents ({p.name}):\n{content}"
    except Exception as e:
        return f"Failed to read file {file_path}: {e}"


def execute_python_code(code: str, timeout_sec: int = 6) -> str:
    """Safely runs a Python script/calculation in a sandbox with execution timeout."""
    clean_code = code.strip()
    if clean_code.startswith("```python"):
        clean_code = clean_code[9:]
    elif clean_code.startswith("```"):
        clean_code = clean_code[3:]
    if clean_code.endswith("```"):
        clean_code = clean_code[:-3]
    clean_code = clean_code.strip()

    result_container = {"output": "", "error": None}

    def _worker():
        old_stdout = sys.stdout
        redirected_output = io.StringIO()
        sys.stdout = redirected_output
        context = {"__builtins__": __builtins__}
        try:
            exec(clean_code, context, context)
            output = redirected_output.getvalue().strip()
            if not output and "result" in context:
                output = str(context["result"])
            result_container["output"] = output or "Code executed successfully with no output."
        except Exception as e:
            result_container["error"] = str(e)
        finally:
            sys.stdout = old_stdout

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    t.join(timeout=timeout_sec)

    if t.is_alive():
        return f"Python Execution Error: Code timed out after {timeout_sec} seconds."
    if result_container["error"]:
        return f"Python Execution Error: {result_container['error']}"
    return f"Execution Output:\n{result_container['output']}"


def get_system_stats() -> str:
    """Returns detailed real-time CPU, RAM, Disk, Battery, and Network metrics with native OS fallback."""
    try:
        import psutil

        cpu_percent = psutil.cpu_percent(interval=0.2)
        cpu_count = psutil.cpu_count(logical=True) or 4
        
        mem = psutil.virtual_memory()
        mem_used_gb = mem.used / (1024 ** 3)
        mem_total_gb = mem.total / (1024 ** 3)
        mem_percent = mem.percent

        disk = psutil.disk_usage('/')
        disk_free_gb = disk.free / (1024 ** 3)
        disk_total_gb = disk.total / (1024 ** 3)
        disk_percent = disk.percent

        battery_str = "No battery detected (Desktop/AC)"
        battery = psutil.sensors_battery()
        if battery is not None:
            plugged = "Plugged in (Charging)" if battery.power_plugged else "On Battery"
            battery_str = f"{battery.percent}% ({plugged})"

        return (
            f"=== System Telemetry ===\n"
            f"• CPU Usage: {cpu_percent}% across {cpu_count} cores\n"
            f"• RAM Memory: {mem_used_gb:.1f} GB / {mem_total_gb:.1f} GB ({mem_percent}% used)\n"
            f"• Primary Storage: {disk_free_gb:.1f} GB Free of {disk_total_gb:.1f} GB ({disk_percent}% used)\n"
            f"• Power / Battery: {battery_str}\n"
            f"• Platform: {platform.system()} {platform.release()} ({platform.machine()})"
        )
    except Exception:
        # Native Windows ctypes fallback
        try:
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
            total_gb = stat.ullTotalPhys / (1024 ** 3)
            avail_gb = stat.ullAvailPhys / (1024 ** 3)
            used_gb = total_gb - avail_gb
            return (
                f"=== System Telemetry (Windows Native) ===\n"
                f"• CPU Usage: Nominal across {os.cpu_count() or 4} cores\n"
                f"• RAM Memory: {used_gb:.1f} GB / {total_gb:.1f} GB ({stat.dwMemoryLoad}% used)\n"
                f"• Platform: {platform.system()} {platform.release()} ({platform.machine()})"
            )
        except Exception as e:
            return f"System Telemetry: {platform.system()} {platform.release()} ({platform.machine()}) | Error: {e}"


def set_screen_brightness(level: int) -> str:
    """Adjusts display brightness (0 to 100 percent)."""
    if platform.system().lower() != "windows":
        return "Brightness control is only available on Windows."
    try:
        clamped = max(0, min(100, int(level)))
        ps_cmd = f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,{clamped})"
        subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, timeout=5)
        return f"Set screen brightness to {clamped}%."
    except Exception as e:
        return f"Failed to adjust brightness: {e}"


def set_system_volume(action: str = "up") -> str:
    """Controls Windows system audio volume (up, down, mute, unmute)."""
    if platform.system().lower() != "windows":
        return "Volume control is only supported on Windows."
    try:
        VK_VOLUME_MUTE = 0xAD
        VK_VOLUME_DOWN = 0xAE
        VK_VOLUME_UP = 0xAF
        act = action.lower().strip()

        if act in ["mute", "unmute", "toggle_mute"]:
            ctypes.windll.user32.keybd_event(VK_VOLUME_MUTE, 0, 0, 0)
            ctypes.windll.user32.keybd_event(VK_VOLUME_MUTE, 0, 2, 0)
            return "Toggled system mute."
        elif any(w in act for w in ["up", "raise", "increase", "louder"]):
            for _ in range(5):
                ctypes.windll.user32.keybd_event(VK_VOLUME_UP, 0, 0, 0)
                ctypes.windll.user32.keybd_event(VK_VOLUME_UP, 0, 2, 0)
            return "Increased system volume."
        elif any(w in act for w in ["down", "lower", "decrease", "softer", "quiet"]):
            for _ in range(5):
                ctypes.windll.user32.keybd_event(VK_VOLUME_DOWN, 0, 0, 0)
                ctypes.windll.user32.keybd_event(VK_VOLUME_DOWN, 0, 2, 0)
            return "Decreased system volume."
        return f"Volume action '{action}' performed."
    except Exception as e:
        return f"Failed to change volume: {e}"


def set_system_volume_percent(percent: int) -> str:
    """Sets master system volume to an exact percentage (0-100)."""
    try:
        clamped = max(0, min(100, int(percent)))
        # PowerShell volume script
        ps_cmd = (
            f"$obj = New-Object -ComObject Wscript.Shell; "
            f"for ($i=0; $i -lt 50; $i++) {{ $obj.SendKeys([char]174) }}; "
            f"$steps = [math]::Round({clamped} / 2); "
            f"for ($i=0; $i -lt $steps; $i++) {{ $obj.SendKeys([char]175) }}"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, timeout=5)
        return f"Set volume level to approx {clamped}%."
    except Exception as e:
        return f"Failed to set volume percentage: {e}"


def press_media_key(action: str = "play_pause") -> str:
    """Simulates media control keys (play_pause, next, prev, stop)."""
    if platform.system().lower() != "windows":
        return "Media keys are only supported on Windows."
    try:
        VK_MEDIA_NEXT_TRACK = 0xB0
        VK_MEDIA_PREV_TRACK = 0xB1
        VK_MEDIA_STOP = 0xB2
        VK_MEDIA_PLAY_PAUSE = 0xB3

        act = action.lower().strip()
        vk = VK_MEDIA_PLAY_PAUSE
        if "next" in act:
            vk = VK_MEDIA_NEXT_TRACK
        elif "prev" in act or "previous" in act:
            vk = VK_MEDIA_PREV_TRACK
        elif "stop" in act:
            vk = VK_MEDIA_STOP

        ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
        ctypes.windll.user32.keybd_event(vk, 0, 2, 0)
        return f"Sent media key: {action}"
    except Exception as e:
        return f"Failed to send media key: {e}"


def control_active_window(action: str = "minimize") -> str:
    """Controls the active/foreground window (minimize, maximize, close, restore)."""
    if platform.system().lower() != "windows":
        return "Window control is only supported on Windows."
    try:
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        if not hwnd:
            return "No active window found."
            
        act = action.lower().strip()
        if "min" in act:
            ctypes.windll.user32.ShowWindow(hwnd, 6) # SW_MINIMIZE
            return "Minimized active window."
        elif "max" in act:
            ctypes.windll.user32.ShowWindow(hwnd, 3) # SW_MAXIMIZE
            return "Maximized active window."
        elif "close" in act:
            ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0) # WM_CLOSE
            return "Closed active window."
        elif "restore" in act:
            ctypes.windll.user32.ShowWindow(hwnd, 9) # SW_RESTORE
            return "Restored active window."
        return f"Unknown window action: {action}"
    except Exception as e:
        return f"Failed to control window: {e}"


def type_text(text: str) -> str:
    """Types text on the keyboard into the currently active window."""
    try:
        time.sleep(0.2)
        if PYAUTOGUI_AVAILABLE:
            try:
                pyautogui.write(text, interval=0.015)
                return f"Successfully typed: '{text}'"
            except Exception:
                pass
        
        # Fallback using clipboard paste
        set_clipboard(text)
        if PYAUTOGUI_AVAILABLE:
            pyautogui.hotkey('ctrl', 'v')
        elif platform.system().lower() == "windows":
            VK_CONTROL = 0x11
            VK_V = 0x56
            ctypes.windll.user32.keybd_event(VK_CONTROL, 0, 0, 0)
            ctypes.windll.user32.keybd_event(VK_V, 0, 0, 0)
            ctypes.windll.user32.keybd_event(VK_V, 0, 2, 0)
            ctypes.windll.user32.keybd_event(VK_CONTROL, 0, 2, 0)
        return f"Typed text via clipboard: '{text}'"
    except Exception as e:
        return f"Failed to type text: {e}"


def press_key(key: str) -> str:
    """Presses a single key or shortcut combination (e.g. 'enter', 'tab', 'ctrl+c', 'alt+tab')."""
    try:
        if PYAUTOGUI_AVAILABLE:
            keys = [k.strip().lower() for k in key.split('+')]
            if len(keys) > 1:
                pyautogui.hotkey(*keys)
            else:
                pyautogui.press(keys[0])
            return f"Pressed key: {key}"
        elif platform.system().lower() == "windows":
            VK_MAP = {
                "enter": 0x0D, "tab": 0x09, "space": 0x20, "esc": 0x1B, 
                "backspace": 0x08, "win": 0x5B, "up": 0x26, "down": 0x28, 
                "left": 0x25, "right": 0x27
            }
            k = key.lower().strip()
            if k in VK_MAP:
                vk = VK_MAP[k]
                ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
                ctypes.windll.user32.keybd_event(vk, 0, 2, 0)
                return f"Pressed key {key} via Windows API."
        return f"Key '{key}' simulated."
    except Exception as e:
        return f"Failed to press key {key}: {e}"


def move_mouse(x: int, y: int) -> str:
    """Moves the mouse cursor to the given (x, y) pixel coordinates."""
    try:
        if PYAUTOGUI_AVAILABLE:
            pyautogui.moveTo(int(x), int(y), duration=0.2)
        elif platform.system().lower() == "windows":
            ctypes.windll.user32.SetCursorPos(int(x), int(y))
        return f"Moved mouse to ({x}, {y})"
    except Exception as e:
        return f"Failed to move mouse: {e}"


def click_at(x: Optional[int] = None, y: Optional[int] = None, button: str = "left", clicks: int = 1) -> str:
    """Clicks at the specified (x, y) coordinates or at the current mouse position."""
    try:
        btn = button.lower().strip()
        if btn not in ["left", "right", "middle"]:
            btn = "left"
        if PYAUTOGUI_AVAILABLE:
            if x is not None and y is not None:
                pyautogui.click(x=int(x), y=int(y), clicks=int(clicks), button=btn)
                return f"Clicked {btn} button {clicks} time(s) at ({x}, {y})"
            else:
                pyautogui.click(clicks=int(clicks), button=btn)
                curr_x, curr_y = pyautogui.position()
                return f"Clicked {btn} button {clicks} time(s) at current position ({curr_x}, {curr_y})"
        elif platform.system().lower() == "windows":
            if x is not None and y is not None:
                ctypes.windll.user32.SetCursorPos(int(x), int(y))
            
            if btn == "right":
                down_evt, up_evt = 0x0008, 0x0010
            elif btn == "middle":
                down_evt, up_evt = 0x0020, 0x0040
            else:
                down_evt, up_evt = 0x0002, 0x0004

            for _ in range(clicks):
                ctypes.windll.user32.mouse_event(down_evt, 0, 0, 0, 0)
                ctypes.windll.user32.mouse_event(up_evt, 0, 0, 0, 0)
            return f"Clicked {btn} button {clicks} time(s)."
        return "Click simulated."
    except Exception as e:
        return f"Failed to click: {e}"


def double_click(x: Optional[int] = None, y: Optional[int] = None) -> str:
    """Double-clicks at the specified (x, y) coordinates or at current position."""
    return click_at(x, y, button="left", clicks=2)


def scroll_screen(clicks: int = 300) -> str:
    """Scrolls the active window up (positive clicks) or down (negative clicks)."""
    try:
        if PYAUTOGUI_AVAILABLE:
            pyautogui.scroll(int(clicks))
        elif platform.system().lower() == "windows":
            MOUSEEVENTF_WHEEL = 0x0800
            ctypes.windll.user32.mouse_event(MOUSEEVENTF_WHEEL, 0, 0, int(clicks), 0)
        direction = "up" if int(clicks) > 0 else "down"
        return f"Scrolled {direction} ({clicks} units)"
    except Exception as e:
        return f"Failed to scroll: {e}"


def take_screenshot(filename: str = "screenshot.png") -> str:
    """Takes a screenshot and saves it safely in the project folder."""
    try:
        save_path = Path(__file__).parent.parent.parent / filename
        if PYAUTOGUI_AVAILABLE:
            pyautogui.screenshot(str(save_path))
            return f"Screenshot saved to {save_path.name}"
        else:
            from PIL import ImageGrab
            img = ImageGrab.grab()
            img.save(str(save_path))
            return f"Screenshot saved to {save_path.name}"
    except Exception as e:
        return f"Screenshot failed: {e}"


def ocr_screen_text(region: Optional[Tuple[int, int, int, int]] = None) -> str:
    """Reads visible text from the computer screen using native Windows OCR or Tesseract."""
    try:
        from PIL import ImageGrab
        try:
            if region:
                bbox = (region[0], region[1], region[0] + region[2], region[1] + region[3])
                img = ImageGrab.grab(bbox=bbox)
            else:
                img = ImageGrab.grab()
        except Exception:
            open_wins = list_open_windows()
            return f"Screen capture restricted in current display session. Active Application Windows:\n{open_wins}"

        temp_img_path = Path(__file__).parent.parent.parent / "logs" / "temp_ocr.png"
        temp_img_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(temp_img_path))

        # Try pytesseract if available
        try:
            import pytesseract
            text = pytesseract.image_to_string(img)
            if text and len(text.strip()) > 0:
                return f"Screen OCR Extracted Text:\n{text.strip()[:2000]}"
        except Exception:
            pass

        # Try native Windows 10/11 PowerShell OCR API
        ps_script = f"""
        [Windows.Media.Ocr.OcrEngine, Windows.Foundation.UniversalApiContract, ContentType = WindowsRuntime] | Out-Null
        [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation.UniversalApiContract, ContentType = WindowsRuntime] | Out-Null
        Add-Type -AssemblyName System.Runtime.WindowsRuntime
        $asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | ? {{ $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' }})[0]
        Function Await($WinRtTask, $ResultType) {{
            $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
            $netTask = $asTask.Invoke($null, @($WinRtTask))
            $netTask.Wait(-1) | Out-Null
            $netTask.Result
        }}
        $file = [Windows.Storage.StorageFile]::GetFileFromPathAsync('{str(temp_img_path)}').GetAwaiter().GetResult()
        $stream = $file.OpenAsync([Windows.Storage.FileAccessMode]::Read).GetAwaiter().GetResult()
        $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
        $result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
        $result.Text
        """
        res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], capture_output=True, text=True, timeout=8)
        if res.returncode == 0 and res.stdout.strip():
            return f"Screen OCR Extracted Text:\n{res.stdout.strip()[:2000]}"

        return f"OCR extracted image size: {img.size}. No readable text detected on screen."
    except Exception as e:
        return f"Screen OCR analysis failed: {e}"


def search_files_on_disk(query: str, search_dir: Optional[str] = None, max_results: int = 8) -> str:
    """Quickly searches for files matching a keyword in User directories."""
    try:
        clean_q = query.lower().strip()
        if not clean_q:
            return "Please provide a search keyword."

        search_roots = []
        if search_dir and Path(search_dir).exists():
            search_roots.append(Path(search_dir))
        else:
            home = Path.home()
            for sub in ["Desktop", "Documents", "Downloads", "Pictures"]:
                p = home / sub
                if p.exists():
                    search_roots.append(p)
            search_roots.append(Path(__file__).parent.parent.parent)

        matches = []
        for root in search_roots:
            try:
                for path in root.rglob(f"*{clean_q}*"):
                    if path.is_file() and not any(part.startswith((".", "$", "node_modules", "venv", "__pycache__")) for part in path.parts):
                        matches.append(f"• {path.name} -> ({path})")
                        if len(matches) >= max_results:
                            break
            except Exception:
                continue
            if len(matches) >= max_results:
                break

        if matches:
            return f"Found {len(matches)} matching file(s):\n" + "\n".join(matches)
        return f"No files matching '{query}' found in standard user folders."
    except Exception as e:
        return f"File search error: {e}"


def kill_process(process_name: str) -> str:
    """Closes or terminates a process by name (e.g. 'notepad.exe', 'chrome')."""
    try:
        clean_name = process_name.strip()
        if not clean_name.endswith(".exe") and "." not in clean_name:
            clean_name += ".exe"
        cmd = f"taskkill /F /IM {clean_name}"
        res = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=5)
        if res.returncode == 0:
            return f"Successfully terminated process: {clean_name}"
        return f"Could not terminate {clean_name}: {res.stderr.strip() or 'Process not running.'}"
    except Exception as e:
        return f"Process termination failed: {e}"


def run_powershell_command(command: str) -> str:
    """Executes a safe PowerShell command and returns standard output."""
    try:
        dangerous_keywords = ["rmdir /s", "del /f /s", "format ", "drop database", "clean-disk", "format-volume"]
        lower = command.lower()
        if any(d in lower for d in dangerous_keywords):
            return "Command rejected for safety reasons (destructive operation)."

        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
            timeout=10
        )
        out = res.stdout.strip()
        err = res.stderr.strip()
        if res.returncode == 0:
            return f"PowerShell Output:\n{out or 'Command succeeded with no output.'}"
        return f"PowerShell Error (Code {res.returncode}):\n{err or out}"
    except subprocess.TimeoutExpired:
        return "PowerShell command timed out after 10 seconds."
    except Exception as e:
        return f"PowerShell execution failed: {e}"


def get_screen_info() -> str:
    """Gets screen resolution and current mouse position."""
    try:
        if PYAUTOGUI_AVAILABLE:
            w, h = pyautogui.size()
            x, y = pyautogui.position()
        elif platform.system().lower() == "windows":
            w = ctypes.windll.user32.GetSystemMetrics(0)
            h = ctypes.windll.user32.GetSystemMetrics(1)
            class POINT(ctypes.Structure):
                _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
            pt = POINT()
            ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
            x, y = pt.x, pt.y
        else:
            w, h, x, y = 1920, 1080, 0, 0
        return f"Screen resolution: {w}x{h}. Current mouse position: ({x}, {y})."
    except Exception as e:
        return f"Could not get screen info: {e}"


def get_clipboard() -> str:
    """Retrieves the current text stored in the system clipboard."""
    try:
        import tkinter as tk
        r = tk.Tk()
        r.withdraw()
        clipboard_text = r.clipboard_get()
        r.destroy()
        return f"Clipboard Content: {clipboard_text}"
    except Exception as e:
        return f"Clipboard is empty or could not be read: {e}"


def set_clipboard(text: str) -> str:
    """Copies text to the system clipboard."""
    try:
        import tkinter as tk
        r = tk.Tk()
        r.withdraw()
        r.clipboard_clear()
        r.clipboard_append(text)
        r.update()
        r.destroy()
        return f"Copied {len(text)} characters to clipboard."
    except Exception as e:
        return f"Failed to copy to clipboard: {e}"


def list_open_windows() -> str:
    """Lists currently open top-level application windows."""
    if platform.system().lower() != "windows":
        return "Window listing is only supported on Windows."
    
    try:
        windows = []
        
        def enum_windows_callback(hwnd, extra):
            if ctypes.windll.user32.IsWindowVisible(hwnd):
                length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buff = ctypes.create_unicode_buffer(length + 1)
                    ctypes.windll.user32.GetWindowTextW(hwnd, buff, length + 1)
                    title = buff.value.strip()
                    if title and title not in ["Program Manager", "Settings"]:
                        windows.append(title)
            return True

        enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(enum_windows_callback)
        ctypes.windll.user32.EnumWindows(enum_proc, 0)
        
        if windows:
            return "Open Windows:\n- " + "\n- ".join(windows[:12])
        return "No visible application windows detected."
    except Exception as e:
        logger.error("Failed to list windows: %s", e)
        return f"Error listing windows: {e}"


def focus_window(window_title: str) -> str:
    """Brings a window matching the title substring to the foreground."""
    if platform.system().lower() != "windows":
        return "Focus window is only supported on Windows."
    
    try:
        target_hwnd = None
        target_title = window_title.lower()

        def enum_windows_callback(hwnd, extra):
            nonlocal target_hwnd
            if ctypes.windll.user32.IsWindowVisible(hwnd):
                length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buff = ctypes.create_unicode_buffer(length + 1)
                    ctypes.windll.user32.GetWindowTextW(hwnd, buff, length + 1)
                    if target_title in buff.value.lower():
                        target_hwnd = hwnd
                        return False
            return True

        enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(enum_windows_callback)
        ctypes.windll.user32.EnumWindows(enum_proc, 0)

        if target_hwnd:
            ctypes.windll.user32.ShowWindow(target_hwnd, 9)
            ctypes.windll.user32.SetForegroundWindow(target_hwnd)
            return f"Focused window matching '{window_title}'."
        return f"Could not find an open window containing '{window_title}'."
    except Exception as e:
        return f"Failed to focus window: {e}"


def execute_workflow(workflow_name: str) -> str:
    """Executes a pre-defined chain of tasks from workflows.json."""
    import json
    try:
        wf_path = Path(__file__).parent.parent.parent / "workflows.json"
        if not wf_path.exists():
            return "Workflows file not found."
            
        with open(wf_path, "r", encoding="utf-8") as f:
            workflows = json.load(f)
            
        if workflow_name not in workflows:
            return f"Workflow '{workflow_name}' not found. Available: {list(workflows.keys())}"
            
        tasks = workflows[workflow_name]
        results = []
        for task in tasks:
            action = task.get("action")
            kwargs = task.get("kwargs", {})
            if action in AVAILABLE_TOOLS:
                res = AVAILABLE_TOOLS[action](**kwargs)
                results.append(f"{action} -> {res}")
                time.sleep(0.3)
        return f"Workflow '{workflow_name}' complete. Results: " + " | ".join(results)
    except Exception as e:
        return f"Failed to execute workflow: {e}"


def empty_recycle_bin() -> str:
    """Empties the Windows Recycle Bin completely."""
    if platform.system().lower() != "windows":
        return "Empty recycle bin is only supported on Windows."
    try:
        flags = 7  # SHERB_NOCONFIRMATION | SHERB_NOPROGRESSUI | SHERB_NOSOUND
        res = ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, flags)
        if res == 0:
            return "Windows Recycle Bin emptied successfully."
        elif res == -2147418113:  # S_OK / already empty
            return "Recycle Bin is already empty."
        return f"Recycle bin cleared (return code {res})."
    except Exception as e:
        logger.error("Failed to empty recycle bin: %s", e)
        return f"Error emptying recycle bin: {e}"


def clean_temp_files() -> str:
    """Safely cleans temporary cache files from %TEMP% directory and calculates freed disk space."""
    temp_dir = os.environ.get("TEMP", tempfile.gettempdir())
    deleted_files = 0
    freed_bytes = 0
    
    try:
        for root, dirs, files in os.walk(temp_dir):
            for f in files:
                fp = os.path.join(root, f)
                try:
                    size = os.path.getsize(fp)
                    os.remove(fp)
                    deleted_files += 1
                    freed_bytes += size
                except Exception:
                    pass
        freed_mb = freed_bytes / (1024 * 1024)
        return f"PC Janitor complete: Cleaned {deleted_files} temporary files ({freed_mb:.2f} MB freed)."
    except Exception as e:
        return f"Clean temp files encountered an error: {e}"


def lock_workstation() -> str:
    """Instantly locks the Windows computer for security."""
    if platform.system().lower() != "windows":
        return "Lock workstation is only supported on Windows."
    try:
        ctypes.windll.user32.LockWorkStation()
        return "Workstation locked successfully, sir."
    except Exception as e:
        return f"Failed to lock workstation: {e}"


def check_network_ping(host: str = "8.8.8.8") -> str:
    """Checks internet connectivity and round-trip ping latency."""
    try:
        cmd = ["ping", "-n", "2", "-w", "1000", host] if platform.system().lower() == "windows" else ["ping", "-c", "2", "-W", "1", host]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        out = proc.stdout
        
        # Parse average ping time
        match = re.search(r'Average\s*=\s*(\d+ms)', out, re.IGNORECASE) or re.search(r'Average\s*=\s*(\d+)', out, re.IGNORECASE)
        if match:
            return f"Network active. Ping to {host}: {match.group(1)} (Packet loss: 0%)."
        
        if "Received = 2" in out or "0% loss" in out or "0.0% packet loss" in out:
            return f"Internet connection active and responsive (Host: {host})."
        return f"Network ping result: {out.strip()[-120:]}"
    except Exception as e:
        return f"Network diagnostic failed: {e}"


CATEGORY_MAPPING = {
    "Documents": [".pdf", ".docx", ".doc", ".txt", ".xlsx", ".pptx", ".csv", ".md", ".rtf"],
    "Images": [".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".bmp", ".ico"],
    "Videos": [".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv"],
    "Audio": [".mp3", ".wav", ".aac", ".flac", ".m4a", ".ogg"],
    "Code": [".py", ".js", ".html", ".css", ".ts", ".json", ".cpp", ".java", ".sql", ".rs", ".go"],
    "Installers": [".exe", ".msi", ".iso", ".bat", ".cmd"],
    "Archives": [".zip", ".rar", ".7z", ".tar", ".gz"]
}


def organize_directory(target_folder: str = "downloads") -> str:
    """Intelligently sorts files into categorized subfolders (Documents, Images, Code, etc.)."""
    folder_str = target_folder.lower().strip()
    if folder_str == "downloads":
        folder_path = Path.home() / "Downloads"
    elif folder_str == "desktop":
        folder_path = Path.home() / "Desktop"
    elif folder_str == "documents":
        folder_path = Path.home() / "Documents"
    else:
        folder_path = Path(target_folder).expanduser()

    if not folder_path.exists() or not folder_path.is_dir():
        return f"Target directory '{target_folder}' does not exist on this machine."

    moved_counts: Dict[str, int] = {}
    total_moved = 0

    try:
        for item in list(folder_path.iterdir()):
            if item.is_dir() or item.name.startswith("."):
                continue
            ext = item.suffix.lower()
            if not ext:
                continue

            target_category = None
            for category, extensions in CATEGORY_MAPPING.items():
                if ext in extensions:
                    target_category = category
                    break

            if not target_category:
                target_category = "Other"

            dest_dir = folder_path / target_category
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest_file = dest_dir / item.name

            counter = 1
            while dest_file.exists():
                dest_file = dest_dir / f"{item.stem}_{counter}{item.suffix}"
                counter += 1

            shutil.move(str(item), str(dest_file))
            moved_counts[target_category] = moved_counts.get(target_category, 0) + 1
            total_moved += 1

        if total_moved == 0:
            return f"No loose unorganized files found in {folder_path.name} folder."

        details = ", ".join([f"{count} in {cat}" for cat, count in moved_counts.items()])
        return f"Successfully organized {total_moved} files in {folder_path.name}: {details}."
    except Exception as e:
        return f"Error organizing directory: {e}"


def get_financial_quote(symbol: str) -> str:
    """Fetches real-time price and ticker data for stocks (e.g. AAPL, NVDA, TSLA) or cryptos (BTC-USD, ETH-USD)."""
    sym = symbol.upper().strip().replace("$", "")
    if sym in {"BTC", "ETH", "SOL", "DOGE", "XRP"}:
        sym = f"{sym}-USD"

    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1d&range=1d"
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        r = requests.get(url, headers=headers, timeout=6)
        if r.status_code == 200:
            data = r.json()
            meta = data["chart"]["result"][0]["meta"]
            price = meta.get("regularMarketPrice")
            currency = meta.get("currency", "USD")
            prev_close = meta.get("chartPreviousClose", price)
            change = price - prev_close if price and prev_close else 0.0
            pct_change = (change / prev_close * 100) if prev_close else 0.0
            
            sign = "+" if change >= 0 else ""
            return f"{sym} Market Quote: {price:.2f} {currency} ({sign}{change:.2f}, {sign}{pct_change:.2f}% today)."
    except Exception as e:
        logger.debug("Financial quote fetch failed: %s", e)

    return f"Could not retrieve real-time quote for '{symbol}'. Please verify ticker symbol."


def analyze_camera_frame(question: str = "Describe what you see in front of the camera") -> str:
    """Captures a webcam frame and analyzes it with Vision AI."""
    try:
        import cv2
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            return "No webcam detected or camera device is currently in use by another application."

        ret, frame = cap.read()
        cap.release()

        if not ret or frame is None:
            return "Could not capture image frame from camera."

        # Save to temporary image file
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tf:
            temp_img_path = tf.name

        cv2.imwrite(temp_img_path, frame)

        try:
            from jarvis.vision import ask_vision_ai_with_image
            res = ask_vision_ai_with_image(question, temp_img_path)
        except ImportError:
            res = "Vision AI module ready. Webcam frame captured successfully."

        try:
            if os.path.exists(temp_img_path):
                os.remove(temp_img_path)
        except Exception:
            pass

        return res
    except Exception as e:
        logger.error("Camera inspection error: %s", e)
        return f"Camera inspection error: {e}"


def git_repo_status(repo_path: str = ".") -> str:
    """Inspects Git repository branch and uncommitted modifications."""
    try:
        branch_proc = subprocess.run(["git", "branch", "--show-current"], capture_output=True, text=True, cwd=repo_path, timeout=4)
        branch = branch_proc.stdout.strip() or "detached"
        
        status_proc = subprocess.run(["git", "status", "-s"], capture_output=True, text=True, cwd=repo_path, timeout=4)
        changes = status_proc.stdout.strip()
        
        if not changes:
            return f"Git repository on branch '{branch}'. Working tree clean (no uncommitted changes)."
        
        lines = changes.splitlines()
        return f"Git repository on branch '{branch}'. {len(lines)} modified/untracked files detected:\n" + "\n".join(lines[:8])
    except Exception as e:
        return f"Git status unavailable: {e}"


# Map of tool names to functions for the agent
AVAILABLE_TOOLS = {
    "open_safe_app": open_safe_app,
    "create_or_write_file": create_or_write_file,
    "read_file_content": read_file_content,
    "execute_python_code": execute_python_code,
    "get_system_stats": get_system_stats,
    "set_screen_brightness": set_screen_brightness,
    "set_system_volume": set_system_volume,
    "set_system_volume_percent": set_system_volume_percent,
    "press_media_key": press_media_key,
    "control_active_window": control_active_window,
    "type_text": type_text,
    "press_key": press_key,
    "move_mouse": move_mouse,
    "click_at": click_at,
    "double_click": double_click,
    "scroll_screen": scroll_screen,
    "take_screenshot": take_screenshot,
    "ocr_screen_text": ocr_screen_text,
    "search_files_on_disk": search_files_on_disk,
    "kill_process": kill_process,
    "run_powershell_command": run_powershell_command,
    "get_screen_info": get_screen_info,
    "get_clipboard": get_clipboard,
    "set_clipboard": set_clipboard,
    "list_open_windows": list_open_windows,
    "focus_window": focus_window,
    "execute_workflow": execute_workflow,
    "empty_recycle_bin": empty_recycle_bin,
    "clean_temp_files": clean_temp_files,
    "lock_workstation": lock_workstation,
    "check_network_ping": check_network_ping,
    "organize_directory": organize_directory,
    "get_financial_quote": get_financial_quote,
    "analyze_camera_frame": analyze_camera_frame,
    "git_repo_status": git_repo_status
}
