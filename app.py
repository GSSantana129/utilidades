"""Utilidades - PDF, Office, Imagens (iLoveAPI) e downloads de vídeos/músicas (yt-dlp + Spotify)."""
import json
import os
import queue
import subprocess
import sys
import threading

# pythonw não tem console: manda erros para error.log para dar pra investigar
if sys.stderr is None or sys.stdout is None:
    _log = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "error.log"), "a", encoding="utf-8")
    sys.stdout = sys.stdout or _log
    sys.stderr = sys.stderr or _log

import tkinter as tk
import traceback
import webbrowser
from tkinter import filedialog, messagebox

import customtkinter as ctk

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    ctk.set_ctk_parent_class(TkinterDnD.Tk)
    HAS_DND = True
except Exception:  # arrastar-e-soltar é opcional
    HAS_DND = False

import preview
import tools
import youtube
from ilove_api import ILoveAPI

APP_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(APP_DIR, "config.json")
ICON_ICO = os.path.join(APP_DIR, "icon.ico")
ICON_PNG = os.path.join(APP_DIR, "icon.png")

try:  # ID próprio: a barra de tarefas mostra o ícone do app em vez do ícone do Python
    import ctypes
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Utilidades.App")
except Exception:
    pass


def set_window_icon(win):
    """O customtkinter troca o ícone pelo dele logo depois de abrir; por isso aplica de novo em seguida."""
    if os.path.exists(ICON_ICO):
        try:
            win.iconbitmap(ICON_ICO)
            win.after(300, lambda: win.iconbitmap(ICON_ICO))
        except tk.TclError:
            pass

DEFAULT_CONFIG = {
    "public_key": "",
    "output_dir": os.path.join(os.path.expanduser("~"), "Downloads", "Utilidades"),
    "theme": "Sistema",
    "accent": "#2563eb",
    "open_when_done": False,
    "yt_quality": "Vídeo - 1080p (abre em qualquer lugar)",
}
THEMES = {"Sistema": "system", "Claro": "light", "Escuro": "dark"}

# ================================================================ visual
# cada cor é (modo claro, modo escuro)
C = {
    "bg": ("#f4f4f7", "#151517"),
    "side": ("#ffffff", "#1c1c1f"),
    "card": ("#ffffff", "#212125"),
    "field": ("#f4f4f7", "#2a2a2f"),
    "border": ("#e4e4ea", "#2f2f35"),
    "text": ("#1d1d22", "#f1f1f4"),
    "muted": ("#6d6d78", "#9c9ca8"),
    # accent, accent_hover, soft e on_accent são calculados a partir da cor escolhida (apply_accent)
    "hover": ("#efeff3", "#2c2c31"),
    "ok": ("#1e9a55", "#41c97c"),
    "err": ("#d0343c", "#ff6b72"),
}
DEFAULT_ACCENT = "#2563eb"
PRESETS = {  # nome -> cor de destaque
    "Azul": "#2563eb",
    "Índigo": "#4f46e5",
    "Roxo": "#7c3aed",
    "Verde-água": "#0d9488",
    "Verde": "#16a34a",
    "Laranja": "#ea580c",
    "Vermelho": "#dc2626",
    "Rosa": "#db2777",
    "Grafite": "#475569",
}


def _rgb(h):
    h = h.strip().lstrip("#")
    if len(h) != 6:
        raise ValueError(h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(c))) for c in rgb)


def _mix(a, b, t):
    return _hex([x + (y - x) * t for x, y in zip(_rgb(a), _rgb(b))])


def _luminance(h):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in _rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def apply_accent(base):
    """Gera todas as variações da cor de destaque (claro/escuro, hover, fundo suave, texto por cima)."""
    try:
        _rgb(base)
    except (ValueError, AttributeError):
        base = DEFAULT_ACCENT
    dark = _mix(base, "#ffffff", 0.15)  # um pouco mais clara no tema escuro
    C["accent"] = (base, dark)
    C["accent_hover"] = (_mix(base, "#000000", 0.15), _mix(dark, "#000000", 0.15))
    C["soft"] = (_mix(base, "#ffffff", 0.88), _mix(base, "#151517", 0.76))
    C["on_accent"] = "#111111" if _luminance(base) > 0.45 else "#ffffff"  # texto legível em cor clara
    # versão para TEXTO/ícones na cor de destaque: escurece (claro) ou clareia (escuro) até ficar legível
    C["accent_text"] = (_readable(base, "#ffffff", "#000000"), _readable(dark, "#212125", "#ffffff"))
    return base


def _contrast(a, b):
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _readable(color, background, towards, minimum=3.2):
    for i in range(11):
        c = _mix(color, towards, i * 0.07)
        if _contrast(c, background) >= minimum:
            return c
    return c


apply_accent(DEFAULT_ACCENT)

SCROLL = dict(scrollbar_button_color=C["border"], scrollbar_button_hover_color=C["muted"])  # barra discreta
FAMILY = "Segoe UI"
ctk.ThemeManager.theme["CTkFont"]["family"] = FAMILY


def font(size=13, weight="normal"):
    return ctk.CTkFont(family=FAMILY, size=size, weight=weight)


def card(master, **kw):
    return ctk.CTkFrame(master, fg_color=C["card"], border_color=C["border"], border_width=1,
                        corner_radius=14, **kw)


def label(master, text, size=13, weight="normal", color="text", **kw):
    kw.setdefault("anchor", "w")
    kw.setdefault("justify", "left")
    return ctk.CTkLabel(master, text=text, font=font(size, weight), text_color=C[color], **kw)


def primary_button(master, text, command, **kw):
    kw.setdefault("height", 46)
    return ctk.CTkButton(master, text=text, command=command, fg_color=C["accent"], hover_color=C["accent_hover"],
                         text_color=C["on_accent"], corner_radius=12, font=font(15, "bold"), **kw)


def secondary_button(master, text, command, **kw):
    kw.setdefault("height", 34)
    return ctk.CTkButton(master, text=text, command=command, fg_color=C["hover"], hover_color=C["border"],
                         text_color=C["text"], corner_radius=9, font=font(13), **kw)


def ghost_button(master, text, command, **kw):
    kw.setdefault("height", 32)
    return ctk.CTkButton(master, text=text, command=command, fg_color="transparent", hover_color=C["hover"],
                         text_color=C["muted"], corner_radius=8, font=font(13), **kw)


def step_header(master, number, text, right=None):
    """Cabeçalho de etapa: bolinha com número + título."""
    row = ctk.CTkFrame(master, fg_color="transparent")
    ctk.CTkLabel(row, text=str(number), width=26, height=26, corner_radius=13, fg_color=C["soft"],
                 text_color=C["accent_text"], font=font(13, "bold")).pack(side="left")
    label(row, text, 15, "bold").pack(side="left", padx=(10, 0))
    if right is not None:
        right(row).pack(side="right")
    return row


def clickable(widget, callback):
    """Clique em qualquer parte do widget (menos botões) chama callback."""
    if isinstance(widget, ctk.CTkButton):
        return
    widget.bind("<Button-1>", lambda e: callback(), add="+")
    try:
        widget.configure(cursor="hand2")
    except (tk.TclError, ValueError):
        pass
    for child in widget.winfo_children():
        clickable(child, callback)


