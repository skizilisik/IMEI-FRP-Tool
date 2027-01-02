# IMEI Fix & FRP Unlock Tool

Professional IMEI fix and FRP unlock tool in the style of DFTPro and Chimera.

![Version](https://img.shields.io/badge/version-1.2.0-blue)
![Language](https://img.shields.io/badge/language-EN%20%7C%20TR-green)
![Python](https://img.shields.io/badge/python-3.8+-green)
![Platform](https://img.shields.io/badge/platform-Windows-red)
![License](https://img.shields.io/badge/license-MIT-blue)

## Features

### Connect & Device Management
- Dedicated **Connect** tab: live ADB/Fastboot/EDL/Diag status, including `unauthorized`, recovery and sideload states
- **Wireless ADB for Android 11+**: 6-digit pairing (`adb pair`), connect and mDNS discovery — no USB cable needed after enabling Wireless debugging
- **USB → Wi-Fi ADB** one-click (`adb tcpip 5555` + automatic IP)
- Step-by-step USB debugging guide with brand-specific notes and RSA authorization help
- Recovery / ADB Sideload support for phones where normal debugging is off
- Honest advanced routes for locked devices: FRP bypass, Fastboot, EDL 9008, MediaTek BROM/mtkclient
- ADB, Fastboot and EDL mode support with automatic device detection and real-time device information

### IMEI Fix
- **Samsung**: 5 methods (persist.prop, EFS partition, NVRM, Knox, Fastboot)
- **Xiaomi**: 5 methods (persist, Mi System, NVRM, Modem, Fastboot)
- **MediaTek**: NVRM offset support (0x6000, 0x6010)
- **Random IMEI Generation**: Valid IMEI with Luhn algorithm

### FRP Bypass
- **Samsung**: 6 methods (persist FRP, Knox, Accounts, GMS, Wizard, Fastboot)
- **Xiaomi**: 5 methods (Mi Account, Mi Cloud, Google, Wizard, Fastboot)
- **Generic**: 5 methods (GMS, Accounts, Wizard, FRP Props, Sensors)

### IMEI Repair (One-Click)
- Dedicated **IMEI Repair** tab with a modern light card UI
- Device profiles: **Xiaomi Mi Note 10 (tucana)**, Samsung (Qualcomm), Xiaomi (MediaTek), Generic Qualcomm, Generic MediaTek
- One-click flow: verify device -> root check -> backup partitions (`modemst1`, `modemst2`, `fsg`, `fsc`, `persist` / `nvram`, `nvdata`, `protect1`, `protect2`) -> enable Diag mode -> QCN backup -> EDL 9008 + QFIL QCN import
- Extra repair tools:
  - Enable Diag Mode
  - Backup QCN / EFS
  - Restore From Backup (root `dd` or fastboot flash)
  - Erase modemst1/modemst2
  - Network Fix (APN / data / radio reset)
  - Charging Fix (battery stats reset)
- QFIL (Qualcomm QPST) is auto-detected and launched when installed

### Built-in QCN Editor & Direct Diag IMEI Write
- **No external QCN editor needed**: the app parses QPST QCN (OLE) NV streams,
  shows every IMEI with its SIM array (main / SIM_1 / SIM_2) and creates a patched copy
- The patcher is byte-for-byte equivalent to the reference `msy.qcn` "new generation"
  method (verified MD5); supports **single / dual IMEI** and **SIM1-only / SIM2-only / both** targets
- **Direct Diag NV550 read/write** over the Diag COM port with HDLC/CRC-16 and optional SPC —
  no QPST required for the single IMEI NV operation on permissive firmware
- Full QCN backup/restore is driven through QPST's COM automation when installed, with QFIL fallback

### Language
- **English / Türkçe** switch in the footer; preference is saved in `config.json`

### Tucana Verified Flow
- Dedicated card for **Xiaomi Mi Note 10 (tucana)** reproducing the verified
  TWRP + Magisk + Diag + QCN + Zero-NV + QPST workflow, with auto-detection of
  local TWRP/Magisk/QCN files and a 14-step guide

### Partition Manager
- New **Partition Manager** tab: browse `/dev/block/by-name` (path + size) over ADB/TWRP or `fastboot getvar all`
- Read/backup partitions to `.img`, write raw images back, or erase — with boot-chain/GPT partitions blocked from destructive actions and double confirmation
- Per-partition command log

### IMEI Repair Wizard
- Guided, DFTPro-style method cards: Qualcomm NV (Diag direct write), Qualcomm QCN route, MediaTek NVRAM / Patch Cert, CPID Critical Data, and Legacy Root ADB
- Step cards with checkboxes and progress bar; each runnable step is wired to the real backup/Diag/QCN/NVRAM/QPST/verify actions
- Shared target IMEI + SIM slot (SIM1/SIM2/Both) state across the wizard and Repair tab

### Mode Guidance & Safety
- Every sensitive action shows a **step-by-step Mode Guide** before running:
  required mode (ADB+root / Fastboot / EDL 9008 / Diag+QFIL), live detection of
  ADB, Fastboot, Qualcomm 9008 and Diag COM ports, and root status
- Automatic mode switching (`adb reboot bootloader`, `adb reboot edl`) with device wait
- Destructive actions are gated: modemst erase requires a backup or explicit risk
  acknowledgement; QCN write requires model-match acknowledgement; FRP fastboot
  only touches the `frp` partition
- Long operations run in background threads; the UI and logs stay responsive

### Supported Brands
- Samsung, Xiaomi, Huawei, Oppo, Vivo, Realme, OnePlus, LG, Sony, Motorola

### Logging
- Every command is logged
- UTF-8 encoding support
- Log files saved to `imei_frp_tool.log`

## Requirements

- Python 3.8 or higher
- ADB Platform Tools
- (Optional) QPST Tools for Qualcomm devices

## Installation

### 1. Download the Project

```bash
git clone https://github.com/skizilisik/IMEI-FRP-Tool.git
cd IMEI-FRP-Tool
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. ADB Setup

Download and install ADB:
- [Android Platform Tools](https://developer.android.com/studio/releases/platform-tools)
- Make sure `adb devices` works after installation

### 4. Run the Program

**Option 1: EXE (Recommended)**
```
IMEI-FRP-Tool-Pro.exe
```

**Option 2: Python**
```bash
python imei_frp_tool.py
```

**Option 3: Windows Batch**
```bash
run.bat
```

## Usage

### Connect First

1. Open the **Connect** tab and click **Rescan**.
2. If the phone boots normally, follow **Enable USB Debugging** (or use **Wireless ADB** pairing on Android 11+).
3. If the phone is locked at setup/FRP, use the **FRP Unlock** tab; for hard-locked devices use the Recovery / Fastboot / EDL / BROM route buttons in Connect.
4. The status pill shows the detected mode: ADB, Fastboot, EDL 9008, Diag, Recovery or Unauthorized.

### IMEI Fix

1. **Device Tab**: Connect your device and select the connection mode
2. **IMEI Fix Tab**:
   - Read the current IMEI
   - Enter a new IMEI or generate a random one
   - Click the button for your device brand

### FRP Bypass

1. **FRP Unlock Tab**:
   - Check FRP status
   - Select the unlock method for your device brand
   - Start the process

### IMEI Repair

1. **IMEI Repair Tab**:
   - Click **Detect / Verify Device** to see codename, profile, chipset and SoC
   - Enter a new IMEI (or copy it from the IMEI Fix tab) and optionally select a QCN file
   - Click **ONE-CLICK IMEI REPAIR** to run the full flow
   - Use the tool buttons for individual steps (Diag mode, backup, restore, erase modemst, EDL + QCN, Network Fix, Charging Fix)

### Logging

All operations are logged to `imei_frp_tool.log`. You can view and export logs from the interface.

## Project Structure

```
IMEI-FRP-Tool/
├── imei_frp_tool.py      # Main application
├── requirements.txt       # Python dependencies
├── README.md             # This file
├── CHANGELOG.md          # Changelog
├── .gitignore            # Git ignore
├── run.bat               # Windows launcher
└── imei_frp_tool.log     # Log file (created at runtime)
```

## Classes

- `ADBHelper`: For ADB commands
- `FastbootHelper`: For Fastboot commands
- `IMEIManager`: For IMEI operations
- `FRPUnlocker`: For FRP unlock operations
- `RepairManager`: One-click IMEI repair (profiles, diag, backup/restore, QCN/EDL, network/charging fix)
- `IMEIFRPToolApp`: Main GUI application

## Download

- **Latest release (IMEI-FRP-Tool-Pro.exe)**: [Download](https://github.com/skizilisik/IMEI-FRP-Tool/releases/latest/download/IMEI-FRP-Tool-Pro.exe)
- **All releases**: [Releases](https://github.com/skizilisik/IMEI-FRP-Tool/releases)
- **Source Code**: [GitHub](https://github.com/skizilisik/IMEI-FRP-Tool)

> The tool automatically finds `adb`/`fastboot` on PATH, in `C:\platform-tools`,
> the Android SDK folder, or next to the executable. Install
> [Android Platform Tools](https://developer.android.com/tools/releases/platform-tools)
> if they are missing.

## License

This project is licensed under the MIT License.

## Contributing

1. Fork this project
2. Create a feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## Contact

- GitHub: [skizilisik](https://github.com/skizilisik)
- Project Link: [https://github.com/skizilisik/IMEI-FRP-Tool](https://github.com/skizilisik/IMEI-FRP-Tool)

## Disclaimer

This tool is for educational purposes only. The author is not responsible for any misuse or damage caused by this tool.
