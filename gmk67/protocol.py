"""Packet builders for the GMK67 configuration protocol (no I/O here).

Everything is a 64-byte feature report. Structure, as reverse engineered by the
community for the 05ac:024f firmware (HFD801KJC chip):

    04 18                      begin transaction
    04 <cmd> .. [8]=N          announce N data chunks for <cmd>
    N x 64-byte chunks         a 576-byte table; entry for key k at offset k*4
    04 02                      end of data
    04 f0                      commit / save

cmd 0x23 = per-key colours (entries [k, R, G, B], ends with AA 55)
cmd 0x13 = lighting effect (byte 8 = mode), followed by an 0x80 frame
cmd 0x11 = keymap layer 0 (entries [02, 00, usage, 00]); 0x27 = Fn layer
           (both verified on hardware; 0 entries = default)

Mode numbers 1-8 are verified on hardware. Brightness and speed are not
confirmed. Use `gmk67 decode` on your own USB captures to check and extend.
"""

from dataclasses import dataclass

from .layout import ALL_INDICES

REPORT_LEN = 64
TABLE_LEN = 576  # 9 chunks
CHUNKS = TABLE_LEN // REPORT_LEN

CMD_BEGIN = 0x18
CMD_END = 0x02
CMD_COMMIT = 0xF0
CMD_COLORS = 0x23
CMD_EFFECT = 0x13
CMD_KEYMAP = 0x11
CMD_KEYMAP_FN = 0x27  # Fn layer (verified)

MODES = {
    "static": 1, "breathing": 2, "spectrum": 3, "raindrops": 4,
    "ripple": 5, "wave": 6, "starry": 7, "rolling": 8,
}

RGB = tuple[int, int, int]


def _pad(data: bytes | bytearray) -> bytes:
    if len(data) > REPORT_LEN:
        raise ValueError("packet longer than 64 bytes")
    return bytes(data) + bytes(REPORT_LEN - len(data))


def cmd(code: int, count: int = 0) -> bytes:
    b = bytearray(REPORT_LEN)
    b[0], b[1] = 0x04, code
    b[8] = count
    return bytes(b)


def chunks(table: bytes | bytearray) -> list[bytes]:
    assert len(table) == TABLE_LEN
    return [bytes(table[i:i + REPORT_LEN]) for i in range(0, TABLE_LEN, REPORT_LEN)]


def parse_color(s: str) -> RGB:
    s = s.strip().lstrip("#")
    named = {"red": "ff0000", "green": "00ff00", "blue": "0000ff", "white": "ffffff",
             "black": "000000", "off": "000000", "yellow": "ffff00",
             "cyan": "00ffff", "magenta": "ff00ff", "orange": "ff8000", "purple": "8000ff"}
    s = named.get(s.lower(), s)
    if len(s) != 6:
        raise ValueError(f"colour '{s}' must be RRGGBB")
    v = int(s, 16)
    return (v >> 16) & 0xFF, (v >> 8) & 0xFF, v & 0xFF


@dataclass
class Lighting:
    mode: int = MODES["static"]
    background: RGB = (255, 255, 255)
    per_key: dict[int, RGB] | None = None
    b9: int = 0x0F   # unknown: brightness or speed (under test)
    b10: int = 0x0F  # unknown: brightness or speed (under test)


def lighting_packets(cfg: Lighting) -> list[bytes]:
    """Packets for: per-key colour table, then effect mode."""
    per_key = cfg.per_key or {}
    table = bytearray(TABLE_LEN)
    for k in ALL_INDICES + [k for k in per_key if k not in ALL_INDICES]:
        r, g, b = per_key.get(k, cfg.background)
        table[k * 4:k * 4 + 4] = bytes((k, r, g, b))
    table[-2:] = b"\xaa\x55"

    effect = bytearray(REPORT_LEN)
    effect[0] = 0x80
    effect[1:4] = bytes(cfg.background)
    effect[8] = cfg.mode
    effect[9], effect[10] = cfg.b9, cfg.b10
    effect[14:16] = b"\xaa\x55"

    return [
        cmd(CMD_BEGIN),
        cmd(CMD_COLORS, CHUNKS),
        *chunks(table),
        cmd(CMD_END),
        cmd(CMD_COMMIT),
        cmd(CMD_BEGIN),
        # Byte 8 is the chunk count in every other command, so 1 (one 0x80 frame).
        # The community tool writes the mode here instead; captures will tell.
        cmd(CMD_EFFECT, 1),
        bytes(effect),
    ]


def keymap_packets(layer0: dict[int, int], fn_layer: dict[int, int] | None = None) -> list[bytes]:
    """Remap keys: {key_index: hid_usage}. Keys not listed keep the default
    (the community tool sends 0 entries for them)."""
    out: list[bytes] = []
    for code, mapping in ((CMD_KEYMAP, layer0), (CMD_KEYMAP_FN, fn_layer or {})):
        table = bytearray(TABLE_LEN)
        for k, usage in mapping.items():
            table[k * 4:k * 4 + 4] = bytes((0x02, 0x00, usage, 0x00))
        end = bytearray(REPORT_LEN)
        end[-2:] = b"\xaa\x55"
        out += [bytes(REPORT_LEN), cmd(CMD_BEGIN), cmd(code, CHUNKS), *chunks(table),
                bytes(end), cmd(CMD_END), cmd(CMD_COMMIT)]
    return out


def reset_keymap_packets() -> list[bytes]:
    return keymap_packets({}, {})


def hexdump(p: bytes) -> str:
    s = p.rstrip(b"\x00")
    return " ".join(f"{x:02x}" for x in s) + (f" ...(+{len(p) - len(s)} x 00)" if len(s) < len(p) else "")
