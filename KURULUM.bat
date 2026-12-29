@echo off
setlocal EnableExtensions
title Ihbar Takip - Kurulum
set "PYTHONDONTWRITEBYTECODE=1"
pushd "%~dp0"
if errorlevel 1 goto :klasor_hata
set "LOGDIR=%LOCALAPPDATA%\ihbar"
if not exist "%LOGDIR%" mkdir "%LOGDIR%"
set "LOG=%LOGDIR%\kurulum.log"
echo ==== %date% %time% ==== >> "%LOG%"

echo.
echo  IHBAR TAKIP PROGRAMI - KURULUM
echo  ------------------------------
if not exist "ihbar_takip\arayuz.py" goto :programyok

echo [0/6] Kurulum klasoru hazirlaniyor...
set "KAYNAK=%~dp0"
if "%KAYNAK:~-1%"=="\" set "KAYNAK=%KAYNAK:~0,-1%"
if exist "D:\" (
    set "KURULUM_HEDEF=D:\ihbar_takip"
) else (
    set "KURULUM_HEDEF=C:\ihbar_takip"
)

if /I "%KAYNAK%"=="%KURULUM_HEDEF%" (
    echo      Program zaten hedef klasorde calisiyor: %KURULUM_HEDEF%
) else (
    if not exist "%KURULUM_HEDEF%" mkdir "%KURULUM_HEDEF%"
    echo      Dosyalar kontrol ediliyor/guncelleniyor: %KURULUM_HEDEF%
    robocopy "%KAYNAK%" "%KURULUM_HEDEF%" /E /XO /FFT /R:2 /W:1 /NP /NFL /NDL /XD __pycache__ >> "%LOG%" 2>&1
    if errorlevel 8 goto :kopya_hata
    echo      Kopyalama / guncelleme tamam.
)

popd
if /I not "%KAYNAK%"=="%KURULUM_HEDEF%" >"%KURULUM_HEDEF%\kaynak.txt" echo %KAYNAK%
pushd "%KURULUM_HEDEF%"
if errorlevel 1 goto :klasor_hata

echo [1/6] Python araniyor...
call :bul_python
if defined PYEXE goto :python_tamam
echo      Python bulunamadi, kuruluyor. Yonetici sifresi gerekmez.
winget --version >nul 2>&1
if errorlevel 1 goto :python_indir
winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements >> "%LOG%" 2>&1
call :bul_python
if defined PYEXE goto :python_tamam
:python_indir
echo      python.org adresinden indiriliyor...
powershell -NoProfile -Command "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.12.7/python-3.12.7-amd64.exe' -OutFile '%TEMP%\python_setup.exe'" >> "%LOG%" 2>&1
if not exist "%TEMP%\python_setup.exe" goto :python_hata
"%TEMP%\python_setup.exe" /quiet InstallAllUsers=0 PrependPath=1 Include_test=0 >> "%LOG%" 2>&1
del "%TEMP%\python_setup.exe" >nul 2>&1
call :bul_python
if not defined PYEXE goto :python_hata
:python_tamam
echo      Python: %PYEXE%

echo [2/6] Gerekli kutuphaneler kontrol ediliyor...
"%PYEXE%" -c "import PySide6" >nul 2>&1
if not errorlevel 1 goto :pyside_tamam
echo      PySide6 kuruluyor, birkac dakika surebilir...
"%PYEXE%" -m pip install --user --disable-pip-version-check PySide6 >> "%LOG%" 2>&1
"%PYEXE%" -c "import PySide6" >nul 2>&1
if not errorlevel 1 goto :pyside_tamam
echo      Ilk deneme basarisiz, pip guncellenip tekrar deneniyor...
"%PYEXE%" -m pip install --user --disable-pip-version-check --upgrade pip >> "%LOG%" 2>&1
"%PYEXE%" -m pip install --user --disable-pip-version-check PySide6 >> "%LOG%" 2>&1
"%PYEXE%" -c "import PySide6" >nul 2>&1
if errorlevel 1 goto :pyside_hata
:pyside_tamam
echo      PySide6 hazir.

echo [3/6] Sunucu erisimi kontrol ediliyor...
"%PYEXE%" -c "from ihbar_takip import config; import sys; sys.exit(0 if config.varsayilan().kabul_arsiv.parent.parent.exists() else 1)" >nul 2>&1
if errorlevel 1 echo      UYARI: Sunucuya erisilemiyor. Ag baglantisini kontrol et. Program yine de acilir, baglanti gelince calisir.
if not errorlevel 1 echo      Sunucu erisimi tamam.

