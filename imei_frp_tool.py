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
import zipfile
import tempfile
import webbrowser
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

CONFIG_PATH = APP_DIR / 'config.json'


def load_app_config():
    try:
        return json.loads(CONFIG_PATH.read_text(encoding='utf-8'))
    except Exception:
        return {}


def save_app_config(cfg):
    try:
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding='utf-8')
    except Exception:
        pass


def normalize_text(text):
    import unicodedata
    text = unicodedata.normalize('NFKD', str(text))
    text = text.encode('ascii', 'ignore').decode('ascii')
    return ' '.join(re.sub(r'[^a-z0-9]+', ' ', text.lower()).split())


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

try:
    from lang_tr import TR as TR_STRINGS
except Exception:
    TR_STRINGS = {}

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


# Global registry of scrollable canvases (one per side panel / wizard column).
# A single application-wide wheel dispatcher routes events to the canvas under
# the pointer — this avoids per-widget recursive bindings that miss dynamically
# created cards and cause stuck/jumpy scrolling.
SCROLL_CANVASES = []


def bind_column_wheel(outer, canvas):
    """Register a scroll column for the global wheel / middle-drag dispatcher."""
    if canvas not in SCROLL_CANVASES:
        SCROLL_CANVASES.append(canvas)
    canvas._wheel_acc = 0.0


def _widget_or_ancestor_class(widget, class_name):
    w = widget
    while w is not None:
        try:
            if w.winfo_class() == class_name:
                return w
        except Exception:
            return None
        w = getattr(w, 'master', None)
    return None


def _scroll_canvas_under_pointer(root, x_root, y_root):
    try:
        w = root.winfo_containing(x_root, y_root)
    except Exception:
        return None, None
    if w is None:
        return None, None
    # Let real multi-line text areas scroll natively.
    if _widget_or_ancestor_class(w, 'Text') is not None:
        return None, w
    cur = w
    while cur is not None:
        if cur in SCROLL_CANVASES:
            return cur, w
        cur = getattr(cur, 'master', None)
    return None, w


def setup_global_scrolling(root):
    """Install the single wheel + middle-button drag-pan handlers app-wide."""
    drag = {'active': False, 'y': 0, 'acc': 0.0, 'canvas': None}

    def on_wheel(event):
        canvas, _w = _scroll_canvas_under_pointer(root, event.x_root, event.y_root)
        if canvas is None:
            return  # Text/log widgets handle themselves
        try:
            canvas._wheel_acc = getattr(canvas, '_wheel_acc', 0.0) - event.delta / 120.0
            steps = int(canvas._wheel_acc)
            if steps != 0:
                canvas.yview_scroll(steps * 3, 'units')
                canvas._wheel_acc -= steps
            return 'break'
        except Exception:
            return None

    def on_mid_press(event):
        canvas, _w = _scroll_canvas_under_pointer(root, event.x_root, event.y_root)
        if canvas is None:
            return
        drag.update(active=True, y=event.y_root, acc=0.0, canvas=canvas)
        try:
            canvas.configure(cursor='fleur')
        except Exception:
            pass

    def on_mid_motion(event):
        if not drag['active'] or drag['canvas'] is None:
            return
        dy = event.y_root - drag['y']
        drag['y'] = event.y_root
        try:
            # Content pixel distance -> canvas units approximation via frac.
            top, bottom = drag['canvas'].yview()
            region = drag['canvas'].bbox('all')
            if region and region[3] > 0:
                frac = dy / max(region[3], 1)
                drag['canvas'].yview_moveto(max(0.0, top - frac * 1.4))
        except Exception:
            pass

    def on_mid_release(_event):
        if drag['canvas'] is not None:
            try:
                drag['canvas'].configure(cursor='')
            except Exception:
                pass
        drag.update(active=False, canvas=None)

    root.bind_all('<MouseWheel>', on_wheel, add='+')
    root.bind_all('<ButtonPress-2>', on_mid_press, add='+')
    root.bind_all('<B2-Motion>', on_mid_motion, add='+')
    root.bind_all('<ButtonRelease-2>', on_mid_release, add='+')


