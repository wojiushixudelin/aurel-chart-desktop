param([string]$PythonExecutable)
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
Push-Location $repo
try {
    $python = if ($PythonExecutable) { $PythonExecutable } elseif (Test-Path '.venv/Scripts/python.exe') { (Resolve-Path '.venv/Scripts/python.exe').Path } else { (Get-Command python.exe).Source }
    & $python -m unittest discover -s tests -v
    if ($LASTEXITCODE -ne 0) { throw 'Tests failed' }
    $notice = Join-Path $repo 'desktop/NOTICE.txt'
    $license = Join-Path $repo 'desktop/licenses'
    $icon = Join-Path $repo 'desktop/icon.ico'
    & $python -m PyInstaller --noconfirm --windowed --onedir --name AurelChart --icon "$icon" --paths . --distpath build/dist --workpath build/work --specpath build --add-data "$notice;." --add-data "$license;licenses" --add-data "$icon;." --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets --exclude-module PySide6.QtQml --exclude-module PySide6.QtQuick desktop/run.py
    if ($LASTEXITCODE -ne 0) { throw 'Client build failed' }
    $candidates = @("$env:LOCALAPPDATA/Programs/Inno Setup 7/ISCC.exe",'C:/Program Files (x86)/Inno Setup 7/ISCC.exe','C:/Program Files (x86)/Inno Setup 6/ISCC.exe')
    $compiler = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $compiler) { throw 'Install Inno Setup before building the installer' }
    & $compiler tools/installer.iss
    if ($LASTEXITCODE -ne 0) { throw 'Installer build failed' }
} finally { Pop-Location }
