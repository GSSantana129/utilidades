# Instalador do Utilidades (não precisa de administrador).
# -Destino: pasta de instalação.  -Atalhos: pasta alternativa para os atalhos (usado em testes;
# quando informado, também não registra em "Aplicativos instalados" nem abre o app no final).
param(
    [string]$Destino = "$env:LOCALAPPDATA\Programs\Utilidades",
    [string]$Atalhos = ""
)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$origem = $PSScriptRoot
$teste = [bool]$Atalhos
try { $Host.UI.RawUI.WindowTitle = "Instalando Utilidades" } catch {}

function Passo($texto) { Write-Host ""; Write-Host "  > $texto" -ForegroundColor Cyan }
function Falhar($texto) { throw $texto }

function Achar-Python {
    # devolve o caminho de um Python 3.10+ (ignora o atalho falso da Microsoft Store)
    $candidatos = @()
    if (Get-Command py -ErrorAction SilentlyContinue) { $candidatos += , @("py", "-3") }
    if (Get-Command python -ErrorAction SilentlyContinue) { $candidatos += , @("python") }
    foreach ($v in "313", "312", "311", "310") {
        $candidatos += , @("$env:LOCALAPPDATA\Programs\Python\Python$v\python.exe")
    }
    foreach ($c in $candidatos) {
        $exe = $c[0]
        $extra = @($c | Select-Object -Skip 1)
        try {
            $saida = & $exe @extra -c "import sys; print(sys.version_info >= (3, 10)); print(sys.executable)" 2>$null
            if ($LASTEXITCODE -eq 0 -and $saida -and $saida[0] -eq "True") { return $saida[1] }
        } catch {}
    }
    return $null
}

try {
    Write-Host ""
    Write-Host "  Utilidades - PDFs, fotos e downloads" -ForegroundColor White
    Write-Host "  Instalando em: $Destino" -ForegroundColor DarkGray

    # 1) Python
    Passo "Procurando o Python..."
    $py = Achar-Python
    if (-not $py) {
        Passo "Instalando o Python (só na primeira vez, pode levar alguns minutos)..."
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
            Start-Process "https://www.python.org/downloads/"
            Falhar "Não consegui instalar o Python automaticamente. Instale pelo site que abriu (marque 'Add python.exe to PATH') e rode este instalador de novo."
        }
        winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
        $py = Achar-Python
        if (-not $py) { Falhar "O Python foi instalado, mas não foi encontrado. Reinicie o computador e rode o instalador de novo." }
    }
    Write-Host "    Python: $py" -ForegroundColor DarkGray

    # 2) Arquivos do app (config.json existente é preservado)
    Passo "Copiando o app..."
    New-Item -ItemType Directory -Force $Destino | Out-Null
    $arquivos = "app.py", "ilove_api.py", "preview.py", "spotify.py", "tools.py", "youtube.py",
                "launcher.pyw", "requirements.txt", "icon.ico", "icon.png", "desinstalar.ps1"
    foreach ($f in $arquivos) { Copy-Item (Join-Path $origem $f) $Destino -Force }

    # 3) Ambiente e dependências
    $venvPy = Join-Path $Destino ".venv\Scripts\python.exe"
    $venvPyw = Join-Path $Destino ".venv\Scripts\pythonw.exe"
    if (-not (Test-Path $venvPy)) {
        Passo "Preparando o ambiente..."
        & $py -m venv (Join-Path $Destino ".venv")
        if ($LASTEXITCODE) { Falhar "Não consegui criar o ambiente do Python." }
    }
    Passo "Baixando os componentes (pode levar alguns minutos)..."
    & $venvPy -m pip install -q --disable-pip-version-check -r (Join-Path $Destino "requirements.txt")
    if ($LASTEXITCODE) { Falhar "Não consegui baixar os componentes. Confira a internet e tente de novo." }
    & $venvPy -m pip install -q --disable-pip-version-check -U "yt-dlp[default]" deno
    Push-Location $Destino
    & $venvPy -c "import youtube; youtube.ensure_tools()"  # deixa o ffmpeg pronto
    Pop-Location

    # 4) Atalhos
    Passo "Criando os atalhos..."
    $ws = New-Object -ComObject WScript.Shell
    if ($teste) { $pastas = @($Atalhos) }
    else { $pastas = @([Environment]::GetFolderPath("Desktop"), [Environment]::GetFolderPath("Programs")) }
    foreach ($pasta in $pastas) {
        $s = $ws.CreateShortcut((Join-Path $pasta "Utilidades.lnk"))
        $s.TargetPath = $venvPyw
        $s.Arguments = "`"$(Join-Path $Destino 'launcher.pyw')`""
        $s.WorkingDirectory = $Destino
        $s.IconLocation = "$(Join-Path $Destino 'icon.ico'),0"
        $s.Description = "PDFs, fotos e downloads"
        $s.Save()
    }

    # 5) "Aplicativos instalados" do Windows (com desinstalar)
    if (-not $teste) {
        $chave = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Utilidades"
        New-Item -Force $chave | Out-Null
        $props = @{
            DisplayName     = "Utilidades"
            DisplayIcon     = (Join-Path $Destino "icon.ico")
            DisplayVersion  = "1.0"
            Publisher       = "Utilidades"
            InstallLocation = $Destino
            UninstallString = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$(Join-Path $Destino 'desinstalar.ps1')`""
        }
        foreach ($k in $props.Keys) { Set-ItemProperty $chave $k $props[$k] }
        Set-ItemProperty $chave NoModify 1 -Type DWord
        Set-ItemProperty $chave NoRepair 1 -Type DWord
    }

    Write-Host ""
    Write-Host "  Pronto! O Utilidades foi instalado." -ForegroundColor Green
    Write-Host "  Tem um atalho na Área de Trabalho e no Menu Iniciar." -ForegroundColor Green
    if (-not $teste) {
        Start-Process $venvPyw -ArgumentList "`"$(Join-Path $Destino 'launcher.pyw')`"" -WorkingDirectory $Destino
        Start-Sleep -Seconds 4
    }
    exit 0
}
catch {
    Write-Host ""
    Write-Host "  Não deu certo: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host ""
    if (-not $teste) { Read-Host "  Aperte Enter para fechar" }
    exit 1
}
