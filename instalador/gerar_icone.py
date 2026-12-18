"""Gera icon.ico e icon.png do app: grade de 4 blocos (um em losango) sobre quadrado grafite.

Cor neutra de propósito: combina com qualquer cor de destaque escolhida nas Configurações.
Uso: .venv\\Scripts\\python instalador\\gerar_icone.py
"""
import os

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = 1024  # desenha grande e reduz (bordas suaves)


def make():
    # fundo: degradê grafite vertical, cantos arredondados
    grad = Image.new("RGBA", (S, S))
    top, bottom = (66, 74, 89), (30, 34, 42)
    d = ImageDraw.Draw(grad)
    for y in range(S):
        k = y / (S - 1)
        d.line([(0, y), (S, y)], fill=tuple(round(a + (b - a) * k) for a, b in zip(top, bottom)) + (255,))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((40, 40, S - 40, S - 40), radius=210, fill=255)
    icon = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    icon.paste(grad, mask=mask)

    # 4 blocos: 3 quadrados arredondados + 1 losango (canto superior direito)
    tile, gap = 250, 64
    x0 = y0 = (S - (2 * tile + gap)) // 2
    glyph = Image.new("L", (S, S), 0)
    g = ImageDraw.Draw(glyph)
    for cx, cy in [(x0, y0), (x0, y0 + tile + gap), (x0 + tile + gap, y0 + tile + gap)]:
        g.rounded_rectangle((cx, cy, cx + tile, cy + tile), radius=58, fill=255)
    diamond = Image.new("L", (S, S), 0)
    dx, dy = x0 + tile + gap, y0
    ImageDraw.Draw(diamond).rounded_rectangle((dx + 22, dy + 22, dx + tile - 22, dy + tile - 22), radius=50, fill=255)
    diamond = diamond.rotate(45, center=(dx + tile / 2, dy + tile / 2), resample=Image.BICUBIC)
    glyph = ImageChops.lighter(glyph, diamond)

    # sombra discreta + blocos brancos
    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    shadow.putalpha(glyph.point(lambda v: v * 0.45).filter(ImageFilter.GaussianBlur(18)).transform(
        (S, S), Image.AFFINE, (1, 0, 0, 0, 1, -14)))
    icon = Image.alpha_composite(icon, Image.composite(shadow, Image.new("RGBA", (S, S)), mask))
    white = Image.new("RGBA", (S, S), (246, 247, 250, 255))
    icon = Image.composite(white, icon, glyph)

    icon.resize((256, 256), Image.LANCZOS).save(os.path.join(ROOT, "icon.png"))
    icon.save(os.path.join(ROOT, "icon.ico"),
              sizes=[(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("icon.ico e icon.png gerados em", ROOT)


if __name__ == "__main__":
    make()
