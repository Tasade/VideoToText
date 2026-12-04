"""Tkinter arayüzü. Dönüştürme ayrı bir iş parçacığında (thread) çalışır;
arayüzle iletişim bir kuyruk (queue) üzerinden olur, çünkü Tk widget'larına
yalnızca ana iş parçacığından dokunulabilir."""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import core
import theme
from gui_transcribe import TranscribeTab


class ConverterTab(ttk.Frame):
    """'Video → MP3' sekmesi (önceki sürümdeki App sınıfının içeriği, değiştirilmeden)."""

    def __init__(self, master) -> None:
        super().__init__(master)

        self._files: dict[str, Path] = {}          # tree iid -> dosya yolu
        self._events: queue.Queue = queue.Queue()  # worker -> arayüz
        self._cancel = threading.Event()
        self._worker: threading.Thread | None = None
        self._locked: list[tk.Widget] = []

        self._outdir = tk.StringVar(value="")
        self._bitrate = tk.StringVar(value="192k")
        self._status = tk.StringVar(value="Hazır. Dosya ekleyerek başlayın.")

        self._build_ui()
        self.after(100, self._poll_events)

    # ---------- arayüz ----------
    def _build_ui(self) -> None:
        pad = {"padx": 10, "pady": 5}

        top = ttk.Frame(self)
        top.pack(fill="x", **pad)
        for text, cmd in (("Dosya Ekle…", self._add_files),
                          ("Seçileni Kaldır", self._remove_selected),
                          ("Listeyi Temizle", self._clear)):
            b = ttk.Button(top, text=text, command=cmd)
            b.pack(side="left", padx=(0, 6))
            self._locked.append(b)

        mid = ttk.Frame(self)
        mid.pack(fill="both", expand=True, **pad)
        self._tree = ttk.Treeview(mid, columns=("name", "status"), show="headings",
                                  selectmode="extended")
        self._tree.heading("name", text="Dosya")
        self._tree.heading("status", text="Durum")
        self._tree.column("name", width=440)
        self._tree.column("status", width=180)
        sb = ttk.Scrollbar(mid, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=sb.set)
        self._tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        opts = ttk.LabelFrame(self, text="Ayarlar")
        opts.pack(fill="x", **pad)
        ttk.Label(opts, text="Çıktı klasörü:", style="Card.TLabel").grid(row=0, column=0, sticky="w", padx=10, pady=8)
        ttk.Label(opts, textvariable=self._outdir, width=38, style="CardMuted.TLabel").grid(row=0, column=1, sticky="w")
        b1 = ttk.Button(opts, text="Seç…", command=self._choose_outdir)
        b1.grid(row=0, column=2, padx=4, pady=4)
        b2 = ttk.Button(opts, text="Kaynakla aynı", command=lambda: self._outdir.set(""))
        b2.grid(row=0, column=3, padx=(4, 10), pady=4)
        ttk.Label(opts, text="Kalite (bit hızı):", style="Card.TLabel").grid(row=1, column=0, sticky="w", padx=10, pady=(4, 10))
        cb = ttk.Combobox(opts, textvariable=self._bitrate, values=core.BITRATES,
                          state="readonly", width=8)
        cb.grid(row=1, column=1, sticky="w")
        self._locked += [b1, b2, cb]

        prog = ttk.Frame(self)
        prog.pack(fill="x", **pad)
        ttk.Label(prog, text="Geçerli dosya").pack(anchor="w")
        self._bar_file = ttk.Progressbar(prog, maximum=1.0)
        self._bar_file.pack(fill="x", pady=(0, 6))
        ttk.Label(prog, text="Toplam").pack(anchor="w")
        self._bar_all = ttk.Progressbar(prog, maximum=1.0)
        self._bar_all.pack(fill="x")

        bottom = ttk.Frame(self)
        bottom.pack(fill="x", **pad)
        self._btn_start = ttk.Button(bottom, text="Dönüştür", style="Primary.TButton", command=self._start)
        self._btn_start.pack(side="left")
        self._btn_cancel = ttk.Button(bottom, text="İptal", style="Danger.TButton", command=self._cancel.set,
                                      state="disabled")
        self._btn_cancel.pack(side="left", padx=8)
        ttk.Label(bottom, textvariable=self._status, style="Muted.TLabel").pack(side="left", padx=12)

    # ---------- liste işlemleri ----------
    def _add_files(self) -> None:
        # "Her uzantı": filtre koymuyoruz; formatı tanıyıp tanımadığına ffmpeg karar verir.
        paths = filedialog.askopenfilenames(title="Video dosyalarını seçin",
                                            filetypes=[("Tüm dosyalar", "*.*")])
        existing = set(self._files.values())
        for p in map(Path, paths):
            if p not in existing:
                iid = self._tree.insert("", "end", values=(p.name, "Bekliyor"))
                self._files[iid] = p
        self._status.set(f"{len(self._files)} dosya listede.")

    def _remove_selected(self) -> None:
        for iid in self._tree.selection():
            self._tree.delete(iid)
            self._files.pop(iid, None)

    def _clear(self) -> None:
        self._tree.delete(*self._tree.get_children())
        self._files.clear()
        self._status.set("Liste temizlendi.")

    def _choose_outdir(self) -> None:
        d = filedialog.askdirectory(title="Çıktı klasörü")
        if d:
            self._outdir.set(d)

    # ---------- dönüştürme ----------
    def _set_locked(self, locked: bool) -> None:
        for w in self._locked + [self._btn_start]:
            w.configure(state="disabled" if locked else ("readonly" if isinstance(w, ttk.Combobox) else "normal"))
        self._btn_cancel.configure(state="normal" if locked else "disabled")

    def _start(self) -> None:
        if not self._files:
            messagebox.showinfo("Bilgi", "Önce en az bir dosya ekleyin.")
            return
        outdir = Path(self._outdir.get()) if self._outdir.get() else None
        jobs = list(self._files.items())
        for iid, _ in jobs:
            self._tree.set(iid, "status", "Bekliyor")
        self._cancel.clear()
        self._bar_all["value"] = 0
        self._bar_file["value"] = 0
        self._set_locked(True)
        self._worker = threading.Thread(
            target=self._run, args=(jobs, outdir, self._bitrate.get()), daemon=True)
        self._worker.start()

    def _run(self, jobs, outdir, bitrate) -> None:  # worker thread
        ok = bad = 0
        total = len(jobs)
        for i, (iid, src) in enumerate(jobs):
            if self._cancel.is_set():
                break
            self._events.put(("start", iid, i, total))
            dst = core.unique_path((outdir or src.parent) / f"{src.stem}.mp3")
            try:
                core.convert(src, dst, bitrate,
                             on_progress=lambda f: self._events.put(("prog", f, i, total)),
                             cancel=self._cancel)
                ok += 1
                self._events.put(("done", iid, "✔ Tamamlandı", i, total))
            except core.ConversionCancelled:
                self._events.put(("done", iid, "İptal edildi", i, total))
            except core.ConversionError as e:
                bad += 1
                self._events.put(("done", iid, f"✘ {e}", i, total))
            except OSError as e:
                bad += 1
                self._events.put(("done", iid, f"✘ {e.strerror or e}", i, total))
        self._events.put(("end", ok, bad))

    def _poll_events(self) -> None:  # ana iş parçacığı
        try:
            while True:
                ev = self._events.get_nowait()
                kind = ev[0]
                if kind == "start":
                    _, iid, i, total = ev
                    self._tree.set(iid, "status", "Dönüştürülüyor…")
                    self._bar_file["value"] = 0
                    self._status.set(f"{i + 1}/{total} işleniyor…")
                elif kind == "prog":
                    _, frac, i, total = ev
                    self._bar_file["value"] = frac
                    self._bar_all["value"] = (i + frac) / total
                elif kind == "done":
                    _, iid, text, i, total = ev
                    self._tree.set(iid, "status", text)
                    self._bar_all["value"] = (i + 1) / total
                elif kind == "end":
                    _, ok, bad = ev
                    self._set_locked(False)
                    self._status.set("İptal edildi." if self._cancel.is_set()
                                     else f"Bitti: {ok} başarılı, {bad} hatalı.")
        except queue.Empty:
            pass
        self.after(100, self._poll_events)

    def shutdown(self) -> None:
        self._cancel.set()
        if self._worker and self._worker.is_alive():
            self._worker.join(timeout=3)  # ffmpeg alt sürecinin temizlenmesi için


try:
    from tkinterdnd2 import TkinterDnD
    _BaseTk = TkinterDnD.Tk
except ImportError:
    _BaseTk = tk.Tk


class App(_BaseTk):
    """Ana pencere: yalnızca sekmeleri barındırır, iş mantığı sekmelerdedir."""

    def __init__(self) -> None:
        super().__init__()
        theme.apply_theme(self)
        self.title("Video → MP3 → Metin")
        self.geometry("780x660")
        self.minsize(680, 560)

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=6, pady=6)
        self._tabs = [ConverterTab(notebook), TranscribeTab(notebook)]
        notebook.add(self._tabs[0], text="Video → MP3")
        notebook.add(self._tabs[1], text="MP3 → Metin")

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _on_close(self) -> None:
        for tab in self._tabs:
            tab.shutdown()
        self.destroy()
