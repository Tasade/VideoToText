@echo off
REM Windows uygulaması üretir -> dist\VideoToMP3\VideoToMP3.exe  (Windows üzerinde çalıştırılmalı)
REM Model(ler) once indirilmeli:  python download_models.py small   (models\ klasoru olusur)
py -3.12 -m venv .venv || exit /b 1
call .venv\Scripts\activate || exit /b 1
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller || exit /b 1

set ADD=
if exist models set ADD=--add-data "models;models"

pyinstaller --noconfirm --clean --windowed --onedir --name VideoToMP3 ^
  --collect-all imageio_ffmpeg --collect-all faster_whisper ^
  --collect-all ctranslate2 --collect-all av --collect-all tkinterdnd2 %ADD% main.py || exit /b 1
echo.
echo Hazir: dist\VideoToMP3\VideoToMP3.exe  (klasorun tamamini dagitin / zipleyin)
