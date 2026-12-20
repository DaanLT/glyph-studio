# Watchface Glyph Studio

![Watchface Glyph Studio](glyph_studio_ui.png)

A small desktop app that renders any **TTF/OTF font** into fixed-size glyph cells and
exports each character as an individual **transparent PNG** — or the whole sheet in one go.
Built for watchface designers who need digit/symbol sheets at exact pixel sizes (e.g. 14×20).

**Pure Python: Tkinter + Pillow only.** No other dependencies.

| Platform | Supported |
|---|---|
| 🪟 Windows | ✅ tested on Windows 11 |
| 🍎 macOS | ✅ |
| 🐧 Linux | ✅ |

## Features

- **System font picker** with `<` `>` buttons to step through all installed fonts
- **Fixed-size glyph cells** — every exported glyph uses exactly the same cell size
  (width, height and gap are independent controls)
- **Export** individual PNGs per character, or one whole sheet PNG
- **File-naming modes**: Safe names (`minus`, `period`, `degree`…), raw Character, or Index —
  plus an optional prefix; invalid filename characters fall back to safe index names
- **Shared baseline (em-box) alignment** so every glyph sits on one baseline, plus
  Left/Center/Right and Top/Center/Bottom alignment options
- **Cell borders in preview only** (None / Solid / Dashed) — never exported into the PNGs
- **Zoom 5%–800%** in 25% steps with a live zoom readout on the canvas
- **Live preview** with glyph-count and cell-size overlay, smooth scaling toggle
  (LANCZOS for looks / NEAREST for pixel inspection)
- **Preview background color** (+ optional baking into exported PNGs) and a transparent
  checkerboard view
- **Hex color fields** (`#RRGGBB` or `#RGB`) next to clickable swatches; swatches also open
  the system color picker — edits apply live while typing
- **Presets**: a built-in `-=[ DEFAULT ]=-` entry resets every setting, plus up to **10**
  user presets (sizes, colors, everything) stored in the settings JSON
- Duplicate characters **and spaces** are kept; character order = export order
- Settings auto-save on close and reload on startup

## Requirements

- **Python 3.8+** (developed/tested on 3.13)
- **Pillow** — `pip install pillow`
- **Tkinter** — bundled with the standard python.org installers for Windows and macOS;
  Linux distros may need it separately (`sudo apt install python3-tk`, etc.)

## Install & run

### Windows

```bat
py -m pip install pillow
py watchface_glyph_studio.py
```

### macOS

```sh
python3 -m pip install pillow
python3 watchface_glyph_studio.py
```

### Linux

```sh
# only if Tkinter is missing:
sudo apt install python3-tk

python3 -m pip install pillow
python3 watchface_glyph_studio.py
```

## Where fonts are scanned

| OS | Scanned locations |
|---|---|
| Windows | `C:\Windows\Fonts` |
| macOS | `/System/Library/Fonts`, `/Library/Fonts`, `~/Library/Fonts` (recursive) |
| Linux | `/usr/share/fonts`, `~/.fonts`, `~/.local/share/fonts` (recursive) |

You can also pick any `.ttf` / `.otf` / `.ttc` file directly via **Choose TTF / OTF…**.
When no font is selected, the app falls back to Arial/Segoe UI on Windows and a real font
from the system scan elsewhere (last resort: Pillow's built-in bitmap font).

## Settings & presets

`glyph_studio_settings.json` is written **next to the script** and stores your current
parameters plus up to 10 user presets. The combo at the top of the Presets area offers:

- `-=[  DEFAULT  ]=-` — resets every setting to program defaults (Save/Delete disabled)
- any user preset — loaded with all its parameters
- the blank entry — deselects so new presets can be created via **Save**

A wide name prompt appears when creating a new preset; **Delete** removes the selected one.

## License

MIT © Daan — `daanas at gmail.com`
Version v17, created 2026-12-11.