def hover_border(widget, frame):
    widget.bind("<Enter>", lambda e: frame.configure(border_color=C["accent"]), add="+")
    widget.bind("<Leave>", lambda e: frame.configure(border_color=C["border"]), add="+")
    for child in widget.winfo_children():
        hover_border(child, frame)


class Pills(ctk.CTkFrame):
    """Botões de escolha única (mais legível que o segmentado padrão nos dois temas)."""

    def __init__(self, master, options, value, command=None):
        super().__init__(master, fg_color="transparent")
        self.command, self.buttons, self.value = command, {}, value
        for opt in options:
            b = ctk.CTkButton(self, text=opt, height=34, corner_radius=17, font=font(13),
                              command=lambda o=opt: self.set(o, notify=True))
            b.pack(side="left", padx=(0, 8))
            self.buttons[opt] = b
        self.set(value)

    def set(self, value, notify=False):
        self.value = value
        for opt, b in self.buttons.items():
            on = opt == value
            b.configure(fg_color=C["accent"] if on else C["hover"], text_color=C["on_accent"] if on else C["text"],
                        hover_color=C["accent_hover"] if on else C["border"])
        if notify and self.command:
            self.command(value)


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            cfg.update(json.load(f))
    except (OSError, ValueError):
        pass
    return cfg


def show_in_explorer(path):
    if os.path.isfile(path):
        subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
    else:
        os.startfile(path)


def file_icon(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        return "📄"
    if ext in preview.IMAGE_EXTS or ext == ".svg":
        return "🖼"
    return "📝"


def short_name(name, n=34):
    return name if len(name) <= n else name[:n - 12] + "…" + name[-11:]


# ============================================================= cartão de prévia
class PreviewCard(ctk.CTkFrame):
    """Mostra miniaturas página a página. Itens = (arquivo, página); ◀ ▶ e a rodinha do mouse navegam."""

    def __init__(self, master, app, title, empty_text):
        super().__init__(master, fg_color=C["card"], border_color=C["border"], border_width=1, corner_radius=14)
        self.app = app
        self.empty_text = empty_text
        self.items, self.index, self.path, self.page = [], 0, None, None
        self.files = []
        self.extra = None  # função opcional (caminho) -> texto extra embaixo da prévia
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 0))
        label(head, title, 12, "bold", "muted").pack(side="left")
        nav = dict(width=30, height=28, corner_radius=8, font=font(12))
        self.open_btn = secondary_button(head, "Abrir", self.open_current, width=58, height=28)
        self.open_btn.pack(side="right")
        self.next_btn = ctk.CTkButton(head, text="▶", command=lambda: self.step(1), **nav)
        self.next_btn.pack(side="right", padx=(0, 8))
        self.counter = label(head, "", 12, color="muted", width=46, anchor="center")
        self.counter.pack(side="right")
        self.prev_btn = ctk.CTkButton(head, text="◀", command=lambda: self.step(-1), **nav)
        self.prev_btn.pack(side="right")

        self.image = ctk.CTkLabel(self, text=empty_text, text_color=C["muted"], font=font(13),
                                  width=preview.BOX, height=preview.BOX)
        self.image.grid(row=1, column=0, padx=14, pady=8)
        self.info = ctk.CTkLabel(self, text="", wraplength=preview.BOX + 20, justify="center",
                                 text_color=C["muted"], font=font(12))
        self.info.grid(row=2, column=0, padx=14, pady=(0, 14))
        self.image.bind("<MouseWheel>", lambda e: self.step(-1 if e.delta > 0 else 1))
        self.box = preview.BOX
        self._current = None  # (CTkImage, tamanho original) em exibição
        self._icon_font = font(56)
        self.bind("<Configure>", self._on_resize)
        self._update_nav()

    def _on_resize(self, event=None):
        """A miniatura ocupa o espaço que sobrar no cartão (reserva lugar para 4 linhas de texto)."""
        s = self._get_widget_scaling()
        w = self.winfo_width() / s - 28
        h = self.winfo_height() / s - 52 - 90
        box = int(max(120, min(440, w, h)))
        if abs(box - self.box) < 6:
            return
        self.box = box
        self.image.configure(width=box, height=box)
        self.info.configure(wraplength=box + 20)
        if self._current:
            cimg, dims = self._current
            cimg.configure(size=preview.display_size(dims, box))

    # --- navegação
    def set_files(self, paths, index=0):
        """Cada página de cada PDF vira um item; imagens/outros contam como um item só."""
        self.files = list(paths)
        self.items = []
        for p in self.files:
            n = preview.page_count(p)
            self.items += [(p, i) for i in range(n)] if p.lower().endswith(".pdf") else [(p, None)]
        self.show_index(index)

    def index_of(self, path, page=0):
        for i, (p, pg) in enumerate(self.items):
            if p == path and (pg is None or pg == page):
                return i
        return 0

    def show_index(self, i):
        if not self.items:
            self.show(None)
            return
        self.index = i % len(self.items)
        self.show(*self.items[self.index])

    def step(self, d):
        if len(self.items) > 1:
            self.show_index(self.index + d)

    def open_current(self):
        if self.path and os.path.exists(self.path):
            os.startfile(self.path)

    def _update_nav(self):
        n = len(self.items)
        self.counter.configure(text=f"{self.index + 1} de {n}" if n > 1 else "")
        for b in (self.prev_btn, self.next_btn):
            on = n > 1
            b.configure(state="normal" if on else "disabled", fg_color=C["hover"] if on else "transparent",
                        hover_color=C["border"], text_color=C["text"], text_color_disabled=C["border"])
        self.open_btn.configure(state="normal" if self.path else "disabled", text_color_disabled=C["border"])

    # --- exibição
    def _no_image(self, text, fnt):
        self._current = None
        self.image.configure(image=None, text=text, font=fnt)
        self.image._label.configure(image="")  # o customtkinter não apaga a imagem anterior sozinho

    def show(self, path, page=None, placeholder=None):
        self.path, self.page = path, page
        self._update_nav()
        if not path:
            self._no_image(placeholder or self.empty_text, font(13))
            self.info.configure(text="")
            return
        try:
            key = (path, os.path.getmtime(path), page)
        except OSError:
            key = (path, 0, page)
        if key in self.app.thumb_cache:
            self._apply(path, *self.app.thumb_cache[key])
            return
        self._no_image("Carregando...", font(13))
        self.info.configure(text=os.path.basename(path))

        def work():  # gera fora da interface para não travar com arquivos grandes
            img, info = preview.make_thumbnail(path, page)
            self.app.ui(self._loaded, path, page, key, img, info)

        threading.Thread(target=work, daemon=True).start()

    def _loaded(self, path, page, key, img, info):
        # o cache também mantém as imagens vivas (o customtkinter quebra se uma imagem em uso for descartada)
        if img is not None:
            cimg = ctk.CTkImage(img, img, size=preview.display_size(img, self.box))
            self.app.thumb_cache[key] = (cimg, info, img.size)
        else:
            self.app.thumb_cache[key] = (None, info, None)
        if (path, page) == (self.path, self.page):  # se ainda é essa página que está na tela
            self._apply(path, *self.app.thumb_cache[key])

    def _apply(self, path, cimg, info, dims=None):
        if len(self.files) > 1:  # vários arquivos de resultado: diz em qual estamos
            info = f"arquivo {self.files.index(path) + 1} de {len(self.files)}: " + info
        if cimg is None:
            self._no_image(file_icon(path), self._icon_font)
        else:
            self._current = (cimg, dims)
            cimg.configure(size=preview.display_size(dims, self.box))
            self.image.configure(image=cimg, text="")
        extra = self.extra(path) if self.extra else ""
        self.info.configure(text=info + ("\n" + extra if extra else ""))


