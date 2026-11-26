"""gmk67-gui — Tkinter window (no extra dependencies besides hidapi).
On Debian/Ubuntu: sudo apt install python3-tk"""

import tkinter as tk
from tkinter import colorchooser, messagebox, ttk

from . import protocol
from .layout import ROWS, SCANCODES

WIDE = {"bksp": 2, "tab": 1.5, "\\": 1.5, "caps": 1.75, "enter": 2.25,
        "lshift": 2.25, "rshift": 1.75, "space": 6.25, "lctrl": 1.25, "win": 1.25, "lalt": 1.25}


def hexcolor(rgb):
    return "#%02x%02x%02x" % rgb


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("GMK67 cho Linux")
        self.per_key: dict[int, tuple] = {}
        self.remap: dict[int, int] = {}
        self.bg_color = (255, 255, 255)
        self.selected: int | None = None
        self.buttons: dict[int, tk.Button] = {}

        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="Tab:").pack(side="left")
        self.tab = tk.StringVar(value="rgb")
        ttk.Radiobutton(top, text="Đèn RGB", variable=self.tab, value="rgb", command=self.refresh).pack(side="left")
        ttk.Radiobutton(top, text="Đổi phím", variable=self.tab, value="remap", command=self.refresh).pack(side="left")

        board = ttk.Frame(self, padding=8)
        board.pack()
        for r, row in enumerate(ROWS):
            f = ttk.Frame(board)
            f.grid(row=r, column=0, sticky="w")
            for label, idx in row:
                w = int(WIDE.get(label.lower(), 1) * 5)
                b = tk.Button(f, text=label, width=w, height=2, relief="raised",
                              command=lambda i=idx: self.click(i))
                b.pack(side="left", padx=1, pady=1)
                self.buttons[idx] = b

        # RGB controls
        self.rgb_box = ttk.Frame(self, padding=8)
        self.mode = tk.StringVar(value="static")
        ttk.Label(self.rgb_box, text="Hiệu ứng:").pack(side="left")
        ttk.Combobox(self.rgb_box, textvariable=self.mode, values=list(protocol.MODES),
                     state="readonly", width=12).pack(side="left", padx=4)
        ttk.Button(self.rgb_box, text="Màu nền…", command=self.pick_bg).pack(side="left", padx=4)
        ttk.Button(self.rgb_box, text="Xoá màu riêng", command=self.clear_keys).pack(side="left", padx=4)
        ttk.Label(self.rgb_box, text="(bấm vào phím để đặt màu riêng)").pack(side="left", padx=4)

        # Remap controls
        self.remap_box = ttk.Frame(self, padding=8)
        ttk.Label(self.remap_box, text="Phím đang chọn →").pack(side="left")
        self.target = tk.StringVar()
        ttk.Combobox(self.remap_box, textvariable=self.target, values=sorted(SCANCODES),
                     width=14).pack(side="left", padx=4)
        ttk.Button(self.remap_box, text="Gán", command=self.assign).pack(side="left", padx=4)
        ttk.Button(self.remap_box, text="Bỏ gán", command=self.unassign).pack(side="left", padx=4)

        bottom = ttk.Frame(self, padding=8)
        bottom.pack(fill="x", side="bottom")
        self.dry = tk.BooleanVar(value=False)
        ttk.Checkbutton(bottom, text="Chạy thử (chỉ in gói tin)", variable=self.dry).pack(side="left")
        ttk.Button(bottom, text="Áp dụng", command=self.apply).pack(side="right")
        self.status = ttk.Label(bottom, text="")
        self.status.pack(side="left", padx=12)
        self.refresh()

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

    def clear_keys(self):
        self.per_key.clear()
        self.refresh()

    def assign(self):
        if self.selected is None:
            return messagebox.showinfo("GMK67", "Bấm chọn một phím trước")
        try:
            from .layout import scancode
            self.remap[self.selected] = scancode(self.target.get())
        except ValueError as e:
            return messagebox.showerror("GMK67", str(e))
        self.refresh()

    def unassign(self):
        self.remap.pop(self.selected, None)
        self.refresh()

    def refresh(self):
        rgb = self.tab.get() == "rgb"
        (self.rgb_box if rgb else self.remap_box).pack(fill="x")
        (self.remap_box if rgb else self.rgb_box).pack_forget()
        names = {v: k for k, v in reversed(list(SCANCODES.items()))}
        for idx, b in self.buttons.items():
            label = b.cget("text").split("\n")[0]
            if rgb:
                b.configure(text=label, bg=hexcolor(self.per_key.get(idx, self.bg_color)))
            else:
                extra = f"\n→{names.get(self.remap[idx], hex(self.remap[idx]))}" if idx in self.remap else ""
                b.configure(text=label + extra, bg="#ffd27f" if idx == self.selected else "#e0e0e0")

    def apply(self):
        if self.tab.get() == "rgb":
            packets = protocol.lighting_packets(protocol.Lighting(
                protocol.MODES[self.mode.get()], self.bg_color, dict(self.per_key)))
        else:
            packets = protocol.keymap_packets(self.remap)
        if self.dry.get():
            print("\n".join(protocol.hexdump(p) for p in packets))
            self.status.configure(text=f"đã in {len(packets)} gói ra terminal")
            return
        try:
            from .device import Keyboard
            with Keyboard() as kb:
                kb.send_all(packets)
            self.status.configure(text=f"đã gửi {len(packets)} gói")
        except Exception as e:
            messagebox.showerror("GMK67", str(e))


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
