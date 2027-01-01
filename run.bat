@echo off
chcp 65001 >nul
echo ========================================
echo   IMEI Fix & FRP Unlock Tool v1.0
echo ========================================
echo.

REM Python kontrolu
python --version >nul 2>&1
if errorlevel 1 (
    echo [HATA] Python bulunamadi!
    echo Python 3.8+ yuklemelisiniz.
    pause
    exit /b 1
)

echo [BILGI] Python bulundu...
echo.

REM Bagimliiliklari kontrol et
echo [BILGI] Bagimliiliklar kontrol ediliyor...
pip show pyserial >nul 2>&1
if errorlevel 1 (
    echo [UYARI] pyserial yuklu degil. Yukleniyor...
    pip install pyserial
)

echo.
echo [BILGI] Uygulama baslatiliyor...
echo.

REM Uygulamayi calistir
python "%~dp0imei_frp_tool.py"

pause
