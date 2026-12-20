"""
Watchface Glyph Studio  (v17)
Windows GUI for rendering fixed-size PNG glyphs from TTF/OTF fonts.
Runs on Windows, macOS and Linux (Tkinter + Pillow only).

Install:
    py -m pip install pillow      # Windows/macOS
    python3 -m pip install pillow # Linux

Run:
    py watchface_glyph_studio.py        # Windows
    python3 watchface_glyph_studio.py   # macOS / Linux

Features:
- System font picker with < > stepping through installed fonts:
    Windows  C:\\Windows\\Fonts
    macOS    /System/Library/Fonts, /Library/Fonts, ~/Library/Fonts
    Linux    /usr/share/fonts, ~/.fonts, ~/.local/share/fonts (recursive)
- Fixed-size glyph cells, transparent PNG export (individual or whole sheet)
- Export file naming preference: Safe names / Character / Index + optional prefix
- Shared baseline alignment option (em-box centering)
- Cell border overlay: None / Solid / Dashed (preview only, never exported)
- Zoom controls in 25% steps with live zoom readout on the canvas (top-left)
- Glyph info overlay on the canvas (top-right)
- Smooth preview scaling toggle (LANCZOS; NEAREST for pixel inspection)
- Preview background color selector (+ optional bake into exports)
- Hex fields next to each color: type #RRGGBB / #RGB with live preview update;
  swatches are clickable and open the system color picker too
- Duplicate characters AND spaces are kept
- Presets area under the zoom buttons in the preview area, stored in
  glyph_studio_settings.json together with current parameters:
    - built-in '-=[  DEFAULT  ]=-' preset at the top resets every setting to
      program defaults;
    - blank entry deselects so new presets can be created
    - up to 9 user presets (sizes, colors, everything); wide name prompt
- Preview updates automatically everywhere (traces, hex fields, resize)
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser
from pathlib import Path
import json
import sys
import webbrowser
from PIL import Image, ImageDraw, ImageFont, ImageTk

VERSION = "v17"
CREATED_DATE = "2026-12-11"  # edit to your preferred creation date string

WEBSITE_LABEL = "github.com"        # shown in the About popup
WEBSITE_URL = "https://github.com/DaanLT/glyph-studio"  # opened when the link is clicked

DEFAULT_CHARS = "0123456789-.:°%"
SAFE_NAMES = {
    " ": "space",
    "-": "minus",
    ".": "period",
    ":": "colon",
    "/": "slash",
    "\\": "backslash",
    "?": "question",
    "*": "asterisk",
    '"': "quote",
    "<": "less_than",
    ">": "greater_than",
    "|": "pipe",
    "°": "degree",
    "%": "percent",
}

try:
    SETTINGS_FILE = Path(__file__).resolve().parent / "glyph_studio_settings.json"
except NameError:  # no __file__ (e.g. interactive shell)
    SETTINGS_FILE = Path("glyph_studio_settings.json")

DEFAULT_PRESET_NAME = "-=[  DEFAULT  ]=-"
MAX_PRESETS = 10


class GlyphStudio:
    def __init__(self, root):
        self.root = root
        self.root.title(f"Watchface Glyph Studio {VERSION}")
        self.root.geometry("1150x950")
        self.root.minsize(1150, 950)

        self.font_path = tk.StringVar()
        self.font_size = tk.IntVar(value=64)
        self.cell_w = tk.IntVar(value=52)
        self.cell_h = tk.IntVar(value=70)
        self.spacing = tk.IntVar(value=8)
        self.columns = tk.IntVar(value=8)
        self.chars = tk.StringVar(value=DEFAULT_CHARS)
        self.color = "#FFFFFF"
        self.bg_color = "#252525"
        self.transparent_preview = tk.BooleanVar(value=False)
        self.align_x = tk.StringVar(value="Center")
        self.align_y = tk.StringVar(value="Center")
        self.baseline_align = tk.BooleanVar(value=True)
        self.bake_bg = tk.BooleanVar(value=False)
        self.border_style = tk.StringVar(value="Dashed")
        self.smooth_preview = tk.BooleanVar(value=False)

        # Hex text fields (live-validated; applied as soon as they become valid)
        self.hex_glyph = tk.StringVar(value=self.color)
        self.hex_bg = tk.StringVar(value=self.bg_color)

        # Export file naming preference
        self.naming_mode = tk.StringVar(value="Safe names")
        self.name_prefix = tk.StringVar()

        # Presets (stored in the settings JSON file)
        self.preset_name = tk.StringVar()
        self.presets = []  # list of {"name": str, "settings": dict}

        # Zoom: a percentage, changed in 25% steps. Starts at 100%.
        self.manual_zoom = 100.0

        self.preview_image = None
        self.after_id = None
        self.font_map = {}
        self.font_names = []

        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self._load_settings_file()
        self.root.after(150, self.refresh_preview)

    def _build_ui(self):
        outer = ttk.Frame(self.root, padding=12)
        outer.pack(fill="both", expand=True)

        controls = ttk.Frame(outer)
        controls.pack(side="left", fill="y", padx=(0, 12))

        preview_area = ttk.Frame(outer)
        preview_area.pack(side="right", fill="both", expand=True)

        ttk.Label(controls, text="WATCHFACE GLYPH STUDIO",
                  font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 12))

        font_box = ttk.LabelFrame(controls, text="Font", padding=8)
        font_box.pack(fill="x", pady=5)

        # System fonts dropdown with previous/next buttons
        self.font_map = self._load_system_fonts()
        self.font_names = list(self.font_map.keys())
        row = ttk.Frame(font_box)
        row.pack(fill="x", pady=(0, 6))
        ttk.Button(row, text="<", width=3, command=self.font_prev).grid(
            row=0, column=0)
        try:
            self.font_combo = ttk.Combobox(row, values=self.font_names,
                                           state="readonly", height=30)
        except tk.TclError:
            self.font_combo = ttk.Combobox(row, values=self.font_names,
                                           state="readonly")
        self.font_combo.set("")
        self.font_combo.grid(row=0, column=1, sticky="ew")
        ttk.Button(row, text=">", width=3, command=self.font_next).grid(
            row=0, column=2)
        row.columnconfigure(1, weight=1)
        self.font_combo.bind("<<ComboboxSelected>>", self.on_system_font_selected)

        ttk.Entry(font_box, textvariable=self.font_path).pack(fill="x")
        ttk.Button(font_box, text="Choose TTF / OTF…",
                   command=self.choose_font).pack(fill="x", pady=(6, 0))

        chars_box = ttk.LabelFrame(controls, text="Characters", padding=8)
        chars_box.pack(fill="x", pady=5)
        ttk.Entry(chars_box, textvariable=self.chars, width=30).pack(fill="x")
        ttk.Label(chars_box, text="Order here = export order",
                  foreground="#666666").pack(anchor="w", pady=(4, 0))

        name_box = ttk.LabelFrame(controls, text="Export file naming", padding=8)
        name_box.pack(fill="x", pady=5)
        ttk.Combobox(name_box, textvariable=self.naming_mode,
                     values=["Safe names", "Character", "Index"],
                     state="readonly").pack(fill="x")
        prefix_row = ttk.Frame(name_box)
        prefix_row.pack(fill="x", pady=(6, 0))
        ttk.Label(prefix_row, text="Prefix").pack(side="left")
        ttk.Entry(prefix_row, textvariable=self.name_prefix).pack(
            side="right", fill="x", expand=True)

        size_box = ttk.LabelFrame(controls, text="Glyph cell (pixels)", padding=8)
        size_box.pack(fill="x", pady=5)
        self._spin(size_box, "Cell width", self.cell_w, 1, 2000)
        self._spin(size_box, "Cell height", self.cell_h, 1, 2000)
        self._spin(size_box, "Font size", self.font_size, 1, 2000)
        self._spin(size_box, "Gap between cells", self.spacing, 0, 500)
        self._spin(size_box, "Preview columns", self.columns, 1, 30)

        align_box = ttk.LabelFrame(controls, text="Glyph alignment", padding=8)
        align_box.pack(fill="x", pady=5)
        ttk.Label(align_box, text="Horizontal").pack(anchor="w")
        ttk.Combobox(align_box, textvariable=self.align_x,
                     values=["Left", "Center", "Right"],
                     state="readonly").pack(fill="x", pady=(0, 5))
        ttk.Label(align_box, text="Vertical").pack(anchor="w")
        ttk.Combobox(align_box, textvariable=self.align_y,
                     values=["Top", "Center", "Bottom"],
                     state="readonly").pack(fill="x")
        ttk.Checkbutton(align_box,
                        text="Shared baseline (em-box)",
                        variable=self.baseline_align).pack(anchor="w", pady=(6, 0))

        border_box = ttk.LabelFrame(controls, text="Cell border (preview only)",
                                    padding=8)
        border_box.pack(fill="x", pady=5)
        ttk.Combobox(border_box, textvariable=self.border_style,
                     values=["None", "Solid", "Dashed"],
                     state="readonly").pack(fill="x")

        color_box = ttk.LabelFrame(controls, text="Appearance", padding=8)
        color_box.pack(fill="x", pady=5)

        # Glyph color row: button + clickable swatch + live hex field
        glyph_row = ttk.Frame(color_box)
        glyph_row.pack(fill="x")
        ttk.Button(glyph_row, text="Glyph color",
                   command=self.choose_color).pack(side="left")
        self.swatch_glyph = tk.Canvas(glyph_row, width=22, height=20,
                                      highlightthickness=1,
                                      highlightbackground="#666666",
                                      bg=self.color)
        self.swatch_glyph.pack(side="left", padx=(5, 6))
        self.swatch_glyph.bind("<Button-1>", lambda _e: self.choose_color())
        ttk.Entry(glyph_row, textvariable=self.hex_glyph, width=9).pack(
            side="right", fill="x", expand=True)

        # Background color row: button + clickable swatch + live hex field
        bg_row = ttk.Frame(color_box)
        bg_row.pack(fill="x", pady=(6, 0))
        ttk.Button(bg_row, text="Background color",
                   command=self.choose_bg_color).pack(side="left")
        self.swatch_bg = tk.Canvas(bg_row, width=22, height=20,
                                   highlightthickness=1,
                                   highlightbackground="#666666",
                                   bg=self.bg_color)
        self.swatch_bg.pack(side="left", padx=(5, 6))
        self.swatch_bg.bind("<Button-1>", lambda _e: self.choose_bg_color())
        ttk.Entry(bg_row, textvariable=self.hex_bg, width=9).pack(
            side="right", fill="x", expand=True)

        ttk.Checkbutton(color_box, text="Bake background into exported PNGs",
                        variable=self.bake_bg).pack(anchor="w", pady=(8, 0))
        ttk.Checkbutton(color_box, text="Show transparent checkerboard",
                        variable=self.transparent_preview,
                        command=self.refresh_preview).pack(anchor="w", pady=(6, 0))
        ttk.Checkbutton(color_box, text="Smooth preview scaling",
                        variable=self.smooth_preview,
                        command=self.refresh_preview).pack(anchor="w", pady=(6, 0))

        header = ttk.Frame(preview_area)
        header.pack(fill="x", pady=(0, 6))
        ttk.Label(header, text="LIVE PREVIEW",
                  font=("Segoe UI", 12, "bold")).pack(side="left")
        ttk.Button(header, text="About", command=self.show_about).pack(
            side="right")

        zoom_bar = ttk.Frame(preview_area)
        zoom_bar.pack(fill="x", pady=(0, 8))
        ttk.Button(zoom_bar, text="Zoom −", command=self.zoom_out).pack(side="left")
        ttk.Button(zoom_bar, text="100%", command=self.zoom_100).pack(
            side="left", padx=4)
        ttk.Button(zoom_bar, text="Zoom +", command=self.zoom_in).pack(side="left")
        ttk.Button(zoom_bar, text="Export individual PNGs…",
                   command=self.export).pack(side="left", padx=(12, 0))
        ttk.Button(zoom_bar, text="Export whole PNG…",
                   command=self.export_whole).pack(side="left", padx=(6, 0))

        # ---- Presets area ----
        preset_box = ttk.LabelFrame(preview_area, text="Presets", padding=8)
        preset_box.pack(fill="x", pady=(0, 8))
        preset_row = ttk.Frame(preset_box)
        preset_row.pack(fill="x")
        self.preset_combo = ttk.Combobox(preset_row, textvariable=self.preset_name,
                                         state="readonly")
        self.preset_combo.pack(side="left", fill="x", expand=True)
        self.preset_combo.bind("<<ComboboxSelected>>", self.load_preset)
        self.save_btn = ttk.Button(preset_row, text="Save", command=self.save_preset)
        self.save_btn.pack(side="right")
        self.delete_btn = ttk.Button(preset_row, text="Delete",
                                     command=self.delete_preset)
        self.delete_btn.pack(side="right", padx=(4, 0))

        self.canvas = tk.Canvas(preview_area, background="#333333",
                                highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _e: self.refresh_preview())

        # ---- Note at the bottom-left of the preview area ----
        footer = ttk.Frame(preview_area)
        footer.pack(side="bottom", fill="x")
        ttk.Label(footer,
                  text="Every exported glyph uses exactly the same cell size. "
                       "Transparent PNG background.",
                  foreground="#555555").pack(anchor="w")

        self.vars_to_watch = [
            self.font_size, self.cell_w, self.cell_h, self.spacing,
            self.columns, self.chars, self.align_x, self.align_y,
            self.transparent_preview, self.baseline_align, self.border_style,
            self.smooth_preview
        ]
        for var in self.vars_to_watch:
            var.trace_add("write", self.schedule_preview)

        # Hex fields apply live as soon as their text becomes valid hex.
        self.hex_glyph.trace_add("write", self._on_hex_glyph_changed)
        self.hex_bg.trace_add("write", self._on_hex_bg_changed)

    def _spin(self, parent, label, variable, minimum, maximum):
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text=label).pack(side="left")
        spin = ttk.Spinbox(row, from_=minimum, to=maximum,
                           textvariable=variable, width=8)
        spin.pack(side="right")

    # ---------- fonts ----------

    def _font_dirs(self):
        """Font folders for the current OS."""
        if sys.platform == "win32":
            return [Path("C:/Windows/Fonts")]
        if sys.platform == "darwin":  # macOS
            return [Path("/System/Library/Fonts"),
                    Path("/Library/Fonts"),
                    Path.home() / "Library" / "Fonts"]
        # Linux (and other Unixes)
        return [Path("/usr/share/fonts"),
                Path.home() / ".fonts",
                Path.home() / ".local" / "share" / "fonts"]

    def _load_system_fonts(self):
        """Scan the OS font folders and return name -> path mapping."""
        mapping = {}
        recursive = sys.platform != "win32"  # Mac/Linux fonts live in subfolders
        for folder in self._font_dirs():
            if not folder.is_dir():
                continue
            entries = (folder.rglob("*") if recursive else folder.iterdir())
            for path in sorted(entries, key=lambda p: str(p).lower()):
                if path.suffix.lower() not in (".ttf", ".otf", ".ttc"):
                    continue
                name = path.name
                if name in mapping:
                    # Duplicate file name; disambiguate with parent folder hint.
                    base = Path(path).parent.name or "root"
                    alt = f"{name}  [{base}]"
                    key = alt if alt not in mapping else f"{alt} ({len(mapping)})"
                    if key != alt and key in mapping:
                        continue
                    name = key
                mapping[name] = str(path)
        return mapping

    def on_system_font_selected(self, _event=None):
        name = self.font_combo.get()
        path = self.font_map.get(name)
        if path:
            self.font_path.set(path)
            self.schedule_preview()

    def font_prev(self):
        self._select_font(-1)

    def font_next(self):
        self._select_font(+1)

    def _select_font(self, offset):
        """Step through the system font list with wrap-around."""
        if not self.font_names:
            return
        target = self.font_path.get().strip()
        cur = -1
        for i, name in enumerate(self.font_names):
            if self.font_map[name].lower() == target.lower():
                cur = i
                break
        idx = ((cur if cur >= 0 else 0) + offset) % len(self.font_names)
        name = self.font_names[idx]
        self.font_combo.set(name)
        self.font_path.set(self.font_map[name])
        self.schedule_preview()

    def choose_font(self):
        path = filedialog.askopenfilename(
            title="Choose a font",
            filetypes=[("Font files", "*.ttf *.otf *.ttc"),
                       ("All files", "*.*")]
        )
        if path:
            self.font_path.set(path)
            self.schedule_preview()

    def _sync_font_combo(self):
        """Match the current font path back to a dropdown entry."""
        target = self.font_path.get().strip()
        for name in self.font_names:
            if self.font_map[name].lower() == target.lower():
                self.font_combo.set(name)
                return
        self.font_combo.set("")

    # ---------- colors ----------

    @staticmethod
    def _normalize_hex(value):
        """'#f5f5f5' -> '#F5F5F5'; accepts #RGB shorthand. None if invalid."""
        v = value.strip().lstrip("#").upper()
        if len(v) == 3:
            v = "".join(ch * 2 for ch in v)
        if len(v) != 6 or any(c not in "0123456789ABCDEF" for c in v):
            return None
        return "#" + v

    def _set_glyph_color(self, value):
        """Apply a glyph color everywhere: swatch, hex field (trace refreshes)."""
        normalized = self._normalize_hex(value) or value
        self.color = normalized
        self.swatch_glyph.config(bg=normalized)
        self.hex_glyph.set(normalized)

    def _set_bg_color(self, value):
        """Apply a background color everywhere: swatch, hex field."""
        normalized = self._normalize_hex(value) or value
        self.bg_color = normalized
        self.swatch_bg.config(bg=normalized)
        self.hex_bg.set(normalized)

    def _on_hex_glyph_changed(self, *_):
        normalized = self._normalize_hex(self.hex_glyph.get())
        if normalized is None:
            return  # invalid while typing; keep the last valid color
        self.color = normalized
        self.swatch_glyph.config(bg=normalized)
        self.refresh_preview()

    def _on_hex_bg_changed(self, *_):
        normalized = self._normalize_hex(self.hex_bg.get())
        if normalized is None:
            return  # invalid while typing; keep the last valid color
        self.bg_color = normalized
        self.swatch_bg.config(bg=normalized)
        self.refresh_preview()

    def choose_color(self):
        result = colorchooser.askcolor(color=self.color, title="Glyph color")
        if result and result[1]:
            self._set_glyph_color(result[1])
            self.refresh_preview()

    def choose_bg_color(self):
        result = colorchooser.askcolor(color=self.bg_color,
                                       title="Preview background color")
        if result and result[1]:
            self._set_bg_color(result[1])
            self.refresh_preview()

    # ---------- zoom (25% steps) ----------

    def zoom_in(self):
        self.manual_zoom = min(800.0, self.manual_zoom + 25)
        self.refresh_preview()

    def zoom_out(self):
        self.manual_zoom = max(5.0, self.manual_zoom - 25)
        self.refresh_preview()

    def zoom_100(self):
        self.manual_zoom = 100.0
        self.refresh_preview()

    # ---------- settings file & presets ----------

    def _default_settings(self):
        """Program default values — the payload of the built-in DEFAULT preset."""
        return {
            "font_path": "",
            "font_size": 64,
            "cell_w": 52,
            "cell_h": 70,
            "spacing": 8,
            "columns": 8,
            "chars": DEFAULT_CHARS,
            "color": "#FFFFFF",
            "bg_color": "#252525",
            "transparent_preview": False,
            "align_x": "Center",
            "align_y": "Center",
            "baseline_align": True,
            "bake_bg": False,
            "border_style": "Dashed",
            "smooth_preview": False,
            "naming_mode": "Safe names",
            "name_prefix": "",
        }

    def _collect_settings(self):
        """Snapshot all current parameters into a JSON-serializable dict."""
        return {
            "font_path": self.font_path.get(),
            "font_size": int(self.font_size.get()),
            "cell_w": int(self.cell_w.get()),
            "cell_h": int(self.cell_h.get()),
            "spacing": int(self.spacing.get()),
            "columns": int(self.columns.get()),
            "chars": self.chars.get(),
            "color": self.color,
            "bg_color": self.bg_color,
            "transparent_preview": bool(self.transparent_preview.get()),
            "align_x": self.align_x.get(),
            "align_y": self.align_y.get(),
            "baseline_align": bool(self.baseline_align.get()),
            "bake_bg": bool(self.bake_bg.get()),
            "border_style": self.border_style.get(),
            "smooth_preview": bool(self.smooth_preview.get()),
            "naming_mode": self.naming_mode.get(),
            "name_prefix": self.name_prefix.get(),
        }

    def _apply_settings(self, data):
        """Apply a settings dict (from file or preset) with type coercion."""
        if not isinstance(data, dict):
            return
        targets = {
            "font_path": (self.font_path, str),
            "font_size": (self.font_size, int),
            "cell_w": (self.cell_w, int),
            "cell_h": (self.cell_h, int),
            "spacing": (self.spacing, int),
            "columns": (self.columns, int),
            "chars": (self.chars, str),
            "transparent_preview": (self.transparent_preview, bool),
            "align_x": (self.align_x, str),
            "align_y": (self.align_y, str),
            "baseline_align": (self.baseline_align, bool),
            "bake_bg": (self.bake_bg, bool),
            "border_style": (self.border_style, str),
            "smooth_preview": (self.smooth_preview, bool),
            "naming_mode": (self.naming_mode, str),
            "name_prefix": (self.name_prefix, str),
        }
        for key, (var, typ) in targets.items():
            if key in data:
                try:
                    var.set(typ(data[key]))
                except (TypeError, ValueError):
                    pass  # bad value in file; keep current

        color = data.get("color")
        if isinstance(color, str):
            self._set_glyph_color(color)
        bg = data.get("bg_color")
        if isinstance(bg, str):
            self._set_bg_color(bg)

        self._sync_font_combo()
        self.refresh_preview()

    def _write_settings_file(self, quiet=False):
        """Persist current settings + presets to the JSON file."""
        data = {"settings": self._collect_settings(), "presets": self.presets}
        try:
            SETTINGS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except OSError as exc:
            if not quiet:
                messagebox.showwarning("Settings not saved",
                                       f"Could not write settings file:\n{exc}")

    def _load_settings_file(self):
        """Load settings + presets at startup (silently ignore problems)."""
        try:
            data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(data, dict):
            return

        # Drop any stale entry that collides with the built-in DEFAULT label.
        presets = [p for p in data.get("presets", [])
                   if isinstance(p, dict) and isinstance(p.get("name"), str)
                   and p["name"] != DEFAULT_PRESET_NAME]
        self.presets = presets[:MAX_PRESETS]
        self._refresh_preset_list()

        settings = data.get("settings")
        if isinstance(settings, dict):
            self._apply_settings(settings)

    def _refresh_preset_list(self):
        # Built-in DEFAULT preset always sits at the top of the list.
        # A blank entry at the end deselects so new presets can be created.
        values = [DEFAULT_PRESET_NAME] + [p["name"] for p in self.presets] + [""]
        self.preset_combo["values"] = values
        # Keep a still-valid selection selected.
        current = self.preset_name.get()
        if current and current not in values:
            self.preset_name.set("")
        self._update_preset_buttons()

    def _find_preset(self, name):
        if not name or name == DEFAULT_PRESET_NAME:
            return None
        for preset in self.presets:
            if preset["name"] == name:
                return preset
        return None

    def _update_preset_buttons(self):
        """While DEFAULT is selected, Save and Delete are both disabled."""
        state = ("disabled"
                 if self.preset_name.get().strip() == DEFAULT_PRESET_NAME
                 else "normal")
        self.save_btn.config(state=state)
        self.delete_btn.config(state=state)

    def load_preset(self, _event=None):
        """Load the selected preset's settings into the UI."""
        name = self.preset_name.get().strip()
        if name == DEFAULT_PRESET_NAME:
            self._apply_settings(self._default_settings())
        elif name:
            match = self._find_preset(name)
            if match is not None:
                self._apply_settings(match.get("settings", {}))
        self._update_preset_buttons()

    def save_preset(self):
        """Overwrite the selected preset, or create a new named one (max 10)."""
        name = self.preset_name.get().strip()
        if name == DEFAULT_PRESET_NAME:
            return  # button is disabled; guard just in case

        match = self._find_preset(name)
        if match is not None:
            match["settings"] = self._collect_settings()
        else:
            if len(self.presets) >= MAX_PRESETS:
                messagebox.showwarning(
                    "Preset limit",
                    f"Maximum of {MAX_PRESETS} presets reached.\n"
                    "Delete or overwrite a preset first.")
                return
            new_name = self._prompt_preset_name()
            if not new_name:
                return
            if new_name == DEFAULT_PRESET_NAME:
                messagebox.showwarning(
                    "Reserved name",
                    f"{DEFAULT_PRESET_NAME}\n\nis reserved for the built-in Default preset.")
                return
            self.presets.append({"name": new_name,
                                 "settings": self._collect_settings()})
            self.preset_name.set(new_name)
        self._refresh_preset_list()
        self._write_settings_file()

    def delete_preset(self):
        """Delete the selected preset (never the built-in DEFAULT one)."""
        name = self.preset_name.get().strip()
        if name == DEFAULT_PRESET_NAME:
            return  # button is disabled; guard just in case
        match = self._find_preset(name)
        if match is None:
            messagebox.showinfo("Delete preset",
                                "Select a preset to delete first.")
            return
        self.presets.remove(match)
        self.preset_name.set("")
        self._refresh_preset_list()
        self._write_settings_file()

    def _prompt_preset_name(self):
        """Wide name prompt for new presets (~2x the default dialog width)."""
        result = {"value": None}
        dialog = tk.Toplevel(self.root)
        dialog.title("New preset")
        dialog.transient(self.root)
        dialog.resizable(False, False)

        frame = ttk.Frame(dialog, padding=10)
        frame.pack()
        ttk.Label(frame, text="Preset name:").pack(anchor="w")
        entry = ttk.Entry(frame, width=32)  # wide input for preset names
        entry.pack(fill="x", pady=(4, 8))

        buttons = ttk.Frame(frame)
        buttons.pack(fill="x")

        def ok(_event=None):
            result["value"] = entry.get().strip() or None
            dialog.destroy()

        ttk.Button(buttons, text="OK", command=ok).pack(side="right")
        ttk.Button(buttons, text="Cancel").pack(side="right", padx=(0, 4))

        entry.bind("<Return>", ok)
        entry.bind("<Escape>", lambda _e: dialog.destroy())

        # Wire Cancel (second button in the row).
        cancel_btn = buttons.winfo_children()[1]
        cancel_btn.configure(command=lambda: dialog.destroy())

        entry.focus_set()
        entry.select_range(0, "end")

        # Center the dialog over the main window.
        self.root.update_idletasks()
        dialog.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - dialog.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - dialog.winfo_reqheight()) // 3
        dialog.geometry(f"+{max(0, x)}+{max(0, y)}")

        self.root.wait_window(dialog)
        return result["value"]

    def on_close(self):
        """Auto-save settings + presets, then close."""
        try:
            self._write_settings_file(quiet=True)
        except Exception:
            pass  # never block the close
        self.root.destroy()

    # ---------- about ----------

    def show_about(self):
        """About popup: bold centered title, info text with a clickable link."""
        dialog = tk.Toplevel(self.root)
        dialog.title("About")
        dialog.transient(self.root)
        dialog.resizable(False, False)

        frame = ttk.Frame(dialog, padding=14)
        frame.pack()

        # Bold, centered title (fill=x + default center anchor centers it).
        title = ttk.Label(frame, text="Watchface Glyph Studio",
                          font=("Segoe UI", 13, "bold"))
        title.pack(fill="x", pady=(0, 8))

        # Info block as a Text widget so the website can be an inline link.
        info = tk.Text(frame, wrap="char", width=52, height=9,
                       bd=0, highlightthickness=0, padx=0, pady=0,
                       font=("Segoe UI", 10))
        info.insert("end", f"Version {VERSION}, created {CREATED_DATE} by\n")
        info.insert("end", "\n")
        info.insert("end", "Daan  daanas at gmail.com\n")
        info.insert("end", "Website: ")
        info.insert("end", WEBSITE_LABEL, ("link",))
        info.insert("end", "\n")
        info.insert("end", "\n")
        info.insert("end", "This program is released under the MIT License.\n")
        info.insert("end", "\n")
        info.insert("end", "Pillow (used for rendering) — MIT-Cairo license.\n")
        info.insert("end", "Python & Tkinter — PSF license.")

        # Link styling + click opens the URL in the default browser.
        info.tag_configure("link", foreground="#2A6FDB",
                           font=("Segoe UI", 10, "underline"))
        info.tag_bind("link", "<Button-1>",
                      lambda _e: webbrowser.open(WEBSITE_URL))

        info.pack(anchor="w")

        ok_btn = ttk.Button(frame, text="OK", command=dialog.destroy)
        ok_btn.pack(pady=(12, 0))

        # Center the dialog over the main window.
        self.root.update_idletasks()
        dialog.update_idletasks()
        x = (self.root.winfo_rootx()
             + (self.root.winfo_width() - dialog.winfo_reqwidth()) // 2)
        y = (self.root.winfo_rooty()
             + (self.root.winfo_height() - dialog.winfo_reqheight()) // 3)
        dialog.geometry(f"+{max(0, x)}+{max(0, y)}")

    # ---------- rendering ----------

    def schedule_preview(self, *_):
        if self.after_id:
            self.root.after_cancel(self.after_id)
        self.after_id = self.root.after(180, self.refresh_preview)

    def _get_font(self):
        path = self.font_path.get().strip()
        if path:
            if not Path(path).is_file():
                raise FileNotFoundError("The selected font file does not exist.")
            return ImageFont.truetype(path, max(1, int(self.font_size.get())))

        size = max(1, int(self.font_size.get()))

        # Windows default fallbacks first (fast path on Windows)
        for candidate in ("C:/Windows/Fonts/arial.ttf",
                          "C:/Windows/Fonts/segoeui.ttf"):
            if Path(candidate).exists():
                return ImageFont.truetype(candidate, size)

        # Cross-platform: prefer a real font found during the system scan.
        for preferred in ("DejaVuSans.ttf", "Arial.ttf", "Helvetica.ttf"):
            found = self.font_map.get(preferred)
            if found and Path(found).is_file():
                return ImageFont.truetype(found, size)

        # Last resort: Pillow's built-in bitmap font.
        return ImageFont.load_default()

    def _render_glyph(self, char, font):
        w, h = max(1, int(self.cell_w.get())), max(1, int(self.cell_h.get()))
        image = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        bbox = draw.textbbox((0, 0), char, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]

        horizontal = self.align_x.get()
        vertical = self.align_y.get()

        if horizontal == "Left":
            x = -bbox[0]
        elif horizontal == "Right":
            x = w - tw - bbox[0]
        else:
            x = (w - tw) / 2 - bbox[0]

        if self.baseline_align.get():
            # Center the em-box so every glyph shares one baseline.
            try:
                ascent, descent = font.getmetrics()
                y = (h - (ascent + descent)) / 2
            except AttributeError:
                y = (h - th) / 2 - bbox[1]
        else:
            if vertical == "Top":
                y = -bbox[1]
            elif vertical == "Bottom":
                y = h - th - bbox[1]
            else:
                y = (h - th) / 2 - bbox[1]

        draw.text((round(x), round(y)), char, font=font, fill=self._rgba(self.color))
        return image

    @staticmethod
    def _rgba(hex_color):
        value = hex_color.lstrip("#")
        return tuple(int(value[i:i+2], 16) for i in (0, 2, 4)) + (255,)

    def _characters(self):
        # Keep order AND duplicates; spaces are real glyphs now.
        return list(self.chars.get())

    # ---------- sheet building (shared by preview & whole export) ----------

    def _build_sheet(self, glyphs):
        columns = max(1, int(self.columns.get()))
        gap = max(0, int(self.spacing.get()))
        cell_w = max(1, int(self.cell_w.get()))
        cell_h = max(1, int(self.cell_h.get()))
        rows = (len(glyphs) + columns - 1) // columns

        sheet = Image.new("RGBA",
            (columns * cell_w + (columns + 1) * gap,
             rows * cell_h + (rows + 1) * gap),
            (0, 0, 0, 0))
        positions = []
        for i, glyph in enumerate(glyphs):
            col, row = i % columns, i // columns
            px = gap + col * (cell_w + gap)
            py = gap + row * (cell_h + gap)
            sheet.alpha_composite(glyph, (px, py))
            positions.append((px, py))
        return sheet, positions

    # ---------- cell borders (preview only) ----------

    def _border_color(self):
        if self.transparent_preview.get():
            return "#2E2E2E"  # dark border over the light checkerboard
        rgb = [int(v) for v in self._rgba(self.bg_color)[:3]]
        luma = (rgb[0] * 29 + rgb[1] * 58 + rgb[2] * 11) // 100
        return "#D8D8D8" if luma > 140 else "#3A3A3A"

    def _draw_border(self, draw, x, y, w, h, style, color):
        if style == "Solid":
            draw.rectangle((x, y, x + w - 1, y + h - 1), outline=color)
            return
        # Dashed
        dash, gap = 5, 4
        step = dash + gap
        for yy in (y, y + h - 1):          # top & bottom edges
            xx = x
            while xx < x + w:
                draw.line((xx, yy, min(xx + dash - 1, x + w - 1), yy))
                xx += step
        for xx in (x, x + w - 1):          # left & right edges
            yy = y
            while yy < y + h:
                draw.line((xx, yy, xx, min(yy + dash - 1, y + h - 1)))
                yy += step

    # ---------- preview ----------

    def refresh_preview(self):
        self.after_id = None
        try:
            chars = self._characters()
            if not chars:
                self.canvas.delete("all")
                self.canvas.create_text(
                    12, 10, anchor="nw",
                    text="Enter at least one character", fill="#AAAAAA")
                return

            font = self._get_font()
            glyphs = [self._render_glyph(c, font) for c in chars]
            sheet, positions = self._build_sheet(glyphs)
            cell_w = max(1, int(self.cell_w.get()))
            cell_h = max(1, int(self.cell_h.get()))

            scale = max(0.05, min(self.manual_zoom / 100.0, 8.0))

            resample = (Image.Resampling.LANCZOS
                        if self.smooth_preview.get()
                        else Image.Resampling.NEAREST)
            preview = sheet.resize((max(1, int(sheet.width * scale)),
                                    max(1, int(sheet.height * scale))),
                                   resample)
            if self.transparent_preview.get():
                checker = Image.new("RGB", preview.size, "#B8B8B8")
                d = ImageDraw.Draw(checker)
                tile = max(4, int(10 * scale))
                for yy in range(0, preview.height, tile):
                    for xx in range(0, preview.width, tile):
                        if ((xx // tile) + (yy // tile)) % 2:
                            d.rectangle((xx, yy, xx + tile, yy + tile), fill="#E5E5E5")
                checker.paste(preview, mask=preview.getchannel("A"))
                preview = checker
            else:
                background = Image.new("RGBA", preview.size,
                                       self._rgba(self.bg_color))
                background.alpha_composite(preview)
                preview = background.convert("RGB")

            # Cell border overlay (preview only — never exported)
            style = self.border_style.get()
            if style != "None":
                draw = ImageDraw.Draw(preview)
                color = self._border_color()
                for px, py in positions:
                    self._draw_border(
                        draw,
                        int(px * scale), int(py * scale),
                        max(1, int(cell_w * scale)), max(1, int(cell_h * scale)),
                        style, color)

            self.preview_image = ImageTk.PhotoImage(preview)
            self.canvas.delete("all")
            x = max(12, (self.canvas.winfo_width() - preview.width) // 2)
            y = max(12, (self.canvas.winfo_height() - preview.height) // 2)
            self.canvas.create_image(x, y, image=self.preview_image, anchor="nw")

            # Overlays drawn on the grey canvas:
            # zoom level top-left, glyph info top-right.
            self.canvas.create_text(
                12, 10, anchor="nw",
                text=f"Zoom {scale:.0%}", fill="#AAAAAA")
            self.canvas.create_text(
                self.canvas.winfo_width() - 12, 10, anchor="ne",
                text=f"{len(chars)} glyphs  •  {cell_w} × {cell_h} px each",
                fill="#AAAAAA")
        except Exception as exc:
            self.canvas.delete("all")
            self.canvas.create_text(
                12, 10, anchor="nw",
                text=f"Preview error: {exc}", fill="#FF8A8A")

    # ---------- export ----------

    def _render_glyphs(self):
        """Render all characters; raise a friendly error if the font fails."""
        chars = self._characters()
        if not chars:
            messagebox.showwarning("Nothing to export",
                                   "Enter at least one character.")
            return None, None
        try:
            font = self._get_font()
        except Exception as exc:
            messagebox.showerror("Cannot render font", str(exc))
            return None, None
        return chars, [self._render_glyph(c, font) for c in chars]

    def _glyph_base_name(self, char, index):
        """Build the filename base according to the naming preference."""
        mode = self.naming_mode.get()
        if mode == "Index":
            base = f"glyph_{index:02d}"
        elif mode == "Character":
            base = char
        else:  # Safe names (default)
            base = SAFE_NAMES.get(char, char)

        # Windows-safe fallback for invalid filename characters.
        if base in ("", ".", "..") or any(ch in '<>:"/\\|?*' for ch in base):
            base = f"glyph_{index:02d}"

        prefix = self.name_prefix.get().strip()
        return prefix + base

    def export(self):
        chars, glyphs = self._render_glyphs()
        if glyphs is None:
            return

        folder = filedialog.askdirectory(title="Choose PNG output folder")
        if not folder:
            return

        output = Path(folder)
        used = set()
        try:
            for index, (char, image) in enumerate(zip(chars, glyphs)):
                base = self._glyph_base_name(char, index)
                filename = base
                # Duplicate characters get an index suffix instead of overwriting.
                if filename.lower() in used:
                    filename = f"{base}_{index:02d}"
                used.add(filename.lower())

                out_image = image
                if self.bake_bg.get():
                    solid = Image.new("RGBA", image.size, self._rgba(self.bg_color))
                    solid.alpha_composite(image)
                    out_image = solid

                out_image.save(output / f"{filename}.png", format="PNG")
            messagebox.showinfo(
                "Export complete",
                f"Exported {len(glyphs)} PNG files to:\n{output}\n\n"
                f"Every file is {self.cell_w.get()} × {self.cell_h.get()} pixels."
                + ("\nBackground color baked into glyphs."
                   if self.bake_bg.get() else "\nTransparent background.")
            )
        except Exception as exc:
            messagebox.showerror("Export failed", str(exc))

    def export_whole(self):
        chars, glyphs = self._render_glyphs()
        if glyphs is None:
            return

        sheet, _positions = self._build_sheet(glyphs)
        out_image = sheet
        if self.bake_bg.get():
            solid = Image.new("RGBA", sheet.size, self._rgba(self.bg_color))
            solid.alpha_composite(sheet)
            out_image = solid

        path = filedialog.asksaveasfilename(
            title="Save whole PNG sheet",
            defaultextension=".png",
            initialfile="glyphs.png",
            filetypes=[("PNG image", "*.png"), ("All files", "*.*")])
        if not path:
            return
        try:
            out_image.save(path, format="PNG")
            messagebox.showinfo(
                "Export complete",
                f"Whole sheet saved to:\n{path}\n\n"
                f"Sheet size: {out_image.width} × {out_image.height} px."
                + ("\nBackground color baked in."
                   if self.bake_bg.get() else "\nTransparent background.")
            )
        except Exception as exc:
            messagebox.showerror("Export failed", str(exc))


if __name__ == "__main__":
    root = tk.Tk()
    try:
        style = ttk.Style()
        if "vista" in style.theme_names():
            style.theme_use("vista")
    except Exception:
        pass
    app = GlyphStudio(root)
    root.mainloop()
