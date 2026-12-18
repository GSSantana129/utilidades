"""Iniciador usado pelos atalhos: abre o app sem console e, depois que ele fecha,
atualiza o baixador de vídeos em segundo plano (vale a partir da próxima abertura)."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(sys.executable)  # .venv\Scripts
PYTHON = os.path.join(SCRIPTS, "python.exe")
NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW

subprocess.run([sys.executable, os.path.join(HERE, "app.py")], cwd=HERE)

pip = [PYTHON, "-m", "pip", "install", "-q", "--disable-pip-version-check"]
for args in (["-r", "requirements.txt"], ["-U", "yt-dlp[default]", "deno"]):
    try:
        subprocess.run(pip + args, cwd=HERE, creationflags=NO_WINDOW, timeout=600)
    except Exception:
        pass  # sem internet etc.: tenta de novo na próxima vez
