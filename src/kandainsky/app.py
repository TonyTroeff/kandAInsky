"""kandAInsky desktop shell — open and display images with uniform scaling."""

from __future__ import annotations

import os
import threading
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import filedialog, messagebox

from dotenv import load_dotenv
from PIL import Image, ImageTk

from kandainsky.image_ai import image_to_jpeg_data_url, request_image_description

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

HEADER_HEIGHT = 56
DEFAULT_WIDTH = 1100
DEFAULT_HEIGHT = 720
MIN_WIDTH = 480
MIN_HEIGHT = 360

DESCRIPTION_PANEL_WIDTH = 320
VISION_MAX_SIDE = 1280

FONT_CANDIDATES = ("Segoe UI", "Helvetica", "DejaVu Sans")
WORDMARK_SIZE = 18

IMAGE_FILETYPES = (
    ("Image files", "*.png;*.jpg;*.jpeg;*.webp;*.bmp;*.gif"),
    ("All files", "*.*"),
)

RESIZE_DEBOUNCE_MS = 50

DESCRIPTION_HINT = "Open an image, then click Generate Description."
GENERATING_TEXT = "Generating…"


def project_env_path() -> Path:
    return PROJECT_ROOT / ".env"


def load_project_env() -> None:
    load_dotenv(project_env_path())


def fit_display_size(
    img_w: int, img_h: int, avail_w: int, avail_h: int
) -> tuple[int, int, float]:
    """Return draw width, height, and scale; preserve aspect ratio, fit inside bounds."""
    if img_w <= 0 or img_h <= 0 or avail_w <= 0 or avail_h <= 0:
        return 0, 0, 0.0
    scale = min(avail_w / img_w, avail_h / img_h)
    return round(img_w * scale), round(img_h * scale), scale


def pick_font(root: tk.Misc, candidates: tuple[str, ...], size: int) -> tuple[str, int]:
    families = set(tkfont.families(root))
    for name in candidates:
        if name in families:
            return (name, size)
    return (tkfont.nametofont("TkDefaultFont").actual("family"), size)


