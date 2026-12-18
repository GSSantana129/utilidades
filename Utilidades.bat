@echo off
chcp 65001 >nul
title Utilidades
cd /d "%~dp0"

set "PY=python"
where python >nul 2>nul || set "PY=py"
where %PY% >nul 2>nul || (
    echo Python nao encontrado. Instale em https://www.python.org/downloads/
    echo  ^(marque "Add python.exe to PATH" na instalacao^)
    pause
    exit /b 1
)

if not exist ".venv\Scripts\pythonw.exe" (
    echo Primeira vez abrindo: preparando tudo, pode levar alguns minutos...
    %PY% -m venv .venv || goto erro
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto erro
) else (
    echo Procurando atualizacoes...
    ".venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r requirements.txt >nul 2>&1
    ".venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -U "yt-dlp[default]" deno >nul 2>&1
)

start "" ".venv\Scripts\pythonw.exe" app.py
exit /b 0

:erro
echo.
echo Algo deu errado na instalacao. Verifique a internet e tente de novo.
echo Se continuar, apague a pasta .venv e abra este arquivo novamente.
pause
exit /b 1
