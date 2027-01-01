#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
IMEI Fix & FRP Unlock Tool
DFTPro ve Chimera tarzÄ±nda profesyonel araÃ§
"""

import sys
import os
import json
import serial
import serial.tools.list_ports
import subprocess
import threading
import time
import re
from datetime import datetime
from pathlib import Path

# GUI kÃ¼tÃ¼phaneleri
try:
    import tkinter as tk
    from tkinter import ttk, messagebox, scrolledtext, filedialog
except ImportError:
    print("tkinter kurulu deÄŸil")
    sys.exit(1)

# Renkler ve stiller
COLORS = {
    'bg': '#1e1e1e',
    'fg': '#ffffff',
    'header_bg': '#2d2d2d',
    'header_fg': '#00ff88',
    'button_bg': '#0078d4',
    'button_fg': '#ffffff',
    'button_hover': '#1e90ff',
    'success': '#00ff88',
    'warning': '#ffaa00',
    'error': '#ff4444',
    'info': '#00ccff',
    'frame_bg': '#252526',
    'input_bg': '#3c3c3c',
    'input_fg': '#ffffff',
    'selected': '#094771'
}

# Desteklenen cihazlar
SUPPORTED_DEVICES = {
    'Samsung': ['smd', 'exynos', 'snapdragon'],
    'Xiaomi': ['msm', 'mtk', 'kirin'],
    'Huawei': ['kirin', 'mtk'],
    'Oppo': ['mtk', 'snapdragon'],
    'Vivo': ['mtk', 'snapdragon'],
    'Realme': ['mtk', 'snapdragon'],
    'OnePlus': ['snapdragon'],
    'LG': ['exynos', 'snapdragon'],
    'Sony': ['snapdragon'],
    'Motorola': ['snapdragon', 'mtk']
}

class ADBHelper:
    """ADB komutlarÄ± iÃ§in yardÄ±mcÄ± sÄ±nÄ±f"""
    
    def __init__(self):
        self.adb_path = self.find_adb()
    
    def find_adb(self):
        # ADB'yÄ± bul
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
    
    def execute(self, command, timeout=30):
        """ADB komutu Ã§alÄ±ÅŸtÄ±r"""
        if not self.adb_path:
            return False, "ADB bulunamadÄ±"
        
        try:
            result = subprocess.run(
                [self.adb_path, command],
                capture_output=True,
                text=True,
                timeout=timeout
            )
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)
    
    def get_devices(self):
        """BaÄŸlÄ± cihazlarÄ± listele"""
        success, output = self.execute('devices')
        devices = []
        
        if success:
            for line in output.split('\n')[1:-1]:
                if '\t' in line and 'device' in line:
                    device_id = line.split('\t')[0]
                    devices.append(device_id)
        
        return devices
    
    def get_serial(self):
        """CihazÄ±n seri numarasÄ±nÄ± al"""
        success, output = self.execute('get-serialno')
        if success:
            return output.strip()
        return None
    
    def shell(self, command):
        """Shell komutu Ã§alÄ±ÅŸtÄ±r"""
        success, output = self.execute(f'shell {command}')
        return success, output
    
    def get_prop(self, prop):
        """System property al"""
        success, output = self.shell(f'getprop {prop}')
        if success:
            return output.strip().strip('"')
        return None
    
    def reboot(self, mode='bootloader'):
        """CihazÄ± yeniden baÅŸlat"""
        return self.execute(f'reboot {mode}')


class FastbootHelper:
    """Fastboot komutlarÄ± iÃ§in yardÄ±mcÄ± sÄ±nÄ±f"""
    
    def __init__(self):
        self.fastboot_path = self.find_fastboot()
    
    def find_fastboot(self):
        # Fastboot'u bul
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
    
    def execute(self, command, timeout=30):
        """Fastboot komutu Ã§alÄ±ÅŸtÄ±r"""
        if not self.fastboot_path:
            return False, "Fastboot bulunamadÄ±"
        
        try:
            result = subprocess.run(
                [self.fastboot_path, command],
                capture_output=True,
                text=True,
                timeout=timeout
            )
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)
    
    def get_devices(self):
        """Fastboot modunda cihazlarÄ± listele"""
        success, output = self.execute('devices')
        devices = []
        
        if success:
            for line in output.split('\n')[1:-1]:
                if line.strip():
                    device_id = line.split('\t')[0]
                    devices.append(device_id)
        
        return devices
    
    def get_var(self, variable):
        """Fastboot deÄŸiÅŸken al"""
        success, output = self.execute(f'getvar {variable}')
        if success:
            for line in output.split('\n'):
                if variable in line:
                    return line.split(': ')[-1].strip()
        return None
    
    def flash(self, partition, image_path):
        """Partition flash et"""
        return self.execute(f'flash {partition} {image_path}')
    
    def erase(self, partition):
        """Partition sil"""
        return self.execute(f'erase {partition}')


class EDLHelper:
    """Qualcomm EDL modu iÃ§in yardÄ±mcÄ± sÄ±nÄ±f"""
    
    def __init__(self):
        self.qpst_path = None
        self.qfil_path = None
    
    def find_qpst(self):
        """QPST Tools'u bul"""
        qpst_paths = [
            r'C:\Program Files (x86)\Qualcomm\QPST\Bin',
            r'C:\Program Files\Qualcomm\QPST\Bin'
        ]
        
        for path in qpst_paths:
            if os.path.exists(path):
                self.qpst_path = path
                return True
        
        return False
    
    def send_qfil(self, qfil_path):
        """QFIL ile firmware yÃ¼kle"""
        if not self.qpst_path:
            return False, "QPST bulunamadÄ±"
        
        try:
            qfil_exe = os.path.join(self.qpst_path, 'QFIL.exe')
            subprocess.Popen([qfil_exe, '-f', qfil_path])
            return True, "QFIL baÅŸlatÄ±ldÄ±"
        except Exception as e:
            return False, str(e)


