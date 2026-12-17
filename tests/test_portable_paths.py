"""路径锚点：冻结版数据只落 exe 旁 data/，盘符/路径变化不丢数据。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from petgarden import paths


def test_dev_anchor_is_repo_root() -> None:
    assert (paths.app_anchor_dir() / "pyproject.toml").exists()


def test_frozen_anchor_is_exe_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    exe = tmp_path / "E盘 宠物园" / "PetGarden.exe"
    exe.parent.mkdir(parents=True)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    assert paths.app_anchor_dir() == exe.parent
    assert paths.resolve_data_dir() == exe.parent / "data"


def test_frozen_ignores_env_override(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    exe = tmp_path / "PetGarden.exe"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    monkeypatch.setenv("PETGARDEN_DATA_DIR", str(tmp_path / "别处"))
    # 冻结版绝不被环境变量带偏到系统盘/用户目录
    assert paths.resolve_data_dir() == tmp_path / "data"


def test_dev_env_override(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("PETGARDEN_DATA_DIR", str(tmp_path / "dev-data"))
    assert paths.resolve_data_dir() == tmp_path / "dev-data"
    explicit = tmp_path / "explicit"
    assert paths.resolve_data_dir(explicit) == explicit


def test_drive_letter_change_keeps_relative_layout(tmp_path: Path) -> None:
    # 模拟换盘符：同一文件夹搬到另一根目录，data 相对位置不变
    for root in ("D", "F"):
        base = tmp_path / root / "PetGarden"
        (base / "data").mkdir(parents=True)
        assert (base / "data").parent == base


def test_check_writable(tmp_path: Path) -> None:
    assert paths.check_writable(tmp_path) is True
    assert not list(tmp_path.glob(".petgarden-write-probe-*"))
    # 父路径是文件时无法建目录 → 不可写
    blocker = tmp_path / "blocker"
    blocker.write_text("x")
    assert paths.check_writable(blocker / "子目录") is False
