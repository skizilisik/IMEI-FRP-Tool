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
import queue
import shutil
import subprocess
import threading
import time
import re
import hashlib
import struct
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple, Optional


if getattr(sys, 'frozen', False):
    APP_DIR = Path(sys.executable).resolve().parent
else:
    APP_DIR = Path(__file__).resolve().parent


def split_cmdline(command):
    """Split a local command string into argv tokens.

    Quote aware (double quotes group tokens); backslashes are treated as
    literal characters so Windows paths such as C:\\Users stay intact.
    """
    tokens = []
    buf = []
    in_quotes = False
    for ch in command:
        if ch == '"':
            in_quotes = not in_quotes
            continue
        if ch.isspace() and not in_quotes:
            if buf:
                tokens.append(''.join(buf))
                buf = []
        else:
            buf.append(ch)
    if buf:
        tokens.append(''.join(buf))
    return tokens

# GUI libraries
try:
    import tkinter as tk
    from tkinter import ttk, messagebox, scrolledtext, filedialog
except ImportError:
    print("tkinter is not installed")
    sys.exit(1)

# Colors and styles (modern light card theme)
COLORS = {
    'bg': '#eef2f7',
    'fg': '#1e293b',
    'header_bg': '#ffffff',
    'header_fg': '#0f172a',
    'button_bg': '#2563eb',
    'button_fg': '#ffffff',
    'button_hover': '#1d4ed8',
    'success': '#15803d',
    'warning': '#b45309',
    'error': '#dc2626',
    'info': '#1d4ed8',
    'frame_bg': '#ffffff',
    'input_bg': '#ffffff',
    'input_fg': '#0f172a',
    'selected': '#2563eb',
    'text_area_bg': '#f8fafc',
    'text_area_fg': '#334155',
    'card': '#ffffff',
    'card_alt': '#f1f5f9',
    'border': '#e2e8f0',
    'border_strong': '#cbd5e1',
    'accent': '#2563eb',
    'accent_hover': '#1d4ed8',
    'accent_soft': '#dbeafe',
    'success_btn': '#16a34a',
    'success_hover': '#15803d',
    'success_soft': '#dcfce7',
    'danger_soft': '#fee2e2',
    'warning_soft': '#fef3c7',
    'muted': '#64748b'
}


def make_scroll_column(parent, width=330):
    """Create a vertically scrollable control column.

    Returns (outer_frame, inner_frame, canvas). Pack/grid the outer frame,
    and put all controls inside the inner frame.
    """
    outer = ttk.Frame(parent, style='Column.TFrame')

    canvas = tk.Canvas(
        outer,
        width=width,
        highlightthickness=0,
        bd=0,
        bg=COLORS['bg'],
        takefocus=0
    )
    scrollbar = ttk.Scrollbar(
        outer,
        orient='vertical',
        command=canvas.yview,
        style='Dark.Vertical.TScrollbar'
    )
    canvas.configure(yscrollcommand=scrollbar.set)

    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    inner = ttk.Frame(canvas, style='Column.TFrame')
    window_id = canvas.create_window((0, 0), window=inner, anchor='nw')

    def _on_inner_configure(_event):
        canvas.configure(scrollregion=canvas.bbox('all'))

    def _on_canvas_configure(event):
        canvas.itemconfigure(window_id, width=event.width)

    inner.bind('<Configure>', _on_inner_configure)
    canvas.bind('<Configure>', _on_canvas_configure)

    return outer, inner, canvas


def bind_column_wheel(outer, canvas):
    """Bind mouse-wheel scrolling to every widget inside a scroll column.

    Text widgets keep their own native scrolling.
    """
    def _all_children(widget):
        result = []
        for child in widget.winfo_children():
            result.append(child)
            result.extend(_all_children(child))
        return result

    def _on_wheel(event):
        widget = event.widget
        if isinstance(widget, tk.Text):
            return  # let the text area scroll itself
        if isinstance(widget, ttk.Combobox):
            return
        try:
            canvas.yview_scroll(int(-event.delta / 120), 'units')
        except Exception:
            pass

    for widget in [outer] + _all_children(outer):
        widget.bind('<MouseWheel>', _on_wheel)


def setup_modern_style(root):
    """Apply a modern light card-based ttk theme."""
    style = ttk.Style(root)
    try:
        style.theme_use('clam')
    except Exception:
        pass

    c = COLORS

    style.configure('.', background=c['bg'], foreground=c['fg'],
                    font=('Segoe UI', 10))
    style.configure('TFrame', background=c['bg'])
    style.configure('Column.TFrame', background=c['bg'])
    style.configure('Card.TFrame', background=c['card'])

    style.configure('TLabel', background=c['bg'], foreground=c['fg'])
    style.configure('Card.TLabel', background=c['card'], foreground=c['fg'])
    style.configure('Muted.TLabel', background=c['card'], foreground=c['muted'],
                    font=('Segoe UI', 9))
    style.configure('MutedBg.TLabel', background=c['bg'], foreground=c['muted'],
                    font=('Segoe UI', 9))

    # Labelframe cards
    style.configure('TLabelframe', background=c['card'],
                    bordercolor=c['border'], relief='solid', borderwidth=1)
    style.configure('TLabelframe.Label', background=c['card'],
                    foreground=c['header_fg'],
                    font=('Segoe UI', 10, 'bold'))

    # ---- Buttons ----
    style.configure('TButton',
                    background='#ffffff', foreground='#1e293b',
                    bordercolor=c['border_strong'], focusthickness=0,
                    padding=(12, 7), font=('Segoe UI', 9, 'bold'),
                    relief='flat', borderwidth=1)
    style.map('TButton',
              background=[('active', '#f1f5f9'), ('pressed', '#e2e8f0')],
              bordercolor=[('active', c['accent'])])

    style.configure('Primary.TButton',
                    background=c['accent'], foreground='#ffffff',
                    bordercolor=c['accent'], focusthickness=0,
                    padding=(16, 9), font=('Segoe UI', 10, 'bold'),
                    relief='flat')
    style.map('Primary.TButton',
              background=[('active', c['accent_hover']),
                          ('pressed', '#1e40af')])

    style.configure('Success.TButton',
                    background=c['success_btn'], foreground='#ffffff',
                    bordercolor=c['success_btn'], focusthickness=0,
                    padding=(16, 10), font=('Segoe UI', 11, 'bold'),
                    relief='flat')
    style.map('Success.TButton',
              background=[('active', c['success_hover']),
                          ('pressed', '#166534')])

    style.configure('Danger.TButton',
                    background='#fef2f2', foreground=c['error'],
                    bordercolor='#fecaca', focusthickness=0,
                    padding=(12, 7), font=('Segoe UI', 9, 'bold'),
                    relief='flat')
    style.map('Danger.TButton',
              background=[('active', '#fee2e2'), ('pressed', '#fecaca')])

    style.configure('Small.TButton', padding=(8, 4),
                    font=('Segoe UI', 8, 'bold'))

    # ---- Notebook tabs (modern segmented look) ----
    style.configure('TNotebook', background=c['bg'], borderwidth=0,
                    tabmargins=(8, 10, 8, 0))
    style.configure('TNotebook.Tab',
                    background='#e2e8f0', foreground='#64748b',
                    padding=(24, 11), font=('Segoe UI', 10, 'bold'),
                    borderwidth=0)
    style.map('TNotebook.Tab',
              background=[('selected', '#ffffff'), ('active', '#f1f5f9')],
              foreground=[('selected', c['accent']),
                          ('active', '#0f172a')])

    # ---- Inputs ----
    style.configure('TEntry',
                    fieldbackground=c['input_bg'], foreground=c['input_fg'],
                    insertcolor=c['input_fg'], bordercolor=c['border_strong'],
                    lightcolor=c['border_strong'],
                    darkcolor=c['border_strong'], padding=6)
    style.map('TEntry', bordercolor=[('focus', c['accent'])])

    style.configure('TCombobox',
                    fieldbackground=c['input_bg'], background=c['input_bg'],
                    foreground=c['input_fg'], arrowcolor=c['accent'],
                    bordercolor=c['border_strong'], padding=6)
    style.map('TCombobox',
              fieldbackground=[('readonly', c['input_bg'])],
              foreground=[('readonly', c['input_fg'])],
              selectbackground=[('readonly', c['accent_soft'])],
              selectforeground=[('readonly', c['header_fg'])],
              bordercolor=[('focus', c['accent'])])

    # ---- Progress bar ----
    style.configure('Horizontal.TProgressbar',
                    background=c['accent'], troughcolor='#e2e8f0',
                    bordercolor='#e2e8f0', lightcolor=c['accent'],
                    darkcolor=c['accent'])

    # ---- Scrollbars ----
    style.configure('Vertical.TScrollbar',
                    background='#cbd5e1', troughcolor=c['bg'],
                    bordercolor=c['bg'], arrowcolor='#475569',
                    darkcolor='#cbd5e1', lightcolor='#cbd5e1')
    style.configure('Horizontal.TScrollbar',
                    background='#cbd5e1', troughcolor=c['bg'],
                    bordercolor=c['bg'], arrowcolor='#475569')

    # Combobox dropdown list
    root.option_add('*TCombobox*Listbox.background', c['input_bg'])
    root.option_add('*TCombobox*Listbox.foreground', c['input_fg'])
    root.option_add('*TCombobox*Listbox.selectBackground', c['accent_soft'])
    root.option_add('*TCombobox*Listbox.selectForeground', c['header_fg'])
    root.option_add('*TCombobox*Listbox.font', ('Segoe UI', 10))

    # Menus
    root.option_add('*Menu.background', c['card'])
    root.option_add('*Menu.foreground', c['fg'])
    root.option_add('*Menu.activeBackground', c['accent'])
    root.option_add('*Menu.activeForeground', '#ffffff')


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
            # NOTE: direct EFS block writes are device specific and dangerous.
            # Real IMEI repair uses a verified QCN backup via EDL/QFIL (IMEI Repair tab).
            'echo -n "{imei}" > /mnt/efs/imei'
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

# Device profiles for IMEI Repair tab (tucana + generic chipsets)
DEVICE_PROFILES = {
    'tucana': {
        'name': 'Xiaomi Mi Note 10',
        'brand': 'Xiaomi',
        'chipset': 'qualcomm',
        'soc': 'SM7150 (Snapdragon 730G)',
        'partitions': ['modemst1', 'modemst2', 'fsg', 'fsc', 'persist'],
        'imei_method': 'qcn_edl',
        'notes': 'IMEI lives in modemst1/modemst2. Real repair needs EDL 9008 + QCN file.'
    },
    'samsung_qualcomm': {
        'name': 'Samsung (Qualcomm)',
        'brand': 'Samsung',
        'chipset': 'qualcomm',
        'soc': 'Snapdragon',
        'partitions': ['modemst1', 'modemst2', 'fsg', 'fsc', 'persist'],
        'imei_method': 'qcn_edl',
        'notes': 'EFS/modemst partitions. Backup first!'
    },
    'xiaomi_mtk': {
        'name': 'Xiaomi (MediaTek)',
        'brand': 'Xiaomi',
        'chipset': 'mediatek',
        'soc': 'MTK',
        'partitions': ['nvram', 'nvdata', 'protect1', 'protect2'],
        'imei_method': 'nvram_meta',
        'notes': 'IMEI is stored in NVRAM. Use SP Flash Tool for physical NVRAM write.'
    },
    'generic_qualcomm': {
        'name': 'Generic Qualcomm',
        'brand': 'Generic',
        'chipset': 'qualcomm',
        'soc': 'Snapdragon',
        'partitions': ['modemst1', 'modemst2', 'fsg', 'fsc', 'persist'],
        'imei_method': 'qcn_edl',
        'notes': 'Backup modemst1/modemst2 before any repair.'
    },
    'generic_mtk': {
        'name': 'Generic MediaTek',
        'brand': 'Generic',
        'chipset': 'mediatek',
        'soc': 'MTK',
        'partitions': ['nvram', 'nvdata', 'protect1', 'protect2'],
        'imei_method': 'nvram_meta',
        'notes': 'IMEI is stored in NVRAM. Use SP Flash Tool for physical NVRAM write.'
    }
}


class ADBHelper:
    """Helper class for ADB commands"""

    def __init__(self):
        self.adb_path = self.find_adb()
        self.log_file = APP_DIR / "imei_frp_tool.log"

    def find_adb(self):
        # 1) adb on PATH
        found = shutil.which('adb')
        if found:
            return found

        # 2) Common install locations
        candidates = [
            r'C:\platform-tools\adb.exe',
            r'C:\Program Files\platform-tools\adb.exe',
            r'C:\Program Files (x86)\Android\android-sdk\platform-tools\adb.exe',
            r'C:\Program Files (x86)\Android\Android Platform-tools\adb.exe',
            r'C:\Program Files\Android\Android Platform-tools\adb.exe',
            os.path.expanduser(r'~\AppData\Local\Android\Sdk\platform-tools\adb.exe'),
        ]

        # 3) Bundled / project-local platform-tools
        candidates += [
            str(APP_DIR / 'platform-tools' / 'adb.exe'),
            str(APP_DIR / '_tools' / 'platform-tools' / 'adb.exe'),
            str(APP_DIR / 'adb.exe'),
        ]

        for path in candidates:
            if path and os.path.exists(path):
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

    def _run_args(self, args, timeout=30):
        """Run adb with a proper argv list. Returns (success, combined_output)."""
        if not self.adb_path:
            return False, "ADB not found"

        cmd = [self.adb_path] + list(args)
        display = ' '.join(str(a) for a in args)

        try:
            self.log(f"ADB COMMAND: adb {display}", "CMD")
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                encoding='utf-8',
                errors='replace'
            )
            output = (result.stdout or '') + (result.stderr or '')
            self.log(f"OUTPUT: {output[:800]}", "OUT")
            return result.returncode == 0, output
        except FileNotFoundError:
            return False, "ADB executable not found"
        except subprocess.TimeoutExpired:
            self.log(f"TIMEOUT: adb {display}", "ERR")
            return False, "Command timed out"
        except Exception as e:
            self.log(f"ERROR: {str(e)}", "ERR")
            return False, str(e)

    def execute(self, command, timeout=30, device=None):
        """Run an adb command string (host commands such as devices/reboot/pull)."""
        args = split_cmdline(command)
        if device:
            args = ['-s', device] + args
        return self._run_args(args, timeout=timeout)

    def list_devices(self):
        """Return [(serial, state)] for every entry in `adb devices`."""
        success, output = self._run_args(['devices'])
        devices = []
        if success:
            for line in output.splitlines():
                line = line.strip()
                if not line or line.startswith('List of devices'):
                    continue
                parts = line.split()
                if len(parts) >= 2:
                    devices.append((parts[0], parts[1]))
        return devices

    def get_devices(self):
        return [serial for serial, state in self.list_devices() if state == 'device']

    def get_serial(self):
        success, output = self._run_args(['get-serialno'])
        if success:
            serial = output.strip()
            return serial or None
        return None

    # ---------- Wireless ADB ----------

    def pair(self, host_port, code=None, timeout=30):
        """Android 11+ wireless debugging pairing: adb pair host:port [code]."""
        args = ['pair', str(host_port)]
        if code:
            args.append(str(code))
        return self._run_args(args, timeout=timeout)

    def connect(self, host_port, timeout=20):
        return self._run_args(['connect', str(host_port)], timeout=timeout)

    def disconnect(self, host_port=None, timeout=15):
        args = ['disconnect']
        if host_port:
            args.append(str(host_port))
        return self._run_args(args, timeout=timeout)

    def tcpip(self, port=5555, device=None, timeout=20):
        args = []
        if device:
            args += ['-s', device]
        args += ['tcpip', str(port)]
        return self._run_args(args, timeout=timeout)

    def mdns_services(self, timeout=15):
        """Parse `adb mdns services` into [{'name','type','addr'}]."""
        ok, out = self._run_args(['mdns', 'services'], timeout=timeout)
        services = []
        if ok and out:
            for line in out.splitlines():
                line = line.strip()
                if '_adb-tls' not in line:
                    continue
                parts = line.split()
                if len(parts) >= 3:
                    services.append({
                        'name': parts[0],
                        'type': parts[1],
                        'addr': parts[2],
                    })
        return services

    def get_wifi_ip(self, device=None):
        for cmd in ('ip -f inet addr show wlan0',
                    'ip -f inet addr show eth0',
                    'ip route'):
            ok, out = self.shell(cmd, device, timeout=15)
            if ok and out:
                match = re.search(r'inet (\d{1,3}(?:\.\d{1,3}){3})', out)
                if match:
                    return match.group(1)
        return None

    def sideload(self, package_path, timeout=900):
        return self._run_args(['sideload', str(package_path)], timeout=timeout)

    def shell(self, command, device=None, timeout=30):
        """Run a remote shell command as a single argv element so quoting
        (e.g. su -c "...") survives the local -> adb -> device transition."""
        args = []
        if device:
            args += ['-s', device]
        args += ['shell', command]
        return self._run_args(args, timeout=timeout)

    def push(self, local, remote, device=None, timeout=120):
        args = []
        if device:
            args += ['-s', device]
        args += ['push', str(local), str(remote)]
        return self._run_args(args, timeout=timeout)

    def pull(self, remote, local, device=None, timeout=300):
        args = []
        if device:
            args += ['-s', device]
        args += ['pull', str(remote), str(local)]
        return self._run_args(args, timeout=timeout)

    def get_prop(self, prop, device=None):
        success, output = self.shell(f'getprop {prop}', device)
        if success:
            value = output.strip().strip('"').strip()
            return value or None
        return None

    def reboot(self, mode='bootloader', device=None):
        args = []
        if device:
            args += ['-s', device]
        args += ['reboot', mode]
        return self._run_args(args, timeout=60)

    def get_imei(self, device=None):
        """Best-effort IMEI read: iphonesubinfo service, then dumpsys, then props."""
        # 1) service call iphonesubinfo (output is parceled hex; extract digits)
        ok, out = self.shell('service call iphonesubinfo 1', device)
        if ok and out:
            digits = re.sub(r'[^0-9]', '', out)
            m = re.search(r'\d{15}', digits)
            if m:
                return m.group(0)

        # 2) dumpsys iphonesubinfo
        ok, out = self.shell('dumpsys iphonesubinfo', device)
        if ok and out:
            m = re.search(r'\b(\d{15})\b', out)
            if m:
                return m.group(1)

        # 3) legacy properties
        for prop in ('ro.ril.oem.imei', 'ro.ril.oem.imei1',
                     'gsm.imei', 'ro.baseband.imei', 'ro.telephony.imssi'):
            value = self.get_prop(prop, device)
            if value and re.fullmatch(r'\d{15}', value.strip()):
                return value.strip()
        return None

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

        info['imei'] = self.get_imei(device) or '---'

        success, output = self.shell('su -c id', device)
        info['root'] = bool(success and 'uid=0' in (output or ''))

        return info


