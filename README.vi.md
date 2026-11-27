# gmk67 — phần mềm cấu hình Zuoya GMK67 cho Linux

**Tiếng Việt** · [English](README.md)

Dòng lệnh (`gmk67`) và giao diện (`gmk67-gui`) để chỉnh đèn RGB và đổi phím cho bàn phím
Zuoya GMK67 trên Linux, thay cho phần mềm gốc chỉ chạy trên Windows. Kèm công cụ đọc bản ghi
USB để giải mã nốt phần còn thiếu.

![Giao diện: tab đèn RGB](docs/images/gui-rgb.png)

## Tình trạng

Đã thử trên một GMK67 thật (`05ac:024f`, chip HFD801KJC, firmware 1.02), ngày 2026-11-26:

| Chức năng | Lệnh | Tình trạng |
|---|---|---|
| 8 hiệu ứng đèn | `gmk67 rgb --mode …`, `gmk67 demo` | ✅ chạy |
| Màu nền và màu riêng từng phím | `gmk67 rgb --color … --key esc=red` | ✅ chạy |
| Đổi phím, lớp chính | `gmk67 remap --map caps=lctrl` | ✅ chạy |
| Đổi phím, lớp Fn | `gmk67 remap --fn j=left` | ✅ chạy |
| Trả phím về mặc định | `gmk67 remap --reset` | ✅ chạy |
| Độ sáng, tốc độ hiệu ứng | — | ❌ chưa giải mã (dùng phím tắt Fn trên bàn phím) |
| Macro | — | ❌ chưa giải mã |

Giao thức dựa trên mô tả giải mã của cộng đồng
([M0odPP/shtefan4079](https://github.com/shtefan4079/gmk67_devicesdriver_open)); code ở đây viết lại từ đầu.

## Cài trên Linux

```bash
sudo apt install python3-venv python3-tk libhidapi-hidraw0   # Debian/Ubuntu
python3 -m venv ~/.venvs/gmk67 && ~/.venvs/gmk67/bin/pip install .
sudo cp 99-gmk67.rules /etc/udev/rules.d/ && sudo udevadm control --reload && sudo udevadm trigger
```

Cắm **dây USB** (chế độ 2.4G/Bluetooth không nhận lệnh cấu hình), rồi:

```bash
gmk67 list      # phải thấy 05ac:024f; nếu khác, dùng --vid/--pid và sửa file udev
gmk67 keys      # tên phím và chỉ số
```

## Dùng

```bash
gmk67 -n rgb --mode static --color white          # -n: chỉ in gói tin, không gửi
gmk67 rgb --mode breathing --color 00ff80
gmk67 rgb --color black --key esc=red --key space=0000ff
gmk67 remap --map caps=lctrl --map esc=grave
gmk67 remap --fn j=left                            # Fn+J = mũi tên trái
gmk67 remap --reset
gmk67 demo                                         # chạy lần lượt 8 hiệu ứng
gmk67-gui
```

Hiệu ứng: `static`, `breathing`, `spectrum`, `raindrops`, `ripple`, `wave`, `starry`, `rolling`
(hoặc số, ví dụ `--mode 9`).

Trong giao diện, tab **Key remap**: chọn **Top layer** (lớp chính) hoặc **Fn layer**, bấm một phím, chọn mã mới, **Assign** (gán), rồi **Apply** (áp dụng).

![Giao diện: tab đổi phím](docs/images/gui-remap.png)

## Giao thức

![Một lần ghi cấu hình](docs/images/protocol.svg)

Mọi gói là feature report 64 byte trên interface 0, không report ID. Mỗi lần ghi gồm `04 18`
(bắt đầu), `04 <lệnh> … [8]=N` (báo trước N gói), N gói dữ liệu tạo thành bảng 576 byte,
`04 02` (kết thúc) và `04 f0` (lưu). Trong bảng, phím có chỉ số k nằm ở offset k×4:

![Chỉ số phím của GMK67](docs/images/layout.svg)

| Lệnh | Mục trong bảng | Ý nghĩa |
|---|---|---|
| `0x23` | `[k, R, G, B]` | màu từng phím (bảng kết thúc bằng `AA 55`) |
| `0x13` | rồi gói `80 R G B … [8]=mode … AA 55` | hiệu ứng 1–8, màu nền |
| `0x11` | `[02, 00, mã HID, 00]` | bảng phím, lớp chính (`00` = mặc định) |
| `0x27` | `[02, 00, mã HID, 00]` | bảng phím, lớp Fn |

Byte 9–10 của gói `80` (mặc định `0f 0f`) đã thử từ `00` đến `0f`: không thấy thay đổi.

## Giải mã phần còn thiếu (trên Windows)

1. Cài Wireshark và USBPcap (`winget install WiresharkFoundation.Wireshark desowin.USBPcap`), khởi động lại máy.
   Nếu Wireshark không thấy `USBPcap1/2`, chép `C:\Program Files\USBPcap\USBPcapCMD.exe` vào
   `C:\Program Files\Wireshark\extcap\` (cần quyền quản trị).
2. Mở Wireshark **bằng quyền quản trị**, bấm bánh răng cạnh `USBPcap1`/`USBPcap2` và **chỉ tick GMK67**
   ("USB DEVICE", hfd.cn). Đừng ghi cả hub: chuột 1000 Hz làm tràn bộ đệm và bản ghi tự dừng.
3. Mở phần mềm ZUOYO GMK67 Driver, bắt đầu ghi trong Wireshark.
4. Làm **đúng một** thao tác **bằng chuột trong ZUOYO** (ví dụ kéo Brightness về thấp nhất). Phím tắt
   Fn được xử lý trong firmware, không đi qua USB nên không ghi được. Dừng ghi, lưu thành
   `brightness_min.pcapng`.
5. Lặp lại với **một thay đổi duy nhất** (ví dụ độ sáng cao nhất → `brightness_max.pcapng`), rồi so sánh:

```bash
gmk67 decode brightness_min.pcapng --save brightness_min.txt
gmk67 diff brightness_min.pcapng brightness_max.pcapng   # byte nào đổi = byte độ sáng
gmk67 replay brightness_min.txt                          # gửi lại y hệt trên Linux
```

Nên ghi: độ sáng thấp nhất/cao nhất, tốc độ chậm nhất/nhanh nhất, một macro đơn giản (ví dụ gõ "ab").

> Bản ghi USB chứa mọi phím đã gõ trong lúc ghi: đừng gõ mật khẩu khi đang ghi, và đừng commit
> chúng (`.gitignore` đã chặn `captures/`, `*.pcap`, `*.pcapng`).
>
> `tools/capture.ps1` là script thử nghiệm ghi tự động bằng USBPcapCMD + tshark; hiện **chưa ổn định**
> (tshark chỉ dừng theo thời gian khi có gói tới), nên dùng Wireshark như trên.

## Khôi phục khi lỗi

Nếu bàn phím hiện là `0c45:7040` (bootloader) hoặc hoạt động sai, xem
[gmk67_flasher](https://github.com/shtefan4079/gmk67_flasher) (khôi phục firmware gốc).
Không chạy công cụ nạp firmware đi kèm phần mềm gốc nếu không thật sự cần.
