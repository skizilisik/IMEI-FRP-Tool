# Changelog

All notable changes to this project are documented in this file.

## [1.4.2] - 2027-01-02

### FRP Remove Wizard + real Screen-Lock actions
- New 4uKey-style **FRP Remove Wizard** (big button on the FRP tab and Home FRP card): auto-detects ADB / Fastboot / unauthorized / none, shows the device security state, and offers one recommended action plus all methods.
- Every wizard button runs a real handler (verified by an 84-command static audit — no dead buttons).
- Added a **Screen Lock (PIN/Pattern/Password)** section:
  - **Clear via ADB** — real root/old-Android flow: backs up then removes `gesture.key`, `password.key`, `locksettings.db*`, verifies, offers reboot; refuses honestly without root and offers Recovery reboot.
  - **Google Find My Device** and **Samsung Find / Find My Mobile** — official remote lock/erase/unlock pages for non-rooted modern phones.
- Honest scope: a non-rooted, fully encrypted modern phone's screen credential or a post-reset FRP lock cannot be removed by generic ADB; the wizard routes to the only working paths (authorized account, official remote service, unlocked-bootloader fastboot erase, or model-specific service/exploit).

## [1.4.1] - 2027-01-02

### UI polish & Simplified Tucana flow
- Notebook tabs restyled as flat, equal-aligned segmented pills: removed the clam gray borders and the selected-tab vertical offset; the active tab is now a solid blue pill so it reads clearly as the selected/raised tab.
- Repair tab opens with a single **🚀 ONE-CLICK Quick Repair** box (mode + current IMEI, new IMEI entry, progress and status). The previous dense Tucana manual controls are collapsed under **▸ Advanced manual steps**.
- Quick Repair orchestrates: device/profile check → critical EFS/NV backup → QCN patch (SIM2 layout) → Diag enable → QPST restore when available, with explicit confirmation for the destructive stages.
- EN/TR switch moved to the top header.
- Expanded Turkish coverage across Home cards, Repair tools, FRP panel and all IMEI Wizard method/step titles (250+ translation keys); newly rendered Wizard content is translated automatically.

### Samsung Exynos
- `samsung_exynos` profile (`efs`, `cpefs`, `sec_efs`) + EFS Backup/Restore actions and a dedicated Wizard method (continued from 1.3.2).

## [1.4.0] - 2027-01-02

### New simplified Home / Flow hub
- App now opens on a clean **Home** screen: live device strip (model/codename/SoC/IMEI), a **Quick IMEI** field, and three large flow cards — **IMEI Repair**, **FRP Unlock**, **Backup & Partitions**.
- Cards navigate to the right tool and preselect the chipset-recommended IMEI Wizard method (Qualcomm NV/QCN, MediaTek NVRAM, Samsung Exynos EFS).
- Quick IMEI syncs into both the IMEI Fix and Repair/Wizard fields.
- Tab navigation is now language-independent (EN/TR tab-name aliases).

## [1.3.2] - 2027-01-02

### UX / Interaction
- **Reworked scrolling**: replaced per-widget mouse-wheel bindings (which missed dynamically created cards and caused stuck/jumpy scrolling) with one global wheel dispatcher that routes to the scroll column under the cursor; Text/log areas keep native scrolling.
- **Middle-mouse drag panning** inside scroll columns.
- Language switch (EN/TR) moved from the footer to the top header for visibility.

### Samsung Exynos support
- New `samsung_exynos` device profile (`efs`, `cpefs`, `sec_efs`) with Exynos/Universal SoC auto-detection (verified against `essi / exynos9825`).
- Dedicated **Samsung Exynos EFS Backup / Restore** one-click actions (timestamped `.img` set + manifest) and a new **Samsung Exynos · EFS** method in the IMEI Wizard with root/TWRP prerequisites and honest Knox limitations.
- Exynos Samsung phones have no QCN/modemst; the supported free route is restoring the same-device EFS.

## [1.3.1] - 2027-01-02

### Fixes
- **Partition sizes now correct on Samsung/new kernels**: `/sys/class/block/<dev>/size` is
  SELinux-denied on some devices (showed `0 B`). Sizes now fall back to world-readable
  `/proc/partitions` (1K blocks) and then a batched `blockdev --getsize64` (root/TWRP).
  Verified live on SM-S942B: all 41 partitions show real sizes (e.g. `efs` = 20 MiB).
- **FRP tab rebuilt as a real security-state panel**: one read runs a combined diagnostic
  (`ro.frp.pst`, OEM unlock, flash lock, verified boot, `device_provisioned`,
  `user_setup_complete`, Knox/TIMA, FRP partition node, Google account references) and shows a
  color banner (setup/FRP screen · flag ON · none) with contextual notes.
- FRP actions reorganized DFTPro-style by connection mode: ADB cleanup → Fastboot erase →
  Samsung Download/Odin guide → EDL 9008 guide, with honest limitations for locked modern devices.

