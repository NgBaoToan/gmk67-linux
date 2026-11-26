"""Physical key indices of the GMK67 and HID usage codes.

The key index is the firmware's matrix position. The same index is used for
per-key lighting and for key remapping (entry offset = index * 4).
Source: community reverse engineering (M0odPP / shtefan4079,
gmk67_devicesdriver_open, Layout.js), not yet verified on hardware here.
"""

# Rows as on the board, left to right: (label, index)
ROWS: list[list[tuple[str, int]]] = [
    [("Esc", 0x01), ("1", 0x14), ("2", 0x15), ("3", 0x16), ("4", 0x17), ("5", 0x18),
     ("6", 0x19), ("7", 0x1A), ("8", 0x1B), ("9", 0x1C), ("0", 0x1D), ("-", 0x1E),
     ("=", 0x1F), ("Bksp", 0x67)],
    [("Tab", 0x25), ("Q", 0x26), ("W", 0x27), ("E", 0x28), ("R", 0x29), ("T", 0x2A),
     ("Y", 0x2B), ("U", 0x2C), ("I", 0x2D), ("O", 0x2E), ("P", 0x2F), ("[", 0x30),
     ("]", 0x31), ("\\", 0x43), ("Del", 0x77)],
    [("Caps", 0x37), ("A", 0x38), ("S", 0x39), ("D", 0x3A), ("F", 0x3B), ("G", 0x3C),
     ("H", 0x3D), ("J", 0x3E), ("K", 0x3F), ("L", 0x40), (";", 0x41), ("'", 0x42),
     ("Enter", 0x55), ("PgUp", 0x76)],
    [("LShift", 0x49), ("Z", 0x4A), ("X", 0x4B), ("C", 0x4C), ("V", 0x4D), ("B", 0x4E),
     ("N", 0x4F), ("M", 0x50), (",", 0x51), (".", 0x52), ("/", 0x53), ("RShift", 0x54),
     ("Up", 0x65), ("PgDn", 0x79)],
    [("LCtrl", 0x5B), ("Win", 0x5C), ("LAlt", 0x5D), ("Space", 0x5E), ("RAlt", 0x5F),
     ("Fn", 0x60), ("Left", 0x63), ("Down", 0x64), ("Right", 0x66)],
]

KEYS: dict[str, int] = {label.lower(): idx for row in ROWS for label, idx in row}
ALL_INDICES: list[int] = sorted(KEYS.values())


def key_index(name: str) -> int:
    """Key label ('q', 'esc', 'space') or a number ('0x26', '38') -> index."""
    n = name.strip().lower()
    if n in KEYS:
        return KEYS[n]
    try:
        v = int(n, 0)
    except ValueError:
        raise ValueError(f"không biết phím '{name}'. Xem: gmk67 keys") from None
    if not 0 < v < 0x90:
        raise ValueError(f"chỉ số phím {v} ngoài phạm vi")
    return v


# HID keyboard usage IDs (USB HID Usage Tables, page 0x07) for remap targets.
SCANCODES: dict[str, int] = {
    **{chr(ord("a") + i): 0x04 + i for i in range(26)},
    **{str((i + 1) % 10): 0x1E + i for i in range(10)},
    "enter": 0x28, "esc": 0x29, "bksp": 0x2A, "backspace": 0x2A, "tab": 0x2B,
    "space": 0x2C, "-": 0x2D, "=": 0x2E, "[": 0x2F, "]": 0x30, "\\": 0x31,
    ";": 0x33, "'": 0x34, "`": 0x35, "grave": 0x35, ",": 0x36, ".": 0x37, "/": 0x38,
    "caps": 0x39,
    **{f"f{i}": 0x3A + i - 1 for i in range(1, 13)},
    "printscreen": 0x46, "scrolllock": 0x47, "pause": 0x48, "insert": 0x49,
    "home": 0x4A, "pgup": 0x4B, "del": 0x4C, "delete": 0x4C, "end": 0x4D,
    "pgdn": 0x4E, "right": 0x4F, "left": 0x50, "down": 0x51, "up": 0x52,
    "menu": 0x65, "power": 0x66, "mute": 0x7F, "volup": 0x80, "voldown": 0x81,
    # Modifiers: usage codes are standard, but whether the firmware accepts them in
    # a type-0x02 entry is unverified.
    "lctrl": 0xE0, "lshift": 0xE1, "lalt": 0xE2, "win": 0xE3,
    "rctrl": 0xE4, "rshift": 0xE5, "ralt": 0xE6, "rwin": 0xE7,
}


def scancode(name: str) -> int:
    n = name.strip().lower()
    if n in SCANCODES:
        return SCANCODES[n]
    try:
        return int(n, 0)
    except ValueError:
        raise ValueError(f"không biết mã phím '{name}'") from None
