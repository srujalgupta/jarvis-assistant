# J.A.R.V.I.S. AI Desktop Assistant

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6?logo=windows&logoColor=white)
![Interface](https://img.shields.io/badge/HUD-Tkinter%20%2B%20Tray-00e5ff)
![Agent](https://img.shields.io/badge/Agent-ReAct%20%7C%2042%20Tools-8b5cf6)
![AI Cascade](https://img.shields.io/badge/AI-Groq%20%7C%20NVIDIA%20NIM%20%7C%20OpenAI%20%7C%20Gemini%20%7C%20Ollama-10b981)

**An autonomous, voice-activated Windows desktop AI assistant and system controller inspired by Tony Stark's J.A.R.V.I.S.** — combining a dark cyberpunk HUD, adaptive streaming wake-word voice recognition, multi-modal screen & webcam vision, persistent semantic memory, and a multi-step ReAct agent capable of operating across your OS and the web.

---

## Overview

Most desktop assistants are simple single-API chat wrappers. **J.A.R.V.I.S. AI Desktop Assistant** is built for real Windows workstation automation and resilience:

- **Resilient 9-Tier AI Cascade**: Automatically routes inference across **Groq**, **NVIDIA NIM**, **OpenAI**, **Google Gemini**, **Anthropic Claude**, **g4f**, local **Ollama**, **HuggingFace**, and **DuckDuckGo** so the assistant stays responsive even if a provider hits rate limits or lacks an API key.
- **Fast Path + Autonomous Agent**: Everyday intents (volume, brightness, app launching, reminders, notes, math, PC cleanup, weather, stocks) execute instantaneously via a deterministic router, while complex multi-step requests escalate to a **ReAct reasoning agent** backed by **42 OS, web, and vision tools**.
- **Low-Latency Streaming Voice**: Continuous 50ms WASAPI microphone streaming with dynamic ambient noise-floor calibration, Whisper anti-hallucination filtering, an 8-second follow-up conversation window, and neural **Edge-TTS** voice talk-back with native Windows SAPI fallback.

---

## Key Capabilities

- **Autonomous Multi-Step ReAct Agent**: Plans and chains up to 5 reasoning/tool steps with short-term dialogue history (last 8 turns) and long-term **ChromaDB** semantic memory (with local JSON fallback).
- **Adaptive Wake-Word & Anti-Hallucination Voice Engine**: Defaults to Wake-Word mode (`"Hey Jarvis"` / `"Jarvis"` / `"Computer"`) to ignore background chatter, supports a global **`Ctrl + Shift + J`** summon hotkey, and offers an **`ALWAYS ON`** continuous listening toggle in the HUD and system tray.
- **Multi-Modal Screen & Webcam Vision**: Inspects your desktop via **NVIDIA NIM Vision**, **OpenAI Vision**, **Google Gemini Vision**, or an offline **Windows WinRT OCR / Tesseract** fallback (`read screen`, `what is on my screen`, `look through camera`).
- **Optional Webcam Presence Monitor**: Detects user arrival and departure via OpenCV Haar Cascade (`FaceMonitor`) when `opencv-python` is installed.
- **Live Telemetry & OS Hardware Control**: Real-time CPU, RAM, and battery monitoring with proactive low-battery alerts (`<= 20%` unplugged), exact volume (`volume 50%`), WMI display brightness (`brightness 80%`), window focus/control, clipboard access, Start Menu app discovery, and process management.
- **PC Janitor & Smart File Organizer**: Purge `%TEMP%` files, empty the Windows Recycle Bin silently, lock the workstation, run ping diagnostics, and auto-sort loose files in `Downloads`, `Desktop`, or `Documents` into categorized folders.
- **Natural-Language Reminders, Notes & Utilities**: Background 10-second reminder daemon (`"remind me in 10 minutes to drink water"`, `"tomorrow at 9 am standup"`), persistent scratchpad notes, safe AST math calculator, weather, news, unit/currency conversion, and stock/crypto quotes.
- **Dark Cyberpunk HUD & System Tray**: Native Windows dark title bar, animated Arc Reactor orb + 7-bar live audio spectrum visualizer, quick-action chips, always-on-top `PIN` mode, and a `pystray` system tray daemon.

---

## Architecture

```mermaid
flowchart LR
    Input["Inputs<br/>Voice (WASAPI VAD) · Ctrl+Shift+J<br/>Tkinter HUD · Tray · FaceMonitor"] --> Router["Intent Router<br/>jarvis/commands.py"]
    Router -->|Direct Intents| FastTools["OS, Protocols, Math,<br/>Reminders, Services"]
    Router -->|Complex Goals| Agent["ReAct Agent Loop<br/>jarvis/agent.py"]
    Agent <--> Memory["Short-Term History +<br/>ChromaDB / JSON Memory"]
    Agent <--> Tools["42 Registered Tools<br/>os_control · web_tools · vision"]
    Agent <--> AI["9-Tier AI Cascade<br/>Groq → NIM → OpenAI → Gemini →<br/>Claude → g4f → Ollama → HF → DDG"]
    FastTools --> Output["HUD Console +<br/>Neural Talk-Back TTS<br/>Edge-TTS → SAPI → pyttsx3"]
    Agent --> Output
```

---

## Project Structure

```text
jarvis_assistant/
├── main.py                      # Tkinter HUD, Arc Reactor visualizer, telemetry poller & event loop
├── config.example.json          # Configuration template (copy to config.json)
├── workflows.json               # Custom multi-action automation macros (work_mode, relax_mode)
├── requirements.txt             # Core Python dependencies
├── requirements-voice.txt       # Optional PyAudio dependency
├── setup.bat                    # One-click Windows dependency installer
├── run_jarvis.bat               # Windows launcher (prefers .venv if present)
├── install_voice_optional.bat   # Optional PyAudio installer helper
├── test_super_jarvis.py         # Standalone end-to-end integration test runner
├── jarvis/
│   ├── __init__.py              # Package metadata
│   ├── agent.py                 # Multi-step ReAct reasoning loop & tool registry (42 tools)
│   ├── ai_providers.py          # 9-tier cloud/local LLM cascade & Groq Whisper STT
│   ├── commands.py              # Fast intent router, Stark protocols, notes & safe math evaluator
│   ├── config.py                # Config loader with environment variable & key auto-routing
│   ├── face_recognition.py      # Optional OpenCV webcam presence monitor
│   ├── logger.py                # File logger (logs/jarvis.log)
│   ├── memory.py                # Persistent semantic memory (ChromaDB + JSON fallback)
│   ├── reminders.py             # Natural-language parser & 10s background reminder daemon
│   ├── services.py              # Open-Meteo weather, NewsAPI/RSS news, unit & currency services
│   ├── speech.py                # WASAPI streaming VAD, wake-word engine, hotkey & TTS worker
│   ├── tray.py                  # Windows system tray icon & quick-action menu
│   ├── vision.py                # Multi-modal screen/camera vision & local OCR fallback
│   └── tools/
│       ├── os_control.py        # 35 Windows OS, GUI, hardware, OCR, janitor, finance & git tools
│       └── web_tools.py         # 6 web search, Wikipedia, YouTube playback & URL summary tools
└── tests/
    ├── test_commands.py         # Unit tests for command router, math, notes, reminders & sandbox
    └── test_ultra_jarvis.py     # Comprehensive test suite for OS tools, agent, protocols & tray
```

> **Runtime Data (Git-Ignored):** Running the assistant creates local `config.json`, `logs/jarvis.log`, `memory_db/`, `.cache/speech/`, `notes.txt`, and `reminders.txt`. All of these are excluded in `.gitignore`.

---

## Quick Start

### Prerequisites
- **OS**: Windows 10 or Windows 11 (required for WASAPI/Win32 APIs, WMI brightness, SAPI, tray integration, and global hotkeys)
- **Python**: Python 3.10 or higher
- **Optional Tools**:
  - `ffmpeg` on system `PATH` (recommended for `pydub` MP3-to-WAV conversion with `edge-tts`; otherwise falls back automatically to Windows `SAPI.SpVoice`)
  - `opencv-python` (`pip install opencv-python`) for webcam inspection (`look through camera`) and `FaceMonitor` presence detection

### 1. Clone & Install Dependencies
```powershell
git clone https://github.com/srujalgupta/jarvis-assistant.git
cd jarvis-assistant

# Recommended: create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
```
Or double-click **`setup.bat`** for one-click installation.

*(Optional)* Install PyAudio or OpenCV if needed:
```powershell
# Optional PyAudio support (or run install_voice_optional.bat)
pip install -r requirements-voice.txt

# Optional webcam vision & face presence detection
pip install opencv-python
```

### 2. Configure API Keys (Optional, Recommended)
Jarvis can run out of the box using free/local fallbacks (`g4f`, local `Ollama`, DuckDuckGo, Open-Meteo weather, Google News RSS, Windows OCR, and SAPI TTS), and unlocks ultra-fast reasoning, Groq Whisper transcription, and multimodal Vision when you add provider keys.

Copy the template to `config.json` (`config.json` is excluded in `.gitignore`):
```powershell
Copy-Item config.example.json config.json
```
Add your keys to `config.json` or set environment variables (`GROQ_API_KEY`, `NVAPI_KEY`, `OPENAI_API_KEY`, `GOOGLE_API_KEY`, `ANTHROPIC_API_KEY`, `HUGGINGFACE_API_KEY`, `NEWSAPI_KEY`).

### 3. Launch Jarvis
Double-click **`run_jarvis.bat`** (automatically uses `.venv` if present) or run:
```powershell
python main.py
```

### 4. Summon & Controls
- **Wake Word**: Say **"Hey Jarvis"** (followed by your command, or pause for an 8-second follow-up window).
- **Global Hotkey**: Press **`Ctrl + Shift + J`** anywhere in Windows to bring up the HUD and start listening immediately.
- **HUD Controls**:
  - **`🔊 TALK-BACK`** — Toggle neural voice responses on/off.
  - **`🎙️ WAKE-WORD` / `🎙️ ALWAYS ON`** — Switch between wake-word listening and continuous listening.
  - **`📌 PIN`** — Pin the HUD window above all other windows.
  - **`🎤 MIC`** — Trigger immediate one-shot voice capture.

---

## AI, Speech & Vision Pipelines

| Pipeline | Priority / Cascade Order | Keyless / Offline Support |
| :--- | :--- | :--- |
| **LLM Reasoning (`ask_ai`)** | **1.** Groq → **2.** NVIDIA NIM → **3.** OpenAI → **4.** Google Gemini → **5.** Anthropic Claude → **6.** `g4f` → **7.** Ollama (`mistral`) → **8.** HuggingFace → **9.** DuckDuckGo | `g4f`, Ollama (local), DuckDuckGo |
| **Speech-to-Text (`SpeechEngine`)** | **1.** Groq Whisper (`whisper-large-v3`) → **2.** Google SpeechRecognition (`SpeechRecognition`) | Google SpeechRecognition fallback |
| **Text-to-Speech (`_tts_worker`)** | **1.** Edge-TTS (`en-GB-RyanNeural` + cache) → **2.** Windows `SAPI.SpVoice` → **3.** `pyttsx3` | Windows SAPI & `pyttsx3` offline |
| **Screen Vision (`ask_vision_ai`)** | **1.** NVIDIA NIM Vision (`llama-3.2-11b-vision-instruct`) → **2.** OpenAI Vision (`gpt-4o-mini`) → **3.** Gemini Vision (`gemini-1.5-flash`) → **4.** Screen OCR + LLM summary | Tesseract / Windows WinRT OCR |

---

## Command Catalog

### Stark Protocols & PC Maintenance
| Command | Action |
| :--- | :--- |
| `morning protocol` / `morning briefing` | Executive briefing combining time, telemetry, weather, reminders, and top news |
| `night protocol` / `goodnight jarvis` | Evening routine: sets display brightness to 20% and volume to 25% |
| `focus mode` | Activates work focus state |
| `clean temp files` | Purges `%TEMP%` cache safely and reports freed MB |
| `empty recycle bin` | Silently empties the Windows Recycle Bin |
| `lock pc` | Locks the Windows workstation immediately |
| `ping test` | Checks internet connectivity and round-trip latency |
| `organize downloads` / `organize desktop` / `organize documents` | Auto-sorts loose files into `Documents`, `Images`, `Videos`, `Audio`, `Code`, `Installers`, and `Archives` |

### System, Hardware & Vision
| Command | Action |
| :--- | :--- |
| `system stats` / `system info` / `battery` | Detailed CPU, RAM, disk, battery, and platform telemetry |
| `brightness 80%` | Sets monitor brightness (`0–100%`) via WMI |
| `volume 50%` / `volume up` / `down` / `mute` | Adjusts Windows master audio volume |
| `open windows` / `mic status` / `clipboard` | Lists open windows, audio input devices, or current clipboard text |
| `kill notepad` / `close app chrome` | Terminates a running process by name |
| `read screen` / `what is on my screen?` | Runs OCR or Vision AI analysis on the live display |
| `look through camera` | Captures a webcam frame and inspects it with Vision AI |
| `git status` / `git branch` | Checks active branch and uncommitted files in the repo |

### Web, Apps, Media & Services
| Command | Action |
| :--- | :--- |
| `open chrome` / `notepad` / `wt` / `vscode` | Launches configured sites, safe apps, or fuzzy-matched Windows Start Menu `.lnk` apps |
| `play lo-fi music` | Searches YouTube and opens the top matching video directly |
| `search <query>` / `wiki <topic>` | Opens Google search or fetches a Wikipedia summary |
| `weather <city>` / `news` | Live weather (Open-Meteo, no key needed) and top headlines (NewsAPI or Google News RSS) |
| `stock AAPL` / `crypto BTC` | Live market quotes and daily percentage change via Yahoo Finance |
| `calculate (45 * 18) + 120` | Safe AST-based mathematical expression evaluator |
| `convert 100 celsius to fahrenheit` | Converts temperature, length (`meters`/`feet`), and weight (`kilograms`/`pounds`) |
| `currency usd to eur` | Live foreign exchange rate lookup |

### Reminders & Notes
| Command | Action |
| :--- | :--- |
| `remind me in 10 minutes to drink water` | Relative natural-language reminder (`seconds`, `minutes`, `hours`) |
| `remind me at 6:30 pm team sync` | Clock-time reminder (also supports `tomorrow at 9 am ...`) |
| `show reminders` / `clear reminders` | Lists or clears scheduled reminders |
| `create note <text>` / `show notes` / `clear notes` | Manages persistent scratchpad notes in `notes.txt` |

---

## Autonomous Agent Tools & Workflows

When a prompt does not match a direct command, `handle_command()` routes it to the **ReAct Agent** (`jarvis/agent.py`), which has **42 registered tools** across `os_control.py`, `web_tools.py`, and `agent.py`.

<details>
<summary><strong>View all 42 Registered Agent Tools</strong></summary>

- **OS, Windows & Input (16)**: `open_safe_app`, `control_active_window`, `list_open_windows`, `focus_window`, `kill_process`, `set_screen_brightness`, `set_system_volume`, `set_system_volume_percent`, `press_media_key`, `type_text`, `press_key`, `move_mouse`, `click_at`, `double_click`, `scroll_screen`, `get_screen_info`
- **Files, Clipboard & Execution (9)**: `create_or_write_file`, `read_file_content`, `search_files_on_disk`, `organize_directory`, `get_clipboard`, `set_clipboard`, `execute_python_code`, `run_powershell_command`, `execute_workflow`
- **System Diagnostics & Maintenance (6)**: `get_system_stats`, `clean_temp_files`, `empty_recycle_bin`, `lock_workstation`, `check_network_ping`, `git_repo_status`
- **Vision & Screen Intelligence (4)**: `take_screenshot`, `ocr_screen_text`, `analyze_screen`, `analyze_camera_frame`
- **Web, Knowledge & Finance (7)**: `get_current_datetime`, `open_url_in_browser`, `play_youtube_video`, `web_search`, `wiki_search`, `fetch_webpage_summary`, `get_financial_quote`

</details>

### Custom Automation Macros (`workflows.json`)
Define reusable multi-step macros in `workflows.json` and trigger them via the agent (`"run work_mode workflow"`):
```json
{
  "work_mode": [
    {"action": "open_safe_app", "kwargs": {"app_name": "chrome"}},
    {"action": "open_safe_app", "kwargs": {"app_name": "notepad"}}
  ],
  "relax_mode": [
    {"action": "open_safe_app", "kwargs": {"app_name": "edge"}},
    {"action": "open_safe_app", "kwargs": {"app_name": "calculator"}}
  ]
}
```

---

## Configuration (`config.json`)

Copy `config.example.json` to `config.json`. Environment variables take priority over values in `config.json`:

| Setting / Env Var | Description | Default |
| :--- | :--- | :--- |
| `assistant_name` | Display name in window title and chat log | `"Jarvis"` |
| `voice_enabled` / `voice_engine` | Enable TTS talk-back (`"edge-tts"`, with SAPI/`pyttsx3` fallback) | `true` / `"edge-tts"` |
| `edge_tts_voice` | Edge-TTS voice profile | `"en-GB-RyanNeural"` |
| `always_listen` | Start in continuous listening mode instead of Wake-Word mode | `false` |
| `speech_threshold` | Base RMS energy threshold for adaptive VAD | `0.015` |
| `minimize_to_tray` | Minimize HUD to system tray when closing the window | `true` |
| `proactive_battery_alert` | Spoken alert when unplugged battery drops to `<= 20%` | `true` |
| `GROQ_API_KEY` (`groq_api_key`) | Primary ultra-fast LLM & Groq Whisper STT | `""` |
| `NVAPI_KEY` (`nvapi_key`) | NVIDIA NIM LLM & Vision (auto-detected if `OPENAI_API_KEY` starts with `nvapi-`) | `""` |
| `OPENAI_API_KEY` (`openai_api_key`) | OpenAI GPT (`sk-...`) LLM & Vision | `""` |
| `GOOGLE_API_KEY` (`google_api_key`) | Google Gemini LLM & Vision | `""` |
| `ANTHROPIC_API_KEY` (`anthropic_api_key`) | Anthropic Claude LLM | `""` |
| `HUGGINGFACE_API_KEY` (`huggingface_api_key`) | HuggingFace Inference API fallback | `""` |
| `NEWSAPI_KEY` (`newsapi_key`) | Optional NewsAPI key (falls back to Google News RSS if empty) | `""` |
| `JARVIS_MODEL` | Optional environment override for preferred NVIDIA NIM model | — |

---

## Testing

Run the automated unit test suite:
```powershell
python -m unittest discover tests
```
Run the standalone end-to-end integration script:
```powershell
python test_super_jarvis.py
```

---

## Troubleshooting

- **No voice input detected**: Verify Windows Microphone privacy permissions, check `mic status`, or adjust `speech_threshold` in `config.json` (default `0.015`). If `PyAudio` is needed, install it with `install_voice_optional.bat`.
- **Edge-TTS falls back to Windows SAPI**: Edge-TTS requires internet access and `pydub` + `ffmpeg` to convert MP3 to WAV. When offline or without `ffmpeg`, Jarvis automatically falls back to Windows `SAPI.SpVoice` / `pyttsx3`.
- **Camera inspection / FaceMonitor inactive**: Install `opencv-python` (`pip install opencv-python`) and ensure no other application holds exclusive access to the webcam.
- **Screen OCR returns limited text**: Windows 10/11 native WinRT OCR requires at least one OCR language pack installed in Windows, or `pytesseract` + Tesseract OCR installed on your system.
