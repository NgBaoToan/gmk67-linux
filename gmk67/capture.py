"""Read USB captures (Wireshark/USBPcap on Windows, usbmon on Linux) and pull
out the packets the vendor software sends to the keyboard. Needs `tshark`."""

import shutil
import subprocess
from pathlib import Path

# HID SET_REPORT (class request 0x09, host-to-device) and interrupt OUT data.
_FILTER = ("(usb.setup.bRequest == 9 && usb.setup.bmRequestType == 0x21) || "
           "(usb.transfer_type == 1 && usb.endpoint_address.direction == 0 && usb.capdata)")


def _tshark() -> str:
    exe = shutil.which("tshark") or r"C:\Program Files\Wireshark\tshark.exe"
    if not Path(exe).exists() and not shutil.which(exe):
        raise RuntimeError("Wireshark (tshark) is required")
    return exe


def extract(pcap: str, device_address: int | None = None) -> list[bytes]:
    flt = _FILTER
    if device_address is not None:
        flt = f"usb.device_address == {device_address} && ({flt})"
    out = subprocess.run(
        [_tshark(), "-r", pcap, "-Y", flt, "-T", "fields",
         "-e", "usb.data_fragment", "-e", "usb.capdata", "-e", "usbhid.data"],
        capture_output=True, text=True, check=True).stdout
    packets = []
    for line in out.splitlines():
        field = next((f for f in line.split("\t") if f.strip()), "")
        if field:
            data = bytes.fromhex(field.replace(":", ""))
            if len(data) == 65 and data[0] == 0:  # strip report ID 0
                data = data[1:]
            packets.append(data)
    return packets


def save(packets: list[bytes], path: str) -> None:
    Path(path).write_text("".join(p.hex(" ") + "\n" for p in packets))


def load(path: str) -> list[bytes]:
    lines = Path(path).read_text().splitlines()
    return [bytes.fromhex(l.split("#")[0]) for l in lines if l.split("#")[0].strip()]


def diff(a: list[bytes], b: list[bytes]) -> list[str]:
    """Byte-level differences between two captures of the same action with
    one setting changed (e.g. effect Static vs Breathing)."""
    out = []
    if len(a) != len(b):
        out.append(f"packet count differs: {len(a)} vs {len(b)}")
    for i, (x, y) in enumerate(zip(a, b)):
        def at(p: bytes, j: int) -> str:
            return f"{p[j]:02x}" if j < len(p) else "--"
        changes = [f"[{j}] {at(x, j)}->{at(y, j)}"
                   for j in range(max(len(x), len(y))) if at(x, j) != at(y, j)]
        if changes:
            out.append(f"packet #{i} ({x[:2].hex(' ')}): " + ", ".join(changes))
    return out
