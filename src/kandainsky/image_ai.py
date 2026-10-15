"""OpenRouter vision helpers for image description."""

from __future__ import annotations

import base64
import io

from openrouter import OpenRouter
from PIL import Image

DESCRIPTION_MODEL = "qwen/qwen3-vl-8b-instruct"


def image_to_jpeg_data_url(image: Image.Image, max_side: int) -> str:
    """Encode image as a JPEG data URL, scaling down if needed."""
    rgb = image.convert("RGB")
    w, h = rgb.size
    if max(w, h) > max_side:
        scale = max_side / max(w, h)
        new_w = max(1, round(w * scale))
        new_h = max(1, round(h * scale))
        rgb = rgb.resize((new_w, new_h), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    rgb.save(buf, format="JPEG", quality=85)
    b64 = base64.standard_b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def _extract_assistant_text(content: object) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                text = item.get("text")
                if isinstance(text, str):
                    parts.append(text)
        return "\n".join(parts).strip()
    return str(content).strip()


def request_image_description(api_key: str, prompt: str, data_url: str) -> str:
    with OpenRouter(api_key=api_key) as client:
        result = client.chat.send(
            model=DESCRIPTION_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": data_url}},
                    ],
                }
            ],
        )
    if not result.choices:
        raise RuntimeError("The model returned no choices.")
    text = _extract_assistant_text(result.choices[0].message.content)
    if not text:
        raise RuntimeError("The model returned an empty description.")
    return text
