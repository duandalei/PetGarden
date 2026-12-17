# PetGarden Windows 打包脚本（在 Windows 10/11 上运行）
# 前置：Python 3.12+、uv、Node.js 20+。用法：
#   powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
# 产物：dist-release\PetGarden\（PetGarden.exe + data\ + 使用说明.txt + 隐藏的 _internal\）
#       dist-release\PetGarden-portable.zip + SHA256 校验值
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

foreach ($cmd in @("uv", "node", "npm")) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        throw "缺少 $cmd，请先安装（Python 3.12+ / uv / Node.js 20+）。"
    }
}

Write-Host "== 1/5 构建前端 =="
Push-Location frontend
npm ci
npm run build
Pop-Location
if (-not (Test-Path "frontend\dist\index.html")) { throw "前端构建产物缺失" }

Write-Host "== 2/5 同步 Python 依赖（含打包组） =="
uv sync --group build

Write-Host "== 3/5 PyInstaller onedir 冻结 =="
$env:PETGARDEN_BUILD_TIME = Get-Date -Format "yyyy-MM-dd"
uv run --group build pyinstaller packaging\PetGarden.spec --noconfirm --clean
if (-not (Test-Path "dist\PetGarden\PetGarden.exe")) { throw "PyInstaller 产物缺失" }

Write-Host "== 4/5 组装 U 盘发布目录 =="
$Release = Join-Path $Root "dist-release\PetGarden"
if (Test-Path $Release) { Remove-Item $Release -Recurse -Force }
New-Item -ItemType Directory -Force -Path $Release | Out-Null
Copy-Item "dist\PetGarden\PetGarden.exe" $Release
Copy-Item "dist\PetGarden\_internal" (Join-Path $Release "_internal") -Recurse
New-Item -ItemType Directory -Force -Path (Join-Path $Release "data") | Out-Null
Copy-Item "packaging\使用说明.txt" $Release
# _internal 设隐藏属性：老师只看到 exe + data + 使用说明
attrib +h (Join-Path $Release "_internal")

Write-Host "== 5/5 打包 zip 与校验值 =="
$Zip = Join-Path $Root "dist-release\PetGarden-portable.zip"
if (Test-Path $Zip) { Remove-Item $Zip -Force }
Compress-Archive -Path $Release -DestinationPath $Zip
$Hash = (Get-FileHash $Zip -Algorithm SHA256).Hash
"$Hash  PetGarden-portable.zip" | Out-File (Join-Path $Root "dist-release\SHA256SUMS.txt") -Encoding ascii

Write-Host ""
Write-Host "完成：$Release"
Write-Host "把整个 PetGarden 文件夹拷到 U 盘，双击 PetGarden.exe 即可。"
Write-Host "zip: $Zip"
Write-Host "SHA256: $Hash"