class FastbootHelper:
    """Helper class for Fastboot commands"""

    def __init__(self):
        self.fastboot_path = self.find_fastboot()
        self.log_file = APP_DIR / "imei_frp_tool.log"

    def find_fastboot(self):
        found = shutil.which('fastboot')
        if found:
            return found

        candidates = [
            r'C:\platform-tools\fastboot.exe',
            r'C:\Program Files\platform-tools\fastboot.exe',
            r'C:\Program Files (x86)\Android\android-sdk\platform-tools\fastboot.exe',
            r'C:\Program Files (x86)\Android\Android Platform-tools\fastboot.exe',
            r'C:\Program Files\Android\Android Platform-tools\fastboot.exe',
            os.path.expanduser(r'~\AppData\Local\Android\Sdk\platform-tools\fastboot.exe'),
        ]

        candidates += [
            str(APP_DIR / 'platform-tools' / 'fastboot.exe'),
            str(APP_DIR / '_tools' / 'platform-tools' / 'fastboot.exe'),
            str(APP_DIR / 'fastboot.exe'),
        ]

        for path in candidates:
            if path and os.path.exists(path):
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

    def _run_args(self, args, timeout=60):
        if not self.fastboot_path:
            return False, "Fastboot not found"

        cmd = [self.fastboot_path] + list(args)
        display = ' '.join(str(a) for a in args)

        try:
            self.log(f"FASTBOOT COMMAND: fastboot {display}", "CMD")
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                encoding='utf-8',
                errors='replace'
            )
            output = (result.stdout or '') + (result.stderr or '')
            self.log(f"OUTPUT: {output[:800]}", "OUT")
            return result.returncode == 0, output
        except FileNotFoundError:
            return False, "Fastboot executable not found"
        except subprocess.TimeoutExpired:
            self.log(f"TIMEOUT: fastboot {display}", "ERR")
            return False, "Command timed out"
        except Exception as e:
            self.log(f"ERROR: {str(e)}", "ERR")
            return False, str(e)

    def execute(self, command, timeout=60):
        return self._run_args(split_cmdline(command), timeout=timeout)

    def get_devices(self):
        success, output = self._run_args(['devices'], timeout=15)
        devices = []

        if success:
            for line in output.splitlines():
                line = line.strip()
                if not line:
                    continue
                parts = line.split()
                if parts and ('fastboot' in line or len(parts) >= 1):
                    devices.append(parts[0])

        return devices

    def wait_for_device(self, timeout=60):
        """Wait until a fastboot device appears."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.get_devices():
                return True
            time.sleep(2)
        return False

    def get_var(self, variable):
        # fastboot prints getvar output on stderr as:  variable: value
        success, output = self._run_args(['getvar', variable], timeout=20)
        for line in (output or '').splitlines():
            line = line.strip()
            m = re.search(r'(?:\(bootloader\)\s*)?' + re.escape(variable) +
                          r'\s*[:=]\s*(.+?)\s*$', line)
            if m:
                return m.group(1)
        return None

    def flash(self, partition, image_path):
        return self._run_args(['flash', partition, str(image_path)], timeout=300)

    def erase(self, partition):
        return self._run_args(['erase', partition], timeout=120)

    def reboot(self, mode=None):
        args = ['reboot'] + ([mode] if mode else [])
        return self._run_args(args, timeout=60)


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
            if i % 2 == 0:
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
        if self.fastboot.wait_for_device(timeout=60):
            for cmd in IMEI_METHODS['samsung']['fastboot']:
                self.log(f"  -> Command: {cmd}", 'info')
                success, output = self.fastboot.execute(cmd)
                if success:
                    results.append(('Fastboot', True, cmd))
                    self.log(f"  OK", 'success')
                    break
            self.fastboot.reboot()
        else:
            self.log("Fastboot device not detected; skipping fastboot method.", 'warning')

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
        if self.fastboot.wait_for_device(timeout=60):
            for cmd in IMEI_METHODS['xiaomi']['fastboot']:
                actual_cmd = cmd.replace('{imei}', new_imei)
                self.log(f"  -> Command: {actual_cmd}", 'info')
                success, output = self.fastboot.execute(actual_cmd)
                if success:
                    results.append(('Fastboot', True, actual_cmd))
                    self.log(f"  OK", 'success')
            self.fastboot.reboot()
        else:
            self.log("Fastboot device not detected; skipping fastboot method.", 'warning')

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
        if self.fastboot.wait_for_device(timeout=60):
            for cmd in FRP_METHODS['samsung']['fastboot']:
                self.log(f"  -> Command: {cmd}", 'info')
                success, output = self.fastboot.execute(cmd)
                if success:
                    results.append(('Fastboot', True, cmd))
                    self.log(f"  OK", 'success')
            self.fastboot.reboot()
        else:
            self.log("Fastboot device not detected; skipping fastboot method.", 'warning')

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
        if self.fastboot.wait_for_device(timeout=60):
            for cmd in FRP_METHODS['xiaomi']['fastboot']:
                self.log(f"  -> Command: {cmd}", 'info')
                success, output = self.fastboot.execute(cmd)
                if success:
                    results.append(('Fastboot', True, cmd))
                    self.log(f"  OK", 'success')
            self.fastboot.reboot()
        else:
            self.log("Fastboot device not detected; skipping fastboot method.", 'warning')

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


class RepairManager:
    """One-click IMEI repair manager - DFTPro style"""

    def __init__(self, adb, fastboot, log_callback=None):
        self.adb = adb
        self.fastboot = fastboot
        self.log_callback = log_callback
        self.backup_dir = APP_DIR / "IMEI-Repair-Backup"

    def log(self, message, level='info'):
        if self.log_callback:
            self.log_callback(message, level)
        self.adb.log(f"REPAIR: {message}", level.upper())

    # ---------- Helpers ----------

    @staticmethod
    def validate_imei(imei):
        """Luhn check for a 15-digit IMEI."""
        imei = (imei or '').strip()
        if len(imei) != 15 or not imei.isdigit():
            return False, "IMEI must be 15 digits"
        total = 0
        for i, ch in enumerate(reversed(imei)):
            d = int(ch)
            if i % 2 == 1:
                d *= 2
                if d > 9:
                    d -= 9
            total += d
        if total % 10 != 0:
            return False, "Invalid IMEI (Luhn check failed)"
        return True, "IMEI is valid"

    def find_qfil(self):
        """Locate QFIL.exe (Qualcomm Flash Image Loader) if installed."""
        candidates = [
            r"C:\Program Files (x86)\Qualcomm\QPST\bin\QFIL.exe",
            r"C:\Program Files\Qualcomm\QPST\bin\QFIL.exe",
            r"C:\Qualcomm\QPST\bin\QFIL.exe",
        ]
        for c in candidates:
            if Path(c).exists():
                return c
        import shutil
        found = shutil.which('QFIL')
        return found

    def _block_path(self, part, device=None):
        """Resolve the /dev/block path for a partition name."""
        for base in ('/dev/block/by-name', '/dev/block/bootdevice/by-name'):
            path = f"{base}/{part}"
            self.log(f"-> Command: su -c \"ls {path}\"", 'info')
            ok, out = self.adb.shell(f'su -c "ls {path}"', device)
            if ok and ('No such file' not in out) and (part in out or 'block' in out or out.strip()):
                return path
        return f"/dev/block/by-name/{part}"

    # ---------- Detection / profiles ----------

    def get_soc(self, device=None):
        """Read SoC / platform info from several props (varies by Android version)."""
        for prop in ('ro.soc.model', 'ro.board.platform', 'ro.hardware', 'ro.product.board'):
            val = (self.adb.get_prop(prop, device) or '').strip()
            if val:
                return val
        return ''

    def detect_profile(self, device=None):
        """Detect device codename and pick the matching profile."""
        codename = (self.adb.get_prop('ro.product.device', device) or '').strip().lower()
        manufacturer = (self.adb.get_prop('ro.product.manufacturer', device) or '').strip()
        soc = self.get_soc(device)
        soc_l = soc.lower()

        profile_key = None
        if codename in DEVICE_PROFILES:
            profile_key = codename
        elif ('mt' in soc_l and soc_l[:2] == 'mt') or 'mediatek' in soc_l or 'helio' in soc_l or 'dimensity' in soc_l:
            profile_key = 'xiaomi_mtk' if manufacturer.lower() == 'xiaomi' else 'generic_mtk'
        elif 'qualcomm' in soc_l or 'snapdragon' in soc_l or soc_l.startswith('sm') or 'msm' in soc_l:
            profile_key = 'samsung_qualcomm' if manufacturer.lower() == 'samsung' else 'generic_qualcomm'
        elif manufacturer.lower() == 'samsung':
            profile_key = 'samsung_qualcomm'
        elif manufacturer.lower() == 'xiaomi':
            profile_key = 'generic_qualcomm'

        profile_key = profile_key or 'generic_qualcomm'
        profile = DEVICE_PROFILES.get(profile_key, DEVICE_PROFILES['generic_qualcomm'])
        return profile_key, profile, codename, soc

    def verify_device(self, expected_codename=None, device=None):
        """Verify the connected device matches the expected codename."""
        codename = (self.adb.get_prop('ro.product.device', device) or '').strip().lower()
        if not codename:
            self.log("Device codename could not be read", 'error')
            return False, "No device / cannot read ro.product.device"

        if expected_codename and codename != expected_codename.lower():
            self.log(f"Codename mismatch: expected '{expected_codename}', got '{codename}'", 'error')
            return False, f"Mismatch: {codename} != {expected_codename}"

        self.log(f"Device verified: {codename}", 'success')
        return True, codename

    def check_root(self, device=None):
        """Check whether ADB root / su is available."""
        success, output = self.adb.shell('su -c id', device)
        is_root = success and ('uid=0' in output)
        self.log(f"Root available: {is_root}", 'success' if is_root else 'warning')
        return is_root

    # ---------- Diag mode ----------

    def enable_diag_mode(self, device=None):
        """Enable Qualcomm Diag USB mode (requires root)."""
        self.log("Enabling Diag mode...", 'info')

        cmds = [
            'setprop sys.usb.config diag,adb',
            'setprop persist.sys.usb.config diag,adb',
            'setprop sys.usb.state diag,adb',
        ]
        results = []

        for cmd in cmds:
            actual = f'su -c "{cmd}"'
            self.log(f"-> Command: {actual}", 'info')
            success, output = self.adb.shell(actual, device)
            results.append(success)
            if success:
                self.log("OK", 'success')

        if not any(results):
            for cmd in cmds:
                self.log(f"-> Command (non-root): {cmd}", 'info')
                success, _ = self.adb.shell(cmd, device)
                results.append(success)

        state = (self.adb.get_prop('sys.usb.state', device) or '').strip()
        if state:
            self.log(f"USB state: {state}", 'info')

        ok = any(results)
        if ok:
            self.log("Diag mode enabled. Verify a new Diag COM port appears in Device Manager.", 'success')
        else:
            self.log("Diag mode could not be enabled (root may be required).", 'error')
        return ok

    # ---------- Backup / restore partitions ----------

    def backup_partitions(self, profile, device=None):
        """Back up modemst1/modemst2/fsg/fsc/persist via dd (root) and pull to PC."""
        self.log("=" * 60, 'info')
        self.log("BACKUP PARTITIONS", 'info')
        self.log("=" * 60, 'info')

        is_root = self.check_root(device)
        if not is_root:
            self.log("Partition backup needs root. Skipping.", 'error')
            return False

        self.backup_dir.mkdir(exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        parts = profile.get('partitions', [])
        success_count = 0

        for part in parts:
            remote = f"/data/local/tmp/{part}.img"
            local = self.backup_dir / f"{part}_{stamp}.img"
            block = self._block_path(part, device)

            dd_cmd = f'su -c "dd if={block} of={remote} bs=4096"'
            self.log(f"-> Command: {dd_cmd}", 'info')
            ok, out = self.adb.shell(dd_cmd, device)

            if ok:
                pull_ok, _ = self.adb.pull(remote, local, device)
                if pull_ok and local.exists():
                    success_count += 1
                    self.log(f"OK: {local.name} saved", 'success')
                else:
                    self.log(f"Pull failed for {part}", 'error')
                self.adb.shell(f'su -c "rm -f {remote}"', device)
            else:
                self.log(f"dd failed for {part}", 'warning')

        self.log(f"Backup complete: {success_count}/{len(parts)} partitions",
                 'success' if success_count else 'error')
        return success_count > 0

    def restore_partitions(self, profile, backup_dir=None, device=None):
        """Restore backup partitions: via root+ADB when available, else via fastboot."""
        self.log("=" * 60, 'info')
        self.log("RESTORE PARTITIONS", 'info')
        self.log("=" * 60, 'info')

        folder = Path(backup_dir) if backup_dir else self.backup_dir
        if not folder.exists():
            self.log(f"Backup folder not found: {folder}", 'error')
            return False

        adb_devices = self.adb.get_devices()
        in_adb = bool(adb_devices)
        in_fastboot = bool(self.fastboot.get_devices())
        if in_adb and device is None:
            device = adb_devices[0]

        success_count = 0
        for part in profile.get('partitions', []):
            candidates = sorted(folder.glob(f"{part}_*.img"))
            if not candidates:
                self.log(f"No backup file for {part}", 'warning')
                continue
            img = candidates[-1]

            if in_adb and self.check_root(device):
                remote = f"/data/local/tmp/{part}_restore.img"
                block = self._block_path(part, device)
                self.log(f"-> Command: adb push {img.name} {remote}", 'info')
                push_ok, _ = self.adb.push(img, remote, device)
                if push_ok:
                    dd_cmd = f'su -c "dd if={remote} of={block} bs=4096"'
                    self.log(f"-> Command: {dd_cmd}", 'info')
                    ok, _ = self.adb.shell(dd_cmd, device)
                    self.adb.shell(f'su -c "rm -f {remote}"', device)
                    if ok:
                        success_count += 1
                        self.log(f"OK: {part} restored", 'success')
                        continue
                self.log(f"ADB restore failed for {part}", 'warning')
            elif in_fastboot:
                self.log(f"-> Command: fastboot flash {part} {img.name}", 'info')
                ok, _ = self.fastboot.flash(part, str(img))
                if ok:
                    success_count += 1
                    self.log(f"OK: {part} flashed", 'success')
                    continue
            else:
                self.log("Device must be in ADB (root) or fastboot mode to restore", 'error')
                return False

            self.log(f"Restore failed for {part}", 'error')

        self.log(f"Restore complete: {success_count} partitions",
                 'success' if success_count else 'error')
        return success_count > 0

    def erase_modemst(self):
        """Reboot to fastboot and erase modemst1/modemst2 (resets IMEI cache)."""
        self.log("Rebooting to fastboot...", 'info')
        self.adb.reboot('bootloader')
        if not self.fastboot.wait_for_device(timeout=60):
            self.log("Fastboot device not detected. Put the phone in fastboot mode manually.", 'error')
            return False
        self.log("Fastboot device detected.", 'success')

        for part in ['modemst1', 'modemst2']:
            self.log(f"-> Command: fastboot erase {part}", 'info')
            ok, _ = self.fastboot.erase(part)
            if ok:
                self.log(f"OK: {part} erased", 'success')
            else:
                self.log(f"Erase failed for {part}", 'warning')

        self.log("Done. Next step: EDL + QCN write.", 'info')
        return True

    # ---------- QCN / EDL ----------

    def backup_qcn(self, device=None):
        """Explains and attempts QCN backup via diag mode (QFIL / diag COM port)."""
        self.log("=" * 60, 'info')
        self.log("QCN BACKUP", 'info')
        self.log("=" * 60, 'info')

        qfil = self.find_qfil()
        self.log("QCN backup requires Diag COM port + QFIL 'Backup QCN'", 'info')
        self.log("1) Enable Diag mode (button above)", 'info')
        self.log("2) Open QFIL -> Tools -> Backup QCN", 'info')
        self.log("3) Save as <codename>_qcn_backup.qcn", 'info')
        if qfil:
            self.log(f"QFIL found: {qfil}", 'success')
        else:
            self.log("QFIL not found. Install Qualcomm QPST/QFIL for QCN operations.", 'warning')

        profile_key, profile, codename, soc = self.detect_profile(device)
        self.log(f"Partition-level backup fallback for {codename or 'device'}:", 'info')
        return self.backup_partitions(profile or DEVICE_PROFILES['generic_qualcomm'], device)

    def import_qcn_edl(self, qcn_path=None, device=None):
        """Reboot the device into EDL 9008 and launch QFIL for QCN restore."""
        self.log("=" * 60, 'info')
        self.log("EDL 9008 + QCN IMPORT", 'info')
        self.log("=" * 60, 'info')

        if qcn_path:
            p = Path(qcn_path)
            if not p.exists():
                self.log(f"QCN file not found: {qcn_path}", 'error')
                return False
            self.log(f"QCN file selected: {p.name}", 'success')

        self.log("-> Command: adb reboot edl", 'info')
        ok, out = self.adb.reboot('edl', device)
        if not ok:
            self.log("ADB EDL reboot failed, trying fastboot oem edl...", 'warning')
            self.fastboot.execute('oem edl')

        self.log("Device should now enumerate as Qualcomm HS-USB QDLoader 9008.", 'info')

        qfil = self.find_qfil()
        if qfil:
            self.log(f"QFIL found: {qfil}", 'success')
            try:
                subprocess.Popen([qfil])
                self.log("QFIL launched. Use it to import the QCN file.", 'success')
            except Exception as e:
                self.log(f"Could not launch QFIL: {e}", 'warning')
        else:
            self.log("QFIL not found. Install Qualcomm QPST/QFIL to import the QCN.", 'warning')

        self.log("QFIL steps:", 'info')
        self.log("  1) SelectFlatBuild -> prog_emmc_firehose_*.mbn (from firmware)", 'info')
        self.log("  2) Tools -> Restore QCN -> choose QCN file", 'info')
        self.log("  3) Apply -> wait -> unplug -> reboot to system", 'info')
        self.log("After boot, verify: adb shell dumpsys iphonesubinfo | grep DeviceID", 'info')
        return True

    # ---------- Network / charging fixes ----------

    def network_fix(self, device=None):
        """Reset network stack: airplane mode toggle, APN/phone reset, mobile data."""
        self.log("=" * 60, 'info')
        self.log("NETWORK FIX", 'info')
        self.log("=" * 60, 'info')

        cmds = [
            'svc data disable',
            'svc wifi disable',
            'settings put global airplane_mode_on 1',
            'am broadcast -a android.intent.action.AIRPLANE_MODE --ez state true',
            'pm clear com.android.phone',
            'settings delete global preferred_network_mode',
            'svc data enable',
            'svc wifi enable',
            'settings put global airplane_mode_on 0',
            'am broadcast -a android.intent.action.AIRPLANE_MODE --ez state false',
            'settings put global captive_portal_mode 1',
            'cmd connectivity airplane-mode enable',
            'cmd connectivity airplane-mode disable',
        ]

        ok_count = 0
        for cmd in cmds:
            self.log(f"-> Command: {cmd}", 'info')
            ok, _ = self.adb.shell(cmd, device)
            if ok:
                ok_count += 1

        self.log(f"Network fix executed: {ok_count}/{len(cmds)} commands",
                 'success' if ok_count else 'error')
        return ok_count > 0

    def charging_fix(self, device=None):
        """Reset battery stats / charge counters."""
        self.log("=" * 60, 'info')
        self.log("CHARGING FIX", 'info')
        self.log("=" * 60, 'info')

        cmds = [
            'dumpsys batterystats --reset',
            'cmd battery reset',
            'rm -f /data/system/batterystats.bin',
            'su -c "rm -f /data/system/batterystats.bin"',
            'am broadcast -a android.intent.action.BATTERY_CHANGED',
        ]

        ok_count = 0
        for cmd in cmds:
            self.log(f"-> Command: {cmd}", 'info')
            ok, _ = self.adb.shell(cmd, device)
            if ok:
                ok_count += 1

        self.log("Charging fix executed. Full charge cycle recommended.",
                 'success' if ok_count else 'warning')
        return ok_count > 0

    # ---------- One-click flow ----------

    def one_click_repair(self, new_imei=None, expected_codename=None, qcn_path=None, device=None):
        """Full one-click IMEI repair flow."""
        self.log("=" * 60, 'info')
        self.log("ONE-CLICK IMEI REPAIR", 'info')
        self.log("=" * 60, 'info')

        # 1) Verify
        ok, msg = self.verify_device(expected_codename, device)
        if not ok:
            return False, msg

        # 2) Validate IMEI if supplied
        if new_imei:
            valid, vmsg = self.validate_imei(new_imei)
            self.log(f"IMEI validation: {vmsg}", 'success' if valid else 'error')
            if not valid:
                return False, vmsg

        # 3) Profile
        profile_key, profile, codename, soc = self.detect_profile(device)
        self.log(f"Profile: {profile_key} - {profile.get('name')}", 'info')
        self.log(f"SoC: {soc or profile.get('soc')}", 'info')

        # 4) Root check
        if not self.check_root(device):
            return False, "Root required"

        # 5) Backup
        if not self.backup_partitions(profile, device):
            return False, "Backup failed"

        # 6) Diag
        self.enable_diag_mode(device)

        # 7) QCN backup / partition fallback
        self.backup_qcn(device)

        # 8) EDL + QCN write
        self.import_qcn_edl(qcn_path, device)

        return True, "Flow ready: backup done, EDL ready - import QCN with QFIL"


class IMEIFRPToolApp:
    """Modern card-based GUI with mode guidance and safety gates."""

    APP_VERSION = "v1.1.0"

    GUIDES = {
        'imei_repair': {
            'title': 'Guided IMEI Repair',
            'icon': '📱',
            'badge': 'ADB + Root  →  Backup  →  Diag  →  EDL 9008 + QCN',
            'intro': ('Real IMEI repair is NOT done with setprop commands. '
                      'The safe route is: verify the device, back up the modem '
                      'partitions, enable Diag, back up QCN, then write a '
                      'device-matching QCN through QFIL in EDL mode.'),
            'steps': [
                '1. Enable Developer Options: Settings → About phone → tap "Build number" 7 times.',
                '2. Enable USB debugging in Developer Options and accept the RSA prompt.',
                '3. Root is required for partition backup/Diag (Magisk recommended).',
                '4. Connect via USB, run "Detect / Verify Device" and confirm the codename.',
                '5. The tool backs up modemst1/modemst2/fsg/fsc/persist to IMEI-Repair-Backup/.',
                '6. Enable Diag mode; install Qualcomm QPST/QFIL and the Diag driver.',
                '7. Back up QCN with QFIL (Tools → Backup QCN) before changing anything.',
                '8. Put the phone in EDL 9008 ("adb reboot edl") and restore the QCN with QFIL.',
                '9. After reboot, verify: adb shell dumpsys iphonesubinfo (or the IMEI tab Read).',
            ],
            'warn': [
                ('error', 'Never write a QCN from another device: it can permanently lose IMEI / baseband.'),
                ('warning', 'Keep the modemst/persist and QCN backups in multiple safe places.'),
                ('info', 'Changing IMEI may be illegal in your country. Use only on your own device.'),
            ],
            'ack': 'I understand this is a sensitive repair and I have (or will make) a full backup first.',
            'auto': None,
        },
        'partition_backup': {
            'title': 'Backup Modem / NVRAM Partitions',
            'icon': '💾',
            'badge': 'Required mode: ADB + Root',
            'intro': 'This reads the radio partitions with dd and pulls the images to your PC. It is read-only on the phone.',
            'steps': [
                '1. Boot normally into Android and connect with USB debugging authorized.',
                '2. Root must be available (the tool checks "su -c id" for uid=0).',
                '3. Keep the phone unlocked and screen on during the backup.',
                '4. Images are saved to the IMEI-Repair-Backup folder next to the program.',
            ],
            'warn': [('info', 'If root is missing, root the device first (Magisk) or use QFIL/QCN backup instead.')],
            'ack': None,
            'auto': None,
        },
        'diag': {
            'title': 'Enable Qualcomm Diag Mode',
            'icon': '📡',
            'badge': 'Required mode: ADB + Root',
            'intro': 'Diag mode exposes the Qualcomm diagnostic COM port used by QPST/QFIL/QCN tools.',
            'steps': [
                '1. Finish the partition backup first.',
                '2. Continue here; the tool sets sys.usb.config to diag,adb via root.',
                '3. Check Windows Device Manager → Ports (COM & LPT) for a Qualcomm Diag port.',
                '4. If no port appears, install the Qualcomm USB driver and replug the cable.',
            ],
            'warn': [('warning', 'Some Xiaomi/Samsung firmware locks Diag; rooted / engineering firmware may be required.')],
            'ack': None,
            'auto': None,
        },
        'qcn_backup': {
            'title': 'QCN / EFS Backup',
            'icon': '🗄️',
            'badge': 'Required mode: Diag + QFIL (QPST)',
            'intro': 'A QCN file contains the radio calibration and IMEI data. Back it up before any write.',
            'steps': [
                '1. Enable Diag mode with the previous button and note the Diag COM port.',
                '2. Open QFIL (installed with Qualcomm QPST).',
                '3. Select the Diag port, then Tools → Backup QCN.',
                '4. Save the file as <codename>_qcn_backup.qcn in the backup folder.',
                '5. The tool also makes a partition-level backup as a fallback.',
            ],
            'warn': [('error', 'Without a valid QCN/partition backup, a later repair cannot be undone.')],
            'ack': None,
            'auto': None,
        },
        'qcn_write': {
            'title': 'EDL 9008 + Write QCN',
            'icon': '⚡',
            'badge': 'Required mode: EDL 9008 + QFIL + device QCN',
            'intro': 'EDL (Emergency Download) is the deepest Qualcomm mode. QFIL restores a QCN and the firehose loader.',
            'steps': [
                '1. Select your device-matching .qcn file in the Repair Input card (optional but recommended).',
                '2. Continue: the tool runs "adb reboot edl" (or fastboot oem edl).',
                '3. Device Manager must show "Qualcomm HS-USB QDLoader 9008".',
                '4. In QFIL choose Flat Build and the correct prog_emmc_firehose_*.mbn from your firmware.',
                '5. Tools → Restore QCN → select your QCN → Apply. Wait for completion.',
                '6. Reboot the phone, then read the IMEI to verify.',
            ],
            'warn': [
                ('error', 'A wrong QCN or firehose file can hard-brick the device. Use only files for this exact model.'),
                ('warning', 'A QCN from another phone will not repair your IMEI and may destroy calibration data.'),
            ],
            'ack': 'I will use only a QCN and loader made for this exact device model.',
            'auto': 'edl',
            'auto_label': 'Reboot to EDL automatically',
        },
        'restore': {
            'title': 'Restore Partition Backup',
            'icon': '↩️',
            'badge': 'Required mode: ADB + Root  or  Fastboot',
            'intro': 'Writes a previously backed-up partition image back to the phone (root dd, or fastboot flash).',
            'steps': [
                '1. Confirm the backup folder contains modemst/persist .img files.',
                '2. With ADB+root the tool pushes and dd-writes the images automatically.',
                '3. Otherwise reboot to bootloader and the tool uses fastboot flash.',
                '4. Do not disconnect until the operation finishes.',
            ],
            'warn': [('error', 'Restoring images from a different device will corrupt the radio.')],
            'ack': 'The backup images I am restoring belong to this exact device.',
            'auto': 'fastboot',
            'auto_label': 'Reboot to Fastboot automatically',
        },
        'erase_modemst': {
            'title': 'Erase modemst1 / modemst2',
            'icon': '🧨',
            'badge': 'Required mode: Fastboot (bootloader)',
            'intro': 'Erasing modemst partitions clears the IMEI/radio cache. It is only useful together with a QCN restore.',
            'steps': [
                '1. A modemst1/modemst2 backup must exist (the tool checks the backup folder).',
                '2. Enter fastboot: the tool can reboot the phone to bootloader automatically.',
                '3. Continue to erase modemst1 and modemst2.',
                '4. Immediately restore the QCN / partitions afterwards; do not boot a blank modem repeatedly.',
            ],
            'warn': [
                ('error', 'Without a backup/QCN, erasing modemst can leave the device without IMEI and no easy recovery.'),
            ],
            'ack': 'I have a verified modemst/QCN backup and understand the risk.',
            'auto': 'fastboot',
            'auto_label': 'Reboot to Fastboot automatically',
        },
        'frp_adb': {
            'title': 'FRP Unlock over ADB',
            'icon': '🔓',
            'badge': 'Required mode: ADB with USB debugging authorized',
            'intro': ('These commands clear Google/Mi account data and setup-wizard state. '
                      'They only work when ADB debugging was enabled and authorized BEFORE the reset.'),
            'steps': [
                '1. If the phone still boots and USB debugging is authorized, connect it.',
                '2. Accept the RSA debugging prompt if shown.',
                '3. Continue to run the brand-specific cleanup commands.',
                '4. Reboot the phone afterwards and complete setup without Wi-Fi if asked.',
                '5. If ADB is unauthorized after a factory reset, use the Fastboot FRP Erase route instead.',
            ],
            'warn': [
                ('warning', 'Commands deleting /data/system files require root; without root only pm/settings commands apply.'),
                ('info', 'This tool does not contain exploits to bypass an unauthorized ADB / locked bootloader.'),
            ],
            'ack': None,
            'auto': None,
        },
        'frp_fastboot': {
            'title': 'FRP Erase in Fastboot',
            'icon': '⚡',
            'badge': 'Required mode: Fastboot / Bootloader',
            'intro': 'Erasing the FRP partition removes the Factory Reset Protection flag on many devices.',
            'steps': [
                '1. Power off the phone. Hold Volume Down + Power to enter Fastboot/Bootloader.',
                '2. Or use the automatic reboot button while ADB is available.',
                '3. Verify with "fastboot devices" (the tool detects it automatically).',
                '4. Continue to run: fastboot erase frp',
                '5. Then run: fastboot reboot, and set up the phone again.',
            ],
            'warn': [
                ('warning', 'On some brands (newer Samsung/Xiaomi) FRP data lives elsewhere; this may not remove the lock.'),
                ('error', 'Do NOT erase other partitions such as persist, modemst or metadata.'),
            ],
            'ack': 'I will only erase the frp partition and nothing else.',
            'auto': 'fastboot',
            'auto_label': 'Reboot to Fastboot automatically',
        },
        'network': {
            'title': 'Network / Signal Fix',
            'icon': '📶',
            'badge': 'Required mode: ADB (root optional)',
            'intro': 'Resets mobile data, Wi-Fi, airplane mode and the phone process to recover signal after an IMEI/radio repair.',
            'steps': [
                '1. Boot normally into Android and connect with ADB.',
                '2. Continue; the tool toggles airplane mode and restarts the phone service.',
                '3. Re-enter the APN if mobile data does not return.',
            ],
            'warn': [('info', 'A reboot after this operation is recommended.')],
            'ack': None,
            'auto': None,
        },
        'charging': {
            'title': 'Charging / Battery Stats Fix',
            'icon': '🔋',
            'badge': 'Required mode: ADB (root optional)',
            'intro': 'Resets battery statistics and charge counters; it does not change charging hardware limits.',
            'steps': [
                '1. Connect via ADB and continue.',
                '2. The tool resets batterystats and the battery service.',
                '3. Use a full charge cycle (0-100%) afterwards for recalibration.',
            ],
            'warn': [('info', 'Slow charging is usually a cable/port/battery issue, not a software counter.')],
            'ack': None,
            'auto': None,
        },
        'enter_edl': {
            'title': 'Enter EDL 9008 Mode',
            'icon': '🔌',
            'badge': 'Required mode: ADB or Fastboot',
            'intro': 'The phone reboots into the Qualcomm Emergency Download mode (QDLoader 9008).',
            'steps': [
                '1. Keep the USB cable connected and use a USB 2.0 port if possible.',
                '2. Continue to run "adb reboot edl" (or fastboot oem edl).',
                '3. Check Device Manager for Qualcomm HS-USB QDLoader 9008.',
                '4. To leave EDL without flashing: hold Power ~12 seconds, or disconnect/reconnect battery.',
            ],
            'warn': [('warning', 'A black screen in EDL is normal; the device is not necessarily off.')],
            'ack': None,
            'auto': 'edl',
            'auto_label': 'Reboot to EDL automatically',
        },
        'usb_debug': {
            'title': 'Enable USB Debugging On-Device',
            'icon': '🔌',
            'badge': 'No root required — done on the phone screen',
            'intro': ('USB debugging is a secure setting and cannot be switched on from the PC '
                      'without an existing authorized connection. Enable it on the phone:'),
            'steps': [
                '1. Open Settings → About phone.',
                '2. Tap "Build number" 7 times until "You are now a developer" appears.',
                '   Xiaomi/HyperOS: tap "MIUI/HyperOS version" instead; a Mi account/SIM may be required.',
                '3. Go to Settings → System → Developer options.',
                '4. Enable "USB debugging" (Xiaomi also enable "USB debugging (Security settings)" for install/modify).',
                '5. Connect the USB cable; on the phone tick "Always allow from this computer" and tap Allow.',
                '6. If the phone shows "unauthorized": revoke USB debugging authorizations in Developer options and replug.',
                '7. Use the Rescan button in the Connect tab; the status must become ADB.',
                'Brand notes — Samsung: Developer options → USB debugging. Huawei/Honor: enable "Allow ADB debugging in charge only mode". Oppo/Realme/OnePlus: enable USB debugging and "Disable permission monitoring" if present. Vivo/iQOO: enable USB debugging + USB simulated input if asked.',
            ],
            'warn': [
                ('warning', 'If the phone is stuck on FRP/setup and Settings cannot be opened, use the FRP Unlock tab routes first.'),
                ('info', 'A missing OEM USB driver on Windows shows the phone with a yellow mark in Device Manager; install the Google/OEM driver.'),
            ],
            'ack': None,
            'auto': None,
        },
        'wifi_pair': {
            'title': 'Wireless ADB Pairing (Android 11+)',
            'icon': '📶',
            'badge': 'No USB cable and no root required',
            'intro': ('Android 11+ supports wireless debugging with a one-time 6-digit pairing code. '
                      'The phone and PC must be on the same Wi-Fi network.'),
            'steps': [
                '1. On the phone: Settings → Developer options → enable "Wireless debugging".',
                '2. Tap "Pair device with pairing code". A dialog shows IP:PORT and a 6-digit code.',
                '3. In the Connect tab enter that IP:PORT and the code, then click Pair.',
                '4. Return to the main Wireless debugging screen; note the main IP:PORT (different port).',
                '5. Enter that address in the Connect field and click Connect.',
                '6. Alternatively click "Discover (mDNS)" while the pairing dialog is open.',
            ],
            'warn': [
                ('warning', 'The pairing port and the connect port are different and change when the dialog closes.'),
                ('info', 'Wireless debugging is a separate toggle from USB debugging; USB debugging can stay off.'),
            ],
            'ack': None,
            'auto': None,
        },
        'recovery_sideload': {
            'title': 'Recovery / ADB Sideload Route',
            'icon': '🛠',
            'badge': 'Works without USB debugging (recovery adbd)',
            'intro': ('Stock recovery exposes a limited ADB interface. "Apply update from ADB" '
                      'puts the phone in sideload mode, which the tool can drive with adb sideload.'),
            'steps': [
                '1. Power off the phone. Enter recovery with the brand key combo:',
                '   Samsung: Vol Up + Bixby/Power (or Vol Up + Power while USB connected).',
                '   Xiaomi/Redmi/POCO: Vol Up + Power → Recovery.',
                '   Most others: Vol Up + Power; some use Vol Down + Power for fastboot.',
                '2. In recovery choose "Apply update from ADB" / "Install via ADB".',
                '3. The tool detects the sideload state; select a signed update.zip and click Sideload.',
                '4. Older devices may show a full recovery shell ("adb shell") for limited file operations.',
            ],
            'warn': [
                ('error', 'Sideloading an unsigned or wrong firmware zip can fail or brick the device. Use official/signed packages only.'),
            ],
            'ack': 'The sideload package is correct and signed for this exact model.',
            'auto': None,
        },
        'exploit_routes': {
            'title': 'Advanced / Exploit Routes (Locked Devices)',
            'icon': '🧨',
            'badge': 'Model & firmware specific — no universal switch',
            'intro': ('There is NO universal PC exploit that enables ADB on every locked, non-rooted phone. '
                      'USB debugging is a secure setting; tools claiming one-click remote ADB for all models '
                      'are usually fake or malware. These are the real advanced routes:'),
            'steps': [
                'MediaTek (Xiaomi/Realme/Oppo/Vivo/Tecno): power off, hold Vol+/Vol- and plug USB to enter BROM/Preloader; use mtkclient (bkerler/mtkclient) or SP Flash Tool to read/write NVRAM, FRP or firmware. Some models need a DA/auth bypass.',
                'Qualcomm (Xiaomi/Samsung/Oppo): EDL 9008 + model-matching firehose loader + QFIL/QPST; newer Xiaomi/Samsung require authorized accounts or test-point.',
                'Samsung: Download/Odin mode for firmware; FRP removal via ADB only works if debugging was authorized; some models support EDL/test-point services.',
                'FRP/setup lock: use the FRP Unlock tab guides; after reaching the launcher, enable USB debugging normally.',
                'Older devices: known bootloader/recovery exploits (e.g. custom recovery boot via fastboot boot twrp.img) can give root shell without flashing.',
                'Wi-Fi ADB: only possible via Developer options (wireless debugging) or after one authorized USB connection (adb tcpip).',
            ],
            'warn': [
                ('error', 'Exploit/flash operations can permanently brick the device and void warranty; back up NVRAM/EFS first.'),
                ('warning', 'Download exploit tools only from their official repositories; never run random "ADB enabler" EXEs.'),
            ],
            'ack': 'I understand these routes are model-specific and risky, and I will use official tools only.',
            'auto': None,
        },
    }

    def __init__(self, root):
        self.root = root
        self.root.title(f"IMEI Fix & FRP Unlock Tool {self.APP_VERSION}")

        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
        win_w = min(1280, max(1040, sw - 40))
        win_h = min(880, max(660, sh - 70))
        pos_x = max(0, (sw - win_w) // 2)
        pos_y = max(0, (sh - win_h) // 2 - 10)
        root.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        root.minsize(1000, 640)
        root.configure(bg=COLORS['bg'])

        setup_modern_style(root)
        root.protocol("WM_DELETE_WINDOW", self.on_closing)

        self.adb = ADBHelper()
        self.fastboot = FastbootHelper()
        self.repair_manager = RepairManager(
            self.adb, self.fastboot, lambda m, l: self.log(m, l, 'repair'))

        self.log_file = APP_DIR / 'imei_frp_tool.log'
        self.device_info = {}
        self._qcn_path = None
        self._busy = False
        self._closing = False
        self._log_lock = threading.Lock()
        self._log_queue = queue.Queue()
        self.logs = {}
        self.device_info_labels = {}
        self.frp_status_labels = {}
        self.repair_profile_labels = {}

        self.create_ui()
        self.root.after(120, self._drain_logs)
        threading.Thread(target=self._monitor_loop, daemon=True).start()

        self.log(f"Application started ({self.APP_VERSION})", 'success')
        self.log(f"ADB: {self.adb.adb_path or 'not found'} | Fastboot: {self.fastboot.fastboot_path or 'not found'}", 'info')

    # ==================================================================
    # UI scaffolding
    # ==================================================================
    def _card(self, parent, title=None, icon=None, padding=14):
        outer = tk.Frame(parent, bg=COLORS['card'],
                         highlightbackground=COLORS['border'],
                         highlightthickness=1, bd=0)
        if title:
            header = tk.Frame(outer, bg=COLORS['card'])
            header.pack(fill=tk.X, padx=padding, pady=(padding - 4, 6))
            if icon:
                tk.Label(header, text=icon, bg=COLORS['accent_soft'],
                         fg=COLORS['accent'], font=("Segoe UI", 13),
                         width=2, height=1).pack(side=tk.LEFT, padx=(0, 8))
            tk.Label(header, text=title, bg=COLORS['card'],
                     fg=COLORS['header_fg'],
                     font=("Segoe UI", 12, "bold")).pack(side=tk.LEFT)
        body = tk.Frame(outer, bg=COLORS['card'])
        body.pack(fill=tk.BOTH, expand=True, padx=padding,
                  pady=(0, padding))
        return outer, body

    def _make_log_card(self, parent, key, title):
        card = tk.Frame(parent, bg=COLORS['card'],
                        highlightbackground=COLORS['border'],
                        highlightthickness=1, bd=0)
        head = tk.Frame(card, bg=COLORS['card'])
        head.pack(fill=tk.X, padx=12, pady=(10, 4))
        tk.Label(head, text=title, bg=COLORS['card'],
                 fg=COLORS['header_fg'],
                 font=("Segoe UI", 11, "bold")).pack(side=tk.LEFT)

        btns = tk.Frame(head, bg=COLORS['card'])
        btns.pack(side=tk.RIGHT)
        ttk.Button(btns, text="Copy", style='Small.TButton',
                   command=lambda: self.copy_log(key)).pack(side=tk.LEFT, padx=3)
        ttk.Button(btns, text="Save", style='Small.TButton',
                   command=lambda: self.save_log(key)).pack(side=tk.LEFT, padx=3)
        if key == 'all':
            ttk.Button(btns, text="Clear", style='Small.TButton',
                       command=self.clear_log).pack(side=tk.LEFT, padx=3)

        body = tk.Frame(card, bg=COLORS['card'])
        body.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
        txt = scrolledtext.ScrolledText(
            body, wrap=tk.WORD, font=("Consolas", 9),
            bg=COLORS['text_area_bg'], fg=COLORS['text_area_fg'],
            insertbackground=COLORS['text_area_fg'], relief='flat',
            borderwidth=0, highlightthickness=1,
            highlightbackground=COLORS['border'], height=12)
        txt.pack(fill=tk.BOTH, expand=True)
        for level, color in [('INFO', '#334155'), ('CMD', '#1d4ed8'),
                             ('OUT', '#64748b'), ('SUCCESS', '#15803d'),
                             ('ERROR', '#dc2626'), ('WARNING', '#b45309')]:
            txt.tag_config(level, foreground=color)
        txt.configure(state=tk.DISABLED)
        self.logs[key] = txt
        return card, txt

    def create_ui(self):
        root_frame = tk.Frame(self.root, bg=COLORS['bg'])
        root_frame.pack(fill=tk.BOTH, expand=True, padx=14, pady=12)

        self._build_header(root_frame)
        self._build_device_strip(root_frame)

        self.notebook = ttk.Notebook(root_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True, pady=(10, 0))

        self.tab_connect = self.create_connect_tab()
        self.tab_imei = self.create_imei_tab()
        self.tab_frp = self.create_frp_tab()
        self.tab_repair = self.create_repair_tab()
        self.tab_device = self.create_device_tab()
        self.create_log_tab()

        footer = tk.Frame(root_frame, bg=COLORS['bg'])
        footer.pack(fill=tk.X, pady=(8, 0))
        tk.Label(footer,
                 text="For authorized device repair and education only. "
                      "Changing IMEI may be illegal in your country.",
                 bg=COLORS['bg'], fg=COLORS['muted'],
                 font=("Segoe UI", 8)).pack(side=tk.LEFT)
        tk.Label(footer, text=self.APP_VERSION, bg=COLORS['bg'],
                 fg=COLORS['muted'], font=("Segoe UI", 8, "bold")).pack(side=tk.RIGHT)

    def _build_header(self, parent):
        card = tk.Frame(parent, bg=COLORS['card'],
                        highlightbackground=COLORS['border'],
                        highlightthickness=1)
        card.pack(fill=tk.X)

        tk.Label(card, text="🛠", bg=COLORS['accent_soft'],
                 fg=COLORS['accent'], font=("Segoe UI", 20),
                 width=2, height=1).pack(side=tk.LEFT, padx=(14, 12), pady=12)

        titles = tk.Frame(card, bg=COLORS['card'])
        titles.pack(side=tk.LEFT, fill=tk.Y)
        tk.Label(titles, text="IMEI Fix & FRP Unlock Tool",
                 bg=COLORS['card'], fg=COLORS['header_fg'],
                 font=("Segoe UI", 16, "bold")).pack(anchor='w')
        tk.Label(titles,
                 text="Professional  ·  Qualcomm / MediaTek  ·  ADB · Fastboot · EDL · QCN",
                 bg=COLORS['card'], fg=COLORS['muted'],
                 font=("Segoe UI", 9)).pack(anchor='w')

        right = tk.Frame(card, bg=COLORS['card'])
        right.pack(side=tk.RIGHT, padx=14)

        self.progress = ttk.Progressbar(right, mode='indeterminate', length=130)
        self.progress.pack(side=tk.TOP, pady=(0, 8))

        row = tk.Frame(right, bg=COLORS['card'])
        row.pack(side=tk.TOP)
        self.status_label = tk.Label(
            row, text="● Detecting…", bg=COLORS['card_alt'],
            fg=COLORS['muted'], font=("Segoe UI", 9, "bold"),
            padx=12, pady=5)
        self.status_label.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(row, text="⟳  Refresh", style='Primary.TButton',
                   command=self.refresh_device_info).pack(side=tk.LEFT)

    def _build_device_strip(self, parent):
        outer, body = self._card(parent, padding=12)
        outer.pack(fill=tk.X, pady=(10, 0))

        head = tk.Frame(body, bg=COLORS['card'])
        head.pack(fill=tk.X, pady=(0, 8))
        tk.Label(head, text="📟  Device Information", bg=COLORS['card'],
                 fg=COLORS['header_fg'],
                 font=("Segoe UI", 11, "bold")).pack(side=tk.LEFT)
        ttk.Button(head, text="Mode Guide", style='Small.TButton',
                   command=lambda: self._ui(self.show_guide, 'imei_repair', None, None)
                   ).pack(side=tk.RIGHT)

        fields = ['Model', 'Brand', 'Device', 'Android',
                  'Baseband', 'Serial', 'IMEI', 'Root']
        grid = tk.Frame(body, bg=COLORS['card'])
        grid.pack(fill=tk.X)
        for col in range(4):
            grid.columnconfigure(col, weight=1, uniform='chip')
        for i, field in enumerate(fields):
            chip = tk.Frame(grid, bg=COLORS['card_alt'],
                            highlightbackground=COLORS['border'],
                            highlightthickness=1)
            chip.grid(row=i // 4, column=i % 4, sticky='ew', padx=4, pady=3)
            tk.Label(chip, text=field.upper(), bg=COLORS['card_alt'],
                     fg=COLORS['muted'], font=("Segoe UI", 7, "bold")
                     ).pack(anchor='w', padx=10, pady=(5, 0))
            val = tk.Label(chip, text="—", bg=COLORS['card_alt'],
                           fg=COLORS['header_fg'], font=("Segoe UI", 10, "bold"),
                           anchor='w')
            val.pack(anchor='w', padx=10, pady=(0, 5), fill=tk.X)
            self.device_info_labels[field] = val

    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # Tab: Connect (ADB / WiFi ADB / Recovery / Exploit routes)
    # ------------------------------------------------------------------
    def create_connect_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  🔗  Connect  ")
        tab.columnconfigure(1, weight=1)
        tab.rowconfigure(0, weight=1)

        outer, left, canvas = make_scroll_column(tab, width=392)
        outer.grid(row=0, column=0, sticky='nsew', padx=(12, 6), pady=12)
        bind_column_wheel(outer, canvas)

        # 1) Status
        c1, b1 = self._card(left, "Connection Status", "📡")
        c1.pack(fill=tk.X, pady=(0, 10))
        self.connect_status = tk.Label(
            b1, text="Not scanned yet.\nClick Rescan after connecting the phone.",
            bg=COLORS['card_alt'], fg=COLORS['fg'], justify=tk.LEFT,
            anchor='w', font=("Consolas", 9), wraplength=340)
        self.connect_status.pack(fill=tk.X, pady=(0, 8), ipady=6, ipadx=8)
        row = tk.Frame(b1, bg=COLORS['card'])
        row.pack(fill=tk.X)
        ttk.Button(row, text="🔄 Rescan", style='Primary.TButton',
                   command=self.connect_rescan).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))
        ttk.Button(row, text="📖 Enable USB Debugging",
                   command=lambda: self.open_guide_async('usb_debug')
                   ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(4, 0))

        # 2) Wireless ADB pairing
        c2, b2 = self._card(left, "Wireless ADB · Android 11+ Pairing", "📶")
        c2.pack(fill=tk.X, pady=(0, 10))
        tk.Label(b2, text="Pairing address  (e.g. 192.168.1.10:37123)",
                 bg=COLORS['card'], fg=COLORS['muted'],
                 font=("Segoe UI", 8, "bold")).pack(anchor='w')
        self.pair_addr_var = tk.StringVar()
        ttk.Entry(b2, textvariable=self.pair_addr_var,
                  font=("Consolas", 10)).pack(fill=tk.X, pady=(2, 6))
        tk.Label(b2, text="6-digit pairing code",
                 bg=COLORS['card'], fg=COLORS['muted'],
                 font=("Segoe UI", 8, "bold")).pack(anchor='w')
        self.pair_code_var = tk.StringVar()
        ttk.Entry(b2, textvariable=self.pair_code_var,
                  font=("Consolas", 10), width=10).pack(fill=tk.X, pady=(2, 6))
        ttk.Button(b2, text="🔗  Pair Device", style='Primary.TButton',
                   command=self.wifi_pair).pack(fill=tk.X, pady=2)

        tk.Label(b2, text="Main wireless-debugging address (different port)",
                 bg=COLORS['card'], fg=COLORS['muted'],
                 font=("Segoe UI", 8, "bold")).pack(anchor='w', pady=(8, 0))
        self.wifi_addr_var = tk.StringVar()
        ttk.Entry(b2, textvariable=self.wifi_addr_var,
                  font=("Consolas", 10)).pack(fill=tk.X, pady=(2, 6))
        row2 = tk.Frame(b2, bg=COLORS['card'])
        row2.pack(fill=tk.X)
        ttk.Button(row2, text="✅ Connect",
                   command=self.wifi_connect).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))
        ttk.Button(row2, text="🔌 Disconnect",
                   command=self.wifi_disconnect).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(4, 0))
        ttk.Button(b2, text="🔍  Discover Wireless ADB (mDNS)",
                   command=self.mdns_discover).pack(fill=tk.X, pady=(6, 2))
        self.mdns_text = scrolledtext.ScrolledText(
            b2, height=4, wrap=tk.WORD, font=("Consolas", 8),
            bg=COLORS['text_area_bg'], fg=COLORS['text_area_fg'],
            relief='flat', highlightthickness=1,
            highlightbackground=COLORS['border'])
        self.mdns_text.pack(fill=tk.X)
        self.mdns_text.insert('1.0', "mDNS results appear here…")
        self.mdns_text.configure(state=tk.DISABLED)

        # 3) USB -> WiFi one click
        c3, b3 = self._card(left, "USB Cable → Wi-Fi ADB (one click)", "📲")
        c3.pack(fill=tk.X, pady=(0, 10))
        ttk.Button(b3, text="📶  Enable Wi-Fi ADB over USB (tcpip 5555)",
                   command=self.wifi_enable_over_usb).pack(fill=tk.X)
        tk.Label(b3,
                 text="Requires ONE authorized USB connection. The tool switches adbd to TCP "
                      "mode, reads the phone IP and connects over Wi-Fi. Works on most Android 7-13.",
                 bg=COLORS['card'], fg=COLORS['muted'],
                 font=("Segoe UI", 8), wraplength=340, justify=tk.LEFT
                 ).pack(anchor='w', pady=(8, 0))

        # 4) Locked / debugging off routes
        c4, b4 = self._card(left, "Phone Locked / Debugging Off?", "🧭")
        c4.pack(fill=tk.X, pady=(0, 10))
        ttk.Button(b4, text="🔓  FRP / Setup-Lock Bypass",
                   command=lambda: self.notebook.select(self.tab_frp)
                   ).pack(fill=tk.X, pady=2)
        ttk.Button(b4, text="🛠  Recovery / Sideload Guide",
                   command=lambda: self.open_guide_async('recovery_sideload')
                   ).pack(fill=tk.X, pady=2)
        ttk.Button(b4, text="📦  Sideload OTA / update.zip…",
                   command=self.recovery_sideload).pack(fill=tk.X, pady=2)
        ttk.Button(b4, text="⚡  Fastboot / EDL / MediaTek BROM Routes",
                   style='Danger.TButton',
                   command=lambda: self.open_guide_async('exploit_routes')
                   ).pack(fill=tk.X, pady=2)

        # 5) Trusted tools
        c5, b5 = self._card(left, "Trusted Advanced Tools", "🧰")
        c5.pack(fill=tk.X)
        ttk.Button(b5, text="🌐  mtkclient (MediaTek BROM exploit)",
                   command=lambda: self.open_url("https://github.com/bkerler/mtkclient")
                   ).pack(fill=tk.X, pady=2)
        ttk.Button(b5, text="🌐  Android Platform Tools (ADB/Fastboot)",
                   command=lambda: self.open_url("https://developer.android.com/tools/releases/platform-tools")
                   ).pack(fill=tk.X, pady=2)
        ttk.Button(b5, text="🌐  Qualcomm QPST / QFIL info",
                   command=lambda: self.open_url("https://www.qualcomm.com/support")
                   ).pack(fill=tk.X, pady=2)

        log_card, _ = self._make_log_card(tab, 'connect', "🖥  Connection Log")
        log_card.grid(row=0, column=1, sticky='nsew', padx=(6, 12), pady=12)
        return tab

    # ------------------------------------------------------------------
    def create_imei_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  🔢  IMEI Fix  ")
        tab.columnconfigure(1, weight=1)
        tab.rowconfigure(0, weight=1)

        outer, left, canvas = make_scroll_column(tab, width=372)
        outer.grid(row=0, column=0, sticky='nsew', padx=(12, 6), pady=12)
        bind_column_wheel(outer, canvas)

        c1, b1 = self._card(left, "IMEI Generator & Validator", "🔢")
        c1.pack(fill=tk.X, pady=(0, 10))

        tk.Label(b1, text="Brand", bg=COLORS['card'], fg=COLORS['muted'],
                 font=("Segoe UI", 8, "bold")).pack(anchor='w')
        self.brand_var = tk.StringVar(value="Samsung")
        brand_combo = ttk.Combobox(b1, textvariable=self.brand_var,
                                   values=list(SUPPORTED_DEVICES.keys()),
                                   state='readonly')
        brand_combo.pack(fill=tk.X, pady=(2, 8))
        brand_combo.bind('<<ComboboxSelected>>', self.on_brand_change)

        tk.Label(b1, text="IMEI (15 digits)", bg=COLORS['card'],
                 fg=COLORS['muted'], font=("Segoe UI", 8, "bold")).pack(anchor='w')
        self.new_imei_var = tk.StringVar()
        ttk.Entry(b1, textvariable=self.new_imei_var,
                  font=("Consolas", 12)).pack(fill=tk.X, pady=(2, 6))

        row = tk.Frame(b1, bg=COLORS['card'])
        row.pack(fill=tk.X)
        ttk.Button(row, text="🎲 Random", command=self.generate_imei
                   ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))
        ttk.Button(row, text="✓ Validate", command=self.validate_imei
                   ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=4)
        ttk.Button(row, text="📥 Read", command=self.read_imei
                   ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(4, 0))

        self.imei_hint = tk.Label(b1, text="Luhn check runs automatically.",
                                  bg=COLORS['card'], fg=COLORS['muted'],
                                  font=("Segoe UI", 8), wraplength=320,
                                  justify=tk.LEFT)
        self.imei_hint.pack(anchor='w', pady=(6, 0))
        self.new_imei_var.trace_add('write', lambda *_: self._live_imei_hint())

        c2, b2 = self._card(left, "Guided Repair", "🚀")
        c2.pack(fill=tk.X, pady=(0, 10))
        ttk.Button(b2, text="🚀  START GUIDED IMEI REPAIR",
                   style='Success.TButton',
                   command=self.guided_imei_repair).pack(fill=tk.X)
        tk.Label(b2,
                 text="Safe route: verify → root check → partition backup → "
                      "Diag → QCN backup → EDL/QFIL write. Real IMEI writing "
                      "needs a device-matching QCN.",
                 bg=COLORS['card'], fg=COLORS['muted'],
                 font=("Segoe UI", 8), wraplength=320,
                 justify=tk.LEFT).pack(anchor='w', pady=(8, 0))

        c3, b3 = self._card(left, "Supported Models", "📋")
        c3.pack(fill=tk.BOTH, expand=True)
        self.model_text = scrolledtext.ScrolledText(
            b3, wrap=tk.WORD, font=("Consolas", 9), height=8,
            bg=COLORS['text_area_bg'], fg=COLORS['text_area_fg'],
            relief='flat', highlightthickness=1,
            highlightbackground=COLORS['border'])
        self.model_text.pack(fill=tk.BOTH, expand=True)
        self.model_text.configure(state=tk.DISABLED)
        self.on_brand_change()

        log_card, self.imei_log_text = self._make_log_card(
            tab, 'imei', "🖥  IMEI Operation Log")
        log_card.grid(row=0, column=1, sticky='nsew', padx=(6, 12), pady=12)

    # ------------------------------------------------------------------
    def create_frp_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  🔓  FRP Unlock  ")
        tab.columnconfigure(1, weight=1)
        tab.rowconfigure(0, weight=1)

        outer, left, canvas = make_scroll_column(tab, width=372)
        outer.grid(row=0, column=0, sticky='nsew', padx=(12, 6), pady=12)
        bind_column_wheel(outer, canvas)

        c1, b1 = self._card(left, "FRP Status", "🛡")
        c1.pack(fill=tk.X, pady=(0, 10))
        fields = ['Samsung FRP', 'Samsung Knox', 'Xiaomi FRP',
                  'Xiaomi MIUI', 'Google Account']
        for field in fields:
            row = tk.Frame(b1, bg=COLORS['card_alt'])
            row.pack(fill=tk.X, pady=2)
            tk.Label(row, text=field, bg=COLORS['card_alt'],
                     fg=COLORS['muted'], font=("Segoe UI", 9),
                     width=15, anchor='w').pack(side=tk.LEFT, padx=(8, 0), pady=4)
            val = tk.Label(row, text="—", bg=COLORS['card_alt'],
                           fg=COLORS['warning'], font=("Consolas", 9, "bold"),
                           anchor='w')
            val.pack(side=tk.LEFT, padx=8)
            self.frp_status_labels[field] = val
        ttk.Button(b1, text="🔍  Check FRP Status",
                   command=self.check_frp_status).pack(fill=tk.X, pady=(8, 0))

        c2, b2 = self._card(left, "ADB FRP Cleanup", "🔓")
        c2.pack(fill=tk.X, pady=(0, 10))
        tk.Label(b2,
                 text="Works only when USB debugging was authorized before the reset.",
                 bg=COLORS['card'], fg=COLORS['warning'],
                 font=("Segoe UI", 8), wraplength=320, justify=tk.LEFT
                 ).pack(anchor='w', pady=(0, 8))
        for brand, icon in [('samsung', '📘'), ('xiaomi', '📙'), ('generic', '📗')]:
            ttk.Button(b2, text=f"{icon}  {brand.title()} FRP Unlock",
                       command=lambda br=brand: self.frp_adb_unlock(br)
                       ).pack(fill=tk.X, pady=3)

        c3, b3 = self._card(left, "Fastboot FRP Erase", "⚡")
        c3.pack(fill=tk.X)
        ttk.Button(b3, text="🧨  Erase FRP Partition (Fastboot)",
                   style='Danger.TButton',
                   command=self.frp_fastboot_erase).pack(fill=tk.X)
        tk.Label(b3,
                 text="Enters bootloader and runs: fastboot erase frp. "
                      "The bootloader must be accessible; no other partition is touched.",
                 bg=COLORS['card'], fg=COLORS['muted'],
                 font=("Segoe UI", 8), wraplength=320, justify=tk.LEFT
                 ).pack(anchor='w', pady=(8, 0))

        log_card, self.frp_log_text = self._make_log_card(
            tab, 'frp', "🖥  FRP Operation Log")
        log_card.grid(row=0, column=1, sticky='nsew', padx=(6, 12), pady=12)
        return tab

    # ------------------------------------------------------------------
    def create_repair_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  🧰  IMEI Repair  ")
        tab.columnconfigure(1, weight=1)
        tab.rowconfigure(0, weight=1)

        outer, left, canvas = make_scroll_column(tab, width=380)
        outer.grid(row=0, column=0, sticky='nsew', padx=(12, 6), pady=12)
        bind_column_wheel(outer, canvas)

        c1, b1 = self._card(left, "Device Profile", "📟")
        c1.pack(fill=tk.X, pady=(0, 10))
        for field in ['Codename', 'Profile', 'Chipset', 'SoC']:
            row = tk.Frame(b1, bg=COLORS['card'])
            row.pack(fill=tk.X, pady=1)
            tk.Label(row, text=f"{field}:", bg=COLORS['card'],
                     fg=COLORS['muted'], font=("Segoe UI", 9),
                     width=10, anchor='e').pack(side=tk.LEFT)
            val = tk.Label(row, text="—", bg=COLORS['card'],
                           fg=COLORS['info'], font=("Segoe UI", 9, "bold"),
                           anchor='w', wraplength=230, justify=tk.LEFT)
            val.pack(side=tk.LEFT, padx=(6, 0), fill=tk.X, expand=True)
            self.repair_profile_labels[field] = val
        ttk.Button(b1, text="🔍  Detect / Verify Device",
                   style='Primary.TButton',
                   command=self.repair_detect).pack(fill=tk.X, pady=(8, 0))

        c2, b2 = self._card(left, "Repair Input", "🔧")
        c2.pack(fill=tk.X, pady=(0, 10))
        self.repair_imei_var = tk.StringVar()
        ttk.Entry(b2, textvariable=self.repair_imei_var,
                  font=("Consolas", 11)).pack(fill=tk.X, pady=(0, 6))
        ttk.Button(b2, text="⇩  Use IMEI from IMEI Fix tab",
                   command=self.repair_use_imei_tab).pack(fill=tk.X, pady=2)
        self.qcn_label = tk.Label(b2, text="No QCN file selected",
                                  bg=COLORS['card'], fg=COLORS['muted'],
                                  font=("Segoe UI", 8), wraplength=320,
                                  justify=tk.LEFT, anchor='w')
        self.qcn_label.pack(fill=tk.X, pady=(6, 2))
        ttk.Button(b2, text="📄  Select QCN File…",
                   command=self.repair_select_qcn).pack(fill=tk.X, pady=2)

        c3, b3 = self._card(left, "One-Click Flow", "🚀")
        c3.pack(fill=tk.X, pady=(0, 10))
        ttk.Button(b3, text="🚀  ONE-CLICK IMEI REPAIR",
                   style='Success.TButton',
                   command=self.repair_one_click).pack(fill=tk.X)

        c4, b4 = self._card(left, "Repair Tools", "🧰")
        c4.pack(fill=tk.X, pady=(0, 10))
        tools = [
            ("📡 Diag Mode", self.repair_diag, None),
            ("💾 Backup Parts", self.repair_backup, None),
            ("🗄 Backup QCN", self.repair_qcn_backup, None),
            ("↩ Restore", self.repair_restore, None),
            ("🧨 Erase modemst", self.repair_erase_modemst, 'danger'),
            ("⚡ EDL + QCN", self.repair_qcn_import, 'primary'),
            ("📶 Network Fix", self.repair_network_fix, None),
            ("🔋 Charging Fix", self.repair_charging_fix, None),
        ]
        grid = tk.Frame(b4, bg=COLORS['card'])
        grid.pack(fill=tk.X)
        for i, (text, cmd, style) in enumerate(tools):
            st = 'Danger.TButton' if style == 'danger' else (
                'Primary.TButton' if style == 'primary' else 'TButton')
            ttk.Button(grid, text=text, style=st, command=cmd
                       ).grid(row=i // 2, column=i % 2, sticky='ew',
                              padx=3, pady=3)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        c5, b5 = self._card(left, "Backups", "📁")
        c5.pack(fill=tk.X)
        self.backup_path_label = tk.Label(
            b5, text=str(self.repair_manager.backup_dir),
            bg=COLORS['card'], fg=COLORS['muted'], font=("Consolas", 8),
            wraplength=320, justify=tk.LEFT, anchor='w')
        self.backup_path_label.pack(fill=tk.X)
        ttk.Button(b5, text="📂  Open Backup Folder",
                   command=self.open_backup_folder).pack(fill=tk.X, pady=(8, 0))

        log_card, self.repair_log_text = self._make_log_card(
            tab, 'repair', "🖥  Repair Log")
        log_card.grid(row=0, column=1, sticky='nsew', padx=(6, 12), pady=12)
        return tab

    # ------------------------------------------------------------------
    def create_device_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  📲  Device Info  ")
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(1, weight=1)

        actions, ab = self._card(tab, "ADB Device Control", "🎛")
        actions.grid(row=0, column=0, sticky='ew', padx=12, pady=(12, 6))

        row1 = tk.Frame(ab, bg=COLORS['card'])
        row1.pack(fill=tk.X)
        for text, mode in [("🔄 Reboot", 'system'),
                           ("⚙ Bootloader", 'bootloader'),
                           ("🛠 Recovery", 'recovery'),
                           ("🔌 EDL 9008", 'edl')]:
            ttk.Button(row1, text=text,
                       command=lambda m=mode: self.device_reboot(m)
                       ).pack(side=tk.LEFT, padx=3, pady=2)

        shell_row = tk.Frame(ab, bg=COLORS['card'])
        shell_row.pack(fill=tk.X, pady=(10, 0))
        tk.Label(shell_row, text="❯_", bg=COLORS['card'],
                 fg=COLORS['accent'], font=("Consolas", 12, "bold")
                 ).pack(side=tk.LEFT, padx=(2, 6))
        self.shell_var = tk.StringVar()
        entry = ttk.Entry(shell_row, textvariable=self.shell_var,
                          font=("Consolas", 10))
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        entry.bind('<Return>', lambda _e: self.run_shell_command())
        ttk.Button(shell_row, text="Run", style='Primary.TButton',
                   command=self.run_shell_command).pack(side=tk.LEFT, padx=(8, 0))

        detail_card = tk.Frame(tab, bg=COLORS['card'],
                               highlightbackground=COLORS['border'],
                               highlightthickness=1)
        detail_card.grid(row=1, column=0, sticky='nsew', padx=12, pady=(6, 12))
        tk.Label(detail_card, text="📄  Detailed Device Information",
                 bg=COLORS['card'], fg=COLORS['header_fg'],
                 font=("Segoe UI", 11, "bold")).pack(anchor='w', padx=12, pady=(10, 4))
        self.device_detail_text = scrolledtext.ScrolledText(
            detail_card, wrap=tk.WORD, font=("Consolas", 10),
            bg=COLORS['text_area_bg'], fg=COLORS['text_area_fg'],
            insertbackground=COLORS['text_area_fg'], relief='flat',
            highlightthickness=1, highlightbackground=COLORS['border'])
        self.device_detail_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

    # ------------------------------------------------------------------
    def create_log_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  📜  General Log  ")
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(0, weight=1)
        card, _ = self._make_log_card(tab, 'all', "📜  Full Activity Log")
        card.grid(row=0, column=0, sticky='nsew', padx=12, pady=12)

    # ==================================================================
    # Logging (thread safe)
    # ==================================================================
    def log(self, message, level='info', target=None):
        timestamp = datetime.now().strftime("%H:%M:%S")
        entry = f"[{timestamp}] [{str(level).upper()}] {message}\n"
        with self._log_lock:
            try:
                with open(self.log_file, 'a', encoding='utf-8') as f:
                    f.write(entry)
            except Exception:
                pass
        self._log_queue.put((entry, str(level).upper(), target))

    def _drain_logs(self):
        try:
            while True:
                entry, level, target = self._log_queue.get_nowait()
                self._insert_log('all', entry, level)
                if target and target in self.logs:
                    self._insert_log(target, entry, level)
        except queue.Empty:
            pass
        if not self._closing:
            self.root.after(120, self._drain_logs)

    def _insert_log(self, key, entry, level):
        txt = self.logs.get(key)
        if not txt:
            return
        tag = level if level in ('INFO', 'CMD', 'OUT', 'SUCCESS', 'ERROR', 'WARNING') else 'INFO'
        txt.configure(state=tk.NORMAL)
        txt.insert(tk.END, entry, tag)
        txt.see(tk.END)
        txt.configure(state=tk.DISABLED)

    def clear_log(self):
        for txt in self.logs.values():
            txt.configure(state=tk.NORMAL)
            txt.delete('1.0', tk.END)
            txt.configure(state=tk.DISABLED)
        self.log("Logs cleared", 'info')

    def save_log(self, key='all'):
        path = filedialog.asksaveasfilename(
            defaultextension=".log",
            initialfile=f"imei_frp_{key}.log",
            filetypes=[("Log files", "*.log"), ("Text files", "*.txt"), ("All files", "*.*")])
        if path:
            try:
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(self.logs[key].get('1.0', tk.END))
                self.log(f"Log saved: {path}", 'success')
            except Exception as e:
                messagebox.showerror("Save failed", str(e))

    def copy_log(self, key):
        try:
            content = self.logs[key].get('1.0', tk.END)
            self.root.clipboard_clear()
            self.root.clipboard_append(content)
            self.log("Log copied to clipboard", 'info')
        except Exception:
            pass

    # ==================================================================
    # Threading
    # ==================================================================
    def run_task(self, name, fn, on_done=None):
        if self._busy:
            messagebox.showinfo("Please wait", "Another operation is still running.")
            return

        self._busy = True
        self.progress.start(12)
        self._set_pill(f"⏳ {name}…", 'warning')

        def worker():
            result = (False, "Task did not return a result")
            try:
                result = fn()
            except Exception as e:
                import traceback
                traceback.print_exc()
                self.log(f"Unexpected error: {e}", 'error')
                result = (False, str(e))

            def finish():
                self._busy = False
                try:
                    self.progress.stop()
                except Exception:
                    pass
                self.update_mode_pill()
                if on_done:
                    try:
                        on_done(result)
                    except Exception:
                        pass
            self.root.after(0, finish)

        threading.Thread(target=worker, daemon=True).start()

    def _ui(self, fn, *args, **kwargs):
        if threading.current_thread() is threading.main_thread():
            return fn(*args, **kwargs)
        box = {'value': None}
        done = threading.Event()

        def runner():
            try:
                box['value'] = fn(*args, **kwargs)
            except Exception as e:
                box['value'] = None
                print("UI call error:", e)
            finally:
                done.set()

        self.root.after(0, runner)
        done.wait()
        return box['value']

    # ==================================================================
    # Environment / mode detection
    # ==================================================================
    def collect_env(self, check_root=True):
        env = {'adb': [], 'fastboot': [], 'ports': [], 'root': False,
               'props': {}, 'mode': 'NONE', 'states': []}
        try:
            env['adb'] = self.adb.get_devices()
        except Exception:
            env['adb'] = []
        try:
            env['states'] = self.adb.list_devices()
        except Exception:
            env['states'] = []
        try:
            env['fastboot'] = self.fastboot.get_devices()
        except Exception:
            env['fastboot'] = []
        try:
            import serial.tools.list_ports
            for p in serial.tools.list_ports.comports():
                desc = (p.description or '') + ' ' + (p.hwid or '')
                if '9008' in desc or 'QDLoader' in desc:
                    env['ports'].append(('EDL', p.device, p.description))
                elif 'Diag' in desc or 'Diagnostic' in desc:
                    env['ports'].append(('DIAG', p.device, p.description))
        except Exception:
            pass

        if env['adb']:
            d = env['adb'][0]
            for prop in ('ro.product.device', 'ro.product.model',
                         'ro.product.manufacturer', 'ro.build.version.release'):
                try:
                    env['props'][prop] = self.adb.get_prop(prop, d) or ''
                except Exception:
                    env['props'][prop] = ''
            if check_root:
                try:
                    ok, out = self.adb.shell('su -c id', d, timeout=10)
                    env['root'] = bool(ok and 'uid=0' in (out or ''))
                except Exception:
                    env['root'] = False

        if env['fastboot']:
            env['mode'] = 'FASTBOOT'
        elif any(k == 'EDL' for k, _, _ in env['ports']):
            env['mode'] = 'EDL'
        elif any(k == 'DIAG' for k, _, _ in env['ports']):
            env['mode'] = 'DIAG'
        elif env['adb']:
            env['mode'] = 'ADB'
        elif any(state == 'unauthorized' for _s, state in env['states']):
            env['mode'] = 'UNAUTHORIZED'
        elif any(state in ('recovery', 'sideload') for _s, state in env['states']):
            env['mode'] = 'RECOVERY'
        return env

    def _pill_style(self, mode):
        return {
            'ADB': (COLORS['success_soft'], COLORS['success'], "● ADB"),
            'FASTBOOT': (COLORS['accent_soft'], COLORS['info'], "● FASTBOOT"),
            'EDL': (COLORS['danger_soft'], COLORS['error'], "● EDL 9008"),
            'DIAG': (COLORS['warning_soft'], COLORS['warning'], "● DIAG"),
            'UNAUTHORIZED': (COLORS['warning_soft'], COLORS['warning'], "● UNAUTHORIZED"),
            'RECOVERY': (COLORS['accent_soft'], COLORS['info'], "● RECOVERY"),
        }.get(mode, (COLORS['card_alt'], COLORS['muted'], "● No Device"))

    def _set_pill(self, text, kind='muted'):
        colors = {
            'muted': (COLORS['card_alt'], COLORS['muted']),
            'info': (COLORS['accent_soft'], COLORS['info']),
            'success': (COLORS['success_soft'], COLORS['success']),
            'warning': (COLORS['warning_soft'], COLORS['warning']),
            'error': (COLORS['danger_soft'], COLORS['error']),
        }
        bg, fg = colors.get(kind, colors['muted'])
        self.status_label.configure(text=text, bg=bg, fg=fg)

    def update_mode_pill(self, env=None):
        if env is None:
            env = self.collect_env(check_root=False)
        bg, fg, label = self._pill_style(env['mode'])
        extra = ''
        if env['adb']:
            cn = env['props'].get('ro.product.device', '')
            extra = f" · {cn}" if cn else f" · {env['adb'][0]}"
        elif env['fastboot']:
            extra = f" · {env['fastboot'][0]}"
        self.status_label.configure(text=label + extra, bg=bg, fg=fg)

    def _monitor_loop(self):
        while not self._closing:
            time.sleep(6)
            if self._closing or self._busy:
                continue
            try:
                env = self.collect_env(check_root=False)
                self.root.after(0, lambda e=env: self.update_mode_pill(e))
            except Exception:
                pass

    # ==================================================================
    # Mode guide dialog
    # ==================================================================
    def show_guide(self, guide_key, env=None, extra=None):
        guide = self.GUIDES.get(guide_key)
        if not guide:
            return 'continue'
        extra = extra or {}
        env = env or self.collect_env(check_root=False)

        dlg = tk.Toplevel(self.root)
        dlg.title(guide['title'])
        dlg.configure(bg=COLORS['bg'])
        dlg.transient(self.root)
        dlg.grab_set()
        w, h = 620, min(680, self.root.winfo_screenheight() - 90)
        dlg.geometry(f"{w}x{h}")
        dlg.resizable(True, True)

        result = {'value': 'cancel'}
        ack_var = tk.BooleanVar(value=not guide.get('ack'))

        top = tk.Frame(dlg, bg=COLORS['card'],
                       highlightbackground=COLORS['border'], highlightthickness=1)
        top.pack(fill=tk.X, padx=12, pady=(12, 8))
        tk.Label(top, text=guide.get('icon', 'ℹ'), bg=COLORS['accent_soft'],
                 fg=COLORS['accent'], font=("Segoe UI", 18), width=2
                 ).pack(side=tk.LEFT, padx=12, pady=10)
        tbox = tk.Frame(top, bg=COLORS['card'])
        tbox.pack(side=tk.LEFT, fill=tk.X, expand=True, pady=8)
        tk.Label(tbox, text=guide['title'], bg=COLORS['card'],
                 fg=COLORS['header_fg'], font=("Segoe UI", 14, "bold")
                 ).pack(anchor='w')
        tk.Label(tbox, text=guide['badge'], bg=COLORS['accent_soft'],
                 fg=COLORS['info'], font=("Segoe UI", 8, "bold"),
                 padx=8, pady=3).pack(anchor='w', pady=(4, 0))

        body = scrolledtext.ScrolledText(
            dlg, wrap=tk.WORD, font=("Segoe UI", 9),
            bg=COLORS['card'], fg=COLORS['fg'], relief='flat',
            highlightthickness=1, highlightbackground=COLORS['border'])
        body.pack(fill=tk.BOTH, expand=True, padx=12)
        body.tag_config('h', font=("Segoe UI", 10, "bold"),
                        foreground=COLORS['header_fg'], spacing1=8)
        body.tag_config('step', foreground=COLORS['fg'], spacing1=2)
        body.tag_config('warn_error', foreground=COLORS['error'],
                        font=("Segoe UI", 9, "bold"), spacing1=4)
        body.tag_config('warn_warning', foreground=COLORS['warning'], spacing1=4)
        body.tag_config('warn_info', foreground=COLORS['info'], spacing1=4)
        body.tag_config('env', font=("Consolas", 9), foreground=COLORS['muted'])

        body.insert(tk.END, "CURRENT DETECTION\n", 'h')
        env_lines = [
            f"  Mode      : {env['mode']}",
            f"  ADB       : {', '.join(env['adb']) or 'none'}",
            f"  Fastboot  : {', '.join(env['fastboot']) or 'none'}",
            f"  COM ports : {', '.join(f'{k}:{d}' for k, d, _ in env['ports']) or 'none'}",
            f"  Root      : {'yes' if env['root'] else 'no / unknown'}",
        ]
        if env['props']:
            p = env['props']
            env_lines.append(
                f"  Device    : {p.get('ro.product.model','')} "
                f"({p.get('ro.product.device','')}) Android "
                f"{p.get('ro.build.version.release','')}")
        if extra.get('backup'):
            b = extra['backup']
            env_lines.append(
                f"  Backups   : {len(b['files'])} image(s); "
                f"covered: {', '.join(b['covered']) or 'none'}; "
                f"missing: {', '.join(b['missing']) or 'none'}")
        body.insert(tk.END, "\n".join(env_lines) + "\n", 'env')

        body.insert(tk.END, "\nOVERVIEW\n", 'h')
        body.insert(tk.END, guide['intro'] + "\n", 'step')
        body.insert(tk.END, "\nSTEPS\n", 'h')
        for step in guide['steps']:
            body.insert(tk.END, step + "\n", 'step')
        if guide.get('warn'):
            body.insert(tk.END, "\nWARNINGS\n", 'h')
            for level, text in guide['warn']:
                body.insert(tk.END, "⚠ " + text + "\n", f'warn_{level}')
        body.configure(state=tk.DISABLED)

        if guide.get('ack'):
            ack = tk.Checkbutton(dlg, text=guide['ack'], variable=ack_var,
                                 bg=COLORS['bg'], fg=COLORS['fg'],
                                 font=("Segoe UI", 9), wraplength=560,
                                 justify=tk.LEFT, anchor='w')
            ack.pack(fill=tk.X, padx=14, pady=(8, 0))

        btns = tk.Frame(dlg, bg=COLORS['bg'])
        btns.pack(fill=tk.X, padx=12, pady=12)

        def choose(value):
            result['value'] = value
            dlg.destroy()

        ttk.Button(btns, text="Cancel", command=lambda: choose('cancel')
                   ).pack(side=tk.LEFT)
        ttk.Button(btns, text="↻ Re-check",
                   command=lambda: choose('recheck')).pack(side=tk.LEFT, padx=6)
        if guide.get('auto'):
            ttk.Button(btns, text=guide.get('auto_label', 'Auto enter'),
                       command=lambda: choose('auto')
                       ).pack(side=tk.LEFT, padx=6)
        continue_btn = ttk.Button(btns, text="I understand — Continue",
                                 style='Primary.TButton',
                                 command=lambda: choose('continue'))
        continue_btn.pack(side=tk.RIGHT)

        def toggle(*_):
            continue_btn.configure(state=tk.NORMAL if ack_var.get() else tk.DISABLED)
        ack_var.trace_add('write', toggle)
        toggle()

        dlg.update_idletasks()
        dlg.geometry(f"+{self.root.winfo_rootx() + 40}+{self.root.winfo_rooty() + 30}")
        self.root.wait_window(dlg)
        return result['value']

    def guided_flow(self, guide_key, action, extra=None):
        for _attempt in range(4):
            env = self.collect_env()
            decision = self._ui(self.show_guide, guide_key, env, extra)
            if decision in (None, 'cancel'):
                self.log("Operation cancelled by user.", 'warning')
                return False, "Cancelled"
            if decision == 'continue':
                return action(env)
            if decision == 'recheck':
                self.log("Re-checking device mode…", 'info')
                continue
            if decision == 'auto':
                self.auto_enter_mode(guide_key, env)
                continue
        return False, "Mode check attempts exhausted"

    def auto_enter_mode(self, guide_key, env):
        guide = self.GUIDES.get(guide_key, {})
        target = guide.get('auto')
        if target == 'fastboot':
            if env['fastboot']:
                self.log("Already in fastboot mode.", 'success')
                return
            if not env['adb']:
                self.log("No ADB device to reboot. Enter fastboot manually (Vol Down + Power).", 'error')
                return
            self.log("→ adb reboot bootloader", 'cmd')
            self.adb.reboot('bootloader', env['adb'][0])
            self.log("Waiting for fastboot device (up to 60s)…", 'info')
            if self.fastboot.wait_for_device(60):
                self.log("Fastboot device detected.", 'success')
            else:
                self.log("Fastboot not detected. Install bootloader/fastboot driver.", 'error')
        elif target == 'edl':
            if not env['adb'] and not env['fastboot']:
                self.log("No ADB/Fastboot device. Use key combo or test point for EDL.", 'error')
                return
            if env['adb']:
                self.log("→ adb reboot edl", 'cmd')
                self.adb.reboot('edl', env['adb'][0])
            else:
                self.log("→ fastboot oem edl", 'cmd')
                self.fastboot.execute('oem edl')
            time.sleep(8)
            env2 = self.collect_env(check_root=False)
            if env2['mode'] == 'EDL':
                self.log("EDL 9008 port detected.", 'success')
            else:
                self.log("EDL port not visible yet; check Device Manager / driver.", 'warning')

    # ==================================================================
    def refresh_device_info(self):
        self.run_task("Reading device info", self._refresh_worker)

    def _refresh_worker(self):
        env = self.collect_env()
        self.root.after(0, lambda: self.update_mode_pill(env))
        if not env['adb']:
            self.log("No ADB device connected.", 'error')
            self._ui(messagebox.showwarning, "No Device",
                     "No ADB device found.\n\n"
                     "1) Connect USB and enable USB debugging\n"
                     "2) Accept the RSA prompt\n"
                     "3) Install the OEM USB driver\n\n"
                     "For fastboot/EDL operations use the IMEI Repair tab guides.")
            return False, "No device"

        device = env['adb'][0]
        info = self.adb.get_device_info(device)
        self.device_info = info

        def apply_labels():
            mapping = {
                'Model': info.get('model', '—'),
                'Brand': info.get('manufacturer', '—'),
                'Device': info.get('device', '—'),
                'Android': info.get('android_version', '—'),
                'Baseband': info.get('baseband', '—'),
                'Serial': info.get('serial', '—'),
                'IMEI': info.get('imei', '—'),
                'Root': 'Yes' if info.get('root') else 'No',
            }
            for k, v in mapping.items():
                if k in self.device_info_labels:
                    self.device_info_labels[k].config(text=v or '—')
            detail = "=" * 64 + "\nDETAILED DEVICE INFORMATION\n" + "=" * 64 + "\n\n"
            for k, v in info.items():
                detail += f"{k.upper():16}: {v}\n"
            detail += "\n" + "=" * 64 + "\nADB DEVICE PROPS (selected)\n" + "=" * 64 + "\n"
            for prop, val in env['props'].items():
                detail += f"{prop:38}: {val}\n"
            self.device_detail_text.delete('1.0', tk.END)
            self.device_detail_text.insert('1.0', detail)

        self.root.after(0, apply_labels)
        self.log(f"Device: {info.get('model')} ({info.get('device')})", 'success')
        return True, "Device info refreshed"

    # ==================================================================
    # Connect tab handlers
    # ==================================================================
    def open_url(self, url):
        try:
            import webbrowser
            webbrowser.open(url)
            self.log(f"Opened {url}", 'info', 'connect')
        except Exception as e:
            messagebox.showerror("Open URL", str(e))

    def open_guide_async(self, key, extra=None):
        def task():
            env = self.collect_env(check_root=False)
            self._ui(self.show_guide, key, env, extra)
            return True, "guide"
        self.run_task("Opening guide", task)

    def connect_rescan(self):
        def task():
            env = self.collect_env()
            states = []
            try:
                states = self.adb.list_devices()
            except Exception:
                states = []

            lines = []
            if states:
                for serial, state in states:
                    lines.append(f"ADB  : {serial}  [{state}]")
            else:
                lines.append("ADB  : no device")
            lines.append(f"FB   : {', '.join(env['fastboot']) or 'none'}")
            if env['ports']:
                for kind, dev, desc in env['ports']:
                    lines.append(f"PORT : {kind} {dev} ({desc[:40]})")
            else:
                lines.append("PORT : no EDL/Diag COM port")
            lines.append(f"ROOT : {'yes' if env['root'] else 'no / unknown'}")
            if env['props']:
                p = env['props']
                lines.append(
                    f"PHONE: {p.get('ro.product.model','')} "
                    f"({p.get('ro.product.device','')}) "
                    f"Android {p.get('ro.build.version.release','')}")
            text = "\n".join(lines)

            def apply_ui():
                self.connect_status.config(text=text)
                self.update_mode_pill(env)
            self.root.after(0, apply_ui)
            self.log("Connection rescan:\n" + text, 'info', 'connect')

            if any(s == 'unauthorized' for _, s in states):
                self.log("Device is UNAUTHORIZED: accept the RSA prompt on the phone.",
                         'warning', 'connect')
            return True, "rescanned"
        self.run_task("Rescanning connections", task)

    def wifi_pair(self):
        addr = self.pair_addr_var.get().strip()
        code = self.pair_code_var.get().strip()
        if not addr:
            messagebox.showwarning("Pair", "Enter the pairing IP:PORT from the phone.")
            return

        def task():
            self.log(f"$ adb pair {addr} {'******' if code else ''}", 'cmd', 'connect')
            ok, out = self.adb.pair(addr, code or None)
            self.log((out or '').strip()[:500],
                     'success' if ok else 'error', 'connect')
            if ok and ('Successfully paired' in (out or '') or 'paired' in (out or '').lower()):
                self._ui(messagebox.showinfo, "Paired",
                         "Pairing successful.\nNow enter the main wireless-debugging "
                         "IP:PORT and click Connect.")
            else:
                self._ui(messagebox.showerror, "Pairing failed",
                         (out or 'Unknown error')[:400] +
                         "\n\nCheck the code and that both devices are on the same Wi-Fi.")
            return ok, "pair"
        self.run_task("Wireless pairing", task)

    def wifi_connect(self):
        addr = self.wifi_addr_var.get().strip()
        if not addr:
            messagebox.showwarning("Connect", "Enter the wireless-debugging IP:PORT.")
            return

        def task():
            self.log(f"$ adb connect {addr}", 'cmd', 'connect')
            ok, out = self.adb.connect(addr)
            self.log((out or '').strip()[:300],
                     'success' if ok and 'connected' in (out or '') else 'warning',
                     'connect')
            if ok and 'connected' in (out or ''):
                self._ui(messagebox.showinfo, "Connected", f"Wireless ADB connected to {addr}")
            else:
                self._ui(messagebox.showerror, "Connect failed",
                         (out or 'Unknown error')[:300])
            return ok, "connect"
        self.run_task("Wireless connect", task)

    def wifi_disconnect(self):
        addr = self.wifi_addr_var.get().strip() or None

        def task():
            ok, out = self.adb.disconnect(addr)
            self.log((out or '').strip()[:200], 'info', 'connect')
            return ok, "disconnect"
        self.run_task("Disconnecting", task)

    def mdns_discover(self):
        def task():
            services = self.adb.mdns_services()

            def fill():
                self.mdns_text.configure(state=tk.NORMAL)
                self.mdns_text.delete('1.0', tk.END)
                if not services:
                    self.mdns_text.insert(tk.END,
                                         "No mDNS services. Open the wireless-debugging "
                                         "pairing screen on the phone and retry.")
                else:
                    for s in services:
                        self.mdns_text.insert(tk.END, f"{s['type']:28} {s['addr']}\n")
                        if 'pairing' in s['type'] and not self.pair_addr_var.get():
                            self.pair_addr_var.set(s['addr'])
                        if 'connect' in s['type'] and not self.wifi_addr_var.get():
                            self.wifi_addr_var.set(s['addr'])
                self.mdns_text.configure(state=tk.DISABLED)
            self.root.after(0, fill)
            self.log(f"mDNS services found: {len(services)}", 'info', 'connect')
            return True, "mdns"
        self.run_task("mDNS discovery", task)

    def wifi_enable_over_usb(self):
        def task():
            devices = self.adb.get_devices()
            if not devices:
                self._ui(messagebox.showerror, "No USB ADB",
                         "This needs ONE authorized USB connection first.\n"
                         "Use the Wireless ADB pairing card if USB debugging is unavailable.")
                return False, "no usb adb"
            device = devices[0]
            self.log("$ adb tcpip 5555", 'cmd', 'connect')
            ok, out = self.adb.tcpip(5555, device)
            self.log((out or '').strip()[:200], 'out' if ok else 'error', 'connect')
            ip = self.adb.get_wifi_ip(device)
            if not ip:
                self.log("Could not read Wi-Fi IP. Ensure Wi-Fi is connected.", 'error', 'connect')
                return False, "no ip"
            self.log(f"Phone Wi-Fi IP: {ip}", 'success', 'connect')
            time.sleep(2)
            ok2, out2 = self.adb.connect(f"{ip}:5555")
            self.log((out2 or '').strip()[:200],
                     'success' if ok2 else 'warning', 'connect')
            if ok2 and 'connected' in (out2 or ''):
                self.root.after(0, lambda: self.wifi_addr_var.set(f"{ip}:5555"))
                self._ui(messagebox.showinfo, "Wi-Fi ADB Enabled",
                         f"Connected over Wi-Fi at {ip}:5555.\n"
                         "You can unplug the USB cable now.")
            return ok2, "tcpip wifi"
        self.run_task("Enabling Wi-Fi ADB", task)

    def recovery_sideload(self):
        package = filedialog.askopenfilename(
            title="Select signed update.zip / OTA package",
            filetypes=[("OTA package", "*.zip"), ("All files", "*.*")])
        if not package:
            return

        def action(env):
            states = []
            try:
                states = self.adb.list_devices()
            except Exception:
                pass
            if not any(state == 'sideload' for _s, state in states):
                self._ui(messagebox.showerror, "Not in sideload mode",
                         "Boot recovery and choose 'Apply update from ADB' first,\n"
                         "then run Sideload again.")
                return False, "not sideload"
            self.log(f"$ adb sideload {package}", 'cmd', 'connect')
            ok, out = self.adb.sideload(package)
            self.log((out or '').strip()[-800:],
                     'success' if ok else 'error', 'connect')
            self._ui(messagebox.showinfo if ok else messagebox.showerror,
                     "Sideload", "Sideload finished." if ok else "Sideload failed. See the log.")
            return ok, "sideload"

        self.run_task("ADB sideload",
                      lambda: self.guided_flow('recovery_sideload', action))

    # ==================================================================
    def on_brand_change(self, event=None):
        brand = self.brand_var.get()
        data = SUPPORTED_DEVICES.get(brand, {})
        self.model_text.configure(state=tk.NORMAL)
        self.model_text.delete('1.0', tk.END)
        self.model_text.insert(tk.END, f"{brand} series: {', '.join(data.get('series', []))}\n")
        self.model_text.insert(tk.END, f"Chipsets: {', '.join(data.get('chipsets', []))}\n\n")
        self.model_text.insert(tk.END, "Example model codes:\n")
        for m in data.get('models', []):
            self.model_text.insert(tk.END, f"  • {m}\n")
        self.model_text.configure(state=tk.DISABLED)

    def _live_imei_hint(self):
        value = self.new_imei_var.get().strip()
        if not value:
            self.imei_hint.config(text="Luhn check runs automatically.", fg=COLORS['muted'])
        elif len(value) != 15 or not value.isdigit():
            self.imei_hint.config(text="IMEI must be exactly 15 digits.", fg=COLORS['warning'])
        else:
            ok, msg = IMEIManager(self.adb, self.fastboot).validate_imei(value)
            self.imei_hint.config(text=("✓ Valid IMEI (Luhn passed)" if ok else "✗ " + msg),
                                  fg=COLORS['success'] if ok else COLORS['error'])

    def generate_imei(self):
        imei = IMEIManager(self.adb, self.fastboot).generate_valid_imei()
        self.new_imei_var.set(imei)
        self.log(f"Random valid IMEI generated: {imei}", 'success', 'imei')

    def validate_imei(self):
        value = self.new_imei_var.get().strip()
        ok, msg = IMEIManager(self.adb, self.fastboot).validate_imei(value)
        self.log(f"Validate {value or '(empty)'}: {msg}",
                 'success' if ok else 'error', 'imei')
        if ok:
            messagebox.showinfo("Valid IMEI", f"IMEI passes the Luhn check:\n{value}")
        else:
            messagebox.showerror("Invalid IMEI", msg)

    def read_imei(self):
        def task():
            devices = self.adb.get_devices()
            if not devices:
                self._ui(messagebox.showerror, "No Device", "Connect a device with USB debugging.")
                return False, "No device"
            imei = self.adb.get_imei(devices[0])
            if imei:
                self.root.after(0, lambda: self.new_imei_var.set(imei))
                self.log(f"Read IMEI: {imei}", 'success', 'imei')
                return True, imei
            self.log("IMEI could not be read (restricted on Android 10+). Use QCN/device box.", 'warning', 'imei')
            self._ui(messagebox.showwarning, "IMEI Hidden",
                     "Android 10+ restricts IMEI reading for normal ADB.\n"
                     "Use the QCN/EDL route in the IMEI Repair tab.")
            return False, "IMEI restricted"
        self.run_task("Reading IMEI", task)

    def guided_imei_repair(self):
        imei = self.new_imei_var.get().strip()
        if imei:
            ok, msg = IMEIManager(self.adb, self.fastboot).validate_imei(imei)
            if not ok:
                messagebox.showerror("Invalid IMEI", msg)
                return
        self.repair_imei_var.set(imei)
        self.notebook.select(self.tab_repair)
        self.repair_one_click()

    # ==================================================================
    def check_frp_status(self):
        def task():
            devices = self.adb.get_devices()
            if not devices:
                self.log("No ADB device for FRP status.", 'error', 'frp')
                return False, "No device"
            status = FRPUnlocker(self.adb, self.fastboot).check_frp_status(devices[0])

            def apply_ui():
                for k, v in status.items():
                    if k in self.frp_status_labels:
                        self.frp_status_labels[k].config(text=v or '—')
            self.root.after(0, apply_ui)
            self.log("FRP status checked.", 'success', 'frp')
            return True, "ok"
        self.run_task("Checking FRP status", task)

    def frp_adb_unlock(self, brand):
        def action(env):
            device = env['adb'][0]
            groups = FRP_METHODS.get(brand, {})
            total = accepted = 0
            for group, commands in groups.items():
                if group == 'fastboot':
                    continue
                self.log(f"— {group.replace('_', ' ').title()} —", 'info', 'frp')
                for cmd in commands:
                    if '{' in cmd:
                        self.log(f"Skip template command: {cmd}", 'warning', 'frp')
                        continue
                    total += 1
                    self.log(f"$ {cmd}", 'cmd', 'frp')
                    ok, out = self.adb.shell(cmd, device, timeout=20)
                    if ok:
                        accepted += 1
                        self.log("  accepted", 'success', 'frp')
                    else:
                        lines = (out or '').strip().splitlines()
                        self.log("  " + (lines[-1][:160] if lines else 'failed'),
                                 'warning', 'frp')
            self.log(f"FRP cleanup finished: {accepted}/{total} commands accepted.",
                     'success' if accepted else 'warning', 'frp')
            self._ui(messagebox.showinfo, "FRP Cleanup",
                     f"{accepted}/{total} commands accepted.\n"
                     "Reboot the phone and check the setup screen.\n"
                     "If the lock remains, use Fastboot FRP Erase.")
            return accepted > 0, f"{accepted}/{total}"

        self.run_task(f"{brand.title()} FRP unlock",
                      lambda: self.guided_flow('frp_adb', action, {'brand': brand}))

    def frp_fastboot_erase(self):
        def action(env):
            if not env['fastboot']:
                self._ui(messagebox.showerror, "Fastboot Missing",
                         "Device is not in fastboot mode. Use the automatic reboot button.")
                return False, "No fastboot"
            self.log("$ fastboot erase frp", 'cmd', 'frp')
            ok, out = self.fastboot.erase('frp')
            self.log((out or '').strip()[:400], 'out' if ok else 'error', 'frp')
            if ok:
                self.log("FRP partition erased. Rebooting…", 'success', 'frp')
                self.fastboot.reboot()
                self._ui(messagebox.showinfo, "FRP Erased",
                         "FRP partition erased and phone is rebooting.")
            else:
                self._ui(messagebox.showerror, "Erase Failed",
                         "fastboot erase frp failed. See the FRP log.")
            return ok, "frp erased" if ok else "erase failed"

        self.run_task("Fastboot FRP erase",
                      lambda: self.guided_flow('frp_fastboot', action))

    # ==================================================================
    def _repair_device(self):
        devices = self.adb.get_devices()
        if not devices:
            messagebox.showerror("No Device", "No ADB device connected!")
            return None
        return devices[0]

    def repair_detect(self):
        def task():
            env = self.collect_env()
            if not env['adb']:
                self._ui(messagebox.showerror, "No Device", "Connect an ADB device first.")
                return False, "No device"
            device = env['adb'][0]
            key, profile, codename, soc = self.repair_manager.detect_profile(device)

            def apply_ui():
                vals = {'Codename': codename or '—',
                        'Profile': profile.get('name', '—'),
                        'Chipset': profile.get('chipset', '—'),
                        'SoC': soc or profile.get('soc', '—')}
                for k, v in vals.items():
                    if k in self.repair_profile_labels:
                        self.repair_profile_labels[k].config(text=v)
            self.root.after(0, apply_ui)
            self.log(f"Detected {codename} → {key} ({profile.get('name')})",
                     'success', 'repair')
            self.log(f"Method: {profile.get('imei_method')} | {profile.get('notes')}",
                     'info', 'repair')
            return True, key
        self.run_task("Detecting device", task)

    def repair_use_imei_tab(self):
        value = self.new_imei_var.get().strip()
        if value:
            self.repair_imei_var.set(value)
            self.log(f"IMEI copied from IMEI Fix tab: {value}", 'info', 'repair')
        else:
            messagebox.showwarning("No IMEI", "Generate or enter an IMEI in the IMEI Fix tab first.")

    def repair_select_qcn(self):
        path = filedialog.askopenfilename(
            title="Select QCN file",
            filetypes=[("QCN files", "*.qcn"), ("All files", "*.*")])
        if path:
            self._qcn_path = path
            self.qcn_label.config(text="📄 " + path, fg=COLORS['success'])
            self.log(f"QCN selected: {path}", 'success', 'repair')

    def _profile_for_env(self, env):
        if env['adb']:
            return self.repair_manager.detect_profile(env['adb'][0])
        return None, DEVICE_PROFILES['generic_qualcomm'], '', ''

    def _backup_overview(self, profile):
        folder = self.repair_manager.backup_dir
        files = sorted(folder.glob('*.img')) if folder.exists() else []
        covered, missing = [], []
        for part in profile.get('partitions', []):
            if list(folder.glob(f"{part}_*.img")):
                covered.append(part)
            else:
                missing.append(part)
        return {'folder': folder, 'files': files,
                'covered': covered, 'missing': missing}

    def repair_diag(self):
        def action(env):
            if not env['adb']:
                self._ui(messagebox.showerror, "No ADB", "Diag mode needs ADB + root.")
                return False, "No adb"
            ok = self.repair_manager.enable_diag_mode(env['adb'][0])
            self._ui(messagebox.showinfo, "Diag Mode",
                     "Diag commands sent. Check Device Manager for the Diag COM port."
                     if ok else "Diag could not be enabled (root / firmware restriction).")
            return ok, "diag"
        self.run_task("Enable Diag", lambda: self.guided_flow('diag', action))

    def repair_backup(self):
        def action(env):
            if not env['adb']:
                self._ui(messagebox.showerror, "No ADB", "Partition backup needs ADB + root.")
                return False, "No adb"
            _k, profile, _c, _s = self._profile_for_env(env)
            ok = self.repair_manager.backup_partitions(profile, env['adb'][0])
            self._ui(messagebox.showinfo, "Backup",
                     "Partition backup finished. See the Repair Log."
                     if ok else "Backup failed — root is required.")
            return ok, "backup"
        self.run_task("Backup partitions",
                      lambda: self.guided_flow('partition_backup', action))

    def repair_qcn_backup(self):
        def action(env):
            ok = self.repair_manager.backup_qcn(env['adb'][0] if env['adb'] else None)
            self._ui(messagebox.showinfo, "QCN Backup",
                     "Follow the QFIL steps in the Repair Log." if ok else "QCN backup failed.")
            return ok, "qcn backup"
        self.run_task("QCN backup guide",
                      lambda: self.guided_flow('qcn_backup', action))

    def repair_restore(self):
        def action(env):
            _k, profile, _c, _s = self._profile_for_env(env)
            backup = self._backup_overview(profile)
            if not backup['files']:
                self._ui(messagebox.showerror, "No Backup",
                         "No .img backups found in the backup folder.")
                return False, "No backup"
            ok = self.repair_manager.restore_partitions(
                profile, device=env['adb'][0] if env['adb'] else None)
            self._ui(messagebox.showinfo, "Restore",
                     "Restore finished." if ok else "Restore failed. See the log.")
            return ok, "restore"
        self.run_task("Restore backup",
                      lambda: self.guided_flow('restore', action))

    def repair_erase_modemst(self):
        def action(env):
            if not env['fastboot']:
                self._ui(messagebox.showerror, "Fastboot Missing",
                         "Use the automatic reboot button in the guide.")
                return False, "No fastboot"
            for part in ['modemst1', 'modemst2']:
                self.log(f"$ fastboot erase {part}", 'cmd', 'repair')
                ok, out = self.fastboot.erase(part)
                self.log((out or '').strip()[:300],
                         'success' if ok else 'error', 'repair')
                if not ok:
                    return False, f"erase {part} failed"
            self.log("modemst1/modemst2 erased. Restore QCN immediately.", 'success', 'repair')
            self._ui(messagebox.showwarning, "Erased",
                     "modemst1/modemst2 erased.\nNow restore the QCN / partition backup.")
            return True, "erased"

        def pre():
            env = self.collect_env()
            _k, profile, _c, _s = self._profile_for_env(env)
            backup = self._backup_overview(profile)
            return self.guided_flow('erase_modemst', action, {'backup': backup})
        self.run_task("Erase modemst", pre)

    def repair_qcn_import(self):
        qcn = self._qcn_path

        def action(env):
            ok = self.repair_manager.import_qcn_edl(
                qcn, env['adb'][0] if env['adb'] else None)
            self._ui(messagebox.showinfo, "EDL + QCN",
                     "Follow the QFIL steps in the Repair Log." if ok else "Failed.")
            return ok, "edl qcn"
        self.run_task("EDL + QCN import",
                      lambda: self.guided_flow('qcn_write', action))

    def repair_network_fix(self):
        def action(env):
            if not env['adb']:
                self._ui(messagebox.showerror, "No ADB", "Network fix needs ADB.")
                return False, "No adb"
            ok = self.repair_manager.network_fix(env['adb'][0])
            self._ui(messagebox.showinfo, "Network Fix",
                     "Network reset commands applied. Reboot recommended."
                     if ok else "Network fix failed.")
            return ok, "network"
        self.run_task("Network fix",
                      lambda: self.guided_flow('network', action))

    def repair_charging_fix(self):
        def action(env):
            if not env['adb']:
                self._ui(messagebox.showerror, "No ADB", "Charging fix needs ADB.")
                return False, "No adb"
            ok = self.repair_manager.charging_fix(env['adb'][0])
            self._ui(messagebox.showinfo, "Charging Fix",
                     "Battery stats reset. Do a full charge cycle."
                     if ok else "Charging fix failed.")
            return ok, "charging"
        self.run_task("Charging fix",
                      lambda: self.guided_flow('charging', action))

    def repair_one_click(self):
        devices = self.adb.get_devices()
        if not devices:
            messagebox.showerror("No Device", "No ADB device connected!")
            return
        device = devices[0]
        new_imei = self.repair_imei_var.get().strip()
        if new_imei:
            valid, vmsg = self.repair_manager.validate_imei(new_imei)
            if not valid:
                messagebox.showerror("Invalid IMEI", vmsg)
                return

        def action(env):
            _k, profile, codename, _soc = self.repair_manager.detect_profile(device)
            expected = codename if _k == 'tucana' else None
            ok, msg = self.repair_manager.one_click_repair(
                new_imei=new_imei or None,
                expected_codename=expected,
                qcn_path=self._qcn_path,
                device=device)
            if ok:
                self._ui(messagebox.showinfo, "One-Click Repair", msg)
            else:
                self._ui(messagebox.showerror, "One-Click Repair", msg)
            return ok, msg

        self.run_task("One-click IMEI repair",
                      lambda: self.guided_flow('imei_repair', action))

    # ==================================================================
    def device_reboot(self, mode):
        labels = {'system': 'System', 'bootloader': 'Bootloader',
                  'recovery': 'Recovery', 'edl': 'EDL 9008'}

        def task():
            env = self.collect_env(check_root=False)
            if mode == 'edl':
                decision = self._ui(self.show_guide, 'enter_edl', env, None)
                if decision == 'cancel':
                    return False, "cancelled"
                if decision == 'auto':
                    self.auto_enter_mode('enter_edl', env)
                return True, "edl"
            if not env['adb']:
                self._ui(messagebox.showerror, "No Device", "No ADB device connected.")
                return False, "No device"
            self.log(f"→ adb reboot {mode}", 'cmd')
            self.adb.reboot(mode, env['adb'][0])
            self.log(f"Reboot command sent: {labels[mode]}", 'success')
            return True, mode
        self.run_task(f"Reboot {labels[mode]}", task)

    def run_shell_command(self):
        cmd = self.shell_var.get().strip()
        if not cmd:
            return

        def task():
            devices = self.adb.get_devices()
            if not devices:
                self._ui(messagebox.showerror, "No Device", "No ADB device connected.")
                return False, "No device"
            self.log(f"$ {cmd}", 'cmd')
            ok, out = self.adb.shell(cmd, devices[0], timeout=60)
            output = (out or '').strip()
            self.log(output[:2000] if output else "(no output)",
                     'out' if ok else 'error')

            def append_detail():
                self.device_detail_text.insert(tk.END, f"\n$ {cmd}\n{output}\n")
                self.device_detail_text.see(tk.END)
            self.root.after(0, append_detail)
            self.shell_var.set('')
            return ok, "shell"
        self.run_task("Shell command", task)

    # ==================================================================
    def open_backup_folder(self):
        folder = self.repair_manager.backup_dir
        try:
            folder.mkdir(exist_ok=True)
            os.startfile(str(folder))
        except Exception as e:
            messagebox.showerror("Open folder", str(e))

    def on_closing(self):
        if self._busy:
            if not messagebox.askokcancel(
                    "Operation running",
                    "An operation is still running. Force quit anyway?"):
                return
        self._closing = True
        try:
            self.root.destroy()
        except Exception:
            pass



def main():
    root = tk.Tk()
    app = IMEIFRPToolApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
