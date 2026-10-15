# kandAInsky

Cross-platform desktop app for creative and interactive AI work over images. The current shell lets you open an image and view it in the workspace below the header; aspect ratio is always preserved. AI features via [OpenRouter](https://openrouter.ai/) are planned; dependencies are wired, but nothing calls the API yet.

**Stack:** Python, tkinter, Pillow.

## Requirements

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) (recommended for installing from the lockfile)

## Setup

```bash
python -m venv .venv
uv sync
```

Copy `.env.example` to `.env` and set `OPENROUTER_API_KEY` when you add AI features.

## Run

Activate the virtual environment, then:

```bash
kandainsky
```

Or:

```bash
python -m kandainsky
```

Use **File → Open image…** to load PNG, JPEG, WebP, BMP, or GIF files.

## Project notes

Contributor and agent guidelines (cross-platform rules, dependency policy, image scaling) are in [AGENTS.md](AGENTS.md).
