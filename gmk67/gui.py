"""gmk67-gui — Tkinter window (no extra dependencies besides hidapi).
On Debian/Ubuntu: sudo apt install python3-tk

The keyboard is drawn on a Canvas: grey case, cream alpha keys, dark
modifiers and the knob at the top right, like the physical GMK67."""

import tkinter as tk
from tkinter import colorchooser, messagebox, ttk

from . import protocol
from .layout import ROWS, SCANCODES, scancode

# Key widths in units (1u = one alpha key); the rest are 1u.
WIDE = {"bksp": 2, "tab": 1.5, "\\": 1.5, "caps": 1.75, "enter": 2.25,
        "lshift": 2.25, "rshift": 1.75, "space": 6.25, "lctrl": 1.25, "win": 1.25,
        "lalt": 1.25, "ralt": 1.25, "fn": 1.25}
GAP_BEFORE = {"left": 0.5}          # small gap between Fn and the arrow cluster
SHIFTED = dict(zip("1234567890-=[]\\;',./", "!@#$%^&*()_+{}|:\"<>?"))
NAMES = {"bksp": "Backspace", "caps": "CapsLock", "lshift": "Shift", "rshift": "Shift",
         "lctrl": "Ctrl", "lalt": "Alt", "ralt": "Alt", "space": "", "up": "↑",
         "down": "↓", "left": "←", "right": "→"}
ALPHA = set("abcdefghijklmnopqrstuvwxyz1234567890-=[]\\;',./") | {"space"}

# Palette
CASE, PLATE = "#5b5d62", "#202124"
CREAM, CREAM_SIDE, CREAM_TEXT = "#f1eee6", "#c8c3b8", "#2b2b2b"
DARK, DARK_SIDE, DARK_TEXT = "#3a3b3f", "#26272a", "#a9abb0"
ACCENT = "#f08a24"
SWATCHES = ["#ff0000", "#ff00ff", "#8000ff", "#0000ff", "#0090ff", "#00ffff", "#00ff00",
            "#a0ff00", "#ffff00", "#ffa000", "#ff5000", "#ffffff"]


def geometry(unit: float):
    """(label, index, x, y, w) for every key, in pixels, plus the knob position."""
    keys, y = [], 0.0
    for row in ROWS:
        x = 0.0
        for label, idx in row:
            x += GAP_BEFORE.get(label.lower(), 0) * unit
            w = WIDE.get(label.lower(), 1) * unit
            keys.append((label, idx, x, y, w))
            x += w
        y += unit
    knob = (15 * unit, 0)            # 16th column of the top row
    return keys, knob


def legend(label: str) -> tuple[str, str]:
    """(top, bottom) legend: '!' over '1' for number/symbol keys."""
    low = label.lower()
    if low in SHIFTED:
        return SHIFTED[low], label
    return "", NAMES.get(low, label)


def is_alpha(label: str) -> bool:
    return label.lower() in ALPHA


def hexcolor(rgb):
    return "#%02x%02x%02x" % tuple(rgb)


