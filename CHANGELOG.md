# Changelog

All notable changes to this project are documented in this file.

## [1.1.0] - 2027-01-01

### New Interface
- Complete UI redesign: modern light card-based layout inspired by professional repair boxes
- All controls fit on screen: scrollable side panels, responsive grid, minimum window size
- Five tabs: IMEI Fix, FRP Unlock, IMEI Repair, Device Info, General Log
- Color-coded log levels (CMD / OUT / SUCCESS / ERROR / WARNING) with Copy / Save actions
- Live device-mode status pill (ADB / Fastboot / EDL 9008 / Diag / No Device)
- Background worker threads: the interface no longer freezes during long operations
- Progress indicator and safe cross-thread logging queue

### Connect Tab (new)
- New first tab **Connect** for devices with no working ADB link
- Live connection status: ADB serial/state (including `unauthorized`, `recovery`, `sideload`), Fastboot, EDL 9008 / Diag COM ports, root, model
- **Wireless ADB (Android 11+)**: one-time 6-digit `adb pair`, `adb connect`, disconnect, and mDNS service discovery (`adb mdns services`) with auto-filled endpoints
- **USB → Wi-Fi ADB one-click**: `adb tcpip 5555`, automatic Wi-Fi IP detection and `adb connect`
- **USB debugging guide**: on-device Developer Options steps with brand notes (Xiaomi/HyperOS, Samsung, Huawei, Oppo/Realme/OnePlus, Vivo) and RSA authorization / unauthorized handling
- **Recovery / ADB Sideload**: recovery key combos, sideload-state detection and signed OTA zip sideloading
- **Locked-device / exploit routes**: honest model-specific guidance for MediaTek BROM + mtkclient/SP Flash Tool, Qualcomm EDL + QFIL, Samsung Download/Odin, FRP setup bypass; direct links to trusted official tools
- New ADB API: `list_devices`, `pair`, `connect`, `disconnect`, `tcpip`, `mdns_services`, `get_wifi_ip`, `sideload`

### Mode Guidance (step-by-step)
- Every sensitive operation now opens a guided Mode dialog before running:
  - Required mode (ADB+root, Fastboot, EDL 9008, Diag+QFIL)
  - Live detection of ADB / Fastboot / Qualcomm 9008 / Diag COM ports / root
  - Numbered entry steps (developer options, key combos, QFIL screens)
  - Warnings and explicit acknowledgement checkboxes for destructive actions
- One-click automatic mode switching: `adb reboot bootloader`, `adb reboot edl`,
  fastboot device wait, and re-detection loop

### Safety / Irreversible-Error Prevention
- Erase modemst1/modemst2 is blocked unless a modemst/QCN backup exists or the risk is acknowledged
- Restore checks that local backup images exist and belong to the selected profile
- QCN write requires explicit acknowledgement that the QCN/loader matches the exact model
- FRP fastboot action only erases the `frp` partition; no other partition is touched
- Removed the dangerous `dd ... of=/dev/block/efs/imei` random-write command
- Destructive actions require confirmation; cancel stops the flow before any command

### Command Layer Fixes (critical)
- Fixed all ADB/Fastboot commands with spaces being sent as a single argument
  (`adb: unknown command shell getprop ...`); commands now use proper argv lists
- `adb shell` commands are passed as one remote argument so `su -c "..."` quoting survives
- Added quote-aware local command splitting for pull/push paths with spaces
- ADB/Fastboot are now auto-detected on PATH, `C:\platform-tools`, SDK folders and app folder
- Added `adb push` / `adb pull` helpers, robust device-list parsing, IMEI read via
  `service call iphonesubinfo` / `dumpsys`, and reliable root detection (`uid=0`)
- Fastboot: proper `getvar` parsing, device wait, reboot helper, list-based flash/erase
- Fastboot/FRP/IMEI flows now wait for the bootloader device instead of firing commands early

### IMEI Repair
- Device profiles: tucana (Mi Note 10, SM7150), Samsung Qualcomm, Xiaomi MTK,
  Generic Qualcomm, Generic MTK
- Partition backup/restore via root `dd` with automatic block-path resolution
  (`/dev/block/by-name` and bootdevice fallback)
