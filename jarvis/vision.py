import os
import base64
from io import BytesIO
from typing import Optional, Tuple

from jarvis.config import load_config
from jarvis.logger import get_logger
from jarvis.tools.os_control import ocr_screen_text

logger = get_logger(__name__)


def take_base64_screenshot(region: Optional[Tuple[int, int, int, int]] = None) -> str | None:
    """Takes a screenshot of the entire screen or a specific region (x, y, width, height) and returns base64 jpeg."""
    try:
        try:
            import pyautogui
            if region:
                image = pyautogui.screenshot(region=region)
            else:
                image = pyautogui.screenshot()
        except Exception:
            from PIL import ImageGrab
            if region:
                bbox = (region[0], region[1], region[0] + region[2], region[1] + region[3])
                image = ImageGrab.grab(bbox=bbox)
            else:
                image = ImageGrab.grab()

        if image.mode != "RGB":
            image = image.convert("RGB")
            
        buffered = BytesIO()
        image.save(buffered, format="JPEG", quality=85)
        img_str = base64.b64encode(buffered.getvalue()).decode("utf-8")
        return f"data:image/jpeg;base64,{img_str}"
    except Exception as e:
        logger.error("Failed to capture screenshot for vision: %s", e)
        return None


def ask_vision_ai(question: str, region: Optional[Tuple[int, int, int, int]] = None) -> str:
    """Analyzes the current screen using OpenAI Vision, NVIDIA NIM Vision, Google Gemini, or Local Windows OCR."""
    config = load_config()
    openai_key = os.getenv("OPENAI_API_KEY") or config.get("openai_api_key", "")
    nvapi_key = config.get("nvapi_key") or (openai_key if openai_key.startswith("nvapi-") else "")
    google_key = os.getenv("GOOGLE_API_KEY") or config.get("google_api_key", "")

    base64_image = take_base64_screenshot(region=region)

    # 1. Try NVIDIA NIM Vision (meta/llama-3.2-11b-vision-instruct)
    if nvapi_key and base64_image:
        try:
            from openai import OpenAI
            client = OpenAI(
                api_key=nvapi_key,
                base_url="https://integrate.api.nvidia.com/v1",
                timeout=15.0
            )
            response = client.chat.completions.create(
                model="meta/llama-3.2-11b-vision-instruct",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": f"You are Jarvis, looking directly at the user's desktop screen. Answer this query sharply: {question}"},
                            {"type": "image_url", "image_url": {"url": base64_image}},
                        ],
                    }
                ],
                max_tokens=600,
                temperature=0.3
            )
            if response.choices and response.choices[0].message.content:
                return response.choices[0].message.content.strip()
        except Exception as e:
            logger.warning("NVIDIA NIM Vision failed: %s", e)

    # 2. Try OpenAI Vision (GPT-4o-mini / GPT-4o) - Only if key starts with sk-
    if openai_key and openai_key.startswith("sk-") and base64_image:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=openai_key, timeout=15.0)
            
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": f"You are Jarvis, looking directly at the user's desktop screen. Answer this query sharply: {question}"
                            },
                            {"type": "image_url", "image_url": {"url": base64_image}},
                        ],
                    }
                ],
                max_tokens=600,
                temperature=0.3
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.warning("OpenAI Vision failed: %s", e)

    # 3. Try Google Gemini Vision (gemini-1.5-flash)
    if google_key and base64_image:
        # Try google.genai first
        try:
            from google.genai import client, types
            from PIL import Image
            
            img_bytes = base64.b64decode(base64_image.split(",")[1])
            img = Image.open(BytesIO(img_bytes))
            
            google_client = client.get_default_client(api_key=google_key)
            response = google_client.models.generate_content(
                model="gemini-1.5-flash",
                contents=[f"You are Jarvis looking at user screen. Answer: {question}", img]
            )
            if response and response.text:
                return response.text.strip()
        except Exception as e:
            logger.debug("google.genai vision fallback: %s", e)

        # Try google.generativeai
        try:
            import google.generativeai as genai
            from PIL import Image
            
            genai.configure(api_key=google_key)
            model = genai.GenerativeModel("gemini-1.5-flash")
            
            img_bytes = base64.b64decode(base64_image.split(",")[1])
            img = Image.open(BytesIO(img_bytes))
            
            response = model.generate_content([
                f"You are Jarvis, looking at the user's computer screen. Answer: {question}",
                img
            ])
            if response and response.text:
                return response.text.strip()
        except Exception as e:
            logger.warning("Google GenerativeAI Vision failed: %s", e)

    # 4. High-Tech Local Offline Screen OCR Fallback
    ocr_result = ocr_screen_text(region=region)
    if "Screen OCR Extracted Text:" in ocr_result:
        from jarvis.ai_providers import ask_ai
        screen_text = ocr_result.replace("Screen OCR Extracted Text:\n", "")
        summary_prompt = (
            f"The user asked: '{question}'.\n"
            f"Here is the text extracted live from their screen via OCR:\n"
            f"\"\"\"\n{screen_text[:1500]}\n\"\"\"\n"
            f"Answer the user's question based on this screen text in a sharp, helpful manner."
        )
        ai_summary = ask_ai(summary_prompt, config)
        if ai_summary and not ai_summary.startswith("All AI"):
            return ai_summary
        return f"Live Screen OCR Reading:\n{screen_text[:500]}"

    return (
        "Captured screen image, but no Vision API key was found and OCR text was empty. "
        "Add your 'google_api_key' or 'openai_api_key' in config.json for deep multimodal vision reasoning."
    )


