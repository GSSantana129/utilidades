"""Catálogo das ferramentas mostradas no app.

Cada ferramenta:
  id      -> nome da tool na iLoveAPI
  name    -> rótulo no app
  desc    -> explicação curta
  exts    -> extensões aceitas
  min     -> mínimo de arquivos (padrão 1)
  fields  -> opções (Field); chaves que começam com "_" não vão direto pra API
  fixed   -> parâmetros fixos enviados sempre
  build   -> função opcional (valores) -> params (substitui o padrão)
  per_file-> função opcional (valores) -> dict aplicado a cada arquivo (rotate, password)
"""
from dataclasses import dataclass, field


@dataclass
class Field:
    key: str
    label: str
    kind: str = "text"          # text | int | password | check | choice
    default: object = ""
    options: list = field(default_factory=list)  # [(rótulo, valor)] para choice
    optional: bool = False      # campo vazio não é enviado


PDF = [".pdf"]
OFFICE = [".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods", ".odp", ".rtf"]
IMAGES = [".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".heic", ".svg"]

ROTATE = Field("_rotate", "Girar", "choice", 90,
               [("90° para a direita", 90), ("180° (de cabeça pra baixo)", 180), ("90° para a esquerda", 270)])
LEVEL = Field("compression_level", "Nível", "choice", "recommended",
              [("Recomendado", "recommended"), ("Extremo (arquivo bem menor)", "extreme"),
               ("Leve (mantém mais qualidade)", "low")])
POS_V = [("Embaixo", "bottom"), ("No meio", "middle"), ("Em cima", "top")]
POS_H = [("Centro", "center"), ("Esquerda", "left"), ("Direita", "right")]

PDF_TOOLS = [
    dict(id="merge", name="Juntar PDFs", exts=PDF, min=2,
         desc="Junta vários PDFs em um só, na ordem da lista (use ↑ ↓ para reordenar)."),
    dict(id="split", name="Separar páginas", exts=PDF,
         desc="Tira páginas de um PDF. Cada intervalo vira um PDF separado (ou um só, se marcar a opção).",
         fields=[Field("ranges", "Páginas (ex.: 1-3,5,8-10)", "text", "1"),
                 Field("merge_after", "Juntar tudo num PDF só", "check", False)],
         fixed={"split_mode": "ranges"}),
    dict(id="split", name="Remover páginas", exts=PDF,
         desc="Apaga páginas de um PDF e devolve o resto.",
         fields=[Field("remove_pages", "Páginas a remover (ex.: 2,5-7)", "text", "")],
         fixed={"split_mode": "remove_pages"}),
    dict(id="compress", name="Comprimir PDF", exts=PDF,
         desc="Diminui o tamanho do PDF (bom pra mandar por e-mail/WhatsApp).", fields=[LEVEL]),
    dict(id="officepdf", name="Office → PDF", exts=OFFICE,
         desc="Converte documentos do Office em PDF. Vários arquivos = vários PDFs."),
    dict(id="pdfjpg", name="PDF → JPG", exts=PDF,
         desc="Transforma cada página do PDF em imagem, ou extrai as fotos que estão dentro dele.",
         fields=[Field("pdfjpg_mode", "Modo", "choice", "pages",
                       [("Cada página vira uma imagem", "pages"), ("Extrair as imagens do PDF", "extract")])]),
    dict(id="imagepdf", name="Imagens → PDF", exts=[".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff", ".webp"],
         desc="Junta fotos/prints num PDF (na ordem da lista).",
         fields=[Field("pagesize", "Tamanho da página", "choice", "fit",
                       [("Do tamanho da imagem", "fit"), ("A4", "A4"), ("Carta", "letter")]),
                 Field("orientation", "Orientação", "choice", "portrait",
                       [("Retrato", "portrait"), ("Paisagem", "landscape")]),
                 Field("margin", "Margem (px)", "int", 0),
                 Field("merge_after", "Tudo num PDF só", "check", True)]),
    dict(id="rotate", name="Girar PDF", exts=PDF,
         desc="Gira todas as páginas do PDF.", fields=[ROTATE],
         per_file=lambda v: {"rotate": v["_rotate"]}),
    dict(id="protect", name="Colocar senha", exts=PDF,
         desc="Protege o PDF com senha para abrir.",
         fields=[Field("password", "Senha", "password", "")]),
    dict(id="unlock", name="Tirar senha", exts=PDF,
         desc="Remove a senha/restrições de um PDF (se pedir senha pra abrir, informe abaixo).",
         fields=[Field("_password", "Senha atual (se tiver)", "password", "", optional=True)],
         per_file=lambda v: {"password": v["_password"]} if v["_password"] else {}),
    dict(id="pagenumber", name="Numerar páginas", exts=PDF,
         desc="Coloca número nas páginas. No texto, {n} = número da página e {p} = total.",
         fields=[Field("text", "Texto", "text", "{n}"),
                 Field("vertical_position", "Posição vertical", "choice", "bottom", [POS_V[0], POS_V[2]]),
                 Field("horizontal_position", "Posição horizontal", "choice", "center", POS_H),
                 Field("starting_number", "Começar do número", "int", 1),
                 Field("font_size", "Tamanho da fonte", "int", 12)]),
    dict(id="watermark", name="Marca d'água", exts=PDF,
         desc="Escreve um texto por cima das páginas (ex.: CONFIDENCIAL, CÓPIA).",
         fields=[Field("text", "Texto", "text", "CONFIDENCIAL"),
                 Field("vertical_position", "Posição vertical", "choice", "middle", POS_V),
                 Field("horizontal_position", "Posição horizontal", "choice", "center", POS_H),
                 Field("rotation", "Inclinação (graus)", "int", 45),
                 Field("font_size", "Tamanho da fonte", "int", 48),
                 Field("transparency", "Opacidade (1-100)", "int", 40),
                 Field("font_color", "Cor (hex)", "text", "#888888")],
         fixed={"mode": "text"}),
    dict(id="pdfocr", name="OCR (PDF escaneado → texto)", exts=PDF,
         desc="Reconhece o texto de PDFs escaneados/fotografados, deixando dá pra copiar e pesquisar.",
         fields=[Field("_lang", "Idioma do documento", "choice", "por",
                       [("Português", "por"), ("Inglês", "eng"), ("Espanhol", "spa")])],
         build=lambda v: {"ocr_languages": [v["_lang"]]}),
    dict(id="repair", name="Consertar PDF", exts=PDF,
         desc="Tenta recuperar um PDF corrompido que não abre direito."),
]

IMG_TOOLS = [
    dict(id="compressimage", name="Comprimir imagem", exts=IMAGES,
         desc="Diminui o tamanho das imagens mantendo boa qualidade.", fields=[LEVEL]),
    dict(id="resizeimage", name="Redimensionar", exts=IMAGES,
         desc="Muda o tamanho das imagens por porcentagem ou por pixels.",
         fields=[Field("resize_mode", "Modo", "choice", "percentage",
                       [("Porcentagem", "percentage"), ("Pixels", "pixels")]),
                 Field("percentage", "Porcentagem (%)", "int", 50),
                 Field("pixels_width", "Largura (px)", "int", 1080),
                 Field("pixels_height", "Altura (px)", "int", 1080),
                 Field("maintain_ratio", "Manter proporção", "check", True),
                 Field("no_enlarge_if_smaller", "Não aumentar se for menor", "check", True)],
         build=lambda v: {k: v[k] for k in (
             ["resize_mode", "percentage"] if v["resize_mode"] == "percentage" else
             ["resize_mode", "pixels_width", "pixels_height", "maintain_ratio", "no_enlarge_if_smaller"])}),
    dict(id="convertimage", name="Converter formato", exts=IMAGES,
         desc="Converte imagens (inclusive HEIC do iPhone) para JPG, PNG ou GIF.",
         fields=[Field("to", "Converter para", "choice", "jpg",
                       [("JPG", "jpg"), ("PNG", "png"), ("GIF", "gif"), ("GIF animado (junta todas)", "gif_animation")])]),
    dict(id="removebackgroundimage", name="Remover fundo", exts=IMAGES,
         desc="Tira o fundo da imagem automaticamente (gera PNG transparente)."),
    dict(id="upscaleimage", name="Aumentar resolução", exts=IMAGES,
         desc="Aumenta a resolução com IA (fotos pequenas/pixeladas).",
         fields=[Field("multiplier", "Aumentar", "choice", 2, [("2x", 2), ("4x", 4)])]),
    dict(id="rotateimage", name="Girar imagem", exts=IMAGES,
         desc="Gira as imagens.", fields=[ROTATE],
         per_file=lambda v: {"rotate": v["_rotate"]}),
    dict(id="cropimage", name="Cortar imagem", exts=IMAGES,
         desc="Corta um retângulo da imagem. X/Y = canto superior esquerdo do corte, em pixels.",
         fields=[Field("x", "X (px)", "int", 0), Field("y", "Y (px)", "int", 0),
                 Field("width", "Largura (px)", "int", 500), Field("height", "Altura (px)", "int", 500)]),
    dict(id="watermarkimage", name="Marca d'água", exts=IMAGES,
         desc="Escreve um texto (ex.: seu @) por cima das imagens.",
         fields=[Field("_text", "Texto", "text", "@meuperfil"),
                 Field("_gravity", "Posição", "choice", "SouthEast",
                       [("Canto inferior direito", "SouthEast"), ("Canto inferior esquerdo", "SouthWest"),
                        ("Centro", "Center"), ("Embaixo no meio", "South"), ("Em cima no meio", "North"),
                        ("Canto superior direito", "NorthEast"), ("Canto superior esquerdo", "NorthWest")]),
                 Field("_size", "Tamanho (% da largura)", "int", 30),
                 Field("_opacity", "Opacidade (0-100)", "int", 70),
                 Field("_color", "Cor (hex)", "text", "#FFFFFF")],
         build=lambda v: {"elements": [{
             "type": "text", "text": v["_text"], "gravity": v["_gravity"],
             "x_pos_percent": 0, "y_pos_percent": 0,
             "width_percent": v["_size"], "height_percent": v["_size"],
             "horizontal_adjustment_percent": 0, "vertical_adjustment_percent": 0,
             "opacity": v["_opacity"], "font_color": v["_color"], "font_size": 14,
         }]}),
    dict(id="blurfaceimage", name="Borrar rostos", exts=[e for e in IMAGES if e != ".svg"],
         desc="Detecta e borra os rostos nas fotos (privacidade).",
         fields=[Field("level", "Intensidade", "choice", "recommended",
                       [("Recomendada", "recommended"), ("Leve", "low"), ("Forte", "high")])]),
    dict(id="repairimage", name="Consertar imagem", exts=IMAGES,
         desc="Tenta recuperar uma imagem corrompida."),
]


# ícone, frase curta do cartão, e se a ordem dos arquivos importa (mostra ↑ ↓)
META = {
    "Juntar PDFs": ("🔗", "Vários PDFs viram um só", True),
    "Separar páginas": ("✂", "Tira páginas para outro PDF", False),
    "Remover páginas": ("🗑", "Apaga as páginas que não quer", False),
    "Comprimir PDF": ("📦", "Deixa o arquivo mais leve", False),
    "Office → PDF": ("📝", "Word, Excel e PowerPoint viram PDF", False),
    "PDF → JPG": ("🖼", "Cada página vira uma imagem", False),
    "Imagens → PDF": ("📄", "Junta fotos e prints num PDF", True),
    "Girar PDF": ("🔄", "Endireita páginas de lado", False),
    "Colocar senha": ("🔒", "Protege o PDF com senha", False),
    "Tirar senha": ("🔓", "Remove a senha do PDF", False),
    "Numerar páginas": ("🔢", "Coloca número nas páginas", False),
    "Marca d'água": ("💧", "Escreve um texto por cima", False),
    "OCR (PDF escaneado → texto)": ("🔍", "Deixa o texto do escaneado copiável", False),
    "Consertar PDF": ("🔧", "Recupera PDF que não abre", False),
    "Comprimir imagem": ("📦", "Deixa as fotos mais leves", False),
    "Redimensionar": ("📐", "Muda o tamanho em pixels ou %", False),
    "Converter formato": ("🔁", "HEIC, PNG, JPG ou GIF", False),
    "Remover fundo": ("✨", "Tira o fundo automaticamente", False),
    "Aumentar resolução": ("🔎", "Melhora fotos pequenas com IA", False),
    "Girar imagem": ("🔄", "Endireita fotos de lado", False),
    "Cortar imagem": ("✂", "Recorta um pedaço da foto", False),
    "Borrar rostos": ("🙈", "Esconde rostos nas fotos", False),
    "Consertar imagem": ("🔧", "Recupera imagem corrompida", False),
}
for _t in PDF_TOOLS + IMG_TOOLS:
    _t["icon"], _t["short"], _t["ordered"] = META.get(_t["name"], ("✨", "", False))


def build_params(tool: dict, values: dict) -> tuple[dict, dict]:
    """Retorna (params do process, extras por arquivo)."""
    if "build" in tool:
        params = tool["build"](values)
    else:
        params = {k: v for k, v in values.items() if not k.startswith("_")}
    params = {**tool.get("fixed", {}), **params}
    per_file = tool["per_file"](values) if "per_file" in tool else {}
    return params, per_file
