@echo off
REM Windows KURULUM DOSYASI uretir -> dist\installer\VideoToMP3-Setup.exe  (Windows'ta calistirin)
REM Gereken: Python 3.12 ve Inno Setup 6 (https://jrsoftware.org/isdl.php)
REM Model gomulu istiyorsaniz once:  python download_models.py small
call build_windows.bat || exit /b 1
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
  echo Inno Setup 6 bulunamadi. Kurun: https://jrsoftware.org/isdl.php
  exit /b 1
)
"%ISCC%" installer\VideoToMP3.iss || exit /b 1
echo.
echo Hazir: dist\installer\VideoToMP3-Setup.exe
