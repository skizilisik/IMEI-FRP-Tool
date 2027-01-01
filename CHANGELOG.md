# Changelog

TÃ¼m Ã¶nemli deÄŸiÅŸiklikler bu dosyada belgelenmektedir.

## [1.0.0] - 2027-01-01

### âœ¨ Yeni Ã–zellikler

#### IMEI Fix
- âœ… **Samsung IMEI Fix** - 4 farklÄ± yÃ¶ntem:
  - persist.prop Ã¼zerinden IMEI yazma
  - EFS partition'a doÄŸrudan yazma
  - NVRM (Snapdragon) gÃ¼ncelleme
  - Fastboot modunda IMEI yazma
  
- âœ… **Xiaomi IMEI Fix** - 5 farklÄ± yÃ¶ntem:
  - persist partition'a yazma
  - Mi System prop gÃ¼ncelleme
  - NVRM offset (MediaTek) gÃ¼ncelleme
  - Fastboot modunda IMEI yazma
  - Modem partition gÃ¼ncelleme

- âœ… **MediaTek NVRM DesteÄŸi**
  - NVRM offset bilgileri
  - SP Flash Tool entegrasyonu
  
- âœ… **Rastgele IMEI OluÅŸturma**
  - Luhn algoritmasÄ± ile geÃ§erli IMEI
  - 15 haneli kontrol

#### FRP KÄ±rma
- âœ… **Samsung FRP Unlock** - 6 yÃ¶ntem:
  - persist.prop FRP disable
  - Knox FRP temizleme
  - Google account temizleme
  - Setup wizard temizleme
  - Backup restore ayarlarÄ± temizleme
  - Fastboot modunda FRP temizleme

- âœ… **Xiaomi FRP Unlock** - 6 yÃ¶ntem:
  - Mi Account FRP disable
  - Mi Cloud temizleme
  - Google account temizleme
  - Setup wizard temizleme
  - Mi Unlock token temizleme
  - Fastboot modunda FRP temizleme

- âœ… **Genel FRP Unlock** - 6 yÃ¶ntem:
  - Google Services temizleme
  - Account database temizleme
  - Setup wizard temizleme
  - FRP properties temizleme
  - Backup ayarlarÄ± temizleme
  - Sensors settings temizleme

#### NVRM DÃ¼zenleme
- âœ… NVRM okuma/yazma
- âœ… NVRM yedekleme/geri yÃ¼kleme
- âœ… Offset dÃ¼zenleme

#### Bloatware KaldÄ±rma
- âœ… YÃ¼klÃ¼ paketleri listeleme
- âœ… Sistem uygulamalarÄ±nÄ± kaldÄ±rma
- âœ… YaygÄ±n bloatware paketleri

#### KullanÄ±cÄ± ArayÃ¼zÃ¼
- âœ… Modern dark theme (DFTPro/Chimera tarzÄ±)
- âœ… Sekmeli yapÄ± (Cihaz, IMEI, FRP, NVRM, Bloatware, Log)
- âœ… GerÃ§ek zamanlÄ± log sistemi
- âœ… Ä°lerleme gÃ¶stergeleri
- âœ… Bildirim mesajlarÄ±

### ğŸ”§ Teknik Ä°yileÅŸtirmeler
- âœ… ADB entegrasyonu
- âœ… Fastboot entegrasyonu
- âœ… EDL modu desteÄŸi (Qualcomm)
- âœ… Otomatik cihaz algÄ±lama
- âœ… Ã‡oklu cihaz desteÄŸi

### ğŸ› Hata DÃ¼zeltmeleri
- âœ… Invalid escape sequence hatalarÄ± dÃ¼zeltildi
- âœ… connection_mode attribute hatasÄ± dÃ¼zeltildi
- âœ… run.bat dosya yolu hatasÄ± dÃ¼zeltildi

### ğŸ“¦ Paketleme
- âœ… requirements.txt
- âœ… run.bat (Windows baÅŸlatÄ±cÄ±)
- âœ… .gitignore
- âœ… README.md
- âœ… CHANGELOG.md

---

## Gelecek SÃ¼rÃ¼mler

### Planlanan Ã–zellikler
- ğŸ”® .exe olarak derleme (PyInstaller)
- ğŸ”® Online IMEI veritabanÄ±
- ğŸ”® Otomatik cihaz algÄ±lama ve model bilgisi
- ğŸ”® Batch iÅŸlem desteÄŸi
- ğŸ”® Yedekleme/geri yÃ¼kleme sistemi
- ğŸ”® TÃ¼rkÃ§e/Ä°ngilizce dil desteÄŸi
- ğŸ”® Daha fazla marka desteÄŸi (Oppo, Vivo, Realme, vb.)
