# Desinstalador do Utilidades: remove o app, os atalhos e o registro em "Aplicativos instalados".
# Os arquivos que ela gerou (Downloads\Utilidades) NÃO são apagados.
$Destino = $PSScriptRoot
Add-Type -AssemblyName PresentationFramework

$r = [System.Windows.MessageBox]::Show(
    "Remover o Utilidades deste computador?`n`nOs arquivos que você criou ou baixou (pasta Downloads\Utilidades) continuam lá.",
    "Desinstalar Utilidades", "YesNo", "Question")
if ($r -ne "Yes") { exit }

# fecha o app se estiver aberto
Get-Process pythonw, python -ErrorAction SilentlyContinue |
    Where-Object { $_.Path -and $_.Path.StartsWith($Destino, [StringComparison]::OrdinalIgnoreCase) } |
    Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 800

foreach ($pasta in [Environment]::GetFolderPath("Desktop"), [Environment]::GetFolderPath("Programs")) {
    Remove-Item (Join-Path $pasta "Utilidades.lnk") -Force -ErrorAction SilentlyContinue
}
Remove-Item "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Utilidades" -Recurse -Force -ErrorAction SilentlyContinue

Set-Location $env:TEMP
Remove-Item $Destino -Recurse -Force -ErrorAction SilentlyContinue

[System.Windows.MessageBox]::Show("O Utilidades foi removido.", "Desinstalar Utilidades") | Out-Null
