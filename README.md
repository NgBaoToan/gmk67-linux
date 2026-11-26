# gmk67 — Zuoya GMK67 configuration tool for Linux

[Tiếng Việt](README.vi.md) · **English**

A command-line tool (`gmk67`) and a small GUI (`gmk67-gui`) to set the RGB lighting and remap
keys on the Zuoya GMK67 keyboard from Linux, replacing the Windows-only vendor software. It also
ships helpers to decode USB captures, for the features that are not decoded yet.

![GUI: RGB lighting tab](docs/images/gui-rgb.png)

## Status

Tested on a real GMK67 (`05ac:024f`, HFD801KJC chip, firmware 1.02) on 2026-11-26:

| Feature | Command | Status |
|---|---|---|
| 8 lighting effects | `gmk67 rgb --mode …`, `gmk67 demo` | ✅ works |
| Background and per-key colours | `gmk67 rgb --color … --key esc=red` | ✅ works |
| Key remap, base layer | `gmk67 remap --map caps=lctrl` | ✅ works |
| Key remap, Fn layer | `gmk67 remap --fn j=left` | ✅ works |
| Reset keys to default | `gmk67 remap --reset` | ✅ works |
| Effect brightness and speed | — | ❌ not decoded (use the keyboard's Fn shortcuts) |
| Macros | — | ❌ not decoded |

The protocol follows the community reverse engineering by
[M0odPP/shtefan4079](https://github.com/shtefan4079/gmk67_devicesdriver_open); the code here is written from scratch.

## Install on Linux

```bash
sudo apt install python3-venv python3-tk libhidapi-hidraw0   # Debian/Ubuntu
python3 -m venv ~/.venvs/gmk67 && ~/.venvs/gmk67/bin/pip install .
sudo cp 99-gmk67.rules /etc/udev/rules.d/ && sudo udevadm control --reload && sudo udevadm trigger
```

Connect the keyboard **with the USB cable** (2.4 GHz and Bluetooth modes do not accept configuration), then:

```bash
gmk67 list      # should show 05ac:024f; if not, pass --vid/--pid and edit the udev rule
gmk67 keys      # key names and indices
```

## Usage

```bash
gmk67 -n rgb --mode static --color white          # -n: print the packets, send nothing
gmk67 rgb --mode breathing --color 00ff80
gmk67 rgb --color black --key esc=red --key space=0000ff
gmk67 remap --map caps=lctrl --map esc=grave
gmk67 remap --fn j=left                            # Fn+J = Left arrow
gmk67 remap --reset
gmk67 demo                                         # cycle through all 8 effects
gmk67-gui
```

Effects: `static`, `breathing`, `spectrum`, `raindrops`, `ripple`, `wave`, `starry`, `rolling`
(or a number, e.g. `--mode 9`).

In the GUI's remap tab (**Đổi phím**; the interface is in Vietnamese for now), click a key, pick
the new code, press **Gán** (assign), then **Áp dụng** (apply).

![GUI: key remap tab](docs/images/gui-remap.png)

## Protocol

![One configuration write](docs/images/protocol.svg)

Every packet is a 64-byte feature report on interface 0, without a report ID. A write is `04 18`
(begin), `04 <cmd> … [8]=N` (N chunks follow), N data chunks that form a 576-byte table, `04 02`
(end) and `04 f0` (commit). In the table, the entry for key index k sits at offset k×4:

![GMK67 key indices](docs/images/layout.svg)

| cmd | Table entry | Meaning |
|---|---|---|
| `0x23` | `[k, R, G, B]` | per-key colour (table ends with `AA 55`) |
| `0x13` | then frame `80 R G B … [8]=mode … AA 55` | effect 1–8, background colour |
| `0x11` | `[02, 00, HID usage, 00]` | keymap, base layer (`00` = default) |
| `0x27` | `[02, 00, HID usage, 00]` | keymap, Fn layer |

Bytes 9–10 of the `80` frame (default `0f 0f`) were tried from `00` to `0f` with no visible change.

## Decoding the rest (on Windows)

1. Install Wireshark and USBPcap (`winget install WiresharkFoundation.Wireshark desowin.USBPcap`), then reboot.
   If Wireshark does not list `USBPcap1/2`, copy `C:\Program Files\USBPcap\USBPcapCMD.exe` into
   `C:\Program Files\Wireshark\extcap\` (needs administrator rights).
2. Run Wireshark **as administrator**, open the gear next to `USBPcap1`/`USBPcap2` and **tick only the
   GMK67** ("USB DEVICE", hfd.cn). Do not capture the whole hub: a 1000 Hz mouse overflows the buffer and the capture stops.
3. Open the ZUOYO GMK67 Driver software and start the capture.
4. Do **exactly one** action **with the mouse in ZUOYO** (for example drag Brightness to minimum). Fn
   shortcuts are handled in the firmware and never cross USB, so they cannot be captured. Stop and save
   as `brightness_min.pcapng`.
5. Repeat with **one single change** (for example maximum brightness → `brightness_max.pcapng`), then compare:

```bash
gmk67 decode brightness_min.pcapng --save brightness_min.txt
gmk67 diff brightness_min.pcapng brightness_max.pcapng   # the bytes that change = brightness
gmk67 replay brightness_min.txt                          # replay it unchanged on Linux
```

Worth capturing: brightness min/max, speed min/max, and a simple macro (for example typing "ab").

> A USB capture contains every key typed while it runs: do not type passwords during a capture, and
> never commit captures (`.gitignore` already excludes `captures/`, `*.pcap`, `*.pcapng`).
>
> `tools/capture.ps1` is an experimental automatic capture script (USBPcapCMD + tshark). It is
> **not reliable yet** (tshark only checks its time limit when a packet arrives), so use Wireshark as above.

## Recovery

If the keyboard shows up as `0c45:7040` (bootloader) or misbehaves, see
[gmk67_flasher](https://github.com/shtefan4079/gmk67_flasher) (restores the original firmware).
Do not run the firmware updater bundled with the vendor software unless you need to.