# ======================================================= tela de uma ferramenta
class Workspace(ctk.CTkFrame):
    """Etapas: 1) arquivos  2) ajustes  3) botão. Antes/depois à direita."""

    def __init__(self, master, page, app, subfolder):
        super().__init__(master, fg_color="transparent")
        self.app, self.page, self.subfolder = app, page, subfolder
        self.tool, self.vars = None, {}
        self._paths, self.sel, self.rows = [], None, []
        self.outputs, self._run_inputs, self._run_tool = [], [], None
        self.busy = False
        self._last_result = None
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # --- cabeçalho
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        ghost_button(head, "←  Todas as ferramentas", page.show_home, width=170).pack(anchor="w")
        tline = ctk.CTkFrame(head, fg_color="transparent")
        tline.pack(fill="x", pady=(6, 0))
        self.icon = ctk.CTkLabel(tline, text="", width=52, height=52, corner_radius=14, fg_color=C["soft"],
                                 text_color=C["accent_text"], font=font(24))
        self.icon.pack(side="left")
        titles = ctk.CTkFrame(tline, fg_color="transparent")
        titles.pack(side="left", padx=(14, 0), fill="x", expand=True)
        self.title = label(titles, "", 24, "bold")
        self.title.pack(anchor="w")
        self.desc = label(titles, "", 13, color="muted", wraplength=780)
        self.desc.pack(anchor="w")

        # --- coluna da esquerda: etapas
        left = ctk.CTkFrame(self, fg_color="transparent", width=410)
        left.grid(row=1, column=0, sticky="nsw")
        left.grid_propagate(False)
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(0, weight=1)

        files = card(left)
        files.grid(row=0, column=0, sticky="nsew")
        files.grid_columnconfigure(0, weight=1)
        files.grid_rowconfigure(1, weight=1)
        self.count = label(files, "", 12, color="muted")
        step_header(files, 1, "Seus arquivos").grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 8))
        self.count.grid(row=0, column=0, sticky="e", padx=16, pady=(14, 8))

        self.drop = ctk.CTkFrame(files, fg_color=C["soft"], border_color=C["accent"], border_width=2,
                                 corner_radius=12, height=170)
        inner = ctk.CTkFrame(self.drop, fg_color="transparent")
        inner.place(relx=0.5, rely=0.5, anchor="center")  # conteúdo sempre no centro da área
        ctk.CTkLabel(inner, text="📥", font=font(30), text_color=C["accent_text"]).pack(pady=(0, 4))
        label(inner, "Arraste os arquivos aqui" if HAS_DND else "Clique para escolher os arquivos",
              15, "bold", anchor="center").pack()
        if HAS_DND:
            label(inner, "ou clique para escolher", 13, color="muted", anchor="center").pack()
        self.accepted = label(inner, "", 11, color="muted", anchor="center")
        self.accepted.pack(pady=(8, 0))
        clickable(self.drop, self.add_files)

        self.list = ctk.CTkScrollableFrame(files, fg_color="transparent", height=120, **SCROLL)
        foot = ctk.CTkFrame(files, fg_color="transparent")
        foot.grid(row=2, column=0, sticky="ew", padx=16, pady=(6, 14))
        secondary_button(foot, "＋  Adicionar arquivos", self.add_files).pack(side="left")
        ghost_button(foot, "Limpar tudo", self.clear, width=90).pack(side="right")

        self.opts_card = card(left)
        self.opts_card.grid(row=1, column=0, sticky="ew", pady=(12, 0))
        self.opts_card.grid_columnconfigure(0, weight=1)
        step_header(self.opts_card, 2, "Ajustes").grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 6))
        self.opts = ctk.CTkFrame(self.opts_card, fg_color="transparent")
        self.opts.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 14))
        self.opts.grid_columnconfigure((0, 1), weight=1, uniform="opts")

        action = ctk.CTkFrame(left, fg_color="transparent")
        action.grid(row=2, column=0, sticky="ew", pady=(14, 0))
        action.grid_columnconfigure(0, weight=1)
        self.run_btn = primary_button(action, "", self.start)
        self.run_btn.grid(row=0, column=0, sticky="ew")
        self.progress = ctk.CTkProgressBar(action, mode="indeterminate", progress_color=C["accent"],
                                           fg_color=C["border"], height=6)
        status = ctk.CTkFrame(action, fg_color="transparent")
        status.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self.status = label(status, "", 13, color="muted", wraplength=300)
        self.status.pack(side="left")
        self.open_btn = secondary_button(status, "📂  Abrir pasta", self.open_result, height=30)

        # --- coluna da direita: antes / depois
        right = ctk.CTkFrame(self, fg_color="transparent")
        right.grid(row=1, column=1, sticky="nsew", padx=(16, 0))
        right.grid_columnconfigure((0, 1), weight=1, uniform="cards")
        right.grid_rowconfigure(0, weight=1)
        self.before = PreviewCard(right, app, "ANTES", "Clique em um arquivo\npara ver a prévia")
        self.before.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        self.after = PreviewCard(right, app, "DEPOIS", "O resultado aparece aqui\ndepois de processar")
        self.after.grid(row=0, column=1, sticky="nsew")
        self.after.extra = self.compare

        if HAS_DND:
            self.drop_target_register(DND_FILES)
            self.dnd_bind("<<Drop>>", lambda e: self._add_paths(self.tk.splitlist(e.data)))

    # ------------------------------------------------------------- ferramenta
    def set_tool(self, tool):
        if tool is not self.tool:
            self.clear()
        self.tool = tool
        self.icon.configure(text=tool["icon"])
        self.title.configure(text=tool["name"])
        self.desc.configure(text=tool["desc"])
        exts = sorted({e.lstrip(".").upper() for e in tool["exts"]} - {"JPEG", "TIF", "HEIF"})
        self.accepted.configure(text="Aceita: " + ", ".join(exts))
        self.run_btn.configure(text=tool["name"])
        self.status.configure(text="")
        self.open_btn.pack_forget()

        for w in self.opts.winfo_children():
            w.destroy()
        self.vars = {}
        if tool.get("fields"):
            self.opts_card.grid()
        else:
            self.opts_card.grid_remove()
        for i, f in enumerate(tool.get("fields", [])):
            r, c = divmod(i, 2)
            cell = ctk.CTkFrame(self.opts, fg_color="transparent")
            cell.grid(row=r, column=c, sticky="ew", padx=(0, 10) if c == 0 else (10, 0), pady=5)
            if f.kind == "check":
                var = tk.BooleanVar(value=f.default)
                ctk.CTkSwitch(cell, text=f.label, variable=var, progress_color=C["accent"], font=font(12),
                              text_color=C["text"]).pack(anchor="w", pady=(18, 0))
            else:
                label(cell, f.label, 12, color="muted").pack(anchor="w")
                if f.kind == "choice":
                    labels = [o[0] for o in f.options]
                    var = tk.StringVar(value=next(o[0] for o in f.options if o[1] == f.default))
                    ctk.CTkOptionMenu(cell, values=labels, variable=var, height=34, corner_radius=9,
                                      fg_color=C["field"], button_color=C["field"], button_hover_color=C["border"],
                                      text_color=C["text"], font=font(13), dropdown_font=font(13),
                                      dynamic_resizing=False).pack(fill="x")
                else:
                    var = tk.StringVar(value=str(f.default))
                    ctk.CTkEntry(cell, textvariable=var, height=34, corner_radius=9, fg_color=C["field"],
                                 border_color=C["border"], text_color=C["text"], font=font(13),
                                 show="•" if f.kind == "password" else "").pack(fill="x")
            self.vars[f.key] = (f, var)

    def read_values(self):
        values = {}
        for key, (f, var) in self.vars.items():
            raw = var.get()
            if f.kind == "check":
                values[key] = bool(raw)
            elif f.kind == "choice":
                values[key] = next(o[1] for o in f.options if o[0] == raw)
            elif f.kind == "int":
                try:
                    values[key] = int(str(raw).strip())
                except ValueError:
                    raise ValueError(f"“{f.label}” precisa ser um número.")
            else:
                raw = raw.strip()
                if not raw and not f.optional:
                    raise ValueError(f"Preencha “{f.label}”.")
                if raw or key.startswith("_"):
                    values[key] = raw
        return values

    # --------------------------------------------------------------- arquivos
    @property
    def files(self):
        return list(self._paths)

    def _add_paths(self, paths):
        if not self.tool:
            return
        exts = self.tool["exts"]
        existing = set(self._paths)
        for p in paths:
            if os.path.isdir(p):  # pasta: pega os arquivos compatíveis dentro
                self._add_paths(sorted(os.path.join(p, f) for f in os.listdir(p)
                                       if os.path.splitext(f)[1].lower() in exts))
                continue
            if p in existing or not os.path.isfile(p):
                continue
            self._paths.append(p)
            existing.add(p)
        if self.sel is None and self._paths:
            self.sel = 0
        self.render_files()

    def add_files(self):
        if not self.tool:
            return
        exts = " ".join("*" + e for e in self.tool["exts"])
        paths = filedialog.askopenfilenames(title="Escolha os arquivos",
                                            filetypes=[("Arquivos aceitos", exts), ("Todos", "*.*")])
        self._add_paths(paths)

    def render_files(self):
        for w in self.list.winfo_children():
            w.destroy()
        self.rows = []
        if not self._paths:
            self.list.grid_forget()
            self.drop.grid(row=1, column=0, sticky="nsew", padx=16)
            self.count.configure(text="")
            self.update_preview()
            return
        self.drop.grid_forget()
        self.list.grid(row=1, column=0, sticky="nsew", padx=8)
        ordered = self.tool.get("ordered") and len(self._paths) > 1
        small = dict(width=26, height=26, corner_radius=7, fg_color="transparent", hover_color=C["border"],
                     text_color=C["muted"], font=font(13))
        for i, p in enumerate(self._paths):
            row = ctk.CTkFrame(self.list, fg_color="transparent", corner_radius=9)
            row.pack(fill="x", pady=1)
            row.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(row, text=file_icon(p), width=26, text_color=C["accent_text"], font=font(15)).grid(
                row=0, column=0, padx=(8, 6), pady=6)
            try:
                size = preview.human_size(os.path.getsize(p))
            except OSError:
                size = ""
            label(row, short_name(os.path.basename(p)), 13).grid(row=0, column=1, sticky="w")
            label(row, size, 11, color="muted").grid(row=0, column=2, padx=6)
            col = 3
            if ordered:
                ctk.CTkButton(row, text="↑", command=lambda i=i: self.move(i, -1), **small).grid(row=0, column=3)
                ctk.CTkButton(row, text="↓", command=lambda i=i: self.move(i, 1), **small).grid(row=0, column=4)
                col = 5
            ctk.CTkButton(row, text="✕", command=lambda i=i: self.remove(i), **small).grid(
                row=0, column=col, padx=(2, 6))
            clickable(row, lambda i=i: self.select(i))
            self.rows.append(row)
        n = len(self._paths)
        self.count.configure(text=f"{n} arquivo" + ("s" if n > 1 else ""))
        self._paint_selection()
        self.update_preview()

    def _paint_selection(self):
        for i, row in enumerate(self.rows):
            row.configure(fg_color=C["soft"] if i == self.sel else "transparent")

    def select(self, i):
        self.sel = i
        self._paint_selection()
        self.update_preview()

    def remove(self, i):
        removed = self._paths.pop(i)
        # tirou um arquivo que fazia parte do último resultado: o “Depois” não vale mais
        if removed in self._run_inputs or not self._paths:
            self.reset_results()
        if self.sel is not None:
            if i < self.sel:
                self.sel -= 1
            self.sel = min(self.sel, len(self._paths) - 1) if self._paths else None
        self.render_files()

    def move(self, i, d):
        j = i + d
        if 0 <= j < len(self._paths):
            self._paths[i], self._paths[j] = self._paths[j], self._paths[i]
            self.sel = j
            self.render_files()

    def reset_results(self):
        """Esquece o último resultado (o lado “Depois” volta ao estado inicial)."""
        self.outputs, self._run_inputs, self._run_tool = [], [], None
        self.after.set_files([])
        self.open_btn.pack_forget()
        if not self.busy:
            self.status.configure(text="")

    def clear(self):
        self._paths, self.sel = [], None
        self.reset_results()
        self.before.set_files([])
        self.render_files()

    # ------------------------------------------------------------ antes/depois
    def update_preview(self):
        path = self._paths[self.sel] if self.sel is not None and self._paths else None
        if self.before.files == ([path] if path else []):
            return
        self.before.set_files([path] if path else [])
        match = self.match_output(path) if path else None
        if match:  # mostra o resultado desse mesmo arquivo do lado direito
            self.after.show_index(self.after.index_of(*match))

    @staticmethod
    def _stem(p):
        return os.path.splitext(os.path.basename(p))[0].lower()

    def match_output(self, inp):
        """Retorna (arquivo de resultado, página) correspondente ao arquivo de entrada, ou None."""
        if inp not in self._run_inputs or not self.outputs:
            return None
        if len(self.outputs) == 1:
            if self._run_tool == "merge":  # pula para a página onde esse PDF começa no juntado
                before = self._run_inputs[:self._run_inputs.index(inp)]
                return self.outputs[0], sum(preview.page_count(p) for p in before)
            if len(self._run_inputs) == 1:
                return self.outputs[0], 0
        s = self._stem(inp)
        exact = [o for o in self.outputs if self._stem(o) == s]
        out = (exact or [o for o in self.outputs if self._stem(o).startswith(s)] or [None])[0]
        return (out, 0) if out else None

    def match_input(self, out):
        if len(self._run_inputs) == 1 and len(self.outputs) == 1:
            return self._run_inputs[0]
        s = self._stem(out)
        exact = [i for i in self._run_inputs if self._stem(i) == s]
        return (exact or [i for i in self._run_inputs if s.startswith(self._stem(i))] or [None])[0]

    def compare(self, out):
        """Texto comparando o tamanho do resultado com o original."""
        if out not in self.outputs:
            return ""
        src = self.match_input(out)
        try:
            if src:
                a, b = os.path.getsize(src), os.path.getsize(out)
                ref = f"antes {preview.human_size(a)}"
            elif len(self._run_inputs) > 1 and len(self.outputs) == 1:  # ex.: juntou vários em um
                a = sum(os.path.getsize(i) for i in self._run_inputs)
                b = os.path.getsize(out)
                ref = f"os {len(self._run_inputs)} tinham {preview.human_size(a)}"
            else:
                return ""
        except OSError:
            return ""
        if not a:
            return ""
        pct = (b - a) / a * 100
        if abs(pct) < 1:
            return f"≈ mesmo tamanho ({ref})"
        return f"{abs(pct):.0f}% {'menor' if pct < 0 else 'maior'} ({ref})"

    @staticmethod
    def _expand(results):
        """Pastas (zip extraído) viram a lista dos arquivos dentro."""
        out = []
        for r in results:
            if os.path.isdir(r):
                for root, _, names in os.walk(r):
                    out += [os.path.join(root, n) for n in sorted(names)]
            else:
                out.append(r)
        return out

    # ---------------------------------------------------------------- executar
    def start(self):
        tool, files = self.tool, self.files
        if not files:
            messagebox.showinfo("Utilidades", "Adicione pelo menos um arquivo.")
            return
        if len(files) < tool.get("min", 1):
            messagebox.showinfo("Utilidades", f"Essa ferramenta precisa de pelo menos {tool['min']} arquivos.")
            return
        wrong = [os.path.basename(f) for f in files if os.path.splitext(f)[1].lower() not in tool["exts"]]
        if wrong:
            messagebox.showwarning("Utilidades", "Esses arquivos não servem para essa ferramenta:\n\n"
                                   + "\n".join(wrong[:10]) + "\n\nAceitos: " + ", ".join(tool["exts"]))
            return
        try:
            params, per_file = tools.build_params(tool, self.read_values())
        except ValueError as e:
            messagebox.showwarning("Utilidades", str(e))
            return

        out_dir = os.path.join(self.app.cfg["output_dir"], self.subfolder)
        self.set_busy(True)
        self.app.log(f"▶ {tool['name']} ({len(files)} arquivo(s))")
        self.outputs, self._run_inputs, self._run_tool = [], list(files), tool["id"]
        self.after.set_files([])
        self.after.show(None, placeholder="Processando... ⏳")

        def work():
            try:
                api = self.app.get_api()
                results = api.run(tool["id"], files, params, out_dir,
                                  log=lambda m: self.app.ui(self.set_status, m), file_extra=per_file)
                self.app.ui(self.done, results)
            except Exception as e:
                traceback.print_exc()
                self.app.ui(self.failed, e)

        threading.Thread(target=work, daemon=True).start()

    def set_status(self, msg, color="muted"):
        self.status.configure(text=msg, text_color=C[color])
        self.app.log("   " + msg)

    def set_busy(self, busy):
        self.busy = busy
        self.run_btn.configure(state="disabled" if busy else "normal",
                               text="Processando..." if busy else self.tool["name"])
        self.open_btn.pack_forget()
        if busy:
            self.progress.grid(row=1, column=0, sticky="ew", pady=(10, 0))
            self.progress.start()
            self.status.configure(text="Começando...", text_color=C["muted"])
        else:
            self.progress.stop()
            self.progress.grid_remove()

    def done(self, results):
        self.set_busy(False)
        for r in results:
            self.app.log(f"✅ Salvo: {r}")
        if not self._run_inputs:  # a lista foi limpa / trocou de ferramenta enquanto processava
            return
        self._last_result = results[0] if results else None
        self.status.configure(text="✓ Pronto! Arquivo salvo.", text_color=C["ok"])
        self.open_btn.pack(side="right")
        self.outputs = self._expand(results)
        current = self._paths[self.sel] if self.sel is not None and self._paths else None
        self.after.set_files(self.outputs)
        match = self.match_output(current) if current else None
        if match:
            self.after.show_index(self.after.index_of(*match))
        if self.app.cfg.get("open_when_done") and results:
            show_in_explorer(results[0])

    def failed(self, err):
        self.set_busy(False)
        self.status.configure(text="Não deu certo. Veja o motivo na mensagem.", text_color=C["err"])
        self.after.show(None, placeholder="Não deu certo 😕")
        self.app.log(f"❌ {err}")
        messagebox.showerror("Utilidades", f"Não deu certo:\n\n{err}")

    def open_result(self):
        if self._last_result and os.path.exists(self._last_result):
            show_in_explorer(self._last_result)


