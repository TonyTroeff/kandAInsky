"""kandAInsky desktop shell — open and display images with uniform scaling."""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import filedialog, messagebox

from dotenv import load_dotenv
from PIL import Image, ImageTk

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

HEADER_HEIGHT = 56
DEFAULT_WIDTH = 1100
DEFAULT_HEIGHT = 720
MIN_WIDTH = 480
MIN_HEIGHT = 360

FONT_CANDIDATES = ("Segoe UI", "Helvetica", "DejaVu Sans")
WORDMARK_SIZE = 18

IMAGE_FILETYPES = (
    ("Image files", "*.png;*.jpg;*.jpeg;*.webp;*.bmp;*.gif"),
    ("All files", "*.*"),
)

RESIZE_DEBOUNCE_MS = 50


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

        self._build_header()
        self._build_workspace()
        self.root.bind("<Configure>", self._on_root_configure)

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
        self.file_btn = tk.Menubutton(
            right,
            text="File",
            relief=tk.RAISED,
            direction="below",
            font=(menu_font[0], menu_font[1]),
            bg="#3a3a42",
            fg="#f0f0f2",
            activebackground="#4a4a54",
            activeforeground="#f0f0f2",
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

    def _draw_logo(self) -> None:
        c = self.logo_canvas
        c.create_oval(2, 8, 22, 28, fill="#e63946", outline="")
        c.create_oval(14, 2, 34, 22, fill="#f4a261", outline="")
        c.create_oval(10, 18, 30, 38, fill="#457b9d", outline="")
        c.create_oval(22, 12, 38, 28, fill="#2a9d8f", outline="")

    def _build_workspace(self) -> None:
        self.workspace = tk.Frame(self.root, bg="#121216")
        self.workspace.pack(fill=tk.BOTH, expand=True)

        self.image_label = tk.Label(
            self.workspace,
            bg="#121216",
            anchor=tk.CENTER,
        )
        self.image_label.pack(fill=tk.BOTH, expand=True)

        hint_font = pick_font(self.root, FONT_CANDIDATES, 12)
        self.placeholder = tk.Label(
            self.workspace,
            text="File → Open image…",
            font=(hint_font[0], hint_font[1]),
            fg="#6b6b76",
            bg="#121216",
        )
        self.placeholder.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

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
        self._refresh_image_display()

    def _workspace_size(self) -> tuple[int, int]:
        self.workspace.update_idletasks()
        w = self.workspace.winfo_width()
        h = self.workspace.winfo_height()
        return w, h

    def _refresh_image_display(self) -> None:
        self._resize_after_id = None
        if self._source_image is None:
            return

        avail_w, avail_h = self._workspace_size()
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