class App(tk.Tk):
    U = 54                      # pixels per key unit
    PAD = 22

    def __init__(self):
        super().__init__()
        self.title("GMK67 for Linux")
        self.configure(bg="#1d1a2b")
        self.per_key: dict[int, tuple] = {}
        self.layers: dict[str, dict[int, int]] = {"top": {}, "fn": {}}
        self.bg_color = (255, 255, 255)
        self.selected: int | None = None

        style = ttk.Style(self)
        style.theme_use("clam")
        for w in ("TFrame", "TLabel", "TCheckbutton", "TRadiobutton"):
            style.configure(w, background="#1d1a2b", foreground="#e8e6f0")
        style.map("TCheckbutton", background=[("active", "#1d1a2b")])
        style.map("TRadiobutton", background=[("active", "#1d1a2b")])
        style.configure("TButton", background="#3a3b3f", foreground="#f1eee6", borderwidth=0, padding=(10, 4))
        style.map("TButton", background=[("active", "#4a4b50")])
        style.configure("Accent.TButton", background=ACCENT, foreground="#fff")
        style.map("Accent.TButton", background=[("active", "#ff9d3d")])

        # Header: tab and layer pills
        top = tk.Frame(self, bg="#1d1a2b", padx=16, pady=12)
        top.pack(fill="x")
        self.tab = tk.StringVar(value="rgb")
        self.layer = tk.StringVar(value="top")
        self.pills = {}
        for var, value, text in ((self.tab, "rgb", "RGB lighting"), (self.tab, "remap", "Key remap"),
                                 (self.layer, "top", "Top layer"), (self.layer, "fn", "Fn layer")):
            b = tk.Label(top, text=text, font=("Segoe UI", 11, "bold"), padx=14, pady=4, cursor="hand2")
            b.bind("<Button-1>", lambda e, v=var, x=value: (v.set(x), self.refresh()))
            self.pills[value] = (b, var)
        for value in ("rgb", "remap"):
            self.pills[value][0].pack(side="left", padx=(0, 8))
        self.layer_spacer = tk.Frame(top, bg="#1d1a2b", width=40)

        # Keyboard canvas
        self.keys, self.knob = geometry(self.U)
        w = int(16 * self.U + 2 * self.PAD)
        h = int(5 * self.U + 2 * self.PAD)
        self.canvas = tk.Canvas(self, width=w, height=h, bg="#1d1a2b", highlightthickness=0)
        self.canvas.pack(padx=16)
        self.canvas.bind("<Button-1>", self.on_click)

        # RGB controls
        self.rgb_box = ttk.Frame(self, padding=(16, 10))
        self.mode = tk.StringVar(value="static")
        ttk.Label(self.rgb_box, text="Effect:").pack(side="left")
        ttk.Combobox(self.rgb_box, textvariable=self.mode, values=list(protocol.MODES),
                     state="readonly", width=12).pack(side="left", padx=4)
        ttk.Button(self.rgb_box, text="Background…", command=self.pick_bg).pack(side="left", padx=4)
        ttk.Button(self.rgb_box, text="Clear key colours", command=self.clear_keys).pack(side="left", padx=4)
        for col in SWATCHES:                                                 # quick background colours
            sw = tk.Label(self.rgb_box, bg=col, width=2, relief="solid", bd=1, cursor="hand2")
            sw.bind("<Button-1>", lambda e, c=col: self.set_bg(c))
            sw.pack(side="left", padx=2)
        ttk.Label(self.rgb_box, text="(click a key to give it its own colour)").pack(side="left", padx=8)

        # Remap controls
        self.remap_box = ttk.Frame(self, padding=(16, 10))
        ttk.Label(self.remap_box, text="Selected key →").pack(side="left")
        self.target = tk.StringVar()
        ttk.Combobox(self.remap_box, textvariable=self.target, values=sorted(SCANCODES),
                     width=14).pack(side="left", padx=4)
        ttk.Button(self.remap_box, text="Assign", command=self.assign).pack(side="left", padx=4)
        ttk.Button(self.remap_box, text="Unassign", command=self.unassign).pack(side="left", padx=4)

        bottom = ttk.Frame(self, padding=(16, 10))
        bottom.pack(fill="x", side="bottom")
        self.dry = tk.BooleanVar(value=False)
        ttk.Checkbutton(bottom, text="Dry run (print packets only)", variable=self.dry).pack(side="left")
        ttk.Button(bottom, text="Apply", style="Accent.TButton", command=self.apply).pack(side="right")
        self.status = ttk.Label(bottom, text="")
        self.status.pack(side="left", padx=12)
        self.refresh()

    # ---- state -------------------------------------------------------
    @property
    def remap(self) -> dict[int, int]:
        return self.layers[self.layer.get()]

    @remap.setter
    def remap(self, value):
        self.layers[self.layer.get()] = value

    def on_click(self, event):
        x, y = event.x - self.PAD, event.y - self.PAD
        for label, idx, kx, ky, kw in self.keys:
            if kx <= x < kx + kw and ky <= y < ky + self.U:
                return self.click(idx)

    def click(self, idx):
        if self.tab.get() == "rgb":
            c = colorchooser.askcolor(hexcolor(self.per_key.get(idx, self.bg_color)))[0]
            if c:
                self.per_key[idx] = tuple(int(v) for v in c)
        else:
            self.selected = idx
        self.refresh()

    def pick_bg(self):
        c = colorchooser.askcolor(hexcolor(self.bg_color))[0]
        if c:
            self.bg_color = tuple(int(v) for v in c)
            self.refresh()

    def set_bg(self, col):
        self.bg_color = tuple(int(col[i:i + 2], 16) for i in (1, 3, 5))
        self.refresh()

    def clear_keys(self):
        self.per_key.clear()
        self.refresh()

    def assign(self):
        if self.selected is None:
            return messagebox.showinfo("GMK67", "Click a key first")
        try:
            self.remap[self.selected] = scancode(self.target.get())
        except ValueError as e:
            return messagebox.showerror("GMK67", str(e))
        self.refresh()

    def unassign(self):
        self.remap.pop(self.selected, None)
        self.refresh()

    # ---- drawing -----------------------------------------------------
    def refresh(self):
        rgb = self.tab.get() == "rgb"
        (self.rgb_box if rgb else self.remap_box).pack(fill="x")
        (self.remap_box if rgb else self.rgb_box).pack_forget()
        for value in ("top", "fn"):
            self.pills[value][0].pack_forget()
        self.layer_spacer.pack_forget()
        if not rgb:
            self.layer_spacer.pack(side="left")
            for value in ("top", "fn"):
                self.pills[value][0].pack(side="left", padx=(0, 8))
        for value, (b, var) in self.pills.items():
            on = var.get() == value
            b.configure(bg=ACCENT if on else "#3a3b3f", fg="#fff" if on else "#cfd0d4")
        self.draw()

    def draw(self):
        c, P, U = self.canvas, self.PAD, self.U
        c.delete("all")
        W, H = 16 * U + 2 * P, 5 * U + 2 * P
        c.create_rectangle(2, 2, W - 2, H - 2, fill=CASE, outline="#47494d", width=2)       # case
        c.create_rectangle(P - 6, P - 6, W - P + 6, H - P + 6, fill=PLATE, outline="")       # plate
        names = {v: k for k, v in reversed(list(SCANCODES.items()))}
        rgb = self.tab.get() == "rgb"

        for label, idx, kx, ky, kw in self.keys:
            x0, y0, x1, y1 = P + kx + 2, P + ky + 2, P + kx + kw - 2, P + ky + U - 2
            alpha = is_alpha(label)
            face, side, text = (CREAM, CREAM_SIDE, CREAM_TEXT) if alpha else (DARK, DARK_SIDE, DARK_TEXT)
            if rgb:
                text = hexcolor(self.per_key.get(idx, self.bg_color))   # the LED shines through the legend
            elif idx == self.selected:
                face, side, text = ACCENT, "#b9600f", "#fff"
            c.create_rectangle(x0, y0, x1, y1, fill=side, outline="#111")                  # skirt
            c.create_rectangle(x0 + 5, y0 + 3, x1 - 5, y1 - 8, fill=face, outline="")       # top face
            top, bottom = legend(label)
            font = ("Segoe UI", 11 if alpha else 9, "bold" if alpha else "normal")
            if top:
                c.create_text(x0 + 11, y0 + 14, text=top, fill=text, font=font, anchor="w")
                c.create_text(x0 + 11, y1 - 20, text=bottom, fill=text, font=font, anchor="w")
            elif len(bottom) == 1 and alpha:
                c.create_text(x0 + 11, y0 + 16, text=bottom, fill=text, font=font, anchor="w")
            else:
                c.create_text((x0 + x1) / 2, (y0 + y1) / 2 - 3, text=bottom, fill=text, font=font)
            if not rgb and idx in self.remap:
                dest = names.get(self.remap[idx], hex(self.remap[idx]))
                c.create_text(x1 - 8, y1 - 14, text="→" + dest, anchor="e",
                              fill="#fff" if idx == self.selected else ACCENT, font=("Segoe UI", 8, "bold"))

        kx, ky = self.knob                                                                 # rotary knob
        cx, cy, r = P + kx + U / 2, P + ky + U / 2, U / 2 - 4
        c.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#141414", outline="#3a3a3a", width=2)
        c.create_oval(cx - r + 6, cy - r + 6, cx + r - 6, cy + r - 6, fill="#1c1c1c", outline="")

    # ---- apply -------------------------------------------------------
    def apply(self):
        if self.tab.get() == "rgb":
            packets = protocol.lighting_packets(protocol.Lighting(
                protocol.MODES[self.mode.get()], self.bg_color, dict(self.per_key)))
        else:
            packets = protocol.keymap_packets(self.layers["top"], self.layers["fn"])
        if self.dry.get():
            print("\n".join(protocol.hexdump(p) for p in packets))
            self.status.configure(text=f"printed {len(packets)} packets to the terminal")
            return
        try:
            from .device import Keyboard
            with Keyboard() as kb:
                kb.send_all(packets)
            self.status.configure(text=f"sent {len(packets)} packets")
        except Exception as e:
            messagebox.showerror("GMK67", str(e))


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