class KandAInskyApp:
    def __init__(self) -> None:
        load_project_env()

        self.root = tk.Tk()
        self.root.title("kandAInsky")
        self.root.geometry(f"{DEFAULT_WIDTH}x{DEFAULT_HEIGHT}")
        self.root.minsize(MIN_WIDTH, MIN_HEIGHT)
        self.root.configure(bg="#1a1a1e")

        self._source_image: Image.Image | None = None
        self._photo: ImageTk.PhotoImage | None = None
        self._resize_after_id: str | None = None
        self._generating = False

        self._build_header()
        self._build_workspace()
        self.root.bind("<Configure>", self._on_root_configure)

    def _header_button_style(self, menu_font: tuple[str, int]) -> dict[str, object]:
        return {
            "font": (menu_font[0], menu_font[1]),
            "bg": "#3a3a42",
            "fg": "#f0f0f2",
            "activebackground": "#4a4a54",
            "activeforeground": "#f0f0f2",
            "relief": tk.RAISED,
            "cursor": "hand2",
        }

    def _build_header(self) -> None:
        self.header = tk.Frame(self.root, height=HEADER_HEIGHT, bg="#25252b")
        self.header.pack(fill=tk.X, side=tk.TOP)
        self.header.pack_propagate(False)

        left = tk.Frame(self.header, bg="#25252b")
        left.pack(side=tk.LEFT, padx=(12, 0), pady=8)

        self.logo_canvas = tk.Canvas(
            left,
            width=40,
            height=40,
            bg="#25252b",
            highlightthickness=0,
        )
        self.logo_canvas.pack(side=tk.LEFT)
        self._draw_logo()

        wordmark_font = pick_font(self.root, FONT_CANDIDATES, WORDMARK_SIZE)
        tk.Label(
            left,
            text="kandAInsky",
            font=(wordmark_font[0], wordmark_font[1], "bold"),
            fg="#f0f0f2",
            bg="#25252b",
        ).pack(side=tk.LEFT, padx=(10, 0))

        right = tk.Frame(self.header, bg="#25252b")
        right.pack(side=tk.RIGHT, padx=12, pady=8)

        menu_font = pick_font(self.root, FONT_CANDIDATES, 11)
        btn_style = self._header_button_style(menu_font)

        self.file_btn = tk.Menubutton(
            right,
            text="File",
            direction="below",
            **btn_style,
        )
        self.file_btn.pack(side=tk.RIGHT)

        file_menu = tk.Menu(
            self.file_btn,
            tearoff=0,
            bg="#3a3a42",
            fg="#f0f0f2",
            activebackground="#5a5a64",
            activeforeground="#f0f0f2",
        )
        file_menu.add_command(label="Open image…", command=self.open_image)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.quit)
        self.file_btn["menu"] = file_menu

        self.generate_btn = tk.Button(
            right,
            text="Generate Description",
            command=self.generate_description,
            **btn_style,
        )
        self.generate_btn.pack(side=tk.RIGHT, padx=(0, 8))

    def _draw_logo(self) -> None:
        c = self.logo_canvas
        c.create_oval(2, 8, 22, 28, fill="#e63946", outline="")
        c.create_oval(14, 2, 34, 22, fill="#f4a261", outline="")
        c.create_oval(10, 18, 30, 38, fill="#457b9d", outline="")
        c.create_oval(22, 12, 38, 28, fill="#2a9d8f", outline="")

    def _build_workspace(self) -> None:
        self.workspace = tk.Frame(self.root, bg="#121216")
        self.workspace.pack(fill=tk.BOTH, expand=True)

        self.image_pane = tk.Frame(self.workspace, bg="#121216")
        self.image_pane.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.image_label = tk.Label(
            self.image_pane,
            bg="#121216",
            anchor=tk.CENTER,
        )
        self.image_label.pack(fill=tk.BOTH, expand=True)

        hint_font = pick_font(self.root, FONT_CANDIDATES, 12)
        self.placeholder = tk.Label(
            self.image_pane,
            text="File → Open image…",
            font=(hint_font[0], hint_font[1]),
            fg="#6b6b76",
            bg="#121216",
        )
        self.placeholder.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        self.description_panel = tk.Frame(
            self.workspace,
            width=DESCRIPTION_PANEL_WIDTH,
            bg="#1a1a1e",
        )
        self.description_panel.pack(side=tk.RIGHT, fill=tk.Y)
        self.description_panel.pack_propagate(False)

        panel_title_font = pick_font(self.root, FONT_CANDIDATES, 11)
        tk.Label(
            self.description_panel,
            text="Description",
            font=(panel_title_font[0], panel_title_font[1], "bold"),
            fg="#c8c8d0",
            bg="#1a1a1e",
            anchor=tk.W,
        ).pack(fill=tk.X, padx=12, pady=(12, 6))

        text_frame = tk.Frame(self.description_panel, bg="#1a1a1e")
        text_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 12))

        body_font = pick_font(self.root, FONT_CANDIDATES, 11)
        self.description_text = tk.Text(
            text_frame,
            wrap=tk.WORD,
            font=(body_font[0], body_font[1]),
            bg="#25252b",
            fg="#e8e8ec",
            insertbackground="#e8e8ec",
            relief=tk.FLAT,
            padx=10,
            pady=10,
            state=tk.DISABLED,
        )
        scrollbar = tk.Scrollbar(
            text_frame,
            command=self.description_text.yview,
            bg="#3a3a42",
            troughcolor="#1a1a1e",
        )
        self.description_text.configure(yscrollcommand=scrollbar.set)
        self.description_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self._set_description_panel_text(DESCRIPTION_HINT)

    def _set_description_panel_text(self, text: str) -> None:
        self.description_text.configure(state=tk.NORMAL)
        self.description_text.delete("1.0", tk.END)
        self.description_text.insert(tk.END, text)
        self.description_text.configure(state=tk.DISABLED)

    def _on_root_configure(self, event: tk.Event) -> None:
        if event.widget is not self.root:
            return
        if self._source_image is None:
            return
        if self._resize_after_id is not None:
            self.root.after_cancel(self._resize_after_id)
        self._resize_after_id = self.root.after(
            RESIZE_DEBOUNCE_MS, self._refresh_image_display
        )

    def open_image(self) -> None:
        path_str = filedialog.askopenfilename(
            title="Open image",
            filetypes=IMAGE_FILETYPES,
        )
        if not path_str:
            return
        path = Path(path_str)
        try:
            loaded = Image.open(path)
            if getattr(loaded, "n_frames", 1) > 1:
                loaded.seek(0)
            self._source_image = loaded.convert("RGBA")
        except OSError as exc:
            messagebox.showerror("Open image", f"Could not open image:\n{exc}")
            return

        self.placeholder.place_forget()
        if not self._generating:
            self._set_description_panel_text(DESCRIPTION_HINT)
        self._refresh_image_display()

    def generate_description(self) -> None:
        if self._generating:
            return
        if self._source_image is None:
            messagebox.showerror(
                "Generate Description",
                "Open an image first (File → Open image…).",
            )
            return

        api_key = (os.environ.get("OPENROUTER_API_KEY") or "").strip()
        if not api_key:
            messagebox.showerror(
                "Generate Description",
                "Set OPENROUTER_API_KEY in the project .env file.",
            )
            return

        prompt = (os.environ.get("DESCRIPTION_PROMPT") or "").strip()
        if not prompt:
            messagebox.showerror(
                "Generate Description",
                "Set DESCRIPTION_PROMPT in the project .env file.",
            )
            return

        try:
            data_url = image_to_jpeg_data_url(self._source_image, VISION_MAX_SIDE)
        except OSError as exc:
            messagebox.showerror(
                "Generate Description",
                f"Could not prepare the image:\n{exc}",
            )
            return

        self._generating = True
        self.generate_btn.configure(state=tk.DISABLED)
        self._set_description_panel_text(GENERATING_TEXT)

        def worker() -> None:
            try:
                description = request_image_description(api_key, prompt, data_url)
            except Exception as exc:  # noqa: BLE001 — show any API/network error in UI
                self.root.after(
                    0,
                    lambda: self._on_description_failed(str(exc)),
                )
                return
            self.root.after(
                0,
                lambda: self._on_description_ready(description),
            )

        threading.Thread(target=worker, daemon=True).start()

    def _on_description_ready(self, description: str) -> None:
        self._generating = False
        self.generate_btn.configure(state=tk.NORMAL)
        self._set_description_panel_text(description)

    def _on_description_failed(self, message: str) -> None:
        self._generating = False
        self.generate_btn.configure(state=tk.NORMAL)
        messagebox.showerror("Generate Description", message)

    def _image_pane_size(self) -> tuple[int, int]:
        self.image_pane.update_idletasks()
        w = self.image_pane.winfo_width()
        h = self.image_pane.winfo_height()
        return w, h

    def _refresh_image_display(self) -> None:
        self._resize_after_id = None
        if self._source_image is None:
            return

        avail_w, avail_h = self._image_pane_size()
        if avail_w < 2 or avail_h < 2:
            return

        img_w, img_h = self._source_image.size
        draw_w, draw_h, _ = fit_display_size(img_w, img_h, avail_w, avail_h)
        if draw_w < 1 or draw_h < 1:
            return

        resized = self._source_image.resize((draw_w, draw_h), Image.Resampling.LANCZOS)
        self._photo = ImageTk.PhotoImage(resized)
        self.image_label.configure(image=self._photo)

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    KandAInskyApp().run()


if __name__ == "__main__":
    main()
