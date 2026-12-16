from __future__ import annotations

import os
import json
from jarvis.config import load_config
from jarvis.logger import get_logger

logger = get_logger(__name__)


def ask_nvidia_ai(prompt: str, config: dict, nvapi_key: str) -> str | None:
    try:
        from openai import OpenAI

        client = OpenAI(
            api_key=nvapi_key,
            base_url="https://integrate.api.nvidia.com/v1",
            timeout=12.0
        )
        
        models_to_try = [
            "meta/llama-3.1-70b-instruct",
            "meta/llama-3.1-8b-instruct",
            "meta/llama-3.2-3b-instruct",
            "ibm/granite-3.0-8b-instruct",
            "deepseek-ai/deepseek-coder-6.7b-instruct",
            "ai21labs/jamba-1.5-large-instruct",
        ]
        
        preferred_model = os.getenv("JARVIS_MODEL") or config.get("nvidia_model")
        cfg_model = config.get("ai_model", "")
        if preferred_model:
            models_to_try.insert(0, preferred_model)
        elif cfg_model and "/" in cfg_model and not cfg_model.startswith("gpt-"):
            models_to_try.insert(0, cfg_model)

        for model in models_to_try:
            try:
                response = client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": "You are Jarvis, a hyper-competent and concise Windows desktop assistant."},
                        {"role": "user", "content": prompt},
                    ],
                    max_tokens=600,
                    temperature=0.6,
                )
                if response and response.choices and response.choices[0].message.content:
                    return response.choices[0].message.content.strip()
            except Exception as model_err:
                logger.debug("NVIDIA model %s failed: %s", model, model_err)
                continue
        return None
    except Exception as exc:
        logger.warning("NVIDIA AI failed: %s", exc)
        return None


def ask_google_ai(prompt: str, config: dict, api_key: str) -> str | None:
    """Supports both modern google-genai and legacy google-generativeai packages."""
    # 1. Try google.genai
    try:
        from google.genai import types
        from google.genai import client

        google_client = client.get_default_client(api_key=api_key)
        response = google_client.models.generate_content(
            model="gemini-1.5-flash",
            contents=prompt,
            config=types.GenerateConfig(
                temperature=0.6,
                max_output_tokens=500,
            ),
        )
        if response and response.text:
            return response.text.strip()
    except Exception as exc:
        logger.debug("google.genai SDK not used or failed: %s", exc)

    # 2. Try google.generativeai
    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-1.5-flash")
        response = model.generate_content(prompt)
        if response and response.text:
            return response.text.strip()
    except Exception as exc:
        logger.warning("Google GenerativeAI failed: %s", exc)

    return None


def ask_anthropic_ai(prompt: str, config: dict, api_key: str) -> str | None:
    try:
        import anthropic

        client = anthropic.Anthropic(api_key=api_key, timeout=12.0)
        response = client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=500,
            messages=[
                {"role": "user", "content": f"You are Jarvis, a concise helpful Windows desktop assistant. Question: {prompt}"},
            ],
        )
        return response.content[0].text.strip()
    except Exception as exc:
        logger.warning("Anthropic AI failed: %s", exc)
        return None


def ask_openai_ai(prompt: str, config: dict, api_key: str) -> str | None:
    try:
        from openai import OpenAI

        client = OpenAI(api_key=api_key, timeout=12.0)
        model = config.get("openai_model") or config.get("ai_model", "gpt-4o-mini")
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are Jarvis, a sharp, ultra-competent Windows desktop assistant."},
                {"role": "user", "content": prompt},
            ],
            max_tokens=500,
            temperature=0.6,
        )
        return response.choices[0].message.content.strip()
    except Exception as exc:
        logger.warning("OpenAI AI failed: %s", exc)
        return None