# ============================================== página de ferramentas (cartões)
class ToolsPage(ctk.CTkFrame):
    def __init__(self, master, app, title, subtitle, tool_list, subfolder):
        super().__init__(master, fg_color="transparent")
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.home = ctk.CTkScrollableFrame(self, fg_color="transparent", **SCROLL)
        self.home.grid_columnconfigure((0, 1, 2), weight=1, uniform="tools")
        label(self.home, title, 28, "bold").grid(row=0, column=0, columnspan=3, sticky="w", padx=6)
        label(self.home, subtitle, 14, color="muted").grid(row=1, column=0, columnspan=3, sticky="w",
                                                            padx=6, pady=(0, 16))
        for i, t in enumerate(tool_list):
            c = self._tool_card(self.home, t)
            c.grid(row=2 + i // 3, column=i % 3, sticky="nsew", padx=6, pady=6)

        self.work = Workspace(self, self, app, subfolder)
        self.show_home()

    def _tool_card(self, master, t):
        c = card(master)
        c.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(c, text=t["icon"], width=46, height=46, corner_radius=12, fg_color=C["soft"],
                     text_color=C["accent_text"], font=font(21)).grid(row=0, column=0, rowspan=2, padx=16, pady=16)
        label(c, t["name"], 14, "bold").grid(row=0, column=1, sticky="sw", padx=(0, 14), pady=(18, 0))
        label(c, t["short"], 12, color="muted", wraplength=210).grid(row=1, column=1, sticky="nw",
                                                                       padx=(0, 14), pady=(0, 18))
        clickable(c, lambda: self.open_tool(t))
        hover_border(c, c)
        return c

    def show_home(self):
        self.work.grid_remove()
        self.work.clear()
        self.home.grid(row=0, column=0, sticky="nsew")

    def open_tool(self, tool):
        self.home.grid_remove()
        self.work.set_tool(tool)
        self.work.grid(row=0, column=0, sticky="nsew")


# ================================================= página de vídeos e músicas
FORMATS = {  # rótulo curto -> (chave em youtube.QUALITIES, explicação)
    "Vídeo 1080p": ("Vídeo - 1080p (abre em qualquer lugar)",
                    "MP4 que abre em qualquer celular, TV ou computador."),
    "Vídeo máximo (4K)": ("Vídeo - melhor qualidade (até 4K)",
                          "A melhor qualidade disponível. Alguns aparelhos antigos podem não abrir."),
    "Vídeo 720p": ("Vídeo - 720p (arquivo menor)", "Arquivo menor, ótimo para celular."),
    "Só áudio (MP3)": ("Só áudio - MP3", "Só o som, em MP3."),
}


class DownloadPage(ctk.CTkScrollableFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent", **SCROLL)
        self.app = app
        self.grid_columnconfigure(0, weight=1)
        self._last_dir = None

        label(self, "Vídeos e músicas", 28, "bold").grid(row=0, column=0, sticky="w", padx=6)
        label(self, "Cole o link e baixe. Funciona com YouTube, Instagram, TikTok, X, Facebook, Spotify "
                    "e muitos outros.", 14, color="muted").grid(row=1, column=0, sticky="w", padx=6, pady=(0, 16))

        c1 = card(self)
        c1.grid(row=2, column=0, sticky="ew", padx=6)
        c1.grid_columnconfigure(0, weight=1)
        step_header(c1, 1, "Cole os links",
                    right=lambda m: secondary_button(m, "📋  Colar", self.paste, width=90)
                    ).grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 8))
        self.urls = ctk.CTkTextbox(c1, height=110, corner_radius=10, fg_color=C["field"], border_width=0,
                                   text_color=C["text"], font=font(13))
        self.urls.grid(row=1, column=0, sticky="ew", padx=16)
        label(c1, "Um link por linha. Dá pra misturar sites.", 12, color="muted").grid(
            row=2, column=0, sticky="w", padx=16, pady=(6, 14))

        c2 = card(self)
        c2.grid(row=3, column=0, sticky="ew", padx=6, pady=(12, 0))
        c2.grid_columnconfigure(0, weight=1)
        step_header(c2, 2, "Escolha o formato").grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 10))
        saved = app.cfg.get("yt_quality")
        current = next((k for k, v in FORMATS.items() if v[0] == saved), "Vídeo 1080p")
        self.format = Pills(c2, list(FORMATS), current, command=self._format_changed)
        self.format.grid(row=1, column=0, sticky="w", padx=16)
        self.format_hint = label(c2, FORMATS[current][1], 12, color="muted")
        self.format_hint.grid(row=2, column=0, sticky="w", padx=16, pady=(8, 0))
        self.playlist = tk.BooleanVar(value=False)
        ctk.CTkSwitch(c2, text="Se o link for uma playlist de vídeos, baixar todos", variable=self.playlist,
                      progress_color=C["accent"], font=font(13), text_color=C["text"]).grid(
            row=3, column=0, sticky="w", padx=16, pady=(12, 0))
        label(c2, "🎵  Links do Spotify sempre viram MP3 com nome, artista e capa (música, álbum ou playlist).",
              12, color="muted").grid(row=4, column=0, sticky="w", padx=16, pady=(10, 14))

        action = ctk.CTkFrame(self, fg_color="transparent")
        action.grid(row=4, column=0, sticky="ew", padx=6, pady=(14, 0))
        action.grid_columnconfigure(0, weight=1)
        self.run_btn = primary_button(action, "Baixar", self.start)
        self.run_btn.grid(row=0, column=0, sticky="ew")
        self.progress = ctk.CTkProgressBar(action, progress_color=C["accent"], fg_color=C["border"], height=6)
        status = ctk.CTkFrame(action, fg_color="transparent")
        status.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self.status = label(status, "", 13, color="muted")
        self.status.pack(side="left")
        self.open_btn = secondary_button(status, "📂  Abrir pasta", self.open_folder, height=30)

    def _format_changed(self, value):
        self.format_hint.configure(text=FORMATS[value][1])
        self.app.cfg["yt_quality"] = FORMATS[value][0]
        self.app.save_config()

    def paste(self):
        try:
            text = self.clipboard_get().strip()
        except tk.TclError:
            return
        current = self.urls.get("1.0", "end").strip()
        self.urls.insert("end", ("\n" if current else "") + text)

    def start(self):
        urls = [u.strip() for u in self.urls.get("1.0", "end").split() if u.strip().startswith(("http", "spotify:"))]
        if not urls:
            messagebox.showinfo("Utilidades", "Cole pelo menos um link (começando com http).")
            return
        out_dir = os.path.join(self.app.cfg["output_dir"], "Vídeos e músicas")
        quality, playlist = FORMATS[self.format.value][0], self.playlist.get()
        self.run_btn.configure(state="disabled", text="Baixando...")
        self.open_btn.pack_forget()
        self.progress.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        self.progress.set(0)
        self.status.configure(text="Buscando informações...", text_color=C["muted"])
        self.app.log(f"▶ Baixar: {len(urls)} link(s) - {quality}")

        def progress(frac, text):
            self.app.ui(self._progress, frac, text)

        def work():
            try:
                youtube.download(urls, quality, out_dir, playlist, on_progress=progress,
                                 log=lambda m: self.app.ui(self.app.log, "   " + m))
                self.app.ui(self.done, out_dir)
            except Exception as e:
                traceback.print_exc()
                self.app.ui(self.failed, e)

        threading.Thread(target=work, daemon=True).start()

    def _progress(self, frac, text):
        if frac is None:
            if self.progress.cget("mode") != "indeterminate":
                self.progress.configure(mode="indeterminate")
                self.progress.start()
        else:
            if self.progress.cget("mode") != "determinate":
                self.progress.stop()
                self.progress.configure(mode="determinate")
            self.progress.set(frac)
        self.status.configure(text=text)

    def _finish(self):
        self.progress.stop()
        self.progress.configure(mode="determinate")
        self.progress.grid_remove()
        self.run_btn.configure(state="normal", text="Baixar")

    def done(self, out_dir):
        self._finish()
        self._last_dir = out_dir
        self.status.configure(text="✓ Pronto! Download concluído.", text_color=C["ok"])
        self.open_btn.pack(side="right")
        self.app.log(f"✅ Downloads salvos em: {out_dir}")
        if self.app.cfg.get("open_when_done"):
            show_in_explorer(out_dir)

    def failed(self, err):
        self._finish()
        self.status.configure(text="Não deu certo. Veja o motivo na mensagem.", text_color=C["err"])
        self.app.log(f"❌ {err}")
        messagebox.showerror("Utilidades", f"Não deu certo:\n\n{err}\n\n"
                             "Se o site mudou algo, feche e abra o app de novo (ele se atualiza sozinho).")

    def open_folder(self):
        if self._last_dir and os.path.isdir(self._last_dir):
            os.startfile(self._last_dir)