def scroll_widget_into_view(canvas, widget):
    """Scroll a registered column so `widget`'s top is near the viewport top."""
    try:
        canvas.update_idletasks()
        inner = canvas.winfo_children()[0]
        wy = widget.winfo_rooty() - inner.winfo_rooty()
        canvas.yview_moveto(max(0.0, (wy - 8) / max(inner.winfo_height(), 1)))
    except Exception:
        pass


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

    # ---- Notebook tabs: flat equal-aligned segmented pills, no offset ----
    TAB_BG = '#e7ecf4'
    TAB_BORDER = '#d7deea'
    style.configure('TNotebook', background=c['bg'], borderwidth=0,
                    tabmargins=(12, 10, 12, 0), bordercolor=c['bg'],
                    lightcolor=c['bg'], darkcolor=c['bg'])
    style.configure('TNotebook.Tab',
                    background=TAB_BG, foreground='#5b6b82',
                    padding=(16, 8), font=('Segoe UI', 9, 'bold'),
                    borderwidth=1, focusthickness=0,
                    bordercolor=TAB_BORDER, lightcolor=TAB_BORDER,
                    darkcolor=TAB_BORDER)
    # Identical padding/borders in EVERY state -> selected tab never shifts down.
    style.map('TNotebook.Tab',
              background=[('selected', c['accent']),
                          ('active', '#f2f6fd'),
                          ('!selected', TAB_BG)],
              foreground=[('selected', '#ffffff'),
                          ('active', '#1e293b'),
                          ('!selected', '#5b6b82')],
              bordercolor=[('selected', c['accent']),
                            ('active', TAB_BORDER),
                            ('!selected', TAB_BORDER)],
              lightcolor=[('selected', c['accent']),
                          ('!selected', TAB_BORDER)],
              darkcolor=[('selected', c['accent']),
                         ('!selected', TAB_BORDER)],
              padding=[('selected', (16, 8)), ('active', (16, 8)),
                       ('!selected', (16, 8))],
              expand=[('selected', (0, 0, 0, 0)), ('!selected', (0, 0, 0, 0))],
              focuscolor=[('selected', c['accent']), ('!selected', TAB_BG)])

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

    # Treeview (Partition Manager table)
    style.configure('Treeview',
                    background='#ffffff', fieldbackground='#ffffff',
                    foreground='#0f172a', rowheight=26, borderwidth=0,
                    font=('Consolas', 9))
    style.configure('Treeview.Heading',
                    background='#eef2f7', foreground='#0f172a',
                    font=('Segoe UI', 9, 'bold'), relief='flat', padding=(6, 5))
    style.map('Treeview',
              background=[('selected', '#dbeafe')],
              foreground=[('selected', '#1d4ed8')])
    style.map('Treeview.Heading', background=[('active', '#e2e8f0')])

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
            '2312DRA50G', '2312DRA50C', '2312DRA50I', '2312CRAD3C',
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
    'garnet': {
        'name': 'Redmi Note 13 Pro 5G / POCO X6 5G',
        'brand': 'Xiaomi',
        'chipset': 'qualcomm',
        'soc': 'SM7435 Snapdragon 7s Gen 2',
        'partitions': ['modemst1', 'modemst2', 'fsg', 'fsc', 'persist'],
        'imei_method': 'diag_nv_limited',
        'capability': 'limited',
        'notes': ('HyperOS secure/Board-ID gated NV. On a LOCKED bootloader do NOT erase '
                  'EFS/modemst (System destroyed/bootloop). Scene IMEI method needs a '
                  'board resistor (Board ID P0.1/P1) mod plus DFT/authorized NV or auth EDL. '
                  'The safe free route is restoring your OWN QCN/modemst backup.')
    },
    'samsung_exynos': {
        'name': 'Samsung (Exynos)',
        'brand': 'Samsung',
        'chipset': 'exynos',
        'soc': 'Exynos / Shannon modem',
        # Real Samsung EFS/NV areas observed on Exynos devices:
        # efs = AP EFS, cpefs = CP/modem EFS, sec_efs = secure EFS
        'partitions': ['efs', 'cpefs', 'sec_efs'],
        'imei_method': 'efs_restore',
        'notes': ('Exynos has no Qualcomm QCN/modemst. IMEI/NV live in the EFS partitions; '
                  'the practical free repair is restoring a known-good EFS backup with root/TWRP. '
                  'Knox ties EFS to the board — foreign EFS may be rejected.')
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
        # Real by-name set found in Xiaomi MTK NVRAM backup zips
        'partitions': ['nvram', 'nvdata', 'nvcfg', 'protect1', 'protect2',
                       'proinfo', 'seccfg'],
        'imei_method': 'nvram_meta',
        'notes': 'IMEI lives in nvram/nvdata/protect partitions. Back up the whole NVRAM set; '
                 'restore with root dd, SP Flash Tool or Maui Meta. The 1319-byte '
                 'devPubKeyModulus .bin files are tool authorization artifacts, not IMEI storage.'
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
        'partitions': ['nvram', 'nvdata', 'nvcfg', 'protect1', 'protect2',
                       'proinfo', 'seccfg'],
        'imei_method': 'nvram_meta',
        'notes': 'IMEI lives in NVRAM/NVDATA. Back up nvram, nvdata, nvcfg, protect1/2, '
                 'proinfo, seccfg before any write.'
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

    def diagnose(self, device=None):
        """Read the real FRP / lock / setup / account security state.

        Runs one shell script and parses KEY=VALUE lines. Works on a normally
        booted, ADB-authorized device; a device sitting on the FRP setup screen
        usually has limited shell, so missing values are reported as unknown.
        """
        script = r'''
echo FRP_PST=$(getprop ro.frp.pst)
echo FRP_KNOX=$(getprop ro.knox.frp)
echo OEM_ALLOWED=$(getprop sys.oem_unlock_allowed)
echo FLASH_LOCKED=$(getprop ro.boot.flash.locked)
echo VBOOT=$(getprop ro.boot.verifiedbootstate)
echo PROVISIONED=$(settings get global device_provisioned 2>/dev/null)
echo SETUP_DONE=$(settings get secure user_setup_complete 2>/dev/null)
echo TIMA=$(getprop ro.config.tima)
echo KNOX=$(getprop ro.config.knox)
echo KNOX_ATT=$(getprop ro.knox.enhanced.attestation)
echo MIUI_FRP=$(getprop ro.miui.frp.disable)
echo FRP_PART=$(ls /dev/block/by-name/frp 2>/dev/null)
echo GOOGLE_COUNT=$(dumpsys account 2>/dev/null | grep -c "com.google")
echo FRP_PROPS=$(getprop 2>/dev/null | grep -i frp | tr "\n" ";" | sed "s/;/;;/g")
'''.strip()
        data = {
            'frp_pst': '', 'frp_knox': '', 'oem_allowed': '', 'flash_locked': '',
            'vboot': '', 'provisioned': '', 'setup_done': '', 'tima': '',
            'knox': '', 'knox_att': '', 'miui_frp': '', 'frp_part': '',
            'google_count': '0', 'frp_props': '',
        }
        ok, out = self.adb.shell(script, device, timeout=40)
        if ok and out:
            for line in out.splitlines():
                if '=' not in line or line.startswith('echo'):
                    continue
                key, _, val = line.partition('=')
                key = key.strip().lower()
                if key in data:
                    data[key] = val.strip()

        # ---- Interpretation ----
        prov = data['provisioned']
        setup = data['setup_done']
        on_setup = (prov == '0' or setup == '0')
        frp_flag = data['frp_pst'] == '1'
        try:
            gcount = int(''.join(ch for ch in data['google_count'] if ch.isdigit()) or '0')
        except Exception:
            gcount = 0

        if on_setup:
            state = 'setup_screen'
            headline = 'Setup / FRP screen detected'
            tone = 'error'
        elif frp_flag:
            state = 'frp_flag'
            headline = 'FRP protection flag is ON'
            tone = 'warning'
        else:
            state = 'none_booted'
            headline = 'No active FRP lock in booted system'
            tone = 'success'

        data['state'] = state
        data['headline'] = headline
        data['tone'] = tone
        data['on_setup'] = on_setup
        data['google_count'] = str(gcount)

        notes = []
        if gcount > 0 and not on_setup:
            notes.append(f"{gcount} Google account reference(s) on device — remove the account "
                         "before a factory reset or FRP will activate.")
        if data['vboot'] == 'green' or data['flash_locked'] == '1':
            notes.append("Bootloader is locked/verified (green). Fastboot FRP erase and raw "
                         "partition writes are generally blocked; use ADB cleanup (if authorized "
                         "before reset), Samsung Download/Odin or EDL service methods.")
        if data['oem_allowed'] == '0':
            notes.append("OEM unlocking is disabled.")
        if data['tima'] or data['knox']:
            notes.append("Samsung Knox/TIMA present — Knox eFuse and FRP are tied to the account "
                         "and secure partition; ADB property commands cannot remove a real FRP lock.")
        if on_setup:
            notes.append("If this is the FRP screen after reset, ADB authorization was likely wiped; "
                         "the ADB cleanup buttons will fail unless this PC was re-authorized.")
        data['notes'] = notes
        return data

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


class QCNManager:
    """Qualcomm QCN analysis & IMEI patching.

    QPST QCN files are OLE compound documents containing streams named
    NV_ITEM_ARRAY (main / physical SIM1), NV_ITEM_ARRAY_SIM_1 (physical SIM2
    on the tucana workflow) and NV_ITEM_ARRAY_SIM_2. Each stream holds
    136-byte NV records: 8-byte header (<size:u32, item:u32>) + 128-byte
    payload. IMEI is NV item 550; its payload starts 08 + 8 BCD bytes.

    The tucana-verified "new generation option 1" patch writes the IMEI into
    the SIM_1 stream payload and blanks the main record (SIM1 = 0), so the
    phone uses the IMEI on physical SIM slot 2. This implementation reproduces
    the reference output byte-for-byte (verified MD5 against known files).
    """

    NV550 = 550
    RECORD_SIZE = 136
    PAYLOAD_SIZE = 128
    REMOVED_RECORD = b"\x88\x00\x00\x00" + b"\x00" * 132

    # ------------------------------------------------------------------
    # Luhn / encoding helpers
    # ------------------------------------------------------------------
    @staticmethod
    def luhn_ok(imei):
        if not imei or len(imei) != 15 or not str(imei).isdigit():
            return False
        total = 0
        for i, ch in enumerate(reversed(str(imei))):
            d = int(ch)
            if i % 2 == 1:
                d *= 2
                if d > 9:
                    d -= 9
            total += d
        return total % 10 == 0

    @staticmethod
    def check_digit(base14):
        total = 0
        for i, ch in enumerate(reversed(base14)):
            d = int(ch)
            if i % 2 == 0:
                d *= 2
                if d > 9:
                    d -= 9
            total += d
        return str((10 - total % 10) % 10)

    @staticmethod
    def companion_imei(imei1):
        tac = str(imei1)[:8]
        serial = (int(str(imei1)[8:14]) + 1) % 1000000
        base = f"{tac}{serial:06d}"
        return base + QCNManager.check_digit(base)

    @staticmethod
    def imei_to_bcd8(imei):
        digits = str(imei)
        out = bytearray()
        out.append((int(digits[0]) << 4) | 0x0A)
        for i in range(1, 15, 2):
            left = int(digits[i])
            right = int(digits[i + 1])
            out.append((right << 4) | left)
        return bytes(out)

    @staticmethod
    def bcd8_to_imei(b):
        if not b or len(b) < 8 or (b[0] & 0x0F) != 0x0A:
            return None
        first = b[0] >> 4
        if first > 9:
            return None
        digits = [str(first)]
        for x in b[1:8]:
            lo = x & 0x0F
            hi = x >> 4
            if lo > 9 or hi > 9:
                return None
            digits.append(str(lo))
            digits.append(str(hi))
        imei = "".join(digits)
        return imei if len(imei) == 15 and QCNManager.luhn_ok(imei) else None

    @staticmethod
    def nv550_payload(imei):
        data = bytes([0x08]) + QCNManager.imei_to_bcd8(imei)
        return data + b"\x00" * (QCNManager.PAYLOAD_SIZE - len(data))

    # Backwards-compatible 9-byte codec (used by tests / raw mode)
    @staticmethod
    def encode_qualcomm_imei(imei):
        return bytes([0x08]) + QCNManager.imei_to_bcd8(imei)

    @staticmethod
    def decode_qualcomm_record(data, offset):
        if offset + 9 > len(data):
            return None
        rec = data[offset:offset + 9]
        if rec[0] != 0x08:
            return None
        return QCNManager.bcd8_to_imei(rec[1:9])

    # ------------------------------------------------------------------
    # OLE / stream aware analysis (matches QPST QCN layout)
    # ------------------------------------------------------------------
    @staticmethod
    def _locate_raw(raw, stream_data, off):
        rec = bytes(stream_data[off:off + QCNManager.RECORD_SIZE])
        start = 0
        while True:
            i = raw.find(rec, start)
            if i < 0:
                break
            return i
        pay = rec[8:28]
        start = 0
        while True:
            i = raw.find(pay, start)
            if i < 0:
                break
            if i >= 8 and raw[i - 8:i - 6] == b"\x88\x00":
                return i - 8
            start = i + 1
        return -1

    @staticmethod
    def analyze_ole(path):
        import olefile
        raw = Path(path).read_bytes()
        if raw[:8] != bytes.fromhex("D0CF11E0A1B11AE1"):
            return None  # not an OLE QCN -> caller uses raw scan
        ole = olefile.OleFileIO(str(path))
        records = []
        try:
            for entry in ole.listdir(streams=True, storages=False):
                sname = "/".join(entry)
                if "NV_ITEM_ARRAY" not in sname:
                    continue
                if sname.endswith("NV_ITEM_ARRAY"):
                    stream = "main"
                elif sname.endswith("NV_ITEM_ARRAY_SIM_1"):
                    stream = "sim1"
                elif sname.endswith("NV_ITEM_ARRAY_SIM_2"):
                    stream = "sim2"
                else:
                    stream = "other"
                data = ole.openstream(entry).read()
                for off in range(0, len(data) - QCNManager.RECORD_SIZE + 1,
                                 QCNManager.RECORD_SIZE):
                    try:
                        size, item = struct.unpack_from("<II", data, off)
                    except Exception:
                        continue
                    if item != QCNManager.NV550:
                        continue
                    payload = data[off + 8:off + 8 + QCNManager.PAYLOAD_SIZE]
                    if not payload or payload[0] != 0x08:
                        continue
                    imei = QCNManager.bcd8_to_imei(payload[1:9])
                    if not imei:
                        continue
                    raw_pos = QCNManager._locate_raw(raw, data, off)
                    if raw_pos < 0:
                        continue
                    records.append({
                        "stream": stream,
                        "rec_index": off // QCNManager.RECORD_SIZE,
                        "offset": raw_pos,
                        "raw_pos": raw_pos,
                        "imei": imei,
                        "encoding": "nv550_ole",
                        "length": QCNManager.RECORD_SIZE,
                        "payload": payload[:9].hex(" "),
                    })
        finally:
            try:
                ole.close()
            except Exception:
                pass

        streams = {r["stream"] for r in records}
        if streams == {"sim1"}:
            layout, layout_text = "single_sim2", "Single IMEI · SIM2 array (SIM1 = 0)"
        elif streams == {"main"}:
            layout, layout_text = "single_sim1", "Single IMEI · SIM1 / main array"
        elif {"main", "sim1"}.issubset(streams):
            layout, layout_text = "dual", "Dual IMEI (main + SIM_1 arrays)"
        elif "sim2" in streams:
            layout, layout_text = "sim2_only", "IMEI only in SIM_2 array"
        elif records:
            layout, layout_text = "other", "Custom NV layout"
        else:
            layout, layout_text = "none", "No NV550 (IMEI) record found"
        return {"records": records, "layout": layout, "layout_text": layout_text}

    # ------------------------------------------------------------------
    # Raw fallback scanner (non-OLE / generic binary)
    # ------------------------------------------------------------------
    @staticmethod
    def scan_raw(data):
        records = []
        limit = len(data) - 9
        for i in range(limit + 1):
            if data[i] == 0x08 and (data[i + 1] & 0x0F) == 0x0A:
                imei = QCNManager.bcd8_to_imei(data[i + 1:i + 9])
                if imei:
                    records.append({"stream": "raw", "offset": i - 1,
                                    "raw_pos": i - 1, "imei": imei,
                                    "encoding": "nv550_raw", "length": 9})
        for m in re.finditer(rb"(?<!\d)(\d{15})(?!\d)", data):
            imei = m.group(1).decode("ascii")
            if QCNManager.luhn_ok(imei):
                records.append({"stream": "ascii", "offset": m.start(1),
                                "raw_pos": m.start(1), "imei": imei,
                                "encoding": "ascii", "length": 15})
        seen, unique = set(), []
        for r in records:
            key = (r["offset"], r["encoding"])
            if key not in seen:
                seen.add(key)
                unique.append(r)
        return unique

    @staticmethod
    def scan(data):
        """Compatibility wrapper: raw scan only (used by unit tests)."""
        return QCNManager.scan_raw(data)

    @staticmethod
    def inspect_file(path):
        p = Path(path)
        data = p.read_bytes()
        ole_info = None
        try:
            ole_info = QCNManager.analyze_ole(path)
        except Exception:
            ole_info = None
        if ole_info and ole_info["records"]:
            records = ole_info["records"]
            layout, layout_text = ole_info["layout"], ole_info["layout_text"]
        else:
            records = QCNManager.scan_raw(data)
            layout = "raw" if records else "none"
            layout_text = ("Raw binary IMEI pattern(s)" if records
                           else "No IMEI record found")
        distinct = []
        for r in sorted(records, key=lambda x: x["offset"]):
            if r["imei"] not in distinct:
                distinct.append(r["imei"])
        return {
            "path": str(p), "size": len(data),
            "records": records, "distinct": distinct,
            "layout": layout, "layout_text": layout_text,
            "ole": bool(ole_info),
        }

    # ------------------------------------------------------------------
    # Patching
    # ------------------------------------------------------------------
    @staticmethod
    def create_patched_copy(src_path, dst_path, imei1, imei2=None, slots="sim2"):
        """Create a patched QCN copy.

        slots:
          'sim2' (tucana verified default): IMEI -> SIM_1/SIM_2 array,
                 main SIM1 record blanked (SIM1 = 0).
          'sim1': IMEI -> main array only.
          'both': main -> imei1, SIM_1 -> imei2 (or companion), no blanking.
        """
        if not QCNManager.luhn_ok(imei1):
            raise ValueError("IMEI1 fails the Luhn check")
        if imei2 and not QCNManager.luhn_ok(imei2):
            raise ValueError("IMEI2 fails the Luhn check")

        src = Path(src_path)
        raw = bytearray(src.read_bytes())

        ole_info = None
        try:
            ole_info = QCNManager.analyze_ole(src_path)
        except Exception:
            ole_info = None

        changes = []

        if ole_info and ole_info["records"]:
            recs = ole_info["records"]
            main_recs = [r for r in recs if r["stream"] == "main"]
            sim1_recs = [r for r in recs if r["stream"] == "sim1"]
            sim2_recs = [r for r in recs if r["stream"] == "sim2"]
            sim_recs = sim1_recs or sim2_recs
            payload1 = QCNManager.nv550_payload(imei1)
            imei2_final = imei2 or QCNManager.companion_imei(imei1)
            payload2 = QCNManager.nv550_payload(imei2_final)

            def write_payload(rec, payload):
                pos = rec["raw_pos"] + 8
                raw[pos:pos + QCNManager.PAYLOAD_SIZE] = payload
                changes.append({"offset": rec["raw_pos"], "old": rec["imei"],
                                "new": payload[1:9].hex(" "),
                                "encoding": "nv550_ole", "stream": rec["stream"]})

            if slots == "sim1":
                targets = main_recs or recs
                for r in targets:
                    write_payload(r, payload1)
            elif slots == "both":
                for r in main_recs:
                    write_payload(r, payload1)
                for r in sim_recs:
                    write_payload(r, payload2)
                if not main_recs:
                    for r in recs:
                        write_payload(r, payload1)
            else:  # sim2 — tucana verified
                if not sim_recs:
                    raise ValueError(
                        "This QCN has no SIM_1/SIM_2 NV array. Use 'sim1' target instead.")
                for r in sim_recs:
                    write_payload(r, payload1)
                # Blank the main (physical SIM1) record exactly like msy.exe option 1
                for r in main_recs:
                    pos = r["raw_pos"]
                    raw[pos:pos + QCNManager.RECORD_SIZE] = QCNManager.REMOVED_RECORD
                    changes.append({"offset": pos, "old": r["imei"], "new": "REMOVED(SIM1=0)",
                                    "encoding": "nv550_ole", "stream": "main"})
        else:
            # Raw fallback: patch 9/15-byte patterns in place
            records = QCNManager.scan_raw(bytes(raw))
            if not records:
                raise ValueError("No IMEI records found in this QCN.")
            distinct = []
            for r in sorted(records, key=lambda x: x["offset"]):
                if r["imei"] not in distinct:
                    distinct.append(r["imei"])
            target = imei1
            for r in records:
                if slots == "sim1" and r.get("stream") not in ("main", "raw", "ascii"):
                    continue
                if r["encoding"] == "nv550_raw":
                    raw[r["offset"] + 1:r["offset"] + 9] = QCNManager.imei_to_bcd8(target)
                elif r["encoding"] == "ascii":
                    raw[r["offset"]:r["offset"] + 15] = target.encode("ascii")
                changes.append({"offset": r["offset"], "old": r["imei"], "new": target,
                                "encoding": r["encoding"], "stream": r.get("stream", "raw")})

        if not changes:
            raise ValueError("No records matched the selected slot.")

        dst = Path(dst_path)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(bytes(raw))

        verify = QCNManager.inspect_file(dst)
        return {
            "dst": str(dst),
            "changes": changes,
            "verify_imeis": verify["distinct"],
            "layout": verify["layout"],
            "layout_text": verify["layout_text"],
            "record_count": len(verify["records"]),
        }

    # Compatibility for older callers
    @staticmethod
    def patch_bytes(data, records, imei1, imei2=None, slots="sim2"):
        raise NotImplementedError("Use create_patched_copy on a QCN file path.")


class DiagNV:
    """Direct Qualcomm Diag/QCDM NV550 access over a Diag COM port.

    Speaks the same HDLC + CRC-16/X-25 protocol as QPST, so the small IMEI
    NV read/write does NOT require QPST. Full QCN backup/restore still uses
    QPST (see RepairManager.qpst_*).

    Packet used (verified against public Qualcomm references):
      4B 30 01/02 00 26 02 <ctx:16le> [9-byte IMEI]
      4B = DIAG_SUBSYS_CMD_F, 30 = NV subsystem, 01 read / 02 write,
      26 02 = NV item 550, ctx 0 = SIM1, 1 = SIM2.
    """

    SPC_F = 0x41
    SUBSYS_F = 0x4B
    NV_SUBSYS = 0x30
    NV550 = 550
    _CRC_TABLE = []

    def __init__(self, port, baudrate=115200, timeout=1.2, log=None):
        import serial
        self.ser = serial.Serial(port, baudrate, timeout=timeout, write_timeout=3)
        self._log = log or (lambda m, l='info': None)

    def close(self):
        try:
            self.ser.close()
        except Exception:
            pass

    @classmethod
    def crc16(cls, data):
        if not cls._CRC_TABLE:
            table = []
            for i in range(256):
                crc = i
                for _ in range(8):
                    crc = (crc >> 1) ^ 0x8408 if crc & 1 else crc >> 1
                table.append(crc)
            cls._CRC_TABLE = table
        crc = 0xFFFF
        for b in data:
            crc = cls._CRC_TABLE[(crc ^ b) & 0xFF] ^ (crc >> 8)
        return crc ^ 0xFFFF

    @classmethod
    def frame(cls, payload):
        crc = cls.crc16(payload)
        raw = payload + bytes([crc & 0xFF, (crc >> 8) & 0xFF])
        raw = raw.replace(b'\x7d', b'\x7d\x5d').replace(b'\x7e', b'\x7d\x5e')
        return raw + b'\x7e'

    @staticmethod
    def unframe(frame):
        if not frame or frame[-1:] != b'\x7e' or len(frame) < 4:
            return None
        body = frame[:-1]
        body = body.replace(b'\x7d\x5e', b'\x7e').replace(b'\x7d\x5d', b'\x7d')
        payload, crc_le = body[:-2], body[-2:]
        expect = DiagNV.crc16(payload)
        if crc_le != bytes([expect & 0xFF, (expect >> 8) & 0xFF]):
            return None
        return payload

    def _read_frames(self, deadline=3.0):
        frames, buf, end = [], b'', time.time() + deadline
        while time.time() < end:
            try:
                chunk = self.ser.read(4096)
            except Exception:
                break
            if chunk:
                buf += chunk
                while b'\x7e' in buf:
                    raw_frame, buf = buf.split(b'\x7e', 1)
                    payload = self.unframe(raw_frame + b'\x7e')
                    if payload is not None:
                        frames.append(payload)
            else:
                time.sleep(0.02)
        return frames

    def transaction(self, payload, match=None, timeout=3.0):
        try:
            self.ser.reset_input_buffer()
        except Exception:
            pass
        wire = self.frame(payload)
        self._log(f"DIAG TX: {wire.hex(' ')}", 'cmd')
        try:
            self.ser.write(wire)
            self.ser.flush()
        except Exception as e:
            return None, [], f"write failed: {e}"
        frames = self._read_frames(timeout)
        for p in frames:
            self._log(f"DIAG RX: {p.hex(' ')[:500]}", 'out')
        if match:
            for p in frames:
                if p[:len(match)] == match:
                    return p, frames, None
        return (frames[0] if frames else None), frames, None

    def unlock_spc(self, code='000000'):
        payload = bytes([self.SPC_F]) + str(code).encode('ascii')
        resp, _, _ = self.transaction(payload, match=bytes([self.SPC_F]), timeout=2.0)
        ok = bool(resp and len(resp) > 1 and resp[1] == 1)
        return ok, (resp.hex(' ') if resp else 'no response')

    def read_imei(self, context=0):
        payload = bytes([self.SUBSYS_F, self.NV_SUBSYS, 0x01, 0x00,
                         self.NV550 & 0xFF, self.NV550 >> 8,
                         context & 0xFF, (context >> 8) & 0xFF])
        resp, frames, _ = self.transaction(payload, match=bytes([self.SUBSYS_F, self.NV_SUBSYS]))
        candidates = ([resp] if resp else []) + frames
        for f in candidates:
            if not f:
                continue
            for i in range(len(f) - 9):
                if f[i] == 0x08:
                    imei = QCNManager.decode_qualcomm_record(f, i)
                    if imei:
                        return imei, f.hex(' ')
        return None, (resp.hex(' ') if resp else 'no valid NV550 response')

    def write_imei(self, imei, context=0, spc='000000', use_spc=True):
        if not QCNManager.luhn_ok(imei):
            return False, "IMEI fails Luhn"
        if use_spc:
            ok, raw = self.unlock_spc(spc)
            self._log(f"SPC unlock ({spc}): {'OK' if ok else 'not accepted'} [{raw}]",
                      'success' if ok else 'warning')
        nine = QCNManager.encode_qualcomm_imei(imei)
        payload = bytes([self.SUBSYS_F, self.NV_SUBSYS, 0x02, 0x00,
                         self.NV550 & 0xFF, self.NV550 >> 8,
                         context & 0xFF, (context >> 8) & 0xFF]) + nine
        resp, frames, _ = self.transaction(payload, match=bytes([self.SUBSYS_F, self.NV_SUBSYS]),
                                           timeout=4.0)
        for f in frames:
            if f and f[0] == 0x42:
                return False, ("DIAG security-mode refusal (0x42): SPC/access level or "
                               "NV write locked by OEM/modem")
        time.sleep(0.4)
        readback, raw = self.read_imei(context)
        if readback == imei:
            return True, f"Write verified by NV550 readback: {readback}"
        return False, f"Not confirmed. Readback={readback}; response={(resp.hex(' ') if resp else 'none')}"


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
        elif manufacturer.lower() == 'samsung' and (
                'exynos' in soc_l or 's5e' in soc_l or 'universal' in soc_l):
            profile_key = 'samsung_exynos'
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
        """Enable Qualcomm Diag USB mode (requires root), trying known configs."""
        self.log("Enabling Diag mode...", 'info')

        configs = [
            'diag,adb',
            'diag,serial_smd,rmnet_bam,adb',
            'diag,serial_cdev,rmnet,dpl,qdss,adb',
        ]
        ok = False
        for conf in configs:
            cmd = f'setprop sys.usb.config {conf}'
            actual = f'su -c "{cmd}"'
            self.log(f"-> Command: {actual}", 'info')
            success, output = self.adb.shell(actual, device, timeout=20)
            if not success:
                self.log(f"-> Command (shell): {cmd}", 'info')
                success, output = self.adb.shell(cmd, device, timeout=20)
            if success:
                ok = True
                self.log(f"USB config accepted: {conf}", 'success')
            # wait briefly for a Diag COM port
            for _ in range(6):
                time.sleep(1.2)
                if self.detect_diag_com_ports():
                    port = self.detect_diag_com_ports()[0]
                    self.log(f"Diag COM port ready: {port}", 'success')
                    self.log("Do NOT tap the phone's USB mode popup / file transfer.", 'warning')
                    return True

        # Persist fallback
        self.adb.shell('su -c "setprop persist.sys.usb.config diag,adb"', device)
        state = (self.adb.get_prop('sys.usb.state', device) or '').strip()
        if state:
            self.log(f"USB state: {state}", 'info')
        ports = self.detect_diag_com_ports()
        if ports:
            self.log(f"Diag COM port ready: {ports[0]}", 'success')
            return True
        if ok:
            self.log("Diag property set but no COM port appeared; check Qualcomm driver.", 'warning')
        else:
            self.log("Diag mode could not be enabled (root / firmware restriction).", 'error')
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

    # ---------- Critical IMEI/NV files backup & restore ----------

    # Files/directories that commonly hold IMEI / radio calibration data.
    # Only paths that actually exist on the device are archived.
    CRITICAL_FILE_PATHS = {
        'qualcomm': [
            '/efs/imei',
            '/efs/imei/imei1', '/efs/imei/imei2',
            '/efs/nv_data.bin', '/efs/nv_data.bak',
            '/efs/.nv_data.bak', '/efs/.nv_data.bak.md5',
            '/efs/FactoryApp',
            '/persist/rfs/msm_mpss',
            '/persist/rfs/mdm/mpss',
            '/persist/nv', '/persist/data',
            '/persist/radio',
            '/mnt/vendor/persist/rfs/msm_mpss',
            '/mnt/vendor/persist/rfs/mdm/mpss',
            '/mnt/vendor/persist/nv', '/mnt/vendor/persist/data',
            '/mnt/vendor/persist/radio',
        ],
        'samsung': [
            '/efs/imei', '/efs/nv_data.bin', '/efs/nv_data.bak',
            '/efs/.nv_data.bak', '/efs/.nv_data.bak.md5',
            '/efs/FactoryApp', '/efs/bluetooth', '/efs/wifi',
        ],
        'mediatek': [
            '/mnt/vendor/nvdata', '/mnt/vendor/nvram', '/mnt/vendor/nvcfg',
            '/mnt/vendor/protect_f', '/mnt/vendor/protect_s',
            '/nvram', '/data/nvram',
        ],
    }

    def critical_targets(self, profile):
        chip = (profile or {}).get('chipset', 'qualcomm')
        paths = list(self.CRITICAL_FILE_PATHS.get(chip, self.CRITICAL_FILE_PATHS['qualcomm']))
        if (profile or {}).get('brand') == 'Samsung' and chip != 'samsung':
            paths += self.CRITICAL_FILE_PATHS['samsung']
        # de-duplicate, preserve order
        seen, unique = set(), []
        for p in paths:
            if p not in seen:
                seen.add(p)
                unique.append(p)
        parts = list((profile or {}).get('partitions',
                      ['modemst1', 'modemst2', 'fsg', 'fsc', 'persist']))
        return parts, unique

    def _su_test_exists(self, path, device=None):
        cmd = f'su -c "if [ -e {path} ]; then echo YES; else echo NO; fi"'
        ok, out = self.adb.shell(cmd, device, timeout=15)
        return bool(ok and 'YES' in (out or ''))

    def backup_critical(self, profile, device=None):
        """Back up every IMEI-bearing partition + existing EFS/NV files.

        Produces a self-contained folder:
          critical_<codename>_<stamp>/
            ├─ partitions/<part>_<stamp>.img
            ├─ imei_critical_files_<stamp>.tar.gz
            └─ MANIFEST.txt
        """
        self.log("=" * 60, 'info')
        self.log("CRITICAL IMEI DATA BACKUP", 'warning')
        self.log("=" * 60, 'info')

        if not device:
            devs = self.adb.get_devices()
            if not devs:
                self.log("No ADB device for critical backup.", 'error')
                return None
            device = devs[0]

        codename = (self.adb.get_prop('ro.product.device', device) or 'device').strip()
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        folder = self.backup_dir / f"critical_{codename}_{stamp}"
        part_dir = folder / "partitions"
        part_dir.mkdir(parents=True, exist_ok=True)

        parts, file_paths = self.critical_targets(profile)
        manifest = []
        manifest.append(f"Critical IMEI/NV backup - {codename}")
        manifest.append(f"Created: {datetime.now().isoformat(timespec='seconds')}")
        manifest.append(f"Device serial: {device}")
        try:
            manifest.append(f"IMEI read: {self.adb.get_imei(device) or 'n/a'}")
        except Exception:
            manifest.append("IMEI read: n/a")
        manifest.append(f"Partitions: {', '.join(parts)}")

        # 1) Partition images via dd
        ok_parts = []
        for part in parts:
            block = self._block_path(part, device)
            remote = f"/data/local/tmp/crit_{part}_{stamp}.img"
            local = part_dir / f"{part}_{stamp}.img"
            dd = f'su -c "dd if={block} of={remote} bs=4096"'
            self.log(f"-> dd {part}", 'cmd')
            ok, _ = self.adb.shell(dd, device, timeout=300)
            if not ok:
                # try direct (TWRP root shell)
                ok, _ = self.adb.shell(f'dd if={block} of={remote} bs=4096', device, timeout=300)
            if ok:
                self.adb.shell(f'su -c "chmod 666 {remote}"', device)
                pull_ok, _ = self.adb.pull(remote, local, device, timeout=600)
                if pull_ok and local.exists() and local.stat().st_size > 0:
                    ok_parts.append(part)
                    self.log(f"OK partition: {part} ({local.stat().st_size:,} bytes)", 'success')
                self.adb.shell(f'su -c "rm -f {remote}"', device)
            else:
                self.log(f"Partition skipped/failed: {part}", 'warning')
        manifest.append(f"Partition images saved: {', '.join(ok_parts) or 'none'}")

        # 2) Existing critical files -> one tar.gz
        existing = [p for p in file_paths if self._su_test_exists(p, device)]
        self.log(f"Critical paths present on device: {len(existing)}/{len(file_paths)}", 'info')
        archive_name = f"imei_critical_files_{stamp}.tar.gz"
        archive_local = folder / archive_name
        if existing:
            rel = ' '.join(p.lstrip('/') for p in existing)
            remote_tar = f"/data/local/tmp/{archive_name}"
            tar_cmd = f'su -c "tar -czf {remote_tar} -C / {rel}"'
            self.log(f"-> tar {len(existing)} path(s)", 'cmd')
            ok, out = self.adb.shell(tar_cmd, device, timeout=600)
            if ok:
                self.adb.shell(f'su -c "chmod 666 {remote_tar}"', device)
                pull_ok, _ = self.adb.pull(remote_tar, archive_local, device, timeout=600)
                self.adb.shell(f'su -c "rm -f {remote_tar}"', device)
                if pull_ok and archive_local.exists():
                    self.log(f"OK files archive: {archive_name} "
                             f"({archive_local.stat().st_size:,} bytes)", 'success')
                    manifest.append(f"File archive: {archive_name}")
                    manifest.append("Archived paths:")
                    manifest += [f"  {p}" for p in existing]
                else:
                    self.log("Tar pull failed.", 'error')
            else:
                self.log(f"tar failed: {(out or '')[:200]}", 'error')
        else:
            self.log("No readable critical file paths (partition images still saved).", 'warning')

        # 2b) Package partition images as a reference-style NVRAM zip
        #     (entries named nvram.img / nvdata.img / ... like standard MTK backups)
        zip_path = folder / f"{codename}_nvram__{stamp}.zip"
        try:
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                for img in sorted(part_dir.glob("*.img")):
                    # stored file is "<part>_<stamp>.img"; archive as "<part>.img"
                    stem = img.name.split('_')[0]
                    zf.write(img, arcname=f"{stem}.img")
            if zip_path.exists() and zip_path.stat().st_size > 0:
                # convenience copy next to other backups
                try:
                    shutil.copy2(zip_path, self.backup_dir / zip_path.name)
                except Exception:
                    pass
                manifest.append(f"NVRAM zip: {zip_path.name}")
                self.log(f"NVRAM zip created: {zip_path.name}", 'success')
        except Exception as e:
            self.log(f"Zip packaging failed: {e}", 'warning')

        # 3) Checksums
        manifest.append("")
        manifest.append("Checksums (MD5):")
        for f in sorted(folder.rglob('*')):
            if f.is_file():
                h = hashlib.md5()
                with open(f, 'rb') as fh:
                    for chunk in iter(lambda: fh.read(1 << 20), b''):
                        h.update(chunk)
                manifest.append(f"  {h.hexdigest().upper()}  {f.relative_to(folder)}")

        (folder / "MANIFEST.txt").write_text("\n".join(manifest), encoding='utf-8')
        self.log(f"Critical backup complete: {folder}", 'success')
        return folder

    def list_critical_backups(self):
        if not self.backup_dir.exists():
            return []
        return sorted([p for p in self.backup_dir.glob('critical_*') if p.is_dir()],
                      reverse=True)

    def restore_critical(self, backup_folder, profile, device=None,
                         restore_files=True, restore_partitions=True):
        """Write a critical backup back: extract file tar and/or dd images."""
        folder = Path(backup_folder)
        if not folder.exists():
            self.log(f"Backup folder not found: {folder}", 'error')
            return False

        if not device:
            devs = self.adb.get_devices()
            if not devs:
                self.log("No ADB device for restore.", 'error')
                return False
            device = devs[0]

        ok_any = False

        # 1) Critical files archive
        if restore_files:
            tars = sorted(folder.glob('*.tar.gz'))
            if tars:
                archive = tars[-1]
                remote_tar = f"/data/local/tmp/{archive.name}"
                self.log(f"-> push {archive.name}", 'cmd')
                push_ok, _ = self.adb.push(archive, remote_tar, device, timeout=600)
                if push_ok:
                    self.adb.shell(f'su -c "chmod 666 {remote_tar}"', device)
                    extract = f'su -c "tar -xzf {remote_tar} -C /"'
                    self.log("-> extract to /", 'cmd')
                    ok, out = self.adb.shell(extract, device, timeout=600)
                    self.adb.shell(f'su -c "rm -f {remote_tar}"', device)
                    if ok:
                        ok_any = True
                        self.log("Critical files restored.", 'success')
                    else:
                        self.log(f"Extract failed: {(out or '')[:200]}", 'error')
            else:
                self.log("No tar.gz file archive in backup.", 'warning')

        # 2) Partition images
        if restore_partitions:
            part_dir = folder / "partitions"
            search_dir = part_dir if part_dir.exists() else folder
            # Temporarily point restore_partitions at this folder layout by
            # matching {part}_*.img (works in both folder and partitions/).
            old_dir = self.backup_dir
            try:
                # restore_partitions uses self.backup_dir glob; emulate via direct loop:
                parts, _ = self.critical_targets(profile)
                for part in parts:
                    imgs = sorted(search_dir.glob(f"{part}_*.img"))
                    if not imgs:
                        continue
                    img = imgs[-1]
                    block = self._block_path(part, device)
                    remote = f"/data/local/tmp/restore_{part}.img"
                    if self.adb.push(img, remote, device, timeout=600)[0]:
                        self.adb.shell(f'su -c "chmod 666 {remote}"', device)
                        dd = f'su -c "dd if={remote} of={block} bs=4096"'
                        ok, _ = self.adb.shell(dd, device, timeout=600)
                        if ok:
                            ok_any = True
                            self.log(f"Partition written: {part}", 'success')
                        else:
                            self.log(f"Partition write failed: {part}", 'error')
                        self.adb.shell(f'su -c "rm -f {remote}"', device)
            finally:
                self.backup_dir = old_dir

        if ok_any:
            self.adb.shell('sync', device)
            self.log("Restore finished. Reboot the device, then verify IMEI.", 'success')
        return ok_any

    # Known MTK radio/NV partitions that are safe to write from an NVRAM zip.
    NVRAM_ZIP_ALLOWED = {
        'nvram', 'nvdata', 'nvcfg', 'protect1', 'protect2',
        'proinfo', 'seccfg',
    }

    def restore_nvram_zip(self, zip_path, device=None):
        """Write partition images contained in a standard MTK NVRAM backup zip.

        Accepts the same layout as the reference `*_nvram__*.zip` archives
        (nvram.img, nvdata.img, nvcfg.img, protect1/2.img, proinfo.img,
        seccfg.img). Other entries (vbmeta, firmware...) are ignored.
        """
        zp = Path(zip_path)
        if not zp.exists() or not zipfile.is_zipfile(zp):
            self.log(f"Not a valid NVRAM zip: {zip_path}", 'error')
            return False

        if not device:
            devs = self.adb.get_devices()
            if not devs:
                self.log("No ADB/TWRP device for NVRAM zip restore.", 'error')
                return False
            device = devs[0]

        tmp = Path(tempfile.mkdtemp(prefix="nvram_zip_"))
        written = []
        try:
            with zipfile.ZipFile(zp) as zf:
                zf.extractall(tmp)

            images = sorted(tmp.rglob("*.img"))
            if not images:
                self.log("Zip contains no .img files.", 'error')
                return False

            for img in images:
                part = img.name.split('.')[0].lower()
                if part not in self.NVRAM_ZIP_ALLOWED:
                    self.log(f"Skip non-NV image: {img.name}", 'info')
                    continue
                block = self._block_path(part, device)
                remote = f"/data/local/tmp/zip_{part}.img"
                self.log(f"-> restore {part} <- {img.name}", 'cmd')
                if not self.adb.push(img, remote, device, timeout=600)[0]:
                    self.log(f"Push failed: {part}", 'error')
                    continue
                self.adb.shell(f'su -c "chmod 666 {remote}"', device)
                ok, out = self.adb.shell(
                    f'su -c "dd if={remote} of={block} bs=4096"', device, timeout=600)
                if not ok:
                    ok, out = self.adb.shell(
                        f'dd if={remote} of={block} bs=4096', device, timeout=600)
                if ok:
                    written.append(part)
                    self.log(f"OK wrote {part}", 'success')
                else:
                    self.log(f"dd failed for {part}: {(out or '')[:160]}", 'error')
                self.adb.shell(f'su -c "rm -f {remote}"', device)

            self.adb.shell('sync', device)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

        if written:
            self.log(f"NVRAM zip restore complete: {', '.join(written)}. Reboot and verify IMEI.",
                     'success')
            return True
        self.log("No allowed NVRAM partitions were written.", 'error')
        return False

    # ---------- Partition Manager ----------

    # Low-level boot-chain / partition-table areas that must never be erased or
    # flashed from this UI (doing so can hard-brick the device).
    PROTECTED_PARTS = {
        'xbl', 'xbl_config', 'abl', 'tz', 'hyp', 'rpm', 'sbl1', 'sbl2', 'sbl3',
        'devcfg', 'keymaster', 'keymint', 'cmnlib', 'cmnlib64', 'uefisecapp',
        'storsec', 'ddr', 'apdp', 'msadp', 'preloader', 'pgpt', 'sgpt',
        'bootloader', 'lk', 'lk2', 'uefi', 'sec', 'secro',
    }

    @classmethod
    def is_protected(cls, name):
        base = re.sub(r'_[ab]$', '', (name or '').lower())
        return base in cls.PROTECTED_PARTS

    def list_adb_partitions(self, device):
        """Enumerate /dev/block/by-name with resolved path and byte size.

        Size is read from world-readable /sys/class/block/<dev>/size, so root is
        not required just for listing.
        """
        script = (
            'for p in /dev/block/by-name/*; do '
            'n=${p##*/}; '
            'r=$(readlink -f "$p" 2>/dev/null); '
            'b=${r##*/}; '
            's=$(cat /sys/class/block/$b/size 2>/dev/null); '
            'echo "$n|$r|$(( ${s:-0} * 512 ))"; '
            'done'
        )
        ok, out = self.adb.shell(script, device, timeout=60)
        parts = []
        if ok and out:
            for line in out.splitlines():
                line = line.strip()
                if '|' not in line:
                    continue
                chunks = line.split('|')
                if len(chunks) < 3 or not chunks[0]:
                    continue
                try:
                    size = int(chunks[2])
                except ValueError:
                    size = 0
                parts.append({'name': chunks[0], 'path': chunks[1], 'size': size})
        if not parts:
            ok2, out2 = self.adb.shell('ls -l /dev/block/by-name 2>/dev/null', device, timeout=30)
            if ok2 and out2:
                for line in out2.splitlines():
                    m = re.search(r'\s([\w.-]+)\s*->\s*(.+)$', line)
                    if m:
                        parts.append({'name': m.group(1), 'path': m.group(2).strip(), 'size': 0})

        # Fallback size source: /proc/partitions is world-readable even when
        # /sys/class/block/<dev>/size is SELinux-denied (observed on Samsung).
        if any(p['size'] <= 0 for p in parts):
            try:
                okp, proc = self.adb.shell('cat /proc/partitions', device, timeout=30)
                blocks = {}
                if okp and proc:
                    for line in proc.splitlines():
                        cols = line.split()
                        # major minor #blocks name
                        if len(cols) >= 4 and cols[2].isdigit():
                            blocks[cols[3]] = int(cols[2])  # 1K blocks
                for p in parts:
                    if p['size'] > 0:
                        continue
                    base = Path(p['path']).name if p.get('path') else ''
                    kb = blocks.get(base)
                    if kb:
                        p['size'] = kb * 1024
            except Exception:
                pass

        # Last resort: one batched blockdev query (works on rooted/TWRP shells).
        missing = [p for p in parts if p['size'] <= 0 and p.get('path')]
        if missing:
            try:
                nodes = ' '.join(p['path'] for p in missing)
                okb, bout = self.adb.shell(
                    f'for n in {nodes}; do echo "$n|$(blockdev --getsize64 $n 2>/dev/null)"; done',
                    device, timeout=60)
                if okb and bout:
                    bmap = {}
                    for line in bout.splitlines():
                        if '|' in line:
                            node, val = line.split('|', 1)
                            if val.strip().isdigit():
                                bmap[node.strip()] = int(val.strip())
                    for p in missing:
                        if p['path'] in bmap:
                            p['size'] = bmap[p['path']]
            except Exception:
                pass

        return parts

    def read_partition(self, name, device, out_dir):
        """dd a partition to a timestamped .img and pull it to the PC."""
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        block = self._block_path(name, device)
        remote = f'/data/local/tmp/pm_read_{name}_{stamp}.img'
        local = out_dir / f'{name}_{stamp}.img'
        dd = f'dd if={block} of={remote} bs=4096'
        ok, _ = self.adb.shell(f'su -c "{dd}"', device, timeout=1800)
        if not ok:
            ok, _ = self.adb.shell(dd, device, timeout=1800)
        if not ok:
            return None
        self.adb.shell(f'su -c "chmod 666 {remote}"', device)
        pull_ok, _ = self.adb.pull(remote, local, device, timeout=3600)
        self.adb.shell(f'su -c "rm -f {remote}"', device)
        return local if pull_ok and local.exists() and local.stat().st_size > 0 else None

    def write_partition(self, name, img_path, device):
        """Push a raw image and dd it to the named partition."""
        block = self._block_path(name, device)
        remote = f'/data/local/tmp/pm_write_{name}.img'
        if not self.adb.push(img_path, remote, device, timeout=3600)[0]:
            return False
        self.adb.shell(f'su -c "chmod 666 {remote}"', device)
        dd = f'dd if={remote} of={block} bs=4096'
        ok, _ = self.adb.shell(f'su -c "{dd}"', device, timeout=3600)
        if not ok:
            ok, _ = self.adb.shell(dd, device, timeout=3600)
        self.adb.shell(f'su -c "rm -f {remote}"', device)
        return ok

    def erase_partition(self, name, device):
        """Discard/zero a partition quickly (blkdiscard, dd fallback)."""
        block = self._block_path(name, device)
        cmd = (f'su -c "blkdiscard {block} 2>/dev/null || '
               f'dd if=/dev/zero of={block} bs=1M 2>/dev/null; echo PM_ERASE_DONE"')
        ok, out = self.adb.shell(cmd, device, timeout=3600)
        return bool(ok and 'PM_ERASE_DONE' in (out or ''))

    def fastboot_partitions(self):
        """Parse `fastboot getvar all` into partition name/type/size rows."""
        ok, out = self.fastboot.execute('getvar all', timeout=45)
        parts = {}
        for line in (out or '').splitlines():
            mt = re.search(r'partition-type(?:\[[^\]]+\])?:\s*([^:\s]+)\s*:\s*(.*)', line)
            if mt:
                parts.setdefault(mt.group(1).strip(), {})['type'] = mt.group(2).strip()
                continue
            ms = re.search(r'partition-size(?:\[[^\]]+\])?:\s*([^:\s]+)\s*:\s*(0x[0-9a-fA-F]+|\d+)', line)
            if ms:
                try:
                    size = int(ms.group(2), 0)
                except ValueError:
                    size = 0
                parts.setdefault(ms.group(1).strip(), {})['size'] = size
        return [{'name': k, 'type': v.get('type', ''), 'size': v.get('size', 0)}
                for k, v in sorted(parts.items())]

    def check_nv_access(self, profile, device=None):
        """Report whether raw NV partition read/write is possible on the device."""
        report = {'device': device, 'shell_uid': '?', 'root': False,
                  'shell_root': False, 'twrp': False, 'parts': [], 'verdict': 'NO_DEVICE'}
        if not device:
            devs = self.adb.get_devices()
            if not devs:
                return report
            device = devs[0]
            report['device'] = device

        ok, out = self.adb.shell('id', device, timeout=10)
        m = re.search(r'uid=(\d+)', out or '')
        report['shell_uid'] = m.group(1) if m else '?'
        report['shell_root'] = (report['shell_uid'] == '0')

        ok, out = self.adb.shell('su -c id', device, timeout=15)
        report['root'] = bool(ok and 'uid=0' in (out or ''))

        # TWRP recovery adbd typically runs as uid 0 and exposes the partitions.
        if report['shell_root']:
            report['twrp'] = True

        parts, _ = self.critical_targets(profile)
        for part in parts:
            ok, out = self.adb.shell(
                f'readlink -f /dev/block/by-name/{part} 2>/dev/null; '
                f'ls /dev/block/by-name/{part} 2>/dev/null', device, timeout=10)
            text = (out or '').strip()
            first = text.splitlines()[0].strip() if text else ''
            exists = bool(first) and 'No such' not in first and 'Permission' not in first
            report['parts'].append({
                'name': part,
                'path': first if first.startswith('/') else f'/dev/block/by-name/{part}',
                'exists': exists,
            })

        if report['root'] or report['shell_root']:
            report['verdict'] = 'READY_ROOT'
        else:
            report['verdict'] = 'NEEDS_ACCESS'
        return report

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

    # ---------- Tucana proven flow: NV zero + QPST automation ----------

    TUCANA_ROOTS = [r"D:\MiNote10", r"D:\MiNote10\Xiaomi Mi Note 10 (Tucana)"]

    @staticmethod
    def find_tucana_assets():
        """Locate TWRP / Magisk / QCN bases from the local Tucana folder."""
        import glob
        assets = {'root': None, 'twrp': None, 'magisk': None,
                  'qcns': [], 'patched_qcns': []}
        for root in RepairManager.TUCANA_ROOTS:
            if Path(root).exists():
                assets['root'] = root
                break
        if not assets['root']:
            return assets
        root = Path(assets['root'])
        for pat in ('**/twrp*tucana*.img', '**/twrp-*tucana*.img'):
            hits = sorted(root.glob(pat))
            if hits:
                assets['twrp'] = str(hits[0])
                break
        for pat in ('**/Magisk*.zip', '**/magisk*.zip'):
            hits = sorted(root.glob(pat))
            if hits:
                assets['magisk'] = str(hits[0])
                break
        for q in root.rglob('*.qcn'):
            name = q.name.lower()
            if 'patchli' in name or 'patched' in name:
                assets['patched_qcns'].append(str(q))
            else:
                assets['qcns'].append(str(q))
        # de-dup, keep order
        assets['qcns'] = list(dict.fromkeys(assets['qcns']))
        assets['patched_qcns'] = list(dict.fromkeys(assets['patched_qcns']))
        return assets

    def zero_nv(self, device=None, parts=('modemst1', 'modemst2', 'fsg', 'fsc')):
        """Zero radio/NV partitions (the proven Tucana pre-restore step).

        Works from a TWRP root shell directly, or from a rooted Android shell
        via su. This is destructive for radio calibration; a backup must exist.
        """
        self.log("=" * 60, 'info')
        self.log("ZERO NV PARTITIONS (modemst/fsg/fsc)", 'warning')
        self.log("=" * 60, 'info')
        done = 0
        for part in parts:
            block = self._block_path(part, device)
            # TWRP adbd is root; try direct dd first, then su
            direct = f'dd if=/dev/zero of={block}'
            self.log(f"-> Command: {direct}", 'info')
            ok, out = self.adb.shell(direct, device, timeout=120)
            if not ok:
                su_cmd = f'su -c "{direct}"'
                self.log(f"-> Command: {su_cmd}", 'info')
                ok, out = self.adb.shell(su_cmd, device, timeout=120)
            if ok:
                done += 1
                self.log(f"OK: {part} zeroed", 'success')
            else:
                self.log(f"Failed to zero {part}: {(out or '').strip()[:160]}", 'error')
        self.adb.shell('sync', device)
        self.log(f"NV zero complete: {done}/{len(parts)} partitions",
                 'success' if done else 'error')
        return done > 0

    QPST_AGENT = r'''
param([string]$Action = "ports", [string]$Port = "", [string]$Path = "")
$ErrorActionPreference = "Continue"
function Emit([string]$k, [string]$v) { [Console]::Out.WriteLine($k + "|" + $v); [Console]::Out.Flush() }
try {
  $app = New-Object -ComObject QPSTAtmnServer.Application
  Emit "VERSION" ("" + $app.AppVersion)
  if ($Action -eq "ports") {
    $cl = $app.GetCOMPortList()
    for ($i=0; $i -lt $cl.PortCount; $i++) { Emit "PORT" ("" + $cl.PortName($i)) }
    Emit "RESULT" "OK"
  } else {
    if ([string]::IsNullOrEmpty($Port)) { Emit "RESULT" "FAIL"; Emit "MESSAGE" "No COM port" }
    else {
      try { $app.AddPort($Port, "IMEITool") } catch {}
      $portObj = $null
      try { $pl = $app.GetPortList(); for ($i=0; $i -lt $pl.PhoneCount; $i++) { if (("" + $pl.PortName($i)) -eq $Port) { $portObj = $app.GetPort($Port) } } } catch {}
      if ($null -eq $portObj) { try { $portObj = $app.GetPort($Port) } catch {} }
      if ($null -eq $portObj) { Emit "RESULT" "FAIL"; Emit "MESSAGE" "Port unavailable in QPST" }
      else {
        $status = -1; try { $status = [int]$portObj.PhoneStatus } catch {}
        if ($status -ne 5) { Emit "RESULT" "FAIL"; Emit "MESSAGE" ("Phone not ready status=" + $status) }
        else {
          $sd = $portObj.SoftwareDownload
          if ($Action -eq "backup") { $sd.BackupNV($Path, "000000") }
          else { $sd.RestoreNV($Path, "000000", 0) }
          $msg = ""; try { $msg = "" + $sd.GetErrorMessage() } catch {}
          if ([string]::IsNullOrWhiteSpace($msg)) { Emit "RESULT" "OK"; Emit "MESSAGE" "Completed" }
          else { Emit "RESULT" "FAIL"; Emit "MESSAGE" ($msg -replace "[\r\n]+", " ") }
        }
      }
    }
  }
} catch { Emit "RESULT" "FAIL"; Emit "MESSAGE" ("" + $_.Exception.Message -replace "[\r\n]+", " ") }
finally { try { if ($app) { $app.Quit() } } catch {} }
'''

    def qpst_run_agent(self, action, port='', path='', timeout=420):
        """Drive QPST via its 32-bit COM automation agent (backup/restore)."""
        import tempfile
        ps1 = Path(tempfile.gettempdir()) / "imei_tool_qpst_agent.ps1"
        ps1.write_text(self.QPST_AGENT, encoding="utf-8")
        ps32 = r"C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe"
        exe = ps32 if Path(ps32).exists() else "powershell.exe"
        cmd = [exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1),
               "-Action", action, "-Port", port or "", "-Path", path or ""]
        self.log(f"-> QPST agent: {action} port={port or 'auto'} file={Path(path).name if path else '-'}", 'cmd')
        try:
            result = subprocess.run(cmd, capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", timeout=timeout,
                                    creationflags=0x08000000)
            text = (result.stdout or "") + "\n" + (result.stderr or "")
        except subprocess.TimeoutExpired:
            return {'ok': False, 'message': 'QPST automation timed out', 'ports': []}
        out = {'ok': False, 'message': '', 'ports': []}
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("PORT|"):
                out['ports'].append(line.split("|", 1)[1])
            elif line.startswith("RESULT|"):
                out['result'] = line.split("|", 1)[1].strip().upper()
            elif line.startswith("MESSAGE|"):
                out['message'] = line.split("|", 1)[1]
            elif line.startswith("VERSION|"):
                out['version'] = line.split("|", 1)[1]
        out['ok'] = out.get('result') == 'OK'
        self.log(f"QPST: {out.get('message') or out.get('result')}",
                 'success' if out['ok'] else 'error')
        return out

    def detect_diag_com_ports(self):
        ports = []
        try:
            import serial.tools.list_ports
            for p in serial.tools.list_ports.comports():
                desc = (p.description or '') + ' ' + (p.hwid or '')
                if 'Diag' in desc or 'Diagnostic' in desc or 'QDLoader' in desc:
                    ports.append(p.device)
        except Exception:
            pass
        return ports

    def qpst_restore(self, qcn_path, port=''):
        if not port:
            ports = self.detect_diag_com_ports()
            port = ports[0] if ports else ''
        if not port:
            self.log("No Diag COM port found for QPST restore.", 'error')
            return {'ok': False, 'message': 'No Diag port'}
        return self.qpst_run_agent('restore', port, qcn_path)

    def qpst_backup(self, out_path, port=''):
        if not port:
            ports = self.detect_diag_com_ports()
            port = ports[0] if ports else ''
        if not port:
            return {'ok': False, 'message': 'No Diag port'}
        return self.qpst_run_agent('backup', port, out_path)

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


