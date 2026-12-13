param(
    [string]$Version = "1.0.0",
    [switch]$SkipZip
)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$DistDir = Join-Path $RepoRoot "dist"
$BuildDir = Join-Path $RepoRoot "_build"
$AppName = "GogaPet"

Write-Host "==> Building $AppName v$Version from $RepoRoot" -ForegroundColor Cyan

Push-Location $RepoRoot
try {
    if (Test-Path (Join-Path $DistDir "$AppName/config")) {
        throw "The output directory contains user data. Move it before rebuilding."
    }
    New-Item -ItemType Directory -Path $BuildDir -Force | Out-Null

    python -m PyInstaller `
        --windowed `
        --noconfirm `
        --clean `
        --onedir `
        --name $AppName `
        --icon (Join-Path $RepoRoot "assets\app_icon.ico") `
        --add-data "$(Join-Path $RepoRoot 'assets/skins');assets/skins" `
        --add-data "$(Join-Path $RepoRoot 'assets/app_icon.ico');assets" `
        --add-data "$(Join-Path $RepoRoot 'assets/offwork.webp');assets" `
        --add-data "$(Join-Path $RepoRoot 'assets/offwork_sleep.webp');assets" `
        --distpath $DistDir `
        --workpath $BuildDir `
        --specpath $BuildDir `
        --exclude-module torch `
        --exclude-module scipy `
        --exclude-module matplotlib `
        --exclude-module tkinter `
        --exclude-module PyQt6.QtWebEngineWidgets `
        --exclude-module PyQt6.QtWebEngineCore `
        --exclude-module PyQt6.QtWebChannel `
        --exclude-module PyQt6.QtMultimedia `
        --exclude-module PyQt6.QtSql `
        --exclude-module PyQt6.QtNetwork `
        --exclude-module PyQt6.QtQml `
        --exclude-module PyQt6.QtQuick `
        --exclude-module PyQt6.QtPrintSupport `
        --exclude-module PyQt6.QtSvg `
        --exclude-module PyQt6.QtXml `
        --exclude-module PyQt6.QtTest `
        --exclude-module PyQt6.QtDesigner `
        --exclude-module PyQt6.QtHelp `
        --exclude-module PyQt6.QtOpenGL `
        --exclude-module PyQt6.QtOpenGLWidgets `
        --exclude-module unittest `
        --exclude-module pytest `
        (Join-Path $RepoRoot "main.py")

    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed with exit code $LASTEXITCODE"
    }

    $AppOutDir = Join-Path $DistDir $AppName
    if (-not (Test-Path (Join-Path $AppOutDir "$AppName.exe"))) {
        throw "Expected executable not found at $AppOutDir\$AppName.exe"
    }

    Copy-Item -LiteralPath (Join-Path $RepoRoot "LICENSE") -Destination $AppOutDir
    Copy-Item -LiteralPath (Join-Path $RepoRoot "packaging/START.txt") -Destination $AppOutDir
    if (-not $SkipZip) {
        $ZipPath = Join-Path $DistDir "GogaPet-Windows-Portable.zip"

        Write-Host "==> Creating portable archive: $ZipPath" -ForegroundColor Cyan
        python -m zipfile -c $ZipPath $AppOutDir
        if ($LASTEXITCODE -ne 0) { throw "Creating ZIP failed" }
    }

    Write-Host "==> Build completed successfully!" -ForegroundColor Green
} finally {
    Pop-Location
}
