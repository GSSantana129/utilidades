"""Gera dist\\Instalar Utilidades.exe (IExpress, já vem no Windows) e dist\\Utilidades.zip (alternativa).

Uso: .venv\\Scripts\\python instalador\\gerar_instalador.py
"""
import os
import shutil
import subprocess
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, "instalador")
DIST = os.path.join(ROOT, "dist")
STAGE = os.path.join(DIST, "_staging")
EXE = os.path.join(DIST, "Instalar Utilidades.exe")

APP_FILES = ["app.py", "ilove_api.py", "preview.py", "spotify.py", "tools.py", "youtube.py",
             "launcher.pyw", "requirements.txt", "icon.ico", "icon.png"]
PS_FILES = ["instalar.ps1", "desinstalar.ps1"]
INSTALAR_CMD = '@echo off\r\npowershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0instalar.ps1"\r\n'


def stage():
    shutil.rmtree(STAGE, ignore_errors=True)
    os.makedirs(STAGE)
    for f in APP_FILES:
        shutil.copy2(os.path.join(ROOT, f), STAGE)
    for f in PS_FILES:  # PowerShell 5.1 só lê acentos direito com BOM
        with open(os.path.join(HERE, f), encoding="utf-8-sig") as src:
            text = src.read()
        with open(os.path.join(STAGE, f), "w", encoding="utf-8-sig", newline="\r\n") as dst:
            dst.write(text)
    with open(os.path.join(STAGE, "instalar.cmd"), "w", newline="") as f:
        f.write(INSTALAR_CMD)
    return sorted(os.listdir(STAGE))


def build_exe(files):
    sed = os.path.join(DIST, "utilidades.sed")
    lines = [
        "[Version]", "Class=IEXPRESS", "SEDVersion=3",
        "[Options]", "PackagePurpose=InstallApp", "ShowInstallProgramWindow=1", "HideExtractAnimation=1",
        "UseLongFileName=1", "InsideCompressed=0", "CAB_FixedSize=0", "CAB_ResvCodeSigning=0", "RebootMode=N",
        "InstallPrompt=%InstallPrompt%", "DisplayLicense=%DisplayLicense%", "FinishMessage=%FinishMessage%",
        "TargetName=%TargetName%", "FriendlyName=%FriendlyName%", "AppLaunched=%AppLaunched%",
        "PostInstallCmd=%PostInstallCmd%", "AdminQuietInstCmd=%AdminQuietInstCmd%",
        "UserQuietInstCmd=%UserQuietInstCmd%", "SourceFiles=SourceFiles",
        "[Strings]", "InstallPrompt=", "DisplayLicense=", "FinishMessage=",
        f"TargetName={EXE}", "FriendlyName=Utilidades", "AppLaunched=cmd /c instalar.cmd",
        "PostInstallCmd=<None>", "AdminQuietInstCmd=", "UserQuietInstCmd=",
    ]
    lines += [f'FILE{i}="{f}"' for i, f in enumerate(files)]
    lines += ["[SourceFiles]", f"SourceFiles0={STAGE}\\", "[SourceFiles0]"]
    lines += [f"%FILE{i}%=" for i in range(len(files))]
    with open(sed, "w", encoding="mbcs") as f:
        f.write("\r\n".join(lines) + "\r\n")
    if os.path.exists(EXE):
        os.remove(EXE)
    subprocess.run(["iexpress.exe", "/N", "/Q", sed], check=True)
    if not os.path.exists(EXE):
        raise SystemExit("O IExpress não gerou o instalador.")
    os.remove(sed)


def build_zip(files):
    z = os.path.join(DIST, "Utilidades.zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            zf.write(os.path.join(STAGE, f), os.path.join("Utilidades", f))
    return z


if __name__ == "__main__":
    os.makedirs(DIST, exist_ok=True)
    files = stage()
    build_exe(files)
    z = build_zip(files)
    shutil.rmtree(STAGE, ignore_errors=True)
    print(f"OK:\n  {EXE} ({os.path.getsize(EXE) / 1e6:.1f} MB)\n  {z} (alternativa: descompactar e rodar instalar.cmd)")