IMEI_WIZARD_METHODS = [
    {
        'id': 'samsung_efs',
        'title': 'Samsung Exynos · EFS Backup / Restore',
        'icon': '📘',
        'applies': 'Samsung Exynos · Root/TWRP',
        'risk': 'medium-high',
        'summary': 'Exynos Samsung has no QCN. IMEI/NV live in efs, cpefs and sec_efs. '
                   'Back up EFS while healthy; restore the SAME device EFS after IMEI loss.',
        'prereq': 'Root (Magisk) or TWRP recovery · verified boot green/locked is fine with TWRP boot',
        'steps': [
            ('Check root / partition access', 'Confirm uid=0 and that efs/cpefs/sec_efs resolve under /dev/block/by-name.',
             [('🔎 Check Access', 'check_access')]),
            ('Back up Samsung EFS', 'Reads efs, cpefs, sec_efs via dd, saves timestamped images + manifest. Copy the folder off the PC.',
             [('💾 Backup EFS', 'efs_backup')]),
            ('If IMEI is lost after flash', 'Boot rooted Android or TWRP again; choose the matching efs_* backup folder.',
             []),
            ('Restore EFS to phone', 'Writes the three EFS images back with dd. Never use another phone’s EFS.',
             [('♻ Restore EFS', 'efs_restore')]),
            ('Reboot & verify', 'Check *#06# and network; if still missing, NV/calibration may need a Samsung-authorized Exynos repair service.',
             [('✔ Verify IMEI', 'verify')]),
        ],
    },
    {
        'id': 'qc_nv',
        'title': 'Qualcomm NV Method (Diag Direct)',
        'icon': '📡',
        'applies': 'Qualcomm · Diag port',
        'risk': 'medium',
        'summary': 'Write NV550 IMEI directly over the Diag COM port using the same '
                   'HDLC/NV protocol as professional tools. No QPST required for the IMEI item.',
        'prereq': 'Diag enabled (root setprop OR HyperOS dial code *#*#73694364#*#*) · Qualcomm driver · backup first',
        'steps': [
            ('Detect device & chipset', 'Confirm the phone is Qualcomm and read codename/SoC.',
             [('🔍 Detect', 'detect')]),
            ('Enable Diag mode', 'Root: setprop sys.usb.config diag,adb. HyperOS no-root: dial *#*#73694364#*#*. Set USB mode to "No data transfer".',
             [('📡 Enable Diag', 'diag_enable')]),
            ('Read current NV550 IMEI', 'Verify the Diag port answers NV550 reads for SIM1/SIM2 contexts.',
             [('📖 Diag Read IMEI', 'diag_read')]),
            ('Back up before writing', 'Save QCN and critical NV/EFS partitions so the operation is reversible.',
             [('🗄 QCN Backup', 'qcn_backup'), ('🧬 Critical Backup', 'critical_backup')]),
            ('Write IMEI via NV Method', 'Enter the target IMEI above, choose SIM1/SIM2/Both, then write. '
                                          'A 0x42/access-denied answer means this firmware locks NV writes — use the QCN or CPID route.',
             [('✍ Direct Diag Write', 'diag_write')]),
            ('Reboot & verify', 'Reboot, check *#06# and network registration; use Verify IMEI.',
             [('✔ Verify IMEI', 'verify')]),
        ],
    },
    {
        'id': 'qc_qcn',
        'title': 'Qualcomm QCN Route (Verified / Tucana)',
        'icon': '🗄️',
        'applies': 'Qualcomm · root/TWRP · QPST',
        'risk': 'medium-high',
        'summary': 'The classic, file-verified route: back up QCN/NV, patch the IMEI in the QCN '
                   'with the built-in engine, optionally clear NV write-protection, restore via QPST.',
        'prereq': 'Unlocked bootloader or root/TWRP · QPST installed · device-matching QCN base',
        'steps': [
            ('Detect & verify profile', 'Confirm exact codename (e.g. tucana).',
             [('🔍 Detect', 'detect')]),
            ('Partition + Critical backup', 'Back up modemst1/2, fsg, fsc, persist and EFS/NV files.',
             [('💾 Partition Backup', 'partition_backup'), ('🧬 Critical Backup', 'critical_backup')]),
            ('Enable Diag', 'Open the Qualcomm Diag port.',
             [('📡 Enable Diag', 'diag_enable')]),
            ('QCN backup', 'Use QPST Backup QCN or the guided backup; keep the file safe.',
             [('🗄 QCN Backup', 'qcn_backup')]),
            ('Patch IMEI in QCN', 'Open the QCN Inspector: it lists SIM1/SIM2 NV records; enter the new IMEI and create a patched copy (original is never changed).',
             [('🔎 Inspect / Patch QCN', 'qcn_edit')]),
            ('Optional: Zero NV protection', 'Only if the write is refused: zero modemst1/2, fsg, fsc from TWRP. Requires the backups from step 2.',
             [('🧨 Zero NV (guided)', 'zero_nv')]),
            ('Restore patched QCN', 'QPST Software Download → Restore QCN (the app drives QPST COM when available).',
             [('⚡ QPST Restore', 'qpst_restore')]),
            ('Reboot & verify', 'SIM in correct slot, check IMEI and network.',
             [('✔ Verify IMEI', 'verify')]),
        ],
    },
    {
        'id': 'mtk_nvram',
        'title': 'MediaTek NVRAM / Patch Cert Modem',
        'icon': '📦',
        'applies': 'MediaTek · NVRAM/NVDATA',
        'risk': 'medium',
        'summary': 'MTK IMEI lives in nvram/nvdata/protect partitions. Back up the full NVRAM set; '
                   'write back an original or server-patched NVRAM/Cert zip.',
        'prereq': 'Root/TWRP for dd, or BROM/Preloader (mtkclient / SP Flash / Maui Meta) when locked',
        'steps': [
            ('Detect MediaTek device', 'Confirm MTK platform and the NVRAM partition set.',
             [('🔍 Detect', 'detect')]),
            ('Check raw access', 'Verify root/TWRP and nvram/nvdata/protect partition visibility.',
             [('🔎 Check Access', 'check_access')]),
            ('Back up NVRAM / Critical data', 'Creates the reference-style *_nvram__*.zip plus EFS/NV archive and manifest.',
             [('🧬 Critical Backup', 'critical_backup')]),
            ('Obtain patched NVRAM / Cert', 'If using a CPID/Cert server, process the backup externally and download the patched zip. We do not run that server.',
             []),
            ('Write NVRAM zip', 'Flash the original or patched NVRAM zip (only whitelisted NV images are written).',
             [('📦 Flash NVRAM .zip', 'nvram_zip')]),
            ('Reboot & verify', 'Check both IMEIs and network; restore the original backup if registration fails.',
             [('✔ Verify IMEI', 'verify')]),
        ],
    },
    {
        'id': 'cpid',
        'title': 'CPID Critical Data (Locked New Xiaomi)',
        'icon': '🧾',
        'applies': 'Xiaomi/Redmi/POCO · locked BL · server CPID',
        'risk': 'medium (external service)',
        'summary': 'Modern HyperOS devices (garnet/obsidian/ruby class) often use server-signed CPID '
                   'Critical Data. The app reads/writes the partition images; the signed CPID file is '
                   'produced by an authorized CPID service from your backup + CPUID.',
        'prereq': 'Critical Data backup · CPID service account/credits · exact Product/CPUID/IMEI/MAC data',
        'steps': [
            ('Read Critical Data', 'Make the critical/NVRAM backup that the CPID service requires.',
             [('🧬 Critical Backup', 'critical_backup')]),
            ('Gather identity fields', 'Collect CPUID (MTK: Mi-Assistant mode long CPUID), Product (fastboot getvar product), IMEI1/2, Wi-Fi/BT MAC from the Device Info tab.',
             [('📲 Refresh Device Info', 'detect')]),
            ('Submit to CPID service', 'Upload the backup to the CPID provider, choose MTK/QC platform, place the order and wait for the processed file.',
             []),
            ('Write the processed file back', 'If the result is an .img/.zip: use Critical Restore or Flash NVRAM zip. If it is a proprietary .bin, write it with the same tool/service that produced it (its private write command is not a raw dd image).',
             [('♻ Restore Critical', 'critical_restore'), ('📦 Flash .zip', 'nvram_zip')]),
            ('Finalize', 'If IMEIs did not change: factory reset, or flash ENG modem first on certain models, then retry.',
             [('✔ Verify IMEI', 'verify')]),
        ],
    },
    {
        'id': 'legacy_root',
        'title': 'Legacy Root ADB Method (Best Effort)',
        'icon': '🧪',
        'applies': 'Old/rooted devices · volatile properties',
        'risk': 'low for system, low persistence',
        'summary': 'The classic setprop/property commands. They generally do NOT persist and do not '
                   'rewrite NV/EFS IMEI on modern phones; kept for old rooted devices and diagnostics.',
        'prereq': 'Rooted old device · authorized ADB',
        'steps': [
            ('Check root access', 'Confirm su uid=0 and ADB authorization.',
             [('🔎 Check Access', 'check_access')]),
            ('Enter a valid IMEI', 'Use the IMEI Fix tab generator (Luhn) or type a 15-digit value.',
             []),
            ('Run brand IMEI method', 'Use the Samsung/Xiaomi/MediaTek buttons on the IMEI Fix tab; logs show exactly which properties were attempted.',
             []),
            ('Verify', 'Reboot and check *#06#; if it reverts, the property method was rejected — use an NV/QCN route.',
             [('✔ Verify IMEI', 'verify')]),
        ],
    },
]


