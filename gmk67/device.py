"""USB HID access via hidapi (pip package `hidapi`)."""

import time

import hid

# (vid, pid): known GMK67 IDs. Wired mode reports as 05ac:024f (fake Apple ID);
# 0c45:7040 is the Microdia bootloader. Add yours with --vid/--pid.
KNOWN_IDS = [(0x05AC, 0x024F)]
BOOTLOADER = (0x0C45, 0x7040)
CONFIG_INTERFACE = 0


class DeviceNotFound(RuntimeError):
    pass


def list_interfaces(vid: int | None = None, pid: int | None = None) -> list[dict]:
    return hid.enumerate(vid or 0, pid or 0)


class Keyboard:
    def __init__(self, vid: int | None = None, pid: int | None = None,
                 interface: int = CONFIG_INTERFACE, delay: float = 0.005):
        ids = [(vid, pid)] if vid and pid else KNOWN_IDS
        path = None
        for v, p in ids:
            for d in hid.enumerate(v, p):
                if d["interface_number"] == interface:
                    path = d["path"]
                    break
            if path:
                break
        if not path:
            if hid.enumerate(*BOOTLOADER):
                raise DeviceNotFound("the keyboard is in bootloader mode (0c45:7040)")
            raise DeviceNotFound(
                "GMK67 not found. Connect the USB cable (not 2.4 GHz/Bluetooth), "
                "check the udev permissions, or run `gmk67 list` to see the VID:PID")
        self.dev = hid.device()
        self.dev.open_path(path)
        self.delay = delay

    def send(self, packet: bytes) -> None:
        """64-byte feature report; report ID 0 prepended as hidapi requires."""
        assert len(packet) == 64
        if self.dev.send_feature_report(b"\x00" + packet) < 0:
            raise OSError(f"send failed: {self.dev.error()}")
        time.sleep(self.delay)
        try:
            self.dev.get_feature_report(0, 65)  # community tool reads back after each send
        except OSError:
            pass

    def send_all(self, packets: list[bytes]) -> None:
        for p in packets:
            self.send(p)

    def close(self) -> None:
        self.dev.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
