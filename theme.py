"""Açık tonlu, yüksek okunaklılığa sahip modern arayüz teması."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

# Yumuşak ve göz yormayan açık renk paleti
PALETTE = {
    "bg_main": "#F6F8FB",        # Ana pencere arka planı (çok açık buz mavisi/beyaz)
    "bg_card": "#FFFFFF",        # Kart, çerçeve ve sekme içi yüzeyi (saf beyaz)
    "bg_subtle": "#EDF2F7",      # İkincil butonlar ve pasif sekmeler (açık gri-mavi)
    "bg_hover": "#E2E8F0",       # İkincil buton hover rengi
    "border": "#CBD5E1",         # İnce kenarlıklar
    "text_primary": "#1E293B",   # Ana metin (yüksek kontrastlı koyu arduvaz)
    "text_secondary": "#475569", # Yardımcı / ikincil metinler
    "accent": "#2563EB",         # Birincil vurgu (canlı ama yumuşak mavi)
    "accent_hover": "#1D4ED8",   # Birincil buton hover rengi
    "accent_light": "#EFF6FF",   # Sürükle-bırak / vurgu arka planı
    "danger": "#DC2626",         # İptal / tehlike vurgu rengi
    "danger_bg": "#FEE2E2",      # İptal butonu yumuşak arka plan
    "danger_hover": "#FECACA",
    "success": "#059669",        # Başarı durumu
}

FONT_FAMILY = "Segoe UI"
FONT_BASE = (FONT_FAMILY, 10)
FONT_BOLD = (FONT_FAMILY, 10, "bold")
FONT_TITLE = (FONT_FAMILY, 11, "bold")
FONT_TEXT_AREA = (FONT_FAMILY, 11)


def apply_theme(root: tk.Tk) -> None:
    """Tüm Tkinter / ttk bileşenlerine açık ve ferah tema uygular."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    root.configure(bg=PALETTE["bg_main"])
    root.option_add("*Font", FONT_BASE)
    root.option_add("*TCombobox*Listbox.background", PALETTE["bg_card"])
    root.option_add("*TCombobox*Listbox.foreground", PALETTE["text_primary"])
    root.option_add("*TCombobox*Listbox.selectBackground", PALETTE["accent"])
    root.option_add("*TCombobox*Listbox.selectForeground", "#FFFFFF")

    # Genel Frame ve Label
    style.configure("TFrame", background=PALETTE["bg_main"])
    style.configure("Card.TFrame", background=PALETTE["bg_card"])
    style.configure(
        "TLabel",
        background=PALETTE["bg_main"],
        foreground=PALETTE["text_primary"],
        font=FONT_BASE,
    )
    style.configure(
        "Muted.TLabel",
        background=PALETTE["bg_main"],
        foreground=PALETTE["text_secondary"],
        font=FONT_BASE,
    )
    style.configure(
        "Card.TLabel",
        background=PALETTE["bg_card"],
        foreground=PALETTE["text_primary"],
        font=FONT_BASE,
    )
    style.configure(
        "CardMuted.TLabel",
        background=PALETTE["bg_card"],
        foreground=PALETTE["text_secondary"],
        font=FONT_BASE,
    )

    # LabelFrame (Kart görünümü)
    style.configure(
        "TLabelframe",
        background=PALETTE["bg_card"],
        bordercolor=PALETTE["border"],
        relief="solid",
        borderwidth=1,
    )
    style.configure(
        "TLabelframe.Label",
        background=PALETTE["bg_main"],
        foreground=PALETTE["accent"],
        font=FONT_BOLD,
    )

    # Standart (İkincil) Butonlar
    style.configure(
        "TButton",
        background=PALETTE["bg_subtle"],
        foreground=PALETTE["text_primary"],
        bordercolor=PALETTE["border"],
        focuscolor=PALETTE["accent"],
        lightcolor=PALETTE["bg_subtle"],
        darkcolor=PALETTE["bg_subtle"],
        borderwidth=1,
        padding=(12, 6),
        font=FONT_BASE,
    )
    style.map(
        "TButton",
        background=[
            ("disabled", "#F1F5F9"),
            ("pressed", PALETTE["border"]),
            ("active", PALETTE["bg_hover"]),
        ],
        foreground=[
            ("disabled", "#94A3B8"),
            ("active", PALETTE["text_primary"]),
        ],
    )

    # Birincil Aksiyon Butonu (Dönüştür / Metne Çevir)
    style.configure(
        "Primary.TButton",
        background=PALETTE["accent"],
        foreground="#FFFFFF",
        bordercolor=PALETTE["accent"],
        lightcolor=PALETTE["accent"],
        darkcolor=PALETTE["accent"],
        borderwidth=1,
        padding=(16, 7),
        font=FONT_BOLD,
    )
    style.map(
        "Primary.TButton",
        background=[
            ("disabled", "#93C5FD"),
            ("pressed", PALETTE["accent_hover"]),
            ("active", PALETTE["accent_hover"]),
        ],
        foreground=[
            ("disabled", "#FFFFFF"),
            ("active", "#FFFFFF"),
        ],
    )

    # İptal Butonu
    style.configure(
        "Danger.TButton",
        background=PALETTE["danger_bg"],
        foreground=PALETTE["danger"],
        bordercolor="#FCA5A5",
        lightcolor=PALETTE["danger_bg"],
        darkcolor=PALETTE["danger_bg"],
        borderwidth=1,
        padding=(12, 6),
        font=FONT_BOLD,
    )
    style.map(
        "Danger.TButton",
        background=[
            ("disabled", "#F1F5F9"),
            ("pressed", PALETTE["danger_hover"]),
            ("active", PALETTE["danger_hover"]),
        ],
        foreground=[
            ("disabled", "#94A3B8"),
            ("active", PALETTE["danger"]),
        ],
    )

    # Sekmeler (Notebook)
    style.configure(
        "TNotebook",
        background=PALETTE["bg_main"],
        borderwidth=0,
        tabmargins=(0, 4, 0, 0),
    )
    style.configure(
        "TNotebook.Tab",
        background=PALETTE["bg_subtle"],
        foreground=PALETTE["text_secondary"],
        bordercolor=PALETTE["border"],
        padding=(18, 8),
        font=FONT_BOLD,
    )
    style.map(
        "TNotebook.Tab",
        background=[
            ("selected", PALETTE["bg_card"]),
            ("active", PALETTE["bg_hover"]),
        ],
        foreground=[
            ("selected", PALETTE["accent"]),
            ("active", PALETTE["text_primary"]),
        ],
    )

    # Combobox & Checkbutton
    style.configure(
        "TCombobox",
        fieldbackground=PALETTE["bg_card"],
        background=PALETTE["bg_subtle"],
        foreground=PALETTE["text_primary"],
        bordercolor=PALETTE["border"],
        arrowcolor=PALETTE["text_primary"],
        padding=(6, 4),
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", PALETTE["bg_card"]), ("disabled", "#F1F5F9")],
        foreground=[("readonly", PALETTE["text_primary"]), ("disabled", "#94A3B8")],
    )

    style.configure(
        "TCheckbutton",
        background=PALETTE["bg_card"],
        foreground=PALETTE["text_primary"],
        font=FONT_BASE,
    )
    style.map(
        "TCheckbutton",
        background=[("active", PALETTE["bg_card"])],
    )

    # İlerleme Çubuğu (Progressbar)
    style.configure(
        "Horizontal.TProgressbar",
        background=PALETTE["accent"],
        troughcolor=PALETTE["bg_subtle"],
        bordercolor=PALETTE["border"],
        lightcolor=PALETTE["accent"],
        darkcolor=PALETTE["accent"],
        thickness=12,
    )

    # Tablo (Treeview)
    style.configure(
        "Treeview",
        background=PALETTE["bg_card"],
        fieldbackground=PALETTE["bg_card"],
        foreground=PALETTE["text_primary"],
        bordercolor=PALETTE["border"],
        rowheight=28,
        font=FONT_BASE,
    )
    style.configure(
        "Treeview.Heading",
        background=PALETTE["bg_subtle"],
        foreground=PALETTE["text_primary"],
        bordercolor=PALETTE["border"],
        font=FONT_BOLD,
        padding=(8, 6),
    )
    style.map(
        "Treeview",
        background=[("selected", PALETTE["accent_light"])],
        foreground=[("selected", PALETTE["accent"])],
    )

    # Kaydırma Çubuğu (Scrollbar)
    style.configure(
        "Vertical.TScrollbar",
        background=PALETTE["bg_subtle"],
        troughcolor=PALETTE["bg_main"],
        bordercolor=PALETTE["border"],
        arrowcolor=PALETTE["text_secondary"],
    )


def style_text_widget(widget: tk.Text) -> None:
    """tk.Text metin kutusunu okunaklı, ferah açık temaya göre biçimlendirir."""
    widget.configure(
        bg=PALETTE["bg_card"],
        fg=PALETTE["text_primary"],
        insertbackground=PALETTE["accent"],
        selectbackground=PALETTE["accent_light"],
        selectforeground=PALETTE["accent"],
        relief="solid",
        bd=1,
        highlightthickness=1,
        highlightbackground=PALETTE["border"],
        highlightcolor=PALETTE["accent"],
        font=FONT_TEXT_AREA,
        padx=12,
        pady=10,
        spacing1=3,
        spacing2=2,
        spacing3=4,
    )
