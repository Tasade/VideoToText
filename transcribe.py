"""Konuşma → metin çekirdeği (faster-whisper; model diskten yüklenir, internet gerekmez).

core.py gibi GUI'den bağımsızdır. faster_whisper içe aktarması bilerek tembeldir
(lazy import): kütüphane eksikse bile 'Video → MP3' sekmesi çalışmaya devam eder.
"""
from __future__ import annotations

import sys
import threading
from pathlib import Path
from typing import Callable, Optional

import paths

DEFAULT_MODEL = "small"
MODEL_SIZES = ("tiny", "base", "small", "medium")

# Arayüzde görünen ad -> Whisper dil kodu (None = otomatik algıla)
LANGUAGES = {
    "Otomatik": None,
    "Türkçe": "tr",
    "İngilizce": "en",
}


class TranscribeError(Exception):
    """Metne çevirme başarısız oldu."""


class TranscribeCancelled(Exception):
    """Kullanıcı iptal etti."""


# ---------- model dosyalarını bulma ----------
def _candidate_roots() -> list[Path]:
    """Model klasörlerinin aranacağı yerler (öncelik sırasıyla)."""
    roots: list[Path] = []
    if getattr(sys, "frozen", False):
        if hasattr(sys, "_MEIPASS"):                       # paketin içine gömülü
            roots.append(Path(sys._MEIPASS) / "models")
        exe = Path(sys.executable).resolve()
        roots.append(exe.parent / "models")                # .exe'nin yanında
        if len(exe.parents) > 3 and exe.parents[2].suffix == ".app":
            roots.append(exe.parents[3] / "models")        # macOS: .app'in yanında
    else:
        roots.append(Path(__file__).resolve().parent / "models")
    roots.append(paths.user_models_dir())                  # otomatik indirilenler
    return roots


def download_target() -> Path:
    """Otomatik indirmenin yazacağı klasör: geliştirmede proje/models, pakette kullanıcı klasörü."""
    return paths.user_models_dir() if paths.is_frozen() else paths.project_dir() / "models"


def available_models() -> dict[str, Path]:
    """models/<ad>/model.bin içeren klasörleri bulur: {ad: yol}."""
    found: dict[str, Path] = {}
    for root in _candidate_roots():
        if root.is_dir():
            for d in sorted(root.iterdir()):
                if (d / "model.bin").is_file() and d.name not in found:
                    found[d.name] = d
    return found


# ---------- model önbelleği ----------
_lock = threading.Lock()
_cache: dict[str, object] = {}


def _patch_pyav_open() -> None:
    """Eski PyAV (av) sürümlerinde av.open(..., metadata_errors='ignore') çağrısının
    TypeError vermesini koşulsuz olarak engeller."""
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


def _load_model(model_dir: Path):
    _patch_pyav_open()
    key = str(model_dir)
    with _lock:
        if key not in _cache:
            try:
                from faster_whisper import WhisperModel
            except ImportError as e:
                raise TranscribeError(
                    f"faster-whisper kullanılamıyor: {e}") from e
            _cache.clear()  # RAM için aynı anda tek model tut
            try:
                # int8: CPU'da hız/bellek için en iyi denge; kalite kaybı çok küçük
                _cache[key] = WhisperModel(key, device="cpu", compute_type="int8")
            except Exception as e:
                raise TranscribeError(f"Model yüklenemedi: {e}") from e
        return _cache[key]


def _fmt(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def _fmt_srt(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def format_srt(segments_data: list[tuple[float, float, str]]) -> str:
    blocks = []
    for idx, (start, end, text) in enumerate(segments_data, start=1):
        blocks.append(f"{idx}\n{_fmt_srt(start)} --> {_fmt_srt(end)}\n{text}")
    return "\n\n".join(blocks)


def transcribe(
    audio: Path,
    model_dir: Path,
    language: Optional[str] = None,
    timestamps: bool = False,
    on_status: Optional[Callable[[str], None]] = None,
    on_progress: Optional[Callable[[float], None]] = None,
    on_text: Optional[Callable[[str], None]] = None,
    on_segment: Optional[Callable[[float, float, str], None]] = None,
    cancel: Optional[threading.Event] = None,
) -> str:
    """Ses dosyasını metne çevirir. Parça parça (segment) üretildiği için
    metin ve ilerleme canlı olarak bildirilir."""
    _patch_pyav_open()
    if on_status:
        on_status("Model yükleniyor…")
    model = _load_model(model_dir)
    if cancel is not None and cancel.is_set():
        raise TranscribeCancelled()

    try:
        # vad_filter: sessiz bölümleri atar -> Whisper'ın sessizlikte uydurma
        # metin üretmesi (hallucination) azalır.
        segments, info = model.transcribe(
            str(audio), language=language, beam_size=5, vad_filter=True)
        if on_status:
            on_status(f"Çevriliyor… (algılanan dil: {info.language})")

        lines: list[str] = []
        for seg in segments:  # jeneratör: asıl iş burada, yinelendikçe yapılır
            if cancel is not None and cancel.is_set():
                raise TranscribeCancelled()
            text = seg.text.strip()
            if not text:
                continue
            line = f"[{_fmt(seg.start)}] {text}" if timestamps else text
            lines.append(line)
            if on_segment:
                on_segment(seg.start, seg.end, text)
            if on_text:
                on_text(line)
            if on_progress and info.duration:
                on_progress(min(seg.end / info.duration, 1.0))
    except TranscribeCancelled:
        raise
    except Exception as e:
        raise TranscribeError(f"Ses okunamadı veya çevrilemedi: {e}") from e

    if on_progress:
        on_progress(1.0)
    return "\n".join(lines)
