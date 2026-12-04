"""İlk açılış hazırlığı: eksik kütüphaneleri kurar, Whisper modelini indirir.

Her adım İDEMPOTENT: her şey zaten varsa hiçbir şey yapılmaz.
Paketlenmiş (PyInstaller) sürümde pip yoktur; kütüphaneler pakete gömülüdür,
bu yüzden orada kütüphane kurulumu atlanır, yalnızca model indirilebilir.
"""
from __future__ import annotations

import importlib
import os
import subprocess
import sys
import threading
from typing import Callable, Optional

import paths

# Python modül adı -> pip paket belirteci
REQUIRED = {
    "imageio_ffmpeg": "imageio-ffmpeg>=0.5.1",
    "faster_whisper": "faster-whisper>=1.1.0",
    "av": "av>=12.0.0",
    "tkinterdnd2": "tkinterdnd2>=0.4.2",
}


# ---------- kütüphaneler ----------
def add_user_libs_to_path() -> None:
    d = paths.libs_dir()
    if d.is_dir() and str(d) not in sys.path:
        sys.path.append(str(d))
    importlib.invalidate_caches()


def check_import(module: str) -> Optional[str]:
    """Modül gerçekten içe aktarılabiliyor mu? Sadece 'dosya var mı' değil,
    DLL/sürüm uyumsuzluğu gibi bozuk kurulumları da yakalar. Sorun yoksa None."""
    try:
        mod = importlib.import_module(module)
        if module == "av":
            ver = getattr(mod, "__version__", "0.0.0")
            major = int(str(ver).split(".")[0])
            if major < 12:
                return f"PyAV (av) sürümü eski ({ver} < 12.0.0)"
        return None
    except Exception as e:  # noqa: BLE001 - her türlü içe aktarma hatası bilgidir
        return f"{type(e).__name__}: {e}"


def broken_packages() -> dict[str, str]:
    """{modül: hata} — eksik veya bozuk olanlar."""
    out = {}
    for module in REQUIRED:
        err = check_import(module)
        if err:
            out[module] = err
    return out


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = subprocess.CREATE_NO_WINDOW
    return subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", **kw)


def install_packages(specs: list[str]) -> Optional[str]:
    """pip ile kurar. Başarılıysa None, değilse hata özeti döner.

    1) Normal kurulum (venv/conda'da sorunsuz).
    2) Olmazsa kullanıcı klasörüne --target kurulumu: 'externally-managed-environment'
       (Homebrew/Debian Python) ve yazma izni sorunlarını aşar.
    """
    base = [sys.executable, "-m", "pip", "install", "--upgrade",
            "--disable-pip-version-check", "--no-input"]
    attempts = [base + specs,
                base + ["--target", str(paths.libs_dir())] + specs]
    last_error = "pip çalıştırılamadı."
    for cmd in attempts:
        r = _run(cmd)
        if r.returncode != 0 and "No module named pip" in (r.stderr or ""):
            _run([sys.executable, "-m", "ensurepip", "--upgrade"])
            r = _run(cmd)
        if r.returncode == 0:
            add_user_libs_to_path()
            return None
        lines = (r.stderr or r.stdout or "").strip().splitlines()
        last_error = lines[-1] if lines else last_error
    return last_error


def run_with_splash(specs: list[str]) -> Optional[str]:
    """Kurulum sürerken küçük bir pencere gösterir (donmuş gibi görünmesin)."""
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("İlk kurulum")
    root.geometry("440x130")
    root.resizable(False, False)
    root.protocol("WM_DELETE_WINDOW", lambda: None)  # kurulum bitmeden kapatılmasın
    ttk.Label(root, wraplength=400, justify="center",
              text="Gerekli kütüphaneler kuruluyor…\n"
                   "(Yalnızca ilk açılışta, internet gerekir; birkaç dakika sürebilir.)"
              ).pack(pady=(18, 10))
    bar = ttk.Progressbar(root, mode="indeterminate", length=380)
    bar.pack()
    bar.start(15)

    result: dict[str, Optional[str]] = {}
    worker = threading.Thread(
        target=lambda: result.update(err=install_packages(specs)), daemon=True)
    worker.start()

    def poll() -> None:
        if worker.is_alive():
            root.after(200, poll)
        else:
            root.destroy()

    root.after(200, poll)
    root.mainloop()
    return result.get("err")


def prepare() -> dict[str, str]:
    """Açılışta çağrılır. Hâlâ sorunlu kalan {modül: hata} döner (boşsa her şey tamam)."""
    if paths.is_frozen():
        return {}
    add_user_libs_to_path()
    errors = broken_packages()
    if errors:
        run_with_splash([REQUIRED[m] for m in errors])
        errors = broken_packages()
    return errors


def fatal(message: str) -> None:
    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    root.withdraw()
    messagebox.showerror("Başlatılamadı", message)
    root.destroy()


# ---------- model ----------
def ensure_model(size: str, on_status: Optional[Callable[[str], None]] = None, force_size: bool = False) -> None:
    """Model yoksa indirir (download_models.py ile aynı kod). Varsa hiçbir şey yapmaz."""
    import transcribe as tr

    avail = tr.available_models()
    if force_size:
        if size in avail:
            return
    elif avail:
        return
    err = check_import("faster_whisper")
    if err:
        raise RuntimeError(f"faster-whisper kullanılamıyor ({err}).")
    import download_models

    if on_status:
        on_status(f"İlk kurulum: '{size}' modeli indiriliyor (yalnızca bir kez, internet gerekir)…")
    download_models.download(size, tr.download_target(), on_status)
