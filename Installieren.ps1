# Einmalig auf jedem Gerät ausführen (Doppelklick auf Installieren.bat):
# legt die Python-Umgebung an, installiert pywebview, fragt nach dem Datenordner
# und erstellt die Verknüpfungen in Startmenü und auf dem Desktop.
$ErrorActionPreference = "Stop"
$appDir = $PSScriptRoot
Set-Location $appDir

Write-Host "== Masterarbeit Tasks: Installation ==" -ForegroundColor Cyan

# 1) Python finden
function Test-Python([string]$exe, [string[]]$pre) {
    try {
        if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { return $false }
        $v = & $exe @pre --version
        return ($LASTEXITCODE -eq 0 -and "$v" -match "Python 3\.(\d+)" -and [int]$Matches[1] -ge 9)
    } catch { return $false }
}
$pyExe = $null; $pyPre = @()
if (Test-Python "py" @("-3")) { $pyExe = "py"; $pyPre = @("-3") }
elseif (Test-Python "python" @()) { $pyExe = "python" }
if (-not $pyExe) {
    Write-Host "Python 3.9+ wurde nicht gefunden. Bitte von https://www.python.org installieren" -ForegroundColor Red
    Write-Host "(beim Installieren 'Add python.exe to PATH' anhaken) und dieses Skript erneut starten."
    Read-Host "Enter zum Beenden"; exit 1
}
Write-Host "Python gefunden: $(& $pyExe @pyPre --version)"

# 2) Virtuelle Umgebung + Pakete
if (-not (Test-Path ".venv\Scripts\pythonw.exe")) {
    Write-Host "Lege Python-Umgebung (.venv) an ..."
    & $pyExe @pyPre -m venv .venv
}
Write-Host "Installiere Pakete (pywebview) ..."
& ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
if ($LASTEXITCODE -ne 0) { Write-Host "Paket-Installation fehlgeschlagen." -ForegroundColor Red; Read-Host "Enter zum Beenden"; exit 1 }

# 3) Datenordner (für Sync zwischen Geräten)
if (-not (Test-Path "config.json")) {
    $default = if ($env:OneDrive) { Join-Path $env:OneDrive "Masterarbeit-Tasks" } else { "" }
    Write-Host ""
    Write-Host "Wo sollen die Tasks gespeichert werden?"
    Write-Host "Für denselben Stand auf mehreren Geräten einen synchronisierten Ordner angeben (z. B. OneDrive)."
    if ($default) { Write-Host "Enter = $default" } else { Write-Host "Enter = nur lokal auf diesem Gerät" }
    $answer = Read-Host "Ordner"
    if (-not $answer) { $answer = $default }
    if ($answer) {
        New-Item -ItemType Directory -Force -Path $answer | Out-Null
        @{ data_dir = ($answer -replace "\\", "/") } | ConvertTo-Json | Set-Content -Encoding utf8 "config.json"
        Write-Host "Datenordner: $answer"
    }
}

# 4) Verknüpfungen
& (Join-Path $appDir "Verknuepfungen-erstellen.ps1")

Write-Host ""
Write-Host "Fertig! Starte die App über 'Masterarbeit Tasks' im Startmenü oder auf dem Desktop." -ForegroundColor Green
Write-Host "Zum Anheften: im Startmenü Rechtsklick auf 'Masterarbeit Tasks' -> 'An Taskleiste anheften'."
Read-Host "Enter zum Schließen"