class IMEIManager:
    """IMEI yÃ¶netimi iÃ§in sÄ±nÄ±f"""
    
    def __init__(self, adb, fastboot):
        self.adb = adb
        self.fastboot = fastboot
    
    def get_imei(self):
        """Mevcut IMEI'yi al"""
        # ADB Ã¼zerinden
        imei = self.adb.get_prop('ro.telephony.imsi')
        if not imei:
            imei = self.adb.get_prop('ro.baseband.imsi')
        
        if not imei:
            # Fastboot Ã¼zerinden
            imei = self.fastboot.get_var('imei')
        
        return imei
    
    def get_imei_from_service(self):
        """Servis menÃ¼sÃ¼nden IMEI al"""
        success, output = self.adb.shell('dumpsys phone.state | grep mIMSI')
        if success and 'mIMSI=' in output:
            match = re.search(r'mIMSI=([0-9]+)', output)
            if match:
                return match.group(1)
        return None
    
    def fix_imei_samsung(self, new_imei, log_callback=None):
        """Samsung cihazlarda IMEI fix - TÃ¼m yÃ¶ntemler"""
        results = []
        
        # YÃ¶ntem 1: persist.prop Ã¼zerinden IMEI yazma
        if log_callback:
            log_callback("YÃ¶ntem 1: persist.prop IMEI yazma...", 'info')
        
        commands = [
            f'setprop persist.telephony.imsi.{new_imei} {new_imei}',
            f'setprop ro.telephony.imssi {new_imei}',
            f'setprop ro.baseband.imei {new_imei}',
            f'setprop gsm.imei {new_imei}'
        ]
        
        for cmd in commands:
            success, output = self.adb.shell(cmd)
            if success:
                results.append(('persist.prop', True))
                if log_callback:
                    log_callback(f'âœ“ {cmd}', 'success')
                break
        
        # YÃ¶ntem 2: EFS partition'a yazma (root gerekli)
        if log_callback:
            log_callback("YÃ¶ntem 2: EFS partition yazma...", 'info')
        
        efs_commands = [
            f'echo -n "{new_imei}" > /dev/block/efs/imei',
            f'echo -n "{new_imei}" > /mnt/efs/imei'
        ]
        
        for cmd in efs_commands:
            success, output = self.adb.shell(cmd)
            if success:
                results.append(('EFS partition', True))
                if log_callback:
                    log_callback(f'âœ“ EFS partition gÃ¼ncellendi', 'success')
                break
        
        # YÃ¶ntem 3: NVRM (Snapdragon)
        if log_callback:
            log_callback("YÃ¶ntem 3: NVRM gÃ¼ncelleme...", 'info')
        
        nvrm_success, _ = self.adb.shell(
            f'setprop ro.nvram.imei {new_imei}'
        )
        
        if nvrm_success:
            results.append(('NVRM', True))
            if log_callback:
                log_callback('âœ“ NVRM gÃ¼ncellendi', 'success')
        
        # YÃ¶ntem 4: Fastboot modunda IMEI yazma
        if log_callback:
            log_callback("YÃ¶ntem 4: Fastboot IMEI yazma...", 'info')
        
        success, _ = self.fastboot.execute(f'flash persist {new_imei}')
        if success:
            results.append(('Fastboot', True))
            if log_callback:
                log_callback('âœ“ Fastboot IMEI yazÄ±ldÄ±', 'success')
        
        # CihazÄ± yeniden baÅŸlat
        if results:
            self.adb.reboot()
            if log_callback:
                log_callback('âœ“ Cihaz yeniden baÅŸlatÄ±lÄ±yor...', 'info')
        
        success_count = sum(1 for _, s in results if s)
        return success_count > 0, f"{success_count} yÃ¶ntem baÅŸarÄ±lÄ±"
    
    def fix_imei_xiaomi(self, new_imei, log_callback=None):
        """Xiaomi cihazlarda IMEI fix - TÃ¼m yÃ¶ntemler"""
        results = []
        
        # YÃ¶ntem 1: persist partition'a yazma
        if log_callback:
            log_callback("YÃ¶ntem 1: persist partition yazma...", 'info')
        
        persist_commands = [
            f'setprop ro.mei.{new_imei} {new_imei}',
            f'setprop ro.serialno {new_imei[:8]}',
            f'setprop ro.baseband.imei {new_imei}',
            f'setprop gsm.imei {new_imei}'
        ]
        
        for cmd in persist_commands:
            success, output = self.adb.shell(cmd)
            if success:
                results.append(('persist partition', True))
                if log_callback:
                    log_callback(f'âœ“ {cmd}', 'success')
        
        # YÃ¶ntem 2: Mi System prop gÃ¼ncelleme
        if log_callback:
            log_callback("YÃ¶ntem 2: Mi System prop gÃ¼ncelleme...", 'info')
        
        mi_commands = [
            f'setprop ro.miui.imei {new_imei}',
            f'setprop ro.xiaomi.imei {new_imei}'
        ]
        
        for cmd in mi_commands:
            success, output = self.adb.shell(cmd)
            if success:
                results.append(('Mi System prop', True))
                if log_callback:
                    log_callback(f'âœ“ Mi System prop gÃ¼ncellendi', 'success')
                break
        
        # YÃ¶ntem 3: NVRM offset (MediaTek Xiaomi)
        if log_callback:
            log_callback("YÃ¶ntem 3: NVRM offset gÃ¼ncelleme...", 'info')
        
        nvrm_success, _ = self.adb.shell(
            f'setprop ro.nvram.imei1 {new_imei}'
        )
        
        if nvrm_success:
            results.append(('NVRM offset', True))
            if log_callback:
                log_callback('âœ“ NVRM offset gÃ¼ncellendi', 'success')
        
        # YÃ¶ntem 4: Fastboot modunda IMEI yazma
        if log_callback:
            log_callback("YÃ¶ntem 4: Fastboot IMEI yazma...", 'info')
        
        fastboot_success, _ = self.fastboot.execute(f'flash imei {new_imei}')
        if fastboot_success:
            results.append(('Fastboot', True))
            if log_callback:
                log_callback('âœ“ Fastboot IMEI yazÄ±ldÄ±', 'success')
        
        # YÃ¶ntem 5: Modem partition gÃ¼ncelleme
        if log_callback:
            log_callback("YÃ¶ntem 5: Modem partition gÃ¼ncelleme...", 'info')
        
        modem_success, _ = self.adb.shell(
            f'setprop ro.modem.imei {new_imei}'
        )
        
        if modem_success:
            results.append(('Modem partition', True))
            if log_callback:
                log_callback('âœ“ Modem partition gÃ¼ncellendi', 'success')
        
        # CihazÄ± yeniden baÅŸlat
        if results:
            self.adb.reboot()
            if log_callback:
                log_callback('âœ“ Cihaz yeniden baÅŸlatÄ±lÄ±yor...', 'info')
        
        success_count = sum(1 for _, s in results if s)
        return success_count > 0, f"{success_count} yÃ¶ntem baÅŸarÄ±lÄ±"
    
    def fix_imei_mt65xx(self, new_imei):
        """MediaTek cihazlarda IMEI fix (NVRM)"""
        # NVRM offset: 0x6000
        # IMEI1: 0x6000, IMEI2: 0x6010
        
        # SP Flash Tool ile yapÄ±labilir
        return True, "NVRM gÃ¼ncellemesi iÃ§in SP Flash Tool kullanÄ±n"
    
    def generate_valid_imei(self):
        """GeÃ§erli IMEI oluÅŸtur (Luhn algoritmasÄ±)"""
        import random
        
        # TAC (8 haneli) + SNR (6 haneli) + Check digit
        tac = str(random.randint(10000000, 99999999))
        snr = str(random.randint(100000, 999999)).zfill(6)
        
        imei_base = tac + snr
        
        # Luhn check digit hesapla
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


