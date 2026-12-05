"""Whisper modellerini BİR KEZ (internet varken) indirir.

Komut satırı:  python download_models.py small
               python download_models.py base small
Uygulama da açılışta model yoksa download() fonksiyonunu kendisi çağırır.

Boyut/kalite: tiny (~75 MB) < base (~145 MB) < small (~480 MB) < medium (~1.5 GB).
Türkçe için en az 'small' önerilir; 'base' ve altı Türkçede belirgin hata yapar.
"""

import sys
sys.stdout.reconfigure(encoding="utf-8")
from __future__ import annotations

import sys
import threading
from pathlib import Path
from typing import Callable, Optional


def _dir_mb(path: Path) -> int:
    total = 0
    for f in path.rglob("*"):
        try:
            if f.is_file():
                total += f.stat().st_size
        except OSError:
            pass
    return total // (1024 * 1024)


def download(size: str, root: Path, on_status: Optional[Callable[[str], None]] = None) -> Path:
    """root/<size> klasörüne indirir. İndirme ayrı thread'de koşar; bu arada klasör
    boyutu izlenerek ilerleme bildirilir (huggingface_hub bayt sayısı vermiyor)."""
    from faster_whisper.utils import download_model  # tembel içe aktarma

    out = Path(root) / size
    out.mkdir(parents=True, exist_ok=True)
    errors: list[Exception] = []

    def work() -> None:
        try:
            download_model(size, output_dir=str(out))
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    t = threading.Thread(target=work, daemon=True)
    t.start()
    while t.is_alive():
        t.join(0.5)
        if on_status:
            on_status(f"Model indiriliyor: {size} … {_dir_mb(out)} MB")
    if errors:
        first_line = (str(errors[0]).strip().splitlines() or [""])[0]
        raise RuntimeError(f"Model indirilemedi: {type(errors[0]).__name__}: {first_line}\n"
                           "İnternet bağlantısını kontrol edip tekrar deneyin.")
    if not (out / "model.bin").is_file():
        raise RuntimeError("Model dosyaları eksik indi; yeniden deneyin.")
    return out


def main() -> None:
    root = Path(__file__).resolve().parent / "models"
    for size in (sys.argv[1:] or ["small"]):
        print(f"İndiriliyor: {size} -> {root / size}")
        download(size, root, on_status=lambda s: print("\r" + s, end="", flush=True))
        print()
    print("Tamam. Uygulamayı açıp 'MP3 → Metin' sekmesinde 'Yenile'ye basın.")


if __name__ == "__main__":
    main()
