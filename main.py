import multiprocessing
import os
import sys


def _fix_streams() -> None:
    # --windowed paketlerde stdout/stderr None olabilir; bazı kütüphaneler yazmaya çalışınca çöker.
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))


def patch_pyav() -> None:
    """Eski PyAV (av) sürümlerinde metadata_errors argümanı bulunmadığı için
    imza kontrolü yapmadan av.open sarmalayıcısı (wrapper) uygular."""
    try:
        import av
        if not getattr(av.open, "_is_patched_compat", False):
            _orig_open = av.open

            def _compat_open(*args, **kwargs):
                try:
                    return _orig_open(*args, **kwargs)
                except TypeError as e:
                    if "metadata_errors" in str(e):
                        kwargs.pop("metadata_errors", None)
                        return _orig_open(*args, **kwargs)
                    raise

            _compat_open._is_patched_compat = True  # type: ignore[attr-defined]
            av.open = _compat_open
    except Exception:
        pass

    try:
        import faster_whisper.audio as fw_audio
        if hasattr(fw_audio, "av") and not getattr(fw_audio.av.open, "_is_patched_compat", False):
            import av
            fw_audio.av.open = av.open
    except Exception:
        pass


def main() -> None:
    _fix_streams()
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")

    import bootstrap
    errors = bootstrap.prepare()  # eksik veya eski kütüphane varsa kurar/günceller
    patch_pyav()
    if "imageio_ffmpeg" in errors:  # bu olmadan 'Video → MP3' hiç çalışmaz
        bootstrap.fatal("ffmpeg bileşeni (imageio-ffmpeg) kurulamadı.\n\n"
                        f"{errors['imageio_ffmpeg']}\n\n"
                        "İnternet bağlantınızı kontrol edip yeniden açın.")
        return

    from gui import App
    App().mainloop()


if __name__ == "__main__":
    multiprocessing.freeze_support()  # PyInstaller ile paketlenince güvenli
    main()
