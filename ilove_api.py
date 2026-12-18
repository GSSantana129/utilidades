"""Cliente mínimo da iLoveAPI (iLovePDF + iLoveIMG usam a mesma API e as mesmas chaves).

Fluxo: auth -> start/{tool} -> upload (1x por arquivo) -> process -> download.
"""
import os
import re
import time
import zipfile

import requests

BASE = "https://api.ilovepdf.com/v1"


class ILoveAPIError(Exception):
    pass


def _error_message(resp: requests.Response) -> str:
    """Extrai uma mensagem legível das respostas de erro da API."""
    try:
        data = resp.json()
    except ValueError:
        return f"HTTP {resp.status_code}: {resp.text[:300]}"

    parts = []

    def walk(obj):
        if isinstance(obj, dict):
            for k in ("message", "type"):
                if isinstance(obj.get(k), str) and obj[k] not in parts:
                    parts.append(obj[k])
            for k in ("param", "error", "errors"):
                if k in obj:
                    walk(obj[k])
        elif isinstance(obj, list):
            for i in obj:
                walk(i)
        elif isinstance(obj, str) and obj not in parts:
            parts.append(obj)

    walk(data)
    msg = " | ".join(parts) or str(data)[:300]
    if resp.status_code == 401:
        msg += " (confira a chave pública nas Configurações)"
    return f"HTTP {resp.status_code}: {msg}"


def _check(resp: requests.Response):
    if not resp.ok:
        raise ILoveAPIError(_error_message(resp))
    return resp


def _unique_path(path: str) -> str:
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    n = 2
    while os.path.exists(f"{base} ({n}){ext}"):
        n += 1
    return f"{base} ({n}){ext}"


class ILoveAPI:
    def __init__(self, public_key: str):
        self.public_key = (public_key or "").strip()
        self._token = None
        self._token_time = 0.0
        self.session = requests.Session()

    # ------------------------------------------------------------------ auth
    def _headers(self) -> dict:
        if not self.public_key:
            raise ILoveAPIError("Chave pública não configurada. Vá na aba Configurações.")
        # token dura 1h; renova com folga
        if not self._token or time.time() - self._token_time > 50 * 60:
            r = self.session.post(f"{BASE}/auth", json={"public_key": self.public_key}, timeout=30)
            if not r.ok:  # chave inválida às vezes volta como 500 genérico
                raise ILoveAPIError("Não consegui entrar na iLoveAPI. Confira se a chave pública está "
                                    f"certa (Configurações).\n\nDetalhe: {_error_message(r)}")
            self._token = r.json()["token"]
            self._token_time = time.time()
        return {"Authorization": f"Bearer {self._token}"}

    def test(self) -> int | None:
        """Valida a chave abrindo uma tarefa barata. Retorna créditos restantes (se informado)."""
        h = self._headers()
        r = _check(self.session.get(f"{BASE}/start/compress", headers=h, timeout=30))
        return r.json().get("remaining_credits")

    # --------------------------------------------------------------- process
    def run(self, tool, files, params, out_dir, log=lambda m: None, file_extra=None, extract_zip=True):
        """Executa uma ferramenta e salva o resultado em out_dir. Retorna lista de caminhos gerados."""
        file_extra = file_extra or {}
        h = self._headers()

        log("Iniciando tarefa...")
        r = _check(self.session.get(f"{BASE}/start/{tool}", headers=h, timeout=30))
        data = r.json()
        server, task = data["server"], data["task"]
        srv = f"https://{server}/v1"

        uploaded = []
        for i, path in enumerate(files, 1):
            name = os.path.basename(path)
            log(f"Enviando {i}/{len(files)}: {name}")
            with open(path, "rb") as f:
                r = _check(self.session.post(
                    f"{srv}/upload", headers=h, data={"task": task},
                    files={"file": (name, f)}, timeout=900,
                ))
            uploaded.append({"server_filename": r.json()["server_filename"], "filename": name, **file_extra})

        log("Processando no servidor...")
        body = {"task": task, "tool": tool, "files": uploaded, **params}
        r = _check(self.session.post(f"{srv}/process", headers=h, json=body, timeout=1800))
        info = r.json()

        log("Baixando resultado...")
        r = _check(self.session.get(f"{srv}/download/{task}", headers=h, stream=True, timeout=900))
        filename = info.get("download_filename") or self._filename_from_headers(r) or f"{tool}_resultado"
        os.makedirs(out_dir, exist_ok=True)
        out_path = _unique_path(os.path.join(out_dir, filename))
        with open(out_path, "wb") as f:
            for chunk in r.iter_content(1024 * 256):
                f.write(chunk)

        if extract_zip and out_path.lower().endswith(".zip"):
            folder = _unique_path(os.path.splitext(out_path)[0])
            with zipfile.ZipFile(out_path) as z:
                z.extractall(folder)
            os.remove(out_path)
            log(f"Vários arquivos gerados, extraídos na pasta: {os.path.basename(folder)}")
            return [folder]
        return [out_path]

    @staticmethod
    def _filename_from_headers(resp) -> str | None:
        cd = resp.headers.get("Content-Disposition", "")
        m = re.search(r"filename\*=UTF-8''([^;]+)", cd) or re.search(r'filename="?([^";]+)"?', cd)
        if m:
            from urllib.parse import unquote
            return unquote(m.group(1))
        return None
