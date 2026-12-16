from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config.json"
LOG_DIR = ROOT / "logs"
LOG_FILE = LOG_DIR / "jarvis.log"

DEFAULT_CONFIG: dict[str, Any] = {
    "assistant_name": "Jarvis",
    "voice_enabled": True,
    "voice_rate": 175,
    "ai_enabled": True,
    "ai_model": "gpt-4o-mini",
    "openai_api_key": "",
    "nvapi_key": "",
    "google_api_key": "",
    "anthropic_api_key": "",
    "newsapi_key": "",
    "groq_api_key": "",
    "huggingface_api_key": "",
    "always_listen": False,
    "speech_threshold": 0.015,
    "music_folder": "",
    "sites": {},
    "windows_apps": {},
}


def load_config() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        save_config(DEFAULT_CONFIG)
        return DEFAULT_CONFIG.copy()
    with CONFIG_PATH.open("r", encoding="utf-8") as file:
        loaded = json.load(file)
    config = DEFAULT_CONFIG.copy()
    config.update(loaded)
    config["sites"] = {**DEFAULT_CONFIG["sites"], **loaded.get("sites", {})}
    config["windows_apps"] = {**DEFAULT_CONFIG["windows_apps"], **loaded.get("windows_apps", {})}
    if os.getenv("OPENAI_API_KEY"):
        raw_key = os.getenv("OPENAI_API_KEY", "")
        if raw_key.startswith("nvapi-"):
            config["nvapi_key"] = raw_key
            config["openai_api_key"] = ""
        else:
            config["openai_api_key"] = raw_key
    if os.getenv("NVAPI_KEY"):
        config["nvapi_key"] = os.getenv("NVAPI_KEY")
    if config.get("openai_api_key", "").startswith("nvapi-"):
        if not config.get("nvapi_key"):
            config["nvapi_key"] = config["openai_api_key"]
        config["openai_api_key"] = ""
    if os.getenv("NEWSAPI_KEY"):
        config["newsapi_key"] = os.getenv("NEWSAPI_KEY")
    if os.getenv("GOOGLE_API_KEY"):
        config["google_api_key"] = os.getenv("GOOGLE_API_KEY")
    if os.getenv("ANTHROPIC_API_KEY"):
        config["anthropic_api_key"] = os.getenv("ANTHROPIC_API_KEY")
    if os.getenv("GROQ_API_KEY"):
        config["groq_api_key"] = os.getenv("GROQ_API_KEY")
    if os.getenv("HUGGINGFACE_API_KEY"):
        config["huggingface_api_key"] = os.getenv("HUGGINGFACE_API_KEY")
    return config


def save_config(config: dict[str, Any]) -> None:
    CONFIG_PATH.write_text(json.dumps(config, indent=2), encoding="utf-8")


def ensure_dirs() -> None:
    LOG_DIR.mkdir(exist_ok=True)
