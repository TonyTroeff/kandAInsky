# kandAInsky — agent guidelines

Rules for anyone (human or AI) working on this repository.

## Key points

### Cross-platform

The application must run on **Windows**, **macOS**, and **Linux** with the same behavior.

- Use `pathlib` for all file paths.
- Do not use Win32 APIs, `os.startfile`, the `py` launcher, or other OS-specific tools in application code.
- Keep the command bar **inside the window** (e.g. a `Menubutton` for File), not the native menu bar, so layout stays consistent on macOS.
- Use a font fallback list for UI text (e.g. Segoe UI, Helvetica, DejaVu Sans, then Tk default) so missing fonts do not break the header.
- Load `.env` from the project directory (next to `pyproject.toml`), not from hardcoded absolute paths.

### Stack

- **UI:** Python standard library `tkinter`, **Pillow** for images.
- **AI (later):** [OpenRouter](https://openrouter.ai/) via the official `openrouter` Python package. Store `OPENROUTER_API_KEY` in `.env` and load with `python-dotenv`. Do not call OpenRouter until an AI feature is explicitly implemented.

### Dependencies

- Declare **direct** dependencies in `pyproject.toml`.
- Lock **direct and transitive** dependencies in `uv.lock` (use `uv sync` / `uv lock`).
- Use a **`.venv`** virtual environment. Do not add or rely on `requirements.txt`.

### Image view

- The opened image uses all workspace below the logo and command bar.
- Scale with a single factor: `scale = min(avail_w / img_w, avail_h / img_h)`; draw size is `(img_w * scale, img_h * scale)`; center in the workspace.
- **Never** stretch to non-uniform dimensions, **never** crop to fill, **never** change aspect ratio.

## Project entry points

- Console script: `kandainsky` (after `uv sync` in `.venv`).
- Module: `python -m kandainsky`.