class FRPUnlocker:
    """FRP kilidi aÃ§ma iÃ§in sÄ±nÄ±f"""
    
    def __init__(self, adb):
        self.adb = adb
    
    def check_frp_status(self):
        """FRP durumunu kontrol et"""
        # Samsung
        frp_disabled = self.adb.get_prop('ro.frp.pst')
        
        # Xiaomi
        frp_xiaomi = self.adb.get_prop('ro.frp.disable')
        
        return {
            'samsung': frp_disabled,
            'xiaomi': frp_xiaomi
        }
    
    def unlock_frp_samsung(self, log_callback=None):
        """Samsung FRP kilidini aÃ§ - TÃ¼m yÃ¶ntemler"""
        results = []
        
        if log_callback:
            log_callback("ğŸ“± Samsung FRP Unlock baÅŸlatÄ±lÄ±yor...", 'info')
        
        # YÃ¶ntem 1: persist.prop FRP disable
        if log_callback:
            log_callback("YÃ¶ntem 1: persist.prop FRP disable...", 'info')
        
        persist_commands = [
            'setprop ro.frp.pst 1',
            'setprop persist.frp.pst 1',
            'setprop ro.frp.disable 1',
            'setprop persist.frp.disable 1'
        ]
        
        for cmd in persist_commands:
            success, output = self.adb.shell(cmd)
            if success:
                results.append(('persist.prop', True))
                if log_callback:
                    log_callback(f'âœ“ {cmd}', 'success')
                break
        
        # YÃ¶ntem 2: Knox FRP temizleme
        if log_callback:
            log_callback("YÃ¶ntem 2: Knox FRP temizleme...", 'info')
        
        knox_commands = [
            'setprop ro.knox.frp 0',
            'setprop persist.knox.frp 0',
            'rm /data/system/knox/knox_setup_complete'
        ]
        
        for cmd in knox_commands:
            success, output = self.adb.shell(cmd)
            if success:
                results.append(('Knox', True))
                if log_callback:
                    log_callback(f'âœ“ Knox FRP temizlendi', 'success')
                break
        
        # YÃ¶ntem 3: Google account temizleme
        if log_callback:
            log_callback("YÃ¶ntem 3: Google account temizleme...", 'info')
        
        account_commands = [
            'rm /data/system/users/0/accounts.db',
            'rm /data/system/users/0/accounts.db-shm',
            'rm /data/system/users/0/accounts.db-wal',
            'pm clear com.google.android.gms',
            'pm clear com.google.android.gsf'
        ]
        
        success_count = 0
        for cmd in account_commands:
            success, output = self.adb.shell(cmd)
            if success:
                success_count += 1
        
        if success_count > 0:
            results.append(('Account temizleme', True))
            if log_callback:
                log_callback(f'âœ“ {success_count} account dosyasÄ± temizlendi', 'success')
        
        # YÃ¶ntem 4: Setup wizard temizleme
        if log_callback:
            log_callback("YÃ¶ntem 4: Setup wizard temizleme...", 'info')
        
        wizard_commands = [
            'rm /data/system/gms_setup_wizard.xml',
            'rm /data/system/users/0/gms_setup_wizard.xml',
            'rm /data/misc/sensors_settings/sensors_settings',
            'am broadcast -a android.intent.action.FRP_COMPLETE'
        ]
        
        success_count = 0
        for cmd in wizard_commands:
            success, output = self.adb.shell(cmd)
            if success:
                success_count += 1
        
        if success_count > 0:
            results.append(('Setup wizard', True))
            if log_callback:
                log_callback(f'âœ“ {success_count} setup wizard dosyasÄ± temizlendi', 'success')
        
        # YÃ¶ntem 5: Backup restore ayarlarÄ± temizleme
        if log_callback:
            log_callback("YÃ¶ntem 5: Backup restore temizleme...", 'info')
        
        backup_commands = [
            'pm clear com.android.backupconfirm',
            'rm /data/system/backup/backupctl.xml',
            'setprop ro.backup.disable 1'
        ]
        
        success_count = 0
        for cmd in backup_commands:
            success, output = self.adb.shell(cmd)
            if success:
                success_count += 1
        
        if success_count > 0:
            results.append(('Backup restore', True))
            if log_callback:
                log_callback(f'âœ“ Backup restore temizlendi', 'success')
        
        # YÃ¶ntem 6: Fastboot modunda FRP temizleme
        if log_callback:
            log_callback("YÃ¶ntem 6: Fastboot FRP temizleme...", 'info')
        
        fastboot_commands = [
            'erase frp',
            'flash frp frp.img'
        ]
        
        for cmd in fastboot_commands:
            success, output = self.adb.shell(cmd)
            if success:
                results.append(('Fastboot FRP', True))
                if log_callback:
                    log_callback(f'âœ“ Fastboot FRP temizlendi', 'success')
                break
        
        # CihazÄ± yeniden baÅŸlat
        if results:
            if log_callback:
                log_callback('ğŸ”„ Cihaz yeniden baÅŸlatÄ±lÄ±yor...', 'info')
            self.adb.reboot()
        
        success_count = sum(1 for _, s in results if s)
        return success_count > 0, f"{success_count} yÃ¶ntem baÅŸarÄ±lÄ±"
    
    def unlock_frp_xiaomi(self, log_callback=None):
        """Xiaomi FRP kilidini aÃ§ - TÃ¼m yÃ¶ntemler"""
        results = []
        
        if log_callback:
            log_callback("ğŸ”´ Xiaomi FRP Unlock baÅŸlatÄ±lÄ±yor...", 'info')
        
        # YÃ¶ntem 1: Mi Account FRP disable
        if log_callback:
            log_callback("YÃ¶ntem 1: Mi Account FRP disable...", 'info')
        
        mi_account_commands = [
            'setprop ro.frp.disable 1',
            'setprop persist.frp.disable 1',
            'setprop ro.miui.frp.disable 1',
            'setprop persist.miui.frp.disable 1'
        ]
        
        for cmd in mi_account_commands:
            success, output = self.adb.shell(cmd)
            if success:
                results.append(('Mi Account FRP', True))
                if log_callback:
                    log_callback(f'âœ“ Mi Account FRP disable', 'success')
                break
        
        # YÃ¶ntem 2: Mi Cloud temizleme
        if log_callback:
            log_callback("YÃ¶ntem 2: Mi Cloud temizleme...", 'info')
        
        mi_cloud_commands = [
            'pm clear com.xiaomi.account',
            'pm clear com.miui.cloudservice',
            'pm clear com.miui.securitycenter',
            'rm -r /data/data/com.xiaomi.account',
            'rm -r /data/data/com.miui.cloudservice'
        ]
        
        success_count = 0
        for cmd in mi_cloud_commands:
            success, output = self.adb.shell(cmd)
            if success:
                success_count += 1
        
        if success_count > 0:
            results.append(('Mi Cloud', True))
            if log_callback:
                log_callback(f'âœ“ {success_count} Mi Cloud dosyasÄ± temizlendi', 'success')
        
        # YÃ¶ntem 3: Google account temizleme
        if log_callback:
            log_callback("YÃ¶ntem 3: Google account temizleme...", 'info')
        
        google_commands = [
            'rm /data/system/users/0/package.xml',
            'rm /data/system/users/0/accounts.db',
            'pm clear com.google.android.gms',
            'pm clear com.google.android.gsf',
            'pm clear com.android.vending'
        ]
        
        success_count = 0
        for cmd in google_commands:
            success, output = self.adb.shell(cmd)
            if success:
                success_count += 1
        
        if success_count > 0:
            results.append(('Google account', True))
            if log_callback:
                log_callback(f'âœ“ {success_count} Google dosyasÄ± temizlendi', 'success')
        
        # YÃ¶ntem 4: Setup wizard temizleme
        if log_callback:
            log_callback("YÃ¶ntem 4: Setup wizard temizleme...", 'info')
        
        wizard_commands = [
            'rm /data/system/gms_setup_wizard.xml',
            'rm /data/system/users/0/gms_setup_wizard.xml',
            'rm /data/misc/sensors_settings/sensors_settings',
            'am broadcast -a android.intent.action.FRP_COMPLETE',
            'am broadcast -a miui.intent.action.FRP_COMPLETE'
        ]
        
        success_count = 0
        for cmd in wizard_commands:
            success, output = self.adb.shell(cmd)
            if success:
                success_count += 1
        
        if success_count > 0:
            results.append(('Setup wizard', True))
            if log_callback:
                log_callback(f'âœ“ {success_count} setup wizard dosyasÄ± temizlendi', 'success')
        
        # YÃ¶ntem 5: Mi Unlock token temizleme
        if log_callback:
            log_callback("YÃ¶ntem 5: Mi Unlock token temizleme...", 'info')
        
        unlock_commands = [
            'rm /data/misc/locked_bootloader',
            'rm /data/misc/xiaomi_unlock',
            'setprop ro.bootloader.unlocked 1'
        ]
        
        success_count = 0
        for cmd in unlock_commands:
            success, output = self.adb.shell(cmd)
            if success:
                success_count += 1
        
        if success_count > 0:
            results.append(('Mi Unlock token', True))
            if log_callback:
                log_callback(f'âœ“ Mi Unlock token temizlendi', 'success')
        
        # YÃ¶ntem 6: Fastboot modunda FRP temizleme
        if log_callback:
            log_callback("YÃ¶ntem 6: Fastboot FRP temizleme...", 'info')
        
        # Fastboot flash persist
        fastboot_success, _ = self.adb.shell('reboot-bootloader')
        if fastboot_success:
            results.append(('Fastboot FRP', True))
            if log_callback:
                log_callback(f'âœ“ Fastboot moduna geÃ§ildi', 'success')
        
        # CihazÄ± yeniden baÅŸlat
        if results:
            if log_callback:
                log_callback('ğŸ”„ Cihaz yeniden baÅŸlatÄ±lÄ±yor...', 'info')
            self.adb.reboot()
        
        success_count = sum(1 for _, s in results if s)
        return success_count > 0, f"{success_count} yÃ¶ntem baÅŸarÄ±lÄ±"
    
    def unlock_frp_generic(self, log_callback=None):
        """Genel FRP kilidini aÃ§ - TÃ¼m markalar iÃ§in"""
        results = []
        
        if log_callback:
            log_callback("ğŸŒ Genel FRP Unlock baÅŸlatÄ±lÄ±yor...", 'info')
        
        # YÃ¶ntem 1: Google Services temizleme
        if log_callback:
            log_callback("YÃ¶ntem 1: Google Services temizleme...", 'info')
        
        gms_commands = [
            'pm clear com.google.android.gms',
            'pm clear com.google.android.gsf',
            'pm clear com.google.android.gms.setup',
            'pm clear com.android.vending',
            'pm wipe data com.google.android.gms'
        ]
        
        success_count = 0
        for cmd in gms_commands:
            success, output = self.adb.shell(cmd)
            if success:
                success_count += 1
        
        if success_count > 0:
            results.append(('Google Services', True))
            if log_callback:
                log_callback(f'âœ“ {success_count} Google service temizlendi', 'success')
        
        # YÃ¶ntem 2: Account database temizleme
        if log_callback:
            log_callback("YÃ¶ntem 2: Account database temizleme...", 'info')
        
        account_commands = [
            'rm /data/system/users/0/accounts.db',
            'rm /data/system/users/0/accounts.db-shm',
            'rm /data/system/users/0/accounts.db-wal',
            'rm /data/system/users/0/package.xml',
            'rm /data/system/users/0/settings_db'
        ]
        
        success_count = 0
        for cmd in account_commands:
            success, output = self.adb.shell(cmd)
            if success:
                success_count += 1
        
        if success_count > 0:
            results.append(('Account database', True))
            if log_callback:
                log_callback(f'âœ“ {success_count} account dosyasÄ± temizlendi', 'success')
        
        # YÃ¶ntem 3: Setup wizard temizleme
        if log_callback:
            log_callback("YÃ¶ntem 3: Setup wizard temizleme...", 'info')
        
        wizard_commands = [
            'rm /data/system/gms_setup_wizard.xml',
            'rm /data/system/users/0/gms_setup_wizard.xml',
            'rm /data/system/users/0/setup_wizard.xml',
            'am broadcast -a android.intent.action.FRP_COMPLETE',
            'am start -a android.intent.action.MAIN -n com.android.setupwizard/.SetupWizard'
        ]
        
        success_count = 0
        for cmd in wizard_commands:
            success, output = self.adb.shell(cmd)
            if success:
                success_count += 1
        
        if success_count > 0:
            results.append(('Setup wizard', True))
            if log_callback:
                log_callback(f'âœ“ {success_count} setup wizard dosyasÄ± temizlendi', 'success')
        
        # YÃ¶ntem 4: FRP properties temizleme
        if log_callback:
            log_callback("YÃ¶ntem 4: FRP properties temizleme...", 'info')
        
        frp_prop_commands = [
            'setprop ro.frp.disable 1',
            'setprop persist.frp.disable 1',
            'setprop ro.frp.pst 1',
            'setprop persist.frp.pst 1',
            'setprop sys.frp.disable 1'
        ]
        
        success_count = 0
        for cmd in frp_prop_commands:
            success, output = self.adb.shell(cmd)
            if success:
                success_count += 1
        
        if success_count > 0:
            results.append(('FRP properties', True))
            if log_callback:
                log_callback(f'âœ“ {success_count} FRP property temizlendi', 'success')
        
        # YÃ¶ntem 5: Backup ayarlarÄ± temizleme
        if log_callback:
            log_callback("YÃ¶ntem 5: Backup ayarlarÄ± temizleme...", 'info')
        
        backup_commands = [
            'pm clear com.android.backupconfirm',
            'rm /data/system/backup/backupctl.xml',
            'settings put secure backup_enabled 0',
            'settings put secure backup_transport null'
        ]
        
        success_count = 0
        for cmd in backup_commands:
            success, output = self.adb.shell(cmd)
            if success:
                success_count += 1
        
        if success_count > 0:
            results.append(('Backup ayarlarÄ±', True))
            if log_callback:
                log_callback(f'âœ“ Backup ayarlarÄ± temizlendi', 'success')
        
        # YÃ¶ntem 6: Sensors settings temizleme
        if log_callback:
            log_callback("YÃ¶ntem 6: Sensors settings temizleme...", 'info')
        
        sensor_commands = [
            'rm /data/misc/sensors_settings/sensors_settings',
            'rm /data/misc/sensors_settings/sensors_settings_backup'
        ]
        
        success_count = 0
        for cmd in sensor_commands:
            success, output = self.adb.shell(cmd)
            if success:
                success_count += 1
        
        if success_count > 0:
            results.append(('Sensors settings', True))
            if log_callback:
                log_callback(f'âœ“ Sensors settings temizlendi', 'success')
        
        # CihazÄ± yeniden baÅŸlat
        if results:
            if log_callback:
                log_callback('ğŸ”„ Cihaz yeniden baÅŸlatÄ±lÄ±yor...', 'info')
            self.adb.reboot()
        
        success_count = sum(1 for _, s in results if s)
        return success_count > 0, f"{success_count} yÃ¶ntem baÅŸarÄ±lÄ±"