- Diag mode enable, QCN backup guidance, EDL 9008 + QFIL auto-launch
- Network fix and charging/battery-stats fix
- Backup folder now stored next to the executable; Open Backup Folder button

## [1.0.0] - 2027-01-01

### New Features

#### IMEI Fix
- **Samsung IMEI Fix** - 5 methods:
  - persist.prop IMEI writing
  - EFS partition direct write
  - NVRM (Snapdragon) update
  - Knox IMEI
  - Fastboot mode IMEI write

- **Xiaomi IMEI Fix** - 5 methods:
  - persist partition write
  - Mi System prop update
  - NVRM offset (MediaTek) update
  - Modem partition update
  - Fastboot mode IMEI write

- **MediaTek NVRM Support**
  - NVRM offset info (0x6000, 0x6010)
  - SP Flash Tool integration

- **Random IMEI Generation**
  - Valid IMEI with Luhn algorithm
  - 15-digit validation

#### FRP Bypass
- **Samsung FRP Unlock** - 6 methods:
  - persist FRP disable
  - Knox FRP cleanup
  - Google account cleanup
  - Setup wizard cleanup
  - Backup restore settings cleanup
  - Fastboot mode FRP erase

- **Xiaomi FRP Unlock** - 5 methods:
  - Mi Account FRP disable
  - Mi Cloud cleanup
  - Google account cleanup
  - Setup wizard cleanup
  - Fastboot mode FRP erase

- **Generic FRP Unlock** - 5 methods:
  - Google Services cleanup
  - Account database cleanup
  - Setup wizard cleanup
  - FRP properties cleanup
  - Sensors settings cleanup

#### IMEI Repair (One-Click)
- Dedicated **IMEI Repair** tab with device profile detection
- **Xiaomi Mi Note 10 (tucana)** profile (Qualcomm SM7150)
- Generic Qualcomm and MediaTek profiles for all supported brands
- One-click repair flow:
  1. Device verification (codename check, e.g. `ro.product.device == tucana`)
  2. Root / ADB access check
  3. Partition backup via `dd` (`modemst1`, `modemst2`, `fsg`, `fsc`, `persist` / `nvram`, `nvdata`, `protect1`, `protect2`)
  4. Diag mode enable (`setprop sys.usb.config diag,adb`)
  5. QCN backup / partition fallback
  6. EDL 9008 mode (`adb reboot edl`) + QFIL auto-launch for QCN import
- Repair tools:
  - Enable Diag Mode
  - Backup Partitions (modemst/persist)
  - Backup QCN / EFS
  - Restore From Backup (root `dd` or fastboot flash)
  - Erase modemst1/modemst2 (fastboot)
  - EDL 9008 + Import QCN (QFIL)
  - Network Fix (APN/data/radio reset)
  - Charging Fix (battery stats reset)
- IMEI validation (Luhn) before repair

#### User Interface
- Modern dark theme (DFTPro/Chimera style)
- Tabbed structure (IMEI Fix, FRP Unlock, IMEI Repair, Device Info, Log)
- Real-time log system
- Detailed command logging
- Progress indicators
- Notification messages

### Technical Improvements
- ADB integration
- Fastboot integration
- EDL mode support (Qualcomm)
- Automatic device detection
- Multi-device support
- 10+ brand support (Samsung, Xiaomi, Huawei, Oppo, Vivo, Realme, OnePlus, LG, Sony, Motorola)

### Bug Fixes
- Fixed invalid escape sequence errors
- Fixed connection_mode attribute error
- Fixed run.bat file path error
- Fixed unescaped `&` in run.bat echo line
- Fixed UTF-8 BOM encoding issue
- Fixed Turkish character encoding on GitHub
- Fixed Luhn generation parity in `generate_valid_imei` (generated IMEIs now pass Luhn validation)

### Packaging
- requirements.txt
- run.bat (Windows launcher)
- .gitignore
- README.md
- CHANGELOG.md
- IMEI-FRP-Tool-Pro.exe (PyInstaller build)

---

## Future Versions

### Planned Features
- Online IMEI database
- Automatic device detection and model info
- Batch process support
- Backup/restore system
- Multi-language support
- More brand support