# ======================================================== página Configurações
class SettingsPage(ctk.CTkScrollableFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent", **SCROLL)
        self.app = app
        cfg = app.cfg
        self.grid_columnconfigure(0, weight=1)

        label(self, "Configurações", 28, "bold").grid(row=0, column=0, sticky="w", padx=6)
        label(self, "Tudo é salvo automaticamente.", 14, color="muted").grid(row=1, column=0, sticky="w",
                                                                             padx=6, pady=(0, 16))
        entry = dict(height=36, corner_radius=9, fg_color=C["field"], border_color=C["border"],
                     text_color=C["text"], font=font(13))

        # --- chave
        k = card(self)
        k.grid(row=2, column=0, sticky="ew", padx=6)
        k.grid_columnconfigure(0, weight=1)
        label(k, "🔑  Chave da iLoveAPI", 15, "bold").grid(row=0, column=0, sticky="w", padx=16, pady=(14, 2))
        label(k, "Necessária para as ferramentas de PDF e imagens. É grátis: crie uma conta em iloveapi.com, "
                 "vá em “Projects” e copie a “Public key”.", 12, color="muted", wraplength=760).grid(
            row=1, column=0, sticky="w", padx=16)
        row = ctk.CTkFrame(k, fg_color="transparent")
        row.grid(row=2, column=0, sticky="ew", padx=16, pady=(10, 0))
        row.grid_columnconfigure(0, weight=1)
        self.key = tk.StringVar(value=cfg["public_key"])
        self.key.trace_add("write", lambda *a: self._save_key())
        ctk.CTkEntry(row, textvariable=self.key, placeholder_text="project_public_...", **entry).grid(
            row=0, column=0, sticky="ew")
        ctk.CTkButton(row, text="Testar", width=80, height=36, corner_radius=9, fg_color=C["accent"],
                      hover_color=C["accent_hover"], text_color=C["on_accent"], font=font(13, "bold"),
                      command=self.test_key).grid(row=0, column=1, padx=(8, 0))
        secondary_button(row, "Pegar chave ↗", lambda: webbrowser.open("https://www.iloveapi.com/user/projects"),
                         height=36).grid(row=0, column=2, padx=(8, 0))
        self.key_status = label(k, "", 12, color="muted")
        self.key_status.grid(row=3, column=0, sticky="w", padx=16, pady=(6, 14))

        # --- pasta
        p = card(self)
        p.grid(row=3, column=0, sticky="ew", padx=6, pady=(12, 0))
        p.grid_columnconfigure(0, weight=1)
        label(p, "📂  Onde salvar os arquivos", 15, "bold").grid(row=0, column=0, sticky="w", padx=16, pady=(14, 8))
        row = ctk.CTkFrame(p, fg_color="transparent")
        row.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 10))
        row.grid_columnconfigure(0, weight=1)
        self.out = tk.StringVar(value=cfg["output_dir"])
        self.out.trace_add("write", lambda *a: self._save("output_dir", self.out.get().strip()))
        ctk.CTkEntry(row, textvariable=self.out, **entry).grid(row=0, column=0, sticky="ew")
        secondary_button(row, "Escolher", self.pick_dir, height=36).grid(row=0, column=1, padx=(8, 0))
        secondary_button(row, "Abrir", app.open_output, height=36, width=70).grid(row=0, column=2, padx=(8, 0))
        self.open_done = tk.BooleanVar(value=cfg["open_when_done"])
        ctk.CTkSwitch(p, text="Abrir a pasta automaticamente quando terminar", variable=self.open_done,
                      progress_color=C["accent"], font=font(13), text_color=C["text"],
                      command=lambda: self._save("open_when_done", self.open_done.get())).grid(
            row=2, column=0, sticky="w", padx=16, pady=(0, 14))

        # --- aparência
        a = card(self)
        a.grid(row=4, column=0, sticky="ew", padx=6, pady=(12, 0))
        label(a, "🎨  Aparência", 15, "bold").grid(row=0, column=0, sticky="w", padx=16, pady=(14, 8))
        label(a, "Tema", 12, color="muted").grid(row=1, column=0, sticky="w", padx=16)
        Pills(a, list(THEMES), cfg["theme"] if cfg["theme"] in THEMES else "Sistema",
              command=self.change_theme).grid(row=2, column=0, sticky="w", padx=16, pady=(4, 14))

        current = cfg.get("accent", DEFAULT_ACCENT).lower()
        name = next((n for n, c in PRESETS.items() if c == current), "Personalizada")
        label(a, f"Cor de destaque: {name}", 12, color="muted").grid(row=3, column=0, sticky="w", padx=16)
        swatches = ctk.CTkFrame(a, fg_color="transparent")
        swatches.grid(row=4, column=0, sticky="w", padx=16, pady=(6, 16))
        for n, color in PRESETS.items():
            on = color == current
            cell = ctk.CTkFrame(swatches, fg_color="transparent")
            cell.pack(side="left", padx=(0, 10))
            # selecionada = anel em volta (sem texto, para a bolinha não esticar)
            ring = ctk.CTkFrame(cell, width=46, height=46, corner_radius=23, fg_color="transparent",
                                border_width=2 if on else 0, border_color=C["text"])
            ring.pack()
            ring.pack_propagate(False)
            ctk.CTkButton(ring, text="", width=36, height=36, corner_radius=18, border_width=0,
                          fg_color=color, hover_color=_mix(color, "#000000", 0.15),
                          command=lambda c=color: self.app.set_accent(c)).place(relx=0.5, rely=0.5, anchor="center")
            label(cell, n, 11, color="text" if on else "muted", anchor="center").pack(pady=(3, 0))
        cell = ctk.CTkFrame(swatches, fg_color="transparent")
        cell.pack(side="left", padx=(6, 0))
        custom = name == "Personalizada"
        ring = ctk.CTkFrame(cell, width=46, height=46, corner_radius=23, fg_color="transparent",
                            border_width=2 if custom else 0, border_color=C["text"])
        ring.pack()
        ring.pack_propagate(False)
        ctk.CTkButton(ring, text="" if custom else "＋", width=36, height=36, corner_radius=18,
                      fg_color=current if custom else C["hover"], hover_color=C["border"],
                      border_width=0, text_color=C["text"], font=font(15, "bold"),
                      command=self.pick_color).place(relx=0.5, rely=0.5, anchor="center")
        label(cell, "Personalizar", 11, color="text" if custom else "muted", anchor="center").pack(pady=(3, 0))

    def _save(self, key, value):
        self.app.cfg[key] = value
        self.app.save_config()

    def _save_key(self):
        self._save("public_key", self.key.get().strip())
        self.app.api = None
        self.key_status.configure(text="")

    def pick_dir(self):
        d = filedialog.askdirectory(initialdir=self.out.get() or os.path.expanduser("~"))
        if d:
            self.out.set(os.path.normpath(d))

    def change_theme(self, value):
        self._save("theme", value)
        ctk.set_appearance_mode(THEMES[value])

    def pick_color(self):
        from tkinter import colorchooser
        _, color = colorchooser.askcolor(color=self.app.cfg.get("accent", DEFAULT_ACCENT),
                                         title="Escolha a cor de destaque", parent=self)
        if color:
            self.app.set_accent(color.lower())

    def test_key(self):
        self.key_status.configure(text="Testando...", text_color=C["muted"])

        def work():
            try:
                credits = self.app.get_api().test()
                msg = "✓ Chave funcionando!" + (f" Créditos restantes: {credits}" if credits is not None else "")
                self.app.ui(self.key_status.configure, text=msg, text_color=C["ok"])
            except Exception as e:
                self.app.ui(self.key_status.configure, text=f"✕ {e}", text_color=C["err"])

        threading.Thread(target=work, daemon=True).start()


