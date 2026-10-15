"""kandAInsky desktop shell — open and display images with uniform scaling."""

from __future__ import annotations

import os
import threading
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import filedialog, messagebox

from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont, ImageTk

from kandainsky.image_ai import (
    ObjectDetectionResult,
    image_to_jev_jpeg_data_url,
    image_to_jpeg_data_url,
    request_image_description,
    request_image_edit,
    request_object_detection,
)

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
DETECTING_TEXT = "Detecting…"
EDITING_TEXT = "Editing…"
DEFAULT_EDIT_MODEL = "meta/muse-image"
NO_MATCH_TEXT = "No matching object found."
BOX_COLOR = "#e63946"
BOX_BACKING = "#1a1a1e"
CONFIDENCE_FONT_SIZE = 14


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


def _confidence_font() -> ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=CONFIDENCE_FONT_SIZE)
    except TypeError:
        return ImageFont.load_default()


def _draw_detection_overlay(
    image: Image.Image,
    left: float,
    top: float,
    right: float,
    bottom: float,
    confidence: float | None,
) -> Image.Image:
    overlay = image.copy()
    draw = ImageDraw.Draw(overlay)
    w, h = overlay.size
    x1 = round(left * w)
    y1 = round(top * h)
    x2 = round(right * w)
    y2 = round(bottom * h)
    line_w = max(2, round(min(w, h) * 0.004))
    draw.rectangle([x1, y1, x2, y2], outline=BOX_COLOR, width=line_w)

    if confidence is None:
        return overlay

    label = f"{round(confidence * 100)}%"
    font = _confidence_font()
    text_bbox = draw.textbbox((0, 0), label, font=font)
    text_w = text_bbox[2] - text_bbox[0]
    text_h = text_bbox[3] - text_bbox[1]
    padding = 2
    label_x = x1
    label_y = y1 - text_h - 2 * padding
    if label_y < 0:
        label_y = y1 + padding
    backing = [
        label_x - padding,
        label_y - padding,
        label_x + text_w + padding,
        label_y + text_h + padding,
    ]
    draw.rectangle(backing, fill=BOX_BACKING)
    draw.text((label_x, label_y), label, fill=BOX_COLOR, font=font)
    return overlay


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
        self._detecting = False
        self._editing = False
        self._stored_description: str | None = None
        self._image_load_id = 0
        self._detection_box: tuple[float, float, float, float] | None = None
        self._detection_confidence: float | None = None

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

        commands = tk.Frame(self.header, bg="#25252b")
        commands.pack(side=tk.RIGHT, padx=12, pady=8)

        menu_font = pick_font(self.root, FONT_CANDIDATES, 11)
        btn_style = self._header_button_style(menu_font)

        self.open_btn = tk.Button(
            commands,
            text="Open Image",
            command=self.open_image,
            **btn_style,
        )
        self.open_btn.pack(side=tk.LEFT)

        self.generate_btn = tk.Button(
            commands,
            text="Generate Description",
            command=self.generate_description,
            state=tk.DISABLED,
            **btn_style,
        )
        self.generate_btn.pack(side=tk.LEFT, padx=(8, 0))

        self.detect_btn = tk.Button(
            commands,
            text="Detect Object",
            command=self.detect_object,
            state=tk.DISABLED,
            **btn_style,
        )
        self.detect_btn.pack(side=tk.LEFT, padx=(8, 0))

        self.edit_btn = tk.Button(
            commands,
            text="Make edits",
            command=self.make_edits,
            state=tk.DISABLED,
            **btn_style,
        )
        self.edit_btn.pack(side=tk.LEFT, padx=(8, 0))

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
            text="Open Image to get started.",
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
        self.description_panel.grid_rowconfigure(0, weight=1, uniform="panel")
        self.description_panel.grid_rowconfigure(1, weight=1, uniform="panel")
        self.description_panel.grid_rowconfigure(2, weight=1, uniform="panel")
        self.description_panel.grid_columnconfigure(0, weight=1)

        panel_title_font = pick_font(self.root, FONT_CANDIDATES, 11)
        body_font = pick_font(self.root, FONT_CANDIDATES, 11)
        status_font = pick_font(self.root, FONT_CANDIDATES, 10)

        desc_section = tk.Frame(self.description_panel, bg="#1a1a1e")
        desc_section.grid(row=0, column=0, sticky="nsew")
        tk.Label(
            desc_section,
            text="Description",
            font=(panel_title_font[0], panel_title_font[1], "bold"),
            fg="#c8c8d0",
            bg="#1a1a1e",
            anchor=tk.W,
        ).pack(fill=tk.X, padx=12, pady=(12, 6))

        desc_text_frame = tk.Frame(desc_section, bg="#1a1a1e")
        desc_text_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))
        self.description_text = tk.Text(
            desc_text_frame,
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
        desc_scrollbar = tk.Scrollbar(
            desc_text_frame,
            command=self.description_text.yview,
            bg="#3a3a42",
            troughcolor="#1a1a1e",
        )
        self.description_text.configure(yscrollcommand=desc_scrollbar.set)
        self.description_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        desc_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        question_section = tk.Frame(self.description_panel, bg="#1a1a1e")
        question_section.grid(row=1, column=0, sticky="nsew")
        tk.Label(
            question_section,
            text="Question",
            font=(panel_title_font[0], panel_title_font[1], "bold"),
            fg="#c8c8d0",
            bg="#1a1a1e",
            anchor=tk.W,
        ).pack(fill=tk.X, padx=12, pady=(8, 6))

        question_text_frame = tk.Frame(question_section, bg="#1a1a1e")
        question_text_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 4))
        self.question_text = tk.Text(
            question_text_frame,
            wrap=tk.WORD,
            font=(body_font[0], body_font[1]),
            bg="#25252b",
            fg="#e8e8ec",
            insertbackground="#e8e8ec",
            relief=tk.FLAT,
            padx=10,
            pady=10,
            height=4,
        )
        question_scrollbar = tk.Scrollbar(
            question_text_frame,
            command=self.question_text.yview,
            bg="#3a3a42",
            troughcolor="#1a1a1e",
        )
        self.question_text.configure(yscrollcommand=question_scrollbar.set)
        self.question_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        question_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.detection_status = tk.Label(
            question_section,
            text="",
            font=(status_font[0], status_font[1]),
            fg="#8b8b96",
            bg="#1a1a1e",
            anchor=tk.W,
            wraplength=DESCRIPTION_PANEL_WIDTH - 24,
            justify=tk.LEFT,
        )
        self.detection_status.pack(fill=tk.X, padx=12, pady=(0, 8))

        modification_section = tk.Frame(self.description_panel, bg="#1a1a1e")
        modification_section.grid(row=2, column=0, sticky="nsew")
        tk.Label(
            modification_section,
            text="Modification",
            font=(panel_title_font[0], panel_title_font[1], "bold"),
            fg="#c8c8d0",
            bg="#1a1a1e",
            anchor=tk.W,
        ).pack(fill=tk.X, padx=12, pady=(8, 6))

        modification_text_frame = tk.Frame(modification_section, bg="#1a1a1e")
        modification_text_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 4))
        self.modification_text = tk.Text(
            modification_text_frame,
            wrap=tk.WORD,
            font=(body_font[0], body_font[1]),
            bg="#25252b",
            fg="#e8e8ec",
            insertbackground="#e8e8ec",
            relief=tk.FLAT,
            padx=10,
            pady=10,
            height=4,
        )
        modification_scrollbar = tk.Scrollbar(
            modification_text_frame,
            command=self.modification_text.yview,
            bg="#3a3a42",
            troughcolor="#1a1a1e",
        )
        self.modification_text.configure(yscrollcommand=modification_scrollbar.set)
        self.modification_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        modification_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.edit_status = tk.Label(
            modification_section,
            text="",
            font=(status_font[0], status_font[1]),
            fg="#8b8b96",
            bg="#1a1a1e",
            anchor=tk.W,
            wraplength=DESCRIPTION_PANEL_WIDTH - 24,
            justify=tk.LEFT,
        )
        self.edit_status.pack(fill=tk.X, padx=12, pady=(0, 8))

        self._set_description_panel_text(DESCRIPTION_HINT)

    def _set_description_panel_text(self, text: str) -> None:
        self.description_text.configure(state=tk.NORMAL)
        self.description_text.delete("1.0", tk.END)
        self.description_text.insert(tk.END, text)
        self.description_text.configure(state=tk.DISABLED)

    def _clear_detection(self) -> None:
        self._detection_box = None
        self._detection_confidence = None
        self.detection_status.configure(text="")

    def _set_detection_status(self, text: str) -> None:
        self.detection_status.configure(text=text)

    def _set_edit_status(self, text: str) -> None:
        self.edit_status.configure(text=text)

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

        self._image_load_id += 1
        self._editing = False
        self._set_edit_status("")
        self._stored_description = None
        self._clear_detection()
        self.question_text.delete("1.0", tk.END)

        self.placeholder.place_forget()
        if not self._generating:
            self._set_description_panel_text(DESCRIPTION_HINT)
        self._set_generate_enabled()
        self._set_detect_enabled()
        self._set_edit_enabled()
        self._refresh_image_display()

    def generate_description(self) -> None:
        if self._generating or self._editing:
            return
        if self._source_image is None:
            return

        api_key = (os.environ.get("OPENROUTER_API_KEY") or "").strip()
        if not api_key:
            messagebox.showerror(
                "Generate Description",
                "Set OPENROUTER_API_KEY in the project .env file.",
            )
            return

        model = (os.environ.get("DESCRIPTION_MODEL") or "").strip()
        if not model:
            messagebox.showerror(
                "Generate Description",
                "Set DESCRIPTION_MODEL in the project .env file.",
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
        self._stored_description = None
        self._clear_detection()
        self._set_generate_enabled()
        self._set_detect_enabled()
        self._set_edit_enabled()
        self._set_description_panel_text(GENERATING_TEXT)

        def worker() -> None:
            try:
                description = request_image_description(
                    api_key, model, prompt, data_url
                )
            except Exception as exc:  # noqa: BLE001 — show any API/network error in UI
                err_msg = str(exc)
                self.root.after(
                    0,
                    lambda m=err_msg: self._on_description_failed(m),
                )
                return
            self.root.after(
                0,
                lambda: self._on_description_ready(description),
            )

        threading.Thread(target=worker, daemon=True).start()

    def detect_object(self) -> None:
        if self._detecting or self._generating or self._editing:
            return
        if self._source_image is None or not self._stored_description:
            return

        question = self.question_text.get("1.0", tk.END).strip()
        if not question:
            messagebox.showerror(
                "Detect Object",
                "Enter a question about the object you want to find.",
            )
            return

        api_key = (os.environ.get("OPENROUTER_API_KEY") or "").strip()
        if not api_key:
            messagebox.showerror(
                "Detect Object",
                "Set OPENROUTER_API_KEY in the project .env file.",
            )
            return

        model = (os.environ.get("DECISION_MODEL") or "").strip()
        if not model:
            messagebox.showerror(
                "Detect Object",
                "Set DECISION_MODEL in the project .env file.",
            )
            return

        try:
            data_url = image_to_jev_jpeg_data_url(self._source_image)
        except (OSError, ValueError) as exc:
            messagebox.showerror(
                "Detect Object",
                f"Could not prepare the image:\n{exc}",
            )
            return

        load_id = self._image_load_id
        description = self._stored_description

        self._detecting = True
        self._clear_detection()
        self._set_detection_status(DETECTING_TEXT)
        self._set_detect_enabled()
        self._set_edit_enabled()

        def worker() -> None:
            try:
                result = request_object_detection(
                    api_key, model, description, question, data_url
                )
            except Exception as exc:  # noqa: BLE001 — show any API/network error in UI
                err_msg = str(exc)
                self.root.after(
                    0,
                    lambda m=err_msg, lid=load_id: self._on_detection_failed(m, lid),
                )
                return
            self.root.after(
                0,
                lambda res=result, lid=load_id: self._on_detection_ready(res, lid),
            )

        threading.Thread(target=worker, daemon=True).start()

    def make_edits(self) -> None:
        if self._editing or self._generating or self._detecting:
            return
        if self._source_image is None:
            return

        modification = self.modification_text.get("1.0", tk.END).strip()
        if not modification:
            messagebox.showerror(
                "Make edits",
                "Enter a modification request describing the changes you want.",
            )
            return

        api_key = (os.environ.get("OPENROUTER_API_KEY") or "").strip()
        if not api_key:
            messagebox.showerror(
                "Make edits",
                "Set OPENROUTER_API_KEY in the project .env file.",
            )
            return

        model = (os.environ.get("EDIT_MODEL") or "").strip() or DEFAULT_EDIT_MODEL

        try:
            data_url = image_to_jpeg_data_url(self._source_image, VISION_MAX_SIDE)
        except OSError as exc:
            messagebox.showerror(
                "Make edits",
                f"Could not prepare the image:\n{exc}",
            )
            return

        load_id = self._image_load_id

        self._editing = True
        self._set_edit_status(EDITING_TEXT)
        self._set_generate_enabled()
        self._set_detect_enabled()
        self._set_edit_enabled()

        def worker() -> None:
            try:
                edited = request_image_edit(api_key, model, modification, data_url)
            except Exception as exc:  # noqa: BLE001 — show any API/network error in UI
                err_msg = str(exc)
                self.root.after(
                    0,
                    lambda m=err_msg, lid=load_id: self._on_edit_failed(m, lid),
                )
                return
            self.root.after(
                0,
                lambda img=edited, lid=load_id: self._on_edit_ready(img, lid),
            )

        threading.Thread(target=worker, daemon=True).start()

    def _set_generate_enabled(self) -> None:
        if self._generating or self._editing or self._source_image is None:
            self.generate_btn.configure(state=tk.DISABLED)
        else:
            self.generate_btn.configure(state=tk.NORMAL)

    def _set_detect_enabled(self) -> None:
        if (
            self._detecting
            or self._generating
            or self._editing
            or self._source_image is None
            or not self._stored_description
        ):
            self.detect_btn.configure(state=tk.DISABLED)
        else:
            self.detect_btn.configure(state=tk.NORMAL)

    def _set_edit_enabled(self) -> None:
        if (
            self._editing
            or self._generating
            or self._detecting
            or self._source_image is None
        ):
            self.edit_btn.configure(state=tk.DISABLED)
        else:
            self.edit_btn.configure(state=tk.NORMAL)

    def _on_description_ready(self, description: str) -> None:
        self._generating = False
        self._stored_description = description
        self._set_generate_enabled()
        self._set_detect_enabled()
        self._set_edit_enabled()
        self._set_description_panel_text(description)

    def _on_description_failed(self, message: str) -> None:
        self._generating = False
        self._stored_description = None
        self._set_generate_enabled()
        self._set_detect_enabled()
        self._set_edit_enabled()
        messagebox.showerror("Generate Description", message)

    def _on_edit_ready(self, edited: Image.Image, load_id: int) -> None:
        if load_id != self._image_load_id:
            return
        self._editing = False
        self._set_edit_status("")
        self._source_image = edited
        self._stored_description = None
        self._clear_detection()
        self.question_text.delete("1.0", tk.END)
        if not self._generating:
            self._set_description_panel_text(DESCRIPTION_HINT)
        self._set_generate_enabled()
        self._set_detect_enabled()
        self._set_edit_enabled()
        self._refresh_image_display()

    def _on_edit_failed(self, message: str, load_id: int) -> None:
        if load_id != self._image_load_id:
            return
        self._editing = False
        self._set_edit_status("")
        self._set_generate_enabled()
        self._set_detect_enabled()
        self._set_edit_enabled()
        messagebox.showerror("Make edits", message)

    def _on_detection_ready(self, result: object, load_id: int) -> None:
        if load_id != self._image_load_id:
            return
        self._detecting = False
        self._set_detect_enabled()
        self._set_edit_enabled()

        if not isinstance(result, ObjectDetectionResult):
            return

        if not result.found:
            self._clear_detection()
            self._set_detection_status(NO_MATCH_TEXT)
            self._refresh_image_display()
            return

        if (
            result.left is None
            or result.top is None
            or result.right is None
            or result.bottom is None
        ):
            self._set_detection_status(NO_MATCH_TEXT)
            self._refresh_image_display()
            return

        self._detection_box = (result.left, result.top, result.right, result.bottom)
        self._detection_confidence = result.confidence
        self._set_detection_status("")
        self._refresh_image_display()

    def _on_detection_failed(self, message: str, load_id: int) -> None:
        if load_id != self._image_load_id:
            return
        self._detecting = False
        self._set_detect_enabled()
        self._set_edit_enabled()
        self._set_detection_status("")
        messagebox.showerror("Detect Object", message)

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
        if self._detection_box is not None:
            left, top, right, bottom = self._detection_box
            resized = _draw_detection_overlay(
                resized,
                left,
                top,
                right,
                bottom,
                self._detection_confidence,
            )
        self._photo = ImageTk.PhotoImage(resized)
        self.image_label.configure(image=self._photo)

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    KandAInskyApp().run()


if __name__ == "__main__":
    main()
