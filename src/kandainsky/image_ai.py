"""OpenRouter vision and Decisions helpers."""

from __future__ import annotations

import base64
import io
import math
from dataclasses import dataclass

from openrouter import OpenRouter
from openrouter.components.decisionsboxanswer import DecisionsBoxAnswer
from openrouter.components.decisionsnoulanswer import DecisionsNoulAnswer
from PIL import Image

DESCRIPTION_MODEL = "qwen/qwen3-vl-8b-instruct"
DETECTION_MODEL = "typesafe/jev-1.14"

JEV_MIN_SIDE = 256
JEV_MAX_SIDE = 1568
JEV_MIN_PIXELS = 78_400
JEV_MAX_PIXELS = 2_458_624
NOUL_PRESENT_THRESHOLD = 0.5


@dataclass(frozen=True)
class ObjectDetectionResult:
    found: bool
    left: float | None = None
    top: float | None = None
    right: float | None = None
    bottom: float | None = None
    confidence: float | None = None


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


def _jev_uniform_scale(w: int, h: int) -> float:
    if w <= 0 or h <= 0:
        raise ValueError("Image has no size.")

    s_min_side = max(JEV_MIN_SIDE / w, JEV_MIN_SIDE / h)
    s_max_side = min(JEV_MAX_SIDE / w, JEV_MAX_SIDE / h)
    if s_min_side > s_max_side:
        raise ValueError(
            "This image's aspect ratio cannot be encoded for object detection."
        )

    area = w * h
    s_min_pixels = math.sqrt(JEV_MIN_PIXELS / area)
    s_max_pixels = math.sqrt(JEV_MAX_PIXELS / area)
    s_low = max(s_min_side, s_min_pixels)
    s_high = min(s_max_side, s_max_pixels)
    if s_low > s_high:
        raise ValueError(
            "This image's size cannot be encoded for object detection."
        )
    return s_high


def image_to_jev_jpeg_data_url(image: Image.Image) -> str:
    """Encode image as a JPEG data URL sized for Jev multimodal limits."""
    rgb = image.convert("RGB")
    w, h = rgb.size
    scale = _jev_uniform_scale(w, h)
    new_w = max(JEV_MIN_SIDE, min(JEV_MAX_SIDE, round(w * scale)))
    new_h = max(JEV_MIN_SIDE, min(JEV_MAX_SIDE, round(h * scale)))
    pixels = new_w * new_h
    if pixels < JEV_MIN_PIXELS or pixels > JEV_MAX_PIXELS:
        raise ValueError(
            "This image's size cannot be encoded for object detection."
        )
    if new_w != w or new_h != h:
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


def request_object_detection(
    api_key: str,
    description: str,
    question: str,
    data_url: str,
) -> ObjectDetectionResult:
    with OpenRouter(api_key=api_key) as client:
        result = client.alpha.decisions.create(
            model=DETECTION_MODEL,
            state=[
                "Description of the photo:",
                description,
                "Photo:",
                {"type": "image_url", "image_url": {"url": data_url}},
            ],
            questions={
                "target": {"type": "box", "instructions": question},
                "present": {"type": "noul", "instructions": question},
            },
        )

    present_answer = result.answers.get("present")
    if not isinstance(present_answer, DecisionsNoulAnswer):
        raise RuntimeError("The model returned an unexpected presence answer.")
    if present_answer.noul < NOUL_PRESENT_THRESHOLD:
        return ObjectDetectionResult(found=False)

    target_answer = result.answers.get("target")
    if not isinstance(target_answer, DecisionsBoxAnswer):
        raise RuntimeError("The model returned an unexpected box answer.")

    box = target_answer.box
    return ObjectDetectionResult(
        found=True,
        left=box.left,
        top=box.top,
        right=box.right,
        bottom=box.bottom,
        confidence=target_answer.confidence,
    )
