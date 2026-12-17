"""启动器：单实例、随机端口、启动令牌、Edge 降级参数、只绑回环。"""

from __future__ import annotations

import socket
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from petgarden import launcher
from petgarden.config import Settings
from petgarden.main import create_app


def test_single_instance_file_lock(tmp_path: Path) -> None:
    runtime = tmp_path / ".runtime"
    runtime.mkdir()
    first = launcher.SingleInstance(tmp_path, runtime)
    assert first.acquire() is True
    second = launcher.SingleInstance(tmp_path, runtime)
    assert second.acquire() is False  # 同一 U 盘目录只允许一个实例
    first.release()
    third = launcher.SingleInstance(tmp_path, runtime)
    assert third.acquire() is True
    third.release()


def test_single_instance_stale_lock_takeover(tmp_path: Path) -> None:
    runtime = tmp_path / ".runtime"
    runtime.mkdir()
    (runtime / "instance.lock").write_text("999999")  # 不存在的旧进程
    inst = launcher.SingleInstance(tmp_path, runtime)
    assert inst.acquire() is True
    inst.release()


def test_random_port_is_loopback_and_free() -> None:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    assert port > 0
    # 启动器源码只绑回环：不出现 0.0.0.0
    source = Path(launcher.__file__).read_text(encoding="utf-8")
    assert "0.0.0.0" not in source
    assert '"127.0.0.1"' in source


def test_write_api_requires_token(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path, launch_token="test-token-123")
    with TestClient(create_app(settings)) as client:
        # 无令牌写接口被拒
        r = client.post("/api/classes", json={"name": "一班", "color": "moss"})
        assert r.status_code == 403
        # header 令牌放行
        r = client.post(
            "/api/classes",
            json={"name": "一班", "color": "moss"},
            headers={"x-petgarden-token": "test-token-123"},
        )
        assert r.status_code == 201
        # ?t= 种 cookie 后放行
        client2 = TestClient(create_app(settings))
        r = client2.get("/?t=test-token-123")
        assert r.status_code in (200, 404)  # 前端 dist 可能不存在，关键是种 cookie
        assert client2.cookies.get("petgarden_token") == "test-token-123"
        r = client2.post("/api/classes", json={"name": "二班", "color": "moss"})
        assert r.status_code == 201
        # 读接口不需要令牌
        assert client.get("/api/classes").status_code == 200


def test_shutdown_unmanaged_in_dev(client: TestClient) -> None:
    r = client.post("/api/system/shutdown")
    assert r.status_code == 200
    assert r.json()["managed"] is False


def test_shutdown_invokes_callback(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path)
    app = create_app(settings)
    called: list[bool] = []
    app.state.shutdown_callback = lambda: called.append(True)
    with TestClient(app) as client:
        r = client.post("/api/system/shutdown")
        assert r.json() == {"ok": True, "managed": True}
    import time

    time.sleep(0.6)
    assert called == [True]


def test_edge_args_isolated_profile(tmp_path: Path) -> None:
    args = launcher.edge_args(Path("C:/Edge/msedge.exe"), "http://127.0.0.1:1234/?t=x", tmp_path)
    joined = " ".join(args)
    assert "--app=http://127.0.0.1:1234/?t=x" in joined
    assert f"--user-data-dir={tmp_path}" in joined  # profile 在 U 盘，不写系统盘
    assert "--kiosk" in joined


def test_teacher_messages_cover_degradation() -> None:
    from petgarden.errors import teacher_message

    for code in ("READONLY", "INCOMPLETE", "DATA_CORRUPT", "NO_SPACE", "UNSUPPORTED", "START_FAILED"):
        msg = teacher_message(code)
        assert len(msg) > 10
    assert "写保护" in teacher_message("READONLY")


def test_cli_rejects_lan_host(monkeypatch: pytest.MonkeyPatch) -> None:
    from petgarden.__main__ import main

    monkeypatch.setattr("sys.argv", ["petgarden", "serve", "--host", "0.0.0.0"])
    with pytest.raises(SystemExit):
        main()


def test_windowed_std_streams_none(monkeypatch: pytest.MonkeyPatch) -> None:
    """windowed exe 里 sys.stdout/stderr 为 None，启动器须兜底重绑，
    且 uvicorn 以 log_config=None 构造时不碰标准流（实机崩溃回归）。"""
    import sys

    import uvicorn
    from fastapi import FastAPI

    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    launcher.ensure_std_streams()
    # Windows 上 nul 设备的 isatty() 返回 True，只断言流可用不崩
    assert sys.stdout is not None and isinstance(sys.stdout.isatty(), bool)
    assert sys.stderr is not None and isinstance(sys.stderr.isatty(), bool)

    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    config = uvicorn.Config(
        FastAPI(), host="127.0.0.1", port=0, log_level="warning",
        log_config=None, access_log=False,
    )
    assert config.log_config is None
