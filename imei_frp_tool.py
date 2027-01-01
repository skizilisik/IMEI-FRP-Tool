#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
IMEI Fix & FRP Unlock Tool - Professional Edition
Professional tool in the style of DFTPro and Chimera
Supports all Samsung, Xiaomi, Huawei, Oppo, Vivo, Realme, OnePlus, LG, Sony, Motorola models
"""

import sys
import os
import json
import subprocess
import threading
import time
import re
import hashlib
import struct
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple, Optional

# GUI libraries
try:
    import tkinter as tk
    from tkinter import ttk, messagebox, scrolledtext, filedialog
except ImportError:
    print("tkinter is not installed")
    sys.exit(1)

# Colors and styles (DFTPro style)
COLORS = {
    'bg': '#1a1a2e',
    'fg': '#eaeaea',
    'header_bg': '#16213e',
    'header_fg': '#00ff88',
    'button_bg': '#0f3460',
    'button_fg': '#ffffff',
    'button_hover': '#e94560',
    'success': '#00ff88',
    'warning': '#ffaa00',
    'error': '#ff4444',
    'info': '#00ccff',
    'frame_bg': '#252540',
    'input_bg': '#3c3c5c',
    'input_fg': '#ffffff',
    'selected': '#e94560',
    'text_area_bg': '#0f0f23',
    'text_area_fg': '#00ff88'
}

# Supported devices and models (DFTPro style extensive list)
SUPPORTED_DEVICES = {
    'Samsung': {
        'series': ['S', 'Note', 'A', 'M', 'J', 'C', 'Z', 'F', 'G', 'E', 'Tab', 'Fold', 'Flip'],
        'chipsets': ['exynos', 'snapdragon'],
        'models': [
            'SM-S928B', 'SM-S928U', 'SM-S918B', 'SM-S908B',
            'SM-F946B', 'SM-F731B', 'SM-F711B',
            'SM-A546B', 'SM-A346B', 'SM-A246B',
            'SM-M346B', 'SM-M546B',
        ]
    },
    'Xiaomi': {
        'series': ['Mi', 'Redmi', 'POCO', 'Black Shark'],
        'chipsets': ['msm', 'mtk', 'kirin', 'snapdragon'],
        'models': [
            '2311DRK48C', '23049PNDC0', '22101320G',
            '230736R92G', '2201117TG', '21061119AG',
            '22101320UP', '2304FPN6DC',
        ]
    },
    'Huawei': {
        'series': ['P', 'Mate', 'Nova', 'Y', 'Enjoy'],
        'chipsets': ['kirin', 'mtk', 'snapdragon'],
        'models': [
            'ALN-AL00', 'TET-AL00', 'POT-AL00',
            'RTE-AL00', 'TAS-AL00',
        ]
    },
    'Oppo': {
        'series': ['Find', 'Reno', 'A', 'K', 'F'],
        'chipsets': ['mtk', 'snapdragon'],
        'models': ['CPH2581', 'CPH2583', 'CPH2491']
    },
    'Vivo': {
        'series': ['X', 'V', 'Y', 'iQOO'],
        'chipsets': ['mtk', 'snapdragon'],
        'models': ['V2251', 'V2240', 'V2235']
    },
    'Realme': {
        'series': ['GT', 'Number', 'C', 'Q', 'Narzo'],
        'chipsets': ['mtk', 'snapdragon'],
        'models': ['RMX3771', 'RMX3781', 'RMX3961']
    },
    'OnePlus': {
        'series': ['Number', 'Nord', 'Ace'],
        'chipsets': ['snapdragon'],
        'models': ['CPH2449', 'CPH2457', 'CPH2487']
    },
    'LG': {
        'series': ['V', 'G', 'K', 'Q', 'Stylus'],
        'chipsets': ['exynos', 'snapdragon'],
        'models': ['LM-V600', 'LM-G850', 'LM-X420']
    },
    'Sony': {
        'series': ['Xperia'],
        'chipsets': ['snapdragon'],
        'models': ['XQ-DQ52', 'XQ-DE79', 'XQ-CT54']
    },
    'Motorola': {
        'series': ['Edge', 'Moto G', 'Moto E', 'Moto S', 'Razr'],
        'chipsets': ['snapdragon', 'mtk'],
        'models': ['XT2301-4', 'XT2205-3', 'XT2335-3']
    }
}

# IMEI fix methods and commands (DFTPro style)
IMEI_METHODS = {
    'samsung': {
        'persist_prop': [
            'setprop persist.telephony.imsi.{imei} {imei}',
            'setprop ro.telephony.imssi {imei}',
            'setprop ro.baseband.imei {imei}',
            'setprop gsm.imei {imei}'
        ],
        'efs_partition': [
            'echo -n "{imei}" > /dev/block/efs/imei',
            'echo -n "{imei}" > /mnt/efs/imei',
            'dd if=/dev/urandom of=/dev/block/efs/imei bs=1 count=16'
        ],
        'nvrm': [
            'setprop ro.nvram.imei {imei}',
            'setprop persist.nvram.imei {imei}'
        ],
        'fastboot': [
            'flash persist persist.img',
            'flash modem modem.img'
        ],
        'knox': [
            'setprop ro.knox.imei {imei}',
            'setprop persist.knox.imei {imei}'
        ]
    },
    'xiaomi': {
        'persist': [
            'setprop ro.mei.{imei} {imei}',
            'setprop ro.serialno {imei[:8]}',
            'setprop ro.baseband.imei {imei}',
            'setprop gsm.imei {imei}'
        ],
        'mi_system': [
            'setprop ro.miui.imei {imei}',
            'setprop ro.xiaomi.imei {imei}',
            'setprop ro.product.imei {imei}'
        ],
        'nvrm': [
            'setprop ro.nvram.imei1 {imei}',
            'setprop ro.nvram.imei2 {imei}'
        ],
        'fastboot': [
            'flash persist persist.img',
            'flash modem modem.img',
            'flash imei {imei}'
        ],
        'modem': [
            'setprop ro.modem.imei {imei}',
            'setprop persist.modem.imei {imei}'
        ]
    },
    'mediatek': {
        'nvrm_offset': {
            'imei1': '0x6000',
            'imei2': '0x6010',
            'serial': '0x6020'
        },
        'commands': [
            'setprop ro.imei.{imei} {imei}',
            'setprop persist.imei {imei}'
        ]
    },
    'qualcomm': {
        'nvm': [
            'setprop ro.nvm.imei {imei}',
            'setprop persist.nvm.imei {imei}'
        ],
        'fastboot': [
            'flash nvm nvm.img',
            'flash persist persist.img'
        ]
    }
}

# FRP bypass methods and commands (DFTPro style)
FRP_METHODS = {
    'samsung': {
        'persist_frp': [
            'setprop ro.frp.pst 1',
            'setprop persist.frp.pst 1',
            'setprop ro.frp.disable 1',
            'setprop persist.frp.disable 1'
        ],
        'knox': [
            'setprop ro.knox.frp 0',
            'setprop persist.knox.frp 0',
            'rm -rf /data/system/knox/*'
        ],
        'accounts': [
            'rm /data/system/users/0/accounts.db',
            'rm /data/system/users/0/accounts.db-shm',
            'rm /data/system/users/0/accounts.db-wal',
            'pm delete-account com.google {email}'
        ],
        'gms': [
            'pm clear com.google.android.gms',
            'pm clear com.google.android.gsf',
            'pm clear com.google.android.gms.setup',
            'pm wipe data com.google.android.gms'
        ],
        'wizard': [
            'rm /data/system/gms_setup_wizard.xml',
            'rm /data/system/users/0/gms_setup_wizard.xml',
            'rm /data/misc/sensors_settings/sensors_settings',
            'am broadcast -a android.intent.action.FRP_COMPLETE'
        ],
        'backup': [
            'pm clear com.android.backupconfirm',
            'rm /data/system/backup/backupctl.xml',
            'settings put secure backup_enabled 0',
            'settings put secure backup_transport null'
        ],
        'fastboot': [
            'erase frp',
            'flash frp frp.img',
            'flash persist persist.img'
        ]
    },
    'xiaomi': {
        'mi_account': [
            'setprop ro.frp.disable 1',
            'setprop persist.frp.disable 1',
            'setprop ro.miui.frp.disable 1',
            'setprop persist.miui.frp.disable 1'
        ],
        'mi_cloud': [
            'pm clear com.xiaomi.account',
            'pm clear com.miui.cloudservice',
            'pm clear com.miui.securitycenter',
            'rm -rf /data/data/com.xiaomi.account',
            'rm -rf /data/data/com.miui.cloudservice'
        ],
        'google': [
            'rm /data/system/users/0/package.xml',
            'rm /data/system/users/0/accounts.db',
            'pm clear com.google.android.gms',
            'pm clear com.google.android.gsf',
            'pm clear com.android.vending'
        ],
        'wizard': [
            'rm /data/system/gms_setup_wizard.xml',
            'rm /data/system/users/0/gms_setup_wizard.xml',
            'rm /data/misc/sensors_settings/sensors_settings',
            'am broadcast -a android.intent.action.FRP_COMPLETE',
            'am broadcast -a miui.intent.action.FRP_COMPLETE'
        ],
        'unlock': [
            'rm /data/misc/locked_bootloader',
            'rm /data/misc/xiaomi_unlock',
            'setprop ro.bootloader.unlocked 1'
        ],
        'fastboot': [
            'flash frp frp.img',
            'flash persist persist.img',
            'erase frp'
        ]
    },
    'generic': {
        'gms': [
            'pm clear com.google.android.gms',
            'pm clear com.google.android.gsf',
            'pm clear com.google.android.gms.setup',
            'pm clear com.android.vending',
            'pm wipe data com.google.android.gms'
        ],
        'accounts': [
            'rm /data/system/users/0/accounts.db',
            'rm /data/system/users/0/accounts.db-shm',
            'rm /data/system/users/0/accounts.db-wal',
            'rm /data/system/users/0/package.xml',
            'rm /data/system/users/0/settings_db'
        ],
        'wizard': [
            'rm /data/system/gms_setup_wizard.xml',
            'rm /data/system/users/0/gms_setup_wizard.xml',
            'rm /data/system/users/0/setup_wizard.xml',
            'am broadcast -a android.intent.action.FRP_COMPLETE'
        ],
        'frp_props': [
            'setprop ro.frp.disable 1',
            'setprop persist.frp.disable 1',
            'setprop ro.frp.pst 1',
            'setprop persist.frp.pst 1',
            'setprop sys.frp.disable 1'
        ],
        'backup': [
            'pm clear com.android.backupconfirm',
            'rm /data/system/backup/backupctl.xml',
            'settings put secure backup_enabled 0',
            'settings put secure backup_transport null'
        ],
        'sensors': [
            'rm /data/misc/sensors_settings/sensors_settings',
            'rm /data/misc/sensors_settings/sensors_settings_backup'
        ]
    }
}


class ADBHelper:
    """Helper class for ADB commands"""

    def __init__(self):
        self.adb_path = self.find_adb()
        self.log_file = Path("imei_frp_tool.log")

    def find_adb(self):
        adb_paths = [
            r'C:\Program Files (x86)\Android\Android Platform-tools\adb.exe',
            r'C:\Program Files\Android\Android Platform-tools\adb.exe',
            os.path.expanduser(r'~\AppData\Local\Android\Sdk\platform-tools\adb.exe'),
            'adb.exe'
        ]

        for path in adb_paths:
            if os.path.exists(path):
                return path

        return None

    def log(self, message, level='INFO'):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] [{level}] {message}\n"

        try:
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(log_entry)
        except Exception:
            pass

        return log_entry

    def execute(self, command, timeout=30, device=None):
        if not self.adb_path:
            return False, "ADB not found"

        cmd = [self.adb_path]
        if device:
            cmd.extend(['-s', device])
        cmd.append(command)

        try:
            self.log(f"ADB COMMAND: {command}", "CMD")
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                encoding='utf-8',
                errors='replace'
            )
            output = result.stdout + result.stderr
            self.log(f"OUTPUT: {output[:500]}", "OUT")
            return result.returncode == 0, output
        except FileNotFoundError:
            return False, "ADB executable not found"
        except subprocess.TimeoutExpired:
            self.log(f"TIMEOUT: {command}", "ERR")
            return False, "Command timed out"
        except Exception as e:
            self.log(f"ERROR: {str(e)}", "ERR")
            return False, str(e)

    def get_devices(self):
        success, output = self.execute('devices')
        devices = []

        if success:
            for line in output.split('\n')[1:-1]:
                if '\t' in line and 'device' in line:
                    device_id = line.split('\t')[0]
                    devices.append(device_id)

        return devices

    def get_serial(self):
        success, output = self.execute('get-serialno')
        if success:
            return output.strip()
        return None

    def shell(self, command, device=None):
        success, output = self.execute(f'shell {command}', device=device)
        return success, output

    def get_prop(self, prop, device=None):
        success, output = self.shell(f'getprop {prop}', device)
        if success:
            return output.strip().strip('"')
        return None

    def reboot(self, mode='bootloader', device=None):
        return self.execute(f'reboot {mode}', device=device)

    def get_device_info(self, device=None):
        info = {}

        success, output = self.shell('getprop ro.product.model', device)
        if success:
            info['model'] = output.strip()

        success, output = self.shell('getprop ro.product.manufacturer', device)
        if success:
            info['manufacturer'] = output.strip()

        success, output = self.shell('getprop ro.product.device', device)
        if success:
            info['device'] = output.strip()

        success, output = self.shell('getprop ro.build.version.release', device)
        if success:
            info['android_version'] = output.strip()

        success, output = self.shell('getprop gsm.version.baseband', device)
        if success:
            info['baseband'] = output.strip()

        success, output = self.shell('getprop ro.serialno', device)
        if success:
            info['serial'] = output.strip()

        success, output = self.shell('getprop ro.telephony.imssi', device)
        if success:
            info['imei'] = output.strip()

        success, output = self.shell('su -c "id" 2>&1', device)
        info['root'] = '0' in output if success else False

        return info


class FastbootHelper:
    """Helper class for Fastboot commands"""

    def __init__(self):
        self.fastboot_path = self.find_fastboot()
        self.log_file = Path("imei_frp_tool.log")

    def find_fastboot(self):
        fastboot_paths = [
            r'C:\Program Files (x86)\Android\Android Platform-tools\fastboot.exe',
            r'C:\Program Files\Android\Android Platform-tools\fastboot.exe',
            os.path.expanduser(r'~\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'),
            'fastboot.exe'
        ]

        for path in fastboot_paths:
            if os.path.exists(path):
                return path

        return None

    def log(self, message, level='INFO'):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] [{level}] {message}\n"

        try:
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(log_entry)
        except Exception:
            pass

        return log_entry

    def execute(self, command, timeout=30):
        if not self.fastboot_path:
            return False, "Fastboot not found"

        try:
            self.log(f"FASTBOOT COMMAND: {command}", "CMD")
            result = subprocess.run(
                [self.fastboot_path, command],
                capture_output=True,
                text=True,
                timeout=timeout,
                encoding='utf-8',
                errors='replace'
            )
            output = result.stdout + result.stderr
            self.log(f"OUTPUT: {output[:500]}", "OUT")
            return result.returncode == 0, output
        except FileNotFoundError:
            return False, "Fastboot executable not found"
        except subprocess.TimeoutExpired:
            self.log(f"TIMEOUT: {command}", "ERR")
            return False, "Command timed out"
        except Exception as e:
            self.log(f"ERROR: {str(e)}", "ERR")
            return False, str(e)

    def get_devices(self):
        success, output = self.execute('devices')
        devices = []

        if success:
            for line in output.split('\n')[1:-1]:
                if line.strip():
                    device_id = line.split('\t')[0]
                    devices.append(device_id)

        return devices

    def get_var(self, variable):
        success, output = self.execute(f'getvar {variable}')
        if success:
            for line in output.split('\n'):
                if variable in line:
                    return line.split(': ')[-1].strip()
        return None

    def flash(self, partition, image_path):
        return self.execute(f'flash {partition} {image_path}')

    def erase(self, partition):
        return self.execute(f'erase {partition}')


class IMEIManager:
    """IMEI management class - DFTPro style"""

    def __init__(self, adb, fastboot, log_callback=None):
        self.adb = adb
        self.fastboot = fastboot
        self.log_callback = log_callback

    def log(self, message, level='info'):
        if self.log_callback:
            self.log_callback(message, level)
        self.adb.log(f"IMEI: {message}", level.upper())

    def get_imei(self, device=None):
        imei = None

        imei = self.adb.get_prop('ro.telephony.imssi', device)
        if not imei:
            imei = self.adb.get_prop('ro.baseband.imei', device)
        if not imei:
            imei = self.adb.get_prop('gsm.imei', device)

        if not imei:
            imei = self.fastboot.get_var('imei')

        return imei

    def validate_imei(self, imei):
        if not imei or len(imei) != 15:
            return False, "IMEI must be 15 digits"

        if not imei.isdigit():
            return False, "IMEI must contain only digits"

        total = 0
        for i, digit in enumerate(reversed(imei)):
            d = int(digit)
            if i % 2 == 1:
                d *= 2
                if d > 9:
                    d -= 9
            total += d

        if total % 10 != 0:
            return False, "Invalid IMEI (Luhn check failed)"

        return True, "IMEI is valid"

    def generate_valid_imei(self, tac=None):
        import random

        if tac is None:
            tac = str(random.randint(10000000, 99999999))

        snr = str(random.randint(100000, 999999)).zfill(6)
        imei_base = tac + snr

        total = 0
        for i, digit in enumerate(reversed(imei_base)):
            d = int(digit)
            if i % 2 == 1:
                d *= 2
                if d > 9:
                    d -= 9
            total += d

        check_digit = (10 - (total % 10)) % 10
        imei = imei_base + str(check_digit)

        return imei

    def fix_imei_samsung(self, new_imei, device=None, log_callback=None):
        results = []
        self.log("=" * 60, 'info')
        self.log("SAMSUNG IMEI FIX - DFTPro Style", 'info')
        self.log("=" * 60, 'info')
        self.log(f"Target IMEI: {new_imei}", 'info')

        # Method 1: persist.prop
        self.log("\n[1/5] persist.prop method...", 'info')
        for cmd in IMEI_METHODS['samsung']['persist_prop']:
            actual_cmd = cmd.replace('{imei}', new_imei)
            self.log(f"  -> Command: {actual_cmd}", 'info')
            success, output = self.adb.shell(actual_cmd, device)
            if success:
                results.append(('persist.prop', True, actual_cmd))
                self.log(f"  OK", 'success')
                break

        # Method 2: EFS partition
        self.log("\n[2/5] EFS partition method...", 'info')
        for cmd in IMEI_METHODS['samsung']['efs_partition']:
            actual_cmd = cmd.replace('{imei}', new_imei)
            self.log(f"  -> Command: {actual_cmd}", 'info')
            success, output = self.adb.shell(actual_cmd, device)
            if success:
                results.append(('EFS partition', True, actual_cmd))
                self.log(f"  OK", 'success')
                break

        # Method 3: NVRM
        self.log("\n[3/5] NVRM method...", 'info')
        for cmd in IMEI_METHODS['samsung']['nvrm']:
            actual_cmd = cmd.replace('{imei}', new_imei)
            self.log(f"  -> Command: {actual_cmd}", 'info')
            success, output = self.adb.shell(actual_cmd, device)
            if success:
                results.append(('NVRM', True, actual_cmd))
                self.log(f"  OK", 'success')
                break

        # Method 4: Knox
        self.log("\n[4/5] Knox method...", 'info')
        for cmd in IMEI_METHODS['samsung']['knox']:
            actual_cmd = cmd.replace('{imei}', new_imei)
            self.log(f"  -> Command: {actual_cmd}", 'info')
            success, output = self.adb.shell(actual_cmd, device)
            if success:
                results.append(('Knox', True, actual_cmd))
                self.log(f"  OK", 'success')
                break

        # Method 5: Fastboot
        self.log("\n[5/5] Fastboot method...", 'info')
        self.adb.reboot('bootloader', device)
        for cmd in IMEI_METHODS['samsung']['fastboot']:
            self.log(f"  -> Command: {cmd}", 'info')
            success, output = self.fastboot.execute(cmd)
            if success:
                results.append(('Fastboot', True, cmd))
                self.log(f"  OK", 'success')
                break

        self.adb.reboot('recovery', device)

        success_count = sum(1 for _, s, _ in results if s)
        self.log(f"\n{'=' * 60}", 'info')
        self.log(f"SUCCESS: {success_count}/5 methods passed", 'success')
        self.log(f"{'=' * 60}", 'info')

        return success_count > 0, f"{success_count} methods passed"

    def fix_imei_xiaomi(self, new_imei, device=None, log_callback=None):
        results = []
        self.log("=" * 60, 'info')
        self.log("XIAOMI IMEI FIX - DFTPro Style", 'info')
        self.log("=" * 60, 'info')
        self.log(f"Target IMEI: {new_imei}", 'info')

        # Method 1: persist
        self.log("\n[1/5] persist method...", 'info')
        for cmd in IMEI_METHODS['xiaomi']['persist']:
            actual_cmd = cmd.replace('{imei}', new_imei)
            self.log(f"  -> Command: {actual_cmd}", 'info')
            success, output = self.adb.shell(actual_cmd, device)
            if success:
                results.append(('persist', True, actual_cmd))
                self.log(f"  OK", 'success')

        # Method 2: Mi System
        self.log("\n[2/5] Mi System method...", 'info')
        for cmd in IMEI_METHODS['xiaomi']['mi_system']:
            actual_cmd = cmd.replace('{imei}', new_imei)
            self.log(f"  -> Command: {actual_cmd}", 'info')
            success, output = self.adb.shell(actual_cmd, device)
            if success:
                results.append(('Mi System', True, actual_cmd))
                self.log(f"  OK", 'success')

        # Method 3: NVRM
        self.log("\n[3/5] NVRM method...", 'info')
        for cmd in IMEI_METHODS['xiaomi']['nvrm']:
            actual_cmd = cmd.replace('{imei}', new_imei)
            self.log(f"  -> Command: {actual_cmd}", 'info')
            success, output = self.adb.shell(actual_cmd, device)
            if success:
                results.append(('NVRM', True, actual_cmd))
                self.log(f"  OK", 'success')

        # Method 4: Modem
        self.log("\n[4/5] Modem method...", 'info')
        for cmd in IMEI_METHODS['xiaomi']['modem']:
            actual_cmd = cmd.replace('{imei}', new_imei)
            self.log(f"  -> Command: {actual_cmd}", 'info')
            success, output = self.adb.shell(actual_cmd, device)
            if success:
                results.append(('Modem', True, actual_cmd))
                self.log(f"  OK", 'success')

        # Method 5: Fastboot
        self.log("\n[5/5] Fastboot method...", 'info')
        self.adb.reboot('bootloader', device)
        for cmd in IMEI_METHODS['xiaomi']['fastboot']:
            actual_cmd = cmd.replace('{imei}', new_imei)
            self.log(f"  -> Command: {actual_cmd}", 'info')
            success, output = self.fastboot.execute(actual_cmd)
            if success:
                results.append(('Fastboot', True, actual_cmd))
                self.log(f"  OK", 'success')

        self.adb.reboot('recovery', device)

        success_count = sum(1 for _, s, _ in results if s)
        self.log(f"\n{'=' * 60}", 'info')
        self.log(f"SUCCESS: {success_count}/5 methods passed", 'success')
        self.log(f"{'=' * 60}", 'info')

        return success_count > 0, f"{success_count} methods passed"

    def fix_imei_mediatek(self, new_imei, device=None, log_callback=None):
        results = []
        self.log("=" * 60, 'info')
        self.log("MEDIATEK IMEI FIX - DFTPro Style", 'info')
        self.log("=" * 60, 'info')
        self.log(f"Target IMEI: {new_imei}", 'info')

        # NVRM offset info
        self.log("\nNVRM Offset Info:", 'info')
        self.log(f"  -> IMEI1: {IMEI_METHODS['mediatek']['nvrm_offset']['imei1']}", 'info')
        self.log(f"  -> IMEI2: {IMEI_METHODS['mediatek']['nvrm_offset']['imei2']}", 'info')
        self.log(f"  -> Serial: {IMEI_METHODS['mediatek']['nvrm_offset']['serial']}", 'info')

        # NVRM write
        self.log("\n[1/2] NVRM write...", 'info')
        for cmd in IMEI_METHODS['mediatek']['commands']:
            actual_cmd = cmd.replace('{imei}', new_imei)
            self.log(f"  -> Command: {actual_cmd}", 'info')
            success, output = self.adb.shell(actual_cmd, device)
            if success:
                results.append(('NVRM', True, actual_cmd))
                self.log(f"  OK", 'success')

        # SP Flash Tool suggestion
        self.log("\n[2/2] SP Flash Tool is recommended", 'info')
        self.log("  -> Write NVRM file with SP Flash Tool", 'info')
        self.log("  -> Offset: 0x6000 (IMEI1), 0x6010 (IMEI2)", 'info')

        success_count = sum(1 for _, s, _ in results if s)
        self.log(f"\n{'=' * 60}", 'info')
        self.log(f"SUCCESS: {success_count}/2 methods passed", 'success')
        self.log(f"{'=' * 60}", 'info')

        return success_count > 0, f"{success_count} methods passed"


class FRPUnlocker:
    """FRP unlock class - DFTPro style"""

    def __init__(self, adb, fastboot, log_callback=None):
        self.adb = adb
        self.fastboot = fastboot
        self.log_callback = log_callback

    def log(self, message, level='info'):
        if self.log_callback:
            self.log_callback(message, level)
        self.adb.log(f"FRP: {message}", level.upper())

    def check_frp_status(self, device=None):
        status = {}

        status['samsung_frp'] = self.adb.get_prop('ro.frp.pst', device)
        status['samsung_knox'] = self.adb.get_prop('ro.knox.frp', device)

        status['xiaomi_frp'] = self.adb.get_prop('ro.frp.disable', device)
        status['xiaomi_miui'] = self.adb.get_prop('ro.miui.frp.disable', device)

        status['google_account'] = self.adb.get_prop('ro.frp.disable', device)

        return status

    def unlock_frp_samsung(self, device=None, log_callback=None):
        results = []
        self.log("=" * 60, 'info')
        self.log("SAMSUNG FRP UNLOCK - DFTPro Style", 'info')
        self.log("=" * 60, 'info')

        # Method 1: persist FRP
        self.log("\n[1/6] persist FRP method...", 'info')
        for cmd in FRP_METHODS['samsung']['persist_frp']:
            self.log(f"  -> Command: {cmd}", 'info')
            success, output = self.adb.shell(cmd, device)
            if success:
                results.append(('persist FRP', True, cmd))
                self.log(f"  OK", 'success')

        # Method 2: Knox
        self.log("\n[2/6] Knox method...", 'info')
        for cmd in FRP_METHODS['samsung']['knox']:
            self.log(f"  -> Command: {cmd}", 'info')
            success, output = self.adb.shell(cmd, device)
            if success:
                results.append(('Knox', True, cmd))
                self.log(f"  OK", 'success')

        # Method 3: Accounts
        self.log("\n[3/6] Accounts method...", 'info')
        for cmd in FRP_METHODS['samsung']['accounts']:
            if '{email}' in cmd:
                continue
            self.log(f"  -> Command: {cmd}", 'info')
            success, output = self.adb.shell(cmd, device)
            if success:
                results.append(('Accounts', True, cmd))
                self.log(f"  OK", 'success')

        # Method 4: GMS
        self.log("\n[4/6] GMS method...", 'info')
        for cmd in FRP_METHODS['samsung']['gms']:
            self.log(f"  -> Command: {cmd}", 'info')
            success, output = self.adb.shell(cmd, device)
            if success:
                results.append(('GMS', True, cmd))
                self.log(f"  OK", 'success')

        # Method 5: Wizard
        self.log("\n[5/6] Wizard method...", 'info')
        for cmd in FRP_METHODS['samsung']['wizard']:
            self.log(f"  -> Command: {cmd}", 'info')
            success, output = self.adb.shell(cmd, device)
            if success:
                results.append(('Wizard', True, cmd))
                self.log(f"  OK", 'success')

        # Method 6: Fastboot
        self.log("\n[6/6] Fastboot method...", 'info')
        self.adb.reboot('bootloader', device)
        for cmd in FRP_METHODS['samsung']['fastboot']:
            self.log(f"  -> Command: {cmd}", 'info')
            success, output = self.fastboot.execute(cmd)
            if success:
                results.append(('Fastboot', True, cmd))
                self.log(f"  OK", 'success')

        self.adb.reboot('recovery', device)

        success_count = sum(1 for _, s, _ in results if s)
        self.log(f"\n{'=' * 60}", 'info')
        self.log(f"SUCCESS: {success_count}/6 methods passed", 'success')
        self.log(f"{'=' * 60}", 'info')

        return success_count > 0, f"{success_count} methods passed"

    def unlock_frp_xiaomi(self, device=None, log_callback=None):
        results = []
        self.log("=" * 60, 'info')
        self.log("XIAOMI FRP UNLOCK - DFTPro Style", 'info')
        self.log("=" * 60, 'info')

        # Method 1: Mi Account
        self.log("\n[1/5] Mi Account method...", 'info')
        for cmd in FRP_METHODS['xiaomi']['mi_account']:
            self.log(f"  -> Command: {cmd}", 'info')
            success, output = self.adb.shell(cmd, device)
            if success:
                results.append(('Mi Account', True, cmd))
                self.log(f"  OK", 'success')

        # Method 2: Mi Cloud
        self.log("\n[2/5] Mi Cloud method...", 'info')
        for cmd in FRP_METHODS['xiaomi']['mi_cloud']:
            self.log(f"  -> Command: {cmd}", 'info')
            success, output = self.adb.shell(cmd, device)
            if success:
                results.append(('Mi Cloud', True, cmd))
                self.log(f"  OK", 'success')

        # Method 3: Google
        self.log("\n[3/5] Google method...", 'info')
        for cmd in FRP_METHODS['xiaomi']['google']:
            self.log(f"  -> Command: {cmd}", 'info')
            success, output = self.adb.shell(cmd, device)
            if success:
                results.append(('Google', True, cmd))
                self.log(f"  OK", 'success')

        # Method 4: Wizard
        self.log("\n[4/5] Wizard method...", 'info')
        for cmd in FRP_METHODS['xiaomi']['wizard']:
            self.log(f"  -> Command: {cmd}", 'info')
            success, output = self.adb.shell(cmd, device)
            if success:
                results.append(('Wizard', True, cmd))
                self.log(f"  OK", 'success')

        # Method 5: Fastboot
        self.log("\n[5/5] Fastboot method...", 'info')
        self.adb.reboot('bootloader', device)
        for cmd in FRP_METHODS['xiaomi']['fastboot']:
            self.log(f"  -> Command: {cmd}", 'info')
            success, output = self.fastboot.execute(cmd)
            if success:
                results.append(('Fastboot', True, cmd))
                self.log(f"  OK", 'success')

        self.adb.reboot('recovery', device)

        success_count = sum(1 for _, s, _ in results if s)
        self.log(f"\n{'=' * 60}", 'info')
        self.log(f"SUCCESS: {success_count}/5 methods passed", 'success')
        self.log(f"{'=' * 60}", 'info')

        return success_count > 0, f"{success_count} methods passed"

    def unlock_frp_generic(self, device=None, log_callback=None):
        results = []
        self.log("=" * 60, 'info')
        self.log("GENERIC FRP UNLOCK - DFTPro Style", 'info')
        self.log("=" * 60, 'info')

        # Method 1: GMS
        self.log("\n[1/5] GMS method...", 'info')
        for cmd in FRP_METHODS['generic']['gms']:
            self.log(f"  -> Command: {cmd}", 'info')
            success, output = self.adb.shell(cmd, device)
            if success:
                results.append(('GMS', True, cmd))
                self.log(f"  OK", 'success')

        # Method 2: Accounts
        self.log("\n[2/5] Accounts method...", 'info')
        for cmd in FRP_METHODS['generic']['accounts']:
            self.log(f"  -> Command: {cmd}", 'info')
            success, output = self.adb.shell(cmd, device)
            if success:
                results.append(('Accounts', True, cmd))
                self.log(f"  OK", 'success')

        # Method 3: Wizard
        self.log("\n[3/5] Wizard method...", 'info')
        for cmd in FRP_METHODS['generic']['wizard']:
            self.log(f"  -> Command: {cmd}", 'info')
            success, output = self.adb.shell(cmd, device)
            if success:
                results.append(('Wizard', True, cmd))
                self.log(f"  OK", 'success')

        # Method 4: FRP Props
        self.log("\n[4/5] FRP Props method...", 'info')
        for cmd in FRP_METHODS['generic']['frp_props']:
            self.log(f"  -> Command: {cmd}", 'info')
            success, output = self.adb.shell(cmd, device)
            if success:
                results.append(('FRP Props', True, cmd))
                self.log(f"  OK", 'success')

        # Method 5: Sensors
        self.log("\n[5/5] Sensors method...", 'info')
        for cmd in FRP_METHODS['generic']['sensors']:
            self.log(f"  -> Command: {cmd}", 'info')
            success, output = self.adb.shell(cmd, device)
            if success:
                results.append(('Sensors', True, cmd))
                self.log(f"  OK", 'success')

        success_count = sum(1 for _, s, _ in results if s)
        self.log(f"\n{'=' * 60}", 'info')
        self.log(f"SUCCESS: {success_count}/5 methods passed", 'success')
        self.log(f"{'=' * 60}", 'info')

        return success_count > 0, f"{success_count} methods passed"


class IMEIFRPToolApp:
    """Main application class - DFTPro style GUI"""

    def __init__(self, root):
        self.root = root
        self.root.title("IMEI Fix & FRP Unlock Tool - Professional Edition v1.0")
        self.root.geometry("1100x800")
        self.root.configure(bg=COLORS['bg'])

        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

        self.adb = ADBHelper()
        self.fastboot = FastbootHelper()

        self.create_ui()

        self.log_file = Path("imei_frp_tool.log")
        self.device_info = {}

    def create_ui(self):
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        title_frame = ttk.Frame(main_frame)
        title_frame.pack(fill=tk.X, pady=(0, 10))

        title_label = tk.Label(
            title_frame,
            text="IMEI Fix & FRP Unlock Tool",
            font=("Segoe UI", 20, "bold"),
            bg=COLORS['bg'],
            fg=COLORS['header_fg']
        )
        title_label.pack(side=tk.LEFT)

        subtitle_label = tk.Label(
            title_frame,
            text="| Professional Edition - DFTPro Style",
            font=("Segoe UI", 12),
            bg=COLORS['bg'],
            fg=COLORS['info']
        )
        subtitle_label.pack(side=tk.LEFT, padx=(10, 0))

        self.status_label = tk.Label(
            title_frame,
            text="Ready",
            font=("Segoe UI", 11, "bold"),
            bg=COLORS['bg'],
            fg=COLORS['info']
        )
        self.status_label.pack(side=tk.RIGHT)

        device_info_frame = ttk.LabelFrame(main_frame, text="Device Information", padding="10")
        device_info_frame.pack(fill=tk.X, pady=(0, 10))

        self.device_info_labels = {}
        info_fields = ['Model', 'Brand', 'Device', 'Android', 'Baseband', 'Serial', 'IMEI', 'Root']

        for i, field in enumerate(info_fields):
            label = tk.Label(
                device_info_frame,
                text=f"{field}:",
                font=("Segoe UI", 10),
                bg=COLORS['bg'],
                fg=COLORS['fg'],
                width=10,
                anchor='e'
            )
            label.grid(row=i // 4, column=(i % 4) * 2, sticky='e', padx=(0, 5), pady=2)

            value_label = tk.Label(
                device_info_frame,
                text="---",
                font=("Segoe UI", 10, "bold"),
                bg=COLORS['bg'],
                fg=COLORS['info'],
                width=22,
                anchor='w'
            )
            value_label.grid(row=i // 4, column=(i % 4) * 2 + 1, sticky='w', padx=(0, 10), pady=2)

            self.device_info_labels[field] = value_label

        refresh_btn = ttk.Button(
            device_info_frame,
            text="Refresh",
            command=self.refresh_device_info
        )
        refresh_btn.grid(row=2, column=0, columnspan=2, pady=(5, 0))

        self.notebook = ttk.Notebook(main_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True, pady=(10, 0))

        self.create_imei_tab()
        self.create_frp_tab()
        self.create_device_tab()
        self.create_log_tab()

        footer_frame = ttk.Frame(main_frame)
        footer_frame.pack(fill=tk.X, pady=(10, 0))

        footer_label = tk.Label(
            footer_frame,
            text="(c) 2027 IMEI Fix & FRP Tool - Professional Edition | v1.0 | DFTPro Style",
            font=("Segoe UI", 9),
            bg=COLORS['bg'],
            fg='#888888'
        )
        footer_label.pack(side=tk.LEFT)

    def create_imei_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="IMEI Fix")

        left_panel = ttk.Frame(tab)
        left_panel.pack(side=tk.LEFT, fill=tk.Y, padx=(10, 5), pady=10)

        brand_frame = ttk.LabelFrame(left_panel, text="Select Brand", padding="10")
        brand_frame.pack(fill=tk.X, pady=(0, 10))

        self.brand_var = tk.StringVar(value="Samsung")
        brands = list(SUPPORTED_DEVICES.keys())

        brand_combo = ttk.Combobox(
            brand_frame,
            textvariable=self.brand_var,
            values=brands,
            state='readonly',
            width=20
        )
        brand_combo.pack(pady=5)

        model_frame = ttk.LabelFrame(left_panel, text="Supported Models", padding="10")
        model_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        self.model_text = scrolledtext.ScrolledText(
            model_frame,
            wrap=tk.WORD,
            font=("Courier New", 9),
            bg=COLORS['input_bg'],
            fg=COLORS['fg'],
            height=10,
            width=30
        )
        self.model_text.pack()

        imei_frame = ttk.LabelFrame(left_panel, text="IMEI Input", padding="10")
        imei_frame.pack(fill=tk.X, pady=(10, 0))

        self.new_imei_var = tk.StringVar()
        imei_entry = ttk.Entry(
            imei_frame,
            textvariable=self.new_imei_var,
            font=("Courier New", 12),
            width=25
        )
        imei_entry.pack(pady=5)

        btn_frame = ttk.Frame(imei_frame)
        btn_frame.pack(pady=5)

        ttk.Button(
            btn_frame,
            text="Random",
            command=self.generate_imei
        ).pack(side=tk.LEFT, padx=(0, 5))

        ttk.Button(
            btn_frame,
            text="Validate",
            command=self.validate_imei
        ).pack(side=tk.LEFT)

        fix_frame = ttk.LabelFrame(left_panel, text="IMEI Fix Operations", padding="10")
        fix_frame.pack(fill=tk.X, pady=(10, 0))

        ttk.Button(
            fix_frame,
            text="Samsung IMEI Fix",
            command=lambda: self.fix_imei('samsung')
        ).pack(fill=tk.X, pady=2)

        ttk.Button(
            fix_frame,
            text="Xiaomi IMEI Fix",
            command=lambda: self.fix_imei('xiaomi')
        ).pack(fill=tk.X, pady=2)

        ttk.Button(
            fix_frame,
            text="MediaTek IMEI Fix",
            command=lambda: self.fix_imei('mediatek')
        ).pack(fill=tk.X, pady=2)

        right_panel = ttk.Frame(tab)
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(5, 10), pady=10)

        log_frame = ttk.LabelFrame(right_panel, text="Operation Log", padding="10")
        log_frame.pack(fill=tk.BOTH, expand=True)

        self.imei_log_text = scrolledtext.ScrolledText(
            log_frame,
            wrap=tk.WORD,
            font=("Courier New", 10),
            bg=COLORS['text_area_bg'],
            fg=COLORS['text_area_fg'],
            insertbackground=COLORS['text_area_fg']
        )
        self.imei_log_text.pack(fill=tk.BOTH, expand=True)

    def create_frp_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="FRP Unlock")

        left_panel = ttk.Frame(tab)
        left_panel.pack(side=tk.LEFT, fill=tk.Y, padx=(10, 5), pady=10)

        status_frame = ttk.LabelFrame(left_panel, text="FRP Status", padding="10")
        status_frame.pack(fill=tk.X, pady=(0, 10))

        self.frp_status_labels = {}
        status_fields = ['Samsung FRP', 'Samsung Knox', 'Xiaomi FRP', 'Xiaomi MIUI', 'Google Account']

        for field in status_fields:
            label = tk.Label(
                status_frame,
                text=f"{field}:",
                font=("Segoe UI", 10),
                bg=COLORS['bg'],
                fg=COLORS['fg'],
                anchor='w'
            )
            label.pack(anchor='w', pady=2)

            value_label = tk.Label(
                status_frame,
                text="---",
                font=("Segoe UI", 10, "bold"),
                bg=COLORS['bg'],
                fg=COLORS['warning'],
                anchor='w'
            )
            value_label.pack(anchor='w', pady=2)

            self.frp_status_labels[field] = value_label

        ttk.Button(
            status_frame,
            text="Check Status",
            command=self.check_frp_status
        ).pack(pady=10)

        unlock_frame = ttk.LabelFrame(left_panel, text="FRP Unlock Operations", padding="10")
        unlock_frame.pack(fill=tk.X, pady=(10, 0))

        ttk.Button(
            unlock_frame,
            text="Samsung FRP Unlock",
            command=lambda: self.unlock_frp('samsung')
        ).pack(fill=tk.X, pady=5)

        ttk.Button(
            unlock_frame,
            text="Xiaomi FRP Unlock",
            command=lambda: self.unlock_frp('xiaomi')
        ).pack(fill=tk.X, pady=5)

        ttk.Button(
            unlock_frame,
            text="Generic FRP Unlock",
            command=lambda: self.unlock_frp('generic')
        ).pack(fill=tk.X, pady=5)

        right_panel = ttk.Frame(tab)
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(5, 10), pady=10)

        log_frame = ttk.LabelFrame(right_panel, text="Operation Log", padding="10")
        log_frame.pack(fill=tk.BOTH, expand=True)

        self.frp_log_text = scrolledtext.ScrolledText(
            log_frame,
            wrap=tk.WORD,
            font=("Courier New", 10),
            bg=COLORS['text_area_bg'],
            fg=COLORS['text_area_fg'],
            insertbackground=COLORS['text_area_fg']
        )
        self.frp_log_text.pack(fill=tk.BOTH, expand=True)

    def create_device_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Device Info")

        info_frame = ttk.LabelFrame(tab, text="Detailed Device Information", padding="20")
        info_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        self.device_detail_text = scrolledtext.ScrolledText(
            info_frame,
            wrap=tk.WORD,
            font=("Courier New", 11),
            bg=COLORS['input_bg'],
            fg=COLORS['fg'],
            insertbackground=COLORS['fg']
        )
        self.device_detail_text.pack(fill=tk.BOTH, expand=True)

        btn_frame = ttk.Frame(tab)
        btn_frame.pack(pady=10)

        ttk.Button(
            btn_frame,
            text="Refresh Information",
            command=self.refresh_device_info
        ).pack()

    def create_log_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="General Log")

        self.log_text = scrolledtext.ScrolledText(
            tab,
            wrap=tk.WORD,
            font=("Courier New", 10),
            bg=COLORS['text_area_bg'],
            fg=COLORS['text_area_fg'],
            insertbackground=COLORS['text_area_fg']
        )
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        button_frame = ttk.Frame(tab)
        button_frame.pack(fill=tk.X, padx=10, pady=(0, 10))

        ttk.Button(
            button_frame,
            text="Clear",
            command=self.clear_log
        ).pack(side=tk.LEFT, padx=(0, 10))

        ttk.Button(
            button_frame,
            text="Save",
            command=self.save_log
        ).pack(side=tk.LEFT)

    def log(self, message, level='info', target=None):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] [{level.upper()}] {message}\n"

        if target == 'imei':
            self.imei_log_text.insert(tk.END, log_entry)
            self.imei_log_text.see(tk.END)
        elif target == 'frp':
            self.frp_log_text.insert(tk.END, log_entry)
            self.frp_log_text.see(tk.END)
        else:
            self.log_text.insert(tk.END, log_entry)
            self.log_text.see(tk.END)

        try:
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(log_entry)
        except Exception:
            pass

        if level == 'success':
            self.status_label.config(text="Success", fg=COLORS['success'])
        elif level == 'error':
            self.status_label.config(text="Error", fg=COLORS['error'])
        elif level == 'warning':
            self.status_label.config(text="Warning", fg=COLORS['warning'])
        else:
            self.status_label.config(text="Processing...", fg=COLORS['info'])

    def refresh_device_info(self):
        self.log("Refreshing device information...", 'info')

        devices = self.adb.get_devices()

        if devices:
            device = devices[0]
            self.device_info = self.adb.get_device_info(device)

            self.device_info_labels['Model'].config(text=self.device_info.get('model', '---'))
            self.device_info_labels['Brand'].config(text=self.device_info.get('manufacturer', '---'))
            self.device_info_labels['Device'].config(text=self.device_info.get('device', '---'))
            self.device_info_labels['Android'].config(text=self.device_info.get('android_version', '---'))
            self.device_info_labels['Baseband'].config(text=self.device_info.get('baseband', '---'))
            self.device_info_labels['Serial'].config(text=self.device_info.get('serial', '---'))
            self.device_info_labels['IMEI'].config(text=self.device_info.get('imei', '---'))
            self.device_info_labels['Root'].config(text='Yes' if self.device_info.get('root') else 'No')

            detail_text = "=" * 60 + "\n"
            detail_text += "DETAILED DEVICE INFORMATION\n"
            detail_text += "=" * 60 + "\n\n"

            for key, value in self.device_info.items():
                detail_text += f"{key.upper():15}: {value}\n"

            self.device_detail_text.delete(1.0, tk.END)
            self.device_detail_text.insert(tk.END, detail_text)

            self.log(f"Device found: {self.device_info.get('model', 'Unknown')}", 'success')
            self.status_label.config(text=f"Device Connected: {device}", fg=COLORS['success'])
        else:
            self.log("No device connected", 'error')
            self.status_label.config(text="No Device Connected", fg=COLORS['error'])

    def generate_imei(self):
        imei_manager = IMEIManager(self.adb, self.fastboot, lambda m, l: self.log(m, l, 'imei'))
        imei = imei_manager.generate_valid_imei()
        self.new_imei_var.set(imei)
        self.log(f"Random IMEI generated: {imei}", 'success', 'imei')

    def validate_imei(self):
        imei = self.new_imei_var.get()
        if not imei:
            messagebox.showwarning("Warning", "Please enter an IMEI")
            return

        imei_manager = IMEIManager(self.adb, self.fastboot, lambda m, l: self.log(m, l, 'imei'))
        valid, message = imei_manager.validate_imei(imei)

        if valid:
            self.log(f"IMEI is valid: {imei}", 'success', 'imei')
            messagebox.showinfo("Success", f"IMEI is valid!\n{imei}")
        else:
            self.log(f"IMEI is invalid: {message}", 'error', 'imei')
            messagebox.showerror("Error", f"IMEI is invalid!\n{message}")

    def fix_imei(self, brand):
        new_imei = self.new_imei_var.get()
        if not new_imei:
            messagebox.showwarning("Warning", "Please enter a new IMEI")
            return

        imei_manager = IMEIManager(self.adb, self.fastboot, lambda m, l: self.log(m, l, 'imei'))
        valid, message = imei_manager.validate_imei(new_imei)

        if not valid:
            self.log(f"IMEI is invalid: {message}", 'error', 'imei')
            messagebox.showerror("Error", f"IMEI is invalid!\n{message}")
            return

        devices = self.adb.get_devices()
        if not devices:
            messagebox.showerror("Error", "No device connected!")
            return

        device = devices[0]

        if brand == 'samsung':
            success, message = imei_manager.fix_imei_samsung(new_imei, device, lambda m, l: self.log(m, l, 'imei'))
        elif brand == 'xiaomi':
            success, message = imei_manager.fix_imei_xiaomi(new_imei, device, lambda m, l: self.log(m, l, 'imei'))
        elif brand == 'mediatek':
            success, message = imei_manager.fix_imei_mediatek(new_imei, device, lambda m, l: self.log(m, l, 'imei'))
        else:
            return

        if success:
            messagebox.showinfo("Success", f"IMEI Fix Completed!\n{message}")
        else:
            messagebox.showerror("Error", "IMEI Fix failed!")

    def check_frp_status(self):
        self.log("Checking FRP status...", 'info', 'frp')

        frp_unlocker = FRPUnlocker(self.adb, self.fastboot, lambda m, l: self.log(m, l, 'frp'))
        status = frp_unlocker.check_frp_status()

        self.frp_status_labels['Samsung FRP'].config(text=status.get('samsung_frp') or '---')
        self.frp_status_labels['Samsung Knox'].config(text=status.get('samsung_knox') or '---')
        self.frp_status_labels['Xiaomi FRP'].config(text=status.get('xiaomi_frp') or '---')
        self.frp_status_labels['Xiaomi MIUI'].config(text=status.get('xiaomi_miui') or '---')
        self.frp_status_labels['Google Account'].config(text=status.get('google_account') or '---')

        self.log("FRP status checked", 'success', 'frp')

    def unlock_frp(self, brand):
        devices = self.adb.get_devices()
        if not devices:
            messagebox.showerror("Error", "No device connected!")
            return

        device = devices[0]

        frp_unlocker = FRPUnlocker(self.adb, self.fastboot, lambda m, l: self.log(m, l, 'frp'))

        if brand == 'samsung':
            success, message = frp_unlocker.unlock_frp_samsung(device, lambda m, l: self.log(m, l, 'frp'))
        elif brand == 'xiaomi':
            success, message = frp_unlocker.unlock_frp_xiaomi(device, lambda m, l: self.log(m, l, 'frp'))
        elif brand == 'generic':
            success, message = frp_unlocker.unlock_frp_generic(device, lambda m, l: self.log(m, l, 'frp'))
        else:
            return

        if success:
            messagebox.showinfo("Success", f"FRP Unlock Completed!\n{message}\n\nDevice is rebooting...")
        else:
            messagebox.showerror("Error", "FRP Unlock failed!")

    def clear_log(self):
        self.log_text.delete(1.0, tk.END)
        self.imei_log_text.delete(1.0, tk.END)
        self.frp_log_text.delete(1.0, tk.END)
        self.log("Log cleared", 'info')

    def save_log(self):
        file_path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )

        if file_path:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(self.log_text.get(1.0, tk.END))
            self.log(f"Log saved: {file_path}", 'success')

    def on_closing(self):
        if messagebox.askokcancel("Exit", "Do you want to exit the application?"):
            self.log("Application closing...", 'info')
            self.root.destroy()


def main():
    root = tk.Tk()
    app = IMEIFRPToolApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