echo [4/6] Bu bilgisayar ANA PC mi? Ana PC, SBM sayfasindan kopyalama yapilan bilgisayardir.
set "ARG="
choice /c EH /n /m "      Ana PC mi? [E/H]: "
if errorlevel 2 goto :ana_hayir
set "ARG=ana"
:ana_hayir
set "ARG="

echo [5/6] Windows pano gecmisi, kopyalanan kisisel bilgileri saklayabilir.
choice /c EH /n /m "      Pano gecmisi kapatilsin mi (onerilir)? [E/H]: "
if errorlevel 2 goto :pano_atla
reg add "HKCU\Software\Microsoft\Clipboard" /v EnableClipboardHistory /t REG_DWORD /d 0 /f >nul 2>&1
echo      Pano gecmisi kapatildi.
:pano_atla

echo [6/6] Kisayollar olusturuluyor...
set "HEDEF=%KURULUM_HEDEF%\Baslat.bat"
powershell -NoProfile -Command "$w=New-Object -ComObject WScript.Shell; $k=$w.CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Ihbar Takip.lnk'); $k.TargetPath='%HEDEF%'; $k.Arguments='%ARG%'; $k.WorkingDirectory='%KURULUM_HEDEF%'; $k.WindowStyle=7; $k.IconLocation=$env:SystemRoot+'\System32\shell32.dll,167'; $k.Save()" >> "%LOG%" 2>&1
echo      Masaustu kisayolu olusturuldu.
choice /c EH /n /m "      Windows acilisinda program otomatik baslasin mi? [E/H]: "
if errorlevel 2 goto :bitir
powershell -NoProfile -Command "$w=New-Object -ComObject WScript.Shell; $k=$w.CreateShortcut([Environment]::GetFolderPath('Startup')+'\Ihbar Takip.lnk'); $k.TargetPath='%HEDEF%'; $k.Arguments='%ARG%'; $k.WorkingDirectory='%KURULUM_HEDEF%'; $k.WindowStyle=7; $k.Save()" >> "%LOG%" 2>&1
echo      Otomatik baslatma eklendi.

:bitir
echo.
echo  Kurulum tamam. Program aciliyor. Sonraki seferlerde masaustundeki Ihbar Takip kisayolunu kullan.
echo Kurulum tamam >> "%LOG%"
start "" "%KURULUM_HEDEF%\Baslat.bat" %ARG%
popd
exit /b 0

:programyok
echo HATA: Kurulum.bat, ihbar_takip klasorunun yanina konmali. Bulunamadi: %~dp0ihbar_takip\arayuz.py
pause
exit /b 1

:kopya_hata
echo.
echo HATA: Dosyalar %KURULUM_HEDEF% klasorune kopyalanamadi/guncellenemedi.
echo Ayrinti: %LOG%
pause
exit /b 1

:python_hata
echo.
echo HATA: Python kurulamadi. Internet baglantisini kontrol et, olmazsa python.org adresinden Python 3.12 kur.
echo Ayrinti: %LOG%
pause
exit /b 1

:pyside_hata
echo.
echo HATA: PySide6 kurulamadi. Internet baglantisini ve guvenlik duvarini kontrol et.
echo Ayrinti: %LOG%
pause
exit /b 1

:klasor_hata
echo HATA: Program klasorune girilemedi: %~dp0
pause
exit /b 1

:bul_python
set "PYEXE="
for /f "usebackq delims=" %%i in (`py -3 -c "import sys;print(sys.executable if sys.version_info>=(3,10) else '')" 2^>nul`) do set "PYEXE=%%i"
if defined PYEXE if not exist "%PYEXE%" set "PYEXE="
if defined PYEXE exit /b 0
for /f "usebackq delims=" %%i in (`python -c "import sys;print(sys.executable if sys.version_info>=(3,10) else '')" 2^>nul`) do set "PYEXE=%%i"
if defined PYEXE if not exist "%PYEXE%" set "PYEXE="
if defined PYEXE exit /b 0
for /d %%d in ("%LOCALAPPDATA%\Python\pythoncore-*") do if exist "%%d\python.exe" set "PYEXE=%%d\python.exe"
if defined PYEXE exit /b 0
for %%v in (313 312 311 310) do if exist "%LOCALAPPDATA%\Programs\Python\Python%%v\python.exe" set "PYEXE=%LOCALAPPDATA%\Programs\Python\Python%%v\python.exe"
exit /b 0