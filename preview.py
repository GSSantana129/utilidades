"""Gera miniaturas de PDFs (primeira página) e imagens para a prévia do app."""
import os

try:
    from PIL import Image, ImageOps
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()  # fotos .heic do iPhone
    except Exception:
        pass
except Exception:
    Image = None

try:
    import pypdfium2 as pdfium
except Exception:
    pdfium = None

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".heic", ".heif"}
BOX = 260  # tamanho da caixa da prévia (px lógicos)
RENDER = BOX * 2  # renderiza maior para ficar nítido em telas com zoom


def _on_checkerboard(img):
    """Imagens com transparência (ex.: fundo removido) ganham o xadrez clássico atrás."""
    if img.getextrema()[3][0] == 255:
        return img
    tile = 12
    bg = Image.new("RGBA", img.size, "#ffffff")
    d = Image.new("RGBA", (tile, tile), "#d9d9d9")
    for y in range(0, img.size[1], tile):
        for x in range((y // tile % 2) * tile, img.size[0], tile * 2):
            bg.paste(d, (x, y))
    bg.alpha_composite(img)
    return bg


def human_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def page_count(path):
    """Quantas páginas o PDF tem (1 para qualquer outra coisa ou PDF que não abre)."""
    if not (pdfium and path.lower().endswith(".pdf")):
        return 1
    try:
        pdf = pdfium.PdfDocument(path)
        try:
            return max(1, len(pdf))
        finally:
            pdf.close()
    except Exception:
        return 1


def make_thumbnail(path, page=0):
    """Retorna (PIL.Image | None, texto de informações). Roda fora da thread da interface."""
    page = page or 0
    name = os.path.basename(path)
    try:
        info = [name, human_size(os.path.getsize(path))]
    except OSError:
        return None, f"{name}\n(arquivo não encontrado)"
    ext = os.path.splitext(path)[1].lower()
    img = None
    try:
        if ext == ".pdf" and pdfium:
            pdf = pdfium.PdfDocument(path)
            try:
                pages = len(pdf)
                pg = pdf[min(page, pages - 1)]
                scale = RENDER / max(pg.get_size())
                # borda cinza para a folha branca não sumir no fundo branco
                img = ImageOps.expand(pg.render(scale=scale).to_pil().convert("RGB"), border=2, fill="#c9c9d1")
            finally:
                pdf.close()
            info.append(f"página {page + 1} de {pages}" if pages > 1 else "1 página")
        elif Image and ext in IMAGE_EXTS:
            with Image.open(path) as im:
                w, h = im.size
                im.draft("RGB", (RENDER, RENDER))  # JPEG grande abre bem mais rápido
                img = ImageOps.exif_transpose(im)
                img.thumbnail((RENDER, RENDER))
                img = _on_checkerboard(img.convert("RGBA"))
            info.append(f"{w} × {h} px")
        else:
            info.append("(sem prévia para esse tipo)")
    except Exception as e:
        msg = str(e).lower()
        info.append("(PDF com senha, sem prévia)" if "password" in msg else "(não consegui gerar a prévia)")
        img = None
    return img, "\n".join(info)


def display_size(img_or_size, box=BOX):
    """Tamanho para exibir dentro da caixa box x box mantendo a proporção."""
    w, h = getattr(img_or_size, "size", img_or_size)
    s = box / max(w, h)
    return max(1, round(w * s)), max(1, round(h * s))
