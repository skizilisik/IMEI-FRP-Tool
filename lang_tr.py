# -*- coding: utf-8 -*-
"""Turkish translation dictionary for the IMEI/FRP tool UI.

Keys are normalized English strings: lower-cased, non-alphanumeric
characters collapsed to single spaces. Values are the Turkish text shown
in the UI (emoji prefixes in the original widgets are preserved by the
runtime translator).
"""

TR = {
    # Home / Flow hub
    "phone repair center": "Telefon Onarım Merkezi",
    "choose a job the app detects the phone and guides the full flow with real commands and backups":
        "Bir iş seçin. Uygulama telefonu algılar; gerçek komutlar ve yedeklerle tüm akışı adım adım yönetir.",
    "no device checked yet": "Henüz cihaz kontrol edilmedi.",
    "check phone": "Telefonu Kontrol Et",
    "imei repair": "IMEI Onarımı",
    "frp unlock": "FRP Kaldırma",
    "backup partitions": "Yedekleme & Bölümler",
    "start imei wizard": "IMEI Sihirbazını Başlat",
    "open frp center": "FRP Merkezini Aç",
    "open partition manager": "Bölüm Yöneticisini Aç",
    "quick imei:": "Hızlı IMEI:",
    "use in wizard": "Sihirbazda Kullan",

    # Tabs
    "home": "Ana Sayfa",
    "connect": "Bağlan",
    "imei fix": "IMEI Onarımı",
    "frp unlock": "FRP Kaldırma",
    "imei repair": "IMEI Tamiri",
    "device info": "Cihaz Bilgisi",
    "general log": "Genel Günlük",

    # Header / status / footer
    "professional qualcomm mediatek adb fastboot edl qcn":
        "Profesyonel · Qualcomm / MediaTek · ADB · Fastboot · EDL · QCN",
    "refresh": "Yenile",
    "device information": "Cihaz Bilgileri",
    "mode guide": "Mod Rehberi",
    "for authorized device repair and education only changing imei may be illegal in your country":
        "Yalnızca yetkili cihaz onarımı ve eğitim amaçlıdır. IMEI değiştirmek ülkenizde yasa dışı olabilir.",

    # Field labels
    "model": "Model", "brand": "Marka", "device": "Cihaz",
    "android": "Android", "baseband": "Baseband", "serial": "Seri No",
    "imei": "IMEI", "root": "Root",
    "codename": "Kod Adı", "profile": "Profil", "chipset": "Yonga Seti", "soc": "SoC",

    # Connect tab
    "connection status": "Bağlantı Durumu",
    "not scanned yet click rescan after connecting the phone":
        "Henüz taranmadı. Telefonu bağladıktan sonra Yeniden Tara'ya tıklayın.",
    "rescan": "Yeniden Tara",
    "enable usb debugging": "USB Hata Ayıklamayı Aç",
    "wireless adb android 11 pairing": "Kablosuz ADB · Android 11+ Eşleştirme",
    "pairing address e g 192 168 1 10 37123":
        "Eşleştirme adresi (örn. 192.168.1.10:37123)",
    "6 digit pairing code": "6 haneli eşleştirme kodu",
    "pair device": "Cihazı Eşleştir",
    "main wireless debugging address different port":
        "Ana kablosuz hata ayıklama adresi (farklı port)",
    "connect": "Bağlan", "disconnect": "Bağlantıyı Kes",
    "discover wireless adb mdns": "Kablosuz ADB Keşfi (mDNS)",
    "mdns results appear here": "mDNS sonuçları burada görünür…",
    "usb cable wi fi adb one click": "USB Kablo → Wi-Fi ADB (tek tık)",
    "enable wi fi adb over usb tcpip 5555":
        "USB üzerinden Wi-Fi ADB'yi aç (tcpip 5555)",
    "phone locked debugging off": "Telefon kilitli / Hata ayıklama kapalı mı?",
    "frp setup lock bypass": "FRP / Kurulum Kilidi Bypass",
    "recovery sideload guide": "Recovery / Sideload Rehberi",
    "sideload ota update zip": "OTA / update.zip Yükle (Sideload)…",
    "fastboot edl mediatek brom routes": "Fastboot / EDL / MediaTek BROM Yolları",
    "trusted advanced tools": "Güvenilir Gelişmiş Araçlar",
    "mtkclient mediatek brom exploit": "mtkclient (MediaTek BROM exploit)",
    "android platform tools adb fastboot": "Android Platform Tools (ADB/Fastboot)",
    "qualcomm qpst qfil info": "Qualcomm QPST / QFIL bilgisi",
    "connection log": "Bağlantı Günlüğü",

    # IMEI tab
    "imei generator validator": "IMEI Üretici & Doğrulayıcı",
    "brand": "Marka",
    "imei 15 digits": "IMEI (15 hane)",
    "random": "Rastgele", "validate": "Doğrula", "read": "Oku",
    "luhn check runs automatically": "Luhn kontrolü otomatik yapılır.",
    "guided repair": "Rehberli Onarım",
    "start guided imei repair": "REHBERLİ IMEI ONARIMINI BAŞLAT",
    "supported models": "Desteklenen Modeller",
    "imei operation log": "IMEI İşlem Günlüğü",

    # FRP tab
    "frp status": "FRP Durumu",
    "samsung frp": "Samsung FRP", "samsung knox": "Samsung Knox",
    "xiaomi frp": "Xiaomi FRP", "xiaomi miui": "Xiaomi MIUI",
    "google account": "Google Hesabı",
    "check frp status": "FRP Durumunu Kontrol Et",
    "adb frp cleanup": "ADB FRP Temizliği",
    "samsung frp unlock": "Samsung FRP Kaldır",
    "xiaomi frp unlock": "Xiaomi FRP Kaldır",
    "generic frp unlock": "Genel FRP Kaldır",
    "fastboot frp erase": "Fastboot FRP Silme",
    "erase frp partition fastboot": "FRP Bölümünü Sil (Fastboot)",
    "frp operation log": "FRP İşlem Günlüğü",

    # Repair tab
    "tucana mi note 10 verified": "Tucana / Mi Note 10 · Doğrulanmış",
    "base qcn auto detected from d mi note10 or browse":
        "Baz QCN (D:\\MiNote10 klasöründen otomatik veya göz at):",
    "1 create patched qcn msy exe equivalent":
        "1 · Yamalı QCN Oluştur (msy.exe eşdeğeri)",
    "2 zero nv twrp": "2 · NV Sıfırla (TWRP)",
    "3 enable diag": "3 · Diag Modunu Aç",
    "4 qpst restore qcn": "4 · QPST ile QCN Geri Yükle",
    "5 verify imei": "5 · IMEI Doğrula",
    "diag read imei nv550": "Diag IMEI Oku (NV550)",
    "direct diag write no qpst": "Doğrudan Diag Yaz (QPST'siz)",
    "full 14 step verified guide": "14 Adımlık Doğrulanmış Rehber",
    "device profile": "Cihaz Profili",
    "detect verify device": "Cihazı Algıla / Doğrula",
    "repair input": "Onarım Girdileri",
    "use imei from imei fix tab": "IMEI Onarımı sekmesindeki IMEI'yi Kullan",
    "no qcn file selected": "QCN dosyası seçilmedi",
    "select qcn file": "QCN Dosyası Seç…",
    "inspect qcn edit imei": "QCN İncele & IMEI Düzenle",
    "imei slot configuration": "IMEI SLOT YAPILANDIRMASI",
    "single imei": "Tek IMEI",
    "dual imei sim1 sim2": "Çift IMEI (SIM1 + SIM2)",
    "write target": "Yazma hedefi:",
    "slot2 imei2 only": "slot2 = yalnızca IMEI2",
    "one click flow": "Tek Tıkla Akış",
    "one click imei repair": "TEK TIKLA IMEI ONARIMI",
    "repair tools": "Onarım Araçları",
    "diag mode": "Diag Modu",
    "backup parts": "Bölüm Yedeği Al",
    "backup qcn": "QCN Yedeği Al",
    "restore": "Geri Yükle",
    "erase modemst": "modemst Sil",
    "edl qcn": "EDL + QCN",
    "network fix": "Ağ Onarımı",
    "charging fix": "Şarj Onarımı",
    "verify imei": "IMEI Doğrula",
    "backups": "Yedekler",
    "open backup folder": "Yedek Klasörünü Aç",
    "repair log": "Onarım Günlüğü",

    # IMEI Wizard tab
    "imei wizard": "IMEI Sihirbazı",
    "imei repair methods": "IMEI Onarım Yöntemleri",
    "target imei:": "Hedef IMEI:",
    "slot:": "Slot:",
    "from imei fix tab": "IMEI Onarımı sekmesinden al",

    # Partition Manager tab
    "partition manager": "Bölüm Yöneticisi",
    "mode": "Mod",
    "refresh list": "Listeyi Yenile",
    "no partition selected": "Bölüm seçilmedi",
    "read backup": "Oku / Yedekle",
    "write image": "İmaj Yaz…",
    "erase": "Sil",
    "partition log": "Bölüm Günlüğü",

    # Device tab
    "adb device control": "ADB Cihaz Kontrolü",
    "reboot": "Yeniden Başlat",
    "bootloader": "Bootloader",
    "recovery": "Kurtarma",
    "edl 9008": "EDL 9008",
    "run": "Çalıştır",
    "detailed device information": "Ayrıntılı Cihaz Bilgileri",

    # Log tab
    "full activity log": "Tüm Etkinlik Günlüğü",
    "copy": "Kopyala", "save": "Kaydet", "clear": "Temizle",

    # QCN editor
    "qcn imei editor": "QCN IMEI Düzenleyici",
    "qcn imei inspector patcher": "QCN IMEI İnceleyici & Yamalayıcı",
    "new imei sim1 15 digits luhn valid": "Yeni IMEI — SIM1 (15 hane, Luhn geçerli)",
    "new imei sim2 optional dual sim": "Yeni IMEI — SIM2 (isteğe bağlı, çift SIM)",
    "auto sim2 serial 1": "Otomatik SIM2 = seri+1",
    "patch target": "Yama hedefi:",
    "patch target slot2 only the second imei record some models repair imei2 only":
        "slot2 = yalnızca ikinci IMEI kaydı (bazı modellerde sadece IMEI2 onarılır)",
    "create patched copy use it": "Yamalı Kopya Oluştur & Kullan",
    "cancel": "İptal",

    # Guide chrome
    "current detection": "Güncel Algılama",
    "overview": "Genel Bakış",
    "steps": "Adımlar",
    "warnings": "Uyarılar",
    "i understand continue": "Anladım — Devam",
    "re check": "Yeniden Kontrol",
    "reboot to edl automatically": "EDL'e otomatik yeniden başlat",
    "reboot to fastboot automatically": "Fastboot'a otomatik yeniden başlat",

    # Common dialogs / buttons
    "error": "Hata", "warning": "Uyarı", "success": "Başarılı", "info": "Bilgi",
    "no device": "Cihaz Yok",
    "no device connected": "Bağlı cihaz yok!",
    "please wait": "Lütfen bekleyin",
    "another operation is still running": "Başka bir işlem hâlâ çalışıyor.",
    "operation running": "İşlem sürüyor",
    "an operation is still running force quit anyway":
        "Bir işlem hâlâ çalışıyor. Yine de çıkılsın mı?",
    "exit": "Çıkış",
}
