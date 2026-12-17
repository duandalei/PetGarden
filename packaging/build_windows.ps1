# PetGarden Windows packaging script (Windows 10/11)
# Prereqs: Python 3.12+, uv, Node.js 20+. Usage:
#   powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
# Output: dist-release\PetGarden\ (PetGarden.exe + data\ + readme txt + hidden _internal\)
#         dist-release\PetGarden-portable.zip + SHA256 checksum
# NOTE: keep this file pure ASCII. Windows PowerShell 5.1 misreads UTF-8
# without BOM as ANSI, which garbles non-ASCII strings and breaks parsing.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

foreach ($cmd in @("uv", "node", "npm")) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        throw "Missing $cmd, please install it first (Python 3.12+ / uv / Node.js 20+)."
    }
}

Write-Host "== 1/5 Build frontend =="
Push-Location frontend
npm ci
npm run build
Pop-Location
if (-not (Test-Path "frontend\dist\index.html")) { throw "Frontend build output missing" }

Write-Host "== 2/5 Sync Python deps (incl. build group) =="
uv sync --group build

Write-Host "== 3/5 PyInstaller onedir freeze =="
$env:PETGARDEN_BUILD_TIME = Get-Date -Format "yyyy-MM-dd"
uv run --group build pyinstaller packaging\PetGarden.spec --noconfirm --clean
if (-not (Test-Path "dist\PetGarden\PetGarden.exe")) { throw "PyInstaller output missing" }

Write-Host "== 4/5 Assemble USB release folder =="
$Release = Join-Path $Root "dist-release\PetGarden"
if (Test-Path $Release) { Remove-Item $Release -Recurse -Force }
New-Item -ItemType Directory -Force -Path $Release | Out-Null
Copy-Item "dist\PetGarden\PetGarden.exe" $Release
Copy-Item "dist\PetGarden\_internal" (Join-Path $Release "_internal") -Recurse
New-Item -ItemType Directory -Force -Path (Join-Path $Release "data") | Out-Null
# readme txt has a Chinese filename; copy via wildcard to keep this script ASCII
Get-ChildItem "packaging\*.txt" | Where-Object { $_.Name -ne "version_info.txt" } | Copy-Item -Destination $Release
# Hide _internal: teacher only sees exe + data + readme
attrib +h (Join-Path $Release "_internal")

Write-Host "== 5/5 Zip and checksum =="
$Zip = Join-Path $Root "dist-release\PetGarden-portable.zip"
if (Test-Path $Zip) { Remove-Item $Zip -Force }
# Compress-Archive silently skips hidden items, which would drop _internal
# from the zip; .NET ZipFile includes hidden files. (tar-created zips also
# proved unreadable by .NET here, so create and verify with the same API.)
Add-Type -AssemblyName System.IO.Compression.FileSystem
$Staging = Join-Path $Root "dist-release-staging"
if (Test-Path $Staging) { Remove-Item $Staging -Recurse -Force }
New-Item -ItemType Directory -Force -Path $Staging | Out-Null
# -Force so the hidden _internal folder is copied too
Copy-Item $Release (Join-Path $Staging "PetGarden") -Recurse -Force
[System.IO.Compression.ZipFile]::CreateFromDirectory(
    $Staging,
    $Zip,
    [System.IO.Compression.CompressionLevel]::Optimal,
    $false)
Remove-Item $Staging -Recurse -Force
if (-not (Test-Path $Zip)) { throw "Zip creation failed" }
$ZipArchive = [System.IO.Compression.ZipFile]::OpenRead($Zip)
try {
    $EntryNames = $ZipArchive.Entries | ForEach-Object { $_.FullName }
} finally {
    $ZipArchive.Dispose()
}
if (-not ($EntryNames -match "_internal[\\/]python3.*\.dll")) { throw "Zip is missing _internal runtime files" }
$Hash = (Get-FileHash $Zip -Algorithm SHA256).Hash
"$Hash  PetGarden-portable.zip" | Out-File (Join-Path $Root "dist-release\SHA256SUMS.txt") -Encoding ascii

Write-Host ""
Write-Host "Done: $Release"
Write-Host "Copy the whole PetGarden folder to a USB drive and double-click PetGarden.exe."
Write-Host "zip: $Zip"
Write-Host "SHA256: $Hash"