# ================================================================ menu lateral
class Sidebar(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color=C["side"], corner_radius=0, width=236)
        self.pack_propagate(False)
        self.app, self.buttons = app, {}

        brand = ctk.CTkFrame(self, fg_color="transparent")
        brand.pack(fill="x", padx=20, pady=(24, 22))
        if os.path.exists(ICON_PNG):
            from PIL import Image
            self._logo = ctk.CTkImage(Image.open(ICON_PNG), size=(40, 40))
            ctk.CTkLabel(brand, text="", image=self._logo, width=40, height=40).pack(side="left")
        else:
            ctk.CTkLabel(brand, text="▦", width=40, height=40, corner_radius=12, fg_color=C["soft"],
                         text_color=C["accent_text"], font=font(18)).pack(side="left")
        names = ctk.CTkFrame(brand, fg_color="transparent")
        names.pack(side="left", padx=(10, 0))
        label(names, "Utilidades", 17, "bold").pack(anchor="w")
        label(names, "PDFs, fotos e downloads", 11, color="muted").pack(anchor="w")

        for key, icon, text in [("pdf", "📄", "PDF e documentos"), ("img", "🖼", "Imagens"),
                                ("dl", "🎬", "Vídeos e músicas")]:
            self._nav(key, icon, text).pack(fill="x", padx=12, pady=2)

        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", padx=12, pady=16)
        for icon, text, cmd in [("📂", "Meus arquivos", app.open_output), ("📋", "Registro", app.show_log)]:
            self._button(bottom, icon, text, cmd).pack(fill="x", pady=2)
        b = self._button(bottom, "⚙", "Configurações", lambda: app.show("settings"))
        b.pack(fill="x", pady=2)
        self.buttons["settings"] = b

    def _button(self, master, icon, text, command):
        return ctk.CTkButton(master, text=f"{icon}   {text}", anchor="w", height=42, corner_radius=10,
                             fg_color="transparent", hover_color=C["hover"], text_color=C["text"],
                             font=font(14), command=command)

    def _nav(self, key, icon, text):
        b = self._button(self, icon, text, lambda: self.app.show(key))
        self.buttons[key] = b
        return b

    def select(self, key):
        for k, b in self.buttons.items():
            on = k == key
            b.configure(fg_color=C["soft"] if on else "transparent", text_color=C["accent_text"] if on else C["text"],
                        font=font(14, "bold" if on else "normal"))