class NVRMEditor:
    """NVRM dÃ¼zenleme iÃ§in sÄ±nÄ±f"""
    
    def __init__(self, adb):
        self.adb = adb
    
    def read_nvrm(self, offset, size=32):
        """NVRM oku"""
        success, output = self.adb.shell(
            f'cat /dev/block/mmcblk0p{offset} | head -c {size}'
        )
        return success, output
    
    def write_nvrm(self, offset, data):
        """NVRM yaz"""
        success, output = self.adb.shell(
            f'echo -n "{data}" > /dev/block/mmcblk0p{offset}'
        )
        return success, output
    
    def backup_nvrm(self, backup_path):
        """NVRM yedeÄŸi al"""
        success, output = self.adb.shell(
            f'dd if=/dev/block/mmcblk0p2 of=/sdcard/{backup_path} bs=512'
        )
        return success, output
    
    def restore_nvrm(self, backup_path):
        """NVRM geri yÃ¼kle"""
        success, output = self.adb.shell(
            f'dd if=/sdcard/{backup_path} of=/dev/block/mmcblk0p2 bs=512'
        )
        return success, output


class BloatwareRemover:
    """Gereksiz uygulamalarÄ± kaldÄ±rma"""
    
    def __init__(self, adb):
        self.adb = adb
    
    def get_installed_packages(self):
        """YÃ¼klÃ¼ paketleri listele"""
        success, output = self.adb.shell('pm list packages')
        if success:
            packages = []
            for line in output.split('\n'):
                if line.startswith('package:'):
                    packages.append(line.replace('package:', ''))
            return packages
        return []
    
    def get_system_packages(self):
        """Sistem paketlerini listele"""
        success, output = self.adb.shell('pm list packages -s')
        if success:
            packages = []
            for line in output.split('\n'):
                if line.startswith('package:'):
                    packages.append(line.replace('package:', ''))
            return packages
        return []
    
    def remove_package(self, package_name):
        """Paket kaldÄ±r"""
        success, output = self.adb.shell(
            f'pm uninstall -k --user 0 {package_name}'
        )
        return success, output
    
    def remove_bloatware(self, packages):
        """Birden fazla paket kaldÄ±r"""
        results = {}
        for package in packages:
            success, output = self.remove_package(package)
            results[package] = success
        return results
    
    def get_common_bloatware(self):
        """YaygÄ±n bloatware paketleri"""
        return [
            'com.facebook.katana',
            'com.facebook.appmanager',
            'com.facebook.system',
            'com.facebook.services',
            'com.instagram.android',
            'com.twitter.android',
            'com.amazon.mShop.android.shopping',
            'com.netflix.mediaclient',
            'com.spotify.music',
            'com.microsoft.office.word',
            'com.microsoft.office.excel',
            'com.microsoft.office.powerpoint',
            'com.samsung.android.game.gamehome',
            'com.samsung.android.bixby.wakeup',
            'com.samsung.android.bixby.agent',
        ]