class IMEIFRPToolApp:
    """Modern card-based GUI with mode guidance and safety gates."""

    APP_VERSION = "v1.4.2"

    GUIDES = {
        'samsung_exynos': {
            'title': 'Samsung Exynos · EFS Backup / Restore',
            'icon': '📘',
            'badge': 'Exynos · Root/TWRP dd · No QCN',
            'intro': ('Exynos Samsung phones do NOT use Qualcomm QCN/modemst partitions. '
                      'IMEI, radio calibration and NV data live in the EFS areas '
                      '(efs, cpefs, sec_efs). The reliable free workflow is: back up EFS while the '
                      'phone is healthy/rooted, then restore the SAME device EFS after corruption.'),
            'steps': [
                '1. Confirm root/TWRP: this needs uid=0 shell. Use Check Read/Write Access below.',
                '2. Tap "Back Up Samsung EFS" — the app reads efs, cpefs and sec_efs with dd and saves timestamped .img files plus a manifest.',
                '3. Copy the backup folder off the PC. EFS is unique per board and Knox-protected.',
                '4. If IMEI is lost after a flash: root/boot TWRP again and tap "Restore Samsung EFS", choose the backup folder.',
                '5. Reboot, check *#06# and network. If EFS restore does not recover it, the NV/calibration may need a Samsung service/credit Exynos repair tool.',
            ],
            'warn': [
                ('error', 'Do NOT restore another phone’s EFS: Knox/board binding can cause no-service or boot issues.'),
                ('warning', 'On locked non-rooted Exynos Samsung, raw EFS read/write is blocked — the app cannot bypass Knox.'),
                ('info', 'Third-party Exynos IMEI tools use proprietary NV/diag exploits; this app only uses standard dd partition backup/restore.'),
            ],
            'ack': 'This EFS backup belongs to this exact phone.',
            'auto': None,
        },
        'garnet_flow': {
            'title': 'Redmi Note 13 Pro 5G (garnet) — Realistic Repair Guide',
            'icon': '📱',
            'badge': 'Snapdragon 7s Gen 2 · HyperOS · Secure NV / Board-ID gating',
            'intro': ('This 2023+ device is much more locked than the older Tucana. Our app can '
                      'detect it, open/drive Diag, back up and restore YOUR OWN radio data, but a '
                      'free software-only IMEI CHANGE is usually blocked. Read before acting.'),
            'steps': [
                '1. Confirm the exact model: Settings → About phone, or adb shell '
                '"getprop ro.product.device" must say garnet; model codes: 2312DRA50G / '
                '2312DRA50C / 2312DRA50I / 2312CRAD3C.',
                '2. Read Board ID: getprop ro.boot.hwc / ro.boot.hwlevel / ro.boot.hwversion '
                '/ ro.product.cert (technician flow targets HW level P0.1 / P1).',
                '3. Diag WITHOUT root (some HyperOS builds): open the dialer and enter '
                '*#*#73694364#*#*  → the Diag/repair menu enables the diagnostic port. '
                'This does NOT work on every region/build (EEA ROMs often block it). '
                'With root: setprop sys.usb.config diag,diag_mdm,adb.',
                '4. With Diag open, use this app: Connect tab / Repair tab → Detect, then '
                'Backup QCN and Backup Partitions (modemst1/modemst2/fsg/fsc/persist). '
                'Keep these — they are the only free recovery source.',
                '5. If the IMEI was lost after a bad flash and you have THIS phone’s own '
                'QCN/modemst backup: restore it with this app (Restore / QPST Restore). '
                'Restoring own calibration data is the supported repair.',
                '6. IMEI CHANGE / null-IMEI repair on locked garnet: the technician scene uses a '
                'mainboard resistor change to force Board ID P0.1/P1 (reported values vary by '
                'model: ~3.2K / 33K / 47K / 100K), then DFT Pro "NV method" or an authorized '
                'server/auth-EDL tool. This hardware + paid-auth path is outside what this free '
                'ADB/Diag/QCN app can safely reproduce.',
                '7. LOCKED BOOTLOADER WARNING: never erase EFS/modemst/fsg or run Zero NV on a '
                'locked garnet — HyperOS shows "System destroyed" / bootloops. Use the NV method '
                'or unlock the bootloader first (Xiaomi unlock policy + waiting period apply; data wipes).',
                '8. If you unlocked BL + root (Magisk): Diag NV550 direct write and patched-QCN '
                'restore can be TRIED, but secure NV/RSA checks may still reject a changed IMEI '
                'or show nvdata corrupt. Own-backup restore remains reliable.',
                '9. For a phone still under warranty with original-IMEI loss, Xiaomi service / '
                'an authorized repair center is the safest route.',
            ],
            'warn': [
                ('error', 'Do NOT Zero-NV / erase EFS on a bootloader-locked garnet: high brick/bootloop risk.'),
                ('warning', 'Board resistor modification requires microsoldering and correct value per model; wrong value can kill USB/boot.'),
                ('warning', 'A QCN from another garnet will not work: modemst/EFS is device-keyed; RSA-protected IMEI1 repair needs authorization.'),
                ('info', 'Changing IMEI is illegal in many countries; repair only the original IMEI lost by flashing.'),
            ],
            'ack': 'I understand garnet is secure/Board-ID gated and that free software IMEI change is not guaranteed.',
            'auto': None,
        },
        'tucana_flow': {
            'title': 'Tucana (Mi Note 10) Verified 14-Step Flow',
            'icon': '⭐',
            'badge': 'Android 11 · Unlocked bootloader · TWRP + Magisk · Diag + QCN',
            'intro': ('Exact verified workflow from the Tucana reference folder. The app edits the '
                      'QCN itself (same engine as the msy.qcn tool), zeroes NV, enables Diag and '
                      'drives QPST. The SIM is tested in physical slot 2.'),
            'steps': [
                '0. Charge the phone; install Qualcomm USB drivers and platform-tools (adb/fastboot).',
                '1. Fastboot mode:  fastboot boot twrp-3.6.2_9-0-tucana.img   (temporary TWRP boot).',
                '2. TWRP → Wipe → Format Data → type yes (this erases user data).',
                '3. Reboot to System, finish first setup, enable Developer options → USB debugging.',
                '4. Reboot fastboot and boot TWRP again (step 1).',
                '5. Copy Magisk-v25.0.zip to storage; TWRP → Install → flash it → Reboot System.',
                '6. Open Magisk, finish its setup; verify root with "su -c id" (uid=0).',
                '7. Enable Diag: adb shell → su → setprop sys.usb.config diag,adb '
                '(do NOT tap the phone USB popup / file transfer).',
                '8. Confirm the Qualcomm Diag COM port in Device Manager.',
                '9. Back up QCN with QPST Backup (or this app) plus partitions modemst1/2, fsg, fsc, persist.',
                '10. In this app: choose the base QCN, enter the new IMEI, click "1 · Create Patched QCN". '
                'The engine writes IMEI into the SIM_1 array and blanks the main SIM1 record (SIM1=0, active on SIM2).',
                '11. Boot TWRP and zero: dd if=/dev/zero of=/dev/block/bootdevice/by-name/modemst1 '
                '(repeat modemst2, fsg, fsc), or use "2 · Zero NV". Then reboot.',
                '12. Re-enable Diag (step 7); use "4 · QPST Restore QCN" (QPST Software Download → Restore).',
                '13. Reboot, put the SIM in slot 2, verify with *#06# or "5 · Verify IMEI". Network returns.',
                '14. Optional: reflash stock ROM to remove root and receive OTA updates.',
            ],
            'warn': [
                ('error', 'Format Data and Zero NV erase data/radio calibration — back up first.'),
                ('warning', 'Use only your own tucana QCN backup or the provided tucana bases.'),
                ('info', 'Direct Diag NV write (no QPST) may be access-denied on MIUI; the QCN + QPST route is verified.'),
            ],
            'ack': 'I have QCN + partition backups and accept the data-loss steps (Format Data / Zero NV).',
            'auto': None,
        },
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
                '1. In the Repair Input card click "Select QCN File", then "Inspect QCN & Edit IMEI".',
                '   The tool shows the IMEI(s) inside the QCN; enter the new IMEI and create a patched COPY.',
                '   The patched copy is selected automatically (the original QCN is never modified).',
                '2. Continue here: the tool runs "adb reboot edl" (or fastboot oem edl).',
                '3. Device Manager must show "Qualcomm HS-USB QDLoader 9008".',
                '4. In QFIL choose Flat Build and the correct prog_emmc_firehose_*.mbn from your firmware.',
                '5. Tools → Restore QCN → select the (patched) QCN copy → Apply. Wait for completion.',
                '6. Reboot the phone, then use "✔ Verify IMEI" (or Settings → About phone) to confirm.',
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

        self.config_data = load_app_config()
        self.lang = self.config_data.get('lang', 'en')
        self.lang_var = tk.StringVar(value=self.lang)
        self._en_title = root.title()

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
        self._tab_en = {}
        self.device_info_labels = {}
        self.frp_status_labels = {}
        self.repair_profile_labels = {}

        self.create_ui()
        setup_global_scrolling(self.root)
        self.apply_language()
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

        self.create_home_tab()
        self.tab_connect = self.create_connect_tab()
        self.tab_imei = self.create_imei_tab()
        self.tab_frp = self.create_frp_tab()
        self.tab_repair = self.create_repair_tab()
        self.create_partition_tab()
        self.create_wizard_tab()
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

        lang_row = tk.Frame(right, bg=COLORS['card'])
        lang_row.pack(side=tk.TOP, fill=tk.X, pady=(0, 6))
        for code, label in [('en', 'EN'), ('tr', 'TR')]:
            ttk.Radiobutton(lang_row, text=label, value=code,
                            variable=self.lang_var, command=self.set_language
                            ).pack(side=tk.RIGHT, padx=(4, 0))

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
    # ------------------------------------------------------------------
    # Home / Flow hub (simplified landing screen)
    # ------------------------------------------------------------------
    TAB_ALIASES = {
        'home': ['home', 'ana sayfa'],
        'connect': ['connect', 'bağlan'],
        'imei fix': ['imei fix', 'imei onarımı'],
        'frp unlock': ['frp unlock', 'frp kaldırma'],
        'imei repair': ['imei repair', 'imei tamiri'],
        'partition manager': ['partition manager', 'bölüm yöneticisi'],
        'imei wizard': ['imei wizard', 'imei sihirbazı'],
        'device info': ['device info', 'cihaz bilgis'],
        'general log': ['general log', 'genel günlük'],
    }

    def _select_tab_by_text(self, fragment):
        f = (fragment or '').lower().strip()
        wanted = [f] + self.TAB_ALIASES.get(f, [])
        # Also allow matching by a contained canonical key.
        for key, aliases in self.TAB_ALIASES.items():
            if f == key or f in key or key in f:
                wanted += aliases + [key]
        try:
            for i in range(self.notebook.index('end')):
                text = self.notebook.tab(i, 'text').lower()
                if any(w and w in text for w in wanted):
                    self.notebook.select(i)
                    return True
        except Exception:
            pass
        return False

    def create_home_tab(self):
        tab = tk.Frame(self.notebook, bg=COLORS['bg'])
        self.notebook.add(tab, text="  🏠  Home  ")
        tab.columnconfigure(0, weight=1)

        wrap = tk.Frame(tab, bg=COLORS['bg'])
        wrap.grid(row=0, column=0, sticky='nsew', padx=26, pady=22)
        tab.rowconfigure(0, weight=1)

        # Hero
        hero = tk.Frame(wrap, bg=COLORS['bg'])
        hero.pack(fill=tk.X)
        tk.Label(hero, text="Phone Repair Center", bg=COLORS['bg'],
                 fg=COLORS['header_fg'], font=("Segoe UI", 24, "bold")).pack(anchor='w')
        tk.Label(hero,
                 text="Choose a job. The app detects the phone and guides the full flow with real commands and backups.",
                 bg=COLORS['bg'], fg=COLORS['muted'], font=("Segoe UI", 11)
                 ).pack(anchor='w', pady=(2, 12))

        # Device strip
        strip = tk.Frame(wrap, bg=COLORS['card'], highlightbackground=COLORS['border'],
                         highlightthickness=1)
        strip.pack(fill=tk.X, pady=(0, 18))
        srow = tk.Frame(strip, bg=COLORS['card'])
        srow.pack(fill=tk.X, padx=18, pady=12)
        self.home_device_var = tk.StringVar(value="No device checked yet.")
        tk.Label(srow, textvariable=self.home_device_var, bg=COLORS['card'],
                 fg=COLORS['header_fg'], font=("Segoe UI", 10, "bold"),
                 anchor='w').pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(srow, text="🔎  Check phone", style='Primary.TButton',
                   command=self.home_refresh).pack(side=tk.RIGHT)

        # Three flow cards
        cards = tk.Frame(wrap, bg=COLORS['bg'])
        cards.pack(fill=tk.X)
        for i in range(3):
            cards.columnconfigure(i, weight=1, uniform='homecard')

        def flow_card(col, icon, title, desc, bullets, btn_text, on_click, accent):
            card = tk.Frame(cards, bg=COLORS['card'], highlightbackground=COLORS['border'],
                            highlightthickness=1)
            card.grid(row=0, column=col, sticky='nsew', padx=(0 if col == 0 else 8, 8 if col == 2 else 0))
            top = tk.Frame(card, bg=COLORS['card'])
            top.pack(fill=tk.X, padx=18, pady=(18, 0))
            tk.Label(top, text=icon, bg=accent[0], fg=accent[1], font=("Segoe UI", 20),
                     width=2, height=1).pack(side=tk.LEFT, padx=(0, 12))
            tk.Label(top, text=title, bg=COLORS['card'], fg=COLORS['header_fg'],
                     font=("Segoe UI", 14, "bold"), anchor='w').pack(side=tk.LEFT, fill=tk.X)
            body = tk.Frame(card, bg=COLORS['card'])
            body.pack(fill=tk.BOTH, expand=True, padx=18, pady=(10, 6))
            tk.Label(body, text=desc, bg=COLORS['card'], fg=COLORS['fg'],
                     font=("Segoe UI", 9), wraplength=300, justify=tk.LEFT,
                     anchor='w').pack(fill=tk.X)
            for b in bullets:
                tk.Label(body, text="• " + b, bg=COLORS['card'], fg=COLORS['muted'],
                         font=("Segoe UI", 8), wraplength=300, justify=tk.LEFT,
                         anchor='w').pack(fill=tk.X, pady=(3, 0))
            foot = tk.Frame(card, bg=COLORS['card'])
            foot.pack(fill=tk.X, padx=18, pady=(8, 18))
            ttk.Button(foot, text=btn_text, style='Primary.TButton',
                       command=on_click).pack(fill=tk.X)

        flow_card(
            0, "📱", "IMEI Repair",
            "Qualcomm / MediaTek / Samsung Exynos guided repair with automatic method selection.",
            ["Diag NV550 or QCN route (Qualcomm)", "NVRAM zip / Patch Cert (MediaTek)",
             "Samsung EFS backup & restore", "Backup first · verify after write"],
            "Start IMEI Wizard", self.home_go_imei, (COLORS['accent_soft'], COLORS['info']))

        flow_card(
            1, "🔓", "FRP Unlock",
            "Read the real lock state, then use the method matching ADB / Fastboot / Download / EDL mode.",
            ["One-click security-state diagnosis", "ADB cleanup (authorized)",
             "Fastboot FRP erase (unlocked BL)", "Odin / EDL guidance for locked Samsung"],
            "Start FRP Wizard", self.frp_wizard_start, (COLORS['warning_soft'], COLORS['warning']))

        flow_card(
            2, "💾", "Backup & Partitions",
            "Protect IMEI/EFS/NVRAM before any repair; browse and read/write raw partitions.",
            ["Critical IMEI data backup (EFS/NV/NVRAM)", "Partition Manager: list · read · write · erase",
             "MTK NVRAM zip restore", "Brick-protection on boot-chain areas"],
            "Open Partition Manager", self.home_go_partitions,
            (COLORS['success_soft'], COLORS['success']))

        # Quick IMEI bar
        quick = tk.Frame(wrap, bg=COLORS['card'], highlightbackground=COLORS['border'],
                         highlightthickness=1)
        quick.pack(fill=tk.X, pady=(18, 0))
        q = tk.Frame(quick, bg=COLORS['card'])
        q.pack(fill=tk.X, padx=18, pady=14)
        tk.Label(q, text="Quick IMEI:", bg=COLORS['card'], fg=COLORS['muted'],
                 font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT)
        self.home_imei_var = tk.StringVar()
        tk.Entry(q, textvariable=self.home_imei_var, font=("Consolas", 12),
                 width=20).pack(side=tk.LEFT, padx=10)
        ttk.Button(q, text="Use in Wizard", command=self.home_use_imei).pack(side=tk.LEFT, padx=(0, 8))
        tk.Label(q, text="The wizard detects the chipset and picks NV / QCN / NVRAM / EFS automatically.",
                 bg=COLORS['card'], fg=COLORS['muted'], font=("Segoe UI", 8)
                 ).pack(side=tk.LEFT)

        return tab

    def home_refresh(self):
        def task():
            devs = self.adb.get_devices()
            if not devs:
                self.root.after(0, lambda: self.home_device_var.set(
                    "No ADB device. Connect phone, enable USB debugging — or use Connect / Fastboot / EDL."))
                return False, "no device"
            dev = devs[0]
            _k, profile, cn, soc = self.repair_manager.detect_profile(dev)
            model = self.adb.get_prop('ro.product.model', dev) or cn or '?'
            imei = self.adb.get_imei(dev)
            text = f"✓ {model}  ·  {cn}  ·  {soc or profile.get('soc','')}  ·  {profile.get('name','')}"
            if imei and imei != '---':
                text += f"  ·  IMEI {imei}"
                self.root.after(0, lambda: self.home_imei_var.set(imei))
            self.root.after(0, lambda: self.home_device_var.set(text))
            return True, text
        self.run_task("Home device check", task)

    def home_use_imei(self):
        v = self.home_imei_var.get().strip()
        if v:
            self.new_imei_var.set(v)
            self.repair_imei_var.set(v)
        self._select_tab_by_text("IMEI Wizard")

    def home_go_imei(self):
        # Sync typed IMEI and preselect the method matching the last detected profile.
        v = self.home_imei_var.get().strip()
        if v:
            self.new_imei_var.set(v)
            self.repair_imei_var.set(v)
        try:
            devs = self.adb.get_devices()
            if devs:
                key, _p, _c, _s = self.repair_manager.detect_profile(devs[0])
                mid = {'samsung_exynos': 'samsung_efs', 'xiaomi_mtk': 'mtk_nvram',
                       'generic_mtk': 'mtk_nvram', 'tucana': 'qc_qcn',
                       'samsung_qualcomm': 'qc_qcn'}.get(key, 'qc_nv')
                self._wizard_select(mid)
        except Exception:
            pass
        self._select_tab_by_text("IMEI Wizard")

    def home_go_frp(self):
        if self._select_tab_by_text("FRP Unlock"):
            try:
                self.check_frp_status()
            except Exception:
                pass

    def home_go_partitions(self):
        self._select_tab_by_text("Partition Manager")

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

        hero = tk.Button(left, text="🧭  FRP REMOVE WIZARD  (Simple)",
                         command=self.frp_wizard_start,
                         bg=COLORS['accent'], fg='#ffffff', relief='flat',
                         activebackground=COLORS['accent_hover'], activeforeground='#ffffff',
                         font=("Segoe UI", 11, "bold"), cursor='hand2', padx=10, pady=11)
        hero.pack(fill=tk.X, pady=(0, 10))

        # ---- Security / FRP state panel ----
        c1, b1 = self._card(left, "FRP / Security State", "🛡")
        c1.pack(fill=tk.X, pady=(0, 10))

        self.frp_banner = tk.Label(
            b1, text="FRP state not read yet.\nConnect an authorized phone and press Read.",
            bg=COLORS['card_alt'], fg=COLORS['muted'],
            font=("Segoe UI", 9, "bold"), wraplength=330, justify=tk.LEFT, anchor='w',
            padx=10, pady=8)
        self.frp_banner.pack(fill=tk.X, pady=(0, 8))

        fields = [
            ('frp_lock', 'FRP Lock'), ('setup', 'Setup Wizard'),
            ('oem', 'OEM Unlock'), ('bl', 'Bootloader'),
            ('vboot', 'Verified Boot'), ('google', 'Google Acct'),
            ('knox', 'Knox / TIMA'), ('frp_part', 'FRP Partition'),
        ]
        grid = tk.Frame(b1, bg=COLORS['card'])
        grid.pack(fill=tk.X)
        for i, (key, label) in enumerate(fields):
            r, c = divmod(i, 2)
            cell = tk.Frame(grid, bg=COLORS['card_alt'])
            cell.grid(row=r, column=c, sticky='ew', padx=3, pady=2)
            grid.columnconfigure(c, weight=1)
            tk.Label(cell, text=label.upper(), bg=COLORS['card_alt'],
                     fg=COLORS['muted'], font=("Segoe UI", 7, "bold"),
                     anchor='w').pack(fill=tk.X, padx=8, pady=(4, 0))
            val = tk.Label(cell, text="—", bg=COLORS['card_alt'],
                           fg=COLORS['header_fg'], font=("Consolas", 9, "bold"),
                           anchor='w')
            val.pack(fill=tk.X, padx=8, pady=(0, 4))
            self.frp_status_labels[key] = val

        ttk.Button(b1, text="🔍  Read FRP / Security State", style='Primary.TButton',
                   command=self.check_frp_status).pack(fill=tk.X, pady=(10, 0))

        # ---- DFTPro-style mode actions ----
        c2, b2 = self._card(left, "FRP Methods by Mode", "🔓")
        c2.pack(fill=tk.X, pady=(0, 10))
        tk.Label(b2,
                 text="Pick the method matching the phone's current mode. "
                      "ADB cleanup only works if USB debugging was authorized before the reset.",
                 bg=COLORS['card'], fg=COLORS['warning'],
                 font=("Segoe UI", 8), wraplength=330, justify=tk.LEFT
                 ).pack(anchor='w', pady=(0, 8))

        tk.Label(b2, text="①  ADB authorized (phone boots to launcher)",
                 bg=COLORS['card'], fg=COLORS['info'],
                 font=("Segoe UI", 8, "bold")).pack(anchor='w')
        for brand, icon in [('samsung', '📘'), ('xiaomi', '📙'), ('generic', '📗')]:
            ttk.Button(b2, text=f"{icon}  {brand.title()} FRP Cleanup",
                       command=lambda br=brand: self.frp_adb_unlock(br)
                       ).pack(fill=tk.X, pady=2)

        tk.Label(b2, text="②  Bootloader / Fastboot (unlocked BL)",
                 bg=COLORS['card'], fg=COLORS['info'],
                 font=("Segoe UI", 8, "bold")).pack(anchor='w', pady=(8, 0))
        ttk.Button(b2, text="🧨  Erase FRP Partition (Fastboot)",
                   style='Danger.TButton',
                   command=self.frp_fastboot_erase).pack(fill=tk.X, pady=2)

        tk.Label(b2, text="③  Locked modern Samsung / Qualcomm",
                 bg=COLORS['card'], fg=COLORS['info'],
                 font=("Segoe UI", 8, "bold")).pack(anchor='w', pady=(8, 0))
        row_svc = tk.Frame(b2, bg=COLORS['card'])
        row_svc.pack(fill=tk.X)
        ttk.Button(row_svc, text="📥 Samsung Download / Odin",
                   command=self.frp_samsung_download_guide).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))
        ttk.Button(row_svc, text="⚡ EDL 9008 Guide",
                   command=self.frp_edl_guide).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(3, 0))
        tk.Label(b2,
                 text="On locked new Samsung/HyperOS, real FRP removal often needs the account "
                      "credentials, an authorized service tool or a model-specific exploit — "
                      "this app does not bypass those security servers.",
                 bg=COLORS['card'], fg=COLORS['muted'],
                 font=("Segoe UI", 7), wraplength=330, justify=tk.LEFT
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

        # ---- Simplified Quick Repair (primary flow) ----
        qc, qb = self._card(left, "Quick IMEI Repair", "🚀")
        qc.pack(fill=tk.X, pady=(0, 10))
        self._quick_card = qc
        self.quick_mode_var = tk.StringVar(value="Mode: checking…")
        self.quick_imei_var = tk.StringVar(value="IMEI: —")
        tk.Label(qb, textvariable=self.quick_mode_var, bg=COLORS['card'],
                 fg=COLORS['info'], font=("Segoe UI", 9, "bold"),
                 anchor='w', wraplength=320, justify=tk.LEFT).pack(fill=tk.X)
        tk.Label(qb, textvariable=self.quick_imei_var, bg=COLORS['card'],
                 fg=COLORS['muted'], font=("Consolas", 9),
                 anchor='w').pack(fill=tk.X, pady=(1, 8))
        tk.Label(qb, text="New IMEI (15 digits):", bg=COLORS['card'],
                 fg=COLORS['muted'], font=("Segoe UI", 8, "bold")).pack(anchor='w')
        self.tucana_quick_imei_var = tk.StringVar()
        tk.Entry(qb, textvariable=self.tucana_quick_imei_var,
                 font=("Consolas", 12)).pack(fill=tk.X, pady=(2, 8))
        self.quick_progress = ttk.Progressbar(qb, mode='determinate', maximum=7)
        self.quick_progress.pack(fill=tk.X)
        self.quick_status = tk.StringVar(value="Ready. Connect the phone, then press Repair.")
        tk.Label(qb, textvariable=self.quick_status, bg=COLORS['card'],
                 fg=COLORS['muted'], font=("Segoe UI", 8),
                 wraplength=320, justify=tk.LEFT, anchor='w').pack(fill=tk.X, pady=(4, 8))
        tk.Button(qb, text="🚀  ONE-CLICK REPAIR", command=self.tucana_quick_repair,
                  bg=COLORS['success_btn'], fg='#ffffff', relief='flat',
                  activebackground=COLORS['success_hover'], activeforeground='#ffffff',
                  font=("Segoe UI", 12, "bold"), cursor='hand2',
                  padx=10, pady=10).pack(fill=tk.X)
        adv_row = tk.Frame(qb, bg=COLORS['card'])
        adv_row.pack(fill=tk.X, pady=(8, 0))
        self._adv_open = False
        ttk.Button(adv_row, text="▸ Advanced manual steps (QCN / NV / Diag / QPST)",
                   style='Small.TButton', command=self._toggle_tucana_advanced
                   ).pack(fill=tk.X)

        # ---- Tucana verified advanced flow (collapsed by default) ----
        tc, tb = self._card(left, "Tucana / Mi Note 10 · Advanced", "⭐")
        self._tucana_card = tc
        tc.pack(fill=tk.X, pady=(0, 10))
        self.tucana_assets = RepairManager.find_tucana_assets()
        a = self.tucana_assets
        tk.Label(tb, text=(f"TWRP: {'found' if a['twrp'] else 'not found'}   "
                           f"Magisk: {'found' if a['magisk'] else 'not found'}   "
                           f"QCN bases: {len(a['qcns'])}"),
                 bg=COLORS['card'], fg=COLORS['muted'],
                 font=("Consolas", 8), anchor='w', justify=tk.LEFT).pack(fill=tk.X)
        tk.Label(tb, text="Base QCN (auto-detected from D:\\MiNote10 or browse):",
                 bg=COLORS['card'], fg=COLORS['muted'],
                 font=("Segoe UI", 8, "bold")).pack(anchor='w', pady=(6, 2))
        self.tucana_base_var = tk.StringVar(
            value=a['qcns'][0] if a['qcns'] else (a['patched_qcns'][0] if a['patched_qcns'] else ''))
        base_row = tk.Frame(tb, bg=COLORS['card'])
        base_row.pack(fill=tk.X)
        ttk.Combobox(base_row, textvariable=self.tucana_base_var,
                     values=a['qcns'] + a['patched_qcns']).pack(
            side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(base_row, text="…", width=3, style='Small.TButton',
                   command=self.tucana_browse_base).pack(side=tk.LEFT, padx=(4, 0))
        ttk.Button(tb, text="1 · Create Patched QCN  (msy.exe equivalent)",
                   style='Success.TButton',
                   command=self.tucana_patch_qcn).pack(fill=tk.X, pady=(8, 4))
        row_t = tk.Frame(tb, bg=COLORS['card'])
        row_t.pack(fill=tk.X)
        ttk.Button(row_t, text="2 · Zero NV (TWRP)", style='Danger.TButton',
                   command=self.tucana_zero_nv).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 3))
        ttk.Button(row_t, text="3 · Enable Diag",
                   command=self.repair_diag).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=(3, 0))
        row_t2 = tk.Frame(tb, bg=COLORS['card'])
        row_t2.pack(fill=tk.X, pady=(4, 0))
        ttk.Button(row_t2, text="4 · QPST Restore QCN", style='Primary.TButton',
                   command=self.tucana_qpst_restore).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 3))
        ttk.Button(row_t2, text="5 · Verify IMEI",
                   command=self.repair_verify_imei).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=(3, 0))
        row_t3 = tk.Frame(tb, bg=COLORS['card'])
        row_t3.pack(fill=tk.X, pady=(4, 0))
        ttk.Button(row_t3, text="📡 Diag Read IMEI (NV550)",
                   command=self.tucana_diag_read).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 3))
        ttk.Button(row_t3, text="✍ Direct Diag Write (no QPST)", style='Primary.TButton',
                   command=self.tucana_diag_write).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=(3, 0))
        ttk.Button(tb, text="📖  Full 14-Step Verified Guide",
                   command=lambda: self.open_guide_async('tucana_flow')
                   ).pack(fill=tk.X, pady=(6, 0))

        c1, b1 = self._card(left, "Device Profile", "📟")
        c1.pack(fill=tk.X, pady=(0, 10))
        self._repair_profile_card = c1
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
                   command=self.repair_detect).pack(fill=tk.X, pady=(8, 3))
        ttk.Button(b1, text="📖  Device-Specific Repair Guide",
                   command=self.repair_device_guide).pack(fill=tk.X)

        c2, b2 = self._card(left, "Repair Input", "🔧")
        c2.pack(fill=tk.X, pady=(0, 10))
        self.repair_imei_var = tk.StringVar()
        ttk.Entry(b2, textvariable=self.repair_imei_var,
                  font=("Consolas", 11)).pack(fill=tk.X, pady=(0, 6))
        ttk.Button(b2, text="⇩  Use IMEI from IMEI Fix tab",
                   command=self.repair_use_imei_tab).pack(fill=tk.X, pady=2)

        # Single / Dual IMEI + target slot
        slot_box = tk.Frame(b2, bg=COLORS['card_alt'],
                            highlightbackground=COLORS['border'], highlightthickness=1)
        slot_box.pack(fill=tk.X, pady=(8, 4))
        tk.Label(slot_box, text="IMEI SLOT CONFIGURATION",
                 bg=COLORS['card_alt'], fg=COLORS['muted'],
                 font=("Segoe UI", 7, "bold")).pack(anchor='w', padx=8, pady=(6, 2))
        count_row = tk.Frame(slot_box, bg=COLORS['card_alt'])
        count_row.pack(fill=tk.X, padx=8)
        self.imei_count_var = tk.StringVar(value="dual")
        ttk.Radiobutton(count_row, text="Single IMEI", value="single",
                        variable=self.imei_count_var,
                        command=self._toggle_imei2).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Radiobutton(count_row, text="Dual IMEI (SIM1 + SIM2)", value="dual",
                        variable=self.imei_count_var,
                        command=self._toggle_imei2).pack(side=tk.LEFT)

        self.imei2_row = tk.Frame(slot_box, bg=COLORS['card_alt'])
        self.imei2_row.pack(fill=tk.X, padx=8, pady=(6, 2))
        tk.Label(self.imei2_row, text="IMEI2:", bg=COLORS['card_alt'],
                 fg=COLORS['muted'], font=("Segoe UI", 8, "bold")).pack(side=tk.LEFT)
        self.repair_imei2_var = tk.StringVar()
        ttk.Entry(self.imei2_row, textvariable=self.repair_imei2_var,
                  font=("Consolas", 10)).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=6)
        ttk.Button(self.imei2_row, text="+1", style='Small.TButton', width=3,
                   command=self._autofill_imei2).pack(side=tk.LEFT)

        target_row = tk.Frame(slot_box, bg=COLORS['card_alt'])
        target_row.pack(fill=tk.X, padx=8, pady=(4, 8))
        tk.Label(target_row, text="Write target:", bg=COLORS['card_alt'],
                 fg=COLORS['muted'], font=("Segoe UI", 8, "bold")).pack(side=tk.LEFT)
        self.imei_target_var = tk.StringVar(value="both")
        ttk.Combobox(target_row, textvariable=self.imei_target_var,
                     values=["both", "slot1", "slot2"], state="readonly",
                     width=18).pack(side=tk.LEFT, padx=6)
        tk.Label(target_row, text="slot2 = IMEI2 only",
                 bg=COLORS['card_alt'], fg=COLORS['muted'],
                 font=("Segoe UI", 7)).pack(side=tk.LEFT)
        self._toggle_imei2()

        self.qcn_label = tk.Label(b2, text="No QCN file selected",
                                  bg=COLORS['card'], fg=COLORS['muted'],
                                  font=("Segoe UI", 8), wraplength=320,
                                  justify=tk.LEFT, anchor='w')
        self.qcn_label.pack(fill=tk.X, pady=(6, 2))
        ttk.Button(b2, text="📄  Select QCN File…",
                   command=self.repair_select_qcn).pack(fill=tk.X, pady=2)
        ttk.Button(b2, text="🔍  Inspect QCN & Edit IMEI",
                   style='Primary.TButton',
                   command=self.repair_inspect_qcn).pack(fill=tk.X, pady=(6, 2))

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
            ("✔ Verify IMEI", self.repair_verify_imei, 'primary'),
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

        # Critical IMEI/NV files backup & write
        cc, cb = self._card(left, "Critical IMEI Data", "🧬")
        cc.pack(fill=tk.X, pady=(0, 10))
        tk.Label(cb,
                  text=("Backs up the actual IMEI-bearing data: modemst1/2, fsg, fsc, "
                        "persist images AND the EFS/NV files (/efs/imei, nv_data, "
                        "/persist/rfs, NVRAM/NVDATA for MTK). Restore writes them back."),
                  bg=COLORS['card'], fg=COLORS['muted'],
                  font=("Segoe UI", 8), wraplength=330, justify=tk.LEFT
                  ).pack(anchor='w', pady=(0, 8))
        ttk.Button(cb, text="💾  Backup Critical IMEI Data",
                   style='Primary.TButton',
                   command=self.critical_backup).pack(fill=tk.X, pady=2)
        ttk.Button(cb, text="♻  Write / Restore Critical Backup",
                   style='Danger.TButton',
                   command=self.critical_restore).pack(fill=tk.X, pady=2)
        ttk.Button(cb, text="📦  Flash NVRAM .zip (MTK reference backups)",
                   command=self.critical_restore_zip).pack(fill=tk.X, pady=2)
        ttk.Button(cb, text="🔎  Check Phone Read/Write Access",
                   command=self.critical_check_access).pack(fill=tk.X, pady=(6, 2))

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

        # Advanced Tucana manual card is collapsed behind Quick Repair.
        try:
            self._tucana_card.pack_forget()
        except Exception:
            pass
        return tab

    def _toggle_tucana_advanced(self):
        card = getattr(self, '_tucana_card', None)
        if card is None:
            return
        self._adv_open = not getattr(self, '_adv_open', False)
        if self._adv_open:
            anchor = getattr(self, '_repair_profile_card', None)
            if anchor is not None:
                card.pack(fill=tk.X, pady=(0, 10), before=anchor)
            else:
                card.pack(fill=tk.X, pady=(0, 10))
        else:
            card.pack_forget()

    def tucana_quick_repair(self):
        """Simplified one-box flow: detect -> backup -> patch QCN -> diag -> write."""
        new_imei = self.tucana_quick_imei_var.get().strip()
        if not QCNManager.luhn_ok(new_imei):
            messagebox.showerror("IMEI", "Enter a valid 15-digit IMEI (Luhn check failed).")
            return
        self.repair_imei_var.set(new_imei)

        devs = self.adb.get_devices()
        if not devs:
            messagebox.showerror("No Device",
                                 "Connect the Tucana / Xiaomi phone and authorize ADB, then try again.")
            return
        dev = devs[0]
        _k, profile, codename, _soc = self.repair_manager.detect_profile(dev)

        if codename != 'tucana' and not messagebox.askyesno(
                "Device check",
                f"Detected '{codename or 'unknown'}', not 'tucana'.\n\n"
                "This quick flow is tuned for Mi Note 10 (tucana). Continue anyway?"):
            return

        if not messagebox.askyesno(
                "Quick IMEI Repair",
                f"Device: {codename}\nNew IMEI: {new_imei}\n\n"
                "The app will: read mode/IMEI, back up critical EFS/NV, patch a QCN base "
                "(SIM2 layout), enable Diag, then restore via QPST when available.\n\n"
                "NV zeroing / TWRP reboot stages stay in Advanced if the write is refused.\n\nContinue?"):
            return

        def set_progress(n, status):
            self.root.after(0, lambda: (
                self.quick_progress.configure(value=n),
                self.quick_status.set(status)))

        def task():
            rm = self.repair_manager
            try:
                cur = self.adb.get_imei(dev)
                self.root.after(0, lambda: self.quick_imei_var.set("IMEI: " + (cur or "restricted")))
                self.root.after(0, lambda: self.quick_mode_var.set(f"Mode: ADB · {codename}"))
            except Exception:
                pass

            set_progress(1, "Backing up critical EFS/NV…")
            self.log("Quick Repair: critical backup", 'info', 'repair')
            try:
                rm.backup_critical(profile, dev)
            except Exception as e:
                self.log(f"Backup warning: {e}", 'warning', 'repair')

            set_progress(3, "Preparing QCN base…")
            base = self.tucana_base_var.get().strip() if hasattr(self, 'tucana_base_var') else ''
            if not base or not Path(base).exists():
                base = (rm.find_tucana_assets().get('qcns') or [''])[0]
            if not base or not Path(base).exists():
                set_progress(0, "No QCN base — use Advanced → Select QCN.")
                self._ui(messagebox.showwarning, "QCN base missing",
                         "No Tucana QCN base was found.\nUse Advanced manual steps to select a QCN file.")
                return False, "no qcn base"

            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            patched = rm.backup_dir / f"Tucana_Quick_{new_imei}_{stamp}.qcn"
            set_progress(4, "Patching IMEI into QCN (SIM2)…")
            try:
                res = QCNManager.create_patched_copy(base, patched, new_imei, slots='sim2')
                self._qcn_path = res['dst']
                self.log(f"Quick patched QCN: {res['dst']} ({len(res['changes'])} changes)",
                         'success', 'repair')
                self.root.after(0, lambda: self.qcn_label.config(
                    text="📄 " + res['dst'], fg=COLORS['success']))
            except Exception as e:
                self.log(f"QCN patch failed: {e}", 'error', 'repair')
                self._ui(messagebox.showerror, "QCN patch", str(e))
                return False, "patch failed"

            set_progress(5, "Enabling Diag…")
            try:
                rm.enable_diag_mode(dev)
            except Exception as e:
                self.log(f"Diag warning: {e}", 'warning', 'repair')

            set_progress(6, "Restoring QCN over Diag/QPST…")
            qres = rm.qpst_restore(str(patched))
            if qres.get('ok'):
                set_progress(7, "QPST restore completed — reboot and Verify.")
                self._ui(messagebox.showinfo, "Quick Repair",
                         "QCN restored via QPST.\nReboot, then press Verify IMEI.")
            else:
                set_progress(6, "QPST unavailable — follow QFIL steps in Repair Log.")
                self.log("QPST agent unavailable; use Advanced → QPST/QFIL Restore with patched file.",
                         'warning', 'repair')
                self._ui(messagebox.showinfo, "Next step",
                         "Patched QCN ready and Diag requested.\n"
                         "If QPST COM automation is unavailable, restore it with QPST/QFIL, then reboot.")
            return True, "quick repair done"

        self.run_task("Tucana Quick Repair", task)

    # ------------------------------------------------------------------
    # Partition Manager tab
    # ------------------------------------------------------------------
    @staticmethod
    def _fmt_size(n):
        try:
            n = float(n or 0)
        except Exception:
            return ""
        units = ["B", "KB", "MB", "GB"]
        i = 0
        while n >= 1024 and i < len(units) - 1:
            n /= 1024.0
            i += 1
        return f"{int(n)} B" if i == 0 else f"{n:.1f} {units[i]}"

    def create_partition_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  🗂  Partition Manager  ")
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(2, weight=1)

        top = tk.Frame(tab, bg=COLORS['card'],
                       highlightbackground=COLORS['border'], highlightthickness=1)
        top.grid(row=0, column=0, sticky='ew', padx=12, pady=(12, 6))
        hb = tk.Frame(top, bg=COLORS['card'])
        hb.pack(fill=tk.X, padx=14, pady=(10, 4))
        tk.Label(hb, text="🗂  Partition Manager", bg=COLORS['card'],
                 fg=COLORS['header_fg'], font=("Segoe UI", 13, "bold")).pack(side=tk.LEFT)
        self.pm_conn_label = tk.Label(hb, text="Mode: —", bg=COLORS['card'],
                                      fg=COLORS['muted'], font=("Segoe UI", 9, "bold"))
        self.pm_conn_label.pack(side=tk.LEFT, padx=14)
        ttk.Button(hb, text="🔄  Refresh List", style='Primary.TButton',
                   command=self.pm_refresh).pack(side=tk.RIGHT)

        ab = tk.Frame(top, bg=COLORS['card'])
        ab.pack(fill=tk.X, padx=14, pady=(2, 10))
        self.pm_selected_var = tk.StringVar(value="No partition selected")
        tk.Label(ab, textvariable=self.pm_selected_var, bg=COLORS['card_alt'],
                 fg=COLORS['info'], font=("Consolas", 10, "bold"),
                 anchor='w', padx=10, pady=5).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
        ttk.Button(ab, text="💾 Read / Backup", command=self.pm_read).pack(side=tk.LEFT, padx=3)
        ttk.Button(ab, text="📂 Write Image…", command=self.pm_write).pack(side=tk.LEFT, padx=3)
        ttk.Button(ab, text="🧨 Erase", style='Danger.TButton',
                   command=self.pm_erase).pack(side=tk.LEFT, padx=3)

        paned = ttk.PanedWindow(tab, orient=tk.VERTICAL)
        paned.grid(row=2, column=0, sticky='nsew', padx=12, pady=(6, 12))

        tree_card = tk.Frame(paned, bg=COLORS['card'],
                             highlightbackground=COLORS['border'], highlightthickness=1)
        tree_wrap = tk.Frame(tree_card, bg=COLORS['card'])
        tree_wrap.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        tree = ttk.Treeview(tree_wrap, columns=('size', 'detail'),
                            show='tree headings', height=12)
        tree.heading('#0', text='Partition')
        tree.heading('size', text='Size')
        tree.heading('detail', text='Path / Type')
        tree.column('#0', width=240, anchor='w')
        tree.column('size', width=110, anchor='e')
        tree.column('detail', width=420, anchor='w')
        vsb = ttk.Scrollbar(tree_wrap, orient='vertical', command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        tree.bind('<<TreeviewSelect>>', self._pm_on_select)
        paned.add(tree_card, weight=3)

        log_card = tk.Frame(paned, bg=COLORS['card'],
                            highlightbackground=COLORS['border'], highlightthickness=1)
        lh = tk.Frame(log_card, bg=COLORS['card'])
        lh.pack(fill=tk.X, padx=10, pady=(8, 2))
        tk.Label(lh, text="Partition Log", bg=COLORS['card'], fg=COLORS['header_fg'],
                 font=("Segoe UI", 10, "bold")).pack(side=tk.LEFT)
        pm_log = scrolledtext.ScrolledText(
            log_card, wrap=tk.WORD, height=7, font=("Consolas", 9),
            bg=COLORS['text_area_bg'], fg=COLORS['text_area_fg'],
            insertbackground=COLORS['text_area_fg'], relief='flat', borderwidth=0)
        pm_log.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
        pm_log.configure(state=tk.DISABLED)
        for level, color in [('INFO', '#334155'), ('CMD', '#1d4ed8'),
                             ('OUT', '#64748b'), ('SUCCESS', '#15803d'),
                             ('ERROR', '#dc2626'), ('WARNING', '#b45309')]:
            pm_log.tag_config(level, foreground=color)
        self.logs['partition'] = pm_log
        paned.add(log_card, weight=1)

        self.pm_tree = tree
        self.pm_rows = []
        self.pm_mode = None
        self.pm_selected = None

    def _pm_on_select(self, _event=None):
        sel = self.pm_tree.selection()
        if not sel or not self.pm_rows:
            return
        try:
            row = self.pm_rows[int(sel[0])]
        except Exception:
            return
        self.pm_selected = row['name']
        detail = row.get('path') or row.get('type', '')
        self.pm_selected_var.set(f"{row['name']}   ·   {self._fmt_size(row.get('size'))}   ·   {detail}")

    def _pm_populate(self, mode, serial, rows):
        self.pm_mode = mode
        self.pm_rows = rows
        self.pm_selected = None
        self.pm_selected_var.set("No partition selected")
        self.pm_tree.delete(*self.pm_tree.get_children())
        for i, r in enumerate(rows):
            detail = r.get('path') or r.get('type', '')
            self.pm_tree.insert('', tk.END, iid=str(i), text=r['name'],
                                values=(self._fmt_size(r.get('size')), detail))
        if mode == 'adb':
            self.pm_conn_label.config(text=f"Mode: ADB · {serial} · {len(rows)} partitions",
                                      fg=COLORS['success'])
        elif mode == 'fastboot':
            self.pm_conn_label.config(text=f"Mode: Fastboot · {serial} · {len(rows)} partitions",
                                      fg=COLORS['info'])
        else:
            self.pm_conn_label.config(text="Mode: No device (ADB or Fastboot)",
                                      fg=COLORS['error'])

    def pm_refresh(self):
        def task():
            adb_devs = self.adb.get_devices()
            fb_devs = self.fastboot.get_devices()
            if adb_devs:
                dev = adb_devs[0]
                self.log("Listing partitions via ADB/by-name ...", 'info', 'partition')
                rows = self.repair_manager.list_adb_partitions(dev)
                mode, serial = 'adb', dev
            elif fb_devs:
                dev = fb_devs[0]
                self.log("Listing partitions via fastboot getvar all ...", 'info', 'partition')
                rows = self.repair_manager.fastboot_partitions()
                mode, serial = 'fastboot', dev
            else:
                mode, serial, rows = None, None, []
                self.log("No ADB/Fastboot device detected.", 'error', 'partition')
            self.log(f"{len(rows)} partitions found ({mode})", 'success' if rows else 'warning',
                     'partition')
            self.root.after(0, lambda: self._pm_populate(mode, serial, rows))
            return bool(rows), mode
        self.run_task("Partition list", task)

    def _pm_require_selection(self):
        if not self.pm_selected:
            messagebox.showwarning("Partition Manager", "Select a partition from the list first.")
            return False
        return True

    def pm_read(self):
        if not self._pm_require_selection():
            return
        name = self.pm_selected
        if self.pm_mode != 'adb':
            messagebox.showinfo("Read Partition",
                                "Partition read/backup needs ADB in system or TWRP recovery.\n"
                                "Boot the phone to Android (root not required to list, but dd "
                                "read needs root/TWRP).")
            return
        out_dir = self.repair_manager.backup_dir / "partitions"

        def task():
            devs = self.adb.get_devices()
            if not devs:
                self._ui(messagebox.showerror, "No Device", "ADB device lost.")
                return False, "no device"
            self.log(f"Reading {name} ...", 'cmd', 'partition')
            path = self.repair_manager.read_partition(name, devs[0], out_dir)
            if path:
                self.log(f"Saved {name} -> {path}", 'success', 'partition')
                self._ui(messagebox.showinfo, "Read Complete", f"{name} backed up to:\n{path}")
                return True, str(path)
            self.log(f"Read failed for {name} (root/TWRP required).", 'error', 'partition')
            self._ui(messagebox.showerror, "Read Failed",
                     f"Could not read {name}. Root or TWRP shell is required for dd.")
            return False, "read failed"
        self.run_task(f"Read {name}", task)

    def pm_write(self):
        if not self._pm_require_selection():
            return
        name = self.pm_selected
        if RepairManager.is_protected(name):
            messagebox.showerror("Protected Partition",
                                 f"{name} is a boot-chain/security partition. Writing a wrong "
                                 "image can hard-brick the device; this action is blocked here.")
            return
        path = filedialog.askopenfilename(
            title=f"Select image to write to {name}",
            filetypes=[("Partition image", "*.img"), ("All files", "*.*")])
        if not path:
            return
        if not messagebox.askyesno("Write Partition",
                                   f"Write this image to partition '{name}'?\n\n{path}\n\n"
                                   "A wrong image can break the device. Continue only if this "
                                   "image is correct for this exact partition/device."):
            return

        def task():
            if self.pm_mode == 'fastboot':
                self.log(f"fastboot flash {name} {Path(path).name}", 'cmd', 'partition')
                ok, out = self.fastboot.flash(name, path)
            else:
                devs = self.adb.get_devices()
                if not devs:
                    self._ui(messagebox.showerror, "No Device", "ADB device lost.")
                    return False, "no device"
                self.log(f"dd write {name} <- {Path(path).name}", 'cmd', 'partition')
                ok = self.repair_manager.write_partition(name, path, devs[0])
            if ok:
                self.log(f"Write OK: {name}", 'success', 'partition')
                self._ui(messagebox.showinfo, "Write Complete", f"{name} written successfully.")
            else:
                self.log(f"Write failed: {name}", 'error', 'partition')
                self._ui(messagebox.showerror, "Write Failed", f"Writing {name} failed. See Partition Log.")
            return ok, "write"
        self.run_task(f"Write {name}", task)

    def pm_erase(self):
        if not self._pm_require_selection():
            return
        name = self.pm_selected
        if RepairManager.is_protected(name):
            messagebox.showerror("Protected Partition",
                                 f"{name} is critical boot/security data. Erasing it can "
                                 "hard-brick the device; this action is blocked.")
            return
        if not messagebox.askyesno("Erase Partition",
                                   f"ERASE partition '{name}'?\n\nAll data in this partition is "
                                   "destroyed. Continue only with a verified backup."):
            return
        if not messagebox.askyesno("Final Confirmation",
                                   f"Are you absolutely sure you want to erase {name}?"):
            return

        def task():
            if self.pm_mode == 'fastboot':
                self.log(f"fastboot erase {name}", 'cmd', 'partition')
                ok, out = self.fastboot.erase(name)
            else:
                devs = self.adb.get_devices()
                if not devs:
                    self._ui(messagebox.showerror, "No Device", "ADB device lost.")
                    return False, "no device"
                self.log(f"Erasing {name} ...", 'cmd', 'partition')
                ok = self.repair_manager.erase_partition(name, devs[0])
            if ok:
                self.log(f"Erase OK: {name}", 'success', 'partition')
                self._ui(messagebox.showinfo, "Erase Complete", f"{name} erased.")
            else:
                self.log(f"Erase failed: {name}", 'error', 'partition')
                self._ui(messagebox.showerror, "Erase Failed", f"Could not erase {name}.")
            return ok, "erase"
        self.run_task(f"Erase {name}", task)

    # ------------------------------------------------------------------
    # IMEI Repair Wizard (DFTPro-style guided methods)
    # ------------------------------------------------------------------
    WIZARD_ACTION_LABELS = {
        'detect': '🔍 Detect', 'diag_enable': '📡 Diag', 'diag_read': '📖 NV Read',
        'diag_write': '✍ NV Write', 'qcn_backup': '🗄 QCN Backup',
        'critical_backup': '🧬 Critical Backup', 'qcn_edit': '🔎 QCN Edit',
        'zero_nv': '🧨 Zero NV', 'qpst_restore': '⚡ QPST Restore',
        'verify': '✔ Verify', 'check_access': '🔎 Access',
        'nvram_zip': '📦 NVRAM Zip', 'critical_restore': '♻ Restore',
    }

    def create_wizard_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  🧭  IMEI Wizard  ")
        tab.columnconfigure(1, weight=1)
        tab.rowconfigure(0, weight=1)

        # ---- Left: method selector ----
        left = tk.Frame(tab, bg=COLORS['bg'], width=300)
        left.grid(row=0, column=0, sticky='nsew', padx=(12, 6), pady=12)
        left.grid_propagate(False)
        left.configure(width=300)

        tk.Label(left, text="IMEI Repair Methods", bg=COLORS['bg'],
                 fg=COLORS['header_fg'], font=("Segoe UI", 12, "bold"),
                 anchor='w').pack(fill=tk.X, padx=8, pady=(2, 8))

        self._wizard_selected = IMEI_WIZARD_METHODS[0]['id']
        self._wizard_done = {m['id']: set() for m in IMEI_WIZARD_METHODS}
        self._wizard_method_btns = {}

        list_wrap = tk.Frame(left, bg=COLORS['bg'])
        list_wrap.pack(fill=tk.BOTH, expand=True)
        for m in IMEI_WIZARD_METHODS:
            b = tk.Button(list_wrap, anchor='w', justify=tk.LEFT, wraplength=262,
                          text=f"{m['icon']}  {m['title']}\n      {m['applies']}",
                          font=("Segoe UI", 9, "bold"), relief='flat', bd=0,
                          bg=COLORS['card'], fg=COLORS['fg'],
                          activebackground=COLORS['accent_soft'],
                          activeforeground=COLORS['header_fg'],
                          padx=10, pady=8, cursor='hand2',
                          command=lambda mid=m['id']: self._wizard_select(mid))
            b.pack(fill=tk.X, pady=4, padx=2)
            self._wizard_method_btns[m['id']] = b

        tk.Label(left,
                 text="All operations are logged. Back up QCN/NVRAM/Critical data first. "
                      "IMEI changes may be illegal.",
                 bg=COLORS['bg'], fg=COLORS['muted'], font=("Segoe UI", 7),
                 wraplength=270, justify=tk.LEFT).pack(fill=tk.X, padx=8, pady=(8, 2))

        # ---- Right: scrollable method detail ----
        outer, inner, canvas = make_scroll_column(tab, width=780)
        outer.grid(row=0, column=1, sticky='nsew', padx=(6, 12), pady=12)
        bind_column_wheel(outer, canvas)
        self.wizard_right_inner = inner

        self._wizard_render()
        self._wizard_paint_buttons()

    def _wizard_paint_buttons(self):
        for mid, b in self._wizard_method_btns.items():
            if mid == self._wizard_selected:
                b.configure(bg=COLORS['accent_soft'], fg=COLORS['info'])
            else:
                b.configure(bg=COLORS['card'], fg=COLORS['fg'])

    def _wizard_select(self, mid):
        self._wizard_selected = mid
        self._wizard_paint_buttons()
        self._wizard_render()
        self.log(f"IMEI Wizard: {mid}", 'info', 'repair')

    def _wizard_run_action(self, key):
        table = {
            'detect': self.repair_detect,
            'diag_enable': self.repair_diag,
            'diag_read': self.tucana_diag_read,
            'diag_write': self.tucana_diag_write,
            'qcn_backup': self.repair_qcn_backup,
            'partition_backup': self.repair_backup,
            'critical_backup': self.critical_backup,
            'qcn_edit': self.repair_inspect_qcn,
            'zero_nv': self.tucana_zero_nv,
            'qpst_restore': self.tucana_qpst_restore,
            'verify': self.repair_verify_imei,
            'check_access': self.critical_check_access,
            'nvram_zip': self.critical_restore_zip,
            'critical_restore': self.critical_restore,
            'efs_backup': self.samsung_efs_backup,
            'efs_restore': self.samsung_efs_restore,
        }
        fn = table.get(key)
        if fn:
            try:
                fn()
            except Exception as e:
                self.log(f"Wizard action '{key}' error: {e}", 'error', 'repair')
                messagebox.showerror("Wizard", f"Action failed: {e}")
        else:
            messagebox.showinfo("Manual step",
                                "This step is performed in the external/service tool.\n"
                                "Follow the instructions in the step description.")

    def _wizard_render(self):
        inner = self.wizard_right_inner
        for w in inner.winfo_children():
            w.destroy()

        m = next((x for x in IMEI_WIZARD_METHODS if x['id'] == self._wizard_selected),
                 IMEI_WIZARD_METHODS[0])
        total = len(m['steps'])
        done_set = self._wizard_done[m['id']]

        # Header card
        head = tk.Frame(inner, bg=COLORS['card'], highlightbackground=COLORS['border'],
                         highlightthickness=1)
        head.pack(fill=tk.X, pady=(0, 10))
        hb = tk.Frame(head, bg=COLORS['card'])
        hb.pack(fill=tk.X, padx=16, pady=(14, 4))
        tk.Label(hb, text=f"{m['icon']}  {m['title']}", bg=COLORS['card'],
                 fg=COLORS['header_fg'], font=("Segoe UI", 15, "bold")).pack(anchor='w')
        risk_color = {'low': COLORS['success'], 'medium': COLORS['warning'],
                      'medium-high': '#ea580c', 'high': COLORS['error']}.get(m['risk'], COLORS['warning'])
        meta = tk.Frame(head, bg=COLORS['card'])
        meta.pack(fill=tk.X, padx=16)
        tk.Label(meta, text=m['applies'], bg=COLORS['accent_soft'], fg=COLORS['info'],
                 font=("Segoe UI", 8, "bold"), padx=8, pady=2).pack(side=tk.LEFT, padx=(0, 8))
        tk.Label(meta, text=f"Risk: {m['risk'].upper()}", bg=COLORS['card'], fg=risk_color,
                 font=("Segoe UI", 8, "bold")).pack(side=tk.LEFT)
        tk.Label(head, text=m['summary'], bg=COLORS['card'], fg=COLORS['fg'],
                 font=("Segoe UI", 9), wraplength=720, justify=tk.LEFT,
                 anchor='w').pack(fill=tk.X, padx=16, pady=(8, 2))
        tk.Label(head, text="Prerequisites: " + m['prereq'], bg=COLORS['card'],
                 fg=COLORS['muted'], font=("Segoe UI", 8, "italic"),
                 wraplength=720, justify=tk.LEFT, anchor='w').pack(fill=tk.X, padx=16, pady=(2, 14))

        # Target IMEI card (shared with Repair tab state)
        tcard = tk.Frame(inner, bg=COLORS['card'], highlightbackground=COLORS['border'],
                         highlightthickness=1)
        tcard.pack(fill=tk.X, pady=(0, 10))
        tr = tk.Frame(tcard, bg=COLORS['card'])
        tr.pack(fill=tk.X, padx=16, pady=10)
        tk.Label(tr, text="Target IMEI:", bg=COLORS['card'], fg=COLORS['muted'],
                 font=("Segoe UI", 8, "bold")).pack(side=tk.LEFT)
        tk.Entry(tr, textvariable=self.repair_imei_var, font=("Consolas", 11),
                 width=18).pack(side=tk.LEFT, padx=(6, 10))
        tk.Label(tr, text="Slot:", bg=COLORS['card'], fg=COLORS['muted'],
                 font=("Segoe UI", 8, "bold")).pack(side=tk.LEFT)
        ttk.Combobox(tr, textvariable=self.imei_target_var, width=7, state="readonly",
                     values=["both", "sim1", "sim2"]).pack(side=tk.LEFT, padx=(6, 10))
        ttk.Button(tr, text="⇩ From IMEI Fix tab", style='Small.TButton',
                   command=self.repair_use_imei_tab).pack(side=tk.LEFT)

        # Progress card
        pcard = tk.Frame(inner, bg=COLORS['card'], highlightbackground=COLORS['border'],
                         highlightthickness=1)
        pcard.pack(fill=tk.X, pady=(0, 10))
        pr = tk.Frame(pcard, bg=COLORS['card'])
        pr.pack(fill=tk.X, padx=16, pady=10)
        progress = ttk.Progressbar(pr, mode='determinate', maximum=total,
                                    value=len(done_set))
        progress.pack(side=tk.LEFT, fill=tk.X, expand=True)
        plabel = tk.Label(pr, text=f"{len(done_set)}/{total} completed", bg=COLORS['card'],
                          fg=COLORS['info'], font=("Segoe UI", 9, "bold"), width=16, anchor='e')
        plabel.pack(side=tk.LEFT, padx=(10, 0))

        # Step cards
        for idx, (title, detail, actions) in enumerate(m['steps'], start=1):
            card = tk.Frame(inner, bg=COLORS['card'], highlightbackground=COLORS['border'],
                            highlightthickness=1)
            card.pack(fill=tk.X, pady=5)
            row = tk.Frame(card, bg=COLORS['card'])
            row.pack(fill=tk.X, padx=14, pady=(10, 2))

            done_var = tk.BooleanVar(value=(idx - 1) in done_set)

            def toggle(_i=idx - 1, _v=done_var):
                if _v.get():
                    done_set.add(_i)
                else:
                    done_set.discard(_i)
                progress['value'] = len(done_set)
                plabel.config(text=f"{len(done_set)}/{total} completed")

            cb = tk.Checkbutton(row, variable=done_var, command=toggle, bg=COLORS['card'],
                                activebackground=COLORS['card'], bd=0,
                                selectcolor=COLORS['card_alt'])
            cb.pack(side=tk.LEFT, padx=(0, 8))
            num = tk.Label(row, text=str(idx), bg=COLORS['accent_soft'], fg=COLORS['info'],
                           font=("Segoe UI", 10, "bold"), width=2)
            num.pack(side=tk.LEFT, padx=(0, 8))
            tk.Label(row, text=title, bg=COLORS['card'], fg=COLORS['header_fg'],
                     font=("Segoe UI", 10, "bold"), anchor='w').pack(side=tk.LEFT, fill=tk.X, expand=True)

            tk.Label(card, text=detail, bg=COLORS['card'], fg=COLORS['muted'],
                     font=("Segoe UI", 9), wraplength=700, justify=tk.LEFT, anchor='w'
                     ).pack(fill=tk.X, padx=(58, 16), pady=(0, 6))

            if actions:
                ar = tk.Frame(card, bg=COLORS['card'])
                ar.pack(fill=tk.X, padx=(58, 16), pady=(0, 12))
                for label, key in actions:
                    ttk.Button(ar, text=label, style='Small.TButton',
                               command=lambda k=key: self._wizard_run_action(k)
                               ).pack(side=tk.LEFT, padx=(0, 6), pady=2)
            else:
                tk.Frame(card, bg=COLORS['card'], height=8).pack()

        # Translate freshly built wizard content when Turkish is active.
        if getattr(self, 'lang', 'en') == 'tr':
            try:
                self.apply_language(inner)
            except Exception:
                pass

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
    # Language / i18n
    # ==================================================================
    def tr_text(self, text):
        if not text or self.lang != 'tr':
            return text
        try:
            return TR_STRINGS.get(normalize_text(text), text)
        except Exception:
            return text

    def set_language(self, lang=None):
        chosen = lang or self.lang_var.get()
        self.lang = chosen if chosen in ('tr', 'en') else 'en'
        self.lang_var.set(self.lang)
        self.config_data['lang'] = self.lang
        save_app_config(self.config_data)
        self.apply_language(self.root)
        self.log(f"Language set to {self.lang.upper()}", 'info')

    def apply_language(self, root=None):
        root = root or self.root

        def walk(w):
            try:
                if 'text' in w.keys():
                    cur = w.cget('text')
                    if cur:
                        if not hasattr(w, '_en_text'):
                            w._en_text = cur
                        if self.lang == 'tr':
                            new = self.tr_text(w._en_text)
                        else:
                            new = w._en_text
                        if new != cur:
                            w.configure(text=new)
            except Exception:
                pass
            for child in w.winfo_children():
                walk(child)

        try:
            walk(root)
        except Exception:
            pass

        # Notebook tab labels
        try:
            nb = self.notebook
            for i, tab_id in enumerate(nb.tabs()):
                if tab_id not in self._tab_en:
                    self._tab_en[tab_id] = nb.tab(tab_id, 'text')
                en = self._tab_en[tab_id]
                nb.tab(tab_id, text=self.tr_text(en) if self.lang == 'tr' else en)
        except Exception:
            pass

        # Window title
        try:
            title = "IMEI Fix & FRP Unlock Tool " + self.APP_VERSION
            if self.lang == 'tr':
                title = "IMEI Onarım & FRP Kaldırma Aracı " + self.APP_VERSION
            self.root.title(title)
        except Exception:
            pass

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
                self.root.after(0, lambda: self.frp_banner.config(
                    text="No ADB device.\nConnect an authorized, booted phone (or complete ADB authorization).",
                    bg=COLORS['danger_soft'], fg=COLORS['error']))
                self.log("No ADB device for FRP status.", 'error', 'frp')
                return False, "No device"
            diag = FRPUnlocker(self.adb, self.fastboot).diagnose(devices[0])

            def apply_ui():
                d = diag
                values = {
                    'frp_lock': ('ON (pst=1)' if d['frp_pst'] == '1'
                                 else ('Setup screen' if d['on_setup'] else 'Off / not set')),
                    'setup': ('Incomplete' if (d['provisioned'] == '0' or d['setup_done'] == '0')
                              else ('Complete' if d['provisioned'] == '1' or d['setup_done'] == '1' else 'Unknown')),
                    'oem': ({'1': 'Allowed', '0': 'Disabled'}.get(d['oem_allowed'], 'Unknown')),
                    'bl': ({'1': 'Locked', '0': 'Unlocked'}.get(d['flash_locked'], 'Unknown')),
                    'vboot': (d['vboot'] or 'Unknown'),
                    'google': (d['google_count'] + ' ref.'),
                    'knox': ('Yes' if (d['tima'] or d['knox']) else 'No'),
                    'frp_part': ('Present' if d['frp_part'] else 'Not found'),
                }
                for k, v in values.items():
                    if k in self.frp_status_labels:
                        self.frp_status_labels[k].config(text=v)

                tone_bg = {'error': COLORS['danger_soft'], 'warning': COLORS['warning_soft'],
                           'success': COLORS['success_soft']}.get(d['tone'], COLORS['card_alt'])
                tone_fg = {'error': COLORS['error'], 'warning': COLORS['warning'],
                           'success': COLORS['success']}.get(d['tone'], COLORS['muted'])
                note = ("\n" + " ".join("• " + n for n in d['notes'][:2])) if d['notes'] else ""
                self.frp_banner.config(text=d['headline'] + note, bg=tone_bg, fg=tone_fg)

            self.root.after(0, apply_ui)
            self.log("FRP/Security state: " + diag['headline'],
                     'success' if diag['tone'] == 'success' else 'warning', 'frp')
            for n in diag['notes']:
                self.log("  note: " + n, 'info', 'frp')
            return True, diag['headline']
        self.run_task("Reading FRP / security state", task)

    def frp_samsung_download_guide(self):
        messagebox.showinfo(
            "Samsung Download / Odin FRP route",
            "Modern Samsung FRP cannot be erased with Google fastboot (Samsung uses Odin/Download mode).\n\n"
            "1) Power off. Hold Vol Up+Vol Down and plug USB, or Vol Down+Bixby/Power on older models → "
            "Download mode; press Vol Up to continue.\n"
            "2) Install the Samsung USB driver; Odin (Windows) should show a COM port.\n"
            "3) FRP removal on current binaries is security-patch dependent and often requires a "
            "model-specific combination/engineering firmware or an authorized service/credit tool.\n"
            "4) Flashing wrong BL/AP/CP/CSC can trip Knox or brick the device.\n\n"
            "If the phone is already set up and ADB is authorized, use the Samsung ADB Cleanup button first.")

    def frp_edl_guide(self):
        messagebox.showinfo(
            "EDL 9008 FRP route",
            "Qualcomm Emergency Download (9008) is a deep service mode.\n\n"
            "• Enter via test point / EDL cable / 'adb reboot edl' (when ADB works).\n"
            "• FRP in EDL is handled by professional firehose/auth tools or model-specific loaders; "
            "this app does not include proprietary loaders or auth servers.\n"
            "• For Xiaomi/Qualcomm, prefer the QCN/FRP partition route in the IMEI Repair tab when "
            "bootloader/root access exists.\n\n"
            "Wrong firehose files can hard-brick the device.")

    def frp_wizard_start(self):
        """4uKey-style simplified FRP flow: detect mode -> one recommended action."""
        win = tk.Toplevel(self.root)
        win.title("FRP Remove Wizard")
        win.configure(bg=COLORS['bg'])
        win.transient(self.root)
        win.grab_set()
        w, h = 600, 620
        win.geometry(f"{w}x{h}+{max(40, self.root.winfo_rootx() + 80)}+{max(30, self.root.winfo_rooty() + 50)}")

        tk.Label(win, text="🔓  FRP Remove — Guided Wizard", bg=COLORS['bg'],
                 fg=COLORS['header_fg'], font=("Segoe UI", 15, "bold")
                 ).pack(anchor='w', padx=20, pady=(18, 2))
        tk.Label(win, text="The app detects the connection mode and suggests the method that can actually work.",
                 bg=COLORS['bg'], fg=COLORS['muted'], font=("Segoe UI", 9),
                 wraplength=540, justify=tk.LEFT).pack(anchor='w', padx=20, pady=(0, 12))

        status = tk.Label(win, text="⏳ Detecting phone…", bg=COLORS['card_alt'],
                          fg=COLORS['info'], font=("Segoe UI", 10, "bold"),
                          anchor='w', padx=12, pady=10)
        status.pack(fill=tk.X, padx=20)

        rec = tk.Frame(win, bg=COLORS['card'], highlightbackground=COLORS['border'],
                       highlightthickness=1)
        rec.pack(fill=tk.X, padx=20, pady=12)
        rec_title = tk.Label(rec, text="Recommended action", bg=COLORS['card'],
                             fg=COLORS['muted'], font=("Segoe UI", 8, "bold"))
        rec_title.pack(anchor='w', padx=16, pady=(12, 2))
        rec_body = tk.Frame(rec, bg=COLORS['card'])
        rec_body.pack(fill=tk.X, padx=16, pady=(0, 14))

        tk.Label(win, text="All methods", bg=COLORS['bg'], fg=COLORS['muted'],
                 font=("Segoe UI", 9, "bold")).pack(anchor='w', padx=20)
        grid = tk.Frame(win, bg=COLORS['bg'])
        grid.pack(fill=tk.X, padx=20, pady=6)

        def launch(fn):
            try:
                win.grab_release()
            except Exception:
                pass
            win.destroy()
            fn()

        methods = [
            ("📘 Samsung ADB Cleanup", lambda: launch(lambda: self.frp_adb_unlock('samsung'))),
            ("📙 Xiaomi ADB Cleanup", lambda: launch(lambda: self.frp_adb_unlock('xiaomi'))),
            ("📗 Generic ADB Cleanup", lambda: launch(lambda: self.frp_adb_unlock('generic'))),
            ("⚡ Fastboot Erase FRP", lambda: launch(self.frp_fastboot_erase)),
            ("📥 Samsung Download / Odin", lambda: launch(self.frp_samsung_download_guide)),
            ("🧨 EDL 9008 Guide", lambda: launch(self.frp_edl_guide)),
        ]
        for i, (txt, cmd) in enumerate(methods):
            ttk.Button(grid, text=txt, command=cmd).grid(
                row=i // 2, column=i % 2, sticky='ew', padx=3, pady=3)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        # ---- Screen lock (PIN / pattern / password) ----
        tk.Label(win, text="Screen lock · PIN / Pattern / Password", bg=COLORS['bg'],
                 fg=COLORS['header_fg'], font=("Segoe UI", 9, "bold")
                 ).pack(anchor='w', padx=20, pady=(10, 2))
        lock_row = tk.Frame(win, bg=COLORS['bg'])
        lock_row.pack(fill=tk.X, padx=20)
        ttk.Button(lock_row, text="🔑 Clear via ADB (root / old Android)",
                    command=lambda: launch(self.screen_lock_clear_adb)
                    ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))
        ttk.Button(lock_row, text="🌐 Google Find My Device",
                   command=lambda: launch(lambda: webbrowser.open("https://www.google.com/android/find"))
                   ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=3)
        ttk.Button(lock_row, text="📱 Samsung Find",
                   command=lambda: launch(lambda: webbrowser.open("https://findmymobile.samsung.com"))
                   ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(3, 0))

        note = tk.Label(win,
                        text="FRP (Google account after reset) is different from the screen lock. On a "
                             "non-rooted, fully encrypted modern phone the screen-lock credential cannot be "
                             "deleted over ADB: use the official Google/Samsung remote unlock (buttons above) "
                             "or the synced account. The ADB Clear button works only with root or older Android "
                             "and removes the local key files after backing them up. This wizard cannot bypass "
                             "OEM auth servers or Knox.",
                        bg=COLORS['warning_soft'], fg=COLORS['warning'],
                        font=("Segoe UI", 8), wraplength=540, justify=tk.LEFT, anchor='w',
                        padx=10, pady=8)
        note.pack(fill=tk.X, padx=20, pady=(10, 6))

        foot = tk.Frame(win, bg=COLORS['bg'])
        foot.pack(fill=tk.X, padx=20, pady=(0, 16))
        ttk.Button(foot, text="Open full FRP Center",
                   command=lambda: (launch(lambda: self._select_tab_by_text("FRP Unlock")))
                   ).pack(side=tk.LEFT)
        ttk.Button(foot, text="Close", command=win.destroy).pack(side=tk.RIGHT)

        def set_rec(title, text, btn_text, btn_cmd, tone='info'):
            for w in rec_body.winfo_children():
                w.destroy()
            rec_title.config(text=title.upper())
            tk.Label(rec_body, text=text, bg=COLORS['card'], fg=COLORS['fg'],
                     font=("Segoe UI", 9), wraplength=500, justify=tk.LEFT,
                     anchor='w').pack(fill=tk.X, pady=(0, 10))
            if btn_text and btn_cmd:
                b = tk.Button(rec_body, text=btn_text, command=btn_cmd,
                              bg=COLORS['accent'] if tone == 'info' else COLORS['success_btn'],
                              fg='#fff', relief='flat', font=("Segoe UI", 11, "bold"),
                              activebackground=COLORS['accent_hover'], padx=16, pady=9,
                              cursor='hand2')
                b.pack(fill=tk.X)

        def detect():
            adb_devs = self.adb.get_devices()
            fb_devs = self.fastboot.get_devices()
            if adb_devs:
                dev = adb_devs[0]
                brand = (self.adb.get_prop('ro.product.manufacturer', dev) or '').lower()
                br = 'samsung' if 'samsung' in brand else ('xiaomi' if ('xiaomi' in brand or 'redmi' in brand) else 'generic')
                headline = f"✓ ADB device: {dev}"
                self.root.after(0, lambda: status.config(text=headline, fg=COLORS['success']))
                try:
                    d = FRPUnlocker(self.adb, self.fastboot).diagnose(dev)
                    self.root.after(0, lambda: status.config(
                        text=headline + "   ·   " + d['headline'],
                        fg=COLORS['success'] if d['tone'] == 'success' else COLORS['warning']))
                except Exception:
                    pass
                self.root.after(0, lambda: set_rec(
                    "Recommended · ADB cleanup",
                    "The phone is reachable over ADB. If USB debugging was authorized before the reset, "
                    "the brand cleanup can remove setup/account state. Works best when the phone still boots to launcher.",
                    f"▶  Start {br.title()} FRP Cleanup",
                    lambda: launch(lambda: self.frp_adb_unlock(br))))
            elif fb_devs:
                self.root.after(0, lambda: status.config(
                    text=f"⚡ Fastboot device: {fb_devs[0]}", fg=COLORS['info']))
                self.root.after(0, lambda: set_rec(
                    "Recommended · Fastboot",
                    "Bootloader/Fastboot access detected. On an unlocked bootloader, erasing the FRP "
                    "partition can clear Factory Reset Protection.",
                    "⚡  Erase FRP partition",
                    lambda: launch(self.frp_fastboot_erase)))
            else:
                self.root.after(0, lambda: status.config(
                    text="✗ No authorized ADB or Fastboot device", fg=COLORS['error']))
                self.root.after(0, lambda: set_rec(
                    "Choose the phone's current mode",
                    "If the phone shows the Google/Samsung lock after reset, ADB authorization was likely wiped. "
                    "Use Download/Odin (Samsung), EDL 9008 (Qualcomm service), or MTK BROM/Preloader. "
                    "On locked new models these require model-specific service files or authorized tools.",
                    None, None))

        threading.Thread(target=detect, daemon=True).start()

        if getattr(self, 'lang', 'en') == 'tr':
            try:
                self.apply_language(win)
            except Exception:
                pass

    def screen_lock_clear_adb(self):
        """Remove local screen-lock credential files on rooted/old Android.

        Non-rooted modern phones cannot clear the lock over ADB; in that case we
        route the user to the real alternatives (official remote unlock / Recovery).
        """
        devs = self.adb.get_devices()
        if not devs:
            states = self.adb.list_devices()
            if any(s == 'unauthorized' for _sn, s in states):
                messagebox.showwarning(
                    "Authorize ADB",
                    "The phone shows an UNAUTHORIZED ADB key.\n\n"
                    "Unlock the phone, accept the 'Allow USB debugging?' prompt "
                    "(check Always allow), then try again.")
            else:
                messagebox.showwarning(
                    "No ADB device",
                    "No authorized ADB phone.\n\n"
                    "For a non-rooted phone use the official remote buttons:\n"
                    "• Google Find My Device (secure/erase)\n"
                    "• Samsung Find / Find My Mobile (Unlock)\n\n"
                    "Or boot Recovery and Factory Reset (removes the PIN, but FRP may ask "
                    "for the previously synced Google account).")
            return

        dev = devs[0]
        if not messagebox.askyesno(
                "Clear screen lock",
                "This backs up then removes the local PIN / pattern / password files "
                "(gesture.key, password.key, locksettings.*).\n\n"
                "Works on ROOTED or older Android. On modern encrypted devices Gatekeeper/"
                "Keystore may still require the credential; then use the official remote unlock.\n\n"
                "Continue?"):
            return

        def task():
            ok, out = self.adb.shell('su -c id', dev, timeout=15)
            rooted = bool(ok and 'uid=0' in (out or ''))
            if not rooted:
                self.log("Screen-lock clear refused: ADB shell is not root.", 'warning', 'frp')
                choice = self._ui(
                    messagebox.askyesno, "Root required",
                    "ADB shell is NOT root, so lock files cannot be removed.\n\n"
                    "Use Google Find My Device / Samsung Find, or reboot to Recovery and "
                    "Factory Reset.\n\nReboot to Recovery now?")
                if choice:
                    self.adb.reboot('recovery', dev)
                    self.log("Rebooted to Recovery for factory reset.", 'info', 'frp')
                return False, "no root"

            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            bak = f"/sdcard/lockbak_{stamp}"
            backup_cmd = (
                f'su -c "mkdir -p {bak}; '
                f'cp /data/system/gesture.key /data/system/password.key '
                f'/data/system/locksettings.db /data/system/locksettings.db-wal /data/system/locksettings.db-shm '
                f'/data/system/users/0/locksettings.db /data/system/users/0/locksettings.db-wal '
                f'/data/system/users/0/locksettings.db-shm {bak}/ 2>/dev/null; chmod -R 777 {bak}"')
            self.log("Backing up lock files to " + bak, 'cmd', 'frp')
            self.adb.shell(backup_cmd, dev, timeout=60)

            rm_cmd = ('su -c "rm -f /data/system/gesture.key /data/system/password.key '
                      '/data/system/locksettings.db /data/system/locksettings.db-wal /data/system/locksettings.db-shm '
                      '/data/system/users/0/locksettings.db /data/system/users/0/locksettings.db-wal '
                      '/data/system/users/0/locksettings.db-shm"')
            self.log("Removing lock credential files…", 'cmd', 'frp')
            rok, rout = self.adb.shell(rm_cmd, dev, timeout=60)

            chk, cout = self.adb.shell('su -c "ls /data/system/*.key 2>/dev/null"', dev, timeout=30)
            remaining = [l for l in (cout or '').splitlines() if l.strip().endswith('.key')]
            if remaining:
                self.log("Some key files remain: " + ", ".join(remaining), 'warning', 'frp')
            else:
                self.log("Legacy lock key files removed.", 'success', 'frp')

            reboot = self._ui(
                messagebox.askyesno, "Done",
                "Lock credential files processed (backup in " + bak + ").\n\n"
                "Reboot the phone now? After reboot swipe / try any PIN; if the lock persists, "
                "the device uses Gatekeeper/Keystore — use the official remote unlock.")
            if reboot:
                self.adb.reboot('system', dev)
            return True, "lock clear attempted"

        self.run_task("Clear screen lock", task)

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
                try:
                    self.quick_mode_var.set(
                        f"Mode: ADB · {codename or '?'} · {profile.get('name','')}")
                except Exception:
                    pass
                try:
                    _imei = self.adb.get_imei(device)
                    self.quick_imei_var.set("Current IMEI: " + (_imei or "restricted / unknown"))
                except Exception:
                    pass
            self.root.after(0, apply_ui)
            self.log(f"Detected {codename} → {key} ({profile.get('name')})",
                     'success', 'repair')
            self.log(f"Method: {profile.get('imei_method')} | {profile.get('notes')}",
                     'info', 'repair')
            if profile.get('capability') == 'limited':
                self.log("LIMITED/SECURE DEVICE: free software IMEI change may be blocked. "
                         "Open 'Device-Specific Repair Guide' before any erase/write.", 'warning', 'repair')
            return True, key
        self.run_task("Detecting device", task)

    def repair_device_guide(self):
        """Open the guide matching the connected/cached device codename."""
        key = 'imei_repair'
        codename = ''
        try:
            devices = self.adb.get_devices()
            if devices:
                codename = (self.adb.get_prop('ro.product.device', devices[0]) or '').strip().lower()
        except Exception:
            codename = ''
        if not codename:
            for field, lbl in self.repair_profile_labels.items():
                if field == 'Codename':
                    codename = (lbl.cget('text') or '').strip().lower()
        if codename == 'garnet':
            key = 'garnet_flow'
        elif codename == 'tucana':
            key = 'tucana_flow'
        elif codename in DEVICE_PROFILES:
            key = 'imei_repair'
        self.open_guide_async(key)

    def repair_use_imei_tab(self):
        value = self.new_imei_var.get().strip()
        if value:
            self.repair_imei_var.set(value)
            self.log(f"IMEI copied from IMEI Fix tab: {value}", 'info', 'repair')
        else:
            messagebox.showwarning("No IMEI", "Generate or enter an IMEI in the IMEI Fix tab first.")

    def _toggle_imei2(self):
        if not hasattr(self, 'imei2_row'):
            return
        if self.imei_count_var.get() == 'dual':
            self.imei2_row.pack(fill=tk.X, padx=8, pady=(6, 2))
        else:
            self.imei2_row.pack_forget()

    def _autofill_imei2(self):
        v = self.repair_imei_var.get().strip()
        if QCNManager.luhn_ok(v):
            self.repair_imei2_var.set(QCNManager.companion_imei(v))
        else:
            messagebox.showwarning("IMEI2", "Enter a valid 15-digit IMEI1 first.")

    def _slot_code(self):
        """Map UI target selection to QCN patch slot code."""
        target = getattr(self, 'imei_target_var', None)
        val = target.get() if target else 'both'
        return {'slot1': 'sim1', 'slot2': 'sim2'}.get(val, 'both')

    def repair_select_qcn(self):
        path = filedialog.askopenfilename(
            title="Select QCN file",
            filetypes=[("QCN files", "*.qcn"), ("All files", "*.*")])
        if path:
            self._qcn_path = path
            self.qcn_label.config(text="📄 " + path, fg=COLORS['success'])
            self.log(f"QCN selected: {path}", 'success', 'repair')

    def repair_inspect_qcn(self):
        path = self._qcn_path
        if not path:
            path = filedialog.askopenfilename(
                title="Select QCN file",
                filetypes=[("QCN files", "*.qcn"), ("All files", "*.*")])
            if not path:
                return
            self._qcn_path = path
            self.qcn_label.config(text="📄 " + path, fg=COLORS['success'])

        qcn_path = path

        def task():
            try:
                report = QCNManager.inspect_file(qcn_path)
            except Exception as e:
                self.log(f"QCN inspect failed: {e}", 'error', 'repair')
                self._ui(messagebox.showerror, "QCN Error", str(e))
                return False, "inspect failed"
            self.log(f"QCN scanned: {report['size']} bytes, "
                     f"{len(report['records'])} IMEI record(s), "
                     f"{len(report['distinct'])} distinct IMEI(s)",
                     'success' if report['records'] else 'warning', 'repair')
            for imei in report['distinct']:
                self.log(f"QCN IMEI found: {imei}", 'success', 'repair')
            self._ui(self._show_qcn_editor, qcn_path, report)
            return True, "inspected"

        self.run_task("Inspecting QCN", task)

    def _show_qcn_editor(self, qcn_path, report):
        dlg = tk.Toplevel(self.root)
        dlg.title("QCN IMEI Editor")
        dlg.configure(bg=COLORS['bg'])
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.geometry("680x640")

        # Header
        head = tk.Frame(dlg, bg=COLORS['card'],
                        highlightbackground=COLORS['border'], highlightthickness=1)
        head.pack(fill=tk.X, padx=12, pady=(12, 8))
        tk.Label(head, text="🗄️", bg=COLORS['accent_soft'], fg=COLORS['accent'],
                 font=("Segoe UI", 18), width=2).pack(side=tk.LEFT, padx=12, pady=10)
        hb = tk.Frame(head, bg=COLORS['card'])
        hb.pack(side=tk.LEFT, fill=tk.X, expand=True, pady=8)
        tk.Label(hb, text="QCN IMEI Inspector & Patcher", bg=COLORS['card'],
                 fg=COLORS['header_fg'], font=("Segoe UI", 13, "bold")).pack(anchor='w')
        tk.Label(hb, text=f"{Path(qcn_path).name}  ·  {report['size']:,} bytes",
                 bg=COLORS['card'], fg=COLORS['muted'],
                 font=("Consolas", 8)).pack(anchor='w')

        # Report
        rep_card = tk.Frame(dlg, bg=COLORS['card'],
                            highlightbackground=COLORS['border'], highlightthickness=1)
        rep_card.pack(fill=tk.BOTH, expand=True, padx=12)
        rep = scrolledtext.ScrolledText(
            rep_card, wrap=tk.WORD, font=("Consolas", 9), height=10,
            bg=COLORS['text_area_bg'], fg=COLORS['text_area_fg'],
            relief='flat', borderwidth=0)
        rep.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        rep.insert(tk.END, "DETECTED IMEI RECORDS\n", 'h')
        rep.tag_config('h', font=("Segoe UI", 10, "bold"), foreground=COLORS['header_fg'])
        if report['records']:
            for i, r in enumerate(report['records'], 1):
                rep.insert(tk.END,
                           f"  {i:2}. {r['imei']}   [{r.get('stream', r['encoding'])}]   "
                           f"offset 0x{r['offset']:X}\n")
            rep.insert(tk.END, f"\nDistinct IMEI(s): {', '.join(report['distinct'])}\n")
        else:
            rep.insert(tk.END,
                       "  No NV550/ASCII IMEI pattern found.\n"
                       "  This QCN may be compressed, encrypted, or from a different platform.\n")
        rep.insert(tk.END,
                   "\nNOTE: The original QCN is never modified. A patched COPY is created.\n")
        rep.configure(state=tk.DISABLED)

        # Inputs
        form = tk.Frame(dlg, bg=COLORS['card'],
                        highlightbackground=COLORS['border'], highlightthickness=1)
        form.pack(fill=tk.X, padx=12, pady=8)

        tk.Label(form, text="New IMEI — SIM1 (15 digits, Luhn valid)",
                 bg=COLORS['card'], fg=COLORS['muted'],
                 font=("Segoe UI", 8, "bold")).grid(row=0, column=0, sticky='w', padx=10, pady=(10, 2))
        imei1_var = tk.StringVar(value=self.repair_imei_var.get().strip()
                                 or (report['distinct'][0] if report['distinct'] else ''))
        e1 = ttk.Entry(form, textvariable=imei1_var, font=("Consolas", 12), width=22)
        e1.grid(row=1, column=0, sticky='w', padx=10, pady=(0, 8))

        tk.Label(form, text="New IMEI — SIM2 (optional, dual-SIM)",
                 bg=COLORS['card'], fg=COLORS['muted'],
                 font=("Segoe UI", 8, "bold")).grid(row=0, column=1, sticky='w', padx=10, pady=(10, 2))
        imei2_var = tk.StringVar()
        if len(report['distinct']) > 1:
            try:
                imei2_var.set(QCNManager.companion_imei(imei1_var.get().strip()))
            except Exception:
                pass
        e2 = ttk.Entry(form, textvariable=imei2_var, font=("Consolas", 12), width=22)
        e2.grid(row=1, column=1, sticky='w', padx=10, pady=(0, 8))

        def fill_companion():
            v = imei1_var.get().strip()
            if QCNManager.luhn_ok(v):
                imei2_var.set(QCNManager.companion_imei(v))
        ttk.Button(form, text="Auto SIM2 = serial+1", style='Small.TButton',
                   command=fill_companion).grid(row=1, column=2, padx=8)

        tk.Label(form, text="Patch target:", bg=COLORS['card'],
                 fg=COLORS['muted'], font=("Segoe UI", 8, "bold")
                 ).grid(row=2, column=0, sticky='w', padx=10, pady=(2, 10))
        slot_var = tk.StringVar(value=self.imei_target_var.get()
                                if hasattr(self, 'imei_target_var') else 'both')
        slot_combo = ttk.Combobox(form, textvariable=slot_var, state="readonly",
                                  values=["both", "slot1", "slot2"], width=18)
        slot_combo.grid(row=2, column=1, sticky='w', pady=(2, 10))
        tk.Label(form, text="slot2 = only the second IMEI record (some models repair IMEI2 only)",
                 bg=COLORS['card'], fg=COLORS['muted'], font=("Segoe UI", 7)
                 ).grid(row=2, column=2, sticky='w', padx=8)

        warn = tk.Label(dlg,
                        text="⚠ On newer Qualcomm firmware the IMEI can be signature-protected; "
                             "a patched QCN may be rejected or not change the IMEI. Keep the original "
                             "QCN and modemst backups. Writing is done in EDL 9008 via QFIL "
                             "(Tools → Restore QCN).",
                        bg=COLORS['warning_soft'], fg=COLORS['warning'],
                        font=("Segoe UI", 8), wraplength=640, justify=tk.LEFT, anchor='w')
        warn.pack(fill=tk.X, padx=12)

        btns = tk.Frame(dlg, bg=COLORS['bg'])
        btns.pack(fill=tk.X, padx=12, pady=12)
        ttk.Button(btns, text="Cancel", command=dlg.destroy).pack(side=tk.LEFT)

        def do_patch():
            i1 = imei1_var.get().strip()
            i2 = imei2_var.get().strip() or None
            if not QCNManager.luhn_ok(i1):
                messagebox.showerror("Invalid IMEI", "SIM1 IMEI must be 15 digits and pass Luhn.", parent=dlg)
                return
            if i2 and not QCNManager.luhn_ok(i2):
                messagebox.showerror("Invalid IMEI", "SIM2 IMEI fails Luhn check.", parent=dlg)
                return
            if not report['records']:
                messagebox.showerror("No records", "This QCN has no patchable IMEI record.", parent=dlg)
                return

            slots = {'slot1': 'sim1', 'slot2': 'sim2'}.get(slot_var.get(), 'both')
            src = Path(qcn_path)
            suffix_imei = i1 if slots != '2' else (i2 or i1)
            dst = src.with_name(f"{src.stem}_patched_{slots}_{suffix_imei}.qcn")

            def patch_task():
                try:
                    result = QCNManager.create_patched_copy(
                        src, dst, i1, i2, slots=slots)
                except Exception as e:
                    self.log(f"QCN patch failed: {e}", 'error', 'repair')
                    self._ui(messagebox.showerror, "Patch failed", str(e))
                    return False, "patch failed"

                self._qcn_path = result['dst']
                self.repair_imei_var.set(i1)

                def apply_ui():
                    self.qcn_label.config(text="📄 " + result['dst'], fg=COLORS['success'])
                self.root.after(0, apply_ui)

                self.log(f"Patched QCN created: {result['dst']}", 'success', 'repair')
                self.log(f"Changed {len(result['changes'])} record(s); "
                         f"post-patch IMEIs: {', '.join(result['verify_imeis'])}",
                         'success', 'repair')
                for ch in result['changes'][:20]:
                    self.log(f"  0x{ch['offset']:X} {ch['old']} -> {ch['new']} "
                             f"({ch['encoding']})", 'info', 'repair')
                self._ui(messagebox.showinfo, "Patched QCN Ready",
                         f"Patched copy:\n{result['dst']}\n\n"
                         f"{len(result['changes'])} IMEI record(s) updated.\n\n"
                         "NEXT: Click '⚡ EDL + QCN' in the Repair tab, put the phone in "
                         "EDL 9008, then in QFIL use Tools → Restore QCN and select this "
                         "patched file. After reboot, click '✔ Verify IMEI'.")
                self.root.after(0, dlg.destroy)
                return True, "patched"

            self.run_task("Patching QCN", patch_task)

        ttk.Button(btns, text="✏ Create Patched Copy & Use It",
                   style='Success.TButton', command=do_patch).pack(side=tk.RIGHT)

    def repair_verify_imei(self):
        target = self.repair_imei_var.get().strip()

        def task():
            devices = self.adb.get_devices()
            if not devices:
                self._ui(messagebox.showerror, "No Device",
                         "Connect and boot the phone after the QCN restore.")
                return False, "no device"
            current = self.adb.get_imei(devices[0])
            if not current:
                self.log("IMEI read blocked on this firmware (Android 10+). "
                         "Check in Settings → About phone or via QFIL/QCN read.",
                         'warning', 'repair')
                self._ui(messagebox.showwarning, "Verify IMEI",
                         "ADB cannot read IMEI on this firmware.\n"
                         "Check Settings → About phone → IMEI, or read QCN again.")
                return False, "imei hidden"
            self.log(f"Phone IMEI: {current} | Target: {target or '(not set)'}",
                     'success' if current == target else 'info', 'repair')
            if target and current == target:
                self._ui(messagebox.showinfo, "IMEI Verified",
                         f"IMEI matches the target:\n{current}")
            elif target:
                self._ui(messagebox.showwarning, "IMEI Mismatch",
                         f"Phone:  {current}\nTarget: {target}\n\n"
                         "The QCN write may not have applied (protected NV / wrong slot).")
            else:
                self._ui(messagebox.showinfo, "IMEI Read", current)
            return True, current

        self.run_task("Verifying IMEI", task)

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
    # Critical IMEI data backup / restore handlers
    # ==================================================================
    def critical_backup(self):
        def task():
            devices = self.adb.get_devices()
            if not devices:
                self._ui(messagebox.showerror, "No Device",
                         "Connect a rooted Android or a TWRP recovery shell first.")
                return False, "no device"
            dev = devices[0]
            _k, profile, _cn, _s = self.repair_manager.detect_profile(dev)
            folder = self.repair_manager.backup_critical(profile, dev)
            if folder:
                self._ui(messagebox.showinfo, "Critical Backup Complete",
                         f"IMEI-bearing data saved to:\n{folder}\n\n"
                         "Keep this folder safe — it is the true restore point.")
                return True, str(folder)
            self._ui(messagebox.showerror, "Critical Backup",
                     "Backup failed. Root (or TWRP) is required for raw EFS/NV read. "
                     "See the Repair Log.")
            return False, "failed"
        self.run_task("Critical IMEI backup", task)

    def critical_restore(self):
        backups = self.repair_manager.list_critical_backups()
        chosen = None
        if backups:
            latest = backups[0]
            use_latest = messagebox.askyesno(
                "Restore Critical Data",
                f"Restore the latest critical backup?\n\n{latest.name}\n\n"
                "Yes = latest backup · No = choose another folder")
            if use_latest:
                chosen = latest
        if chosen is None:
            initial = str(self.repair_manager.backup_dir)
            path = filedialog.askdirectory(
                title="Select a critical_* backup folder", initialdir=initial)
            if not path:
                return
            chosen = Path(path)

        if not messagebox.askyesno(
                "Confirm Write to Phone",
                "This OVERWRITES the phone's EFS/NV files and radio partitions "
                "(modemst/fsg/persist) with the selected backup.\n\n"
                "Proceed only if this backup belongs to THIS exact device.\n\nContinue?"):
            return

        folder = chosen

        def task():
            devices = self.adb.get_devices()
            if not devices:
                self._ui(messagebox.showerror, "No Device",
                         "Connect a rooted Android or TWRP shell.")
                return False, "no device"
            dev = devices[0]
            _k, profile, _cn, _s = self.repair_manager.detect_profile(dev)
            ok = self.repair_manager.restore_critical(folder, profile, dev)
            if ok:
                self._ui(messagebox.showinfo, "Critical Restore",
                         "Critical IMEI data written back.\nReboot the phone, then Verify IMEI.")
            else:
                self._ui(messagebox.showerror, "Critical Restore",
                         "Restore failed. See the Repair Log.")
            return ok, "critical restore"
        self.run_task("Critical IMEI restore", task)

    def critical_check_access(self):
        def task():
            devs = self.adb.get_devices()
            if not devs:
                self._ui(messagebox.showerror, "No Device",
                         "Connect the phone with USB debugging / TWRP recovery.")
                return False, "no device"
            dev = devs[0]
            _k, profile, cn, _s = self.repair_manager.detect_profile(dev)
            rep = self.repair_manager.check_nv_access(profile, dev)

            self.log(f"NV access check — device: {cn or dev}", 'info', 'repair')
            self.log(f"  shell uid={rep['shell_uid']} | su root={rep['root']} | "
                     f"recovery/root-shell={rep['shell_root']}", 'info', 'repair')
            found = 0
            for p in rep['parts']:
                mark = 'OK' if p['exists'] else '--'
                if p['exists']:
                    found += 1
                self.log(f"  [{mark}] {p['name']:<10} -> {p['path']}",
                         'success' if p['exists'] else 'warning', 'repair')
            self.log(f"  partitions visible: {found}/{len(rep['parts'])}", 'info', 'repair')

            if rep['verdict'] == 'READY_ROOT':
                self._ui(messagebox.showinfo, "Read/Write Ready",
                         f"Root/TWRP access available.\n{found}/{len(rep['parts'])} NV "
                         "partitions resolved.\n\nBackup Critical reads them; Restore / "
                         "Flash NVRAM zip writes them.")
                return True, "ready"
            self._ui(messagebox.showwarning, "Raw NV Access Blocked",
                     "ADB shell is NOT root and no TWRP/root shell was found.\n\n"
                     "Raw nvram/nvdata/protect read-write needs ONE of:\n"
                     " • Root via Magisk (unlocked bootloader)\n"
                     " • Boot TWRP recovery (fastboot boot twrp.img)\n"
                     " • MediaTek BROM/Preloader route (mtkclient / SP Flash Tool / Maui Meta)\n\n"
                     "On a bootloader-LOCKED, non-rooted phone the shop's CPID/server tool "
                     "uses its own privileged exploit — plain ADB cannot dd these partitions.\n"
                     "You can still back up files readable without root, but partition images "
                     "will be skipped.")
            return False, "needs access"
        self.run_task("NV access check", task)

    def samsung_efs_backup(self):
        def task():
            devs = self.adb.get_devices()
            if not devs:
                self._ui(messagebox.showerror, "No Device",
                         "Connect the rooted/TWRP Samsung phone.")
                return False, "no device"
            dev = devs[0]
            _k, profile, codename, _s = self.repair_manager.detect_profile(dev)
            parts = (profile or {}).get('partitions') or ['efs', 'cpefs', 'sec_efs']
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            folder = self.repair_manager.backup_dir / f"efs_{codename or 'samsung'}_{stamp}"
            folder.mkdir(parents=True, exist_ok=True)

            saved = []
            for part in parts:
                self.log(f"Reading Samsung EFS partition: {part}", 'cmd', 'repair')
                img = self.repair_manager.read_partition(part, dev, folder)
                if img:
                    saved.append((part, img))
                    self.log(f"Saved {part} -> {img.name}", 'success', 'repair')
                else:
                    self.log(f"Could not read {part} (root/TWRP required).", 'warning', 'repair')

            if not saved:
                self._ui(messagebox.showerror, "EFS Backup",
                         "No EFS partition could be read.\nRoot (Magisk) or TWRP is required for dd.")
                return False, "efs backup failed"

            manifest = folder / "EFS_MANIFEST.txt"
            manifest.write_text(
                f"Samsung EFS backup\nDevice: {codename}\nDate: {stamp}\n" +
                "\n".join(f"{p}\t{img.name}\t{img.stat().st_size} bytes" for p, img in saved),
                encoding="utf-8")
            self._ui(messagebox.showinfo, "EFS Backup Complete",
                     f"{len(saved)} EFS partition(s) saved to:\n{folder}\n\nKeep this folder safe.")
            return True, str(folder)
        self.run_task("Samsung EFS backup", task)

    def samsung_efs_restore(self):
        candidates = sorted(
            [p for p in self.repair_manager.backup_dir.glob("efs_*") if p.is_dir()],
            reverse=True)
        folder = None
        if candidates and messagebox.askyesno(
                "Restore Samsung EFS",
                f"Restore the latest EFS backup?\n\n{candidates[0].name}\n\n"
                "Yes = latest · No = choose another folder"):
            folder = candidates[0]
        else:
            chosen = filedialog.askdirectory(
                title="Select an efs_* EFS backup folder",
                initialdir=str(self.repair_manager.backup_dir))
            if chosen:
                folder = Path(chosen)
        if not folder:
            return
        if not messagebox.askyesno(
                "Confirm EFS Restore",
                f"Write EFS images from:\n{folder}\n\nto THIS Samsung phone?\n\n"
                "Only restore EFS that belongs to this exact device."):
            return

        def task():
            devs = self.adb.get_devices()
            if not devs:
                self._ui(messagebox.showerror, "No Device", "Connect the rooted/TWRP Samsung phone.")
                return False, "no device"
            dev = devs[0]
            ok_any = False
            for part in ['efs', 'cpefs', 'sec_efs']:
                imgs = sorted(folder.glob(f"{part}_*.img"))
                if not imgs:
                    continue
                self.log(f"Restoring {part} <- {imgs[-1].name}", 'cmd', 'repair')
                if self.repair_manager.write_partition(part, imgs[-1], dev):
                    ok_any = True
                    self.log(f"Restored {part}", 'success', 'repair')
                else:
                    self.log(f"Failed to restore {part}", 'error', 'repair')
            if ok_any:
                self._ui(messagebox.showinfo, "EFS Restore",
                         "EFS written. Reboot and check *#06# / network.")
            else:
                self._ui(messagebox.showerror, "EFS Restore",
                         "No matching EFS images were written.")
            return ok_any, "efs restore"
        self.run_task("Samsung EFS restore", task)

    def critical_restore_zip(self):
        path = filedialog.askopenfilename(
            title="Select MTK NVRAM backup zip",
            filetypes=[("NVRAM zip", "*.zip"), ("All files", "*.*")],
            initialdir=r"D:\1Github\tel-yedek" if Path(r"D:\1Github\tel-yedek").exists() else None)
        if not path:
            return
        if not zipfile.is_zipfile(path):
            messagebox.showerror("NVRAM Zip", "Selected file is not a valid zip.")
            return
        if not messagebox.askyesno(
                "Flash NVRAM Zip",
                "This writes nvram/nvdata/nvcfg/protect/proinfo/seccfg images from the zip "
                "to the matching partitions.\n\nUse only a backup made for THIS device.\nContinue?"):
            return

        def task():
            ok = self.repair_manager.restore_nvram_zip(path)
            if ok:
                self._ui(messagebox.showinfo, "NVRAM Zip",
                         "NVRAM partitions written. Reboot and verify IMEI.")
            else:
                self._ui(messagebox.showerror, "NVRAM Zip",
                         "No allowed NVRAM images were written. See the Repair Log.")
            return ok, "nvram zip"
        self.run_task("Restore NVRAM zip", task)

    # ==================================================================
    # Tucana verified-flow handlers + direct Diag NV
    # ==================================================================
    def tucana_browse_base(self):
        path = filedialog.askopenfilename(
            title="Select base QCN",
            filetypes=[("QCN files", "*.qcn"), ("All files", "*.*")])
        if path:
            self.tucana_base_var.set(path)

    def tucana_patch_qcn(self):
        base = self.tucana_base_var.get().strip() or self._qcn_path
        if not base or not Path(base).exists():
            messagebox.showerror("QCN", "Select a valid base QCN file first.")
            return
        imei = self.repair_imei_var.get().strip()
        if not QCNManager.luhn_ok(imei):
            messagebox.showerror("IMEI", "Enter a valid 15-digit target IMEI in Repair Input.")
            return
        imei2 = self.repair_imei2_var.get().strip() or None
        slot = self._slot_code()
        if slot == 'both':
            slot = 'sim2'  # Tucana verified workflow: IMEI -> SIM2 array, SIM1 blanked

        out_dir = Path(r"D:\MiNote10\Hazir_QCN")
        if not out_dir.exists():
            out_dir = self.repair_manager.backup_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"Tucana_{imei}_{Path(base).stem}_patched.qcn"

        def task():
            try:
                res = QCNManager.create_patched_copy(base, out, imei, imei2, slots=slot)
            except Exception as e:
                self.log(f"QCN patch error: {e}", 'error', 'repair')
                self._ui(messagebox.showerror, "QCN Patch", str(e))
                return False, str(e)
            self._qcn_path = res['dst']
            self.root.after(0, lambda: self.qcn_label.config(
                text="📄 " + res['dst'], fg=COLORS['success']))
            import hashlib
            md5 = hashlib.md5(Path(res['dst']).read_bytes()).hexdigest().upper()
            self.log(f"Patched QCN: {res['dst']}", 'success', 'repair')
            self.log(f"Layout: {res['layout_text']} | records changed: {len(res['changes'])} "
                     f"| verify IMEIs: {res['verify_imeis']} | MD5: {md5}", 'success', 'repair')
            self._ui(messagebox.showinfo, "Patched QCN Ready",
                     f"{res['layout_text']}\n\n{res['dst']}\n\nMD5: {md5}\n\n"
                     "Next: Zero NV (TWRP) -> Enable Diag -> QPST Restore.")
            return True, res['dst']
        self.run_task("Patching QCN (msy.exe engine)", task)

    def tucana_zero_nv(self):
        if not messagebox.askyesno(
                "Zero NV partitions",
                "This writes ZEROS to modemst1, modemst2, fsg and fsc.\n\n"
                "A partition/QCN backup MUST exist. Continue?"):
            return

        def task():
            devices = self.adb.get_devices()
            if not devices:
                self._ui(messagebox.showerror, "No Device",
                         "Connect in Android+root or TWRP recovery (adb shell root).")
                return False, "no device"
            ok = self.repair_manager.zero_nv(devices[0])
            if ok:
                self._ui(messagebox.showwarning, "NV Zeroed",
                         "NV partitions zeroed.\nNow reboot, enable Diag, then QPST Restore.")
            else:
                self._ui(messagebox.showerror, "Zero NV",
                         "Failed. Boot TWRP (fastboot boot twrp.img) and retry.")
            return ok, "zero_nv"
        self.run_task("Zeroing NV", task)

    def tucana_qpst_restore(self):
        qcn = self._qcn_path
        if not qcn or not Path(qcn).exists():
            messagebox.showerror("QPST Restore", "Create/select the patched QCN first.")
            return
        if not messagebox.askyesno(
                "QPST Restore",
                "Phone must be in Diag mode and QPST installed.\n"
                "The app will drive QPST via its COM agent.\n\nRestore now?"):
            return

        def task():
            res = self.repair_manager.qpst_restore(qcn)
            if res.get('ok'):
                self._ui(messagebox.showinfo, "QPST Restore",
                         "QCN restore completed. Reboot the phone and Verify IMEI.")
            else:
                self.log("QPST COM restore unavailable; open QPST Software Download -> Restore.",
                         'warning', 'repair')
                self._ui(messagebox.showwarning, "QPST Restore",
                         "Automatic QPST agent failed:\n" + res.get('message', '') +
                         "\n\nUse QPST Software Download -> Restore QCN manually.")
            return res.get('ok', False), "qpst"
        self.run_task("QPST Restore", task)

    def tucana_diag_read(self):
        def task():
            ports = self.repair_manager.detect_diag_com_ports()
            if not ports:
                self._ui(messagebox.showerror, "Diag",
                         "No Diag COM port. Enable Diag mode first (root).")
                return False, "no diag"
            port = ports[0]
            self.log(f"Opening Diag port {port} for direct NV550 read...", 'info', 'repair')
            diag = DiagNV(port, log=lambda m, l='info': self.log(m, l, 'repair'))
            try:
                for ctx, name in [(0, 'SIM1/main'), (1, 'SIM2')]:
                    imei, raw = diag.read_imei(ctx)
                    self.log(f"NV550 {name} (context {ctx}): {imei or 'not readable'}",
                             'success' if imei else 'warning', 'repair')
                return True, "read"
            finally:
                diag.close()
        self.run_task("Diag NV550 Read", task)

    def tucana_diag_write(self):
        imei1 = self.repair_imei_var.get().strip()
        imei2 = self.repair_imei2_var.get().strip() or None
        slot = self._slot_code()
        if not QCNManager.luhn_ok(imei1):
            messagebox.showerror("IMEI", "Enter a valid 15-digit IMEI1.")
            return
        if slot == 'sim2' and not messagebox.askyesno(
                "Direct Diag IMEI Write",
                "This writes NV550 directly over the Diag port (no QPST).\n\n"
                "On many Xiaomi devices NV write is ACCESS-DENIED unless modemst1/2 "
                "are zeroed first, and newer RSA-protected firmware may block it.\n\n"
                "A backup must exist. Continue?"):
            return

        def task():
            ports = self.repair_manager.detect_diag_com_ports()
            if not ports:
                self._ui(messagebox.showerror, "Diag", "Enable Diag mode first.")
                return False, "no diag"
            diag = DiagNV(ports[0], log=lambda m, l='info': self.log(m, l, 'repair'))
            try:
                jobs = []
                if slot == 'sim1':
                    jobs = [(0, imei1)]
                elif slot == 'sim2':
                    jobs = [(1, imei1)]
                else:
                    jobs = [(0, imei1), (1, imei2 or QCNManager.companion_imei(imei1))]
                all_ok = True
                for ctx, imei in jobs:
                    self.log(f"Writing NV550 context {ctx} -> {imei}", 'info', 'repair')
                    ok, msg = diag.write_imei(imei, context=ctx)
                    self.log(msg, 'success' if ok else 'error', 'repair')
                    all_ok = all_ok and ok
                if all_ok:
                    self._ui(messagebox.showinfo, "Diag Write",
                             "IMEI written and read back. Reboot and check *#06#.")
                else:
                    self._ui(messagebox.showwarning, "Diag Write",
                             "Write not confirmed (likely locked). Use the QCN + QPST route.")
                return all_ok, "diag write"
            finally:
                diag.close()
        self.run_task("Direct Diag IMEI Write", task)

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
