@echo off
chcp 65001 >nul
echo ========================================
echo   IMEI Fix ^& FRP Unlock Tool v1.1.0
echo ========================================
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found!
    echo Please install Python 3.8+.
    pause
    exit /b 1
)

echo [INFO] Python found...
echo.

REM Check dependencies
echo [INFO] Checking dependencies...
pip show pyserial >nul 2>&1
if errorlevel 1 (
    echo [WARNING] pyserial not installed. Installing...
    pip install pyserial
)

echo.
echo [INFO] Starting application...
echo.

REM Run application
python "%~dp0imei_frp_tool.py"

pause
