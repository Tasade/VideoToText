"""Çekirdek dönüştürme mantığı.

GUI'den bağımsızdır: tek sorumluluğu "bir medya dosyasını MP3'e çevirmek"tir.
Bu ayrım sayesinde çekirdek, arayüz olmadan test edilebilir.
"""
from __future__ import annotations

import os
import re
import stat
import subprocess
import threading
from collections import deque
from pathlib import Path
from typing import Callable, Optional

import imageio_ffmpeg  # paket içinde statik ffmpeg ikilisi taşır -> internet gerekmez

BITRATES = ("128k", "192k", "256k", "320k")

_DURATION_RE = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
_PROGRESS_RE = re.compile(r"out_time_(?:us|ms)=(\d+)")  # ikisi de mikrosaniyedir
_KEY_VALUE_RE = re.compile(r"^[A-Za-z_0-9]+=")


class ConversionError(Exception):
    """ffmpeg başarısız oldu."""


class ConversionCancelled(Exception):
    """Kullanıcı iptal etti."""


def ffmpeg_path() -> str:
    exe = imageio_ffmpeg.get_ffmpeg_exe()
    # Paketlenmiş uygulamalarda (macOS/Linux) çalıştırma izni kaybolabilir.
    if os.name != "nt" and not os.access(exe, os.X_OK):
        mode = os.stat(exe).st_mode
        os.chmod(exe, mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return exe


def unique_path(path: Path) -> Path:
    """Var olan bir dosyanın üzerine yazmamak için 'ad (1).mp3' üretir."""
    if not path.exists():
        return path
    n = 1
    while True:
        candidate = path.with_name(f"{path.stem} ({n}){path.suffix}")
        if not candidate.exists():
            return candidate
        n += 1


def _friendly_error(tail: deque) -> str:
    text = " | ".join(tail)
    if "does not contain any stream" in text or "Output file #0" in text:
        return "Bu dosyada ses akışı yok."
    if "Invalid data found" in text or "moov atom not found" in text:
        return "Dosya bozuk veya desteklenmeyen bir biçimde."
    return tail[-1] if tail else "Bilinmeyen ffmpeg hatası."


def convert(
    src: Path,
    dst: Path,
    bitrate: str = "192k",
    on_progress: Optional[Callable[[float], None]] = None,
    cancel: Optional[threading.Event] = None,
) -> None:
    """src -> dst (MP3). İlerleme 0.0–1.0 aralığında bildirilir."""
    cmd = [
        ffmpeg_path(), "-hide_banner", "-nostdin", "-y",
        "-i", str(src),
        "-vn",                      # görüntüyü at
        "-map", "0:a:0?",           # ilk ses akışı; yoksa hata mesajı temiz olsun
        "-c:a", "libmp3lame", "-b:a", bitrate,
        "-progress", "pipe:2", "-nostats",
        str(dst),
    ]
    kwargs = {}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW  # konsol penceresi açılmasın

    proc = subprocess.Popen(
        cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        text=True, encoding="utf-8", errors="replace", **kwargs,
    )
    tail: deque = deque(maxlen=8)
    duration: Optional[float] = None
    try:
        for raw in proc.stderr:
            if cancel is not None and cancel.is_set():
                proc.terminate()
                break
            line = raw.strip()
            if duration is None:
                m = _DURATION_RE.search(line)
                if m:
                    h, mi, s = m.groups()
                    duration = int(h) * 3600 + int(mi) * 60 + float(s)
            m = _PROGRESS_RE.match(line)
            if m:
                if on_progress and duration:
                    on_progress(min(int(m.group(1)) / 1_000_000 / duration, 1.0))
            elif line and not _KEY_VALUE_RE.match(line):
                tail.append(line)
        proc.wait()
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()

    if cancel is not None and cancel.is_set():
        dst.unlink(missing_ok=True)
        raise ConversionCancelled()
    if proc.returncode != 0:
        dst.unlink(missing_ok=True)
        raise ConversionError(_friendly_error(tail))
    if on_progress:
        on_progress(1.0)
