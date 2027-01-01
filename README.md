# ğŸ”§ IMEI Fix & FRP Unlock Tool

DFTPro ve Chimera tarzÄ±nda profesyonel IMEI fix ve FRP kÄ±rma aracÄ±.

![Version](https://img.shields.io/badge/version-1.0.0-blue)
![Python](https://img.shields.io/badge/python-3.8+-green)
![Platform](https://img.shields.io/badge/platform-Windows-red)
![License](https://img.shields.io/badge/license-MIT-blue)

## âœ¨ Ã–zellikler

### ğŸ“± Cihaz YÃ¶netimi
- âœ… ADB, Fastboot ve EDL modu desteÄŸi
- âœ… Otomatik cihaz algÄ±lama
- âœ… GerÃ§ek zamanlÄ± cihaz bilgileri

### ğŸ”¢ IMEI Fix
- âœ… **Samsung**: EFS/NVRM Ã¼zerinden IMEI onarma
- âœ… **Xiaomi**: Persistent partition IMEI dÃ¼zeltme
- âœ… **MediaTek**: NVRM offset dÃ¼zenleme
- âœ… **Rastgele IMEI OluÅŸturma**: Luhn algoritmasÄ± ile geÃ§erli IMEI

### ğŸ”“ FRP KÄ±rma
- âœ… **Samsung FRP**: Knox ve persist.prop yÃ¶ntemleri
- âœ… **Xiaomi FRP**: Mi Account kilidi aÃ§ma
- âœ… **Genel FRP**: Google account temizleme

### ğŸ’¾ NVRM DÃ¼zenleme
- âœ… NVRM okuma/yazma
- âœ… Yedek alma/geri yÃ¼kleme
- âœ… Offset dÃ¼zenleme

### ğŸ—‘ï¸ Bloatware KaldÄ±rma
- âœ… YÃ¼klÃ¼ paketleri listeleme
- âœ… Sistem uygulamalarÄ±nÄ± kaldÄ±rma
- âœ… YaygÄ±n bloatware paketleri

## ğŸ“¸ Ekran GÃ¶rÃ¼ntÃ¼leri

![App Screenshot](https://via.placeholder.com/800x600/1e1e1e/00ff88?text=IMEI+Fix+%26+FRP+Tool)

## ğŸ“‹ Gereksinimler

- Python 3.8 veya Ã¼zeri
- ADB Platform Tools
- (Ä°steÄŸe baÄŸlÄ±) QPST Tools (Qualcomm cihazlar iÃ§in)

## ğŸš€ Kurulum

### 1. Projeyi Ä°ndirin

```bash
git clone https://github.com/skizilisik/IMEI-FRP-Tool.git
cd IMEI-FRP-Tool
```

### 2. BaÄŸÄ±mlÄ±lÄ±klarÄ± YÃ¼kleyin

```bash
pip install -r requirements.txt
```

### 3. ADB Kurulumu

ADB'yi indirin ve kurun:
- [Android Platform Tools](https://developer.android.com/studio/releases/platform-tools)
- Kurulum sonrasÄ± `adb devices` komutunun Ã§alÄ±ÅŸtÄ±ÄŸÄ±ndan emin olun

### 4. ProgramÄ± Ã‡alÄ±ÅŸtÄ±rÄ±n

**Windows:**
```bash
run.bat
```

**veya**

```bash
python imei_frp_tool.py
```

## ğŸ“– KullanÄ±m

### IMEI Fix

1. **Cihaz Sekmesi**: CihazÄ±nÄ±zÄ± baÄŸlayÄ±n ve modu seÃ§in (ADB/Fastboot/EDL)
2. **IMEI Fix Sekmesi**: 
   - Mevcut IMEI'yi okuyun
   - Yeni IMEI girin veya rastgele oluÅŸturun
   - Cihaz markasÄ±na uygun butona tÄ±klayÄ±n

### FRP KÄ±rma

1. **FRP KÄ±rma Sekmesi**:
   - FRP durumunu kontrol edin
   - Cihaz markasÄ±na uygun unlock yÃ¶ntemini seÃ§in
   - Ä°ÅŸlemi baÅŸlatÄ±n

### NVRM DÃ¼zenleme

1. **NVRM Sekmesi**:
   - NVRM yedeÄŸi alÄ±n (Ã¶nerilir)
   - Offset deÄŸerini girin
   - Oku/Yaz iÅŸlemlerini yapÄ±n

### Bloatware KaldÄ±rma

1. **Bloatware Sekmesi**:
   - Paketleri listele
   - KaldÄ±rÄ±lacak paketleri seÃ§in
   - Bloatware kaldÄ±r butonuna tÄ±klayÄ±n

## ğŸ”§ Desteklenen Cihazlar

| Marka | Chipset DesteÄŸi |
|-------|----------------|
| âœ… Samsung | Exynos, Snapdragon |
| âœ… Xiaomi | MSM, MTK, Kirin |
| âœ… Huawei | Kirin, MTK |
| âœ… Oppo | MTK, Snapdragon |
| âœ… Vivo | MTK, Snapdragon |
| âœ… Realme | MTK, Snapdragon |
| âœ… OnePlus | Snapdragon |
| âœ… LG | Exynos, Snapdragon |
| âœ… Sony | Snapdragon |
| âœ… Motorola | Snapdragon, MTK |

## ğŸ“ Proje YapÄ±sÄ±

```
IMEI-FRP-Tool/
â”œâ”€â”€ imei_frp_tool.py      # Ana uygulama
â”œâ”€â”€ requirements.txt       # Python baÄŸÄ±mlÄ±lÄ±klarÄ±
â”œâ”€â”€ README.md             # Bu dosya
â”œâ”€â”€ .gitignore            # Git ignore dosyasÄ±
â”œâ”€â”€ run.bat               # Windows baÅŸlatÄ±cÄ±
â””â”€â”€ imei_frp_tool.log     # Log dosyasÄ± (oluÅŸturulur)
```

## ğŸ› ï¸ SÄ±nÄ±flar

- `ADBHelper`: ADB komutlarÄ± iÃ§in
- `FastbootHelper`: Fastboot komutlarÄ± iÃ§in
- `EDLHelper`: Qualcomm EDL modu iÃ§in
- `IMEIManager`: IMEI iÅŸlemleri iÃ§in
- `FRPUnlocker`: FRP kilidi aÃ§ma iÃ§in
- `NVRMEditor`: NVRM dÃ¼zenleme iÃ§in
- `BloatwareRemover`: Bloatware kaldÄ±rma iÃ§in
- `IMEIFRPToolApp`: Ana GUI uygulamasÄ±

## ğŸ“ Log DosyasÄ±

TÃ¼m iÅŸlemler `imei_frp_tool.log` dosyasÄ±na kaydedilir. Log'u arayÃ¼zden gÃ¶rÃ¼ntÃ¼leyebilir ve dÄ±ÅŸarÄ± aktarabilirsiniz.

## ğŸ“„ Lisans

Bu proje MIT lisansÄ± ile lisanslanmÄ±ÅŸtÄ±r.

## ğŸ¤ KatkÄ±da Bulunma

Ä°stekler ve hatalar iÃ§in issue aÃ§abilirsiniz.

1. Bu projeyi fork edin
2. Feature branch oluÅŸturun (`git checkout -b feature/AmazingFeature`)
3. DeÄŸiÅŸikliklerinizi commit edin (`git commit -m 'Add some AmazingFeature'`)
4. Branch'i push edin (`git push origin feature/AmazingFeature`)
5. Pull Request aÃ§Ä±n

## ğŸ“ Ä°letiÅŸim

Ä°letiÅŸim - [SÃ¼leyman KÄ±zÄ±liÅŸik](mailto:info@example.com)

Proje BaÄŸlantÄ±sÄ±: [https://github.com/skizilisik/IMEI-FRP-Tool](https://github.com/skizilisik/IMEI-FRP-Tool)

## â­ Star History

[![Star History Chart](https://api.star-history.com/svg?repos=skizilisik/IMEI-FRP-Tool&type=Date)](https://star-history.com/#skizilisik/IMEI-FRP-Tool&Date)

---

**Not**: Bu araÃ§ eÄŸitim amaÃ§lÄ±dÄ±r. KullanÄ±mÄ±ndan dolayÄ± sorumluluk kabul edilmez.
