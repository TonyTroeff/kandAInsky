# kandAInsky

Cross-platform desktop app for creative and interactive AI work over images. Open an image in the workspace (aspect ratio preserved) and use **Generate Description** in the header to get a plain-language description in the panel on the right, powered by [OpenRouter](https://openrouter.ai/) and the `qwen/qwen3-vl-8b-instruct` vision model.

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

Use **File → Open image…** to load PNG, JPEG, WebP, BMP, or GIF files, then **Generate Description** to fill the right-hand description panel.

## Project notes

Contributor and agent guidelines (cross-platform rules, dependency policy, image scaling) are in [AGENTS.md](AGENTS.md).