def ask_groq_ai(prompt: str, config: dict, groq_key: str) -> str | None:
    """Primary ultra-fast cloud LLM using Groq."""
    try:
        from openai import OpenAI

        client = OpenAI(
            api_key=groq_key,
            base_url="https://api.groq.com/openai/v1",
            timeout=12.0,
        )
        # Try latest active Groq models
        models_to_try = [
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b",
            "qwen/qwen3.8-27b",
            "qwen/qwen3.6-27b",
            "groq/compound",
            "groq/compound-mini",
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
        ]
        preferred_model = config.get("groq_model")
        if preferred_model:
            models_to_try.insert(0, preferred_model)

        for model in models_to_try:
            try:
                response = client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": "You are Jarvis, a hyper-competent, sharp Windows desktop AI assistant. Keep responses crisp and accurate."},
                        {"role": "user", "content": prompt},
                    ],
                    max_tokens=600,
                    temperature=0.5,
                )
                content = response.choices[0].message.content
                if content:
                    return content.strip()
            except Exception as model_err:
                logger.debug("Groq model %s error: %s", model, model_err)
                continue

        return None
    except Exception as exc:
        logger.warning("Groq AI initialization failed: %s", exc)
        return None


def transcribe_audio_groq(file_path: str, config: dict, groq_key: str) -> str | None:
    """Fast, accurate Whisper transcription via Groq with anti-hallucination prompt."""
    try:
        from openai import OpenAI
        client = OpenAI(
            api_key=groq_key,
            base_url="https://api.groq.com/openai/v1",
            timeout=15.0
        )
        with open(file_path, "rb") as audio_file:
            transcription = client.audio.transcriptions.create(
                file=(file_path, audio_file.read()),
                model="whisper-large-v3",
                response_format="text",
                language="en",
                temperature=0.0,
                prompt="Hey Jarvis, desktop computer voice command."
            )
        return str(transcription).strip()
    except Exception as exc:
        logger.warning("Groq Whisper AI failed: %s", exc)
        return None


def ask_ollama_ai(prompt: str) -> str | None:
    try:
        import requests

        response = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": "mistral",
                "prompt": f"You are Jarvis, a helpful Windows desktop assistant. Be concise. User: {prompt}",
                "stream": False,
            },
            timeout=8,
        )

        if response.status_code == 200:
            result = response.json()
            return result.get("response", "").strip()
        return None
    except Exception as exc:
        logger.debug("Ollama AI not available: %s", exc)
        return None


def ask_huggingface_ai(prompt: str, config: dict) -> str | None:
    try:
        import requests

        hf_key = os.getenv("HUGGINGFACE_API_KEY") or config.get("huggingface_api_key", "")
        if not hf_key:
            return None

        headers = {"Authorization": f"Bearer {hf_key}"}
        payload = {"inputs": f"You are Jarvis, helpful assistant. Question: {prompt}"}

        response = requests.post(
            "https://api-inference.huggingface.co/models/mistralai/Mistral-7B-Instruct-v0.1",
            headers=headers,
            json=payload,
            timeout=10,
        )

        if response.status_code != 200:
            return None

        result = response.json()
        if isinstance(result, list) and len(result) > 0:
            return result[0].get("generated_text", "").strip()
        if isinstance(result, dict):
            return result.get("generated_text", "").strip() or result.get("text", "").strip()
        return None
    except Exception as exc:
        logger.warning("HuggingFace AI failed: %s", exc)
        return None


def ask_g4f_ai(prompt: str) -> str | None:
    """Free AI engine using GPT4Free with safety timeout."""
    try:
        import g4f
        response = g4f.ChatCompletion.create(
            model=g4f.models.default,
            messages=[
                {"role": "system", "content": "You are Jarvis, a concise helpful Windows desktop assistant."},
                {"role": "user", "content": prompt}
            ],
            timeout=10,
        )
        if response:
            return response.strip()
        return None
    except Exception as exc:
        logger.debug("g4f AI failed: %s", exc)
        return None


