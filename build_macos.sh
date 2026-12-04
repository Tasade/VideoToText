#!/usr/bin/env bash
# macOS .app + .dmg üretir -> dist/VideoToMP3.dmg  (macOS üzerinde çalıştırılmalı)
# Model(ler) önce indirilmeli:  python download_models.py small   (models/ klasörü oluşur)
set -euo pipefail
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt pyinstaller

ADD=()
[ -d models ] && ADD=(--add-data "models:models")

pyinstaller --noconfirm --clean --windowed --name VideoToMP3 \
  --osx-bundle-identifier com.example.videotomp3 \
  --collect-all imageio_ffmpeg --collect-all faster_whisper \
  --collect-all ctranslate2 --collect-all av --collect-all tkinterdnd2 \
  ${ADD[@]+"${ADD[@]}"} main.py

# Ad-hoc imza: Apple Silicon imzasız ikilileri hiç çalıştırmaz
codesign --force --deep --sign - dist/VideoToMP3.app

rm -rf dist/dmg && mkdir -p dist/dmg
cp -R dist/VideoToMP3.app dist/dmg/
ln -s /Applications dist/dmg/Applications
hdiutil create -volname "VideoToMP3" -srcfolder dist/dmg -ov -format UDZO dist/VideoToMP3.dmg
echo "Hazır: dist/VideoToMP3.dmg"
