# Changelog

All notable changes to this project are documented in this file.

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
