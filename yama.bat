@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "YAMA="
for /f "usebackq delims=" %%f in (`powershell -NoProfile -Command "Get-ChildItem -Filter 'yama_*.py' | Where-Object { $_.BaseName -match '^yama_(\d+)$' } | Sort-Object { [int]($_.BaseName -replace '^yama_','') } | Select-Object -Last 1 -ExpandProperty Name"`) do set "YAMA=%%f"

if not defined YAMA (
    echo [HATA] Klasorde yama_*.py dosyasi bulunamadi!
    echo Klasor: %cd%
    echo.
    pause
    exit /b 1
)

echo %YAMA% uygulaniyor...
echo.
python "%YAMA%"
if errorlevel 1 (
    py "%YAMA%"
)

echo.
echo --- Islem tamamlandi ---
pause