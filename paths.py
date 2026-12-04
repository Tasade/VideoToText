"""Dosya yolları: tek yerde, GUI ve ağdan bağımsız."""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "VideoToMP3"


def is_frozen() -> bool:
    return getattr(sys, "frozen", False)


def project_dir() -> Path:
    return Path(__file__).resolve().parent


def user_data_dir() -> Path:
    """Kullanıcının yazabildiği, işletim sistemine uygun uygulama klasörü."""
    home = Path.home()
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", home / "AppData" / "Local"))
    elif sys.platform == "darwin":
        base = home / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", home / ".local" / "share"))
    return base / APP_NAME


def libs_dir() -> Path:
    """pip'in --target ile kurduğu kütüphaneler (Python sürümüne özel: ABI uyumu için)."""
    return user_data_dir() / "libs" / f"py{sys.version_info.major}{sys.version_info.minor}"


def user_models_dir() -> Path:
    return user_data_dir() / "models"
