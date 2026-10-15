# kandAInsky

Cross-platform desktop app for creative and interactive AI work over images. Open an image in the workspace (aspect ratio preserved), use **Generate Description** in the header to get a plain-language description in the top half of the right panel (powered by [OpenRouter](https://openrouter.ai/) and `qwen/qwen3-vl-8b-instruct`), then enter a question in the bottom half and click **Detect Object** to locate one object with `typesafe/jev-1.14` and draw its bounding box and confidence on the image.

**Stack:** Python, tkinter, Pillow.

## Requirements

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) (recommended for installing from the lockfile)

## Setup

```bash
python -m venv .venv
uv sync
```

Copy `.env.example` to `.env`, set `OPENROUTER_API_KEY`, and adjust `DESCRIPTION_PROMPT` if you want a different instruction for image descriptions.

## Run

Activate the virtual environment, then:

```bash
kandainsky
```

Or:

```bash
python -m kandainsky
```

Use **Open Image** to load PNG, JPEG, WebP, BMP, or GIF files, **Generate Description** to fill the description panel, then type a detection question and click **Detect Object** (enabled only after a description exists).

## Project notes

Contributor and agent guidelines (cross-platform rules, dependency policy, image scaling) are in [AGENTS.md](AGENTS.md).
