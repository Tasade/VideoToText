"""'MP3 → Metin' sekmesi. Yapı, 'Video → MP3' sekmesiyle aynı:
iş parçacığı + kuyruk (queue) + ana iş parçacığında yoklama (after)."""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import bootstrap
import theme
import transcribe as tr

try:
    from tkinterdnd2 import DND_FILES
    HAS_DND = True
except ImportError:
    HAS_DND = False


def _parse_drop_files(data: str) -> list[Path]:
    """tkinterdnd2 tarafından döndürülen dosya yolu stringini ayrıştırır."""
    paths: list[Path] = []
    buf = ""
    in_braces = False
    for ch in data:
        if ch == "{":
            in_braces = True
            buf = ""
        elif ch == "}":
            in_braces = False
            if buf:
                paths.append(Path(buf))
                buf = ""
        elif ch == " " and not in_braces:
            if buf:
                paths.append(Path(buf))
                buf = ""
        else:
            buf += ch
    if buf:
        paths.append(Path(buf))
    return paths


class TranscribeTab(ttk.Frame):
    def __init__(self, master) -> None:
        super().__init__(master)
        self._audio: Path | None = None
        self._models: dict[str, Path] = {}
        self._segments: list[tuple[float, float, str]] = []
        self._events: queue.Queue = queue.Queue()
        self._cancel = threading.Event()
        self._worker: threading.Thread | None = None
        self._locked: list[tk.Widget] = []
        self._setup_running = False
        self._setup_error: str | None = None

        self._file_var = tk.StringVar(
            value="Dosya seçilmedi (MP3/ses dosyasını buraya sürükleyip bırakabilirsiniz)"
            if HAS_DND else "Dosya seçilmedi"
        )
        self._model_var = tk.StringVar(value=tr.DEFAULT_MODEL)
        self._lang_var = tk.StringVar(value="Otomatik")
        self._ts_var = tk.BooleanVar(value=False)
        self._status = tk.StringVar(value="Hazır.")

        self._build_ui()
        self._scan_models()
        self.after(100, self._poll_events)
        if not self._models:
            self._start_setup(tr.DEFAULT_MODEL)

    # ---------- arayüz ----------
    def _build_ui(self) -> None:
        pad = {"padx": 10, "pady": 5}

        top = ttk.LabelFrame(self, text="Ses Dosyası")
        top.pack(fill="x", **pad)
        inner_top = ttk.Frame(top, style="Card.TFrame")
        inner_top.pack(fill="x", padx=10, pady=10)
        b = ttk.Button(inner_top, text="MP3 / Ses Seç…", command=self._choose_audio)
        b.pack(side="left")
        lbl_file = ttk.Label(inner_top, textvariable=self._file_var, style="Card.TLabel")
        lbl_file.pack(side="left", padx=12, fill="x", expand=True)
        self._locked.append(b)

        opts = ttk.LabelFrame(self, text="Ayarlar")
        opts.pack(fill="x", **pad)
        ttk.Label(opts, text="Model:", style="Card.TLabel").grid(row=0, column=0, sticky="w", padx=10, pady=8)
        self._cb_model = ttk.Combobox(
            opts,
            textvariable=self._model_var,
            values=list(tr.MODEL_SIZES),
            state="readonly",
            width=14,
        )
        self._cb_model.grid(row=0, column=1, sticky="w", pady=8)
        b2 = ttk.Button(opts, text="Yenile", command=self._on_refresh)
        b2.grid(row=0, column=2, padx=8, pady=8)
        ttk.Label(opts, text="Dil:", style="Card.TLabel").grid(row=0, column=3, sticky="w", padx=(20, 6), pady=8)
        cb_lang = ttk.Combobox(
            opts,
            textvariable=self._lang_var,
            state="readonly",
            values=list(tr.LANGUAGES),
            width=16,
        )
        cb_lang.grid(row=0, column=4, sticky="w", padx=(0, 10), pady=8)
        ck = ttk.Checkbutton(opts, text="Ekranda zaman damgası göster", variable=self._ts_var)
        ck.grid(row=1, column=0, columnspan=4, sticky="w", padx=10, pady=(0, 10))
        self._locked += [self._cb_model, b2, cb_lang, ck]

        self._bar = ttk.Progressbar(self, maximum=1.0)
        self._bar.pack(fill="x", **pad)

        btns = ttk.Frame(self)
        btns.pack(fill="x", **pad)
        self._btn_start = ttk.Button(btns, text="Metne Çevir", style="Primary.TButton", command=self._start)
        self._btn_start.pack(side="left")
        self._btn_cancel = ttk.Button(btns, text="İptal", style="Danger.TButton", command=self._cancel.set,
                                      state="disabled")
        self._btn_cancel.pack(side="left", padx=8)
        self._btn_save = ttk.Button(btns, text="Dışa Aktar (TXT / SRT)…", command=self._save)
        self._btn_save.pack(side="left")
        ttk.Label(btns, textvariable=self._status, style="Muted.TLabel").pack(side="left", padx=12)

        box = ttk.Frame(self)
        box.pack(fill="both", expand=True, **pad)
        self._text = tk.Text(box, wrap="word", height=10, undo=True)
        theme.style_text_widget(self._text)
        sb = ttk.Scrollbar(box, orient="vertical", command=self._text.yview)
        self._text.configure(yscrollcommand=sb.set)
        self._text.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        # Sürükle-Bırak kaydı
        if HAS_DND:
            for widget in (self, top, inner_top, lbl_file, self._text):
                try:
                    widget.drop_target_register(DND_FILES)
                    widget.dnd_bind("<<Drop>>", self._on_drop)
                except Exception:
                    pass

    def _on_drop(self, event) -> None:
        if self._setup_running or (self._worker and self._worker.is_alive()):
            return
        dropped = _parse_drop_files(event.data)
        for p in dropped:
            if p.is_file():
                self._set_audio(p)
                break

    def _set_audio(self, p: Path) -> None:
        self._audio = p
        self._file_var.set(p.name)
        self._status.set(f"Seçildi: {p.name}")

    # ---------- model / dosya seçimi ----------
    def _scan_models(self) -> None:
        self._models = tr.available_models()
        all_names = list(tr.MODEL_SIZES)
        for extra in self._models:
            if extra not in all_names:
                all_names.append(extra)
        self._cb_model.configure(values=all_names)
        if self._model_var.get() not in all_names:
            self._model_var.set("small" if "small" in self._models else all_names[0])
        if self._models:
            installed_str = ", ".join(self._models.keys())
            self._status.set(f"Hazır (Yerel modeller: {installed_str}).")
        else:
            self._status.set("Yerel model bulunamadı.")

    def _on_refresh(self) -> None:
        self._scan_models()
        selected = self._model_var.get() or tr.DEFAULT_MODEL
        if selected not in self._models:
            self._start_setup(selected)

    # ---------- otomatik model kurulumu ----------
    def _start_setup(self, model_size: str, auto_start_after: bool = False) -> None:
        if self._setup_running:
            return
        self._setup_running = True
        self._set_locked(True)
        self._btn_cancel.configure(state="disabled")
        self._bar.configure(mode="indeterminate")
        self._bar.start(15)
        self._status.set(f"'{model_size}' modeli hazırlanıyor…")
        threading.Thread(
            target=self._setup_run,
            args=(model_size, auto_start_after),
            daemon=True,
        ).start()

    def _setup_run(self, model_size: str, auto_start_after: bool) -> None:
        try:
            bootstrap.ensure_model(
                model_size,
                on_status=lambda s: self._events.put(("status", s)),
                force_size=True,
            )
            self._events.put(("setup_done", None, auto_start_after))
        except Exception as e:  # noqa: BLE001
            self._events.put(("setup_done", str(e), False))

    def _choose_audio(self) -> None:
        p = filedialog.askopenfilename(
            title="Ses dosyasını seçin",
            filetypes=[
                ("MP3 ve Ses dosyaları", "*.mp3 *.wav *.m4a *.flac *.ogg *.aac"),
                ("Tüm dosyalar", "*.*"),
            ],
        )
        if p:
            self._set_audio(Path(p))

    # ---------- çalıştırma ----------
    def _set_locked(self, locked: bool) -> None:
        for w in self._locked:
            w.configure(
                state="disabled"
                if locked
                else ("readonly" if isinstance(w, ttk.Combobox) else "normal")
            )
        self._btn_start.configure(state="disabled" if locked else "normal")
        self._btn_save.configure(state="disabled" if locked else "normal")
        self._btn_cancel.configure(state="normal" if locked else "disabled")

    def _start(self) -> None:
        if self._audio is None:
            messagebox.showinfo("Bilgi", "Önce bir MP3 veya ses dosyası seçin ya da sürükleyip bırakın.")
            return
        selected_size = self._model_var.get() or tr.DEFAULT_MODEL
        model_dir = self._models.get(selected_size)
        if model_dir is None:
            # Seçilen model yerelde yoksa indirip ardından transkripsiyonu başlat
            self._start_setup(selected_size, auto_start_after=True)
            return
        self._begin_transcribe(model_dir)

    def _begin_transcribe(self, model_dir: Path) -> None:
        self._text.delete("1.0", "end")
        self._segments.clear()
        self._cancel.clear()
        self._bar.configure(mode="indeterminate")
        self._bar.start(15)
        self._set_locked(True)
        self._worker = threading.Thread(
            target=self._run,
            args=(
                self._audio,
                model_dir,
                tr.LANGUAGES[self._lang_var.get()],
                self._ts_var.get(),
            ),
            daemon=True,
        )
        self._worker.start()

    def _run(self, audio, model_dir, lang, ts) -> None:
        put = self._events.put
        try:
            text = tr.transcribe(
                audio,
                model_dir,
                lang,
                ts,
                on_status=lambda s: put(("status", s)),
                on_progress=lambda f: put(("prog", f)),
                on_text=lambda t: put(("text", t)),
                on_segment=lambda st, en, tx: put(("seg", st, en, tx)),
                cancel=self._cancel,
            )
            put(("done", text))
        except tr.TranscribeCancelled:
            put(("cancelled",))
        except tr.TranscribeError as e:
            put(("error", str(e)))
        except Exception as e:
            put(("error", f"Beklenmeyen hata: {e}"))

    def _stop_indeterminate(self) -> None:
        if str(self._bar.cget("mode")) == "indeterminate":
            self._bar.stop()
            self._bar.configure(mode="determinate")
            self._bar["value"] = 0

    def _poll_events(self) -> None:
        try:
            while True:
                ev = self._events.get_nowait()
                kind = ev[0]
                if kind == "status":
                    self._status.set(ev[1])
                elif kind == "prog":
                    self._stop_indeterminate()
                    self._bar["value"] = ev[1]
                elif kind == "seg":
                    self._segments.append((ev[1], ev[2], ev[3]))
                elif kind == "text":
                    self._text.insert("end", ev[1] + "\n")
                    self._text.see("end")
                elif kind == "done":
                    self._stop_indeterminate()
                    self._bar["value"] = 1.0
                    self._set_locked(False)
                    self._status.set("Bitti." if ev[1] else "Bitti — konuşma bulunamadı.")
                elif kind == "setup_done":
                    self._setup_running = False
                    self._setup_error = ev[1]
                    auto_start = ev[2]
                    self._stop_indeterminate()
                    self._set_locked(False)
                    self._scan_models()
                    if ev[1]:
                        self._status.set("Model indirilemedi — internet bağlantısını kontrol edin.")
                        messagebox.showerror(
                            "Model İndirme Hatası",
                            f"Model indirilemedi (çevrimdışı modda yalnızca yerel modeller kullanılabilir):\n\n{ev[1]}",
                        )
                    elif auto_start and self._audio is not None:
                        model_dir = self._models.get(self._model_var.get())
                        if model_dir:
                            self._begin_transcribe(model_dir)
                elif kind == "cancelled":
                    self._stop_indeterminate()
                    self._set_locked(False)
                    self._status.set("İptal edildi.")
                elif kind == "error":
                    self._stop_indeterminate()
                    self._set_locked(False)
                    self._status.set("Hata.")
                    messagebox.showerror("Hata", ev[1])
        except queue.Empty:
            pass
        self.after(100, self._poll_events)

    # ---------- kaydet / kapat ----------
    def _save(self) -> None:
        content = self._text.get("1.0", "end-1c")
        if not content.strip() and not self._segments:
            messagebox.showinfo("Bilgi", "Kaydedilecek metin yok.")
            return
        initial = (self._audio.stem + ".txt") if self._audio else "metin.txt"
        path = filedialog.asksaveasfilename(
            title="Dışa Aktar",
            defaultextension=".txt",
            initialfile=initial,
            initialdir=str(self._audio.parent) if self._audio else None,
            filetypes=[
                ("Metin dosyası (*.txt)", "*.txt"),
                ("Altyazı dosyası (*.srt)", "*.srt"),
            ],
        )
        if path:
            out_path = Path(path)
            if out_path.suffix.lower() == ".srt":
                if self._segments:
                    srt_text = tr.format_srt(self._segments)
                else:
                    srt_text = f"1\n00:00:00,000 --> 00:00:05,000\n{content.strip()}"
                out_path.write_text(srt_text, encoding="utf-8")
            else:
                out_path.write_text(content, encoding="utf-8")
            self._status.set(f"Kaydedildi: {out_path.name}")

    def shutdown(self) -> None:
        self._cancel.set()
        if self._worker and self._worker.is_alive():
            self._worker.join(timeout=3)
