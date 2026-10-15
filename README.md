# kandAInsky

Cross-platform desktop app for AI over images: describe, edit, and detect objects via [OpenRouter](https://openrouter.ai/). Each **Make edits** run applies to the image currently on screen, not the original file.

**Stack:** Python, tkinter, Pillow.

## Setup

```bash
python -m venv .venv
uv sync
```

Copy `.env.example` to `.env` and set `OPENROUTER_API_KEY`. Other models and prompts are optional env vars.

## Run

```bash
kandainsky
```

(or `python -m kandainsky`)

Open an image, then use **Generate Description**, **Make edits** (modification field), and **Detect Object** (after a description exists).

Contributor guidelines: [AGENTS.md](AGENTS.md).
