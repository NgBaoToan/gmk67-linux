# Capture the GMK67's USB traffic for N seconds (run as administrator).
# Usage: powershell -ExecutionPolicy Bypass -File tools\capture.ps1 -Name brightness [-Seconds 120] [-Hub 2] [-Device 1]
# Hub/Device: USBPcap root hub and USB device address of the keyboard
# (find them with: tshark -r <any capture> -Y usb.idVendor==0x05ac -T fields -e usb.device_address).
# Only the keyboard is captured: a 1000 Hz mouse on the same hub floods the capture and stops it.
# ASCII only on purpose: Windows PowerShell 5.1 misreads UTF-8 scripts without a BOM.
param(
    [Parameter(Mandatory = $true)][string]$Name,
    [int]$Seconds = 120,
    [int]$Hub = 2,
    [int]$Device = 1
)
$outDir = Join-Path $PSScriptRoot '..\captures'
New-Item -ItemType Directory -Force $outDir | Out-Null
$outDir = (Resolve-Path $outDir).Path
Start-Transcript -Path (Join-Path $outDir "$Name.log") -Force | Out-Null
trap {
    Write-Host "ERROR: $_" -ForegroundColor Red
    Stop-Transcript | Out-Null
    Read-Host 'Press Enter to close'
    exit 1
}

$usbpcap = 'C:\Program Files\USBPcap\USBPcapCMD.exe'
$tshark = 'C:\Program Files\Wireshark\tshark.exe'
$out = Join-Path $outDir "$Name.pcapng"

# cmd.exe pipes bytes unchanged (PowerShell 5.1 would corrupt them). tshark stops after
# the duration and closes the pipe, which ends USBPcapCMD; the file is flushed cleanly.
$cmdline = "`"`"$usbpcap`" -d \\.\USBPcap$Hub --devices $Device --inject-descriptors -o - | `"$tshark`" -i - -a duration:$Seconds -w `"$out`"`""
$p = Start-Process cmd.exe -ArgumentList @('/c', $cmdline) -PassThru -NoNewWindow
Start-Sleep 4
if ($p.HasExited) { throw "cmd exited early, code $($p.ExitCode)" }
Write-Host "RECORDING '$Name' for $Seconds seconds (hub $Hub, device $Device). Make the change in ZUOYO now..." -ForegroundColor Green
for ($s = $Seconds - 4; $s -gt 0; $s--) { Write-Host -NoNewline "$s "; Start-Sleep 1 }
$p | Wait-Process -Timeout 20 -ErrorAction SilentlyContinue
Get-Process USBPcapCMD -ErrorAction SilentlyContinue | Stop-Process -Force
Write-Host "`nDone. File: $out  $((Get-Item $out -ErrorAction SilentlyContinue).Length) byte"
Stop-Transcript | Out-Null
Read-Host 'Press Enter to close'