def ask_duckduckgo(prompt: str) -> str | None:
    """Free instant answer fallback using DuckDuckGo."""
    try:
        import requests

        data = {
            "q": prompt,
            "format": "json",
            "no_redirect": 1,
            "no_html": 1,
            "skip_disambig": 1,
        }
        response = requests.get("https://api.duckduckgo.com/", params=data, timeout=5)
        if response.status_code != 200:
            return None
        result = response.json()
        answer = result.get("AbstractText") or result.get("Answer")
        if answer:
            return answer.strip()

        related = result.get("RelatedTopics")
        if isinstance(related, list) and related:
            first = related[0]
            if isinstance(first, dict):
                return (first.get("Text") or first.get("Result") or "").strip()
        return None
    except Exception as exc:
        logger.debug("DuckDuckGo fallback failed: %s", exc)
        return None


def ask_ai(prompt: str, config: dict) -> str | None:
    """Try multiple AI providers in order of speed and capability."""
    if not config.get("ai_enabled", True):
        return None

    ai_errors: list[str] = []

    def _try(provider_name: str, fn):
        try:
            result = fn()
            if result and len(result.strip()) > 0:
                return result.strip()
        except Exception as exc:
            logger.warning("%s failed: %s", provider_name, exc)
            ai_errors.append(f"{provider_name}: {exc}")
        return None

    # 1. Primary: Groq (Ultra-fast LLM)
    groq_key = os.getenv("GROQ_API_KEY") or config.get("groq_api_key")
    if groq_key:
        result = _try("Groq", lambda: ask_groq_ai(prompt, config, groq_key))
        if result:
            return result

    # 2. NVIDIA NIM (if nvapi key present in env or config)
    nvapi_key = (
        os.getenv("NVAPI_KEY") 
        or config.get("nvapi_key") 
        or (os.getenv("OPENAI_API_KEY") if os.getenv("OPENAI_API_KEY", "").startswith("nvapi-") else None)
        or (config.get("openai_api_key") if config.get("openai_api_key", "").startswith("nvapi-") else None)
    )
    if nvapi_key:
        result = _try("NVIDIA NIM", lambda: ask_nvidia_ai(prompt, config, nvapi_key))
        if result:
            return result

    # 3. OpenAI (GPT-4o / GPT-4o-mini) - Only if key starts with sk-
    openai_key = os.getenv("OPENAI_API_KEY") or config.get("openai_api_key")
    if openai_key and openai_key.startswith("sk-"):
        result = _try("OpenAI", lambda: ask_openai_ai(prompt, config, openai_key))
        if result:
            return result

    # 4. Google Gemini
    google_key = os.getenv("GOOGLE_API_KEY") or config.get("google_api_key")
    if google_key:
        result = _try("Google Gemini", lambda: ask_google_ai(prompt, config, google_key))
        if result:
            return result

    # 5. Anthropic Claude
    anthropic_key = os.getenv("ANTHROPIC_API_KEY") or config.get("anthropic_api_key")
    if anthropic_key:
        result = _try("Anthropic", lambda: ask_anthropic_ai(prompt, config, anthropic_key))
        if result:
            return result

    # 6. GPT4Free (g4f) - Free fallback
    result = _try("g4f (Free)", lambda: ask_g4f_ai(prompt))
    if result:
        return result

    # 7. Local Ollama
    result = _try("Ollama (Local)", lambda: ask_ollama_ai(prompt))
    if result:
        return result

    # 8. HuggingFace
    result = _try("HuggingFace", lambda: ask_huggingface_ai(prompt, config))
    if result:
        return result

    # 9. Free Search / Answer Fallback (DuckDuckGo)
    result = _try("DuckDuckGo", lambda: ask_duckduckgo(prompt))
    if result:
        return result

    if ai_errors:
        logger.warning("All AI providers encountered issues: %s", " | ".join(ai_errors[:3]))
    return None
