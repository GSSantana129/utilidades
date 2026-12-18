"""Links do Spotify: lê nome/artista/capa da página pública e acha a mesma música no YouTube Music.

O Spotify protege o áudio (DRM), então o arquivo baixado vem do YouTube Music; daqui saem só
as informações (título, artista, álbum, capa) para achar a faixa certa e etiquetar o MP3.
"""
import json
import re
import urllib.parse

import requests
import yt_dlp

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"}
LINK_RE = re.compile(r"(?:open\.spotify\.com/(?:intl-[a-z-]+/)?|spotify:)(track|album|playlist)[/:]([A-Za-z0-9]+)")


def is_spotify(url):
    return "spotify.com" in url or "spotify.link" in url or url.startswith("spotify:")


def _cover_url(entity):
    imgs = (entity.get("visualIdentity") or {}).get("image") or []
    if not imgs:
        return None
    url = max(imgs, key=lambda i: i.get("maxWidth") or 0)["url"]
    return url.replace("ab67616d00001e02", "ab67616d0000b273")  # troca a capa 300px pela de 640px


def _embed(kind, id_):
    r = requests.get(f"https://open.spotify.com/embed/{kind}/{id_}", headers=HEADERS, timeout=30)
    r.raise_for_status()
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', r.text, re.S)
    if not m:
        raise RuntimeError("Não consegui ler as informações desse link do Spotify.")
    return json.loads(m.group(1))["props"]["pageProps"]["state"]["data"]["entity"]


def read(url):
    """Retorna {"kind", "name", "tracks": [{title, artist, duration, album, cover}]}."""
    if "spotify.link" in url:  # link curto do app do celular
        url = requests.get(url, headers=HEADERS, timeout=30, allow_redirects=True).url
    m = LINK_RE.search(url)
    if not m:
        raise RuntimeError("Link do Spotify não reconhecido (precisa ser de música, álbum ou playlist).")
    kind, id_ = m.groups()
    ent = _embed(kind, id_)
    name = ent.get("name") or ent.get("title") or "Spotify"

    if kind == "track":
        tracks = [{"title": ent.get("title") or ent.get("name"),
                   "artist": ", ".join(a["name"] for a in ent.get("artists") or []),
                   "duration": (ent.get("duration") or 0) / 1000, "album": None,
                   "cover": _cover_url(ent), "id": id_}]
    else:
        cover = _cover_url(ent) if kind == "album" else None
        tracks = [{"title": t.get("title"), "artist": t.get("subtitle") or "",
                   "duration": (t.get("duration") or 0) / 1000,
                   "album": name if kind == "album" else None, "cover": cover,
                   "id": (t.get("uri") or "").rsplit(":", 1)[-1]}
                  for t in ent.get("trackList") or [] if t.get("title")]
    return {"kind": kind, "name": name, "tracks": tracks}


def track_cover(track):
    """Playlists não trazem a capa de cada música; busca na página da própria faixa."""
    if track.get("cover") or not track.get("id"):
        return track.get("cover")
    try:
        return _cover_url(_embed("track", track["id"]))
    except Exception:
        return None


def find_on_youtube(track, log=lambda m: None):
    """Procura a música no YouTube Music e escolhe a versão com a duração mais parecida."""
    query = f"{track['artist']} {track['title']}".strip()
    search = "https://music.youtube.com/search?q=" + urllib.parse.quote(query) + "#songs"
    opts = {"extract_flat": "in_playlist", "playlistend": 5, "quiet": True, "no_warnings": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        try:
            entries = ydl.extract_info(search, download=False).get("entries") or []
        except Exception:
            entries = []
        candidates = [e["url"] for e in entries if e.get("url")][:3]
        if not candidates:
            return f"ytsearch1:{query} audio"
        if not track.get("duration"):
            return candidates[0]
        for url in candidates:  # confere a duração para não pegar versão ao vivo/remix
            try:
                info = ydl.extract_info(url, download=False, process=False)
            except Exception:
                continue
            if abs((info.get("duration") or 0) - track["duration"]) <= 10:
                return url
    log(f"Aviso: não achei versão com a mesma duração de “{track['title']}”, baixando a mais parecida.")
    return candidates[0]


def tag_mp3(path, track):
    """Grava título, artista, álbum e capa no MP3."""
    from mutagen.id3 import APIC, ID3, TALB, TIT2, TPE1
    from mutagen.mp3 import MP3

    audio = MP3(path, ID3=ID3)
    if audio.tags is None:
        audio.add_tags()
    tags = audio.tags
    for frame in ("TIT2", "TPE1", "TALB", "APIC"):
        tags.delall(frame)
    tags.add(TIT2(encoding=3, text=track["title"]))
    if track.get("artist"):
        tags.add(TPE1(encoding=3, text=track["artist"]))
    if track.get("album"):
        tags.add(TALB(encoding=3, text=track["album"]))
    cover = track_cover(track)
    if cover:
        try:
            data = requests.get(cover, headers=HEADERS, timeout=30).content
            tags.add(APIC(encoding=3, mime="image/jpeg", type=3, desc="Capa", data=data))
        except Exception:
            pass
    audio.save()