# ======================================================================== app
class App(ctk.CTk):
    def __init__(self):
        super().__init__(fg_color=C["bg"])
        self.cfg = load_config()
        self.api = None
        self.thumb_cache = {}  # (caminho, data de modificação, página) -> (CTkImage, info, tamanho)
        self.logs = []
        self._logwin = self._logbox = None
        self._queue = queue.Queue()

        self.title("Utilidades")
        set_window_icon(self)
        self.geometry("1280x820")
        self.minsize(1120, 720)
        ctk.set_appearance_mode(THEMES.get(self.cfg["theme"], "system"))
        self.cfg["accent"] = apply_accent(self.cfg.get("accent", DEFAULT_ACCENT))

        self.grid_columnconfigure(2, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._parts = []
        self.build_ui("pdf" if self.cfg["public_key"] else "settings")
        self.log("App aberto." + ("" if HAS_DND else " (arrastar arquivos indisponível)"))
        self.after(100, self._drain)

    def build_ui(self, start_page):
        self.sidebar = Sidebar(self, self)
        self.sidebar.grid(row=0, column=0, sticky="ns")
        sep = ctk.CTkFrame(self, width=1, fg_color=C["border"], corner_radius=0)
        sep.grid(row=0, column=1, sticky="ns")
        content = ctk.CTkFrame(self, fg_color="transparent")
        content.grid(row=0, column=2, sticky="nsew", padx=28, pady=24)
        content.grid_columnconfigure(0, weight=1)
        content.grid_rowconfigure(0, weight=1)
        self._parts = [self.sidebar, sep, content]
        self.pages = {
            "pdf": ToolsPage(content, self, "PDF e documentos", "O que você quer fazer?", tools.PDF_TOOLS, "PDF"),
            "img": ToolsPage(content, self, "Imagens", "O que você quer fazer?", tools.IMG_TOOLS, "Imagens"),
            "dl": DownloadPage(content, self),
            "settings": SettingsPage(content, self),
        }
        self.current = None
        self.show(start_page)

    def set_accent(self, color):
        """Troca a cor de destaque: recalcula a paleta e remonta a interface (fica na página atual)."""
        self.cfg["accent"] = apply_accent(color)
        self.save_config()

        def rebuild():  # espera a animação do clique terminar antes de destruir o botão clicado
            page = self.current or "settings"
            for part in self._parts:
                part.destroy()
            # as miniaturas em cache ficam presas às telas antigas (o CTkImage avisa cada tela que o usou)
            self.thumb_cache.clear()
            self.build_ui(page)

        self.after(150, rebuild)

    def show(self, key):
        page = self.pages[key]
        if key == self.current:
            if isinstance(page, ToolsPage):  # clicar de novo no menu volta para os cartões
                page.show_home()
            return
        for p in self.pages.values():
            p.grid_remove()
        page.grid(row=0, column=0, sticky="nsew")
        self.current = key
        self.sidebar.select(key)

    # ----- execução segura de código de UI vindo de threads
    def ui(self, fn, *args, **kwargs):
        self._queue.put((fn, args, kwargs))

    def _drain(self):
        try:
            while True:
                fn, args, kwargs = self._queue.get_nowait()
                try:
                    fn(*args, **kwargs)
                except tk.TclError:
                    pass  # widget já não existe (ex.: interface remontada ao trocar a cor)
        except queue.Empty:
            pass
        self.after(100, self._drain)

    # ----- registro técnico (janela separada)
    def log(self, msg):
        self.logs.append(msg)
        if self._logbox is not None and self._logwin.winfo_exists():
            self._logbox.configure(state="normal")
            self._logbox.insert("end", msg + "\n")
            self._logbox.see("end")
            self._logbox.configure(state="disabled")

    def show_log(self):
        if self._logwin is not None and self._logwin.winfo_exists():
            self._logwin.lift()
            return
        w = ctk.CTkToplevel(self, fg_color=C["bg"])
        w.title("Registro")
        set_window_icon(w)
        w.geometry("780x420")
        box = ctk.CTkTextbox(w, font=("Consolas", 12), fg_color=C["card"], text_color=C["text"], corner_radius=10)
        box.pack(fill="both", expand=True, padx=14, pady=14)
        box.insert("end", "\n".join(self.logs) + "\n")
        box.see("end")
        box.configure(state="disabled")
        self._logwin, self._logbox = w, box
        w.after(150, w.lift)

    def get_api(self):
        if self.api is None or self.api.public_key != self.cfg["public_key"]:
            self.api = ILoveAPI(self.cfg["public_key"])
        return self.api

    def save_config(self):
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(self.cfg, f, indent=2, ensure_ascii=False)

    def open_output(self):
        d = self.cfg["output_dir"]
        os.makedirs(d, exist_ok=True)
        os.startfile(d)


if __name__ == "__main__":
    App().mainloop()
