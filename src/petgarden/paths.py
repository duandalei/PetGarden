"""便携版路径锚定规则（设计 §4.2）。

硬规则：
- 冻结版（PyInstaller）锚点 = exe 所在目录，数据只落锚点下 ``data/``，
  与盘符、当前工作目录、快捷方式位置无关；环境变量不得改道。
- 开发模式锚点 = 仓库根目录，``PETGARDEN_DATA_DIR`` 可覆盖（测试/开发用）。
- 资源（前端 dist、迁移脚本）冻结版在 ``sys._MEIPASS``（onedir 的 ``_internal/``）下只读。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def app_anchor_dir(
    *,
    frozen: bool | None = None,
    executable: str | Path | None = None,
) -> Path:
    """程序锚点目录：冻结版为 exe 所在目录，开发模式为仓库根目录。"""
    if frozen is None:
        frozen = is_frozen()
    if frozen:
        exe = Path(executable) if executable is not None else Path(sys.executable)
        return exe.resolve().parent
    # src/petgarden/paths.py -> 仓库根目录
    return Path(__file__).resolve().parents[2]


def resource_dir(
    *,
    frozen: bool | None = None,
    meipass: str | Path | None = None,
    anchor: Path | None = None,
) -> Path:
    """只读资源目录：冻结版为 _internal（sys._MEIPASS），开发模式为仓库根目录。"""
    if frozen is None:
        frozen = is_frozen()
    if frozen:
        base = meipass if meipass is not None else getattr(sys, "_MEIPASS", None)
        if base:
            return Path(base).resolve()
        return (anchor or app_anchor_dir(frozen=True)) / "_internal"
    return anchor or app_anchor_dir(frozen=False)


def resolve_data_dir(
    explicit: Path | None = None,
    *,
    frozen: bool | None = None,
    anchor: Path | None = None,
    environ: dict[str, str] | None = None,
) -> Path:
    """解析数据目录。

    冻结版：恒为 exe 旁 ``data/``，忽略环境变量与显式传参之外的任何改道
    （显式传参仅供测试注入临时目录，生产入口从不传）。
    开发模式：显式传参 > PETGARDEN_DATA_DIR > 仓库根 ``data/``。
    """
    if frozen is None:
        frozen = is_frozen()
    anchor = anchor or app_anchor_dir(frozen=frozen)
    if explicit is not None:
        return Path(explicit).expanduser().resolve()
    if frozen:
        return anchor / "data"
    env = os.environ if environ is None else environ
    override = env.get("PETGARDEN_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()
    return anchor / "data"


def frontend_dist_dir(
    *,
    frozen: bool | None = None,
    anchor: Path | None = None,
    meipass: str | Path | None = None,
) -> Path:
    if frozen is None:
        frozen = is_frozen()
    if frozen:
        return resource_dir(frozen=True, meipass=meipass, anchor=anchor) / "frontend-dist"
    return (anchor or app_anchor_dir(frozen=False)) / "frontend" / "dist"


def migrations_dir(
    *,
    frozen: bool | None = None,
    anchor: Path | None = None,
    meipass: str | Path | None = None,
) -> Path:
    if frozen is None:
        frozen = is_frozen()
    if frozen:
        return resource_dir(frozen=True, meipass=meipass, anchor=anchor) / "migrations"
    return (anchor or app_anchor_dir(frozen=False)) / "migrations"


def check_writable(directory: Path) -> bool:
    """试写探针文件验证目录可写（U 盘只读/写保护时返回 False）。"""
    try:
        directory.mkdir(parents=True, exist_ok=True)
        probe = directory / ".write-probe"
        probe.write_bytes(b"ok")
        probe.unlink()
        return True
    except OSError:
        return False