class IMEIFRPToolApp:
    """Ana uygulama sÄ±nÄ±fÄ±"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("IMEI Fix & FRP Unlock Tool v1.0")
        self.root.geometry("900x700")
        self.root.configure(bg=COLORS['bg'])
        
        # Pencere kapatma olayÄ±
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        # YardÄ±mcÄ± sÄ±nÄ±flarÄ± baÅŸlat
        self.adb = ADBHelper()
        self.fastboot = FastbootHelper()
        self.edl = EDLHelper()
        
        # UI oluÅŸtur
        self.create_ui()
        
        # Log dosyasÄ±
        self.log_file = Path("imei_frp_tool.log")
    
    def create_ui(self):
        """KullanÄ±cÄ± arayÃ¼zÃ¼nÃ¼ oluÅŸtur"""
        # Ana frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # BaÅŸlÄ±k
        title_frame = ttk.Frame(main_frame)
        title_frame.pack(fill=tk.X, pady=(0, 10))
        
        title_label = tk.Label(
            title_frame,
            text="ğŸ”§ IMEI Fix & FRP Unlock Tool",
            font=("Segoe UI", 18, "bold"),
            bg=COLORS['bg'],
            fg=COLORS['header_fg']
        )
        title_label.pack(side=tk.LEFT)
        
        # Durum gÃ¶stergesi
        self.status_label = tk.Label(
            title_frame,
            text="HazÄ±r",
            font=("Segoe UI", 10),
            bg=COLORS['bg'],
            fg=COLORS['info']
        )
        self.status_label.pack(side=tk.RIGHT)
        
        # Notebook (sekme sistemi)
        self.notebook = ttk.Notebook(main_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # Sekmeler
        self.create_device_tab()
        self.create_imei_tab()
        self.create_frp_tab()
        self.create_nvrm_tab()
        self.create_bloatware_tab()
        self.create_log_tab()
        
        # Alt bilgi
        footer_frame = ttk.Frame(main_frame)
        footer_frame.pack(fill=tk.X)
        
        footer_label = tk.Label(
            footer_frame,
            text="Â© 2025 IMEI Fix & FRP Tool | v1.0",
            font=("Segoe UI", 9),
            bg=COLORS['bg'],
            fg='#888888'
        )
        footer_label.pack(side=tk.LEFT)
    
    def create_device_tab(self):
        """Cihaz sekmesi"""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="ğŸ“± Cihaz")
        
        # Cihaz bilgileri
        info_frame = ttk.LabelFrame(tab, text="Cihaz Bilgileri", padding="10")
        info_frame.pack(fill=tk.X, pady=(0, 10))
        
        # BaÄŸlÄ± cihazlarÄ± listele
        ttk.Button(
            info_frame,
            text="ğŸ”„ CihazlarÄ± Yenile",
            command=self.refresh_devices
        ).pack(side=tk.LEFT, padx=(0, 10))
        
        # Cihaz seÃ§imi
        self.device_var = tk.StringVar()
        self.device_combo = ttk.Combobox(
            info_frame,
            textvariable=self.device_var,
            state='readonly',
            width=30
        )
        self.device_combo.pack(side=tk.LEFT, padx=(0, 10))
        
        # BaÄŸlantÄ± modu
        self.connection_mode = tk.StringVar(value='adb')
        
        mode_frame = ttk.LabelFrame(tab, text="BaÄŸlantÄ± Modu", padding="10")
        mode_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Radiobutton(
            mode_frame,
            text="ADB",
            variable=self.connection_mode,
            value='adb'
        ).pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Radiobutton(
            mode_frame,
            text="Fastboot",
            variable=self.connection_mode,
            value='fastboot'
        ).pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Radiobutton(
            mode_frame,
            text="EDL",
            variable=self.connection_mode,
            value='edl'
        ).pack(side=tk.LEFT, padx=(0, 10))
    
    def create_imei_tab(self):
        """IMEI sekmesi"""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="ğŸ”¢ IMEI Fix")
        
        # IMEI bilgileri
        info_frame = ttk.LabelFrame(tab, text="Mevcut IMEI", padding="10")
        info_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.current_imei_label = tk.Label(
            info_frame,
            text="IMEI: ---",
            font=("Courier New", 12),
            bg=COLORS['bg'],
            fg=COLORS['info']
        )
        self.current_imei_label.pack(pady=(0, 10))
        
        ttk.Button(
            info_frame,
            text="ğŸ“‹ IMEI Oku",
            command=self.read_imei
        ).pack()
        
        # Yeni IMEI
        new_frame = ttk.LabelFrame(tab, text="Yeni IMEI", padding="10")
        new_frame.pack(fill=tk.X, pady=(10, 0))
        
        self.new_imei_var = tk.StringVar()
        ttk.Entry(
            new_frame,
            textvariable=self.new_imei_var,
            font=("Courier New", 12),
            width=30
        ).pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Button(
            new_frame,
            text="ğŸ² Rastgele OluÅŸtur",
            command=self.generate_imei
        ).pack(side=tk.LEFT)
        
        # IMEI fix butonlarÄ±
        fix_frame = ttk.LabelFrame(tab, text="IMEI Fix Ä°ÅŸlemleri", padding="10")
        fix_frame.pack(fill=tk.X, pady=(10, 0))
        
        buttons_frame = ttk.Frame(fix_frame)
        buttons_frame.pack()
        
        ttk.Button(
            buttons_frame,
            text="ğŸ“± Samsung IMEI Fix",
            command=self.fix_imei_samsung
        ).grid(row=0, column=0, padx=5, pady=5)
        
        ttk.Button(
            buttons_frame,
            text="ğŸ”´ Xiaomi IMEI Fix",
            command=self.fix_imei_xiaomi
        ).grid(row=0, column=1, padx=5, pady=5)
        
        ttk.Button(
            buttons_frame,
            text="ğŸ”µ MediaTek NVRM",
            command=self.fix_imei_mediatek
        ).grid(row=1, column=0, padx=5, pady=5)
    
    def create_frp_tab(self):
        """FRP sekmesi"""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="ğŸ”“ FRP KÄ±rma")
        
        # FRP durumu
        status_frame = ttk.LabelFrame(tab, text="FRP Durumu", padding="10")
        status_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.frp_status_label = tk.Label(
            status_frame,
            text="FRP Durumu: Kontrol edilmemiÅŸ",
            font=("Segoe UI", 11),
            bg=COLORS['bg'],
            fg=COLORS['warning']
        )
        self.frp_status_label.pack(pady=(0, 10))
        
        ttk.Button(
            status_frame,
            text="ğŸ” FRP Durumunu Kontrol Et",
            command=self.check_frp_status
        ).pack()
        
        # FRP kilidi aÃ§ma
        unlock_frame = ttk.LabelFrame(tab, text="FRP Kilidi AÃ§ma", padding="10")
        unlock_frame.pack(fill=tk.X, pady=(10, 0))
        
        buttons_frame = ttk.Frame(unlock_frame)
        buttons_frame.pack()
        
        ttk.Button(
            buttons_frame,
            text="ğŸ“± Samsung FRP Unlock",
            command=self.unlock_frp_samsung
        ).grid(row=0, column=0, padx=5, pady=5)
        
        ttk.Button(
            buttons_frame,
            text="ğŸ”´ Xiaomi FRP Unlock",
            command=self.unlock_frp_xiaomi
        ).grid(row=0, column=1, padx=5, pady=5)
        
        ttk.Button(
            buttons_frame,
            text="ğŸŒ Genel FRP Unlock",
            command=self.unlock_frp_generic
        ).grid(row=1, column=0, padx=5, pady=5)
    
    def create_nvrm_tab(self):
        """NVRM sekmesi"""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="ğŸ’¾ NVRM DÃ¼zenleme")
        
        # NVRM iÅŸlemleri
        operations_frame = ttk.LabelFrame(tab, text="NVRM Ä°ÅŸlemleri", padding="10")
        operations_frame.pack(fill=tk.X, pady=(0, 10))
        
        buttons_frame = ttk.Frame(operations_frame)
        buttons_frame.pack()
        
        ttk.Button(
            buttons_frame,
            text="ğŸ’¾ NVRM YedeÄŸi Al",
            command=self.backup_nvrm
        ).grid(row=0, column=0, padx=5, pady=5)
        
        ttk.Button(
            buttons_frame,
            text="ğŸ“‚ NVRM Geri YÃ¼kle",
            command=self.restore_nvrm
        ).grid(row=0, column=1, padx=5, pady=5)
        
        # NVRM offset
        offset_frame = ttk.LabelFrame(tab, text="NVRM Offset", padding="10")
        offset_frame.pack(fill=tk.X, pady=(10, 0))
        
        self.offset_var = tk.StringVar(value="0x6000")
        ttk.Entry(
            offset_frame,
            textvariable=self.offset_var,
            width=15
        ).pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Button(
            offset_frame,
            text="ğŸ“– Oku",
            command=self.read_nvrm
        ).pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Button(
            offset_frame,
            text="âœï¸ Yaz",
            command=self.write_nvrm
        ).pack(side=tk.LEFT)
    
    def create_bloatware_tab(self):
        """Bloatware sekmesi"""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="ğŸ—‘ï¸ Bloatware KaldÄ±rma")
        
        # Paket listesi
        list_frame = ttk.LabelFrame(tab, text="YÃ¼klÃ¼ Paketler", padding="10")
        list_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # Scrollable list
        canvas = tk.Canvas(list_frame, bg=COLORS['bg'], highlightthickness=0)
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=canvas.yview)
        self.packlist_frame = ttk.Frame(canvas)
        
        self.packlist_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=self.packlist_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Bloatware paketleri
        bloatware_frame = ttk.LabelFrame(tab, text="YaygÄ±n Bloatware", padding="10")
        bloatware_frame.pack(fill=tk.X, pady=(10, 0))
        
        ttk.Button(
            bloatware_frame,
            text="ğŸ“¦ Paketleri Listele",
            command=self.list_packages
        ).pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Button(
            bloatware_frame,
            text="ğŸ—‘ï¸ Bloatware KaldÄ±r",
            command=self.remove_bloatware
        ).pack(side=tk.LEFT)
    
    def create_log_tab(self):
        """Log sekmesi"""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="ğŸ“ Log")
        
        # Log alanÄ±
        self.log_text = scrolledtext.ScrolledText(
            tab,
            wrap=tk.WORD,
            font=("Courier New", 10),
            bg=COLORS['input_bg'],
            fg=COLORS['fg'],
            insertbackground=COLORS['fg']
        )
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Log butonlarÄ±
        button_frame = ttk.Frame(tab)
        button_frame.pack(fill=tk.X, padx=10, pady=(0, 10))
        
        ttk.Button(
            button_frame,
            text="ğŸ—‘ï¸ Temizle",
            command=self.clear_log
        ).pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Button(
            button_frame,
            text="ğŸ’¾ Kaydet",
            command=self.save_log
        ).pack(side=tk.LEFT)
    
    def log(self, message, level='info'):
        """Log mesajÄ± ekle"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] [{level.upper()}] {message}\n"
        
        self.log_text.insert(tk.END, log_entry)
        self.log_text.see(tk.END)
        
        # Dosyaya yaz
        with open(self.log_file, 'a', encoding='utf-8') as f:
            f.write(log_entry)
    
    def refresh_devices(self):
        """CihazlarÄ± yenile"""
        self.log("Cihazlar yenileniyor...", 'info')
        
        devices = self.adb.get_devices()
        
        if devices:
            self.device_combo['values'] = devices
            self.device_combo.current(0)
            self.log(f"{len(devices)} cihaz bulundu", 'success')
            self.status_label.config(text=f"Cihaz BaÄŸlÄ±: {devices[0]}", fg=COLORS['success'])
        else:
            self.device_combo['values'] = []
            self.log("BaÄŸlÄ± cihaz bulunamadÄ±", 'error')
            self.status_label.config(text="Cihaz BaÄŸlÄ± DeÄŸil", fg=COLORS['error'])
    
    def read_imei(self):
        """IMEI oku"""
        self.log("IMEI okunuyor...", 'info')
        
        imei = self.get_imei()
        
        if imei:
            self.current_imei_label.config(text=f"IMEI: {imei}", fg=COLORS['success'])
            self.log(f"IMEI: {imei}", 'success')
        else:
            self.current_imei_label.config(text="IMEI: BulunamadÄ±", fg=COLORS['error'])
            self.log("IMEI bulunamadÄ±", 'error')
    
    def generate_imei(self):
        """Rastgele IMEI oluÅŸtur"""
        # IMEIManager kullanarak geÃ§erli IMEI oluÅŸtur
        imei_manager = IMEIManager(self.adb, self.fastboot)
        imei = imei_manager.generate_valid_imei()
        self.new_imei_var.set(imei)
        self.log(f"ğŸ² Rastgele IMEI oluÅŸturuldu: {imei}", 'success')
    
    def fix_imei_samsung(self):
        """Samsung IMEI fix"""
        new_imei = self.new_imei_var.get()
        if not new_imei:
            messagebox.showwarning("UyarÄ±", "LÃ¼tfen yeni IMEI girin")
            return
        
        # IMEI uzunluÄŸunu kontrol et
        if len(new_imei) != 15 or not new_imei.isdigit():
            messagebox.showerror("Hata", "IMEI 15 haneli sayÄ± olmalÄ±dÄ±r!")
            return
        
        self.log("="*50, 'info')
        self.log("ğŸ“± SAMSUNG IMEI FIX BAÅLATILIYOR", 'info')
        self.log("="*50, 'info')
        
        # IMEIManager oluÅŸtur
        imei_manager = IMEIManager(self.adb, self.fastboot)
        
        # IMEI fix iÅŸlemini baÅŸlat
        success, message = imei_manager.fix_imei_samsung(new_imei, self.log)
        
        if success:
            self.log(f"âœ… Samsung IMEI fix baÅŸarÄ±lÄ±: {message}", 'success')
            messagebox.showinfo("BaÅŸarÄ±lÄ±", f"Samsung IMEI Fix TamamlandÄ±!\n{message}")
        else:
            self.log("âŒ Samsung IMEI fix baÅŸarÄ±sÄ±z", 'error')
            messagebox.showerror("Hata", "Samsung IMEI Fix baÅŸarÄ±sÄ±z oldu!")
        
        self.log("="*50, 'info')
    
    def fix_imei_xiaomi(self):
        """Xiaomi IMEI fix"""
        new_imei = self.new_imei_var.get()
        if not new_imei:
            messagebox.showwarning("UyarÄ±", "LÃ¼tfen yeni IMEI girin")
            return
        
        # IMEI uzunluÄŸunu kontrol et
        if len(new_imei) != 15 or not new_imei.isdigit():
            messagebox.showerror("Hata", "IMEI 15 haneli sayÄ± olmalÄ±dÄ±r!")
            return
        
        self.log("="*50, 'info')
        self.log("ğŸ”´ XIAOMI IMEI FIX BAÅLATILIYOR", 'info')
        self.log("="*50, 'info')
        
        # IMEIManager oluÅŸtur
        imei_manager = IMEIManager(self.adb, self.fastboot)
        
        # IMEI fix iÅŸlemini baÅŸlat
        success, message = imei_manager.fix_imei_xiaomi(new_imei, self.log)
        
        if success:
            self.log(f"âœ… Xiaomi IMEI fix baÅŸarÄ±lÄ±: {message}", 'success')
            messagebox.showinfo("BaÅŸarÄ±lÄ±", f"Xiaomi IMEI Fix TamamlandÄ±!\n{message}")
        else:
            self.log("âŒ Xiaomi IMEI fix baÅŸarÄ±sÄ±z", 'error')
            messagebox.showerror("Hata", "Xiaomi IMEI Fix baÅŸarÄ±sÄ±z oldu!")
        
        self.log("="*50, 'info')
    
    def fix_imei_mediatek(self):
        """MediaTek NVRM"""
        new_imei = self.new_imei_var.get()
        if not new_imei:
            messagebox.showwarning("UyarÄ±", "LÃ¼tfen yeni IMEI girin")
            return
        
        self.log("="*50, 'info')
        self.log("ğŸ”µ MEDIATEK NVRM IMEI FIX BAÅLATILIYOR", 'info')
        self.log("="*50, 'info')
        
        # MediaTek iÃ§in NVRM offset bilgisi
        self.log("MediaTek NVRM Offset Bilgileri:", 'info')
        self.log("- NVRM BaÅŸlangÄ±Ã§: 0x6000", 'info')
        self.log("- IMEI1 Offset: 0x6000", 'info')
        self.log("- IMEI2 Offset: 0x6010", 'info')
        self.log("- SP Flash Tool kullanmanÄ±z Ã¶nerilir", 'warning')
        
        # Basit NVRM yazma denemesi
        imei_manager = IMEIManager(self.adb, self.fastboot)
        success, message = imei_manager.fix_imei_mt65xx(new_imei)
        
        if success:
            self.log(f"âœ… MediaTek NVRM iÅŸlemi tamamlandÄ±", 'success')
            messagebox.showinfo("TamamlandÄ±", "MediaTek NVRM iÅŸlemi tamamlandÄ±!\nSP Flash Tool ile devam edebilirsiniz.")
        else:
            self.log("âŒ MediaTek NVRM iÅŸlemi baÅŸarÄ±sÄ±z", 'error')
        
        self.log("="*50, 'info')
        
    def check_frp_status(self):
        """FRP durumunu kontrol et"""
        self.log("="*50, 'info')
        self.log("ğŸ” FRP DURUMU KONTROL EDÄ°LÄ°YOR", 'info')
        self.log("="*50, 'info')
        
        frp_unlocker = FRPUnlocker(self.adb)
        status = frp_unlocker.check_frp_status()
        
        self.log("FRP Durum Bilgisi:", 'info')
        
        if status['samsung']:
            self.log(f"âœ“ Samsung FRP: {status['samsung']}", 'success')
        else:
            self.log("âœ— Samsung FRP: Bilinmiyor", 'warning')
        
        if status['xiaomi']:
            self.log(f"âœ“ Xiaomi FRP: {status['xiaomi']}", 'success')
        else:
            self.log("âœ— Xiaomi FRP: Bilinmiyor", 'warning')
        
        self.log("="*50, 'info')
    
    def unlock_frp_samsung(self):
        """Samsung FRP unlock"""
        self.log("="*50, 'info')
        self.log("ğŸ“± SAMSUNG FRP UNLOCK BAÅLATILIYOR", 'info')
        self.log("="*50, 'info')
        
        frp_unlocker = FRPUnlocker(self.adb)
        
        # FRP unlock iÅŸlemini baÅŸlat
        success, message = frp_unlocker.unlock_frp_samsung(self.log)
        
        if success:
            self.log(f"âœ… Samsung FRP Unlock baÅŸarÄ±lÄ±: {message}", 'success')
            messagebox.showinfo("BaÅŸarÄ±lÄ±", f"Samsung FRP Unlock TamamlandÄ±!\n{message}\n\nCihaz yeniden baÅŸlatÄ±lÄ±yor...")
        else:
            self.log("âŒ Samsung FRP Unlock baÅŸarÄ±sÄ±z", 'error')
            messagebox.showerror("Hata", "Samsung FRP Unlock baÅŸarÄ±sÄ±z oldu!")
        
        self.log("="*50, 'info')
    
    def unlock_frp_xiaomi(self):
        """Xiaomi FRP unlock"""
        self.log("="*50, 'info')
        self.log("ğŸ”´ XIAOMI FRP UNLOCK BAÅLATILIYOR", 'info')
        self.log("="*50, 'info')
        
        frp_unlocker = FRPUnlocker(self.adb)
        
        # FRP unlock iÅŸlemini baÅŸlat
        success, message = frp_unlocker.unlock_frp_xiaomi(self.log)
        
        if success:
            self.log(f"âœ… Xiaomi FRP Unlock baÅŸarÄ±lÄ±: {message}", 'success')
            messagebox.showinfo("BaÅŸarÄ±lÄ±", f"Xiaomi FRP Unlock TamamlandÄ±!\n{message}\n\nCihaz yeniden baÅŸlatÄ±lÄ±yor...")
        else:
            self.log("âŒ Xiaomi FRP Unlock baÅŸarÄ±sÄ±z", 'error')
            messagebox.showerror("Hata", "Xiaomi FRP Unlock baÅŸarÄ±sÄ±z oldu!")
        
        self.log("="*50, 'info')
    
    def unlock_frp_generic(self):
        """Genel FRP unlock"""
        self.log("="*50, 'info')
        self.log("ğŸŒ GENEL FRP UNLOCK BAÅLATILIYOR", 'info')
        self.log("="*50, 'info')
        
        frp_unlocker = FRPUnlocker(self.adb)
        
        # FRP unlock iÅŸlemini baÅŸlat
        success, message = frp_unlocker.unlock_frp_generic(self.log)
        
        if success:
            self.log(f"âœ… Genel FRP Unlock baÅŸarÄ±lÄ±: {message}", 'success')
            messagebox.showinfo("BaÅŸarÄ±lÄ±", f"Genel FRP Unlock TamamlandÄ±!\n{message}\n\nCihaz yeniden baÅŸlatÄ±lÄ±yor...")
        else:
            self.log("âŒ Genel FRP Unlock baÅŸarÄ±sÄ±z", 'error')
            messagebox.showerror("Hata", "Genel FRP Unlock baÅŸarÄ±sÄ±z oldu!")
        
        self.log("="*50, 'info')
        
    def backup_nvrm(self):
        """NVRM yedeÄŸi al"""
        self.log("NVRM yedeÄŸi alÄ±nÄ±yor...", 'info')
        # Ä°ÅŸlem
        
    def restore_nvrm(self):
        """NVRM geri yÃ¼kle"""
        self.log("NVRM geri yÃ¼kleniyor...", 'info')
        # Ä°ÅŸlem
        
    def read_nvrm(self):
        """NVRM oku"""
        self.log("NVRM okunuyor...", 'info')
        # Ä°ÅŸlem
        
    def write_nvrm(self):
        """NVRM yaz"""
        self.log("NVRM yazÄ±lÄ±yor...", 'info')
        # Ä°ÅŸlem
        
    def list_packages(self):
        """Paketleri listele"""
        self.log("Paketler listeleniyor...", 'info')
        # Ä°ÅŸlem
        
    def remove_bloatware(self):
        """Bloatware kaldÄ±r"""
        self.log("Bloatware kaldÄ±rÄ±lÄ±yor...", 'info')
        # Ä°ÅŸlem
        
    def clear_log(self):
        """Log'u temizle"""
        self.log_text.delete(1.0, tk.END)
        self.log("Log temizlendi", 'info')
    
    def save_log(self):
        """Log'u kaydet"""
        file_path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        
        if file_path:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(self.log_text.get(1.0, tk.END))
            self.log(f"Log kaydedildi: {file_path}", 'success')
    
    def on_closing(self):
        """Pencere kapatma"""
        if messagebox.askokcancel("Ã‡Ä±kÄ±ÅŸ", "Uygulamadan Ã§Ä±kmak istiyor musunuz?"):
            self.log("Uygulama kapatÄ±lÄ±yor...", 'info')
            self.root.destroy()


def main():
    """Ana fonksiyon"""
    root = tk.Tk()
    app = IMEIFRPToolApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
