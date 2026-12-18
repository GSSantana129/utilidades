# Utilidades

App de utilidades para Windows, com interface gráfica, que junta duas coisas em um lugar só:

- **PDFs, documentos e imagens** pela [iLoveAPI](https://www.iloveapi.com/) (iLovePDF + iLoveIMG): juntar, dividir, comprimir, converter, colocar/tirar senha, girar, redimensionar imagens e mais.
- **Downloads de vídeo e música** de várias plataformas (YouTube, Instagram, TikTok, X e outras suportadas pelo [yt-dlp](https://github.com/yt-dlp/yt-dlp)). Links do Spotify também funcionam: o app lê título, artista e capa da página pública, acha a mesma faixa no YouTube Music e salva um MP3 com as tags preenchidas.

## Requisitos

- Windows
- Python 3.10+
- Uma chave pública (gratuita) da iLoveAPI, para as ferramentas de PDF/imagem: crie um projeto em <https://www.iloveapi.com/user/projects> e copie a *Public key*

## Como usar

**Jeito mais simples:** dê dois cliques em `Utilidades.bat`. Na primeira vez ele cria o ambiente (`.venv`) e instala as dependências; depois só abre o app.

**Manual:**

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python app.py
```

Na primeira abertura, vá em **Configurações** e cole a sua chave pública da iLoveAPI. Ela fica salva em `config.json`, que está no `.gitignore` e não vai para o repositório.

O `ffmpeg` (usado para juntar vídeo e áudio e converter para MP3) é copiado automaticamente para `bin/` a partir do pacote `imageio-ffmpeg`.

## Instalador

`instalador/gerar_instalador.py` gera `dist/Instalar Utilidades.exe` (com o IExpress, que já vem no Windows) e um `.zip` alternativo. O instalador não precisa de administrador: instala o Python se faltar, cria os atalhos e registra o app em "Aplicativos instalados".

```bash
.venv\Scripts\python instalador\gerar_instalador.py
```

## Estrutura

| Arquivo | O que faz |
|---|---|
| `app.py` | Interface (customtkinter) |
| `ilove_api.py` | Cliente da iLoveAPI (auth → start → upload → process → download) |
| `tools.py` | Definição das ferramentas de PDF/imagem e seus parâmetros |
| `youtube.py` | Downloads com yt-dlp |
| `spotify.py` | Leitura de links do Spotify e busca da faixa no YouTube Music |
| `preview.py` | Miniaturas dos arquivos |

## Aviso

Baixe apenas conteúdo que você tem direito de baixar e respeite os termos de uso de cada plataforma.