def ask_vision_ai_with_image(question: str, image_path: str) -> str:
    """Analyzes an image file (e.g. from webcam capture) using Vision AI."""
    config = load_config()
    openai_key = os.getenv("OPENAI_API_KEY") or config.get("openai_api_key", "")
    nvapi_key = config.get("nvapi_key") or (openai_key if openai_key.startswith("nvapi-") else "")
    google_key = os.getenv("GOOGLE_API_KEY") or config.get("google_api_key", "")

    try:
        with open(image_path, "rb") as f:
            img_bytes = f.read()
            img_b64 = base64.b64encode(img_bytes).decode("utf-8")
            base64_image = f"data:image/jpeg;base64,{img_b64}"
    except Exception as e:
        return f"Failed to load captured camera image: {e}"

    # 1. Try NVIDIA NIM Vision
    if nvapi_key:
        try:
            from openai import OpenAI
            client = OpenAI(
                api_key=nvapi_key,
                base_url="https://integrate.api.nvidia.com/v1",
                timeout=15.0
            )
            response = client.chat.completions.create(
                model="meta/llama-3.2-11b-vision-instruct",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": f"You are Jarvis, inspecting an image from the user's camera. Query: {question}"},
                            {"type": "image_url", "image_url": {"url": base64_image}},
                        ],
                    }
                ],
                max_tokens=600,
                temperature=0.3
            )
            if response.choices and response.choices[0].message.content:
                return response.choices[0].message.content.strip()
        except Exception as e:
            logger.warning("NVIDIA NIM Vision on camera failed: %s", e)

    # 2. Try OpenAI Vision (GPT-4o-mini) - Only if key starts with sk-
    if openai_key and openai_key.startswith("sk-"):
        try:
            from openai import OpenAI
            client = OpenAI(api_key=openai_key, timeout=15.0)
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": f"You are Jarvis, inspecting an image from the user's camera. Query: {question}"},
                            {"type": "image_url", "image_url": {"url": base64_image}},
                        ],
                    }
                ],
                max_tokens=600,
                temperature=0.3
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.warning("OpenAI Vision on camera failed: %s", e)

    # 3. Try Google Gemini Vision
    if google_key:
        try:
            import google.generativeai as genai
            from PIL import Image
            genai.configure(api_key=google_key)
            model = genai.GenerativeModel("gemini-1.5-flash")
            img = Image.open(image_path)
            response = model.generate_content([
                f"You are Jarvis, inspecting a live camera photo. Query: {question}",
                img
            ])
            if response and response.text:
                return response.text.strip()
        except Exception as e:
            logger.warning("Gemini Vision on camera failed: %s", e)

    return f"Camera frame captured successfully ({os.path.basename(image_path)}). To enable AI image description, configure 'google_api_key' or 'openai_api_key' in config.json."

