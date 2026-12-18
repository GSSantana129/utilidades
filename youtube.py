"""Downloads de vídeo/áudio com yt-dlp (YouTube, Instagram, TikTok, X...) e músicas de links do Spotify."""
import os
import re
import shutil
import sys

import yt_dlp

import spotify

APP_DIR = os.path.dirname(os.path.abspath(__file__))
BIN_DIR = os.path.join(APP_DIR, "bin")

QUALITIES = {
    # rótulo: (format, format_sort)
    "Vídeo - melhor qualidade (até 4K)": ("bv*+ba/b", []),
    "Vídeo - 1080p (abre em qualquer lugar)": ("bv*+ba/b", ["res:1080", "vcodec:h264", "acodec:m4a"]),
    "Vídeo - 720p (arquivo menor)": ("bv*+ba/b", ["res:720", "vcodec:h264", "acodec:m4a"]),
    "Só áudio - MP3": ("bestaudio/best", []),
}


def ensure_tools():
    """Garante ffmpeg em ./bin e o deno (runtime JS que o YouTube exige) no PATH."""
    scripts = os.path.dirname(sys.executable)  # .venv\Scripts (onde o pip instalou deno.exe)
    if scripts not in os.environ.get("PATH", ""):
        os.environ["PATH"] = scripts + os.pathsep + os.environ.get("PATH", "")

    ffmpeg = os.path.join(BIN_DIR, "ffmpeg.exe")
    if not os.path.exists(ffmpeg):
        import imageio_ffmpeg
        os.makedirs(BIN_DIR, exist_ok=True)
        shutil.copy2(imageio_ffmpeg.get_ffmpeg_exe(), ffmpeg)
    return ffmpeg


def safe_name(text):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", text).strip(" .") or "sem nome"


def _base_opts(ffmpeg, on_progress, log):
    def hook(d):
        if not on_progress:
            return
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            done = d.get("downloaded_bytes") or 0
            speed = d.get("speed") or 0
            on_progress(done / total if total else None,
                        f"{os.path.basename(d.get('filename', ''))[:60]}  "
                        f"{done / 1e6:.1f}/{total / 1e6:.1f} MB  {speed / 1e6:.1f} MB/s")
        elif d["status"] == "finished":
            on_progress(1.0, "Download concluído, finalizando...")

    def pp_hook(d):
        if d["status"] == "started" and on_progress:
            nomes = {"Merger": "Juntando vídeo e áudio...", "ExtractAudio": "Convertendo para MP3..."}
            on_progress(None, nomes.get(d.get("postprocessor"), "Finalizando..."))

    class Logger:
        def debug(self, msg):
            if msg.startswith("[download] Destination") or msg.startswith("[Merger]"):
                log(msg)

        def info(self, msg):
            pass

        def warning(self, msg):
            log("Aviso: " + msg)

        def error(self, msg):
            log(msg)

    return {
        "ffmpeg_location": ffmpeg,
        "windowsfilenames": True,
        "progress_hooks": [hook],
        "postprocessor_hooks": [pp_hook],
        "logger": Logger(),
        "noprogress": True,
        "retries": 5,
        "concurrent_fragment_downloads": 4,
    }


def _mp3_postprocessors():
    return [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "0"}]


def download(urls, quality, out_dir, playlist=False, on_progress=None, log=lambda m: None):
    ffmpeg = ensure_tools()
    os.makedirs(out_dir, exist_ok=True)
    spotify_urls = [u for u in urls if spotify.is_spotify(u)]
    other_urls = [u for u in urls if u not in spotify_urls]
    failures = 0

    if other_urls:
        fmt, sort = QUALITIES[quality]
        opts = {**_base_opts(ffmpeg, on_progress, log), "format": fmt, "format_sort": sort,
                "outtmpl": os.path.join(out_dir, "%(title)s.%(ext)s"), "noplaylist": not playlist}
        if quality.startswith("Só áudio"):
            opts["postprocessors"] = _mp3_postprocessors() + [{"key": "FFmpegMetadata"}]
        else:
            opts["merge_output_format"] = "mp4"
        with yt_dlp.YoutubeDL(opts) as ydl:
            if ydl.download(other_urls):
                failures += 1

    for url in spotify_urls:
        failures += download_spotify(url, out_dir, ffmpeg, on_progress, log)

    if failures:
        raise RuntimeError(f"{failures} download(s) falharam (veja o registro).")


def download_spotify(url, out_dir, ffmpeg, on_progress=None, log=lambda m: None):
    """Baixa uma música/álbum/playlist do Spotify como MP3. Retorna quantas músicas falharam."""
    if on_progress:
        on_progress(None, "Lendo o link do Spotify...")
    info = spotify.read(url)
    tracks = info["tracks"]
    if not tracks:
        raise RuntimeError("Esse link do Spotify não tem músicas disponíveis.")
    if info["kind"] != "track":  # álbum/playlist vai para uma pasta com o nome dele
        out_dir = os.path.join(out_dir, safe_name(info["name"]))
        os.makedirs(out_dir, exist_ok=True)
        log(f"Spotify: “{info['name']}” com {len(tracks)} música(s)")
        if info["kind"] == "playlist" and len(tracks) >= 100:
            log("Aviso: o Spotify só mostra as 100 primeiras músicas de uma playlist sem login; "
                "as demais não serão baixadas.")

    failures = 0
    for i, t in enumerate(tracks, 1):
        name = safe_name(f"{t['artist']} - {t['title']}" if t["artist"] else t["title"])
        final = os.path.join(out_dir, name + ".mp3")
        prefix = f"Música {i} de {len(tracks)}: " if len(tracks) > 1 else ""
        if os.path.exists(final):  # já baixada antes (útil para atualizar playlists)
            log(f"   {prefix}{name} (já existia, pulei)")
            continue
        try:
            if on_progress:
                on_progress(None, f"{prefix}procurando “{name}”...")
            source = spotify.find_on_youtube(t, log)
            opts = {**_base_opts(ffmpeg, on_progress, log), "format": "bestaudio/best",
                    "outtmpl": os.path.join(out_dir, name + ".%(ext)s"), "noplaylist": True,
                    "postprocessors": _mp3_postprocessors()}
            with yt_dlp.YoutubeDL(opts) as ydl:
                if ydl.download([source]):
                    raise RuntimeError("download falhou")
            spotify.tag_mp3(final, t)
            log(f"   ✔ {prefix}{name}")
        except Exception as e:
            failures += 1
            log(f"   ✖ {prefix}{name}: {e}")
    return failures
