# PyInstaller onedir 打包配置（设计 §2：不用 onefile，启动快、误报低、不写系统盘）
# 在 Windows 上运行：uv run --group build pyinstaller packaging/PetGarden.spec --noconfirm
# 产物：dist/PetGarden/PetGarden.exe + dist/PetGarden/_internal/
import os
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
os.environ.setdefault("PETGARDEN_BUILD_TIME", "")

datas = [
    (str(ROOT / "frontend" / "dist"), "frontend-dist"),
    (str(ROOT / "migrations"), "migrations"),
]
binaries = []

# pywebview/pythonnet/clr_loader 带原生 DLL 与运行时文件，默认收集容易
# 漏或放错位置（实机报 Python.Runtime.Loader.Initialize 解析失败），
# 用 collect_all 整包收集 datas/binaries/hiddenimports。
try:
    from PyInstaller.utils.hooks import collect_all

    for _pkg in ("webview", "pythonnet", "clr_loader"):
        _datas, _binaries, _hidden = collect_all(_pkg)
        datas += _datas
        binaries += _binaries
except Exception:
    pass

hiddenimports = [
    "webview",
    "webview.platforms.winforms",
    "clr_loader",
    "pythonnet",
    "alembic.runtime.migration",
    "uvicorn.logging",
    "uvicorn.loops.auto",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan.on",
]

a = Analysis(
    [str(ROOT / "packaging" / "launcher_entry.py")],
    pathex=[str(ROOT / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter.test", "test", "unittest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PetGarden",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # UPX 压缩会显著提高杀软误报，便携版禁用
    console=False,  # 无控制台窗口
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    # 图标为二进制文件，可能不在仓库中（如经文本通道推送时）；缺失时用默认图标，不阻塞构建
    icon=str(ROOT / "packaging" / "petgarden.ico") if (ROOT / "packaging" / "petgarden.ico").exists() else None,
    version=str(ROOT / "packaging" / "version_info.txt"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="PetGarden",
)
