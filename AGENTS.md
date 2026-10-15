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
- **AI:** [OpenRouter](https://openrouter.ai/) via the official `openrouter` Python package.

### Dependencies

- Declare **direct** dependencies in `pyproject.toml`.
- Lock **direct and transitive** dependencies in `uv.lock` (use `uv sync` / `uv lock`).

## Project entry points

- Console script: `kandainsky` (after `uv sync` in `.venv`).
- Module: `python -m kandainsky`.
