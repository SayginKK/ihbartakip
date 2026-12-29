@echo off
setlocal EnableExtensions
set "PYTHONDONTWRITEBYTECODE=1"
pushd "%~dp0"
if errorlevel 1 goto :klasor_hata
set "ARG="
if /i "%~1"=="ana" set "ARG=--ana"
call :bul_python
if not defined PYEXE goto :kurulum
"%PYEXE%" -c "import PySide6" >nul 2>&1
if errorlevel 1 goto :kurulum
(
  "%PYEXE%" -m ihbar_takip.guncelle
  if errorlevel 10 (
    "%~f0" %*
    exit /b
  )
)
set "PYW=%PYEXE:python.exe=pythonw.exe%"
if not exist "%PYW%" set "PYW=%PYEXE%"
if "%~d0"=="\\" goto :bekle
start "" "%PYW%" -m ihbar_takip.arayuz %ARG%
exit /b 0

:bekle
rem Program sunucu (ag) klasorundeyse pencere acik kaldigi surece bu pencere de acik kalir (kapatma).
start "" /wait "%PYW%" -m ihbar_takip.arayuz %ARG%
popd
exit /b 0

:kurulum
echo Gerekli bilesenler eksik, kurulum baslatiliyor...
call "%~dp0Kurulum.bat"
exit /b 0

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