### New
- **IMEI Wizard tab (interactive)**: 5 guided methods — Qualcomm NV (Diag), Qualcomm QCN route,
  MediaTek NVRAM/Patch Cert, CPID Critical Data, Legacy Root ADB — each with step cards,
  per-step done checkboxes + progress bar, shared target IMEI/Slot fields and working action
  buttons wired to the real engine (detect, Diag NV read/write, QCN backup/edit, critical
  backup, Zero NV, QPST restore, NVRAM zip, verify).
- Notebook tabs restyled as compact segmented pills so 8 tabs fit smaller widths.

## [1.3.0] - 2027-01-02

### Partition Manager (new tab)
- Live partition table over **ADB/TWRP**: enumerates `/dev/block/by-name` with resolved block path and real byte size (sysfs, no root needed for listing)
- Live partition table over **Fastboot**: parses `getvar all` (`partition-type` / `partition-size`)
- **Read / Backup** any partition to a timestamped `.img` (root/TWRP `dd` + pull)
- **Write Image…** pushes and `dd`-writes a raw image to the selected partition (or `fastboot flash` in bootloader mode)
- **Erase** via `blkdiscard` with zero-fill fallback (or `fastboot erase`), behind double confirmation
- **Brick protection**: boot-chain / security / GPT areas (`xbl*`, `abl`, `tz`, `hyp`, `rpm`, `sbl*`, `devcfg`, `keymaster*`, `cmnlib*`, `preloader`, `pgpt/sgpt`, `lk*`, `frp`, ...) are blocked from Write/Erase in the UI; Read stays available
- Partition-specific color log; selection detail shows name, size and path

### Maintenance
- Restored the full source tree after a local editor/session reverted `imei_frp_tool.py`; GitHub `main` remains the authoritative copy

## [1.2.0] - 2027-01-01

### Language
- **TR / EN language switch** in the footer; preference saved to `config.json`
- Full Turkish translation of menus, tabs, cards, buttons and labels (`lang_tr.py`)
- English remains the default; technical log output stays command-oriented

### QCN Engine (built-in — no external QCN editor needed)
- **OLE/QPST QCN parser** (`olefile`): reads `NV_ITEM_ARRAY`,
  `NV_ITEM_ARRAY_SIM_1`, `NV_ITEM_ARRAY_SIM_2` streams and 136-byte NV550 records
- **Byte-for-byte verified against the reference tool** (`msy.qcn_tarihsiz.exe`
  "new generation option 1"): patched Tucana QCN outputs match the known-good
  MD5 hashes `234297B5DD5F3CFD148E84DF498A12B7` and
  `C5FE2F4E7738CDAEE8A332E2566AB866`
- QCN Inspector shows every IMEI with its NV stream (main / SIM_1 / SIM_2) and offset
- IMEI patcher writes the 128-byte NV550 payload and, for the verified Tucana
  flow, blanks the main SIM1 record (`88 00 00 00` + zeros) so the IMEI is active
  on physical SIM slot 2
- **Single / Dual IMEI slot options**: target Both slots, SIM1 only (context 0 /
  main array) or SIM2 only (context 1 / SIM_1 array); optional IMEI2 with
  serial+1 checksum helper
- Original QCN is never modified; a new patched copy is always created and re-scanned

### Direct Diag NV IMEI Write (no QPST required for NV550)
- New `DiagNV` class speaks the Qualcomm **HDLC + CRC-16/X-25** Diag protocol
  directly over the Diag COM port (CRC known-answer `0x906E`, framing round-trip tested)
- NV550 read/write packets match the documented bytes:
  `4B 30 01/02 00 26 02 <context> <9-byte IMEI>`
- Optional **SPC unlock** (`000000`) and read-back verification
- Detects `0x42` security-mode refusal and explains OEM/modem NV write locks
- Buttons: **Diag Read IMEI (NV550)** and **Direct Diag Write (no QPST)**

### Tucana (Mi Note 10) Verified Flow
- New Repair-tab card reproducing the exact local 14-step workflow:
  temporary TWRP boot → Format Data → Magisk 25 root → Diag → QCN backup →
  built-in QCN patch → Zero NV → Diag → QPST restore → IMEI verify
- Auto-detects local assets under `D:\MiNote10` (TWRP image, Magisk zip, base QCN files)
- **Zero NV** via root/TWRP `dd if=/dev/zero of=.../modemst1|modemst2|fsg|fsc`
- **QPST COM automation** built in (32-bit PowerShell agent,
  `QPSTAtmnServer.Application` BackupNV/RestoreNV) with QFIL/QPST manual fallback
- Multi-configuration Diag enable (`diag,adb`, `diag,serial_smd,...`,
  `diag,serial_cdev,...`) with Diag COM-port wait
- Full 14-step in-app guide with warnings and acknowledgement gate

### Research Notes (QPST/QFIL necessity)
- A single IMEI NV550 change can be done over Diag without QPST on permissive firmware
- Full QCN backup/restore and EDL/Sahara/Firehose remain Qualcomm-proprietary paths;
  the app drives QPST when installed and otherwise guides QFIL/EDL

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
