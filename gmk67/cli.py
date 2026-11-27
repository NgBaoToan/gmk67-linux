"""gmk67 — command line tool for the Zuoya GMK67 on Linux."""

import argparse
import sys

from . import capture, protocol
from .layout import ROWS, key_index, scancode


def _send(args, packets: list[bytes]) -> None:
    if args.dry_run:
        for i, p in enumerate(packets):
            print(f"{i:3}: {protocol.hexdump(p)}")
        return
    from .device import Keyboard
    with Keyboard(args.vid, args.pid, args.interface) as kb:
        kb.send_all(packets)
    print(f"sent {len(packets)} packets")


def cmd_list(args):
    from .device import list_interfaces
    for d in list_interfaces(args.vid, args.pid):
        print(f"{d['vendor_id']:04x}:{d['product_id']:04x} if={d['interface_number']} "
              f"usage={d['usage_page']:04x}:{d['usage']:04x} "
              f"{d['manufacturer_string']!r} {d['product_string']!r}  {d['path'].decode(errors='replace')}")


def cmd_keys(args):
    for row in ROWS:
        print("  ".join(f"{label}={idx:#04x}" for label, idx in row))


def cmd_rgb(args):
    per_key = {}
    for item in args.key or []:
        name, _, color = item.partition("=")
        per_key[key_index(name)] = protocol.parse_color(color)
    mode = protocol.MODES[args.mode] if args.mode in protocol.MODES else int(args.mode, 0)
    _send(args, protocol.lighting_packets(
        protocol.Lighting(mode=mode, background=protocol.parse_color(args.color), per_key=per_key)))


def cmd_demo(args):
    """Cycle through every effect so you can check them by eye."""
    import time
    modes = list(protocol.MODES.items()) + [(f"mode {m}", m) for m in range(9, args.extra + 1)]
    color = protocol.parse_color(args.color)
    for i, (name, m) in enumerate(modes, 1):
        print(f"[{i}/{len(modes)}] {name} (mode {m}) — {args.seconds}s", flush=True)
        _send(args, protocol.lighting_packets(protocol.Lighting(mode=m, background=color)))
        time.sleep(args.seconds)
    _send(args, protocol.lighting_packets(protocol.Lighting(protocol.MODES["static"], (255, 255, 255))))
    print("done, back to static white")


def _mapping(items) -> dict[int, int]:
    out = {}
    for item in items or []:
        src, _, dst = item.partition("=")
        out[key_index(src)] = scancode(dst)
    return out


def cmd_remap(args):
    if args.reset:
        _send(args, protocol.reset_keymap_packets())
    else:
        _send(args, protocol.keymap_packets(_mapping(args.map), _mapping(args.fn_layer)))


def cmd_decode(args):
    packets = capture.extract(args.pcap, args.address)
    for i, p in enumerate(packets):
        print(f"{i:3}: {protocol.hexdump(p)}")
    if args.save:
        capture.save(packets, args.save)
        print(f"saved {len(packets)} packets to {args.save}")


def cmd_diff(args):
    load = lambda f: capture.load(f) if f.endswith(".txt") else capture.extract(f)
    for line in capture.diff(load(args.a), load(args.b)) or ["identical"]:
        print(line)


def cmd_replay(args):
    packets = capture.load(args.file)
    if any(len(p) != 64 for p in packets):
        sys.exit("every packet must be exactly 64 bytes")
    _send(args, packets)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="gmk67", description="Configure the Zuoya GMK67 keyboard on Linux")
    ap.add_argument("--vid", type=lambda s: int(s, 16), help="VID in hex, e.g. 05ac")
    ap.add_argument("--pid", type=lambda s: int(s, 16), help="PID in hex, e.g. 024f")
    ap.add_argument("--interface", type=int, default=0)
    ap.add_argument("-n", "--dry-run", action="store_true", help="print the packets, send nothing")
    sub = ap.add_subparsers(required=True)

    sub.add_parser("list", help="list HID devices").set_defaults(func=cmd_list)
    sub.add_parser("keys", help="key names and indices").set_defaults(func=cmd_keys)

    p = sub.add_parser("rgb", help="set the lighting")
    p.add_argument("--mode", default="static", help="|".join(protocol.MODES) + " or a number")
    p.add_argument("--color", default="ffffff", help="background colour, RRGGBB or a name")
    p.add_argument("--key", action="append", metavar="KEY=COLOUR", help="per-key colour, e.g. esc=ff0000")
    p.set_defaults(func=cmd_rgb)

    p = sub.add_parser("demo", help="cycle through every effect")
    p.add_argument("--color", default="00a0ff")
    p.add_argument("--seconds", type=float, default=8)
    p.add_argument("--extra", type=int, default=0, help="also try codes 9..N (look for hidden effects)")
    p.set_defaults(func=cmd_demo)

    p = sub.add_parser("remap", help="remap keys")
    p.add_argument("--map", action="append", metavar="KEY=CODE", help="e.g. caps=lctrl")
    p.add_argument("--fn", dest="fn_layer", action="append", metavar="KEY=CODE", help="Fn layer, e.g. j=left (Fn+J becomes Left arrow)")
    p.add_argument("--reset", action="store_true", help="clear every remap")
    p.set_defaults(func=cmd_remap)

    p = sub.add_parser("decode", help="extract packets from a .pcapng file")
    p.add_argument("pcap")
    p.add_argument("--address", type=int, help="the keyboard's usb.device_address")
    p.add_argument("--save", metavar="FILE.txt")
    p.set_defaults(func=cmd_decode)

    p = sub.add_parser("diff", help="compare two captures (.pcapng or .txt)")
    p.add_argument("a")
    p.add_argument("b")
    p.set_defaults(func=cmd_diff)

    p = sub.add_parser("replay", help="send the packets of a .txt file again")
    p.add_argument("file")
    p.set_defaults(func=cmd_replay)

    args = ap.parse_args(argv)
    try:
        args.func(args)
    except (ValueError, RuntimeError, OSError) as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
